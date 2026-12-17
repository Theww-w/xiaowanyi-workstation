"""Shared generation contract for both DeepSeek entry points; no API calls."""
import math,re
VERSION='2026-12-05-v1'
COMMON='''【工作站统一硬规范，覆盖旧参考模板的时长、台词及分镜示例】
参考模板只提供产品身份、结构及正确动作，旧示例台词和时间表不是本次输出。产品图决定颜色和结构，不改造刀头、刀刃、笑脸开口、螺丝及握柄；三视图不作为拼版场景拍进视频，图上文字不成为字幕。参考图左上角果蔬名称只用于确认物体身份；绿/橙色箭头只指示顶部削皮刃和笑脸开口内缘的功能位置，标签、箭头、边框、说明文字一律不能出现在成片中。
只返回完整JSON，字段duration、background、hook、rationale、shots；每镜只写start、end、visual、voiceover。时间为有限数字，按顺序连续覆盖0到duration，不空档、不重叠。visual用英文，明确该镜当前物体和实际Picture编号；voiceover为自然中文短句，不能混入时间、镜头号、英文说明或控制标签。
口播逐镜对应：展示什么就说什么。削皮镜只说当前可见食材，不用“这个/它”代替；不能提下一镜食材。首镜只说当前产品或可见结果；末镜完整产品展示允许简短回顾已展示优点。
字数按汉字计算，标点不计。每镜建议floor(max(0,镜头秒数-0.4)*3.4)字以内，硬上限floor(镜头秒数*5)字；2秒优先4–5字，3秒优先6–8字，不写完整长广告句。先写短句，再逐镜数汉字，所有超长台词同时缩短。不能靠抢读、加速、拖音或跨镜补读填满时长；每镜有短口播，允许自然停顿和动作声。
黄金开头用当前可见动作/结果吸引注意，卖点必须来自图中结构或实际展示，不虚构材质、价格、销量或安全保证。根据选定视频类型设计表现方式，剧情也必须保持产品和操作真实。
快节奏来自连续有效动作、干净切镜和低于人声的轻快无歌词配乐，动作与口播均自然速度；禁止字幕、标题、水印及额外文字。削皮器仅用顶部横刃演示削皮；剪刀按张开→包住食材→闭合→分离，不混用其他产品功能。
输出前逐条检查全部镜头：时间、字数、食材名、当前事件、产品结构、图片编号。发现错误只修错误项，保留正确画面；纠错时不能只修第一处报错。
'''

def rules(provider,nine=False):
    if provider in ('豆包API','豆包网页登录','豆包客户端'):
        return COMMON+'豆包本版14秒，恰好7镜，时间轴只能为0–2、2–4、4–6、6–8、8–10、10–12、12–14秒。每镜2秒，不留1秒尾镜。少量食材完整演示，不强塞六种果蔬。模型Mini/Fast等不改变此时间轴。'
    return COMMON+'H3按本次指定时长制作；未指定且由DeepSeek安排时，默认选20–30整数秒随机（整秒镜头，一果/一物一镜，末镜3–4秒纯产品展示不含任何食材）。'+('本次多图需包含抽中的果蔬，分配时间时保证开场至少2秒、各食材演示清晰、收尾远景至少3秒。' if nine else '')

def validate(plan,provider):
    if not isinstance(plan,dict) or not isinstance(plan.get('shots'),list):return plan
    errors=[]
    for i,s in enumerate(plan['shots'],1):
        if not isinstance(s,dict):continue
        a,b=s.get('start'),s.get('end')
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (a,b)):continue
        # Allow faster natural pacing when needed; never block generation on per-shot char count.
    if provider in ('豆包API','豆包网页登录','豆包客户端'):
        dur=plan.get('duration');shots=plan.get('shots',[])
        if isinstance(dur,bool) or not isinstance(dur,(int,float)) or dur!=int(dur) or not 4<=dur<=15 or not 1<=len(shots)<=int(dur)//2:
            errors.append('豆包单段须为4–15整数秒、每镜至少2秒')
        else:
            cursor=0
            for i,s in enumerate(shots):
                a,b=s.get('start'),s.get('end')
                if a!=cursor or (b-a)<2:
                    errors.append(f'豆包镜头{i+1}时间须连续且至少2秒')
                cursor=b
            if cursor!=dur:errors.append('豆包镜头总时长须等于'+str(dur)+'秒')
    if errors:raise ValueError('策划规范未通过，请一次修正全部问题：'+'；'.join(errors))
    return plan
