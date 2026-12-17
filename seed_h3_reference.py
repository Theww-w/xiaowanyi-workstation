"""Reuse the current product's H3 template as Seed writing reference, not its timeline."""
import hashlib,json
from pathlib import Path
RULES='''沿用H3固定模板参考方法：依据下面当前产品的固定提示词，写本次Seed专业分镜。产品事实、结构、握法、Logo位置与动作因果固定，示例台词、场景和时间表仅供参考；每版重新写自然口播与分镜，按视频类型落实。严禁把不同产品模板混用。以本次实际图片映射为准，模板里未上传的Picture编号不能进入最终策划。Seed每镜至少2秒、单段最多15秒，总成片采用用户设置；长片统一叙事，不重复开头和收尾。复刻模式以参考视频节奏和时间轴优先，固定模板只守住产品与动作底线。只读实际voiceover，画面先出现对应对象再说名称，快节奏靠切镜，不靠加速音轨。'''
def load(batch,job):
    batch=Path(batch)
    path=batch/'H3产品固定模板参考.txt'
    if not path.is_file():
        # Older jobs have only the adapted product baseline; do not borrow a different active product.
        path=batch/'固定产品动作基线.txt'
    text=path.read_text('utf-8')
    snapshot={'方式':'H3当前产品固定模板作参考，Seed独立时间轴与新口播','来源':str(path),'SHA256':hashlib.sha256(text.encode()).hexdigest(),'产品':job.get('产品')}
    (batch/'Seed模板参考版本.json').write_text(json.dumps(snapshot,ensure_ascii=False,indent=2))
    return RULES+'\n【当前产品H3固定模板，仅作写作参考】\n'+text
