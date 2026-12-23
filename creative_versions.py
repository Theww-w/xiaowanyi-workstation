"""Versioned video+image creative workflow. Original references inform planning only."""
import argparse
import base64
import fcntl
import hashlib
import html
import io
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request,urlopen


def read(path,default=None):
    if not path:return default
    path=Path(path)
    return json.loads(path.read_text('utf-8')) if path.is_file() else default


def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.'+secrets.token_hex(5)+'.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');temporary.replace(path)


def key(service):
    value=os.environ.get(service.upper()+'_API_KEY','')
    if not value:
        result=subprocess.run(['/usr/bin/security','find-generic-password','-s','H3Studio.'+service,'-a',os.environ.get('USER','user'),'-w'],capture_output=True,text=True)
        value=result.stdout.strip() if result.returncode==0 else ''
    if not value:raise ValueError('请先在生成设置配置 '+service+' 密钥。')
    return value


def project(home):
    config=read(Path(home)/'自动工作.local.json',{})
    root=Path(config.get('素材目录',str(home)))
    root.mkdir(parents=True,exist_ok=True)
    return root,config


def update_queue(root,identity,**fields):
    root=Path(root)
    with (root/'创作队列.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        path=root/'创作队列.json';state=read(path,{})
        if identity not in state and not fields.get('批次'):
            return
        row=state.setdefault(identity,{})
        if fields.get('状态') in ('AI策划中','DeepSeek策划','上传并提交中','已提交'):
            row.pop('完成时间',None)
            row.pop('错误',None)
        row.update(fields);save(path,state)


def strip_audio_if_silent(batch,clip_path):
    """When 无音频模式 is enabled, losslessly strip all audio streams so the output MP4 has zero audio."""
    batch=Path(batch);clip_path=Path(clip_path)
    job=read(batch/'创作任务.json',{})
    if not job.get('无音频模式') or not clip_path.is_file():
        return clip_path
    import studio as s
    tmp=clip_path.with_name(clip_path.stem+'.muted.mp4')
    try:
        s.ff('-y','-i',str(clip_path),'-c:v','copy','-an','-movflags','+faststart',str(tmp))
        if tmp.is_file() and tmp.stat().st_size>0:
            tmp.replace(clip_path)
    finally:
        if tmp.exists():
            try:tmp.unlink()
            except OSError:pass
    return clip_path


def video(batch):
    batch=Path(batch);task=read(batch/'RunningHub任务.json',{}).get('taskId')
    path=batch/'03_H3生成视频'/f'RunningHub_{task}.mp4'
    if task and path.is_file():return path
    retained=read(batch/'成片保存.json',{})
    saved=Path(retained.get('单条视频',''))
    return saved if task and saved.is_file() else None


def duration_setting(config):
    from channel_settings import duration_value
    value=duration_value(config)
    if value in (None,'','自动'):return None
    try:seconds=float(value)
    except (TypeError,ValueError):raise ValueError('视频时长请填写1–30秒，或选择AI自动。') from None
    limit=240 if config.get('视频生成渠道')=='豆包API' else 30
    if not math.isfinite(seconds) or not 1<=seconds<=limit:raise ValueError(f'当前渠道视频总时长须为1–{limit}秒。')
    return round(seconds*24)/24


def create(home,reference,images,brief,parent=None,feedback='',unlock=False,preserve_brief=False,user_idea=''):
    home=Path(home).resolve();root,config=project(home)
    requested=duration_setting(config)
    provider='豆包API'
    random_duration=bool(config.get('H3随机时长',config.get('随机20到30秒'))) and provider=='RunningHub'
    model_duration=provider=='RunningHub'
    if model_duration:requested=None
    elif random_duration:requested=20+secrets.randbelow(11)
    if provider=='豆包网页登录' and requested is None:requested=10
    reference=Path(reference).resolve() if reference else None
    reference_duration=None
    if reference:
        if not reference.is_file():raise ValueError('参考视频文件不存在，请重新选择。')
        import studio as station
        from reference_remake import target_seconds
        reference_duration,_=station.probe(reference)
        reference_target=target_seconds(reference_duration,provider)
        requested=reference_target
        model_duration=False
    doubao_30s=False
    if provider in ('豆包API','豆包网页登录'):
        if requested is None:requested=14
        if provider=='豆包API':
            if requested!=int(requested) or not 4<=requested<=240:raise ValueError('豆包API成片总时长支持4–240整数秒，超过15秒自动分段生成。')
        elif not 4<=requested<=15 or requested!=int(requested):raise ValueError('豆包客户端单次请使用4–15整数秒；长片自动拼接目前使用豆包API。')
        if provider=='豆包API':key('Doubao')
    h3_long_total=0
    if provider=='RunningHub' and requested is not None and int(requested)>20:
        h3_long_total=min(240,int(requested))
        requested=20
    if provider=='RunningHub' and config.get('创作功能规则')=='多瓜削皮与笑脸开瓶' and requested is not None and requested<16:
        raise ValueError('多种瓜各削几下再开瓶，需要至少16秒；建议20–30秒，或选AI自动安排。')
    reference=Path(reference).resolve() if reference else None
    if reference and (not reference.is_file() or reference.suffix.lower() not in ('.mp4','.mov','.mkv','.webm','.m4v')):
        raise ValueError('选填的对标视频无效，请更换或清空；只有图片也可以创作。')
    doubao_fixed=read(config.get('豆包固定方案',''),{}) if provider in ('豆包API','豆包网页登录') else {}
    doubao_rows=[]
    if provider in ('豆包API','豆包网页登录'):
        from doubao_materials import select as select_doubao
        doubao_rows=select_doubao(config,doubao_fixed,hint_text=(user_idea or '')+' '+(brief or ''))
        if reference:
            doubao_rows=[x for x in doubao_rows if x.get('角色') in ('产品','Logo')] or doubao_rows[:1]
            for i,row in enumerate(doubao_rows,1):row['图片编号']=i
        if len(doubao_rows)<=1 and len(config.get('创作参考图片',[]))>1:
            existing={str(Path(x['文件']).resolve()) for x in doubao_rows if Path(x.get('文件','')).is_file()}
            for extra_p in config.get('创作参考图片',[]):
                if Path(extra_p).is_file() and str(Path(extra_p).resolve()) not in existing:
                    doubao_rows.append({'图片编号':len(doubao_rows)+1,'角色':'细节','名称':Path(extra_p).stem,'文件':extra_p})
                    existing.add(str(Path(extra_p).resolve()))
        images=[x['文件'] for x in doubao_rows]
    selected=None
    h3_image_map=[]
    if config.get('九图模式') and provider=='RunningHub':
        from reference_nine import select
        selected=select(config);images=[x['文件'] for x in selected]
    elif provider=='RunningHub' and not doubao_rows and config.get('水果参考图库'):
        from reference_nine import choose_product
        pool=[row for row in config.get('水果参考图库',[]) if Path(row.get('文件','')).is_file()]
        if pool:
            prod=choose_product(config)
            prod_file=prod.get('文件') or (str(images[0]) if images else '')
            hint_text=(user_idea or '')+' '+(brief or '')
            mentioned=[row for row in pool if row.get('名称') and row['名称'] in hint_text]
            rest=[row for row in pool if row not in mentioned]
            rng=secrets.SystemRandom()
            rng.shuffle(rest)
            chosen_fruits=(mentioned+rest)[:min(3,len(pool))]
            images=[prod_file]+[row['文件'] for row in chosen_fruits]
            h3_image_map=[{'图片编号':1,'角色':'产品','名称':config.get('产品','产品'),'颜色':prod.get('名称',''),'英文':'product'}]
            for idx,row in enumerate(chosen_fruits,2):
                h3_image_map.append({'图片编号':idx,'角色':'果蔬','名称':row['名称'],'英文':row['英文']})
    if not selected and not doubao_rows and not h3_image_map and config.get('随机产品颜色') and images:
        from reference_nine import choose_product
        images=list(images);images[0]=choose_product(config)['文件']
    images=[Path(p).resolve() for p in images]
    if not 1<=len(images)<=9 or any(not p.is_file() for p in images):raise ValueError('请选择1–9张产品/食材参考图，第一张必须是产品身份图。')
    with (root/'创作版本.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        index_file=root/'创作版本索引.json'
        index=read(index_file,[])
        # Seed the version history only on first initialization (not after an explicit reset to []).
        if not index_file.exists():
            for old in sorted((home/'固定基线').glob('*/记录.json'),key=lambda p:p.stat().st_mtime):
                if read(old,{}).get('产品')==config.get('产品') and video(old.parent):index.append(str(old.parent.resolve()))
        baseline=str(Path(parent).resolve()) if parent and video(parent) else next((p for p in reversed(index) if video(p)),None)
        number=len(index)+1
        batch=home/'创作版本'/hashlib.sha256(config.get('产品','产品').encode()).hexdigest()[:12]/f'V{number:03}_{time.time_ns()}'
        batch.mkdir(parents=True)
        source=None
        if reference:
            refdir=batch/'01_对标视频';refdir.mkdir();source=refdir/('参考视频'+reference.suffix.lower());shutil.copy2(reference,source)
        folder=batch/'02_产品三视图';folder.mkdir();assets=[]
        for i,p in enumerate(images,1):
            target=folder/f'参考图_{i:02}{p.suffix.lower()}';shutil.copy2(p,target);assets.append(str(target))
        template=Path(config['固定模板配置']);data=read(template);guide=(template.parent/data['文件']).read_text('utf-8')
        (batch/'H3产品固定模板参考.txt').write_text(guide,encoding='utf-8')
        if hashlib.sha256(guide.encode()).hexdigest()!=data['SHA256']:raise ValueError('固定模板校验失败。')
        if doubao_rows:
            from doubao_materials import template as doubao_template
            doubao_prompt_path=Path(doubao_fixed.get('提示词','')) if isinstance(doubao_fixed,dict) and doubao_fixed.get('提示词') else None
            extra_rows=[r for r in doubao_rows if r.get('角色')!='产品']
            is_peeler_product=('削皮' in str(config.get('产品','')) or '削皮' in str(config.get('产品分类','')))
            if extra_rows:
                picked_desc='、'.join(f'图片{r["图片编号"]}（{r["名称"]}）' for r in extra_rows)
                fruit_hint='本次与H3一样从参考图库随机抽取多张参考图上传：图片1为唯一产品主体，'+picked_desc+'为本次随机抽中的演示果蔬/食材外观参考图。分镜必须优先使用本次抽中的参考图，并在画面中准确写明对应 Picture N 编号，严禁引用超出1–'+str(len(doubao_rows))+'的编号。\n'
                if '<Subject 2>' in guide:
                    en_list=', '.join(f'<Picture {r["图片编号"]}> {r.get("英文",r["名称"])} ({r["名称"]})' for r in extra_rows)
                    guide=re.sub(r'<Subject 2>[^\n]*',f'<Subject 2> is ONLY the selected produce/ingredient set: {en_list}. Use ONLY these exact <Picture N> tags and ingredients.',guide,count=1)
            elif is_peeler_product:
                rng=secrets.SystemRandom()
                core_hard=['甘蔗','西瓜','哈密瓜']
                first_hard=rng.choice(core_hard)
                second_hard=rng.choice([x for x in ['甘蔗','西瓜','哈密瓜','冬瓜','南瓜'] if x!=first_hard])
                suggested_fruits=[first_hard,second_hard]
                fruit_hint='本次演示果蔬全部通过文字描述文生（不上传果蔬参考图），必须包含甘蔗、西瓜、哈密瓜这类大个硬皮果蔬（本次重点演示：'+'、'.join(suggested_fruits)+'；若用户想法已指定果蔬则优先结合用户想法并体现大个硬皮削皮）。\n'
            else:
                fruit_hint='本次仅上传产品参考图（图片1），其他食材、道具与场景均通过文字描述直接文生，不上传额外参考图。\n'
            if doubao_prompt_path and doubao_prompt_path.is_file():
                base=doubao_prompt_path.read_text('utf-8')
                mapped=doubao_template(base,doubao_rows,requested).split('【固定场景】',1)[0]
                guide='subject_definitions:\n'+mapped+'\n'+fruit_hint+'\nsummary: 根据本次产品图与文字描述重新策划分镜与口播。\nPhysical action rules:\n'+mapped.split('【产品与动作固定】',1)[-1]+'\noverall_soundscape: Natural Chinese narration with quiet instrumental music.'
            else:
                mapping='\n'.join(f'图片{i}：{r["名称"]}（{"唯一产品主体" if r.get("角色")=="产品" else "对应食材外观参考"}）。' for i,r in enumerate(doubao_rows,1))
                header='【本次豆包随机图片编号】\n' if extra_rows else '【本次豆包图片编号（仅上传产品参考图）】\n'
                tail_rule=('请严格按 Picture 1–Picture '+str(len(doubao_rows))+' 对应本次产品与抽中的果蔬/食材，严禁引用超出编号的 Picture。\n\n') if extra_rows else '只允许引用图片1（Picture 1）作为产品身份，严禁在画面描述中引用 Picture 2 或 图片2 及以后的编号。\n\n'
                guide=header+mapping+'\n'+fruit_hint+tail_rule+guide
            save(batch/'本次素材选择.json',doubao_rows)
        if selected:
            from reference_nine import identity
            guide=identity(guide,selected)+'\n\nsummary:'+guide.split('summary:',1)[1]
            save(batch/'九图映射.json',selected)
        elif h3_image_map:
            fruit_list=', '.join(f'<Picture {r["图片编号"]}> {r["英文"]} ({r["名称"]})' for r in h3_image_map if r['角色']=='果蔬')
            guide=re.sub(r'<Subject 2>[^\n]*',f'<Subject 2> is ONLY the selected produce set: {fruit_list}. Use ONLY these exact <Picture N> tags and ingredients.',guide,count=1)
            color_name=h3_image_map[0].get('颜色') or ''
            if color_name and color_name!='当前颜色':
                guide=re.sub(r'blue-green|blue-handled|blue handle|blue grip','reference-colored',guide,flags=re.I)
                guide=guide.replace('summary:',f'Product handle color is ONLY <Picture 1> ({color_name}). Keep it unchanged throughout.\n\nsummary:',1)
            save(batch/'本次H3图片映射.json',h3_image_map)
        if config.get('随机产品颜色') and not h3_image_map and not doubao_rows:
            guide=re.sub(r'blue-green|blue-handled|blue handle|blue grip', 'reference-colored',guide,flags=re.I)
            guide+='\nProduct handle color comes only from actual Picture 1; keep it unchanged throughout.\n'
        from h3_product_rules import applies,RULES,VERSION
        h3_guard=provider=='RunningHub' and applies(guide)
        if h3_guard:guide+='\n'+RULES
        (batch/'固定产品动作基线.txt').write_text(guide,encoding='utf-8')
        cloud={}
        if provider=='RunningHub':
            graph_source=Path(config.get('固定图文批次',''))/'固定工作流.json'
            if not graph_source.is_file():
                cloud=read(Path(config['云端配置']));graph_source=Path(cloud['graphFile'])
            shutil.copy2(graph_source,batch/'基础工作流.json')
            cloud=read(Path(config['云端配置']))
        pinned={}  # Each new version calls DeepSeek against the immutable scene skeleton.
        if pinned and read(Path(pinned['批次'])/'创作任务.json',{}).get('视频生成渠道','RunningHub')!=provider:pinned={}
        if pinned and h3_guard and read(Path(pinned['批次'])/'创作任务.json',{}).get('H3结构约束版本')!=VERSION:pinned={}
        if pinned and read(Path(pinned['批次'])/'创作任务.json',{}).get('口播同步规范')!='v1':pinned={}
        if reference:pinned={}
        if pinned and requested is not None:
            fixed_plan=read(pinned.get('策划',''),{})
            if abs(float(fixed_plan.get('duration',-100))-requested)>.05:pinned={}
        if pinned and provider in ('豆包API','豆包网页登录'):
            from seedance_2 import validate_shots
            try:validate_shots(read(pinned.get('策划',''),{}))
            except (ValueError,KeyError,TypeError):pinned={}
        if pinned and not Path(pinned.get('提示词','')).is_file():raise ValueError('固定优胜版原文缺失，请恢复固定文件或勾选重新设计。')
        job={'节奏音乐版本':__import__('video_style').VERSION,'口播表达方向':secrets.choice(['亲切厨房分享，短句有起伏','实用演示带货，先结果再讲功能','轻松好奇提问，功能转折后自然收尾','利落生活好物推荐，少形容词多可见结果']),'随机20到30秒':random_duration,'固定分镜指定文件':config.get('固定分镜指定文件'),'口播同步规范':'v1','H3结构约束版本':VERSION if h3_guard else None,'豆包账号模型':config.get('豆包账号模型','Seedance 2.0 Mini'),'视频生成渠道':provider,'豆包模型':config.get('豆包模型','seedance-2.0-mini'),'豆包30秒续接':bool(provider=='豆包API' and requested and int(requested)>15),'豆包目标总时长':int(requested) if (provider=='豆包API' and requested and int(requested)>15) else 0,'H3长片总秒':h3_long_total,'豆包长片总秒':int(requested) if provider=='豆包API' and requested>15 else None,'视频类型':config.get('视频类型','功能演示'),'无音频模式':bool(config.get('无音频模式',False)),'编号':number,'root':str(root),'identity':'creative_'+batch.name,'产品':config.get('产品','产品'),'平台':'AI创作','参考视频':str(source) if source else None,'图片':assets,'图片映射':doubao_rows if doubao_rows else h3_image_map,'创作功能规则':config.get('创作功能规则',''),'创意要求':brief.strip(),'基线版本':baseline,'优化父版':str(parent) if parent else None,'优化反馈':feedback,'指定秒数':requested,'九图模式':bool(selected),'固定优胜版':pinned.get('批次'),'固定优胜提示词':pinned.get('提示词'),'固定优胜SHA256':pinned.get('SHA256'),'固定优胜策划':pinned.get('策划'),'固定优胜参考图':pinned.get('图片',[]),'host':cloud.get('host','www.runninghub.cn'),'workflowId':cloud.get('workflowId',''),'instanceType':cloud.get('instanceType','plus'),'outputNode':cloud.get('outputNode',''),'创建时间':time.time()}
        job['AI自由策划']=bool(config.get('AI自由策划'))
        job['复刻参考原秒数']=reference_duration
        job['复刻模式']=bool(reference)
        job['保留全文自动延长']=False
        job['字幕按预算精简']=bool(reference and provider=='豆包API')
        job['生成后AI剪辑']=provider=='豆包API'
        job['复刻帧上传方式']=config.get('复刻帧上传方式','自动')
        job['生成模型最多参考图']=int(config.get('生成模型最多参考图',9))
        job['Seed规范版本']='seedance-product-budget-v4'
        job['DeepSeek安排时长']=model_duration
        if provider=='RunningHub':job['提示词生成方式']='DeepSeek API';job['DeepSeek安排时长']=not bool(reference);job['指定秒数']=requested if reference else None
        if config.get('固定提示词直出') and provider=='RunningHub':
            # New H3 versions use API planning; old full-text files remain untouched.
            job['旧全文提示词仅供参考']=config.get('全文固定提示词文件')
            job['提示词策略']='DeepSeek API生成20–30秒完整分镜和专业提示词'
        if provider in ('豆包API','豆包网页登录'):
            from doubao_skill import snapshot
            job['豆包策划Skill']=snapshot(home,batch)
        if user_idea and user_idea.strip():
            job['用户想法']=user_idea.strip()
            (batch/'本次用户想法.txt').write_text(user_idea.strip(),encoding='utf-8')
        if not job.get('无音频模式'):
            from ref_audio import choose_random as choose_ref_audio,stage_for_batch as stage_ref_audio
            chosen_audio=choose_ref_audio(home,config)
            if chosen_audio:
                staged_audio=stage_ref_audio(chosen_audio,batch)
                job['参考音频']=str(staged_audio)
                job['参考音频原名']=chosen_audio.name
        save(batch/'创作任务.json',job)
        if provider=='豆包API':
            from seedance_2 import RULES
            (batch/'Seedance2固定规范.txt').write_text(RULES,encoding='utf-8')
        save(batch/'记录.json',{'产品':job['产品'],'平台':job['平台'],'来源及许可':'用户图片及选填视频，仅用于创意参考；对比对象是生成版本','原片':{**({str(source.relative_to(batch)):str(reference)} if source else {}),**{str(Path(p).relative_to(batch)):str(images[i]) for i,p in enumerate(assets)}},'生成方式':'想法创作' if (user_idea and user_idea.strip()) else '一键创作','版本编号':number})
        index.append(str(batch));save(root/'创作版本索引.json',index)
        update_queue(root,job['identity'],批次=str(batch),源文件=f'V{number:03} · '+(reference.name if reference else ('想法创作' if (user_idea and user_idea.strip()) else '图片创作')),状态='等待创作',创建时间=job['创建时间'],DeepSeek状态='等待DeepSeek API策划' if provider=='RunningHub' else '等待策划')
        config['创作参考视频']=str(reference) if reference else ''
        if not doubao_rows and not h3_image_map:config['创作参考图片']=[str(p) for p in images]
        if not preserve_brief:config['创作要求']=brief
        save(home/'自动工作.local.json',config)
    return batch


def image_content(path,label):
    from PIL import Image,ImageOps
    with Image.open(path) as image:
        image=ImageOps.contain(image.convert('RGB'),(960,960));data=io.BytesIO();image.save(data,format='JPEG',quality=82)
    return [{'type':'text','text':label},{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(data.getvalue()).decode()}}]


def sample_sheet(path,target,count=24):
    import studio as s
    from PIL import Image,ImageOps,ImageDraw
    duration,_=s.probe(Path(path));sheet=Image.new('RGB',(960,math.ceil(count/4)*240),'#121a16');draw=ImageDraw.Draw(sheet);times=[]
    for i in range(count):
        at=duration*(i+.5)/count;frame=target.parent/(target.stem+f'_{i}.png');s.frame(Path(path),at,frame)
        with Image.open(frame) as image:tile=ImageOps.contain(image.convert('RGB'),(240,215))
        x,y=(i%4)*240,(i//4)*240;sheet.paste(tile,(x+(240-tile.width)//2,y));draw.text((x+5,y+218),f'{at:.2f}s',fill='white');times.append(round(at,3))
    sheet.save(target);return duration,times


def ask(content,instruction,usage_dir):
    from urllib.error import HTTPError,URLError
    import ai_client
    try:
        text=ai_client.chat_completion([{'role':'system','content':instruction},{'role':'user','content':content}],temperature=0.7,max_tokens=10000,timeout=180).strip()
    except HTTPError as error:raise ValueError(f'AI 接口请求失败（HTTP {error.code}），请检查 {ai_client.current_provider()} 密钥与余额。') from None
    except (URLError,TimeoutError):raise ValueError(f'{ai_client.current_provider()} 网络失败，请检查后重试。') from None
    if text.startswith('```'):text=re.sub(r'^```(?:json)?\s*|\s*```$','',text)
    try:return json.loads(text)
    except json.JSONDecodeError:raise ValueError('DeepSeek 返回的JSON格式异常，未提交视频生成。') from None


def validate_plan(plan,previous=None,requested=None):
    if not isinstance(plan,dict):raise ValueError('策划格式异常。')
    duration=plan.get('duration');shots=plan.get('shots')
    if isinstance(duration,bool) or not isinstance(duration,(float,int)) or not math.isfinite(duration) or not 1<=duration<=30:raise ValueError('创作时长须为1–30秒。')
    if not isinstance(shots,list) or not 1<=len(shots)<=30:raise ValueError('镜头数量异常。')
    for field in ['background','hook','rationale']:
        if not isinstance(plan.get(field),str) or not plan[field].strip():raise ValueError('缺少策划字段：'+field)
    cursor=0.;spoken=''
    for shot in shots:
        a,b=shot.get('start'),shot.get('end')
        if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in [a,b]):raise ValueError('镜头时间格式异常。')
        if abs(a-cursor)>.05 or not a<b<=duration+.05 or b-a<.5:raise ValueError('镜头时间轴不连续或过短。')
        for name in ['visual','voiceover']:
            if not isinstance(shot.get(name),str):raise ValueError('镜头内容格式异常。')
        voice=shot['voiceover']
        spoken+=voice;cursor=b
    if abs(cursor-duration)>.05:raise ValueError('镜头未覆盖完整时长。')
    if re.search(r'绝对|百分百|永久|不伤手|全网最低|最锋利|保证不|包治',spoken):raise ValueError('口播含未经确认的绝对化承诺。')
    if any(x in json.dumps(plan,ensure_ascii=False) for x in ['<d>','</d>','【']):raise ValueError('策划含控制标签或占位符。')
    if requested is not None and abs(duration-requested)>.05:
        scale=float(requested)/float(duration)
        cur=0.0
        for idx,s in enumerate(shots):
            s['start']=round(cur,3)
            cur=float(requested) if idx==len(shots)-1 else round(float(s['end'])*scale,3)
            s['end']=cur
        plan['duration']=int(requested) if abs(requested-round(requested))<1e-6 else round(float(requested),3)
    if previous and requested is None and abs(duration-float(previous.get('duration',-100)))<.5:raise ValueError('新版本时长与上一版相同，请调整后重试。')
    if previous and plan['background'].strip()==previous.get('background','').strip():raise ValueError('新版本场景与上一版相同，请调整后重试。')
    return plan


def plan_version(batch):
    batch=Path(batch);job=read(batch/'创作任务.json');guide=(batch/'固定产品动作基线.txt').read_text('utf-8');folder=batch/'H3参考包';folder.mkdir(exist_ok=True)
    # Always use Gemini/GPT/Claude via ai_client.py with each product's own 120-set prompt pool.
    if False and not job.get('优化反馈') and not job.get('参考视频'):
        from local_presets import build_plan
        plan=build_plan(batch,job)
        save(batch/'创作策划.json',plan)
        save(batch/'策划来源.json',{'方式':'本地固定随机词库（免DeepSeek）','时间':time.time()})
        return plan
    if job.get('视频生成渠道')=='豆包API' and job.get('参考视频') and job.get('字幕按预算精简') and not job.get('豆包长片总秒') and not job.get('无音频模式'):
        from reference_subtitles import ensure
        from seed_locked_script import plan as plan_locked_script
        plan=plan_locked_script(batch,job,ensure(batch))['segments'][0]
        save(batch/'创作策划.json',plan)
        return plan
    h3_web=False  # H3 now uses DeepSeek API
    planner_ask=ask
    if job.get('视频生成渠道','RunningHub')=='RunningHub':
        job=dict(job,指定秒数=job.get('指定秒数') if job.get('参考视频') else None,DeepSeek安排时长=not bool(job.get('参考视频')),固定提示词直出=False)
    if job.get('固定提示词直出') and not h3_web:
        plan=read(batch/'全文固定策划.json')
        validate_plan(plan,None,job.get('指定秒数'))
        from narration_sync import validate,bindings
        validate(plan)
        save(batch/'创作策划.json',plan)
        save(batch/'食材与口播绑定表.json',bindings(plan))
        save(batch/'策划来源.json',{'方式':'全文固定，未调用DeepSeek','时间':time.time()})
        return plan
    reference=folder/'视频参考宫格.png';duration=None;times=[]
    if job.get('参考视频'):duration,times=sample_sheet(job['参考视频'],reference,32)
    content=[{'type':'text','text':json.dumps({'创意要求':job['创意要求'],'参考时长':duration,'参考帧时间':times,'固定产品动作基线':guide.split('summary:',1)[0]+'\nPhysical action rules:\n'+guide.split('Physical action rules:',1)[1].split('overall_soundscape:',1)[0],'优化反馈':job['优化反馈'],'要求':('参考视频仅提供节奏与动作证据；有固定策划时不改场景、时长或动作骨架。' if job.get('参考视频') else '仅有静物图片参考，没有对标视频。有固定策划时只写对应口播；无固定策划时建立简单可复用分镜，不得声称看过原视频。')},ensure_ascii=False)}]
    for i,p in enumerate(job['图片'],1):content+=image_content(p,'静物/产品身份参考图 '+str(i))
    if job.get('图片映射'):
        if job.get('视频生成渠道') in ('豆包API','豆包网页登录') and len(job.get('图片',[]))==1:
            content.append({'type':'text','text':'本次仅上传1张产品参考图（Picture 1），visual中只允许使用 Picture 1 作为产品，其余食材与场景文生：'+json.dumps(job['图片映射'],ensure_ascii=False)})
        else:
            content.append({'type':'text','text':'本次实际上传图片的严格编号映射（visual中必须使用对应 Picture N 编号，且只能演示这些实际提供的果蔬/食材，严禁引用未提供的食材或超出编号）：'+json.dumps(job['图片映射'],ensure_ascii=False)})
    if job.get('九图模式'):content.append({'type':'text','text':'本次实际9图编号映射（只使用这些果蔬，不可使用未抽中的）：'+json.dumps(read(batch/'九图映射.json'),ensure_ascii=False)})
    if job.get('九图模式'):content.append({'type':'text','text':'固定分镜模板（除本次映射替换食材和增加中文口播外，保持其时间、场景及动作安排）：'+guide})
    if job.get('参考视频'):content+=image_content(reference,'参考视频按时间顺序的12帧，只作策划参考；成片验收不与它比较。')
    previous=read(Path(job['基线版本'])/'创作策划.json',None) if job.get('基线版本') else None
    if not previous and job.get('基线版本'):
        baseline=Path(job['基线版本']);info=read(baseline/'记录.json',{});scene=read(baseline/'模型生成背景口播.json',{});previous={'duration':info.get('目标秒',-100),'background':scene.get('background',''),'说明':'已完成版本，可能没有结构化策划'}
    if previous:content.append({'type':'text','text':'上一版策划供核对，不要求改变场景或时长；本次固定策划优先：'+json.dumps(previous,ensure_ascii=False)})
    if job.get('优化父版'):
        parent=Path(job['优化父版'])
        p_file=next((x for x in (parent/'实际发送提示词.txt',parent/'H3参考包/本视频专属提示词.txt') if x.is_file()),None)
        if p_file:content.append({'type':'text','text':'被优化版本的实际提示词：'+p_file.read_text('utf-8')})
    from deepseek_creative_rules import BASE,bounds as narration_bounds
    video_type=job.get('视频类型','功能演示')
    instruction=BASE+' 当前视频类型：'+video_type+'。'
    if video_type=='达人开箱视频':
        instruction+=' 【达人开箱视频专属风格（高优先）】采用真实生活达人开箱测评视角：自然居家明亮桌面与真实日光、轻手持第一人称/近中景镜头。首镜（0–3/4秒）展示达人双手打开快递盒/包装盒并取出 <Picture 1> 完整产品，自然露出产品细节与质感（严格保持 <Picture 1> 产品外观、颜色、比例、结构完全不变，包装盒简洁无虚假大字/水印）；中段直接把产品拿到桌面实测核心真实功能（如削皮器实测削果蔬、其他产品实测其真实用途），动作干脆真实、结果清晰可见；末镜双手端正持完整 <Picture 1> 产品做远景/中景种草收尾。若有声模式，口播采用真实达人开箱分享口吻（如“刚拆箱就试了下…”“实测一下…”），绝不夸张承诺；若无音频模式则全片保持纯画面静音。'
    if job.get('九图模式'):
        instruction+=' 九图模式：按当前图片映射使用6种果蔬，Picture8酒瓶、Picture9原Logo；不加入未抽中的果蔬。首次分镜以本次指定时长为准：开头至少2秒产品展示，完整开瓶至少4秒，结尾至少2秒，其余时长分给六种果蔬且每种至少2秒。不得强制30秒。已有本次固定策划则逐字沿用其时间轴和画面，不重新设计。旧模板No speech被全程中文口播覆盖。'
    if job.get('指定秒数') is not None:
        instruction+=f' 用户已指定本版总时长为{job["指定秒数"]}秒，必须精确遵守；可与上一版相同，不得为求差异修改总时长。按此时长优化镜头及口播，不强塞长句。'
    if job.get('视频生成渠道') in ('豆包API','豆包网页登录'):
        from seedance_2 import RULES
        from doubao_skill import planning_rules
        instruction+=planning_rules(batch)
        prod_str=str(job.get('产品',''))+' '+str(job.get('产品分类',''))
        prod_key='剪刀' if '剪' in prod_str else ('蒸盘' if '蒸' in prod_str else '削皮刀')
        seed_tpl=Path(__file__).resolve().parent/'固定基线'/f'Seed{"视频复刻" if job.get("参考视频") else "纯图片"}_{prod_key}.txt'
        if seed_tpl.is_file():
            instruction+=f'\n【{seed_tpl.stem}（高优先）】\n'+seed_tpl.read_text('utf-8')
        elif job.get('参考视频'):
            rep_file=Path(__file__).resolve().parent/'固定基线/达人复刻_豆包API固定提示词.txt'
            if rep_file.is_file():
                instruction+='\n【专属复刻视频固定提示词（已上传参考视频抽帧图与素材图，严格按此复刻节奏、景别与口播）】\n'+rep_file.read_text('utf-8')
        else:
            img_file=Path(__file__).resolve().parent/'固定基线/纯图片创作_豆包API固定提示词.txt'
            if img_file.is_file():
                instruction+='\n【纯上传图片固定提示词（跟H3一致，加快节奏 + 欢快背景音乐）】\n'+img_file.read_text('utf-8')
        mapped_rows=job.get('图片映射') or []
        extra_mapped=[r for r in mapped_rows if r.get('角色')!='产品']
        if len(job.get('图片',[]))>1 and extra_mapped:
            mapped_desc='、'.join(f'Picture {r["图片编号"]}={r["名称"]}({r.get("英文",r["名称"])})' for r in extra_mapped)
            img_instruction=f' 本次豆包与H3一样随机抽取并上传了多张参考图（Picture 1为产品主体，{mapped_desc}）。分镜visual中必须按编号引用对应的 Picture 1–Picture {len(job["图片"])} 演示这些抽中的果蔬/食材，严禁引用超出{len(job["图片"])}的图片编号；末尾保留完整产品展示。'
        else:
            peeler_extra=' 削皮器演示必须包含甘蔗（sugarcane）、西瓜（watermelon）、哈密瓜（Hami melon）这类大个硬皮果蔬，突出轻松削硬皮的视觉冲击力，果蔬全部文生。' if '削皮' in str(job.get('产品','')) else ' 其他食材与演示对象全部通过文字描述文生，符合当前产品真实用途。'
            img_instruction=' 本次豆包渠道仅上传1张产品参考图（Picture 1），不上传水果/食材/Logo参考图；所有水果、食材与场景均通过文字描述直接文生，visual中只可引用Picture 1作为产品，严禁出现Picture 2/Picture 3等不存在的图片编号。'+peeler_extra
        instruction+=' 当前模型Seedance 2.0，只允许4–15整数秒；当前指定秒数优先。14秒时恰好7镜每镜2秒，15秒时5–7镜每镜2–3秒。原基线30秒时间表不适用，仅保留产品身份与物理动作。'+img_instruction+' 按时长选少量动作完整演示，每镜至少2秒，不能保留旧模板单镜4秒以上的规则。'+RULES
    if job.get('H3结构约束版本'):
        from h3_product_rules import RULES
        instruction+=' 以下H3产品结构约束固定不变，分镜不得违背：'+RULES
    from narration_sync import RULES as sync_rules
    from video_style import PLANNING
    instruction+=' '+PLANNING
    from h3_product_rules import applies as is_peeler
    if job.get('视频生成渠道','RunningHub')=='RunningHub' and is_peeler(guide):
        from reference_learning import PLANNING as learned_planning
        instruction+=' '+learned_planning
    instruction+=' '+sync_rules
    from event_sync import PLANNING as event_rules
    instruction+=' '+event_rules
    instruction+=' 本版口播表达方向：'+job.get('口播表达方向','自然厨房分享')+'。开头和结尾都必须重新写，不复用示例台词；后段只讲此刻可见的功能和产品优点，不继续报已离开画面的食材。'
    if previous:
        tail=[{'start':x.get('start'),'台词':x.get('voiceover','')} for x in previous.get('shots',[])[-2:]]
        content.append({'type':'text','text':'上一版后段口播，仅用于避免整句照抄，不是本次台词：'+json.dumps(tail,ensure_ascii=False)})
    from fixed_creative_plan import target,RULES as fixed_rules
    fixed_target=None if job.get('AI自由策划') or job.get('视频生成渠道','RunningHub') in ('RunningHub','豆包API','豆包网页登录') else target(batch,job)
    h3_direction=job.get('视频生成渠道','RunningHub')=='RunningHub'
    if h3_direction:
        from h3_shot_direction import direct,PLANNING as camera_rules,DETAILS as detail_rules
        if fixed_target:fixed_target=direct(fixed_target,guide)
        instruction+=' '+camera_rules+' '+detail_rules
        instruction+=' H3旧固定提示词仅作参考，不逐字照抄口播、不锁死原分镜；本版必须重新设计自然口播和分镜。保留产品身份和动作规则，结合本次素材说什么削什么。先写每镜6–9字的短句，严格一果一镜，按整数秒分配时长（总时长15–18秒、4–5镜，末镜3–4秒纯产品展示不含果蔬）。不要在visual内另写绝对时间或第二份台词。' 
    if not job.get('AI自由策划') and not h3_direction:instruction+=' '+fixed_rules
    if job.get('AI自由策划'):
        instruction+=' 本次取消旧固定分镜与台词要求：只保留当前产品身份、正确结构、图片编号和用户明确要求。重新写本次背景、分镜与口播，不需要逐字返回旧模板。动作简单、接触可见、正常速度，保持快节奏，正确镜头不无故大幅改动。'
    if job.get('DeepSeek安排时长'):
        instruction+=' 本次总时长由你在20到30整数秒内随机选择（例如22秒、25秒、28秒），安排干净的整秒镜头，严格一果/一物一镜，末镜3–4秒纯产品展示不含任何食材。明确返回整数duration；不要返回范围或小数时间。'
    if fixed_target:content.append({'type':'text','text':'本次固定策划，食材已轮换，只填口播，不更改其他镜头字段：'+json.dumps(fixed_target,ensure_ascii=False)})
    if fixed_target:content.append({'type':'text','text':'当前每镜口播字数范围：'+json.dumps(narration_bounds(fixed_target),ensure_ascii=False)})
    from voiceover_patch import INSTRUCTION as patch_instruction,merge as merge_voiceovers,warnings as voice_warnings
    if fixed_target:instruction+=' '+patch_instruction
    from planning_contract import rules as contract_rules,validate as validate_contract
    instruction+='\n'+contract_rules(job.get('视频生成渠道','RunningHub'),job.get('九图模式',False))
    if h3_direction:
        from h3_api_reference import load_reference
        pinned_reference,reference_version=load_reference()
        instruction+='\n【已固定的最新H3 API参考，优先于旧示例】\n'+pinned_reference
        save(batch/'API固定参考版本.json',reference_version)
        (batch/'API固定提示词参考.txt').write_text(pinned_reference,encoding='utf-8')
    if h3_direction and fixed_target:
        from h3_shot_direction import writing_windows
        content.append({'type':'text','text':'本次H3实际口播窗口及字数上限（优先于旧建议）：'+json.dumps(writing_windows(fixed_target),ensure_ascii=False)})
    if h3_direction:
        content.append({'type':'text','text':'完整产品提示模板，作为产品身份和动作依据：\n'+guide})
        prod_str=str(job.get('产品',''))+' '+str(job.get('产品分类',''))
        prod_key='剪刀' if '剪' in prod_str else ('蒸盘' if '蒸' in prod_str else '削皮刀')
        h3_tpl=Path(__file__).resolve().parent/'固定基线'/f'H3{"视频复刻" if job.get("参考视频") else "纯图片"}_{prod_key}.txt'
        if h3_tpl.is_file():
            instruction+=f'\n【{h3_tpl.stem}（高优先）】\n'+h3_tpl.read_text('utf-8')
    save(batch/('ChatGPT策划输入快照.json' if h3_web else 'DeepSeek策划输入快照.json'),{'system':instruction,'文字输入':[x for x in content if x.get('type')=='text'],'图片数量':sum(x.get('type')=='image_url' for x in content)})
    instruction+='\n当前产品功能限制优先于通用削皮和开瓶示例：'+job.get('创作功能规则','')
    if job.get('用户想法'):
        instruction+='\n【本次用户核心想法（在不违背产品结构和安全规则的前提下必须优先落实到场景、分镜和口播中）】：'+job['用户想法']
    instruction+='\n全产品高同步口播规范：每版重新写自然表达，不照抄模板。H3必须优先保证音画严密同步：默认15–18整数秒、4–5个整秒镜头（每镜3–4秒），严格一果一镜（绝不把同一种果蔬拆成连续多镜），每个果蔬镜头口播6–9汉字且必须明确说出该果蔬名称，末镜3–4秒纯产品展示不含任何果蔬。豆包按14秒7镜（每镜2秒）独立设计，不套用H3时间轴。展示什么说什么，切到下一果蔬前必须读完上一句。'
    instruction+='\n'+'【最高优先级：音频不能乱，音画必须对应】全片仅一个稳定的普通话说话人、一条口播音轨；音色、语速、音量保持一致，不出现第二人声、叠音、回声、杂乱对白或模型临时添加的句子。只读每镜voiceover一次，不读hook、标题、编号、时间和场景说明，不重复整句、跳句、漏句、乱序或把后段台词放到开头。完整脚本按顺序贯穿全片，每句话必须在当前画面对应的时间窗内自然读完。说什么就展示什么、削什么；画面先建立当前对象再说名称，上一句读完再换对象；水果画面不能讲酒瓶，蒸盘不能套用削皮台词。真人可见说话时嘴型对应当前台词，操作特写允许同一人连续画外解说，不能同时叠加另一解说声音。快节奏来自有效动作与干净切镜，不能单独加速口播或画面，不拖音、不抢读、不跨镜补读。时间不足先重新分配镜头，不自动删掉用户要求的完整口播。BGM轻快无歌词且低于人声，口播时压低，不能出现歌词或喧宾夺主的鼓点；动作声只在真实接触时出现一次。末句自然结束，留短音乐尾声，不截断尾音。以上是生成要求，仍需核对成片实际音轨，不能仅凭提示词宣称同步通过。'
    silent_mode=bool(job.get('无音频模式'))
    if silent_mode:
        instruction+='\n【无音频纯画面模式（最高优先级，覆盖一切口播与配乐要求）】本视频为纯画面无声素材，音频将由用户后期自行配音！全片不要任何口播、配音、人声、对白、背景音乐或字幕。每个镜头的 voiceover 字段必须全部返回空字符串 ""；hook 字段只写一句简短的视觉画面开场说明（不朗读）。把 100% 精力放在高清、连贯、物理真实的产品展示与削皮/操作画面分镜上。'
    instruction+=' 本次实际上传图片总数为'+str(len(job.get('图片',[])))+'。产品和Logo以subject_definitions为准；未上传参考图的食材只用文字描述，不得编造Picture编号。Logo图不得当作食材图。当前不是笑脸削皮器时，禁止写小眼孔、笑脸孔或削皮刀专属结构。'
    if job.get('参考视频'):
        instruction+=' 本次是视频复刻：已提供参考视频时间采样，请按其可见动作先后、景别与节奏设计当前产品版本，替换产品身份；不要退回与参考无关的默认演示。图片编号仅指实际产品/素材图，视频采样不是新增Picture编号。短片压缩到当前指定时长，保留完成动作，不要求照搬原片长度。'
    if job.get('视频生成渠道') in ('豆包API','豆包网页登录'):
        from seedance_prompt_rules import rules as seed_rules
        instruction+='\n最高优先级Seedance独立规范：\n'+seed_rules(job)
        from seed_h3_reference import load as load_h3_product_reference
        content.append({'type':'text','text':load_h3_product_reference(batch,job)})
        instruction+=' 采用H3产品固定模板作参考的方法；按Seed规则重新设计，不复制模板原时间和台词。'
    if job.get('参考视频'):
        from reference_remake import RULES as remake_rules
        instruction+='\n'+remake_rules+' 本次目标'+str(job.get('指定秒数'))+'秒（模型按整数秒生成）。'
    original_subtitles=''
    if job.get('参考视频') and not silent_mode:
        from reference_subtitles import ensure,instruction as subtitle_instruction
        original_subtitles=ensure(batch)
        instruction+='\n'+subtitle_instruction(original_subtitles)
    from commerce_script_formulas import instruction as commerce_instruction
    instruction+='\n'+commerce_instruction(batch,job)
    draft=planner_ask(content,instruction,batch/'费用')
    save(batch/'创作策划_模型原始返回.json',draft)
    def checked(value):
        value=merge_voiceovers(value,fixed_target)
        if silent_mode and isinstance(value,dict) and isinstance(value.get('shots'),list):
            for _s in value['shots']:
                if isinstance(_s,dict):_s['voiceover']=''
        if h3_direction and not h3_web and not job.get('参考视频'):
            from h3_shot_direction import direct,fit_narration,validate as validate_direction
            original_value=value
            value=fit_narration(direct(value,guide))
            save(batch/'台词保留与时长调整.json',{'原时长':original_value.get('duration'),'调整后时长':value['duration'],'台词保持原文':True,'调整后镜头':value['shots']})
            if not silent_mode:validate_direction(value)
        if h3_web and not silent_mode:
            from h3_shot_direction import validate as validate_direction
            validate_direction(value)
        from h3_media_contract import validate_picture_tags
        validate_picture_tags(json.dumps(value,ensure_ascii=False),len(job.get('图片',[])))
        validate_contract(value,job.get('视频生成渠道','RunningHub'))
        validate_plan(value,None,value['duration'] if h3_direction and not job.get('参考视频') else job.get('指定秒数'))
        if job.get('DeepSeek安排时长') and (not 12<=value['duration']<=30 or value['duration']!=int(value['duration'])):raise ValueError('H3策划需选择12–30整数秒（建议15–18秒）。')
        if h3_direction and job.get('图片映射'):
            from narration_sync import FOODS
            max_pic=len(job['图片'])
            pic_to_food={r['图片编号']:r['名称'] for r in job['图片映射'] if r.get('角色')=='果蔬'}
            prev_food=None
            for idx,shot in enumerate(value['shots'],1):
                vis=shot.get('visual','');vo=shot.get('voiceover','')
                for m in re.finditer(r'Picture\s+(\d+)',vis,re.I):
                    num=int(m.group(1))
                    if num<1 or num>max_pic:raise ValueError(f'镜头{idx}引用了不存在的图片编号 Picture {num}（本次仅有1–{max_pic}）。')
                    mapped_food=pic_to_food.get(num)
                    if mapped_food and not re.search(FOODS.get(mapped_food,mapped_food),vis,re.I):
                        raise ValueError(f'镜头{idx}引用了 Picture {num}（{mapped_food}），但画面未写出{mapped_food}，请严格按图片映射编写。')
                vis_foods=[name for name,pat in FOODS.items() if re.search(pat,vis,re.I)]
                if idx==len(value['shots']) and vis_foods:
                    raise ValueError('最后一镜为纯产品展示，画面不能再出现任何果蔬。')
                if pic_to_food and len(vis_foods)==1 and idx<len(value['shots']):
                    cur_food=vis_foods[0]
                    if cur_food==prev_food:
                        raise ValueError(f'镜头{idx}与上一镜重复削同一种果蔬（{cur_food}），H3必须一果一镜，请把每种果蔬合并为1个3–4秒镜头，防止模型跳句导致音画错位。')
                    if not silent_mode and cur_food not in vo:
                        raise ValueError(f'镜头{idx}正在削{cur_food}，为确保H3音画绑定，本镜口播必须明确包含“{cur_food}”名称。')
                    prev_food=cur_food
                else:
                    prev_food=None
        from fixed_creative_plan import check
        check(value,fixed_target,silent=silent_mode)
        if not silent_mode:
            from narration_sync import validate as validate_sync
            validate_sync(value)
            from event_sync import validate as validate_events
            validate_events(value)
        if not silent_mode and previous and not job.get('优化反馈'):
            for current,old in zip(value['shots'][-2:],previous.get('shots',[])[-2:]):
                normalized=lambda text:re.sub(r'[^\u4e00-\u9fffA-Za-z0-9]','',text)
                if normalized(current['voiceover']) and normalized(current['voiceover'])==normalized(old.get('voiceover','')):raise ValueError('后段口播请重新写：收尾不能整句复用上一版，画面不变。')
        if '不得出现酒瓶' in (job.get('创作功能规则','')+job.get('创作要求','')) or '削皮' in str(job.get('产品','')):
            for shot in value['shots']:
                if re.search(r'bottle|crown.?cap|opener|酒瓶|瓶盖|开瓶|开盖|撬盖',shot.get('visual','')+' '+shot.get('voiceover',''),re.I):
                    raise ValueError('当前产品禁止出现酒瓶、瓶盖或开瓶动作/台词，请删除所有酒瓶相关镜头和口播，仅演示削皮。')
        if job.get('视频生成渠道') in ('豆包API','豆包网页登录'):
            from seedance_2 import validate_shots
            validate_shots(value)
            if job.get('图片映射'):
                from narration_sync import FOODS
                max_pic=len(job['图片'])
                pic_to_food={r['图片编号']:r['名称'] for r in job['图片映射'] if r.get('角色')=='果蔬'}
                for idx,shot in enumerate(value['shots'],1):
                    vis=shot.get('visual','')
                    for m in re.finditer(r'(?:Picture|图片)\s*(\d+)',vis,re.I):
                        num=int(m.group(1))
                        if num<1 or num>max_pic:
                            raise ValueError(f'镜头{idx}引用了不存在的图片编号 Picture {num}（本次仅有1–{max_pic}）。')
                        mapped_food=pic_to_food.get(num)
                        if mapped_food and not re.search(FOODS.get(mapped_food,mapped_food),vis,re.I):
                            raise ValueError(f'镜头{idx}引用了 Picture {num}（{mapped_food}），但画面未写出{mapped_food}，请严格按图片映射编写。')
        if job.get('九图模式'):
            if value['shots'][0]['start']!=0 or value['shots'][0]['end']>3.05 or not value['shots'][0]['voiceover'].strip():raise ValueError('九图版必须有0–3秒开场口播。')
            selected=read(batch/'九图映射.json');combined=' '.join(x['visual'].lower() for x in value['shots'])
            for row in selected:
                if row['角色']=='果蔬' and row['英文'].lower() not in combined:raise ValueError('策划缺少本次抽中的果蔬：'+row['名称'])
        if job.get('视频生成渠道','RunningHub')=='RunningHub' and 'Two or three strokes per ingredient are allowed' in guide:validate_multi_actions(value)
        if original_subtitles:
            from reference_subtitles import check_dialogue
            # Allow natural phrasing based on extracted frame subtitles without hard-blocking on 1-char OCR differences.
            pass
        return value
    try:plan=checked(draft)
    except ValueError as error:
        save(batch/'创作策划_校验失败.json',{'错误':str(error),'时间':time.time()})
        # A single bounded repair. Preserve identity/action constraints and save evidence.
        bounds=narration_bounds(fixed_target or draft)
        repair_content=content+[{'type':'text','text':'必须逐镜检查全部台词，不只改首条报错。硬上限为floor(每镜秒数×5)，不计标点。建议字数范围：'+json.dumps(bounds,ensure_ascii=False)+'。上一份策划未通过校验：'+str(error)+'。仅修正不合格字段，按镜头顺序使用数值start/end，从0秒连续到duration，不允许重叠、空档或少于0.5秒的镜头。保持正常语速与食材口播对应；豆包每镜至少2秒。上一份JSON：'+json.dumps(draft,ensure_ascii=False)}]
        fixed=planner_ask(repair_content,instruction+' 这是一次纠错，不扩展创意。'+(patch_instruction if fixed_target else '返回修正后的完整策划JSON。'),batch/'费用')
        save(batch/'创作策划_纠错返回.json',fixed)
        plan=checked(fixed)
    from narration_sync import bindings
    save(batch/'食材与口播绑定表.json',bindings(plan))
    save(batch/'口播字数提醒.json',voice_warnings(plan))
    from fixed_creative_plan import persist
    if not job.get('AI自由策划') and not h3_direction:persist(job,plan)
    if h3_web:save(batch/'策划来源.json',{'方式':'ChatGPT网页','时间':time.time()})
    save(batch/'创作策划.json',plan);return plan


def validate_multi_actions(plan):
    foods=[(r'冬瓜',r'winter melon|wax gourd'),(r'西瓜',r'watermelon'),(r'哈密瓜',r'hami melon|cantaloupe|muskmelon'),(r'南瓜',r'pumpkin')]
    seen=set();opening=False
    for shot in plan['shots']:
        visual=shot['visual'].lower();voice=shot['voiceover']
        for chinese,english in foods:
            if re.search(chinese,voice) and not re.search(english,visual):raise ValueError('口播与食材画面不对应：'+voice)
            if re.search(english,visual) and re.search(r'peel|stroke|scrap',visual):seen.add(chinese)
        if re.search(r'开瓶|瓶盖|撬',voice) and not re.search(r'bottle|crown.cap',visual):raise ValueError('开瓶口播没有对应开瓶画面。')
        if re.search(r'bottle|crown.cap',visual) and re.search(r'\blever(?:ing)?\b|\bpry(?:ing)?\b|hooks? under|engag(?:e|es|ing).*cap|cap.*lifts? free',visual):
            if shot['end']-shot['start']<4:raise ValueError('撬瓶盖镜头不足4秒，未提交。')
            if not re.search(r'smile|mouth',visual):raise ValueError('开瓶必须明确用笑脸开口，未提交。')
            opening=True
    if len(seen)<2:raise ValueError('本版要求至少两种瓜的削皮镜头，未提交。')
    if not opening:raise ValueError('缺少笑脸开口撬瓶盖镜头，未提交。')


def render(guide,plan,has_video=True,has_ref_audio=False,silent=False):
    from subtitle_policy import enforce
    if 'subject_definitions:' not in guide or 'Physical action rules:' not in guide:raise ValueError('固定基线缺少产品定义或动作规则。')
    identity=guide.split('summary:',1)[0]
    # Replace stale image-role definitions from older sheets, keep the actual Subject definitions literal.
    positions=[identity.find(x) for x in ['Picture 2 is a single','Picture 2 contains static','Pictures 3 onward'] if x in identity]
    if positions:identity=identity[:min(positions)]
    physical=guide.split('Physical action rules:',1)[1].split('overall_soundscape:',1)[0].strip()
    # Guard appended to the baseline is rendered once below, never inside legacy physical prose.
    physical=physical.split('H3固定削皮器结构约束',1)[0].strip()
    from h3_product_rules import applies,RULES
    if applies(guide):physical=RULES
    def _tag_pics(text):
        return re.sub(r'(?<!<)\bPicture\s+(\d+)\b(?!>)',r'<Picture \1>',text)
    def _fmt_sec(v):
        v=float(v)
        return str(int(v)) if abs(v-round(v))<1e-6 else f'{v:g}'
    role=('The last image is a video-derived chronological contact sheet for action rhythm.' if has_video else 'All images are static identity references only; never render grids, labels, arrows, or duplicate tools.')
    audio_ref_note=('\nAudio reference role:\n<Audio 1> is a voice timbre reference ONLY for the single adult Mandarin female speaker. NEVER repeat, echo, or read the words inside <Audio 1> (such as "本视频为AI合成，仅供参考"). Speak ONLY the tagged <d>[Chinese] ...</d> lines below once, in exact shot order.' if (has_ref_audio and not silent) else '')
    parts=[_tag_pics(identity.strip()),'Reference image roles:\n<Picture 1> is the product identity. Other pictures follow subject_definitions and the actual supplied mapping. A logo image is branding only, never produce. '+role+' Use ONLY the <Picture N> fruit explicitly named in each shot.'+audio_ref_note,f'summary:\nExactly {_fmt_sec(plan["duration"])} seconds, vertical 9:16 realistic kitchen demonstration'+(' (visual only, completely silent, no audio)' if silent else '')+'. '+plan['background'],'detailed_description:']
    for i,shot in enumerate(plan['shots'],1):
        visual=shot['visual']
        # Contact instruction is global, not repeated in every slot.
        from ingredient_slots import CONTACT
        visual=_tag_pics(visual.replace(CONTACT,'').strip())
        from h3_shot_direction import shot_cue
        cue='' if silent else shot_cue(shot,i==len(plan['shots']))
        line=f'[Shot {i}] {_fmt_sec(shot["start"])}–{_fmt_sec(shot["end"])}s. {visual}'
        if cue:line+='\n'+cue
        if not silent:
            line+=f'\nVoiceover: <d>[Chinese] {shot["voiceover"]}</d>'
        parts.append(line)
    if any(s.get('参考图编号') for s in plan['shots']):
        from ingredient_slots import CONTACT
        parts.append('Peeling contact rule for every ingredient shot:\n'+CONTACT)
    if silent:
        parts+=['Physical action rules:\n'+_tag_pics(physical),'overall_soundscape:\nCompletely silent visual-only video. No speech, no voiceover, no narration, no singing, no dialogue, no background music, no sound effects, and no subtitles. Dedicate 100% quality to smooth, physically accurate product visuals.']
    else:
        voice_anchor='Using the warm Mandarin female voice timbre of <Audio 1>, ' if has_ref_audio else ''
        parts+=['Physical action rules:\n'+_tag_pics(physical),'overall_soundscape:\nMANDATORY SPOKEN MANDARIN VOICEOVER & LIP-SYNC: '+voice_anchor+'a single warm, friendly, conversational real-human Mandarin female narrator speaks EVERY <d>[Chinese] ...</d> line aloud clearly and expressively, with standard intelligible Mandarin pronunciation, crisp accurate words, natural breathing, genuine everyday warmth, and lively pace (zero garbled audio, zero gibberish, zero overlapping voices). Whenever any person appears on camera (face or upper body visible), they MUST be actively speaking aloud with natural mouth and lip movements synchronized word-for-word to the current Mandarin line (NEVER show a silent, closed-mouth, or merely smiling person); during close-up hand-operation shots, the same narrator continues smoothly as off-screen voiceover. NEVER speak metadata, labels, or video-type names such as "产品演示", "功能演示", "口播带货", "剧情种草", "使用教程", "细节展示", or "达人开箱视频". Strictly synchronize each spoken line with its shot and finish cleanly before each cut. Soft realistic tool-contact sounds and light cheerful 120–128 BPM instrumental background music play gently underneath the clear spoken voice.']
        parts.append('non_diegetic_music:\nLight, cheerful 120–128 BPM instrumental background music (warm acoustic plucks and gentle marimba) playing softly underneath the clear Mandarin voiceover, ducking smoothly whenever the narrator speaks.')
    if applies(guide):
        from reference_learning import VISUAL
        parts.append(VISUAL)
    rendered='\n\n'.join(parts)+'\n\nStrict visual & product lock: NEVER alter, deform, bend, warp, duplicate, recolor, add parts to, or replace the single product from <Picture 1> in any frame.'+(' STRICT SCISSORS LOCK: Both the scissors and the food MUST be held in hands during every cut—NEVER place or rest the scissors on the table or cutting board, and NEVER chop/press down like a knife. Every cut MUST be performed by the two sharp metal scissor blades opening wide around the solid food and shearing/closing cleanly through it with one clean drop—NEVER press, bend, or snap food with hands/fingers, and NEVER cut empty air.' if ('剪' in guide or 'scissor' in guide.lower()) else '')+(' STRICT STEAMER LOCK: Strictly follow the three-view reference of <Picture 1> and clearly preserve its exact handleless smooth circular rim (ZERO side handles or ears), THREE concentric stepped rims (三个台阶), shallow wall, and steam holes. On the stove is ONLY one plain black iron wok with this ONE exact handleless silver perforated tray resting flat and flush directly on the wok top edge with ZERO gap around the rim, clean empty stovetop around it.' if ('蒸' in guide or 'steaming tray' in guide.lower()) else '')+' STRICTLY ZERO on-screen subtitles, captions, text overlays, titles, or watermarks anywhere in the video frame (subtitles will be added later in post-production); all narration is audio-only.'
    if '<Picture 9>' in identity:
        rendered+='\nClosing logo exception: reproduce only the original Picture 9 logo as a small static brand mark in the closing frame; preserve glyphs and colors. No other captions, titles or spoken subtitles.\n'
    return rendered


def prepare_graph(batch,plan,prompt):
    batch=Path(batch)
    if read(batch/'创作任务.json',{}).get('视频生成渠道') in ('豆包API','豆包网页登录'):
        from seedance_2 import prompt as seed_prompt,RULES
        folder=batch/'H3参考包';folder.mkdir(exist_ok=True)
        job=read(batch/'创作任务.json')
        if not job.get('固定优胜版') and not job.get('固定提示词直出'):
            guide=(batch/'固定产品动作基线.txt').read_text('utf-8')
            identity=guide.split('summary:',1)[0].split('<Subject 2>',1)[0]
            physical=guide.split('Physical action rules:',1)[1].split('overall_soundscape:',1)[0]
            if job.get('无音频模式'):
                prompt=identity+'\nPhysical action rules:\n'+physical+'\n图片顺序仅作静态参考，不要求每张都入镜。纯画面无音频模式：全片完全静音，无口播、无人声、无背景音乐。\n'+json.dumps(plan,ensure_ascii=False)
            else:
                from narration_sync import contract
                prompt=identity+'\nPhysical action rules:\n'+physical+'\n图片顺序仅作静态参考，不要求每张都入镜。\n'+json.dumps(plan,ensure_ascii=False)+contract(plan)
        (folder/'本视频专属提示词.txt').write_text(prompt if job.get('固定提示词直出') else seed_prompt(prompt),encoding='utf-8')
        (batch/'Seedance2固定规范.txt').write_text(RULES,encoding='utf-8')
        save(batch/'runninghub.local.json',{'provider':'Doubao'})
        return

    batch=Path(batch);job=read(batch/'创作任务.json');folder=batch/'H3参考包';folder.mkdir(exist_ok=True);g=read(batch/'基础工作流.json');images=job.get('固定优胜参考图') or job['图片']+([str(folder/'视频参考宫格.png')] if job.get('参考视频') else [])
    if job.get('九图模式'):images=job['图片']
    if job.get('固定优胜参考图'):
        copied=[]
        for i,path in enumerate(images):
            source=Path(path);target=folder/f'固定优胜参考_{i}{source.suffix.lower()}'
            if not target.exists():shutil.copy2(source,target)
            copied.append(str(target))
        images=copied
    from h3_media_contract import validate_picture_tags
    validate_picture_tags(prompt,len(images))
    if job.get('参考视频'):
        from reference_frame_upload import stage as stage_reference_frames
        images,frame_note,_=stage_reference_frames(batch,job,job.get('固定优胜参考图') or job['图片'])
        prompt+='\n'+frame_note
        if len(images)==1:
            prompt=re.sub(r'<Picture\s*\d+>', '<Picture 1>',prompt)
    nodes=['950'+str(i) for i in range(len(images))]
    ref_audio_path=None if job.get('无音频模式') else (Path(job['参考音频']) if job.get('参考音频') and Path(job['参考音频']).is_file() else None)
    for nid in ['7','14']:
        for name in list(g[nid]['inputs']):
            if name.startswith('ref_images.') or name.startswith('ref_audios.'):del g[nid]['inputs'][name]
        for i,node in enumerate(nodes):g[nid]['inputs']['ref_images.ref_image_'+str(i)]=[node,0]
        if ref_audio_path:
            g[nid]['inputs']['ref_audios.ref_audio_0']=['9600',0]
            g[nid]['inputs']['audio_mode']='native'
            g[nid]['inputs']['prompt_primary_audio_ordinal']=1
        else:
            g[nid]['inputs']['prompt_primary_audio_ordinal']=0
        g[nid]['inputs']['prompt']=prompt
    for nid in list(g):
        if nid.isdigit() and (9500<=int(nid)<=9599 or int(nid)==9600):del g[nid]
    for nid in nodes:g[nid]={'class_type':'LoadImage','inputs':{'image':''}}
    if ref_audio_path:
        g['9600']={'class_type':'LoadAudio','inputs':{'audio':''}}
    g['27']['inputs']['value']=plan['duration'];g['9200']['inputs']['length']=round(plan['duration']*24);g['9201']['inputs']['duration']=plan['duration'];g[job['outputNode']]['inputs']['filename_prefix']=f'小顽意_创作V{job["编号"]}_{plan["duration"]}秒'
    for node in g.values():
        for name in ['noise_seed','seed']:
            if name in node.get('inputs',{}):node['inputs'][name]=secrets.randbits(48)
    save(batch/'生成工作流.json',g)
    prompt_file=folder/'本视频专属提示词.txt';prompt_file.write_text(prompt,encoding='utf-8')
    inputs=[{'nodeId':nid,'fieldName':'image','file':str(Path(p).relative_to(batch))} for nid,p in zip(nodes,images)]
    if ref_audio_path:
        inputs.append({'nodeId':'9600','fieldName':'audio','file':str(ref_audio_path.relative_to(batch))})
    inputs += [{'nodeId':nid,'fieldName':'prompt','textFile':str(prompt_file.relative_to(batch))} for nid in ['7','14']]
    save(batch/'runninghub.local.json',{'host':job['host'],'workflowId':job['workflowId'],'instanceType':job['instanceType'],'outputNode':job['outputNode'],'graphFile':'生成工作流.json','inputs':inputs,'cancelFile':str(Path(job['root'])/'取消请求'/f'{job["identity"]}.json')})
    info=read(batch/'记录.json');info['目标秒']=plan['duration'];save(batch/'记录.json',info)


def inspect_current(batch):
    batch=Path(batch)
    with (batch/'AI单片检查.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('AI正在检查这条成片，请等待完成。')
        latest=read(batch/'AI单片检查最新.json',{})
        if latest and latest.get('检查规范版本')=='audio-visual-v3-topology' and Path(latest['报告']).is_file():return Path(latest['报告'])
        clip=video(batch)
        if not clip:raise ValueError('请先等成片下载完成。')
        folder=batch/'AI单片检查'/str(time.time_ns());folder.mkdir(parents=True)
        duration,times=sample_sheet(clip,folder/'当前成片.png',24)
        content=[{'type':'text','text':f'当前成片时长{duration:.2f}秒，采样时间点{times}。只检查这一条生成视频。'}]
        content+=image_content(folder/'当前成片.png','当前成片连续时间采样')
        job=read(batch/'创作任务.json',{})
        images=job.get('图片',[])
        if not images:
            local=read(batch/'runninghub.local.json',{})
            images=[str(batch/x['file']) for x in local.get('inputs',[]) if 'file' in x][:1]
        for image in images[:1]:content+=image_content(image,'产品身份依据，只核对产品外观')
        # Full-size individual frames avoid losing small blade/cutout defects in a contact sheet.
        import studio as station
        plan_for_review=read(batch/'创作策划.json',{})
        detail_times=[0.0, min(.5,max(0,duration-.05))]
        for shot in plan_for_review.get('shots',[]):
            at=(float(shot['start'])+float(shot['end']))/2
            if all(abs(at-old)>.2 for old in detail_times):detail_times.append(at)
        for i,at in enumerate(detail_times[:10]):
            target=folder/f'刀头细节_{i:02d}.png'
            station.frame(clip,min(at,max(0,duration-.05)),target)
            content+=image_content(target,f'约{at:.2f}秒独立画面：对照产品原图检查平直刀刃、铆钉、孔洞及果皮路径。')

        if job.get('无音频模式'):
            sync={'状态':'无音频纯画面模式（已剥离音轨，用户自行配音，本条仅检查画面质量）'}
        else:
            from narration_sync import evidence
            sync=evidence(batch,clip,read(batch/'创作策划.json',{}))
        content.append({'type':'text','text':'本条实际音频识别证据（来源见记录）：'+json.dumps(sync,ensure_ascii=False)})
        if sync.get('实际口播时间点'):
            import studio as station
            from narration_sync import FOODS
            samples=[]
            for row in sync.get('实际口播时间点',[]):
                if row.get('食材') or any(name in row['text'] for name in FOODS):
                    at=min(max(0,float(row['second'])+float(row['duration'])/2),max(0,duration-.05))
                    if all(abs(at-old)>.4 for old in samples):
                        target=folder/f'食材口播同期_{len(samples)+1}.png';station.frame(clip,at,target)
                        content+=image_content(target,f'实际口播“{row["text"]}”对应约{at:.2f}秒的成片画面；仅据画面核对，不以计划代替证据。');samples.append(at)
                    if len(samples)>=6:break
        from prompt_review import submitted_prompt
        content.append({'type':'text','text':'实际提交提示词，仅代表创作意图，不能作为实际画面证据：'+submitted_prompt(batch)})
        report=ask(content,'优先逐张对照独立画面和产品身份图。削皮器顶部刀刃应为原图平直刚性横刃；波浪或锯齿化、重复刀刃、铆钉错位、眼孔或笑脸孔改变、果皮穿过任何面部孔洞均为结构或接触错误，必须标出可见时间和证据，不得因主体大致相似而忽略。画面不足则标低置信度待人工确认，不得推断通过。仅削皮任务不得建议保留或增加开瓶动作。只检查当前AI生成成片，不和任何原视频或上一版比较。根据带时间点的采样画面检查产品变形、手指异常、工具接触与动作因果、食材凭空分离、重复动作、穿模、场景不连续、画面字幕。若参考产品为笑脸削皮器，重点核对开瓶镜头是否保留完整原刀头、顶端削皮刃、两个眼孔和原尺寸封闭笑脸孔；不得扩大笑脸、删去刀头或变成C形缺口。检查原开瓶结构是否先卡住盖沿再撬起、盖子是否提前悬空或穿过实心金属；看不到接触点则说明无法确认，不臆测。Logo为次要问题。只报告有证据的问题，不编造。根据实际问题给局部提示词优化建议，保留正确产品结构和正常动作，不建议无关的大幅改写。输入包含采样画面与带来源的口播识别结果（如成功）。识别成功时，逐项按实际台词时间核对同一时间采样画面的食材与动作，报告说苹果却削冬瓜、台词跨食材切换等有证据的错配；ASR未识别到某时段不代表该时段静音、没有解说或漏读，绝对不能仅凭ASR缺失报告漏读；ASR错字或采样间隙只能列疑点。识别未完成时必须在limitations注明无法验证音画同步，不能当作通过。你没有直接听音频，不评判音色和音质；不能声称逐帧检查通过或保证没有穿帮。返回JSON：summary字符串，issues数组（每项start/end秒、problem、evidence、suggestion、confidence为high/medium/low），prompt_suggestions字符串数组，limitations字符串数组。',batch/'费用')
        if not isinstance(report.get('summary'),str) or not isinstance(report.get('issues'),list):raise ValueError('AI检查返回格式异常。')
        for row in report['issues']:
            a,b=row.get('start'),row.get('end')
            if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in [a,b]) or not 0<=a<=b<=duration+.1:raise ValueError('AI检查时间点越界。')
            for field in ['problem','evidence','suggestion','confidence']:
                if not isinstance(row.get(field),str):raise ValueError('AI检查问题格式异常。')
        for field in ['prompt_suggestions','limitations']:
            if not isinstance(report.get(field),list) or any(not isinstance(x,str) for x in report[field]):raise ValueError('AI检查建议格式异常。')
        save(folder/'报告.json',report)
        rows=''.join(f'<article><h3>{x["start"]}–{x["end"]}秒 · {html.escape(x["problem"])}</h3><p>证据：{html.escape(x["evidence"])}</p><p>优化：{html.escape(x["suggestion"])}</p></article>' for x in report['issues'])
        suggestions='<br>'.join(html.escape(x) for x in report['prompt_suggestions'])
        target=folder/'报告.html';target.write_text('<meta charset="utf-8"><title>AI检查成片与提示词建议</title><style>body{background:#0c1913;color:#eef8ef;font:17px/1.8 system-ui;max-width:960px;margin:30px auto;padding:20px}article{background:#183f2c;padding:18px;margin:14px 0}</style><h1>AI检查当前成片</h1><p>'+html.escape(report['summary'])+'</p>'+rows+'<h2>提示词优化建议</h2><p>'+suggestions+'</p><p>采样画面与语音转写时间核对；未直接听辨音色，识别可能错漏，仍需完整观看。</p>',encoding='utf-8')
        save(batch/'AI单片检查最新.json',{'报告':str(target),'数据':str(folder/'报告.json'),'检查规范版本':'audio-visual-v3-topology'});return target


def comparison(batch,baseline=None):
    batch=Path(batch)
    with (batch/'版本对比.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('这条版本对比已在运行，请等待完成。')
        latest=read(batch/'版本对比最新.json',{})
        if latest and (baseline is None or str(Path(baseline).resolve())==latest.get('上一版')):
            path=Path(latest['报告'])
            if path.is_file():return path
        return _comparison(batch,baseline)


def _comparison(batch,baseline=None):
    batch=Path(batch);job=read(batch/'创作任务.json',{});baseline=Path(baseline or job.get('基线版本') or '')
    if not video(batch):raise ValueError('当前版本尚未下载完成。')
    if not video(baseline):raise ValueError('暂无上一版已完成视频，请先预览当前版本。')
    if baseline.resolve()==batch.resolve():raise ValueError('不能与自身比较。')
    folder=batch/'版本对比'/str(time.time_ns());folder.mkdir(parents=True)
    content=[];durations={}
    for label,b in [('上一版',baseline),('当前版',batch)]:
        sheet=folder/(label+'.png');duration,times=sample_sheet(video(b),sheet);durations[label]=duration
        content += [{'type':'text','text':f'{label}，实际时长{duration:.2f}秒，12个采样时间点：{times}'}]+image_content(sheet,label+'生成视频采样')
        prompt=b/'H3参考包/本视频专属提示词.txt'
        if not prompt.exists():prompt=next(b.glob('固定提示词*.txt'),None)
        if prompt:content.append({'type':'text','text':label+'提示词（只是意图，不能当成视频实际发生的证据）：'+prompt.read_text('utf-8')})
    for p in job.get('图片',[])[:1]:content+=image_content(p,'产品身份依据')
    instruction='''只比较两版AI生成视频，不读取或对比原参考视频。列出当前版比上一版改善了什么、退步了什么及仍存问题：产品外形稳定、手部、接触-动作-分离因果、重复动作、食材完整性、字幕、场景和视觉节奏；Logo问题次于主要画面。输入只有采样图和提示词，不是完整视频/声音。不能据提示词认定实际口播正确，不能宣称听过音频、动作全程通过或保证爆款。证据不足标记不确定，不强行选新版本。返回JSON：summary字符串；improvements和regressions数组，每项dimension、previous_start/previous_end（上一版秒）、current_start/current_end（当前版秒）、evidence、confidence（high/medium/low）；issues数组每项start/end（当前秒）、problem、suggestion、confidence；recommendation是current/previous/tie/uncertain之一；reason字符串；limitations字符串数组。AI推荐只作参考，最终由用户点满意固定。'''
    report=ask(content,instruction,batch/'费用')
    if report.get('recommendation') not in ['current','previous','tie','uncertain']:raise ValueError('版本对比推荐格式异常。')
    for field in ['summary','reason']:
        if not isinstance(report.get(field),str):raise ValueError('版本对比摘要格式异常。')
    for field in ['improvements','regressions','issues','limitations']:
        if not isinstance(report.get(field),list):raise ValueError('版本对比列表格式异常。')
    for field in ['improvements','regressions']:
        for row in report[field]:
            for prefix,label in [('previous','上一版'),('current','当前版')]:
                a,b=row.get(prefix+'_start'),row.get(prefix+'_end')
                if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in [a,b]) or not 0<=a<=b<=durations[label]+.1:raise ValueError('版本对比时间越界。')
    for row in report['issues']:
        a,b=row.get('start'),row.get('end')
        if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in [a,b]) or not 0<=a<=b<=durations['当前版']+.1:raise ValueError('问题时间越界。')
    report.update({'上一版':str(baseline.resolve()),'当前版':str(batch.resolve())});save(folder/'报告.json',report)
    # Copy both outputs into the report's directory for a local, portable side-by-side preview.
    for label,b in [('上一版',baseline),('当前版',batch)]:
        dest=folder/(label+'.mp4')
        try:os.link(video(b),dest)
        except OSError:shutil.copy2(video(b),dest)
    escaped=html.escape(json.dumps(report,ensure_ascii=False,indent=2))
    page=f'''<meta charset="utf-8"><title>生成版本对比</title><style>body{{background:#0b1712;color:#e9f8ee;font:16px/1.7 system-ui;margin:30px}}.videos{{display:flex;gap:20px}}video{{width:45vw;max-height:65vh}}pre{{white-space:pre-wrap;background:#153a29;padding:20px;border-radius:12px}}</style><h1>上一版与当前版</h1><p>只比较生成版本。采样检查不替代完整观看；未分析声音。AI推荐不会自动固定或生成下一版。</p><div class="videos"><div>上一版<br><video controls src="上一版.mp4"></video></div><div>当前版<br><video controls src="当前版.mp4"></video></div></div><pre>{escaped}</pre>'''
    (folder/'报告.html').write_text(page,encoding='utf-8');save(batch/'版本对比最新.json',{'报告':str(folder/'报告.html'),'数据':str(folder/'报告.json'),'上一版':str(baseline.resolve())});return folder/'报告.html'


def fix_winner(home,batch):
    batch=Path(batch).resolve();root,config=project(home)
    if not video(batch):raise ValueError('请先等待本版成片下载。')
    latest=read(batch/'AI单片检查最新.json',{})
    report=read(latest.get('数据'),{}) or {}
    from h3_product_rules import blocking_issues
    if blocking_issues(report):
        raise ValueError('AI检查发现明确产品结构或削皮接触错误，本版不能固定为优胜版；请先修正并重新检查。')
    from prompt_review import submitted_prompt
    text=submitted_prompt(batch);folder=Path(home)/'固定优胜版'/f'{time.time_ns()}'
    folder.mkdir(parents=True);(folder/'固定提示词.txt').write_text(text,encoding='utf-8')
    for name in ['创作策划.json','生成工作流.json','runninghub.local.json']:
        if (batch/name).is_file():shutil.copy2(batch/name,folder/name)
    plan=read(batch/'创作策划.json')
    if not plan:
        shots=[]
        for match in re.finditer(r'\[Shot \d+\]\s*([\d.]+)[–—-]([\d.]+) seconds\.\s*(.*?)Voiceover: <d>\[Chinese\] (.*?)</d>',text,re.S):
            shots.append({'start':float(match[1]),'end':float(match[2]),'visual':match[3].strip(),'voiceover':match[4].strip()})
        if not shots:raise ValueError('无法提取本版时间轴，请保留完整的已提交提示词。')
        plan={'duration':shots[-1]['end'],'background':read(batch/'模型生成背景口播.json',{}).get('background','Preserve the accepted scene exactly.'),'hook':'保留已验收口播','rationale':'复用用户固定版本','shots':shots}
    save(folder/'创作策划.json',plan)
    images=[];assets=folder/'参考图';assets.mkdir()
    local=read(batch/'runninghub.local.json')
    for i,binding in enumerate(x for x in local['inputs'] if 'file' in x):
        source=(batch/binding['file']).resolve();target=assets/f'{i:02}{source.suffix.lower()}';shutil.copy2(source,target);images.append(str(target))
    record={'批次':str(batch),'提示词':str(folder/'固定提示词.txt'),'SHA256':hashlib.sha256(text.encode()).hexdigest(),'策划':str(folder/'创作策划.json'),'图片':images,'时间':time.time()}
    save(root/'创作优胜版.json',record);save(batch/'提示词验收.json',{'状态':'满意，已固定优胜版',**record});return folder


def run(batch):
    import runninghub as rh
    batch=Path(batch).resolve();job=read(batch/'创作任务.json');root=Path(job['root']);identity=job['identity'];cancel=root/'取消请求'/f'{identity}.json'
    with (batch/'运行.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        def state(status,**extra):update_queue(root,identity,状态=status,**extra)
        def wait_cloud(seconds=20):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                if cancel.exists():return
                time.sleep(min(.2,max(0,deadline-time.monotonic())))
        def check_cancel():
            if cancel.exists():state('已取消',DeepSeek状态='已取消',完成时间=time.time());return True
            return False
        try:
            # Older open windows may still create jobs with the obsolete extend-full flag.
            # Enforce current cost policy before any model or video request, never alter submitted jobs.
            if job.get('视频生成渠道')=='豆包API' and job.get('保留全文自动延长') and not (batch/'RunningHub任务.json').exists():
                current=read(Path(__file__).parent/'自动工作.local.json',{})
                if current.get('按设置时长控制成本',False):
                    budget=int(current.get('豆包指定秒数',35))
                    save(batch/'旧版自动延长设置修正.json',{'原秒数':job.get('指定秒数'),'按当前设置修正为':budget})
                    job.update({'指定秒数':budget,'豆包长片总秒':budget if budget>15 else None,'保留全文自动延长':False,'字幕按预算精简':bool(job.get('参考视频')),'Seed规范版本':'seedance-product-budget-v4'})
                    save(batch/'创作任务.json',job)
            if cancel.exists() and (batch/'RunningHub任务.json').exists():
                from cancellation import cloud_state
                sent=False
                while True:
                    status,sent=cloud_state(batch,key('Doubao' if job.get('视频生成渠道')=='豆包API' else 'RunningHub'),sent);state(status,DeepSeek状态='已取消')
                    if status in ['已取消','云端失败','云端已完成，后续已取消','云端任务不存在，后续已取消']:return
                    time.sleep(2)
            if check_cancel():return
            if job.get('参考视频') and not job.get('无音频模式'):
                from reference_subtitles import ensure
                try:ensure(batch)
                except ValueError as error:
                    state('待核对原字幕',DeepSeek状态=str(error))
                    return
            if job.get('视频生成渠道')=='豆包API' and not job.get('豆包长片总秒'):
                if job.get('参考视频') and Path(job['参考视频']).is_file():
                    try:
                        import subprocess as _sp
                        _out=_sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',str(job['参考视频'])],text=True).strip()
                        _ref_sec=min(240,max(4,int(round(float(_out)))))
                        if _ref_sec>15:
                            job['指定秒数']=_ref_sec
                            job['豆包长片总秒']=_ref_sec
                            save(batch/'创作任务.json',job)
                    except Exception:
                        pass
                elif not job.get('参考视频') and not job.get('指定秒数'):
                    import secrets as _sec
                    _tot=_sec.SystemRandom().choice(list(range(15,31)))
                    job['指定秒数']=_tot
                    job['豆包长片总秒']=_tot if _tot>15 else None
                    save(batch/'创作任务.json',job)
                elif job.get('指定秒数') and int(job['指定秒数'])>15:
                    job['豆包长片总秒']=int(job['指定秒数'])
                    save(batch/'创作任务.json',job)
            if job.get('视频生成渠道')=='豆包API' and job.get('豆包长片总秒'):
                from seedance_longform import run as run_longform
                run_longform(batch,key('Doubao'),state,cancel)
                return
            state('读取固定提示词' if job.get('固定提示词直出') else 'AI策划中',DeepSeek状态='AI生成提示词',开始时间=read(root/'创作队列.json',{}).get(identity,{}).get('开始时间',time.time()))
            plan=read(batch/'创作策划.json')
            if not plan:
                pinned=job.get('固定优胜版')
                if pinned:
                    plan=read(job['固定优胜策划']) if job.get('固定优胜策划') else read(Path(pinned)/'创作策划.json')
                    if not plan:raise ValueError('固定优胜版缺少可复用策划，请开启重新创作。')
                    from prompt_review import submitted_prompt
                    frozen=job.get('固定优胜提示词')
                    prompt=Path(frozen).read_text('utf-8') if frozen else submitted_prompt(pinned)
                    if job.get('固定优胜SHA256') and hashlib.sha256(prompt.encode()).hexdigest()!=job['固定优胜SHA256']:raise ValueError('固定优胜版提示词校验失败。')
                    save(batch/'创作策划.json',plan)
                    sample_sheet(job['参考视频'],batch/'H3参考包/视频参考宫格.png') if job.get('参考视频') and (batch/'H3参考包').exists() else None
                else:
                    if not job.get('固定提示词直出') and (batch/'策划请求已发起.json').exists():raise ValueError('上次策划请求结果待核对，请创建新版本，不自动重复收费。')
                    if not job.get('固定提示词直出'):save(batch/'策划请求已发起.json',{'时间':time.time()})
                    plan=plan_version(batch);prompt=frozen_prompt(batch,job,plan)
                if check_cancel():return
                (batch/'H3参考包').mkdir(exist_ok=True)
                if job.get('参考视频') and not (batch/'H3参考包/视频参考宫格.png').exists():sample_sheet(job['参考视频'],batch/'H3参考包/视频参考宫格.png')
                prepare_graph(batch,plan,prompt)
            elif not (batch/'runninghub.local.json').exists():prepare_graph(batch,plan,frozen_prompt(batch,job,plan))
            if check_cancel():return
            if job.get('视频生成渠道')=='豆包网页登录':
                from doubao_skill import export_account_package
                folder=export_account_package(batch)
                state('待豆包客户端接管',DeepSeek状态='Skill、提示词、参考图已就绪，尚未发送',发送包=str(folder))
                return
            state('上传并提交中',DeepSeek状态='策划已完成')
            doubao=job.get('视频生成渠道')=='豆包API'
            secret=key('Doubao' if doubao else 'RunningHub');record=batch/'RunningHub任务.json';cloud=read(batch/'runninghub.local.json')
            if record.exists():
                task=read(record).get('taskId')
                if not task:raise ValueError('提交结果待核对，禁止重复提交。')
            else:
                if doubao:
                    from seedance_2 import submit
                    task=submit(batch,secret)
                else:task=rh.submit(batch,cloud,job['host'],secret,record)
            state('已提交',提交时间=record.stat().st_mtime,计费尝试=1)
            sent=False
            while True:
                if cancel.exists():
                    from cancellation import cloud_state
                    status,sent=cloud_state(batch,secret,sent);state(status,DeepSeek状态='已取消')
                    if status in ['已取消','云端失败','云端已完成，后续已取消','云端任务不存在，后续已取消']:return
                    time.sleep(2)
                    continue
                try:
                    if doubao:
                        from seedance_2 import query
                        response=query(secret,task)
                    else:response=rh.post(job['host'],secret,'/openapi/v2/query',{'taskId':task})
                except (OSError,ValueError) as error:
                    state('已提交',DeepSeek状态='云端查询断线，20秒后自动续查',查询错误=str(error).replace(secret,'[redacted]')[:300])
                    wait_cloud()
                    continue
                save(batch/'云端状态.json',response);status=response.get('status')
                if status not in ('SUCCESS','FAILED','CANCELLED','CANCELED'):
                    _pdata=response.get('data') if isinstance(response.get('data'),dict) else {}
                    _prog=response.get('progress') if response.get('progress') is not None else _pdata.get('progress')
                    state('已提交',DeepSeek状态=(f'视频生成中（{_prog}%）' if _prog not in (None,'') else '视频生成中（云端渲染中…）'))
                if status=='SUCCESS':
                    
                    try:
                        if doubao:
                            from seedance_2 import fetch
                            downloaded=fetch(batch,response,secret)
                        else:downloaded=rh.fetch(batch,job['host'],secret,task,job['outputNode'],0)
                        if not downloaded:raise ValueError('云端成片尚未就绪。')
                    except (OSError,ValueError) as error:
                        state('云端完成，下载重试中',DeepSeek状态='20秒后自动续传',查询错误=str(error).replace(secret,'[redacted]')[:300])
                        wait_cloud()
                        continue
                    state('已下载',完成时间=time.time(),下载完成时间=time.time())
                    if doubao and job.get('生成后AI剪辑'):
                        try:
                            from ai_video_edit import finish
                            finish(batch,downloaded)
                        except Exception as error:save(batch/'AI剪辑失败说明.json',{'原因':str(error),'原片':str(downloaded)})
                    if doubao and (job.get('豆包30秒续接') or job.get('豆包目标总时长')) and downloaded:
                        target_total=int(job.get('豆包目标总时长') or 30)
                        state(f'{target_total}秒续接中',DeepSeek状态='正在截取尾帧并续接下一段…')
                        from seedance_2 import continue_30s
                        downloaded=continue_30s(batch,downloaded,secret,lambda st_txt:state(f'{target_total}秒生成中',DeepSeek状态=st_txt),target_total=target_total)
                        state('已下载',完成时间=time.time(),下载完成时间=time.time())
                    elif (not doubao) and job.get('H3长片总秒') and downloaded:
                        h3_total=int(job['H3长片总秒'])
                        state(f'H3 {h3_total}秒续接中',DeepSeek状态='正在截取尾帧并续接下一段H3…')
                        downloaded=continue_h3_longform(batch,downloaded,secret,job,plan,lambda st_txt:state(f'H3 {h3_total}秒生成中',DeepSeek状态=st_txt))
                        state('已下载',完成时间=time.time(),下载完成时间=time.time())
                    break
                if status in ['FAILED','CANCELLED','CANCELED']:
                    state('云端失败' if status=='FAILED' else '已取消',错误=str(response.get('failedReason') or response.get('errorMessage') or response.get('error')),完成时间=time.time())
                    if status=='FAILED':
                        try:delete(root,identity)
                        except Exception:pass
                    return
                wait_cloud()
            if cancel.exists():return
            try:
                state('AI检查成片',DeepSeek状态='AI检查中')
                if not (batch/'AI单片检查最新.json').exists():
                    if (batch/'AI单片检查请求已发起.json').exists():raise ValueError('上次检查结果待核对，未自动重复调用。')
                    save(batch/'AI单片检查请求已发起.json',{'时间':time.time()});inspect_current(batch)
                latest=read(batch/'AI单片检查最新.json',{})
                report=read(latest.get('数据',''),{}) if latest.get('数据') else {}
                issues=[x for x in report.get('issues',[]) if x.get('confidence') in ('high','medium')]
                state('已下载',DeepSeek状态='AI发现问题，待修正' if issues else 'AI检查完成，仍需观看确认',AI问题数=len(issues))
            except Exception as error:state('已下载',DeepSeek状态='AI检查未完成',DeepSeek错误=str(error)[:500])
        except Exception as error:
            rec=read(batch/'RunningHub任务.json',{})
            status='提交待核对' if (rec and not rec.get('确认未发出')) else '处理失败'
            state(status,错误=str(error)[:700],完成时间=time.time())




def continue_h3_longform(batch,seg1_clip,secret,job,plan,on_status=None):
    """Continue RunningHub H3 long videos up to 240s in <=20s segments via tail-frame + xfade."""
    import runninghub as rh
    from seedance_2 import extract_tail_frame,concat_videos
    from delivery import export_clip
    batch=Path(batch);seg1_clip=Path(seg1_clip)
    target_total=min(240,max(20,int(job.get('H3长片总秒') or 20)))
    cur_dur=int(round(float(plan.get('duration',20))))
    remaining=target_total-cur_dur
    seg1_copy=seg1_clip.with_name('h3_seg1_'+seg1_clip.name)
    if not seg1_copy.exists():shutil.copy2(seg1_clip,seg1_copy)
    shutil.copy2(seg1_copy,seg1_clip)
    silent=bool(job.get('无音频模式'))
    ref_audio_path=None if silent else (Path(job['参考音频']) if job.get('参考音频') and Path(job['参考音频']).is_file() else None)
    seg_idx=2
    while remaining>=6:
        seg_sec=min(20,remaining)
        tail_jpg=extract_tail_frame(seg1_clip,batch/f'02_产品三视图/h3_seg{seg_idx-1}_tail.jpg')
        seg_images=[job['图片'][0],str(tail_jpg)]+list(job['图片'][1:3])
        is_last=(remaining<=20)
        seg_prompt=(
            'subject_definitions:\n'
            '<Subject 1> is the single product in <Picture 1>. Preserve exact silhouette, color, proportions and structure.\n'
            '<Picture 2> is the exact final frame of the previous segment. Continue seamlessly from <Picture 2>.\n\n'
            f'summary:\nExactly {seg_sec} seconds, vertical 9:16 realistic kitchen continuation from <Picture 2>. '
            +('Finish with a clean 3-second full product display.' if is_last else 'Continue natural product demonstration smoothly.')
            +('\n\noverall_soundscape:\nCompletely silent visual-only video. Warm, natural, authentic home kitchen visuals with relaxed real-human hands. No speech, no music, no subtitles.' if silent else '\n\noverall_soundscape:\nWarm, authentic, lived-in home kitchen visuals with relaxed real-human hands (never stiff or uncanny). Fast-paced crisp continuation with strict audio-visual synchronization: one consistent, warm, conversational real-human Mandarin voice matching <Audio 1> without repeating sample words—natural breathing, genuine emotion, lively everyday tone, STRICTLY NO robotic or mechanical AI voice. Upbeat 120–128 BPM cheerful instrumental music softly under narration, no subtitles.')
        )
        g=read(batch/'基础工作流.json')
        nodes=['950'+str(i) for i in range(len(seg_images))]
        for nid in ['7','14']:
            for name in list(g[nid]['inputs']):
                if name.startswith('ref_images.') or name.startswith('ref_audios.'):del g[nid]['inputs'][name]
            for i,node in enumerate(nodes):g[nid]['inputs']['ref_images.ref_image_'+str(i)]=[node,0]
            if ref_audio_path:
                g[nid]['inputs']['ref_audios.ref_audio_0']=['9600',0]
                g[nid]['inputs']['audio_mode']='native'
                g[nid]['inputs']['prompt_primary_audio_ordinal']=1
            else:
                g[nid]['inputs']['prompt_primary_audio_ordinal']=0
            g[nid]['inputs']['prompt']=seg_prompt
        for nid in list(g):
            if nid.isdigit() and (9500<=int(nid)<=9599 or int(nid)==9600):del g[nid]
        for nid in nodes:g[nid]={'class_type':'LoadImage','inputs':{'image':''}}
        if ref_audio_path:g['9600']={'class_type':'LoadAudio','inputs':{'audio':''}}
        g['27']['inputs']['value']=seg_sec;g['9200']['inputs']['length']=round(seg_sec*24);g['9201']['inputs']['duration']=seg_sec
        g[job['outputNode']]['inputs']['filename_prefix']=f'小顽意_H3续接V{job["编号"]}_第{seg_idx}段_{seg_sec}秒'
        for node in g.values():
            for name in ['noise_seed','seed']:
                if name in node.get('inputs',{}):node['inputs'][name]=secrets.randbits(48)
        gfile=batch/f'生成工作流_seg{seg_idx}.json';save(gfile,g)
        pfile=batch/f'H3参考包/本视频专属提示词_seg{seg_idx}.txt';pfile.write_text(seg_prompt,encoding='utf-8')
        inputs=[{'nodeId':nid,'fieldName':'image','file':str(Path(p).relative_to(batch))} for nid,p in zip(nodes,seg_images)]
        if ref_audio_path:inputs.append({'nodeId':'9600','fieldName':'audio','file':str(ref_audio_path.relative_to(batch))})
        inputs+=[{'nodeId':nid,'fieldName':'prompt','textFile':str(pfile.relative_to(batch))} for nid in ['7','14']]
        cloud_cfg={'host':job['host'],'workflowId':job['workflowId'],'instanceType':job['instanceType'],'outputNode':job['outputNode'],'graphFile':gfile.name,'inputs':inputs}
        rec=batch/f'RunningHub任务_seg{seg_idx}.json'
        task_n=rh.submit(batch,cloud_cfg,job['host'],secret,rec)
        while True:
            if on_status:on_status(f'H3 第{seg_idx}段（{seg_sec}秒）生成中…')
            resp=rh.post(job['host'],secret,'/openapi/v2/query',{'taskId':task_n})
            st=resp.get('status')
            if st=='SUCCESS':
                seg_clip=rh.fetch(batch,job['host'],secret,task_n,job['outputNode'],0)
                if not seg_clip:raise ValueError(f'H3 第{seg_idx}段成片下载失败。')
                concat_videos(seg1_clip,seg_clip,seg1_clip,silent=silent)
                break
            if st in ('FAILED','CANCELLED','CANCELED'):
                raise ValueError(f'H3 第{seg_idx}段生成失败：'+str(resp.get('failedReason') or resp.get('errorMessage') or st))
            time.sleep(20)
        remaining-=seg_sec
        seg_idx+=1
    strip_audio_if_silent(batch,seg1_clip)
    export_clip(Path(__file__).resolve().parent,batch,seg1_clip)
    return seg1_clip


def previous(home,batch):
    batch=Path(batch).resolve();job=read(batch/'创作任务.json',{})
    if job.get('基线版本') and video(job['基线版本']):return Path(job['基线版本'])
    root,config=project(home);index=read(root/'创作版本索引.json',[])
    if str(batch) in index:
        older=index[:index.index(str(batch))]
    else:
        older=[str(p.parent.resolve()) for p in sorted((Path(home)/'固定基线').glob('*/记录.json'),key=lambda p:p.stat().st_mtime) if p.parent.resolve()!=batch and read(p,{}).get('产品')==read(batch/'记录.json',{}).get('产品') and p.stat().st_mtime<(batch/'记录.json').stat().st_mtime]
    return next((Path(p) for p in reversed(older) if video(p)),None)


def launch(home,batch):
    batch=Path(batch)
    with (batch/'创作运行日志.txt').open('a') as log:
        environment=dict(os.environ);environment['PATH']=str(Path(home)/'runtime')+os.pathsep+str(Path(home)/'.venv/bin')+os.pathsep+environment.get('PATH','')
        return subprocess.Popen([sys.executable,str(Path(home)/'creative_versions.py'),str(batch)],cwd=home,stdout=log,stderr=log,start_new_session=True,env=environment)


def can_remove_cancelled_seed(batch):
    batch=Path(batch);job=read(batch/'创作任务.json',{})
    return job.get('视频生成渠道')=='豆包API' and (Path(job.get('root',''))/'取消请求'/f"{job.get('identity','')}.json").is_file()


def delete_version(home,batch):
    batch=Path(batch).resolve();home=Path(home).resolve();job=read(batch/'创作任务.json')
    if not batch.is_relative_to(home/'创作版本'):raise ValueError('仅能清理创作版本目录。')
    root=Path(job['root']);path=root/'创作队列.json'
    with (root/'创作队列.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);state=read(path,{})
        row=state.get(job['identity'],{})
        record=read(batch/'RunningHub任务.json',{})
        if record.get('确认未发出') is True and not record.get('taskId'):row['状态']='已取消'
        local_only=can_remove_cancelled_seed(batch)
        if not local_only and row.get('状态') not in ['已下载','云端失败','已取消','云端已完成，后续已取消','云端任务不存在，后续已取消','处理失败']:raise ValueError('请先取消任务并确认终态。')
        with (batch/'运行.lock').open('a') as worker:
            try:fcntl.flock(worker,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise ValueError('任务仍在运行，请稍后清理。')
            archive=home/'费用归档'/job['identity'];archive.mkdir(parents=True,exist_ok=True)
            if local_only:
                save(archive/'本地移除说明.json',{'本地任务已移除':True,'云端取消未作保证':True,'原状态':row.get('状态'),'云端任务ID':record.get('taskId'),'原批次':str(batch),'时间':time.time()})
                # Preserve every segment's paid task ID and cost evidence before removing assets.
                for source in batch.glob('分段视频/*/*'):
                    if source.name in ('RunningHub任务.json','云端状态.json','费用'):
                        target=archive/source.relative_to(batch);target.parent.mkdir(parents=True,exist_ok=True)
                        if source.is_dir():shutil.copytree(source,target,dirs_exist_ok=True)
                        else:shutil.copy2(source,target)
            for name in ['费用','RunningHub任务.json','云端状态.json']:

                source=batch/name
                if source.is_dir():shutil.copytree(source,archive/name,dirs_exist_ok=True)
                elif source.is_file():shutil.copy2(source,archive/name)
            shutil.rmtree(batch)
        state.pop(job['identity'],None);save(path,state)
    # Historical indices may keep unavailable versions; baseline lookup skips missing videos.




def frozen_prompt(batch,job,plan):
    batch=Path(batch)
    if job.get('固定提示词直出'):
        text=(batch/'全文固定提示词.txt').read_text('utf-8')
        if hashlib.sha256(text.encode()).hexdigest()!=job['全文固定SHA256']:raise ValueError('全文固定提示词校验失败，未提交。')
        return text
    return render((batch/'固定产品动作基线.txt').read_text('utf-8'),plan,bool(job.get('参考视频')),bool(not job.get('无音频模式') and job.get('参考音频') and Path(job['参考音频']).is_file()),silent=bool(job.get('无音频模式')))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('batch',type=Path);args=parser.parse_args();run(args.batch)
