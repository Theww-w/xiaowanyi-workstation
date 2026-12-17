"""Narration event order constraints. Text checks do not prove rendered audio/video sync."""
import re
PLANNING='''音画事件顺序优先：先完成当前画面事件，再进入下一事件的台词，不预告下一种食材。首镜必须为产品展示或当前核心演示动作。开场钩子用贴合当前画面的短句，不提前预告未出现的物体。演示段仅讲当前可见食材与动作。每镜短句，优先每秒约3字，绝不单独加速口播，也不单独加速画面；快节奏来自去掉空等和简洁切镜，不是提前播放下一句。口播文字上限floor((镜头秒数-0.4)*3.4)，不设置为覆盖整片而必须凑字的下限。时间不足就删减形容词或减少食材。产品动作在正常速度下完成。只展示当前产品经参考图支持的功能，不把削皮器功能套给剪刀或其他产品。'''
RENDER='''Audio follows visible events, never the reverse. All narration is silent off-screen direction except each tagged Voiceover line. Keep video motion AND speech at natural speed; do not speed up one track independently. At each cut first establish the named object for about 0.3 seconds, then speak its assigned short phrase. Complete the current subject phrase before cutting away. Never anticipate a later scene, overlap phrases, repeat lines, or squeeze later dialogue into the current shot. Shorten the sentence rather than accelerating it. Fast pacing comes from purposeful short actions and clean cuts, not rushed speech or omitted contact steps.'''
def validate(plan):
    if re.search(r'瓶|开盖|撬|盖沿',plan['shots'][0]['voiceover']):raise ValueError('开场禁止开瓶台词：先展示产品和当前削皮动作，开瓶放后段。')
    for index,shot in enumerate(plan['shots']):
        voice=shot['voiceover'];visual=shot['visual']
        recap=index==len(plan['shots'])-1 and index>0 and bool(re.search(r'full product display|product showcase|完整产品|产品展示',visual,re.I))
        if not recap and re.search(r'酒瓶|瓶盖|开瓶|开盖|撬盖|盖沿',voice) and not re.search(r'\bbottle\b|\bcap\b|酒瓶|瓶盖',visual,re.I):raise ValueError('开瓶台词提前：本镜画面没有酒瓶/瓶盖，请等酒瓶入镜再说。')
        # Allow faster natural pacing when needed; never block on char count.
    return plan
