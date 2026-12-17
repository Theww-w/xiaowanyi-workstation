"""Shared mint surfaces; visual rendering only, independent of task state."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

INK = '#173e35'
MUTED = '#506e64'
ACCENT = '#21785c'
BASE = '#f0f7f3'
SURFACE = '#f7fbf8'
SOFT = '#e7f2ec'
LINE = '#cbded3'

@lru_cache(maxsize=12)
def glass_surface(width, height, radius=24):
    width, height = max(4, width), max(4, height)
    asset = Path(__file__).parent / 'assets' / 'mint-glass-background.png'
    if asset.exists():
        with Image.open(asset) as source:
            texture = ImageOps.fit(source.convert('RGB'), (width, height))
        image = Image.blend(Image.new('RGB', (width, height), SURFACE), texture, .32).convert('RGBA')
    else:
        image = Image.new('RGBA', (width, height), SURFACE)
    mask = Image.new('L', (width, height))
    ImageDraw.Draw(mask).rounded_rectangle((1, 1, width-2, height-2), radius=radius, fill=255)
    image.putalpha(mask)
    ImageDraw.Draw(image).rounded_rectangle((1, 1, width-2, height-2), radius=radius,
                                           outline=(255,255,255,245), width=1)
    return image
