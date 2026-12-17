"""AI chooses bounded silent trims; local ffmpeg executes, preserving the original."""
import json,re,shutil,subprocess
from pathlib import Path

def silence_candidates(clip):
    import studio as s
    exe=s.HOME/'runtime/ffmpeg'
    cmd=[str(exe) if exe.is_file() else 'ffmpeg','-nostdin','-hide_banner','-i',str(clip),'-af','silencedetect=noise=-45dB:d=0.6','-f','null','-']
    out=subprocess.run(cmd,capture_output=True,timeout=180).stderr.decode('utf8','replace')
    begin=None;rows=[]
    for line in out.splitlines():
        m=re.search(r'silence_start: ([\d.]+)',line)
        if m:begin=float(m[1])
        m=re.search(r'silence_end: ([\d.]+)',line)
        if m and begin is not None:
            end=float(m[1])
            if end-begin>=.8:rows.append({'id':len(rows),'start':begin+.2,'end':end-.2})
            begin=None
    return rows

def kept_ranges(duration,candidates,ids):
    allowed={r['id']:r for r in candidates}
    if not isinstance(ids,list) or any(isinstance(i,bool) or not isinstance(i,int) or i not in allowed for i in ids):raise ValueError('AI剪辑返回非法区间，未剪辑原片。')
    cuts=sorted([allowed[i] for i in set(ids)],key=lambda x:x['start'])
    if sum(r['end']-r['start'] for r in cuts)>duration*.15:raise ValueError('AI剪辑删减超15%，已停止，原片保留。')
    cursor=0;ranges=[]
    for r in cuts:
        if r['start']<cursor or not 0<=r['start']<r['end']<=duration:raise ValueError('剪辑区间重叠或越界。')
        if r['start']>cursor:ranges.append((cursor,r['start']))
        cursor=r['end']
    if cursor<duration:ranges.append((cursor,duration))
    return ranges

def finish(batch,clip):
    from creative_versions import read,save,ask,sample_sheet,image_content
    import studio as s
    batch=Path(batch);folder=batch/'AI剪辑';folder.mkdir(exist_ok=True)
    latest=read(batch/'AI剪辑最新.json',{})
    if latest and Path(latest['视频']).is_file():return Path(latest['视频'])
    plan=read(folder/'剪辑方案.json')
    duration,audio=s.probe(Path(clip))
    candidates=silence_candidates(clip) if audio else []
    if not plan:
        marker=folder/'AI剪辑请求已发起.json'
        if marker.exists():raise ValueError('AI剪辑结果待核对，不重复调用。')
        _,times=sample_sheet(clip,folder/'成片采样.jpg',24)
        content=image_content(folder/'成片采样.jpg','生成成片按时间排列的采样画面')
        content.append({'type':'text','text':json.dumps({'时长':duration,'采样时间':times,'允许删除的实际静音区间':candidates,'完整分镜与口播':read(batch/'创作策划.json',{})},ensure_ascii=False)})
        save(marker,{'已发起':True})
        plan=ask(content,'''检查这条生成视频并输出剪辑决策。必须保留完整口播、正确动作和产品收尾，不能单独加速音轨或画面。只能从提供的实际静音区间中挑选确有停顿且可安全删除的区间ID，删除总长不得超过15%；没有合适区间返回空列表。画面采样不能证明未采样时刻无动作，证据不足不删。产品变形或台词错误不是剪切就能修好，写入issues供重做，不伪称已修复。你未直接听辨音色，不声称音频通过。返回JSON：remove_ids整数数组、reason字符串、issues字符串数组。''',batch/'费用')
        kept_ranges(duration,candidates,plan.get('remove_ids'))
        save(folder/'剪辑方案.json',plan)
    ranges=kept_ranges(duration,candidates,plan.get('remove_ids'))
    target=folder/'剪辑成片.mp4'
    if not plan.get('remove_ids'):shutil.copy2(clip,target)
    else:
        args=['-y','-i',str(clip)];filters=[];labels=[]
        for i,(a,b) in enumerate(ranges):
            filters.append(f'[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS[v{i}]');labels.append(f'[v{i}]')
            if audio:filters.append(f'[0:a]atrim=start={a}:end={b},asetpts=PTS-STARTPTS[a{i}]');labels.append(f'[a{i}]')
        filters.append(''.join(labels)+f'concat=n={len(ranges)}:v=1:a={1 if audio else 0}[v]'+('[a]' if audio else ''))
        args+=['-filter_complex',';'.join(filters),'-map','[v]']
        if audio:args+=['-map','[a]','-c:a','aac']
        args+=['-c:v','libx264','-preset','fast','-crf','20','-movflags','+faststart',str(target)]
        s.ff(*args)
    actual,_=s.probe(target)
    if abs(actual-sum(b-a for a,b in ranges))>.3:raise ValueError('AI剪辑结果时长校验失败，原片保留。')
    save(batch/'AI剪辑最新.json',{'原片':str(Path(clip).resolve()),'视频':str(target.resolve()),'方案':str((folder/'剪辑方案.json').resolve()),'是否实际剪切':bool(plan['remove_ids']),'保留区间':ranges,'实际秒数':actual})
    from delivery import settings,checksum,verified_copy
    cfg=settings(s.HOME)
    if cfg.get('保存目录'):
        dest=Path(cfg['保存目录'])/'AI剪辑成片'/batch.name/'剪辑成片.mp4';verified_copy(target,dest,checksum(target))
    return target
