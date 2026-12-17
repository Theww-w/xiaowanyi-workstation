"""AI proofreading with preserved source and durable request receipts."""
from pathlib import Path
import math,re,copy

def review(batch,text):
    from creative_versions import ask,read,save
    batch=Path(batch);path=batch/'AI原字幕通顺校稿.json'
    saved=read(path,{})
    if saved.get('text'):return saved['text']
    marker=batch/'AI字幕校稿请求已发起.json'
    if marker.exists():raise ValueError('字幕校稿请求结果待核对，未重复调用。')
    save(marker,{'已发起':True})
    try:
        result=ask([{'type':'text','text':text}],'''校对中文视频字幕OCR，仅修正明显错字、异体字、识别重复和不通顺标点，保留完整口播原意、非重复内容和先后顺序，不压缩卖点、不添加功能，不以广告改写替代校稿。删除明显Logo/账号水印文字；不确定的词保留并在warnings列出。原文性能、安全、寿命等承诺仅标注待核实，不添加背书。返回JSON：text完整校对口播字符串、corrections数组、warnings字符串数组。''',batch/'费用')
    except ValueError as err:
        result={'text':str(text or '').strip(),'corrections':[],'warnings':[f'AI校稿返回异常({err})，已自动回退原识别文本']}
    if not isinstance(result.get('text'),str) or not result['text'].strip():
        result={'text':str(text or '').strip(),'corrections':[],'warnings':['AI校稿格式异常，已自动回退原识别文本']}
    save(path,result);(batch/'原视频字幕_AI校稿.txt').write_text(result['text'],encoding='utf8')
    return result['text']

def fit_full_dialogue(master):
    """Extend integer windows, split long sentences, never remove dialogue characters."""
    from seedance_longform import flatten
    shots=[]
    for old in flatten(master)['shots']:
        voice=old['voiceover'];chunks=[];part='';count=0
        for ch in voice:
            if count>=34:
                chunks.append(part);part='';count=0
            part+=ch;count+=bool(re.match('[\u4e00-\u9fff]',ch))
        if part or not chunks:chunks.append(part)
        for index,text in enumerate(chunks):
            row=copy.deepcopy(old);row['voiceover']=text
            row['_span']=max(4,math.ceil(len(re.findall('[\u4e00-\u9fff]',text))/3.1+.6)) if text.strip() else 2
            if len(chunks)>1:row['visual']+=' Continuous continuation of the same shot and completed action; do not restart or repeat the action.'
            shots.append(row)
    parts=[];part=[];cursor=0
    for row in shots:
        span=row.pop('_span')
        if cursor+span>15 and part:
            parts.append({'duration':cursor,'background':master['segments'][0]['background'],'hook':'承接段（不朗读）','rationale':'保留完整口播按自然语速安排','shots':part});part=[];cursor=0
        row['start']=cursor;row['end']=cursor+span;cursor+=span;part.append(row)
    if part:parts.append({'duration':cursor,'background':master['segments'][0]['background'],'hook':'承接段（不朗读）','rationale':'保留完整口播按自然语速安排','shots':part})
    if parts and parts[-1]['duration']<4:
        extra=4-parts[-1]['duration'];parts[-1]['shots'][-1]['end']+=extra;parts[-1]['duration']=4
    if sum(p['duration'] for p in parts)>240:raise ValueError('保留全文按自然语速超过240秒，请先分为多条视频；未删台词。')
    parts[0]['hook']=master['segments'][0].get('hook') or '原字幕开场（不另朗读）'
    result={'segments':parts}
    assert ''.join(s['voiceover'] for p in result['segments'] for s in p['shots'])==''.join(s['voiceover'] for p in master['segments'] for s in p['shots'])
    return result

def within_budget(batch,text,job):
    """Shorten narration to the chosen video budget; never extend a paid duration."""
    from creative_versions import ask,read,save
    seconds=int(job.get('豆包长片总秒') or job.get('指定秒数') or 35)
    limit=max(1,math.floor((seconds-2)*2.4))
    if len(re.findall('[\u4e00-\u9fff]',text))<=limit:return text
    batch=Path(batch);path=batch/f'AI口播预算_{seconds}秒.json'
    cached=read(path,{})
    if cached.get('text'):return cached['text']
    marker=batch/f'AI口播预算_{seconds}秒_已发起.json'
    if marker.exists():raise ValueError('预算内口播整理结果待核对，未重复调用。')
    save(marker,{'总秒数':seconds,'汉字上限':limit})
    result=ask([{'type':'text','text':text}],f'''将原字幕口播整理到{seconds}秒视频可自然读完，汉字不超过{limit}个。保留开头自然吸引点、核心产品用途和可见卖点，删重复识别、赘词与次要重复描述，按原意精简，不添加功能或编造事实。不保留未经验证的寿命/安全保证，不能加速抢读或延长时长。返回JSON：text为精简口播（目标70–85字），shorter_text为备用简短版本（不超过60字），removed删除内容数组、reason字符串。''',batch/'费用')
    save(batch/f'AI口播预算_{seconds}秒_原始返回.json',result)
    fitted=result.get('text','')
    if isinstance(fitted,str) and len(re.findall('[\u4e00-\u9fff]',fitted))>limit:
        fitted=result.get('shorter_text','')
        result['text']=fitted
    if not isinstance(fitted,str) or not fitted.strip():fitted=str(text or '')
    save(path,result);return fitted
