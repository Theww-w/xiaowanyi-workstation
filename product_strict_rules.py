"""Strict product-specific rules, common physical/audio rules, and reference image validation."""
from pathlib import Path

BOARD_RULES = """【不锈钢菜板/桌板专项硬性规则】
1. 图片1为正确安装在桌台上的实景参考图，其余为产品结构与手持细节图。
2. 菜板水平面必须平整贴合桌面，全程保持固定在同一位置，绝不挪位、不移动。
3. 原有90度L型折边从第0秒到结尾必须一直垂直向下、严丝合缝紧贴并靠住桌台前侧边缘。
4. 严禁折边朝上、悬空、穿模、变成U型、增加后挡边，严禁画面中出现任何灶台锅具或蒸具。
5. 切菜、揉面、擦拭过程中菜板必须始终稳固卡在桌台边缘不动。
6. 全程保持超大尺寸（铺满整个镜头里的厨房桌台主体，占满画面台面宽度的85%-95%以上，绝不能画成小菜板或缩小尺寸），保持超薄厚度、长宽比例与拉丝纹理不变。
7. 音频全程严格保持同一位内置参考音频女声，音色绝不中途变化。"""

STEAMER_RULES = """【圆形打孔蒸盘专项硬性规则】
1. 图片1为蒸盘产品三视图，图片2为蒸盘正确挂在炒锅边缘的实景参考图。
2. 严格按照实景图还原安装位置，演示镜头禁止手端或举起蒸盘。
3. 蒸盘外沿阶梯结构必须水平承托在炒锅锅沿上，盘体位于锅内，零缝隙。
4. 严禁悬空、穿模、沉入锅底、增加支架。
5. 保持原有极矮圆形、细密孔位、三台阶、厚度和无把手结构。
6. 严禁变成双耳蒸笼、多层蒸锅或普通不锈钢盆。
7. 炒锅必须全程保持同一口单柄黑色炒锅，不允许中途换锅。
8. 【推荐顺滑演示动作】可以用另一个干净的盘子，将洗好的鱼或大虾顺滑自然地倒进已平卡在炒锅上的蒸盘里，或轻量摆放早餐包子、玉米；严禁出现螃蟹、剪刀剪菜等无关物体和动作。"""

WAVE_CUTTER_RULES = """【土豆波浪刀专项硬性规则】
1. 严格锁定原图外观：黑色防滑宽手柄 + 银色波浪形短直钢刃（垂直手握下压式波浪切菜器），全程保持原比例、颜色与波浪刃结构不变。
2. 严禁变成普通菜刀、水果刀、长柄刀或削皮器！
3. 严禁画面中出现蒸盘、不锈钢桌板、剪刀等任何其他无关产品。
4. 仅展示单手紧握黑色宽手柄垂直向下按压切土豆、胡萝卜、黄瓜成波浪条/波浪片，及水龙头冲洗动作，物理接触真实不穿模；【说什么切什么】口播说到哪种食材，当前镜头画面就必须精准切哪种食材（说土豆切土豆、说胡萝卜切胡萝卜、说黄瓜切黄瓜），严禁音画食材错位！
5. 音频全程严格保持同一位内置参考音频女声，快语速约6-6.5字/秒，绝不中途变声。"""

COMMON_RULES = """【所有产品通用硬性规则】
1. 全程严禁任何字幕、花字、标题、价格文字及参考图标注文字进入画面。
2. 产品不得变形、拉伸、改变颜色、增减零件或中途换款。
3. 保持真实物理接触关系，严禁悬浮和穿模。
4. 优先使用正确安装状态的实景图作为生成参考，减少模型自行推测安装方式。
5. 切换镜头、手部遮挡后仍必须保持产品结构完全一致。
6. 严禁出现“食品级”以及任何广告法违禁词（最/第一/唯一/顶级/极致/独家/100%/永久/万能/秒杀等）。
7. 【产品为主、轻量点缀不穿帮】画面以产品本身的结构、材质与卡边/挂锅贴合为主角；蒸盘可轻量点缀少量鱼、大虾、早餐包子、玉米等常见食材做真实蒸制演示，严禁穿帮、穿模、食材凭空消失或遮挡盘面孔位与锅沿台阶。"""

AUDIO_RULES = """【音频与口播硬性规则】
1. 全程仅使用内置参考音频（参考音色_01 / 参考音色_02）对应的同一位自然普通话女声，完全复刻爆款抖音带货的高能快节奏口播，绝不拖沓、不慢读。
2. 音画严丝合缝对齐：15秒视频必须固定拆为5个3秒镜头（0-3s、3-6s、6-9s、9-12s、12-15s），严禁拆成2秒碎镜头！每镜3秒严格写12-15个汉字（约4.5-5字/秒），每句话必须在当前3秒镜头内说完并留0.2秒换气，绝不跨镜拖尾、不提前抢读。
3. 严禁乱码、重复、漏读、串词、叠音、拖音和额外对白，禁止读出图片文件名或编号。
4. 口播与画面动作严格同步，每句在当前镜头时间窗内利落读完。
5. 背景音乐轻快高能无歌词（130 BPM），音量明显低于人声。"""

AUDIT_FOCUS = """【重点检查项】
1. 不锈钢菜板/桌板：90度L型折边是否垂直向下紧贴桌台前缘，有无朝上/悬空/穿模/变厚/U型。
2. 圆形打孔蒸盘：外沿阶梯是否水平承托在单柄黑铁炒锅锅沿，有无悬空/沉底/换锅/变成双耳蒸笼或深蒸锅。
3. 通用项：产品是否变形换款、画面是否出现字幕/花字/水印、音频是否出现乱码/重复/叠音/不同步。"""

_FORBIDDEN_KEYWORDS = {
    '桌板': ('蒸盘', '削皮', '剪刀', '花边剪', '波浪刀', '甘蔗刀'),
    '菜板': ('蒸盘', '削皮', '剪刀', '花边剪', '波浪刀', '甘蔗刀'),
    '蒸盘': ('桌板', '菜板', '削皮', '剪刀', '花边剪', '波浪刀', '甘蔗刀'),
    '花边剪': ('蒸盘', '桌板', '菜板', '削皮', '波浪刀', '甘蔗刀'),
    '波浪刀': ('蒸盘', '桌板', '菜板', '削皮', '剪刀', '花边剪', '甘蔗刀'),
}


def video_positive_rules(product_name: str) -> str:
    """Positive-only visual constraints for video generation models (avoids negative-word priming like '蒸锅/蒸笼')."""
    name = str(product_name or '')
    if '桌板' in name or '菜板' in name:
        return (
            'Visual lock: Keep <Subject 1> strictly identical to <Picture 1> — '
            'an oversized extra-large ultra-thin 1.5mm flat brushed stainless steel countertop board spanning almost the entire visible kitchen countertop surface (covering 85-95% of the table width), '
            'stationary in the exact same position on the countertop from start to finish, NEVER shrinking, NEVER sliding or shifting position, '
            'with its 90-degree front L-shaped lip continuously hooked straight downward flush against the front table edge with zero gap throughout every shot. '
            'Pure countertop prep scene only (slicing, kneading dough, wiping clean) with zero cookware. '
            'One single consistent Mandarin female voiceover matching the attached reference audio throughout (5 chars/sec, crystal-clear pronunciation, zero garbled speech, zero voice change, zero echo), 132 BPM light upbeat instrumental BGM.'
        )
    if '蒸盘' in name:
        return (
            'Visual lock: Keep <Subject 1> strictly identical to <Picture 1> and <Picture 2> — '
            'one ultra-shallow 3cm flat round perforated silver metal disc plate with stepped rim resting completely flush and flat on the rim of one single-handled matte-black iron wok, '
            'smooth circular edge, body sitting shallow inside the wok, zero gap, same single black wok throughout. '
            'Product-focused framing: showcase the bare perforated metal disc and its flush wok-rim fit as the hero; optionally show a clean kitchen plate smoothly pouring fresh fish or shrimp onto the tray already resting flush on the wok (or neat breakfast buns/corn), strict physical continuity, zero clipping, without hiding the holes or stepped rim. '
            'Clean footage with pure visuals and one single crystal-clear high-speed energetic Mandarin female voiceover (5 chars/sec, crystal-clear pronunciation, zero garbled speech, zero slow pauses, zero echo), 132 BPM light upbeat instrumental BGM.'
        )
    if '波浪刀' in name or '土豆刀' in name:
        return (
            'Visual lock: Keep <Subject 1> strictly identical to <Picture 1> — '
            'one compact vertical-press crinkle potato cutter with a matte black wide ergonomic top grip handle and a flat corrugated silver wavy stainless steel blade, '
            'gripped from above and pressed straight downward through whole potatoes, carrots, or cucumbers to create uniform crinkle-cut waves, and rinsed cleanly under tap water. '
            'Only this single crinkle cutter and fresh vegetables on a clean wooden cutting board; zero other tools in frame. Strict ingredient-to-voiceover match: always slice the exact vegetable being named in the current shot voiceover (potato when saying potato, carrot when saying carrot, cucumber when saying cucumber). '
            'One single consistent Mandarin female voiceover matching the attached reference audio throughout (5 chars/sec, crystal-clear pronunciation, zero garbled speech, zero voice change, zero echo), 132 BPM light upbeat instrumental BGM.'
        )
    return 'Visual lock: Keep <Subject 1> strictly identical to <Picture 1> in shape, material, color, and proportions. Pure visuals, one fast-paced energetic viral Douyin e-commerce Mandarin female voiceover (6.5 chars/sec, zero slow pauses, matching reference audio), 132 BPM light upbeat instrumental BGM.'


def rules_for_product(product_name: str) -> str:
    name = str(product_name or '')
    parts = [COMMON_RULES, AUDIO_RULES]
    if '桌板' in name or '菜板' in name:
        parts.insert(0, BOARD_RULES)
    elif '蒸盘' in name:
        parts.insert(0, STEAMER_RULES)
    elif '波浪刀' in name or '土豆刀' in name:
        parts.insert(0, WAVE_CUTTER_RULES)
    return '\n\n'.join(parts)


def validate_product_images(product_name: str, image_paths, image_map=None):
    name = str(product_name or '')
    paths = [str(p) for p in (image_paths or []) if p]
    if not paths:
        raise ValueError(f'产品「{name}」缺少参考图，已阻止提交。')
    names_to_check = list(paths)
    if isinstance(image_map, list):
        for row in image_map:
            if isinstance(row, dict):
                names_to_check.append(str(row.get('名称', '')))
                names_to_check.append(str(row.get('文件', '')))
    joined = ' '.join(names_to_check)
    for key, forbidden in _FORBIDDEN_KEYWORDS.items():
        if key in name:
            for bad in forbidden:
                if bad in joined:
                    raise ValueError(f'参考图不匹配：当前产品是「{name}」，但检测到「{bad}」的参考图，已阻止提交！请检查图片参考设置。')
    if ('桌板' in name or '菜板' in name) and not any('卡边' in x or '场景' in x or '折边' in x for x in names_to_check):
        raise ValueError('不锈钢菜板缺少「正确安装在桌台上的实景参考图」，请先在设置中上传对应实景图，不借用其他产品图片。')
    if '蒸盘' in name and not any('挂炒锅' in x or '场景' in x for x in names_to_check):
        raise ValueError('圆形打孔蒸盘缺少「蒸盘正确挂在炒锅边缘的实景参考图」，请先在设置中上传对应实景图，不借用其他产品图片。')
    return True
