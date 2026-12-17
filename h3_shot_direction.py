"""H3 camera staging and non-overlapping speech windows, not rendered-sync proof."""
import copy
import math
import re

PLANNING = '''H3本次导演要求（音画严密同步优先）：默认15–18整数秒、4–5个整秒镜头（每镜3–4秒）。严格执行“一果一镜”：每种果蔬只安排1个完整镜头（严禁把同一种果蔬拆成连续2–3镜），该镜头内直接展示削皮动作并在口播中明确说出该果蔬名称（6–9汉字短句），说完立刻切下一种果蔬。最后一个镜头为3–4秒完整产品展示（画面不含任何果蔬，只展示完整产品与厨房台面），用一句短口播总结产品优点。景别近中远自然交替，不互相矛盾。保持同一个自然普通话女声，无重复、串词、重叠或漏句，全片只有逐镜voiceover这一套台词。'''
DETAILS = '''逐镜细化规范：
1. 严格一果一镜：每个果蔬镜头只对应1张实际提供的果蔬参考图（写清 <Picture N> 和英文果蔬名），不要把同一果蔬拆成多个连续镜头，避免模型漏念衔接句导致口播整体前移错位。
2. visual简明精准：写清单一景别（近景或中景）、当前食材及 <Picture N>、左手稳住食材、右手握 <Picture 1> 手柄用顶部横刃拉出一条薄皮。不要在同一镜里写互相矛盾的景别。
3. 削皮器仅演示削皮功能，严禁出现酒瓶、瓶盖、开瓶、撬盖等画面或台词；其他产品严格遵守各自真实功能。
4. 每个果蔬镜头的voiceover必须明确说出当前画面果蔬名称（6–9个汉字短句，如“青梨皮一削就薄”“西瓜硬皮也能削”），先入镜再说名，说完再切镜。不要在visual里写时间或第二份台词。
5. 最后1镜（3–4秒）必须是纯产品远景/中景展示，画面绝对不出现任何水果，双手或台面清晰展示完整 <Picture 1> 产品轮廓、小眼孔与窄笑脸孔，口播用6–9字总结优点自然收尾。
6. 镜头时间必须使用干净的整数秒（如0–4、4–8、8–12、12–16秒），不使用复杂小数时间戳。
'''
CLOSING = ('Wide shot, full product display: show ONLY the single complete reference product from <Picture 1> in the same bright kitchen, '
           'held cleanly above the uncluttered wooden countertop with both hands visible. No fruit or vegetable anywhere in frame. '
           'Preserve its exact original proportions, small eye cutouts, narrow enclosed smile cutout and ribbed handle unchanged. '
           'Hold this clean full-product composition through the final frame.')

def direct(plan, guide=""):
    result = copy.deepcopy(plan)
    shots = result.get('shots', [])
    for index, shot in enumerate(shots):
        if index == len(shots)-1:
            shot['visual'] = CLOSING if ('peeler' in guide.lower() and 'smile' in guide.lower()) else ('Wide shot: an adult holds ONLY the complete original product from <Picture 1> still by its intended handle in the same kitchen. Preserve the exact product silhouette, components, material, proportions and branding from <Picture 1>. No ingredients, new actions or invented components. Hold this stable composition through the final frame.')
        else:
            visual = shot.get('visual', '').strip()
            # Only add a framing hint if the shot does not already declare one, and never inject peeling contact onto non-peeling shots.
            if not re.search(r'\b(close-?up|medium|wide)\b', visual, re.I):
                direction = ('Close-up shot: keep the full tool head and blade contact clearly visible.',
                             'Medium shot: show both hands, the complete tool and countertop clearly.')[index % 2]
                visual = (visual + ' ' + direction).strip()
            shot['visual'] = visual
    return result

def speech_window(shot):
    return round(shot['start']+.3, 3), round(shot['end']-.3, 3)

def fit_narration(plan, maximum=30):
    """Redistribute integer-second shot windows cleanly without changing a single dialogue character."""
    result=copy.deepcopy(plan)
    shots=result.get('shots', [])
    if not shots:
        raise ValueError('策划缺少镜头，不能分配口播时间。')
    required=[]
    for index,shot in enumerate(shots):
        count=len(re.findall(r'[\u4e00-\u9fff]',shot['voiceover']))
        seconds=math.ceil(count/3.2 + 0.6)
        required.append(max(3 if index==len(shots)-1 else 3, seconds))
    planned_total=round(float(result.get('duration', sum(required))))
    total=max(planned_total, sum(required))
    if total>maximum:
        raise ValueError(f'保留全部台词需约{total}秒，超过当前{maximum}秒上限；请增加总时长或减少演示镜头，不自动删台词。')
    # Distribute extra integer seconds cleanly across shots (avoid ugly decimals like 2.923s / 6.294s).
    durations=list(required)
    extra=int(total - sum(durations))
    # Prioritize shots whose planned duration was larger, then round-robin from the first shot.
    order=sorted(range(len(shots)), key=lambda i: (-(float(shots[i]['end'])-float(shots[i]['start'])-durations[i]), i))
    idx=0
    while extra > 0:
        durations[order[idx % len(order)]] += 1
        extra -= 1
        idx += 1
    cursor=0
    for shot,span in zip(shots, durations):
        shot['start']=int(cursor)
        cursor+=int(span)
        shot['end']=int(cursor)
    result['duration']=int(cursor)
    return result

def writing_windows(plan):
    rows=[]
    for index, shot in enumerate(plan['shots'],1):
        start,end=speech_window(shot)
        rows.append({'镜头':index,'口播开始':start,'口播结束':end,
                     '最多汉字':max(0,math.floor((end-start)*3.4+1e-6)),
                     '收尾远景':index==len(plan['shots'])})
    return rows

def shot_cue(shot, closing=False):
    # Keep shot descriptions concise; redundant per-shot English meta-lines dilute H3 audio-visual alignment.
    return ''

def validate(plan):
    errors = []
    # Allow faster natural pacing when needed; do not hard-block on char count.
    last = plan['shots'][-1]
    if last['end']-last['start'] < 2:
        errors.append('最后远景展示至少保留2秒')
    closing=last['voiceover']
    if re.search(r'苹果|芒果|西瓜|冬瓜|哈密瓜|南瓜|削梨',closing):
        errors.append('最后远景介绍产品，不再逐个报食材')
    if re.search(r'现在|接着|再来|拿起|卡住|撬起|抬起|正在|一撬|一削|削下|掉落',closing):
        errors.append('最后远景不能要求再次操作；允许简短总结前面已展示的功能，例如“削皮开瓶，一把就够”')
    previous=' '.join(s['visual'] for s in plan['shots'][:-1])
    if re.search(r'开瓶|开盖|瓶盖',closing) and not re.search(r'\bbottle\b|\bcrown.cap\b|酒瓶|瓶盖',previous,re.I):
        errors.append('结尾不能新增前面未展示的开瓶功能')
    if errors:
        raise ValueError('H3音画时间窗：'+'；'.join(errors))
    return plan
