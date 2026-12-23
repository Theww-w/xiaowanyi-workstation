"""Unified OpenAI-compatible relay client for Gemini, GPT, and Claude with 120-set non-repeating rotation and strict product rules."""
import json
import os
import secrets
import ssl
import subprocess
import time
from pathlib import Path
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener, urlopen

import product_strict_rules

RELAY_URL = 'https://api.foo/v1/chat/completions'
EVA_CHAT_URL = 'https://api.eveapis.com/v1/chat/completions'
DEFAULT_MODELS = {
    'Gemini': 'gemini-4-hydrogen',
    'GPT': 'gpt-6.3-astra',
    'Claude': 'claude-sonnet-5-5',
}


def _home_dir():
    return Path(__file__).resolve().parent


def _active_config():
    cfg_path = _home_dir() / '自动工作.local.json'
    try:
        return json.loads(cfg_path.read_text())
    except Exception:
        return {}


def current_provider():
    p = str(_active_config().get('文案AI') or 'Gemini').strip()
    return p if p in DEFAULT_MODELS else 'Gemini'


def current_model(provider=None):
    provider = provider or current_provider()
    raw = str(_active_config().get('文案AI模型') or '').strip()
    if not raw:
        raw = DEFAULT_MODELS.get(provider, 'gemini-4-hydrogen')
    raw = raw.split(' (', 1)[0].strip()
    if ' ' in raw:
        raw = raw.lower().replace(' ', '-')
    return raw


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


def _rotation_state_path():
    return _home_dir() / '随机提示词轮换状态.local.json'


def sample_random_prompt(product_name):
    """Draw 1 random prompt from the product's own 120-set pool without repeating until a full cycle completes."""
    if not product_name:
        return ''
    pool_file = _home_dir() / '随机提示词库' / f'{product_name}.json'
    if not pool_file.is_file():
        return ''
    try:
        items = json.loads(pool_file.read_text())
        if not isinstance(items, list) or not items:
            return ''
        rot_path = _rotation_state_path()
        rot = json.loads(rot_path.read_text()) if rot_path.is_file() else {}
        used_ids = set(rot.get(product_name, []))
        unused = [it for it in items if it.get('id') not in used_ids]
        if not unused:
            used_ids = set()
            unused = list(items)
        picked = secrets.choice(unused)
        used_ids.add(picked.get('id'))
        rot[product_name] = list(used_ids)
        rot_path.write_text(json.dumps(rot, ensure_ascii=False, indent=2))
        return (
            f"\n【当前产品专属120套提示词库 · 第{picked.get('id')}套（严禁混入其他产品文案）】\n"
            f"产品：{product_name}\n"
            f"人物：{picked.get('人物', '自然普通话女声居家达人')}\n"
            f"场景：{picked.get('场景', '家庭厨房')}\n"
            f"前3秒钩子：{picked.get('前3秒钩子', '')}\n"
            f"核心演示：{picked.get('核心演示', '')}\n"
            f"灵感口播参考：{picked.get('口播', '')}\n"
        )
    except Exception:
        return ''


def _enrich_messages(messages):
    cfg = _active_config()
    video_model = str(cfg.get('豆包模型') or '').strip()
    active_prod = str(cfg.get('产品型号') or cfg.get('产品') or '').strip()
    extra = ''
    if active_prod:
        extra += sample_random_prompt(active_prod)
    if video_model:
        extra += f'\n【目标生视频模型】当前将由 `{video_model}` 生成视频，请结合该模型的特点输出最适配的专业分镜与口播提示词。\n'
    extra += '\n' + product_strict_rules.rules_for_product(active_prod) + '\n'
    extra += '【参考图引用】编写分镜时请在对应镜头中明确标注参考图编号（<Picture 1>、<Picture 2>等），严禁将图片文件名、场景名称或编号读入口播。\n'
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
    payload = json.dumps(body).encode('utf-8')
    headers = {'Authorization': 'Bearer ' + secret, 'Content-Type': 'application/json'}

    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, 'OP_IGNORE_UNEXPECTED_EOF', 0)
    direct_opener = build_opener(ProxyHandler({}), HTTPSHandler(context=ctx))
    attempts = [
        (RELAY_URL, False),
        (RELAY_URL, True),
        (RELAY_URL.replace('https://api.foo', 'https://cf.api.foo'), True),
    ]
    last_err = None
    data = None
    for idx, (url, no_proxy) in enumerate(attempts):
        try:
            req = Request(url, payload, headers)
            cm = direct_opener.open(req, timeout=timeout) if no_proxy else urlopen(req, timeout=timeout, context=ctx)
            with cm as resp:
                data = json.load(resp)
            break
        except Exception as err:
            last_err = err
            if idx < len(attempts) - 1:
                time.sleep(1.5)
    if data is None:
        raise last_err
    return data['choices'][0]['message']['content']
