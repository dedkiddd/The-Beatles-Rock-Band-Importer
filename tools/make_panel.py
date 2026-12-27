"""Draws unity/TBRBPanel.png: every button of the worlds' control panel in every state, on one 2048 x 2048 picture.
4 columns x 8 rows of 512 x 256. The order here is the order TBRBWorldShow.cs counts in. Needs Pillow and the DejaVu fonts."""
import os
from PIL import Image, ImageDraw, ImageFont
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
BUTTONS = (('LIGHTS', ('bright', 'dark')), ('MOOD', ('calm', 'into it', 'screaming')), ('CLAP', ('press me', 'clapping')), ('STAGE GEAR', ('out', 'put away')),
           ('CROWD', ('shown', 'hidden')), ('CLOSE-UPS', ('3D', 'cards')), ('PICTURE', ('film', 'plain')), ('PICTURE', ('film', 'b&w TV', 'plain')), ('SMOKE', ('on', 'off')))
HEADS = ('FOR EVERYONE', 'JUST FOR YOU')
NAVY, DEEP, CREAM, GOLD, PALE, BOARD = (32, 58, 108), (24, 27, 38), (255, 244, 214), (230, 214, 154), (150, 170, 214), (15, 18, 27)


def font(text, size, wide):
    f = ImageFont.truetype(F, size)
    while f.getlength(text) > wide:
        size -= 2; f = ImageFont.truetype(F, size)
    return f


def button(name, words, on):
    k = 2; im = Image.new('RGB', (512 * k, 256 * k), BOARD); d = ImageDraw.Draw(im); off = on > 0 and on == len(words) - 1 and name != 'CLAP' and name != 'MOOD'
    d.rounded_rectangle([12 * k, 12 * k, 500 * k, 244 * k], 26 * k, fill=DEEP if off else NAVY, outline=PALE if off else GOLD, width=6 * k)
    d.text((256 * k, 92 * k), name, font=font(name, 74 * k, 440 * k), fill=PALE if off else CREAM, anchor='mm')
    f = ImageFont.truetype(F, 27 * k)
    while sum(f.getlength(w) + 30 * k for w in words) + 8 * k * (len(words) - 1) > 452 * k:
        f = ImageFont.truetype(F, f.size - 2)
    wide = [f.getlength(w) + 30 * k for w in words]; x = 256 * k - (sum(wide) + 8 * k * (len(words) - 1)) / 2
    for i, (w, a) in enumerate(zip(words, wide)):
        if i == on:
            d.rounded_rectangle([x, 167 * k, x + a, 213 * k], 23 * k, fill=GOLD)
        d.text((x + a / 2, 190 * k), w, font=f, fill=DEEP if i == on else PALE, anchor='mm'); x += a + 8 * k
    return im.resize((512, 256), Image.LANCZOS)


out = Image.new('RGB', (2048, 2048), BOARD); n = 0
for name, words in BUTTONS:
    for on in range(len(words)):
        out.paste(button(name, words, on), (n % 4 * 512, n // 4 * 256)); n += 1
for h in HEADS:                                                        # a strip across the middle of its cell
    im = Image.new('RGB', (1024, 512), BOARD); d = ImageDraw.Draw(im); f = font(h, 96, 960); w = f.getlength(h); d.text((512, 256), h, font=f, fill=GOLD, anchor='mm')
    out.paste(im.resize((512, 256), Image.LANCZOS), (n % 4 * 512, n // 4 * 256)); n += 1
out.paste(BOARD, (n % 4 * 512, n // 4 * 256, n % 4 * 512 + 512, n // 4 * 256 + 256))
out.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'unity', 'TBRBPanel.png')); print(n + 1, 'cells')
