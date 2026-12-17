"""Reference-led remake timing; no paid operations."""
import math
RULES='''视频复刻最高优先：以本次参考视频的可见镜头先后、景别、动作、叙事转折和节奏为主线，保持目标总时长。旧固定模板只约束当前产品身份、正确用法和结构，不强制原模板食材顺序、镜头数、默认开头或默认收尾。不要机械套用一果一镜、14秒7镜或每段片尾展示。把原视频中的产品替换为当前产品，只保留当前产品确实能完成的动作，不能照搬其他产品功能。按原意重新写自然口播并与当前画面逐镜对应；没有转写或声音证据时不能声称逐字复刻了原口播。图像采样不等于直接上传原视频给生成模型。'''
def target_seconds(duration,provider):
    if not math.isfinite(duration) or duration<=0:raise ValueError('参考视频时长无效。')
    seconds=int(math.ceil(duration-1e-4))
    limit=240 if provider in ('豆包API','RunningHub') else 15
    if seconds>limit:raise ValueError(f'参考视频约{duration:.2f}秒，超过当前渠道{limit}秒上限；请先截取，或切换Seed API分段长片。')
    if seconds<4:raise ValueError('参考视频不足4秒，请先选择至少4秒的片段。')
    return seconds
