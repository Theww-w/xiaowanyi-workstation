"""Official Ark adapter; account web quota is never used as an API credential."""
import io,json,mimetypes,re,shutil,time,uuid
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
BASE='https://api.foo/v1/videos'
EVA_BASE='https://api.eveapis.com/v1/videos'
MODEL='seedance2.0-mini'

def _active_video_base():
    try:
        cfg=json.loads((Path(__file__).resolve().parent/'自动工作.local.json').read_text())
        if 'eveapis' in str(cfg.get('中转站点','')) or 'EVA' in str(cfg.get('中转站点','')):
            return EVA_BASE
    except Exception:
        pass
    return BASE

def _effective_secret(secret):
    if _active_video_base()==EVA_BASE:
        try:
            from creative_versions import key as get_key
            ev=get_key('EVA')
            if ev:return ev
        except Exception:
            pass
    return secret
RULES="""Seedance 2.0 专业产品视频固定规范 v2
参考图按上传顺序绑定：图片1固定产品身份，其他图片仅作为对应物体、材质或Logo参考，不将三视图拼版直接拍入成片。
保持产品轮廓、颜色、比例、握法、结构与功能一致；原Logo有参考才使用，贴合真实表面且随透视移动，不漂浮、不重画文字。
分镜节奏：每个镜头至少2秒，随后切换到不同景别、角度或演示画面，不用同一画面假切镜。总时长不变；镜头之间产品、手部和食材状态连续。同一完整动作可拆成接触、施力、分离、结果等连续镜头，每镜至少2秒。开瓶可跨多个连续镜头，不要求单镜超过2秒。每镜对白短而自然，可留白，不加速抢读。此规则覆盖旧模板较长单镜的时间安排。
0–3秒用真实动作或结果悬念吸引注意，随后清楚展示接触、施力、分离和结果；短片只选择能完整演示的少量动作，不强塞全部参考食材。
真实商业产品摄影，连贯空间、稳定光线与自然运镜。手指数量、遮挡、工具接触和物体状态连续，不穿模、不瞬移、不恢复已削的皮。
中文口播亲切自然，约每秒3–4字，与当下食材和动作同步；留出操作声，音乐低于人声，不用机械朗读或夸张销售承诺。
无字幕、标题、额外文字或水印；图片中的说明文字不进入画面。Logo只按指定参考呈现。
只调整本版食材、动作、场景和口播；保留固定产品定义及已验证的动作约束。优先完整动作而非复杂镜头。
"""
def prompt(text):
    if text.startswith(RULES):return text
    text=re.sub(r'<Picture (\d+)>',r'图片\1',text)
    text=re.sub(r'</?d>','',text)
    from video_style import PLANNING
    return RULES+'\n节奏与音乐：\n'+PLANNING+'\n本版分镜与对白：\n'+text

def validate_shots(plan):
    shots=plan.get('shots',[])
    if not shots:raise ValueError('豆包缺少分镜，未提交生成。')
    cursor=0.
    for shot in shots:
        start,end=shot.get('start'),shot.get('end')
        if not isinstance(start,(int,float)) or not isinstance(end,(int,float)) or not end-start>=2-1e-6 or abs(start-cursor)>1e-6:
            raise ValueError('豆包每个镜头必须为至少2秒，时间轴须连续；请重新优化策划。')
        cursor=end
    if abs(cursor-plan['duration'])>1e-6:raise ValueError('豆包分镜未覆盖完整时长。')
    return plan

def _normalize_image(path):
    from PIL import Image,ImageOps
    path=Path(path)
    with Image.open(path) as raw:
        im=ImageOps.exif_transpose(raw)
        if im.mode in ('RGBA','LA') or (im.mode=='P' and 'transparency' in im.info):
            rgba=im.convert('RGBA')
            bg=Image.new('RGB',rgba.size,(255,255,255))
            bg.paste(rgba,mask=rgba.getchannel('A'))
            im=bg
        else:
            im=im.convert('RGB')
        im.thumbnail((1536,1536),Image.LANCZOS)
        if min(im.width,im.height)<320:
            scale=360.0/max(1,min(im.width,im.height))
            im=im.resize((int(round(im.width*scale)),int(round(im.height*scale))),Image.LANCZOS)
        buf=io.BytesIO()
        im.save(buf,format='JPEG',quality=88,optimize=True)
    stem=re.sub(r'[^A-Za-z0-9._-]','_',path.stem) or 'image'
    return buf.getvalue(),stem+'.jpg','image/jpeg'

def _multipart_bytes(fields,file_field,filename,data,mime):
    boundary=uuid.uuid4().hex
    parts=[]
    for name,value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'.encode())
    parts.append(data)
    parts.append(f'\r\n--{boundary}--\r\n'.encode())
    return b''.join(parts),f'multipart/form-data; boundary={boundary}'

def _upload_public_bytes(data,filename,mime,label='参考图'):
    errors=[]
    # 1. Primary: RunningHub v2 binary upload -> direct public Tencent COS https URL (24h signed)
    try:
        from creative_versions import key as get_key
        rh_key=get_key('RunningHub')
        body,ctype=_multipart_bytes({'apiKey':rh_key,'fileType':'input'},'file',filename,data,mime)
        req=Request('https://www.runninghub.cn/openapi/v2/media/upload/binary',body,{'Authorization':'Bearer '+rh_key,'Content-Type':ctype})
        with urlopen(req,timeout=90) as resp:
            res=json.load(resp)
        url=(res.get('data') or {}).get('download_url','') if isinstance(res,dict) else ''
        if isinstance(url,str) and url.startswith('https://'):
            return url
        errors.append('RunningHub未返回download_url')
    except Exception as err:
        errors.append('RunningHub上传失败:'+str(err))
    # 2. Fallback: litterbox.catbox.moe (24h auto-expiring public https)
    try:
        body,ctype=_multipart_bytes({'reqtype':'fileupload','time':'24h'},'fileToUpload',filename,data,mime)
        req=Request('https://litterbox.catbox.moe/resources/internals/api.php',body,{'Content-Type':ctype,'User-Agent':'curl/8.0'})
        with urlopen(req,timeout=90) as resp:
            url=resp.read(500).decode('utf-8','replace').strip()
        if url.startswith('https://'):
            return url
        errors.append('litterbox返回异常:'+url[:120])
    except Exception as err:
        errors.append('litterbox上传失败:'+str(err))
    # 3. Fallback: uguu.se (public https temp host)
    try:
        body,ctype=_multipart_bytes({},'files[]',filename,data,mime)
        req=Request('https://uguu.se/upload',body,{'Content-Type':ctype,'User-Agent':'curl/8.0'})
        with urlopen(req,timeout=45) as resp:
            res=json.loads(resp.read().decode('utf-8','replace'))
        url=(res.get('files') or [{}])[0].get('url','')
        if url.startswith('http'):return url
        errors.append('uguu返回异常:'+str(res)[:120])
    except Exception as err:
        errors.append('uguu上传失败:'+str(err))
    # 4. Fallback: tmpfiles.org
    try:
        body,ctype=_multipart_bytes({},'file',filename,data,mime)
        req=Request('https://tmpfiles.org/api/v1/upload',body,{'Content-Type':ctype,'User-Agent':'curl/8.0'})
        with urlopen(req,timeout=45) as resp:
            res=json.loads(resp.read().decode('utf-8','replace'))
        url=str((res.get('data') or {}).get('url') or '')
        if url.startswith('http'):
            return url.replace('://tmpfiles.org/','://tmpfiles.org/dl/',1)
        errors.append('tmpfiles返回异常:'+str(res)[:120])
    except Exception as err:
        errors.append('tmpfiles上传失败:'+str(err))
    raise ValueError('豆包API'+label+'上传公网链接失败（尚未发送生成请求）：'+'；'.join(errors))

def _upload_public_image(path,mime=None):
    data,filename,norm_mime=_normalize_image(path)
    return _upload_public_bytes(data,filename,norm_mime,'参考图')

def _upload_public_audio(path,mime=None):
    path=Path(path)
    guessed=mime or mimetypes.guess_type(path.name)[0] or 'audio/mpeg'
    ext=path.suffix.lower() or '.mp3'
    stem=re.sub(r'[^A-Za-z0-9._-]','_',path.stem) or 'ref_audio'
    return _upload_public_bytes(path.read_bytes(),stem+ext,guessed,'参考音频')

def _fit_prompt(text,limit=6500):
    text=text.strip()
    if len(text)<=limit:return text
    trimmed=text.split('\nAudio/visual synchronization rules',1)[0].strip()
    if len(trimmed)<=limit:return trimmed
    return trimmed[:limit]

def _render_clean_prompt(batch,job,plan):
    from creative_versions import read
    duration=int(plan['duration'])
    rows=read(batch/'本次素材选择.json',[])
    max_img=max(1,len(rows))
    lines=[f'生成{duration}秒、9:16竖屏写实商业产品短视频，画面稳定、光线自然、动作真实连贯。']
    if rows:
        lines.append('【参考图编号】')
        for i,r in enumerate(rows,1):
            role=r.get('角色','')
            name=r.get('名称',f'参考图{i}')
            if i==1 or role=='产品':
                lines.append(f'图片{i}：{name}（唯一产品主体参考图，全程保持轮廓、颜色、结构与比例一致）')
            elif role=='Logo':
                lines.append(f'图片{i}：{name}（仅作结尾品牌标识参考，不漂浮不改字）')
            elif '蒸盘挂炒锅' in name:
                lines.append(f'图片{i}：{name}（唯一装锅结构参考：蒸盘三个台阶必须严格按此图平卡在单柄黑铁炒锅锅沿上，零缝隙）')
            else:
                lines.append(f'图片{i}：{name}（物体外观参考）')
        if len(rows)==1:
            lines.append('本次仅上传产品参考图（图片1），其他水果、食材与场景均按下方文字描述自然生成。参考图中的三视图拼版、文字标签、箭头与白底仅作产品识别依据，成片绝不出现拼图、标签、箭头或字幕。')
        else:
            lines.append(f'请严格按上方编号绑定唯一产品（图片1）与对应果蔬/食材外观参考（图片2–图片{len(rows)}）；参考图中的白底、三视图拼版、文字标签或箭头仅作识别依据，成片绝不出现拼图、标签、箭头或字幕。')
    bg=str(plan.get('background','')).strip()
    if bg:
        lines.append('【场景与风格】\n'+bg)
    guide_file=Path(batch)/'固定产品动作基线.txt'
    if guide_file.is_file():
        _g=guide_file.read_text('utf-8')
        _subj=_g.split('summary:',1)[0].replace('<Picture ','图片').replace('>','').strip()
        _phys=_g.split('Physical action rules:',1)[1].split('overall_soundscape:',1)[0].replace('<Picture ','图片').replace('>','').strip() if 'Physical action rules:' in _g else ''
        if _subj:
            lines.append('【产品外观与结构严格锁定（同H3画面标准）】\n'+_subj)
        if _phys:
            lines.append('【物理动作规范（同H3画面标准）】\n'+_phys)
    idea=str(job.get('用户想法','')).strip()
    if idea:
        lines.append('【核心创意方向】\n'+idea)
    silent=bool(job.get('无音频模式'))
    lines.append('【分镜画面（无音频纯画面模式）】' if silent else '【分镜与中文口播】')
    for i,shot in enumerate(plan.get('shots',[]),1):
        vis=re.sub(r'<Picture\s*(\d+)>',r'图片\1',str(shot.get('visual','')).strip(),flags=re.I)
        vis=re.sub(r'\bPicture\s*(\d+)\b',r'图片\1',vis,flags=re.I)
        if max_img==1:
            vis=re.sub(r'\s*(?:from|in|of)\s+(?:Picture|图片)\s*[2-9]\b','',vis,flags=re.I)
            vis=re.sub(r'(?:Picture|图片)\s*[2-9]\b','',vis,flags=re.I)
            vis=re.sub(r'\s{2,}',' ',vis).strip()
        if silent:
            lines.append(f'镜头{i}（{shot["start"]}–{shot["end"]}秒）：{vis}')
        else:
            vo=str(shot.get('voiceover','')).strip()
            lines.append(f'镜头{i}（{shot["start"]}–{shot["end"]}秒）：{vis}\n本镜普通话口播（仅读一次）：“{vo}”')
    has_ref_audio=bool(not silent and job.get('参考音频') and Path(job['参考音频']).is_file())
    if has_ref_audio:
        lines.append('【参考音频音色约束】\n已附带参考音频，仅用于固定全片唯一的普通话女声音色与语感，严禁复读参考音频里的原话（例如“本视频为AI合成，仅供参考”），全片只按下方分镜逐句朗读引号内台词一次。')
    if silent:
        lines.append(
            '【核心约束（纯画面无声素材）】\n'
            '1. 保持产品轮廓、颜色、握法、手部手指与接触动作真实连续，不穿模、不瞬移、不改变产品结构。\n'
            '2. 全片完全静音：不生成任何口播、人声、配音、对白、音效或背景音乐，将全部画质算力集中在清晰、丝滑、真实的产品展示动作上。\n'
            '3. 画面无任何字幕、标题、水印或额外文字。'
        )
    else:
        import product_strict_rules
        lines.append(product_strict_rules.video_positive_rules(job.get('产品','')))
    return _fit_prompt('\n\n'.join(lines))

def payload(batch,upload_fn=None,upload_audio_fn=None):
    from creative_versions import read,save
    batch=Path(batch);job=read(batch/'创作任务.json');plan=read(batch/'创作策划.json');duration=plan['duration']
    validate_shots(plan)
    if not 4<=duration<=15 or duration!=int(duration):raise ValueError('Seedance 2.0 Mini 需要4–15整数秒，请在创作设置修改；不会自动拆分扣费。')
    if not job.get('无音频模式'):
        from narration_sync import validate as validate_sync
        validate_sync(plan,allow_pauses=bool(job.get('允许展示留白')))
    if job.get('固定提示词直出'):
        text=(batch/'H3参考包/本视频专属提示词.txt').read_text('utf-8')
        prompt_text=_fit_prompt(text)
    else:
        prompt_text=_render_clean_prompt(batch,job,plan)
    if not job.get('固定提示词直出'):
        # Replaced legacy seedance_prompt_rules.rules(job) which leaked 蒸盘/剪刀/炒锅/削皮 into other products.
        pass
    upload=upload_fn or _upload_public_image
    media_inputs=[]
    uploaded_map=[]
    from reference_frame_upload import stage as stage_reference_frames
    upload_images,frame_note,_=stage_reference_frames(batch,job,job.get('固定优胜参考图') or job['图片'])
    if frame_note:
        prompt_text+='\n原视频抽帧复刻：\n'+frame_note
        if len(upload_images)==1 and len(job['图片'])>1:
            prompt_text=re.sub(r'<Picture\s*\d+>', '<Picture 1>',prompt_text)
            prompt_text=re.sub(r'(?:Picture|图片)\s*\d+', '图片1',prompt_text)
    if len(prompt_text)>7600:raise ValueError('加入复刻帧说明后提示词过长，未提交；请精简分镜。')
    import product_strict_rules
    product_strict_rules.validate_product_images(job.get('产品',''),upload_images,job.get('图片映射'))
    is_board='桌板' in str(job.get('产品','')) or '菜板' in str(job.get('产品',''))
    for idx_img,value in enumerate(upload_images):
        path=Path(value);mime=mimetypes.guess_type(path.name)[0]
        if mime not in ('image/png','image/jpeg','image/webp'):raise ValueError('参考图仅支持PNG、JPEG、WebP。')
        url=upload(path,mime)
        role='first_frame' if (is_board and idx_img==0) else 'reference'
        media_inputs.append({'kind':'image','role':role,'url':url})
        uploaded_map.append({'类型':'image','角色':role,'文件':str(path),'url':url})
    if not 1<=len(media_inputs)<=9:raise ValueError('需要1–9张参考图。')
    ref_audio=None if job.get('无音频模式') else (Path(job['参考音频']) if job.get('参考音频') and Path(job['参考音频']).is_file() else None)
    if not ref_audio and not job.get('无音频模式'):
        import secrets as _sec
        _adir=Path(__file__).resolve().parent/'参考音频库'
        _afiles=sorted([p for p in _adir.glob('*') if p.is_file() and p.suffix.lower() in ('.mp3','.wav','.m4a')]) if _adir.is_dir() else []
        if _afiles:ref_audio=_sec.choice(_afiles)
    if ref_audio:
        audio_upload=upload_audio_fn or _upload_public_audio
        audio_url=audio_upload(ref_audio,mimetypes.guess_type(ref_audio.name)[0])
        media_inputs.append({'kind':'audio','role':'audio_reference','url':audio_url})
        uploaded_map.append({'类型':'audio','文件':str(ref_audio),'url':audio_url})
    save(batch/'上传参考图链接.json',uploaded_map)
    def _default_resolution(model_id):
        low=str(model_id or '').lower()
        if _active_video_base()==EVA_BASE:
            if '满血' in str(model_id or '') or low in ('h3-video','h3-video-frames'):return '480p'
            if '480p' in low:return '480p'
            if '1080p' in low:return '1080p'
            return '720p'
        if model_id=='MiniMax-H3':return '768p'
        if model_id in ('kling-4.0-flash','kling-3.0','kling-4.0'):return '720p'
        return '480p'
    chosen=(job.get('豆包模型') or '').strip() or MODEL
    dur=15 if int(duration)<15 else int(duration)
    res_name=_default_resolution(chosen)
    strict_txt=product_strict_rules.video_positive_rules(job.get('产品',''))
    prompt_text=_fit_prompt(prompt_text+'\n'+strict_txt,6500)
    if _active_video_base()==EVA_BASE:
        eva_body={'model':chosen,'prompt':prompt_text,'seconds':dur,'resolution':res_name,'aspect_ratio':'9:16'}
        ref_imgs=[m['url'] for m in media_inputs if m.get('kind')=='image' and m.get('url')]
        ref_auds=[m['url'] for m in media_inputs if m.get('kind')=='audio' and m.get('url')]
        if ref_imgs:eva_body['reference_images']=ref_imgs
        if ref_auds:eva_body['reference_audios']=ref_auds
        return eva_body
    return {'model':chosen,'prompt':prompt_text,'duration_seconds':dur,'duration':dur,'seconds':dur,'resolution':res_name,'resolution_name':res_name,'aspect_ratio':'9:16','media_inputs':media_inputs}

def _extract_video_url(response):
    candidates = [
        response.get('video_url'),
        response.get('url'),
        (response.get('content') or {}).get('video_url') if isinstance(response.get('content'), dict) else None,
        (response.get('output') or {}).get('video_url') if isinstance(response.get('output'), dict) else None,
        (response.get('output') or {}).get('url') if isinstance(response.get('output'), dict) else None,
    ]
    data = response.get('data') if isinstance(response.get('data'), dict) else {}
    if data:
        candidates.extend([
            data.get('video_url'),
            data.get('url'),
            (data.get('content') or {}).get('video_url') if isinstance(data.get('content'), dict) else None,
            (data.get('output') or {}).get('video_url') if isinstance(data.get('output'), dict) else None,
            (data.get('output') or {}).get('url') if isinstance(data.get('output'), dict) else None,
        ])
    for item in candidates:
        if isinstance(item, str) and item.startswith('https://'):
            return item
    return ''

def request(secret,method='GET',task=None,body=None):
    secret=_effective_secret(secret)
    if not isinstance(secret,str) or not secret.strip():raise ValueError('视频API密钥为空，请重新配置。')
    secret=secret.strip()
    if any(ord(c)>127 or ord(c)<33 for c in secret):raise ValueError('API密钥格式异常：含中文、空白或不可见字符。请在设置中填写正确令牌；尚未发送请求。')
    import ssl
    from urllib.request import build_opener,ProxyHandler,HTTPSHandler
    ctx=ssl.create_default_context()
    ctx.options|=getattr(ssl,'OP_IGNORE_UNEXPECTED_EOF',0)
    direct_opener=build_opener(ProxyHandler({}),HTTPSHandler(context=ctx))
    payload=json.dumps(body).encode() if body is not None else None
    headers={'Authorization':'Bearer '+secret,'Content-Type':'application/json','User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'}
    suffix='/'+task if task else ''
    active_base=_active_video_base()
    attempts=[(active_base+suffix,False),(active_base+suffix,True)]
    if active_base==BASE:
        attempts.extend([
            (BASE.replace('https://api.foo','https://cf.api.foo')+suffix,True),
            (BASE.replace('https://api.foo','https://cf.api.foo')+suffix,False),
        ])
    try:
        last_net_err=None
        for idx,(url,no_proxy) in enumerate(attempts):
            req=Request(url,payload,headers,method=method)
            try:
                resp_cm=direct_opener.open(req,timeout=180) if no_proxy else urlopen(req,timeout=180,context=ctx)
                with resp_cm as response:return json.load(response) if method!='DELETE' else {}
            except HTTPError:
                raise
            except (URLError,OSError) as net_err:
                last_net_err=net_err
                if idx<len(attempts)-1:time.sleep(1.5)
        raise last_net_err
    except HTTPError as error:
        try:raw_err=error.read(16000).decode('utf-8','replace').strip()
        except OSError:raw_err=''
        try:parsed=json.loads(raw_err) if raw_err else {}
        except ValueError:parsed={}
        detail=parsed.get('error',{}) if isinstance(parsed,dict) else {}
        code=detail.get('code','') if isinstance(detail,dict) else ''
        server_msg=(detail.get('message','') if isinstance(detail,dict) else '') or (parsed.get('message','') if isinstance(parsed,dict) else '') or (parsed.get('detail','') if isinstance(parsed,dict) else '') or raw_err[:400]
        message={401:'鉴权失败：请在设置→豆包 API 密钥中填写 api.foo 可用的令牌（不能使用火山方舟 ark- 密钥或豆包客户端账号）。',403:'没有当前模型/接口权限，请在 api.foo 控制台核对令牌权限与余额。',404:'任务或模型不存在，请核对任务ID与模型ID（如 seedance-2.0-mini）。'}.get(error.code,'请求被服务端拒绝，请核对模型、参数及 api.foo 控制台。')
        if code=='ModelNotOpen':message='当前账号尚未开通此模型，请在控制台开通对应 Seedance 模型后再生成。'
        if server_msg:message=message+' 服务端返回：'+str(server_msg)
        failure=ValueError('豆包API请求失败 HTTP '+str(error.code)+(' ['+code+']' if code else '')+'；'+message)
        failure.api_code=code
        failure.http_status=error.code
        raise failure from None

def preflight(secret):
    # Small read-only request: test credentials BEFORE transmitting image payload.
    try:request(secret,task='xwy-auth-diagnostic-nonexistent')
    except ValueError as error:
        if getattr(error,'http_status',None) in (400,404):return
        raise

def submit(batch,secret):
    from creative_versions import save,read
    batch=Path(batch);record=batch/'RunningHub任务.json'
    if record.exists():
        task=read(record).get('taskId')
        if not task:raise ValueError('豆包提交结果待核对，禁止重复扣费。')
        return task
    preflight(secret)
    body=payload(batch)
    (batch/'实际发送提示词.txt').write_text(body['prompt'],encoding='utf-8')
    # Exclusive durable marker BEFORE network request; ambiguous errors never auto resubmit.
    with record.open('x') as f:json.dump({'provider':'Doubao','host':'api.foo','提交时间':time.time()},f)
    try:response=request(secret,'POST',body=body)
    except UnicodeEncodeError:
        save(record,{'provider':'Doubao','提交时间':time.time(),'确认未发出':True,'原因':'HTTP请求头编码失败，请求未发出'})
        raise ValueError('豆包API密钥格式异常，请求未发出，可直接删除任务。')
    except ValueError as error:
        if '尚未发送请求' in str(error) or '密钥为空' in str(error) or getattr(error,'http_status',None) in (400,401,403,404):
            save(record,{'provider':'Doubao','host':'api.foo','提交时间':time.time(),'确认未发出':True,'原因':str(error)[:300]})
        raise
    data=response.get('data') if isinstance(response.get('data'),dict) else {}
    task_id=response.get('id') or response.get('task_id') or data.get('id') or data.get('task_id')
    if not task_id:raise ValueError('豆包未返回任务ID，请到 api.foo 控制台核对。')
    save(record,{'provider':'Doubao','host':'api.foo','taskId':task_id,'提交时间':time.time()})
    return task_id

def query(secret,task):
    raw=request(secret,task=task)
    data=raw.get('data') if isinstance(raw.get('data'),dict) else {}
    merged={**data,**raw}
    raw_status=raw.get('status') or data.get('status') or ''
    status={'succeeded':'SUCCESS','completed':'SUCCESS','success':'SUCCESS','failed':'FAILED','error':'FAILED','cancelled':'CANCELED','canceled':'CANCELED','expired':'FAILED'}.get(str(raw_status).lower(),raw_status)
    url=_extract_video_url(merged)
    if url:
        content=dict(merged.get('content')) if isinstance(merged.get('content'),dict) else {}
        content.setdefault('video_url',url)
        merged['content']=content
    merged['id']=merged.get('id') or merged.get('task_id') or task
    merged['status']=status
    return merged

def fetch(batch,response,secret=None):
    from delivery import export_clip
    from creative_versions import key as get_key
    batch=Path(batch);task=response.get('id') or response.get('task_id') or 'video';dest=batch/'03_H3生成视频'/f'RunningHub_{task}.mp4'
    if not dest.exists():
        url=_extract_video_url(response)
        headers={}
        if not url.startswith('https://'):
            if not task or task=='video':raise ValueError('豆包成片地址尚未就绪。')
            token=(secret or get_key('Doubao')).strip()
            url=f'{BASE}/{task}/content'
            headers={'Authorization':'Bearer '+token}
        dest.parent.mkdir(exist_ok=True);tmp=dest.with_suffix('.part')
        req=Request(url,headers=headers) if headers else url
        with urlopen(req,timeout=180) as stream,tmp.open('wb') as f:shutil.copyfileobj(stream,f)
        if not tmp.stat().st_size:raise ValueError('成片下载为空。')
        tmp.replace(dest)
    from creative_versions import strip_audio_if_silent,read
    strip_audio_if_silent(batch,dest)
    _job=read(batch/'创作任务.json',{})
    if not (_job.get('豆包30秒续接') or _job.get('豆包长片总秒')):
        export_clip(Path(__file__).resolve().parent,batch,dest)
    return dest


def extract_tail_frame(video_path,out_jpg):
    """Extract the exact last frame of a video as a clean JPEG for seamless continuation."""
    import studio as s
    video_path=Path(video_path);out_jpg=Path(out_jpg)
    out_jpg.parent.mkdir(parents=True,exist_ok=True)
    dur,_=s.probe(video_path)
    seek=max(0.0,float(dur)-0.08)
    s.ff('-y','-ss',f'{seek:.3f}','-i',str(video_path),'-frames:v','1','-q:v','2',str(out_jpg))
    if not out_jpg.is_file() or out_jpg.stat().st_size==0:
        raise ValueError('截取第1段尾帧失败，无法续接第2段。')
    return out_jpg


def concat_videos(part1,part2,out_mp4,silent=False):
    """Concatenate two segments with a smooth 0.35s crossfade transition."""
    from finished_join import join_with_transition
    part1=Path(part1);part2=Path(part2);out_mp4=Path(out_mp4)
    tmp=out_mp4.with_suffix('.merged.mp4')
    try:
        join_with_transition([part1,part2],tmp,fade=0.35,silent=silent)
        if not tmp.is_file() or tmp.stat().st_size==0:
            raise ValueError('两段视频转场合成失败。')
        tmp.replace(out_mp4)
    finally:
        if tmp.exists():
            try:tmp.unlink()
            except OSError:pass
    return out_mp4


def continue_30s(batch,seg1_clip,secret,on_status=None,target_total=30):
    """Continue any long video up to 240s (4 min) in <=15s segments via tail-frame + xfade."""
    from creative_versions import read,save,strip_audio_if_silent
    from delivery import export_clip
    batch=Path(batch);seg1_clip=Path(seg1_clip);job=read(batch/'创作任务.json',{})
    target_total=min(240,max(15,int(target_total or 30)))
    cur_clip=seg1_clip.with_name('seg1_'+seg1_clip.name)
    if not cur_clip.exists():
        shutil.copy2(seg1_clip,cur_clip)
    shutil.copy2(cur_clip,seg1_clip)
    remaining=target_total-15
    seg_idx=2
    job_imgs=job.get('图片') or []
    silent=bool(job.get('无音频模式'))
    idea=str(job.get('用户想法') or '').strip()
    extra_ref_note=(f'，图3–图{1+len(job_imgs[:4])}为对应演示果蔬/食材参考图' if len(job_imgs)>1 else '')
    while remaining>=4:
        seg_sec=min(15,remaining)
        tail_jpg=extract_tail_frame(seg1_clip,batch/f'02_产品三视图/seg{seg_idx-1}_tail.jpg')
        tail_url=_upload_public_image(tail_jpg)
        media_inputs=[{'kind':'image','role':'reference','url':tail_url}]
        for p in job_imgs[:4]:
            media_inputs.append({'kind':'image','role':'reference','url':_upload_public_image(Path(p))})
        if not silent and job.get('参考音频') and Path(job['参考音频']).is_file():
            media_inputs.append({'kind':'audio','role':'audio_reference','url':_upload_public_audio(Path(job['参考音频']))})
        is_last=(remaining<=15)
        cont_prompt=(
            f'生成{seg_sec}秒、9:16竖屏写实商业产品短视频（长视频第{seg_idx}段尾帧续接）。\n'
            f'【关键衔接要求】图1是前一段视频的最后一帧画面，图2是产品主体参考图{extra_ref_note}。请严格从图1最后一帧的场景、人物手部姿势与产品状态无缝延续拍摄。'
            +('最后3秒双手持完整产品做清晰收尾展示。' if is_last else '继续展示产品核心使用演示，动作连贯自然。')
            +('\n【用户创意方向】'+idea if idea else '')
            +('\n【纯画面无音频】画面自然真实、有人情味，动作干净利落（剪刀一剪即断不反复剪、产品不变形不穿模）；全片完全静音，不要任何口播、人声、音乐或字幕。' if silent else '\n【干净利落 + 自然人情味 + 快节奏轻快BGM】画面保持真实居家生活人情味与放松真人手部动作，产品不变形不穿模，剪刀一剪即断干脆利落；延续同一位自然亲切、带真实情绪的普通话女声（严禁机械感），搭配 120–128 BPM 轻快无歌词 BGM，画面无任何字幕或水印。')
        )
        import product_strict_rules
        chosen=(job.get('豆包模型') or '').strip() or MODEL
        seg_rules=product_strict_rules.video_positive_rules(job.get('产品',''))
        res_name=_default_resolution(chosen)
        if _active_video_base()==EVA_BASE:
            body={'model':chosen,'prompt':_fit_prompt(cont_prompt+'\n'+seg_rules,6500),'seconds':seg_sec,'resolution':res_name,'aspect_ratio':'9:16'}
            ref_imgs=[m['url'] for m in media_inputs if m.get('kind')=='image' and m.get('url')]
            ref_auds=[m['url'] for m in media_inputs if m.get('kind')=='audio' and m.get('url')]
            if ref_imgs:body['reference_images']=ref_imgs
            if ref_auds:body['reference_audios']=ref_auds
        else:
            body={'model':chosen,'prompt':_fit_prompt(cont_prompt+'\n'+seg_rules,6500),'duration_seconds':seg_sec,'duration':seg_sec,'resolution':res_name,'aspect_ratio':'9:16','media_inputs':media_inputs}
        resp=request(secret,'POST',body=body)
        data=resp.get('data') if isinstance(resp.get('data'),dict) else {}
        task_n=resp.get('id') or resp.get('task_id') or data.get('id') or data.get('task_id')
        if not task_n:
            raise ValueError(f'第{seg_idx}段未返回任务ID。')
        save(batch/f'豆包第{seg_idx}段任务.json',{'taskId':task_n,'秒数':seg_sec,'提交时间':time.time()})
        while True:
            if on_status:on_status(f'第{seg_idx}段（{seg_sec}秒）生成中（{task_n[:12]}…）')
            q=query(secret,task_n)
            st=q.get('status')
            if st=='SUCCESS':
                seg_clip=batch/'03_H3生成视频'/f'seg{seg_idx}_{task_n}.mp4'
                url=_extract_video_url(q)
                headers={} if url.startswith('https://') else {'Authorization':'Bearer '+secret.strip()}
                if not url.startswith('https://'):url=f'{BASE}/{task_n}/content'
                tmp=seg_clip.with_suffix('.part')
                with urlopen(Request(url,headers=headers) if headers else url,timeout=180) as stream,tmp.open('wb') as f:shutil.copyfileobj(stream,f)
                tmp.replace(seg_clip)
                concat_videos(seg1_clip,seg_clip,seg1_clip,silent=silent)
                break
            if st in ('FAILED','CANCELLED','CANCELED'):
                raise ValueError(f'第{seg_idx}段生成失败：'+str(q.get('failedReason') or q.get('error') or st))
            time.sleep(15)
        remaining-=seg_sec
        seg_idx+=1
    strip_audio_if_silent(batch,seg1_clip)
    export_clip(Path(__file__).resolve().parent,batch,seg1_clip)
    return seg1_clip
