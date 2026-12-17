"""Random voice-timbre reference audio library for H3 RunningHub & Doubao API."""
import json
import secrets
import shutil
import time
from pathlib import Path

AUDIO_EXTS = ('.mp3', '.wav', '.m4a', '.flac', '.ogg', '.aac')


def library_dir(home, config=None):
    home = Path(home)
    configured = (config or {}).get('参考音频目录', '')
    if configured:
        p = Path(configured).expanduser()
        if p.is_dir():
            return p
    default = home / '参考音频库'
    default.mkdir(parents=True, exist_ok=True)
    return default


def list_audios(home, config=None):
    folder = library_dir(home, config)
    if not folder.is_dir():
        return []
    return sorted(
        p for p in folder.iterdir()
        if p.is_file() and not p.name.startswith('.') and p.suffix.lower() in AUDIO_EXTS
    )


def choose_random(home, config=None):
    if config is not None and config.get('启用随机参考音频', True) is False:
        return None
    files = list_audios(home, config)
    if not files:
        return None
    return secrets.choice(files)


def stage_for_batch(audio_path, batch):
    audio_path = Path(audio_path)
    batch = Path(batch)
    folder = batch / 'H3参考包'
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / ('参考音频_01' + audio_path.suffix.lower())
    shutil.copy2(audio_path, dest)
    meta = {
        '源文件': str(audio_path.resolve()),
        '名称': audio_path.name,
        '批次文件': str(dest.resolve()),
        '选择时间': time.time(),
    }
    (batch / '本次参考音频.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    return dest
