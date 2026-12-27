"""Draws unity/TBRBPanelWalrus.png, the card with the Walrus world's buttons. Nothing on it comes from the game.

    python tools/make_walrus_panel.py [font.ttf]
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = sys.argv[1] if len(sys.argv) > 1 else '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
S = 2                                                                  # drawn twice as big
im = Image.new('RGB', (1024 * S, 1024 * S), (24, 24, 28)); d = ImageDraw.Draw(im); font = lambda n: ImageFont.truetype(FONT, n * S)


def text(x, y, t, size, fill, anchor='mm'):
    d.text((x * S, y * S), t, font=font(size), fill=fill, anchor=anchor)


def button(x, y, w, h, t, size=36, dot=None):
    d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=(44, 44, 52), outline=(150, 146, 134), width=3 * S)
    if dot:
        d.rectangle([(x + 18) * S, (y + 24) * S, (x + 46) * S, (y + h - 32) * S], fill=dot)
    text(x + w / 2 + (18 if dot else 0), y + h / 2 - 6, t, size, (240, 236, 224))


text(512, 80, 'I AM THE WALRUS', 62, (240, 236, 224)); text(48, 164, 'For everyone', 28, (170, 166, 154), 'lm')
button(48, 196, 928, 104, "The song's show")
for i, t in enumerate(('Wall', 'Clouds', 'Waves', 'Bullseye', 'Stripes', 'Dots')):
    button(48 + i % 3 * 316, 316 + i // 3 * 116, 296, 100, t)
for i, (t, c) in enumerate((('Blue', (50, 110, 190)), ('Green', (70, 150, 80)), ('Purple', (140, 90, 180)), ('Red', (190, 70, 70)))):
    button(48 + i * 236, 580, 220, 100, t, 32, c)
text(48, 800, 'Just for you', 28, (170, 166, 154), 'lm'); button(48, 836, 454, 104, 'Effects (they flash)', 32); button(522, 836, 454, 104, 'Keep the floor', 32)
im.resize((1024, 1024), Image.LANCZOS).save(os.path.join(HERE, 'unity', 'TBRBPanelWalrus.png'))
