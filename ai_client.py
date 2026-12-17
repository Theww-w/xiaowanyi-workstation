"""Unified OpenAI-compatible relay client for Gemini, GPT, and Claude."""
import json
import os
import secrets
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

RELAY_URL = 'https://api.foo/v1/chat/completions'
DEFAULT_MODELS = {
    'Gemini': 'gemini-2.5-pro',
    'GPT': 'gpt-4o',
    'Claude': 'claude-sonnet-4-20250514',
}


def _home_dir():
    return Path(__file__).resolve().parent


def current_provider():
    cfg_path = _home_dir() / '自动工作.local.json'
    try:
        cfg = json.loads(cfg_path.read_text())
        p = str(cfg.get('文案AI') or 'Gemini').strip()
        if p in DEFAULT_MODELS:
            return p
    except Exception:
        pass
    return 'Gemini'


def current_model(provider=None):
    provider = provider or current_provider()
    cfg_path = _home_dir() / '自动工作.local.json'
    try:
        cfg = json.loads(cfg_path.read_text())
        custom = str(cfg.get('文案AI模型') or '').strip()
        if custom:
            return custom
    except Exception:
        pass
    return DEFAULT_MODELS.get(provider, 'gemini-2.5-pro')


def get_api_key(provider=None):
    provider = provider or current_provider()
    env_name = provider.upper() + '_API_KEY'
    val = os.environ.get(env_name, '').strip()
    if val:
        return val
    res = subprocess.run(
        ['/usr/bin/security', 'find-generic-password', '-s', 'H3Studio.' + provider, '-a', os.environ.get('USER', 'user'), '-w'],
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip()
    raise RuntimeError(f'请先在设置中配置 {provider} 密钥。')


def sample_random_prompt(product_name):
    if not product_name:
        return ''
    pool_file = _home_dir() / '随机提示词库' / f'{product_name}.json'
    if not pool_file.is_file():
        return ''
    try:
        items = json.loads(pool_file.read_text())
        if isinstance(items, list) and items:
            picked = secrets.choice(items)
            return (
                f"\n【内置随机灵感参考】\n"
                f"人物：{picked.get('人物', '居家实用达人')}\n"
                f"场景：{picked.get('场景', '家庭厨房')}\n"
                f"前3秒钩子：{picked.get('前3秒钩子', '')}\n"
                f"核心演示：{picked.get('核心演示', '')}\n"
                f"参考口播：{picked.get('口播', '')}\n"
            )
    except Exception:
        pass
    return ''


def _enrich_messages(messages):
    cfg_path = _home_dir() / '自动工作.local.json'
    video_model = ''
    try:
        cfg = json.loads(cfg_path.read_text())
        video_model = str(cfg.get('豆包模型') or '').strip()
    except Exception:
        pass
    joined = '\n'.join(str(m.get('content', '')) for m in messages)
    pool_dir = _home_dir() / '随机提示词库'
    extra = ''
    if pool_dir.is_dir():
        for p in pool_dir.glob('*.json'):
            if p.stem in joined:
                extra += sample_random_prompt(p.stem)
                break
    if video_model:
        extra += f'\n【目标生视频模型】当前将由 `{video_model}` 生成视频，请结合该模型的特点输出最适配的专业分镜与口播提示词。\n'
    extra += '\n【强制创作规则】1. 必须更换全新的口播文案与拍摄场景，不得照搬模板或重复上一版的口播与场景；2. 严格遵守音画同步：每句口播必须在当前镜头时间窗内自然读完，画面展示什么就说什么，不抢读、不跨镜补读、不叠音、无字幕；3. 必须符合视频叙事逻辑（痛点引入→产品展示→功能演示→结果收尾），每个镜头之间必须加入自然流畅的转场（如推拉摇移、叠化、遮挡转场或动作顺接转场），确保节奏连贯；4. 每个产品必须严格保持原图外观、比例与结构不变，绝不能变形或穿模；如蒸盘、桌板等需卡边/挂锅的产品，必须严丝合缝贴合锅沿或台面边缘，不能留缝隙、不能悬空。\n'
    if not extra:
        return messages
    enriched = [dict(m) for m in messages]
    if enriched and enriched[0].get('role') == 'system':
        enriched[0]['content'] = str(enriched[0].get('content', '')) + '\n' + extra
    else:
        enriched.insert(0, {'role': 'system', 'content': extra})
    return enriched


def chat_completion(messages, temperature=0.7, max_tokens=None, timeout=120):
    provider = current_provider()
    model = current_model(provider)
    secret = get_api_key(provider)
    body = {
        'model': model,
        'messages': _enrich_messages(messages),
        'temperature': temperature,
    }
    if max_tokens is not None:
        body['max_tokens'] = max_tokens
    req = Request(
        RELAY_URL,
        json.dumps(body).encode('utf-8'),
        {'Authorization': 'Bearer ' + secret, 'Content-Type': 'application/json'},
    )
    with urlopen(req, timeout=timeout) as resp:
        data = json.load(resp)
    return data['choices'][0]['message']['content']
