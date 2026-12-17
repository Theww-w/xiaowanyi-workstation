"""Stage reference-video pixels for the generator, with bounded image packing."""
from pathlib import Path
import json

def stage(batch,job,existing,cap=9):
    import studio as station
    from PIL import Image,ImageOps,ImageDraw
    batch=Path(batch);existing=list(map(str,existing))
    source=job.get('参考视频')
    if not source:return existing,'',[]
    cap=int(job.get('生成模型最多参考图',cap))
    if not 1<=cap<=9:raise ValueError('生成模型参考图上限须为1–9。')
    folder=batch/'生成器参考帧';folder.mkdir(exist_ok=True)
    duration,_=station.probe(Path(source))
    start=max(0,float(job.get('参考片段开始',0)));end=min(duration,float(job.get('参考片段结束',duration)))
    if end<=start:raise ValueError('参考视频片段时间无效。')
    mode=job.get('复刻帧上传方式','自动')
    if job.get('视频生成渠道','RunningHub') in ('RunningHub','豆包API') and cap>=2:
        # H3: 1 product + 7x12 grids (8 images, 84 frames); Seed API: 1 product + 3x12 grids (4 images, 36 frames).
        is_seed=(job.get('视频生成渠道')=='豆包API')
        sheet_count=3 if is_seed else min(7,max(1,cap-1))
        per_sheet=12;total_frames=sheet_count*per_sheet
        times=[start+(end-start)*(i+.5)/total_frames for i in range(total_frames)]
        frames=[]
        for i,t in enumerate(times):
            p=folder/f'帧_{i+1:02d}_{t:.3f}.jpg'
            if not p.exists():station.frame(Path(source),t,p)
            frames.append(p)
        def sheet12(paths,target,cols=4):
            rows=(len(paths)+cols-1)//cols
            canvas=Image.new('RGB',(cols*288,rows*216),'#171b1e');draw=ImageDraw.Draw(canvas)
            for idx,path in enumerate(paths):
                with Image.open(path) as im:
                    rgb=im.convert('RGB')
                    iw,ih=rgb.size
                    # Crop bottom 22% subtitle zone so burned-in captions never leak into generated video.
                    rgb=rgb.crop((0,0,iw,int(ih*0.78)))
                    fit=ImageOps.contain(rgb,(284,192));x=(idx%cols)*288+(288-fit.width)//2;y=(idx//cols)*216
                    canvas.paste(fit,(x,y))
                draw.text(((idx%cols)*288+6,(idx//cols)*216+194),str(idx+1),fill='white')
            canvas.save(target,quality=88)
            return str(target)
        grids=[sheet12(frames[s*per_sheet:(s+1)*per_sheet],folder/f'动作12宫格_{s+1:02d}.jpg',cols=4) for s in range(sheet_count)]
        result=existing[:1]+grids
        notes=[
            f'<Picture 1> 为唯一产品身份图；<Picture 2> 至 <Picture {len(result)}> 为参考视频按时间顺序拆分的 {sheet_count} 张 12 宫格抽帧图（共 {total_frames} 帧，每张从左到右、从上到下排列）。',
            f'严格按这 {sheet_count} 张 12 宫格的连续动作过程、景别、构图和镜头先后复刻（如剪刀必须完整呈现正手握柄→刀刃张开→卡住硬骨→一剪剪断分离的过程，削皮刀/蒸盘以此类推）；当前产品身份仅按 <Picture 1>，绝不复制原片字幕、宫格边框、序号或水印到成片。'
        ]
        rows=[{'时间':round(t,3),'文件':str(p)} for t,p in zip(times,frames)]
        (folder/'实际生成参考清单.json').write_text(json.dumps({'片段开始':start,'片段结束':end,'模式':f'{sheet_count}张12宫格','图片上限':cap,'生成附件':result,'原始帧':rows},ensure_ascii=False,indent=2))
        return result,'\n'.join(notes),rows
    room=cap-len(existing)
    packed=mode in ('9宫格','12宫格') or room<2
    count=12 if mode=='12宫格' else 9 if packed else min(4,room)
    times=[start+(end-start)*(i+.5)/count for i in range(count)]
    frames=[]
    for i,t in enumerate(times):
        p=folder/f'帧_{i+1:02d}_{t:.3f}.jpg'
        if not p.exists():station.frame(Path(source),t,p)
        frames.append(p)
    def sheet(paths,target,cols=3):
        rows=(len(paths)+cols-1)//cols
        canvas=Image.new('RGB',(cols*384,rows*240),'#171b1e');draw=ImageDraw.Draw(canvas)
        for i,path in enumerate(paths):
            with Image.open(path) as im:
                fit=ImageOps.contain(im.convert('RGB'),(380,212));x=(i%cols)*384+(384-fit.width)//2;y=(i//cols)*240
                canvas.paste(fit,(x,y))
            draw.text(((i%cols)*384+8,(i//cols)*240+216),str(i+1),fill='white')
        canvas.save(target,quality=90)
        return str(target)
    notes=[]
    if cap==1:
        # Single-image adapters need both product and motion in the same attachment.
        combined=sheet([Path(existing[0])]+frames,folder/'产品与动作总参考.jpg')
        result=[combined]
        notes.append('本次只有图片1：宫格第1格是当前产品身份，其余格按时间顺序是原视频动作参考；只复刻动作、构图和节奏，替换为第1格产品。')
    elif packed:
        if room<=0:
            # Retain all source images, pack the last identity reference together with chronological frames.
            combined=sheet([Path(existing[-1])]+frames,folder/'末张素材与动作参考.jpg')
            result=existing[:-1]+[combined]
            notes.append(f'图片{len(result)}是合成参考：第1格保留原素材，其余格为原视频按时间排序的动作帧。')
        else:
            combined=sheet(frames,folder/f'动作{count}宫格.jpg')
            result=existing+[combined]
            notes.append(f'图片{len(result)}为原视频{count}宫格动作参考，按从左到右、从上到下的时间顺序。')
    else:
        result=existing+list(map(str,frames))
        notes.append('图片'+str(len(existing)+1)+'至'+str(len(result))+'是原视频按时间顺序的独立关键帧。')
    if len(result)>cap:result=result[:cap]
    notes.append('这些视频帧是实际生成参考，只借鉴动作、景别、构图和镜头先后；当前产品身份按原产品图。不要复制原视频里的其他产品结构、字幕、宫格边框、序号、标签或水印到成片。')
    rows=[{'时间':round(t,3),'文件':str(p)} for t,p in zip(times,frames)]
    (folder/'实际生成参考清单.json').write_text(json.dumps({'片段开始':start,'片段结束':end,'模式':mode,'图片上限':cap,'生成附件':result,'原始帧':rows},ensure_ascii=False,indent=2))
    return result,'\n'.join(notes),rows
