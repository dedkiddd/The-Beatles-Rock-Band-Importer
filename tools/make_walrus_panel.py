"""Draws the Walrus world's board: letters, buttons and hills on a see-through picture. TBRBWalrusBoard.shader puts the sky behind it.

    python tools/make_walrus_panel.py                                   the plain one in this repo, unity/TBRBPanelWalrus.png
    draw(<the game's ui folder>, pieces)                                the game's letters and its loading screen's hills (pack_walrus.py does that).
                                                                        They're the game's, so that picture isn't in the repo
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(HERE, 'tools'))
from make_panel import Letters  # noqa: E402

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'; S = 2      # drawn twice as big as the numbers here
CREAM, DEEP = (250, 242, 222), (22, 17, 44)
WARM, COOL = ((188, 38, 36), (224, 104, 26), (226, 168, 18)), ((150, 205, 206), (46, 168, 240), (28, 98, 188))      # the frames of the game's own menus, from the outside in
# where the loading screen's pieces stand: (which, left, top, wide, mirrored)
HILLS = [('piece11', 864, 640, 170, False), ('piece04', -60, 676, 420, False), ('piece08', 38, 650, 100, False), ('piece03', 330, 690, 800, False), ('piece02', -110, 706, 560, False), ('piece06', 360, 846, 200, False), ('piece01', 560, 850, 520, False)]


class GameLetters(Letters):
    """the same fonts, a little further along: the marks that come after the numbers ('\\x01' = the other half of a double quote)"""
    AZ = Letters.AZ + '!"\x01#$%&\'()'

    def __init__(self, path, gap):
        super().__init__(path, gap); rows = {}
        for ch, (g, top, _) in self.at.items():                        # the line a row stands on: where most of its letters end, not where its first one does
            rows.setdefault(top, []).append((ch, top + int(np.where((g > 60).any(1))[0][-1]) + 1))
        for ch, v in self.at.items():
            v[2] = int(np.median([b for x, b in rows[v[1]] if x not in 'gjpqyQJ"\x01\'()$,']))


class PlainLetters:
    def width(self, t, size):
        return ImageFont.truetype(FONT, int(size * 1.37)).getlength(t)

    def draw(self, im, mid, line, t, size, fill, shadow=None):
        ImageDraw.Draw(im).text((mid, line), t, font=ImageFont.truetype(FONT, int(size * 1.37)), fill=fill, anchor='ms')


def put(im, letters, x, line, t, size, fill, wide=None, left=False):
    size *= S
    if wide:
        size = min(size, size * wide * S / letters.width(t, size))
    if left:
        x += letters.width(t, size) / 2 / S
    ink = Image.new('RGB', im.size, (0, 0, 0)); letters.draw(ink, x * S, line * S, t, size, (255, 255, 255)); a = ink.convert('L')
    if fill == CREAM:
        im.paste((10, 6, 24, 255), (round(size * .06), round(size * .09)), a)
    im.paste(fill + (255,), (0, 0), a)


def draw(ui=None, pieces=None):
    im = Image.new('RGBA', (1024 * S, 1024 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    big = GameLetters(os.path.join(ui, 'gen', 'BureauGrotWide-Black(Bld54).png'), .07) if ui else PlainLetters(); small = GameLetters(os.path.join(ui, 'track', 'gen', 'Agenda-Semibold(31).png'), .16) if ui else big
    if pieces:
        for n, x, y, wide, flip in HILLS:
            p = pieces[n].convert('RGBA'); p = p.crop(p.getbbox()); p = p.transpose(Image.FLIP_LEFT_RIGHT) if flip else p; p = p.resize((wide * S, round(p.size[1] * wide / p.size[0]) * S), Image.LANCZOS); layer = Image.new('RGBA', im.size); layer.paste(p, (x * S, y * S)); im = Image.alpha_composite(im, layer)
    else:                                                              # hills of our own
        for x, y, r, cs in ((820, 1240, 480, ((58, 78, 120), (74, 88, 160), (84, 110, 190))), (180, 1220, 440, ((120, 170, 130), (84, 160, 140), (52, 128, 128))), (640, 1330, 420, ((226, 168, 18), (224, 124, 36), (196, 70, 40)))):
            for k, c in enumerate(cs):
                q = r - 44 * k; d.ellipse([(x - q * 1.3) * S, (y - q) * S, (x + q * 1.3) * S, (y + q) * S], fill=c + (255,))
    d = ImageDraw.Draw(im)

    def button(x, y, w, h, t, bands, size=34, dot=None, note=None):
        for k, c in enumerate(bands + (DEEP,)):
            d.rounded_rectangle([(x + 4 * k) * S, (y + 4 * k) * S, (x + w - 4 * k) * S, (y + h - 4 * k) * S], (18 - 4 * k) * S, fill=c + (255,))
        side = 20 if dot else 0
        if dot:
            d.ellipse([(x + 24) * S, (y + h / 2 - 18) * S, (x + 50) * S, (y + h / 2 + 8) * S], fill=dot + (255,))
        put(im, big, x + w / 2 + side, y + (h / 2 + size / 2 - 4 if not note else h / 2 - 1), t, size, CREAM, w - 44 - side * 2)
        if note:
            put(im, small, x + w / 2, y + h / 2 + 20, note, 17, bands[0] if bands is COOL else (236, 166, 128), w - 60)
    put(im, big, 512, 116, 'I AM THE WALRUS', 62, CREAM, 900); put(im, small, 52, 178, 'For everyone', 26, (240, 214, 150), left=True)
    button(48, 196, 928, 104, "THE SONG'S SHOW", WARM, 44)
    for i, t in enumerate(('WALL', 'CLOUDS', 'WAVES', 'BULLSEYE', 'STRIPES', 'DOTS')):
        button(48 + i % 3 * 316, 316 + i // 3 * 116, 296, 100, t, WARM)
    for i, (t, c) in enumerate((('BLUE', (60, 130, 220)), ('GREEN', (90, 180, 90)), ('PURPLE', (160, 100, 210)), ('RED', (215, 65, 70)))):
        button(48 + i * 236, 564, 220, 100, t, WARM, 28, c)
    put(im, small, 52, 818, 'Just for you', 26, CREAM, left=True); button(48, 836, 454, 104, 'EFFECTS', COOL, 36, note='they flash'); button(522, 836, 454, 104, 'KEEP THE FLOOR', COOL, 32, note='when the wall is gone')
    # what can't be seen still counts when the picture shrinks: give it the colour of its neighbours, or the edges go dark
    a = np.array(im); solid = a[..., 3] > 0; a[~solid, :3] = (40, 34, 80); return Image.fromarray(a)


if __name__ == '__main__':
    draw().save(os.path.join(HERE, 'unity', 'TBRBPanelWalrus.png'), optimize=True)
