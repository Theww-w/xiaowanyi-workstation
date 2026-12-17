"""Choose and bind Doubao references dynamically (matching H3 random selection when available)."""
import re
import secrets
from pathlib import Path


def _clean_label(name, path):
    raw = str(name or Path(path).stem).strip()
    cleaned = re.sub(r'(?:_?锅沿贴合版|参考图?)$', '', raw).strip('_- ')
    return cleaned or Path(path).stem


def select(config, spec, hint_text=''):
    spec = spec if isinstance(spec, dict) else {}
    hint_text = str(hint_text or '')
    rng = secrets.SystemRandom()

    prod_file = ''
    prod_color = ''
    if config.get('产品颜色图库') or config.get('九图产品图'):
        from reference_nine import choose_product
        try:
            chosen = choose_product(dict(config, 随机产品颜色=bool(config.get('随机产品颜色', True) and config.get('产品颜色图库'))))
            if chosen and chosen.get('文件') and Path(chosen['文件']).is_file():
                prod_file = str(Path(chosen['文件']).resolve())
                prod_color = str(chosen.get('名称', '')).strip()
        except Exception:
            prod_file = ''

    if not prod_file:
        spec_refs = [r.get('文件') for r in (spec.get('参考图') or []) if isinstance(r, dict) and r.get('文件')]
        candidates = spec_refs[:1] + list(config.get('产品图片') or []) + [config.get('产品合图')] + list(config.get('创作参考图片') or [])
        first = next((p for p in candidates if p and Path(p).is_file()), None)
        if not first:
            raise ValueError('豆包创作缺少产品参考图，请先配置产品图片。')
        prod_file = str(Path(first).resolve())

    prod_name = (prod_color + '产品图') if (prod_color and prod_color != '当前颜色') else ((config.get('产品') or Path(prod_file).stem) + '产品参考图')
    rows = [{'图片编号': 1, '角色': '产品', '名称': prod_name, '颜色': prod_color, '英文': 'product', '文件': prod_file}]

    fruit_pool = [row for row in (config.get('水果参考图库') or []) if isinstance(row, dict) and row.get('文件') and Path(row['文件']).is_file()]
    if fruit_pool:
        mentioned = [
            row for row in fruit_pool
            if (row.get('名称') and row['名称'] in hint_text)
            or (row.get('英文') and re.search(r'\b' + re.escape(str(row['英文'])) + r'\b', hint_text, re.I))
        ]
        rest = [row for row in fruit_pool if row not in mentioned]
        rng.shuffle(rest)
        chosen_fruits = (mentioned + rest)[:min(3, len(fruit_pool))]
        for row in chosen_fruits:
            rows.append({
                '角色': '果蔬',
                '名称': row['名称'],
                '英文': row.get('英文', row['名称']),
                '文件': str(Path(row['文件']).resolve()),
            })
    else:
        spec_refs = spec.get('参考图') if isinstance(spec.get('参考图'), list) and spec.get('参考图') else []
        raw_candidates = (
            [{'名称': r.get('名称', ''), '文件': r.get('文件', '')} for r in spec_refs if isinstance(r, dict)]
            if spec_refs else
            [{'名称': Path(p).stem, '文件': p} for p in (config.get('创作参考图片') or []) if p]
        )
        prod_resolved = Path(prod_file).resolve()
        extra_pool = []
        seen_paths = {prod_resolved}
        for item in raw_candidates:
            fpath = item.get('文件', '')
            if not fpath or not Path(fpath).is_file():
                continue
            resolved = Path(fpath).resolve()
            if resolved in seen_paths:
                continue
            raw_title = str(item.get('名称', '')) + ' ' + resolved.stem
            if re.search(r'logo', raw_title, re.I):
                continue
            seen_paths.add(resolved)
            extra_pool.append({'名称': _clean_label(item.get('名称', ''), resolved), '文件': str(resolved)})

        if extra_pool:
            mentioned = [row for row in extra_pool if (row['名称'] and row['名称'] in hint_text) or ('蒸盘挂炒锅' in row['名称'] or '蒸盘挂炒锅' in row['文件'])]
            rest = [row for row in extra_pool if row not in mentioned]
            rng.shuffle(rest)
            if len(extra_pool) >= 3:
                is_steamer = ('蒸' in hint_text or '蒸' in Path(prod_file).stem)
                if is_steamer:
                    # Steamer keeps Picture 1 (蒸盘三视图) + Picture 2 (蒸盘挂炒锅场景图)
                    chosen_extra = [r for r in extra_pool if '蒸盘挂炒锅场景图' in r['名称'] or '蒸盘挂炒锅场景图' in r['文件']][:1]
                else:
                    count = min(3, max(len(mentioned), rng.choice([2, 3])))
                    chosen_extra = (mentioned + rest)[:count]
            else:
                chosen_extra = mentioned + rest
            for row in chosen_extra:
                rows.append({
                    '角色': '食材参考',
                    '名称': row['名称'],
                    '英文': row['名称'],
                    '文件': row['文件'],
                })

    for index, row in enumerate(rows, 1):
        if not row.get('文件') or not Path(row['文件']).is_file():
            raise ValueError('豆包参考图缺失：' + str(row.get('名称', index)))
        row['图片编号'] = index
    return rows


def template(original, rows, seconds):
    actions = original.split('【产品与动作固定】', 1)[-1].split('【固定场景】', 1)[0]
    actions = re.sub(r'蓝绿色手柄|蓝绿色产品|蓝绿色', '图片1所示颜色', actions)
    mapping = '\n'.join(
        f'图片{i}：{r["名称"]}（{"唯一产品主体参考" if r.get("角色")=="产品" else "对应果蔬/食材外观参考"}）。'
        for i, r in enumerate(rows, 1)
    )
    if len(rows) > 1:
        note = '\n产品颜色、轮廓和结构仅以图片1为准，全片保持一致；演示果蔬/食材按本次随机抽中的图片2–图片' + str(len(rows)) + '对应呈现。三视图、标签、指示箭头均为参考标注，成片不出现标注或拼图。'
        header = '【本次豆包随机参考图编号】'
    else:
        note = '\n产品颜色、轮廓和结构仅以图片1为准，全片保持一致。其他果蔬与食材不上传参考图，全部按文字描述自然生成。三视图、标签、指示箭头均为参考标注，成片不出现标注或拼图。'
        header = '【本次图片编号（仅上传产品参考图）】'
    return (f'生成{seconds}秒、9:16竖屏写实商品演示视频。\n{header}\n' + mapping + note +
            '\n【产品与动作固定】\n' + actions + '\n【固定场景】\n本次场景、果蔬、分镜和口播由DeepSeek重新策划。')
