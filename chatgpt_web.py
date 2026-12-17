"""Generate H3 plans in a visible Chrome session using the user's ChatGPT login."""
import base64
import fcntl
import json
import re
import time
from pathlib import Path

HOME = Path(__file__).resolve().parent


def parse_plan(text):
    text = text.strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError('ChatGPT 网页回复不是完整 JSON，已保存原文，请核对后新建任务。') from None
    if not isinstance(value, dict) or not isinstance(value.get('shots'), list):
        raise ValueError('ChatGPT 网页回复缺少完整分镜。')
    return value


def request_files(content, instruction, folder):
    folder.mkdir(parents=True, exist_ok=True)
    parts = [instruction]
    images = []
    for item in content:
        if item.get('type') == 'text':
            parts.append(item['text'])
        elif item.get('type') == 'image_url':
            url = item['image_url']['url']
            if not url.startswith('data:image/') or ';base64,' not in url:
                raise ValueError('网页策划只接受本次任务的本地图片。')
            header, encoded = url.split(',', 1)
            extension = '.png' if 'image/png' in header else '.jpg'
            path = folder / f'Picture_{len(images)+1:02d}{extension}'
            path.write_bytes(base64.b64decode(encoded, validate=True))
            images.append(str(path.resolve()))
            parts.append(f'以上图片说明对应附件 {path.name}')
    prompt = '\n\n'.join(parts)
    (folder / '发送给ChatGPT的提示词.txt').write_text(prompt, encoding='utf-8')
    return prompt, images


def ask(content, instruction, usage_dir):
    if not Path('/Applications/Google Chrome.app').exists():
        raise ValueError('H3网页提示词生成需要先安装 Google Chrome。')
    from playwright.sync_api import sync_playwright
    batch = Path(usage_dir).parent
    folder = batch / 'ChatGPT网页策划' / str(time.time_ns())
    prompt, images = request_files(content, instruction, folder)
    job = json.loads((batch / '创作任务.json').read_text())
    cancel = Path(job['root']) / '取消请求' / (job['identity'] + '.json')

    def check_cancel():
        if cancel.exists():
            raise ValueError('已取消 ChatGPT 网页策划。')

    def status(message):
        (folder / '状态.json').write_text(json.dumps(
            {'状态': message, '时间': time.time()}, ensure_ascii=False, indent=2))

    profile = HOME / '.chatgpt-browser'
    profile.mkdir(mode=0o700, exist_ok=True)
    with (HOME / '.chatgpt-browser.lock').open('a') as lock:
        status('等待其他 ChatGPT 网页策划完成')
        while True:
            check_cancel()
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(1)
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                str(profile), channel='chrome', headless=False,
                viewport={'width': 1280, 'height': 900})
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto('https://chatgpt.com/', wait_until='domcontentloaded', timeout=60000)
                editor = page.locator('#prompt-textarea')
                status('等待 ChatGPT 就绪，请在打开的 Chrome 窗口登录，最长等待10分钟')
                deadline = time.monotonic() + 600
                while not editor.is_visible():
                    check_cancel()
                    if time.monotonic() > deadline:
                        raise ValueError('ChatGPT 登录等待超时，请登录后新建 H3 任务。')
                    page.wait_for_timeout(1000)
                # Guests can see a composer too. Require the authenticated account menu.
                account = page.locator('[data-testid="accounts-profile-button"]')
                while not account.is_visible():
                    check_cancel()
                    if time.monotonic() > deadline:
                        raise ValueError('请先登录打开的 Chrome 中的 ChatGPT 账号，再新建任务。')
                    page.wait_for_timeout(1000)
                status('正在上传本次模板与图片')
                if images:
                    files = page.locator('input[type="file"]')
                    if files.count() == 0:
                        page.locator('#composer-plus-btn').click(timeout=15000)
                    files.first.set_input_files(images, timeout=30000)
                editor.fill(prompt, timeout=30000)
                send = page.locator('[data-testid="send-button"], button[aria-label="Send prompt"], button[aria-label="发送提示"]')
                send.wait_for(state='visible', timeout=60000)
                deadline = time.monotonic() + 180
                while not send.is_enabled() or page.locator('[role="progressbar"]').count():
                    check_cancel()
                    if time.monotonic() > deadline:
                        raise ValueError('ChatGPT 图片上传未完成或发送不可用，请检查网页提示。')
                    page.wait_for_timeout(1000)
                check_cancel()
                status('已提交 ChatGPT，等待完整策划')
                send.click(timeout=15000)
                deadline = time.monotonic() + 600
                previous = ''
                stable = 0
                while time.monotonic() < deadline:
                    check_cancel()
                    replies = page.locator('[data-message-author-role="assistant"]')
                    text = ''
                    if replies.count():
                        code = replies.last.locator('pre code')
                        text = code.last.inner_text() if code.count() else replies.last.inner_text()
                    stopped = page.locator('[data-testid="stop-button"]').is_visible()
                    stable = stable + 1 if text and text == previous and not stopped else 0
                    previous = text
                    if text:
                        (folder / 'ChatGPT回复原文.txt').write_text(text, encoding='utf-8')
                    if stable >= 3:
                        value = parse_plan(text)
                        (folder / 'ChatGPT策划.json').write_text(json.dumps(value, ensure_ascii=False, indent=2))
                        status('ChatGPT 策划已完成，交由工作站校验')
                        return value
                    page.wait_for_timeout(1000)
                raise ValueError('ChatGPT 回复超时，原文已保存，请核对网页后新建任务。')
            except Exception as error:
                status('网页策划中断：' + str(error))
                raise
            finally:
                context.close()
