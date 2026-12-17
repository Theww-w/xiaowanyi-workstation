"""Reference captions are authoritative dialogue; OCR is never silently treated as exact."""
import json,re
from pathlib import Path

def normalize(text):
    return re.sub(r'[^\w\u4e00-\u9fff]','',text,flags=re.UNICODE).lower()

def check_dialogue(plan,text):
    parts=plan.get('segments',[plan])
    actual=''.join(s.get('voiceover','') for p in parts for s in p.get('shots',[]))
    if normalize(actual)!=normalize(text):
        raise ValueError('复刻台词与已确认原字幕不一致；只能分镜拆句和调整标点，不得改词、删句、重复或增加口播。')

def ensure(batch):
    from creative_versions import read,save
    batch=Path(batch);job=read(batch/'创作任务.json',{})
    if not job.get('参考视频') or job.get('无音频模式'):return ''
    confirmed=batch/'原视频字幕_已确认.txt'
    if confirmed.is_file() and confirmed.read_text().strip():
        text=confirmed.read_text().strip()
        if '削皮' in str(job.get('产品','')) and re.search('开瓶|撬瓶|瓶盖|开盖',text):
            raise ValueError('原字幕含开瓶内容，与当前削皮器仅削皮规则冲突。请更换参考视频或由你明确处理字幕，不自动改词。')
        from caption_polish import review
        polished=review(batch,text)
        if job.get('字幕按预算精简'):
            from caption_polish import within_budget
            return within_budget(batch,polished,job)
        return polished
    draft=batch/'原视频字幕_待核对.txt'
    if not draft.exists():
        from video_prompt import local_transcripts
        evidence=local_transcripts(job['参考视频'],batch)
        rows=evidence.get('字幕OCR',[]);lines=[];last=''
        for row in rows:
            text=row.get('text','').strip()
            if text and normalize(text)!=last:
                lines.append(text);last=normalize(text)
        draft.write_text('\n'.join(lines),encoding='utf-8')
        save(batch/'原字幕识别说明.json',{'来源':'本机视频帧下半屏OCR，过滤常见水印/账号，未当作精确原字幕','须核对':'可能包含画面标题、Logo、英文翻译、重复或漏字；请仅保留原中文口播字幕，按顺序确认。','未使用语音转写代替字幕':True})
    from caption_polish import review
    polished=review(batch,draft.read_text())
    if job.get('字幕按预算精简'):
        from caption_polish import within_budget
        return within_budget(batch,polished,job)
    return polished

def instruction(text):
    return '【复刻口播最高优先】以下是原视频字幕经AI校稿后的完整口播，也是唯一口播来源。保持全部原字词及先后顺序，只允许调整标点、按镜头和分段拆句；不得再次改写、补钩子、添加产品总结或照读元数据。hook仅为不朗读的说明。根据字幕内容安排对应画面；涉及当前产品不具备的功能或其他产品时，报出冲突并停止，不私自修改字幕。将所有voiceover按时间连接后必须与以下字幕一致：\n'+text
