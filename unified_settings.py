"""One settings surface, clearly separated API/account channels and fixed prompt versions."""
from pathlib import Path
import json,subprocess,os,copy
import tkinter as tk
from tkinter import ttk,filedialog as fd,messagebox as mb,simpledialog
from PIL import Image,ImageOps,ImageTk
from channel_settings import defaults

def read(path):
    p=Path(path);return json.loads(p.read_text()) if p.is_file() else {}
def save(path,data):
    p=Path(path);temp=p.with_suffix(p.suffix+'.tmp');temp.write_text(json.dumps(data,ensure_ascii=False,indent=2));temp.replace(p)

def open_settings(parent,home,on_saved,on_client,run_after=False):
    home=Path(home);config=read(home/'自动工作.local.json');dur=defaults(config)
    bg='#e8f4ed';fg='#163e32';muted='#527064'
    dialog=tk.Toplevel(parent);dialog.title('创作与生成设置');dialog.geometry('1040x850');dialog.minsize(800,640);dialog.configure(bg=bg)
    footer=tk.Frame(dialog,bg=bg,padx=24,pady=14);footer.pack(side='bottom',fill='x')
    canvas=tk.Canvas(dialog,bg=bg,highlightthickness=0);scroll=ttk.Scrollbar(dialog,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y');canvas.pack(fill='both',expand=True);canvas.configure(yscrollcommand=scroll.set)
    form=tk.Frame(canvas,bg=bg,padx=26,pady=22);slot=canvas.create_window(0,0,window=form,anchor='nw')
    form.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(slot,width=e.width))
    dialog.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta) if abs(e.delta)<10 else -int(e.delta/120),'units'))
    def label(where,text,size=12,bold=False):
        w=tk.Label(where,text=text,bg=bg,fg=fg if bold else muted,font=('PingFang SC',size,'bold' if bold else 'normal'),anchor='w',justify='left',wraplength=880);w.pack(anchor='w',pady=(3,5));return w
    def section(title):
        p=tk.Frame(form,bg=bg);p.pack(fill='x',pady=(14,3));label(p,title,16,True);return p
    label(form,'创作与生成设置',24,True);label(form,'先选渠道，再检查参考图、提示词和时长。批量与保存设置统一放在最后。')
    channels=section('01  生成方式')
    tabs=ttk.Notebook(channels);tabs.pack(fill='x')
    api_tab=tk.Frame(tabs,bg=bg,padx=14,pady=12)
    tabs.add(api_tab,text='API 生成')
    api=tk.StringVar(value=config.get('视频生成渠道','豆包API') if config.get('视频生成渠道') in ('RunningHub','豆包API') else '豆包API')
    row=tk.Frame(api_tab,bg=bg);row.pack(fill='x')
    for title,value in [('api.foo 视频接口','豆包API')]:ttk.Radiobutton(row,text=title,variable=api,value=value).pack(side='left',padx=(0,24))
    label(api_tab,'点击下方按钮即可直接填写或更换 API 密钥（仅保存在本机钥匙串）。')
    keyrow=tk.Frame(api_tab,bg=bg);keyrow.pack(fill='x',pady=4)
    def key(service):
        secret=simpledialog.askstring(service+' API 密钥','输入密钥，仅保存到本机钥匙串。',show='*',parent=dialog)
        if not secret:return
        secret=secret.strip()
        if not 16<=len(secret)<=256 or any(c.isspace() for c in secret):return mb.showerror('密钥格式','请填写完整密钥。',parent=dialog)
        result=subprocess.run(['/usr/bin/security','add-generic-password','-U','-s','H3Studio.'+service,'-a',os.environ.get('USER','user'),'-w',secret],capture_output=True)
        if result.returncode:return mb.showerror('保存失败','请检查本机钥匙串。',parent=dialog)
        os.environ[service.upper()+'_API_KEY']=secret
        notice.config(text=service+' 密钥已保存到本机。')
    relay_site=tk.StringVar(value=config.get('中转站点','api.foo'))
    srow=tk.Frame(api_tab,bg=bg);srow.pack(fill='x',pady=(2,6))
    tk.Label(srow,text='API 中转站点',bg=bg,fg=muted).pack(side='left',padx=(0,12))
    for site in ('api.foo','EVA API (eveapis.com)'):ttk.Radiobutton(srow,text=site,variable=relay_site,value=site).pack(side='left',padx=(0,18))
    for title,service in [('api.foo 密钥','Doubao'),('EVA 密钥','EVA'),('Gemini 密钥','Gemini'),('GPT 密钥','GPT'),('Claude 密钥','Claude')]:ttk.Button(keyrow,text=title,command=lambda s=service:key(s)).pack(side='left',padx=(0,8))
    MODEL_OPTIONS=[
        'seedance2.0-mini (15s: ¥1.20 | 30s: ¥2.40 / 480p)',
        'MiniMax-H3 (15s: ¥1.35 | 30s: ¥2.70 / 768p)',
        'MiniMax-H3-Lite (15s: ¥1.80 | 30s: ¥3.60 / 480p)',
        'MiniMax-H3-Max-Turbo (15s: ¥2.25 | 30s: ¥4.50 / 480p)',
        'wan3.0-video (15s: ¥2.25 | 30s: ¥4.50 / 480p)',
        'seedance2.0-fast (15s: ¥2.55 | 30s: ¥5.10 / 480p)',
        'happywan (15s: ¥3.00 | 30s: ¥6.00 / 480p)',
        'happyhorse-1.1-i2v (15s: ¥4.05 | 30s: ¥8.10 / 480p)',
        'happyhorse-1.1-r2v (15s: ¥4.05 | 30s: ¥8.10 / 480p)',
        'happyhorse-1.1-t2v (15s: ¥4.05 | 30s: ¥8.10 / 480p)',
        'wan3.0-video-prime (15s: ¥4.65 | 30s: ¥9.30 / 480p)',
        'happywan-prime (15s: ¥4.80 | 30s: ¥9.60 / 480p)',
        'seedance-2-5-flash (15s: ¥4.95 | 30s: ¥9.90 / 480p)',
        'seedance-2.0 (15s: ¥4.95 | 30s: ¥9.90 / 480p)',
        'MiniMax-H3-Max (15s: ¥5.10 | 30s: ¥10.20 / 480p)',
        'Seedance2.0-4k (15s: ¥6.15 | 30s: ¥12.30 / 480p)',
        'kling-4.0-flash (15s: ¥6.75 | 30s: ¥13.50 / 720p)',
        'seedance2.5 (15s: ¥7.50 | 30s: ¥15.00 / 480p)',
        'kling-3.0 (15s: ¥10.20 | 30s: ¥20.40 / 720p)',
        'kling-4.0 (15s: ¥11.25 | 30s: ¥22.50 / 720p)',
        'seedance-2.5-yl (XQAPI 专属)',
    ]
    EVA_MODELS=read(home/'eva_models_cache.json') or ['seedance-2.0-mini-480p  |  按条 ¥0.50/条','h3-30s-portrait  |  按条 ¥0.30/条']
    def _model_id(val):
        if '  |  ' in val:return val.split('  |  ',1)[0].strip()
        return val.split(' (',1)[0].strip()
    def _all_video_opts():return EVA_MODELS if 'EVA' in relay_site.get() else MODEL_OPTIONS
    def _model_label(mid):
        mid=(mid or 'seedance2.0-mini').strip()
        for opt in (MODEL_OPTIONS+EVA_MODELS):
            if _model_id(opt)==mid:return opt
        return mid
    cloud=read(config.get('云端配置',''));workflow=tk.StringVar(value=cloud.get('workflowId',''));model=tk.StringVar(value=_model_label(config.get('豆包模型','seedance2.0-mini')))
    apifields=tk.Frame(api_tab,bg=bg);apifields.pack(fill='x',pady=6)
    tk.Label(apifields,text='视频模型（已标单条/15s价格，可手输）',bg=bg,fg=muted).grid(row=1,column=0,sticky='w',padx=(0,10),pady=4)
    model_combo=ttk.Combobox(apifields,textvariable=model,values=_all_video_opts())
    model_combo.grid(row=1,column=1,sticky='ew',pady=4)
    def _on_site_change(*_):
        opts=_all_video_opts()
        model_combo.configure(values=opts)
        if _model_id(model.get()) not in [_model_id(o) for o in opts]:model.set(opts[0])
    relay_site.trace_add('write',_on_site_change)
    text_ai=tk.StringVar(value=config.get('文案AI','Gemini'))
    tk.Label(apifields,text='文案策划 AI（Gemini / GPT / Claude）',bg=bg,fg=muted).grid(row=2,column=0,sticky='w',padx=(0,10),pady=4)
    ttk.Combobox(apifields,textvariable=text_ai,values=['Gemini','GPT','Claude'],state='readonly').grid(row=2,column=1,sticky='ew',pady=4)
    TEXT_AI_MODELS=[
        'Gemini 4 Hydrogen (每次约¥0.0019)',
        'Gemini 4 Argon (每次约¥0.0052)',
        'Gemini 4 Neon (每次约¥0.0078)',
        'Gemini 4 Carbon (每次约¥0.0104)',
        'Gemini 3.1 Pro (每次约¥0.0041)',
        'Gemini 2.5 Flash (每次约¥0.0010)',
        'GPT-6.3 Astra (每次约¥0.0016)',
        'GPT-6.2 Sol (每次约¥0.0004)',
        'GPT-6.1 Terra (每次约¥0.0002)',
        'GPT-6 Luna (每次约¥0.0003)',
        'GPT-5.6 Luna (每次约¥0.0032)',
        'GPT-5.6 Sol (每次约¥0.0008)',
        'Claude Opus 5.5 (每次约¥0.0013)',
        'Claude Opus 5 (每次约¥0.0016)',
        'Claude Sonnet 5.5 (每次约¥0.0006)',
        'Claude Haiku 5.5 (每次约¥0.0002)',
        'Claude Opus 4.6 (每次约¥0.0016)',
        'Claude Sonnet 4.6 (每次约¥0.0010)',
    ]
    def _text_model_label(mid):
        mid=(mid or 'Gemini 4 Hydrogen').strip()
        for opt in TEXT_AI_MODELS:
            if _model_id(opt)==mid:return opt
        return mid
    text_ai_model=tk.StringVar(value=_text_model_label(config.get('文案AI模型','Gemini 4 Hydrogen')))
    tk.Label(apifields,text='文案 AI 模型 ID（可自选或手动输入）',bg=bg,fg=muted).grid(row=3,column=0,sticky='w',padx=(0,10),pady=4)
    ttk.Combobox(apifields,textvariable=text_ai_model,values=TEXT_AI_MODELS).grid(row=3,column=1,sticky='ew',pady=4)
    apifields.columnconfigure(1,weight=1)
    account=tk.StringVar(value=config.get('账号入口','豆包客户端'))
    account_model=tk.StringVar(value=config.get('豆包账号模型','Seedance 2.0 Mini'))
    refs=section('02  图片参考')
    refnote=label(refs,'')
    gallery=tk.Frame(refs,bg=bg);gallery.pack(fill='x')
    from reference_nine import select
    h3rows=select(config) if config.get('九图模式') else [{'名称':f'参考图{i+1}','文件':p} for i,p in enumerate(config.get('创作参考图片',[]))]
    spec=read(config.get('豆包固定方案',''));doubaorows=copy.deepcopy(spec.get('参考图',[])) or copy.deepcopy(h3rows)
    groups={'H3':copy.deepcopy(h3rows),'豆包':doubaorows};changed=set();photos=[]
    def selected_group():return 'H3' if tabs.select()==str(api_tab) and api.get()=='RunningHub' else '豆包'
    def replace_image(group,index):
        path=fd.askopenfilename(title='替换 '+groups[group][index]['名称']+'（保留该编号用途）',filetypes=[('图片','*.png *.jpg *.jpeg *.webp')],parent=dialog)
        if not path:return
        try:
            with Image.open(path) as image:image.verify()
        except OSError:return mb.showerror('图片无效','请选择正常图片。',parent=dialog)
        groups[group][index]['文件']=path;changed.add(group);render_gallery()
    def render_gallery(*_):
        for child in gallery.winfo_children():child.destroy()
        photos.clear();group=selected_group();rows=groups[group]
        if group=='豆包' and config.get('水果参考图库'):
            refnote.config(text=f'api.foo 随机图库 · 每次生成与 H3 一样自动随机抽取 1 张产品图 + 3 张果蔬图 · 点击下方图片可替换')
        elif group=='Seed':
            refnote.config(text=f'api.foo 参考图 · {len(rows)} 张（按产品素材图库智能抽取，有食材图随机抽、无食材图自动单产品图）')
        else:
            refnote.config(text=f'{group} 独立参考图 · {len(rows)} 张 · 点击图片替换，编号和用途保持不变')
        for i,row in enumerate(rows):
            tile=tk.Frame(gallery,bg=bg);tile.grid(row=i//5,column=i%5,sticky='nsew',padx=(0,12),pady=5)
            try:
                with Image.open(row['文件']) as img:
                    preview=Image.new('RGB',(132,88),'white');im=ImageOps.contain(ImageOps.exif_transpose(img).convert('RGBA'),(132,88));preview.paste(im,((132-im.width)//2,(88-im.height)//2),im)
                    photo=ImageTk.PhotoImage(preview,master=dialog);photos.append(photo)
                    ttk.Button(tile,image=photo,command=lambda g=group,n=i:replace_image(g,n)).pack(anchor='w')
            except (OSError,KeyError):ttk.Button(tile,text='选择图片',command=lambda g=group,n=i:replace_image(g,n)).pack()
            tk.Label(tile,text=f'{i+1:02}  {row["名称"]}',bg=bg,fg=fg).pack(anchor='w')
        for n in range(5):gallery.columnconfigure(n,weight=1)
    reference=tk.StringVar(value=config.get('创作参考视频',''))
    row=tk.Frame(refs,bg=bg);row.pack(fill='x',pady=(10,0));label(row,'对标视频（选填）')
    ttk.Entry(row,textvariable=reference).pack(side='left',fill='x',expand=True)
    def pick_video():
        p=fd.askopenfilename(title='选择对标视频',filetypes=[('视频','*.mp4 *.mov *.mkv *.webm')],parent=dialog)
        if p:reference.set(p)
    ttk.Button(row,text='选择视频',command=pick_video).pack(side='left',padx=8);ttk.Button(row,text='清空',command=lambda:reference.set('')).pack(side='left')
    from ref_audio import library_dir as audio_lib_dir,list_audios as list_ref_audios
    has_audio=tk.BooleanVar(value=not bool(config.get('无音频模式',False)))
    srow=tk.Frame(refs,bg=bg);srow.pack(fill='x',pady=(12,0))
    ttk.Checkbutton(srow,text='生成音频（打勾 ✓ = 有音频；不勾选 ✗ = 无音频纯画面，自己配音）',variable=has_audio).pack(side='left')
    ref_audio_on=tk.BooleanVar(value=config.get('启用随机参考音频',True))
    arow=tk.Frame(refs,bg=bg);arow.pack(fill='x',pady=(6,0))
    ttk.Checkbutton(arow,text='启用随机参考音频（打勾 ✓ = 随机挑 1 条音色上传；不勾选 ✗ = 不使用参考音频）',variable=ref_audio_on).pack(side='left')
    audio_info=label(refs,'')
    def refresh_audio_info():
        files=list_ref_audios(home,config)
        names='、'.join(p.name for p in files[:5])+('…' if len(files)>5 else '')
        audio_info.config(text=f'参考音频库（{len(files)} 条）：{names or "暂无，请点击添加"}')
    def add_ref_audios():
        import shutil
        picked=fd.askopenfilenames(title='选择要加入参考音频库的音频文件',filetypes=[('音频','*.mp3 *.wav *.m4a *.flac *.ogg *.aac')],parent=dialog)
        if not picked:return
        folder=audio_lib_dir(home,config)
        for src in picked:
            p=Path(src)
            shutil.copy2(p,folder/p.name)
        refresh_audio_info();notice.config(text=f'已添加 {len(picked)} 条参考音频到参考音频库。')
    def open_audio_dir():
        subprocess.Popen(['/usr/bin/open',str(audio_lib_dir(home,config))])
    abtn=tk.Frame(refs,bg=bg);abtn.pack(fill='x',pady=(2,0))
    ttk.Button(abtn,text='添加参考音频',command=add_ref_audios).pack(side='left',padx=(0,10))
    ttk.Button(abtn,text='打开参考音频文件夹',command=open_audio_dir).pack(side='left')
    refresh_audio_info()
    prompts=section('03  固定提示词与独立时长')
    h3policy=tk.StringVar(value='DeepSeek API随机20–30秒')
    policyrow=tk.Frame(prompts,bg=bg);policyrow.pack(fill='x',pady=5)
    tk.Label(policyrow,text='H3时长方式',bg=bg,fg=fg,width=16,anchor='w').pack(side='left')
    ttk.Combobox(policyrow,textvariable=h3policy,values=['DeepSeek API随机20–30秒'],state='readonly',width=25).pack(side='left')
    h3sec=tk.StringVar(value=str(dur['H3指定秒数'] or 25));dbsec=tk.StringVar(value=str(dur['豆包指定秒数']))
    def view_prompt(group):
        path=Path(config['全文固定提示词文件']) if group=='H3' else Path(spec.get('提示词',''))
        if not path.is_file():return mb.showinfo('提示词','该渠道尚未固定提示词。',parent=dialog)
        viewer=tk.Toplevel(dialog);viewer.title(group+' 固定提示词');viewer.geometry('840x650')
        area=tk.Text(viewer,wrap='word',bg=bg,fg=fg,padx=18,pady=18);ys=ttk.Scrollbar(viewer,command=area.yview);ys.pack(side='right',fill='y');area.configure(yscrollcommand=ys.set);area.pack(fill='both',expand=True);area.insert('1.0',path.read_text());area.configure(state='disabled')
    for group,variable,limit in [('H3',h3sec,30),('api.foo',dbsec,240)]:
        row=tk.Frame(prompts,bg=bg);row.pack(fill='x',pady=6)
        tk.Label(row,text=group+' 视频时长',bg=bg,fg=fg,width=16,anchor='w').pack(side='left')
        if group=='api.foo':
            ttk.Combobox(row,textvariable=variable,values=['14','15','30','60','90','120','180','240'],state='normal',width=7).pack(side='left')
            tk.Label(row,text='秒总成片（可选30/60/90/120等或自填，最长240秒；API分段计费）',bg=bg,fg=muted).pack(side='left',padx=6)
        else:
            ttk.Spinbox(row,from_=1,to=limit,textvariable=variable,width=7,state='disabled').pack(side='left');tk.Label(row,text='秒',bg=bg,fg=muted).pack(side='left',padx=6)
        ttk.Button(row,text='查看 '+group+' 固定提示词',command=lambda g=group:view_prompt(g)).pack(side='left',padx=16)
    label(prompts,'产品与动作参考固定模板；DeepSeek设计分镜。复刻按原片时长、节奏和已确认字幕制作；其他创作按所选时长设计新台词。')
    frame_mode=tk.StringVar(value=config.get('复刻帧上传方式','自动'))
    image_cap=tk.StringVar(value=str(config.get('生成模型最多参考图',9)))
    row=tk.Frame(prompts,bg=bg);row.pack(fill='x',pady=6)
    tk.Label(row,text='复刻关键帧',bg=bg,fg=fg,width=16,anchor='w').pack(side='left')
    ttk.Combobox(row,textvariable=frame_mode,values=['自动','9宫格','12宫格'],state='readonly',width=9).pack(side='left')
    tk.Label(row,text='模型图片上限',bg=bg,fg=muted).pack(side='left',padx=8)
    ttk.Combobox(row,textvariable=image_cap,values=[str(i) for i in range(1,10)],state='readonly',width=4).pack(side='left')
    label(prompts,'关键帧会实际上传给生成模型。多图名额不足则拼宫格；仅支持1图时，产品身份和动作帧合在1张中。')
    batch=section('04  排队与成片保存')
    parallel=tk.StringVar(value=str(config.get('同时任务数',3)));row=tk.Frame(batch,bg=bg);row.pack(fill='x');tk.Label(row,text='API同时任务数',bg=bg,fg=muted).pack(side='left',padx=(0,12));ttk.Spinbox(row,from_=1,to=3,textvariable=parallel,width=7).pack(side='left');label(batch,'客户端每次只操作一个上传草稿。')
    delivery=read(home/'成片保存.local.json');output=tk.StringVar(value=delivery.get('保存目录',''));flat_output=tk.StringVar(value=delivery.get('统一保存目录',''));auto_merge=tk.BooleanVar(value=delivery.get('自动合并',True))
    row=tk.Frame(batch,bg=bg);row.pack(fill='x',pady=5);ttk.Entry(row,textvariable=output).pack(side='left',fill='x',expand=True)
    def pick_output():
        p=fd.askdirectory(title='选择成片保存目录',parent=dialog)
        if p:output.set(p)
    ttk.Button(row,text='成片保存位置',command=pick_output).pack(side='left',padx=(10,0))
    frow=tk.Frame(batch,bg=bg);frow.pack(fill='x',pady=5);ttk.Entry(frow,textvariable=flat_output).pack(side='left',fill='x',expand=True)
    def pick_flat_output():
        p=fd.askdirectory(title='选择统一单文件夹保存位置（所有视频直存此处）',parent=dialog)
        if p:flat_output.set(p)
    ttk.Button(frow,text='统一单文件夹位置',command=pick_flat_output).pack(side='left',padx=(10,0));ttk.Checkbutton(batch,text='满意成片自动合并2–3分钟，保留短视频',variable=auto_merge).pack(anchor='w',pady=6)
    notice=label(footer,'配置只在本机保存；保存设置不会生成视频。')
    def apply(start=False):
        try:
            h=float(h3sec.get());d=int(dbsec.get());n=int(parallel.get())
            if not 1<=h<=30 or not 4<=d<=240 or not 1<=n<=3:raise ValueError('H3为1–30秒，api.foo总成片4–240整数秒（超过15秒分段计费），并发为1–3。')
            if reference.get() and not Path(reference.get()).is_file():raise ValueError('对标视频不存在。')
            destination=output.get().strip()
            if destination:Path(destination).expanduser().mkdir(parents=True,exist_ok=True)
            current=read(home/'自动工作.local.json');current.update({'复刻帧上传方式':frame_mode.get(),'生成模型最多参考图':int(image_cap.get())});current.update({'H3指定秒数':None if h3policy.get()=='DeepSeek API随机20–30秒' else h,'H3时长策略':h3policy.get(),'H3随机时长':False,'豆包指定秒数':d,'同时任务数':n,'豆包账号模型':account_model.get(),'豆包模型':_model_id(model.get()),'中转站点':relay_site.get(),'文案AI':text_ai.get(),'文案AI模型':_model_id(text_ai_model.get()),'账号入口':account.get(),'工作方式':'API','视频生成渠道':api.get(),'创作参考视频':reference.get(),'创作指定秒数':None if h3policy.get()=='DeepSeek API随机20–30秒' else h,'随机20到30秒':False,'无音频模式':not has_audio.get(),'启用随机参考音频':ref_audio_on.get(),'参考音频目录':str(audio_lib_dir(home,current))})
            if 'H3' in changed:
                rows=groups['H3'];current['创作参考图片']=[x['文件'] for x in rows]
                if current.get('九图模式'):
                    current['九图产品图']=rows[0]['文件'];current['九图酒瓶图']=rows[-2]['文件'];current['九图Logo图']=rows[-1]['文件']
                    replacements={x['名称']:x['文件'] for x in rows if x.get('角色')=='果蔬'}
                    for item in current['水果参考图库']:
                        if item['名称'] in replacements:item['文件']=replacements[item['名称']]
            if '豆包' in changed:
                if current.get('豆包固定方案'):
                    updated=read(current['豆包固定方案']);updated['参考图']=groups['豆包'];save(current['豆包固定方案'],updated)
                else:
                    rows=groups['豆包'];current['创作参考图片']=[x['文件'] for x in rows]
            flat_dest=flat_output.get().strip()
            if flat_dest:Path(flat_dest).expanduser().mkdir(parents=True,exist_ok=True)
            save(home/'成片保存.local.json',{'保存目录':str(Path(destination).expanduser()) if destination else '', '统一保存目录':str(Path(flat_dest).expanduser()) if flat_dest else '', '自动合并':auto_merge.get()})
            cloudfile=current.get('云端配置')
            if cloudfile and workflow.get().strip()!=cloud.get('workflowId',''):
                updated=read(cloudfile);updated['workflowId']=workflow.get().strip();save(cloudfile,updated)
            save(home/'自动工作.local.json',current);dialog.destroy();on_saved(current,start)
        except (ValueError,OSError,KeyError) as error:mb.showerror('设置未保存',str(error),parent=dialog)
    buttons=tk.Frame(footer,bg=bg);buttons.pack(fill='x')
    ttk.Button(buttons,text='保存设置',command=apply).pack(side='right')
    primary=ttk.Button(buttons,command=lambda:apply(True));primary.pack(side='right',padx=12)
    def update_channel(*_):
        render_gallery();primary.config(text='保存并生成1版')
    tabs.bind('<<NotebookTabChanged>>',update_channel);api.trace_add('write',update_channel);update_channel()
    dialog._settings_test={'tabs':tabs,'api_tab':api_tab,'h3sec':h3sec,'dbsec':dbsec,'gallery':gallery,'form':form,'footer':footer}
    return dialog

def open_prompt_versions(parent,home):
    home=Path(home);config=read(home/'自动工作.local.json');spec=read(config.get('豆包固定方案',''))
    window=tk.Toplevel(parent);window.title('固定提示词规范 · H3 / api.foo');window.geometry('900x700');window.minsize(640,480)
    tabs=ttk.Notebook(window);tabs.pack(fill='both',expand=True,padx=16,pady=16)
    for title,path,seconds in [('MiniMax H3',config.get('全文固定提示词文件',''),config.get('H3指定秒数',25)),('api.foo',spec.get('提示词',''),config.get('豆包指定秒数',14))]:
        frame=ttk.Frame(tabs,padding=12);tabs.add(frame,text=title)
        ttk.Label(frame,text=f'{title} 独立固定版 · {seconds if seconds is not None else '20–30随机'}秒 · 历史基础规范，当前由DeepSeek策划',font=('PingFang SC',15,'bold')).pack(anchor='w',pady=(0,10))
        body=ttk.Frame(frame);body.pack(fill='both',expand=True);text=tk.Text(body,wrap='word',bg='#e8f4ed',fg='#163e32',padx=16,pady=16);ys=ttk.Scrollbar(body,command=text.yview);ys.pack(side='right',fill='y');text.configure(yscrollcommand=ys.set);text.pack(fill='both',expand=True)
        text.insert('1.0',Path(path).read_text() if Path(path).is_file() else '尚未配置该渠道固定提示词。');text.configure(state='disabled')
    return window
