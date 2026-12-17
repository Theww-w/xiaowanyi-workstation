"""Deterministic dialogue/time slots; AI supplies visuals, never rewrites the accepted script."""
import copy,hashlib,json,math,re
from pathlib import Path

def blueprint(text,total):
    from seedance_longform import segment_lengths
    lengths=segment_lengths(total);slots=[];offset=0
    for index,seconds in enumerate(lengths):
        spans=[seconds//2,seconds-seconds//2] if seconds>=6 else [seconds]
        cursor=0
        for span in spans:
            slots.append({'segment':index,'start':cursor,'end':cursor+span,'capacity':math.floor((span-.2)*5.8)})
            cursor+=span
    count=len(re.findall('[\u4e00-\u9fff]',text));capacity=sum(x['capacity'] for x in slots)
    if count>capacity:raise ValueError(f'当前{total}秒最多约{capacity}汉字，口播仍过长；未延长时长。')
    # Choose natural phrase boundaries; never split food/product words across shots.
    from functools import lru_cache
    protected=set()
    for word in ['鸡骨','鸡翅','厨房','剪刀','核桃','鱼鳞','蔬菜','瓶盖','手柄','透明','双环','西瓜','冬瓜','南瓜','哈密瓜','甘蔗','削皮刀','蒸盘']:
        for match in re.finditer(re.escape(word),text):protected.update(range(match.start()+1,match.end()))
    counts=[0]
    for ch in text:counts.append(counts[-1]+bool(re.match('[\u4e00-\u9fff]',ch)))
    @lru_cache(None)
    def split(index,start):
        if index==len(slots):return (0,()) if start==len(text) else None
        best=None
        target=(counts[-1]-counts[start])/max(1,len(slots)-index)
        for end in range(start,len(text)+1):
            chars=counts[end]-counts[start]
            if chars>slots[index]['capacity']:break
            if end in protected:continue
            tail=split(index+1,end)
            if tail is None:continue
            boundary=0 if end==len(text) or end==start or (end and text[end-1] in '，。！？；、：,.;!?') else 40
            score=tail[0]+(chars-target)**2+boundary+(10 if end==start and start<len(text) else 0)
            if best is None or score<best[0]:best=(score,(end,)+tail[1])
        return best
    result=split(0,0)
    if result is None:raise ValueError('当前时长无法按自然短句拆分口播，请进一步精简；未延长。')
    start=0
    for slot,end in zip(slots,result[1]):slot['voiceover']=text[start:end];start=end
    assert ''.join(x['voiceover'] for x in slots)==text
    return lengths,slots


def plan(batch,job,text):
    from creative_versions import ask,read,save,image_content,sample_sheet
    from seedance_longform import validate_master
    from seedance_prompt_rules import rules
    from seed_h3_reference import load as h3_reference
    from commerce_script_formulas import instruction as commerce_rules
    batch=Path(batch);total=int(job.get('豆包长片总秒') or job.get('指定秒数'))
    lengths,slots=blueprint(text,total)
    signature=hashlib.sha256(json.dumps([text,total,job.get('产品'),job.get('视频类型')],ensure_ascii=False).encode()).hexdigest()[:16]
    result_file=batch/f'锁定台词分镜_{signature}.json';marker=batch/f'锁定台词分镜_{signature}_请求.json'
    cached=read(result_file)
    if cached:return validate_master(cached,{**job,'豆包长片总秒':total})
    if marker.exists():raise ValueError('锁定台词分镜结果待核对，未重复调用。')
    content=[{'type':'text','text':json.dumps({'产品':job['产品'],'视频类型':job.get('视频类型'),'总秒数':total,'完整校稿口播':text,'已锁定的时间槽':slots,'用户要求':job.get('用户想法') or job.get('创意要求'),'产品规则':job.get('创作功能规则','')},ensure_ascii=False)}]
    for i,p in enumerate(job['图片'],1):content+=image_content(p,f'实际产品/素材参考 Picture {i}')
    if job.get('参考视频'):
        folder=batch/'H3参考包';folder.mkdir(exist_ok=True)
        duration,times=sample_sheet(job['参考视频'],folder/'视频参考宫格.png',32)
        content+=image_content(folder/'视频参考宫格.png','原视频按时间排列的采样；跟随其动作和构图，替换为当前产品')
    instruction='''你是产品视频分镜导演。台词与时长已经由工作站锁定，不需要也不允许你返回新台词。严格逐个时间槽设计对应的visual英文（每项不超过40个词），画面对应此槽voiceover，保持与前后槽动作连续。返回JSON：background英文、visuals字符串数组，数量和顺序与时间槽完全一致，warnings字符串数组。只用实际提供的Picture编号，原视频帧不是新产品；保留当前产品结构和正确动作。不要重复结尾，不增加功能和价格。近中远景结合，实际接触可见；快节奏来自切镜，不单独加速音轨。参考视频只提供可见动作和构图，当前校稿口播优先匹配。输出精炼完整。'''
    instruction+='\n'+rules(job)+'\n'+h3_reference(batch,job)+'\n'+commerce_rules(batch,job)
    content.append({'type':'text','text':'最终输出契约：只给以下'+str(len(slots))+'个槽分别写一个画面；禁止细分、合并、额外生成镜头或返回台词。返回visuals数组必须恰好'+str(len(slots))+'项，每项只描述该槽台词对应的画面，不预演下一槽。锁定槽：'+json.dumps(slots,ensure_ascii=False)})
    instruction+=' 最后输出契约优先于模板中的旧镜头安排；恰好'+str(len(slots))+'个visuals，按槽顺序一一对应。'
    save(marker,{'时间槽':slots,'总秒数':total})
    result=ask(content,instruction,batch/'费用');save(batch/f'锁定台词分镜_{signature}_原始返回.json',result)
    visuals=result.get('visuals')
    if not isinstance(visuals,list) or len(visuals)!=len(slots) or any(not isinstance(x,str) or not x.strip() for x in visuals):raise ValueError('AI分镜画面数量不符，未提交生成。')
    master={'segments':[]}
    for index,seconds in enumerate(lengths):
        shots=[{'start':x['start'],'end':x['end'],'visual':vis,'voiceover':x['voiceover']} for x,vis in zip(slots,visuals) if x['segment']==index]
        master['segments'].append({'duration':seconds,'background':result.get('background') or 'Stable bright kitchen counter.','hook':'开场台词已锁定' if index==0 else '承接上一段，不另设开场','rationale':'台词和预算固定，AI只设计对应画面','shots':shots})
    validate_master(master,{**job,'豆包长片总秒':total})
    from reference_subtitles import check_dialogue
    check_dialogue(master,text)
    save(result_file,master);save(batch/'整片策划.json',master)
    return master
