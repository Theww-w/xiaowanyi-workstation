"""Keep a verified single-video copy and a separate batch-organized copy."""
import hashlib
import json
import os
import shutil
import time
import uuid
from pathlib import Path


def settings(home):
    path=Path(home)/'成片保存.local.json'
    return json.loads(path.read_text('utf-8')) if path.exists() else {}


def checksum(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verified_copy(source,target,sha):
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    if target.is_file() and checksum(target)==sha:return
    if target.exists():raise ValueError('目标文件已存在但内容不同，已停止，避免覆盖：'+str(target))
    temp=target.with_name(target.name+'.'+uuid.uuid4().hex+'.part')
    try:
        shutil.copy2(source,temp)
        if checksum(temp)!=sha:raise OSError('成片复制校验失败，原片保留。')
        temp.replace(target)
    finally:temp.unlink(missing_ok=True)


def _safe_label(text,fallback='视频'):
    import re
    cleaned=re.sub(r'[\\/:*?"<>|\s]+','_',str(text or '').strip()).strip('_')
    return cleaned[:40] or fallback


def flat_export_name(batch,clip):
    batch=Path(batch);clip=Path(clip)
    job_path=batch/'创作任务.json'
    job=json.loads(job_path.read_text('utf-8')) if job_path.is_file() else {}
    ver=batch.name.split('_')[0] if '_' in batch.name else batch.name
    prod=_safe_label(job.get('产品',''),'成片')
    vtype=_safe_label(job.get('视频类型',''),'视频')
    prov='Seed' if job.get('视频生成渠道')=='豆包API' else 'H3'
    date=time.strftime('%Y%m%d',time.localtime(job.get('创建时间') or clip.stat().st_mtime))
    return f'{prod}_{vtype}_{prov}_{ver}_{date}{clip.suffix.lower() or ".mp4"}'


def export_clip(home,batch,clip):
    config=settings(home)
    batch=Path(batch).resolve();clip=Path(clip)
    sha=checksum(clip)
    target=None
    record={'原视频':str(clip.resolve()),'SHA256':sha,'时间':time.time()}
    if config.get('保存目录'):
        root=Path(config['保存目录']).expanduser()
        identity=hashlib.sha256(str(batch).encode()).hexdigest()[:12];name=identity+'_'+clip.name
        target=root/'单条视频'/name
        grouped=root/'批量成片'/batch.name/name
        for path in [target,grouped]:verified_copy(clip,path,sha)
        record.update({'单条视频':str(target.resolve()),'批量视频':str(grouped.resolve())})
        (grouped.parent/'保留清单.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    if config.get('统一保存目录'):
        flat_dir=Path(config['统一保存目录']).expanduser()
        job_path=batch/'创作任务.json'
        job=json.loads(job_path.read_text('utf-8')) if job_path.is_file() else {}
        prod_folder=_safe_label(job.get('产品',''),'成片')
        from datetime import datetime
        now_dt=datetime.now()
        date_folder=f'{now_dt.month}月{now_dt.day}号'
        sec=int(round(float(job.get('指定秒数') or job.get('豆包长片总秒') or 0)))
        if sec>=28:
            flat_target=flat_dir/prod_folder/date_folder/f'{sec}秒'/flat_export_name(batch,clip)
        else:
            flat_target=flat_dir/prod_folder/date_folder/flat_export_name(batch,clip)
        if flat_target.exists() and checksum(flat_target)!=sha:
            flat_target=flat_target.with_name(flat_target.stem+'_'+sha[:6]+flat_target.suffix)
        verified_copy(clip,flat_target,sha)
        record['统一保存视频']=str(flat_target.resolve())
        target=target or flat_target
    if target:
        (batch/'成片保存.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    return target


def export_all_to_folder(home,target_dir,batches=None,set_default=True):
    from creative_versions import video as find_video
    home=Path(home);target_dir=Path(target_dir).expanduser();target_dir.mkdir(parents=True,exist_ok=True)
    if batches is None:
        batches=[]
        seen=set()
        for qf in sorted(home.rglob('创作队列.json')):
            try:data=json.loads(qf.read_text('utf-8'))
            except (OSError,ValueError):continue
            for row in data.values():
                b=row.get('批次') if isinstance(row,dict) else None
                if b and b not in seen and Path(b).is_dir():
                    seen.add(b);batches.append(Path(b))
    exported=0;skipped=0
    for batch in batches:
        clip=find_video(batch)
        if not clip or not Path(clip).is_file():continue
        sha=checksum(clip)
        dest=target_dir/flat_export_name(batch,clip)
        if dest.is_file() and checksum(dest)==sha:
            skipped+=1;continue
        if dest.exists():
            dest=target_dir/(dest.stem+'_'+sha[:6]+dest.suffix)
        verified_copy(clip,dest,sha)
        exported+=1
    if set_default:
        cfg=settings(home)
        cfg['统一保存目录']=str(target_dir.resolve())
        p=home/'成片保存.local.json'
        tmp=p.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
        tmp.replace(p)
    return {'导出数':exported,'已存在跳过':skipped,'目录':str(target_dir.resolve())}


def deliver_accepted(home,batch):
    import studio as s
    batch=Path(batch);task=s.read(batch/'RunningHub任务.json')['taskId'];clip=batch/s.CLIP/f'RunningHub_{task}.mp4'
    # Task output may have been cleaned after verified copies were retained.
    if not clip.is_file():
        record=s.read(batch/'成片保存.json');clip=Path(record['单条视频'])
        if checksum(clip)!=record['SHA256']:raise ValueError('保留视频校验失败。')
    else:export_clip(home,batch,clip)
    config=settings(home)
    if not config.get('自动合并',True):return '已保留单条视频与批量副本，自动合并未开启。'
    # The legacy joiner validates the original task folder; restore only for acceptance.
    original=batch/s.CLIP/f'RunningHub_{task}.mp4'
    if not original.is_file():
        original.parent.mkdir(exist_ok=True);shutil.copy2(clip,original)
    seconds,output=s.approve_for_long_video(batch,original)
    message=f'已导出 {seconds:.2f} 秒长片：{output}' if output else f'满意素材已累计 {seconds:.2f} 秒，达到 120 秒自动合并。'
    s.save(batch/'自动合并结果.json',{'说明':message,'成片':str(output) if output else None,'时间':time.time()})
    return message
