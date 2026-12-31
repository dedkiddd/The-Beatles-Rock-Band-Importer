"""Draws TBRBPanel.png: every button of the worlds' control panel in every state, on one 2048 x 2048 picture.
4 columns x 8 rows of 512 x 256. The order here is the order TBRBWorldShow.cs counts in.

  python make_panel.py                            the plain one in this repo (needs Pillow and the DejaVu fonts)
  python make_panel.py room                       the same for Abbey Road's own buttons, TBRBPanelRoom.png ('green': its green screens', TBRBPanelGreen.png and 2;
                                                  'looks', 'looks2', 'more', 'places' and 'places2': its filters, mirror, mixer and places; 'sign': TBRBSign.png)
  python make_panel.py <the game's ui folder> <picture> [room]    the game's own menu look: its letters and its scalloped frames. Needs the
                                                  .png files from that folder. They're the game's, so that picture isn't in the repo
"""
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
SHARED, MINE = 'FOR EVERYONE', 'JUST FOR YOU'
BUTTONS = (('LIGHTS', ('bright', 'dark'), SHARED), ('MOOD', ('calm', 'into it', 'screaming'), SHARED), ('CLAP', ('press me', 'clapping'), SHARED), ('STAGE GEAR', ('out', 'put away'), SHARED),
           ('CROWD', ('shown', 'hidden'), MINE), ('CLOSE-UPS', ('3D', 'cards'), MINE), ('PICTURE', ('film', 'plain'), MINE), ('PICTURE', ('film', 'b&w TV', 'plain'), MINE), ('SMOKE', ('on', 'off'), MINE))
# Abbey Road's own picture, TBRBPanelRoom.png: what each button says, and which of its words is the one that's on (-1: none)
ROOM = [('PREVIOUS', ('layout',), -1), ('NEXT', ('layout',), -1)] + [('LAYOUT', ('%d of 11' % (i + 1),), 0) for i in range(11)] + [('LAYOUT', ('empty room',), 0)] + \
       [(n, w, on) for n, w in (('YELLOW SUB', ('layout 6',)), ('66-68', ('layout 2',)), ('69', ('layout 3',)), ('AT THE BACK', ('layout 8',)), ('EMPTY', ('no furniture',))) for on in (-1, 0)]
# the studio's looks (STUDIO in unity_people.py), behind STUDIO TWO on that picture. The button that ends them is on TBRBPanelPlaces2.png
TONES = [('COLORS', (w,), 0, SHARED) for w in ('normal', 'blue', 'green', 'black & white', 'blue shadows', 'bulldog')] + [('NORMAL', ('studio colors',), -1, SHARED)]
# the green screens' two pictures, TBRBPanelGreen.png and TBRBPanelGreen2.png, counted straight on from one to the other
FAVOURITES = (('CLOUDS', 1), ('VINES', 1), ('USSR', 1), ('HELTER', 1), ('KALEIDO', 5), ('FIREWORKS', 2), ('COME TOGETHER', 2))
SCREENS = ('Birds', 'Bird Wallpaper', 'Clouds', 'Come Together', 'Come Together 2', 'Dots', 'Film Grain', 'Fireworks 1', 'Fireworks 2', 'Flowers', 'Here Comes The Sun', 'Indian 1', 'Indian 2', 'Indian 3', 'Kaleido 1', 'Kaleido 2', 'Lights', 'Lucy Kaleido', 'Moire 1',
           'Moire 2', 'Moire 3', 'Projection', 'Projected Bird', 'Eleanor Rigby', 'Helter', 'Kaleido 3', 'Something', 'Sun Rays', 'USSR', 'Silhouette', 'Stars', 'Stripes 1', 'Stripes 2', 'Stripes 3', 'Stripes 4', 'Stripes 5', 'Stripes 6', 'Vines',
           'White', 'Within', 'Within Kaleido')
GREEN = [('PREVIOUS', ('green screen',), -1, SHARED), ('NEXT', ('green screen',), -1, SHARED), ('OFF', ('back to the studio',), -1, SHARED), ('OFF', ('back to the studio',), 0, SHARED), ('SEE IT', ('shown', 'hidden'), 0, MINE), ('SEE IT', ('shown', 'hidden'), 1, MINE)] + \
        [(n, ('press again for more' if k > 1 else 'green screen',), on, SHARED) for n, k in FAVOURITES for on in (-1, 0)] + [('NONE', ('green screen',), -1, SHARED)] + [(n.upper(), ('%d of %d' % (i + 1, len(SCREENS)),), 0, SHARED) for i, n in enumerate(SCREENS)]
# Abbey Road's extras: TBRBPanelLooks.png (the filters' names, in the order of FILTERS in unity_world.py) and TBRBPanelMore.png (filters, mirror, mixer, places)
LOOKS = ('Abbey Film', 'Black & White', 'Bright B&W', 'Silver', 'Sepia', 'Old Film', 'Super 8', '16mm', 'Rooftop', 'Shea', 'Cavern', 'Lucy Blue', 'Lucy Pink', 'Lucy Orange', 'Lucy Green', 'Purple', 'Walrus', 'Blue Blamo', 'Red Blamo', 'Yellow Blamo',
         'Blue & Red', 'Negative', 'Orange', 'Photocopy', 'Night Copy', 'Blue Copy', 'Red Copy', 'Good Morning', 'Hall Of Time', 'Kaleido', 'Kaleido 20',
         'Ink', 'Sepia Ink', 'Contrast', 'Color Split', 'Ripples', 'Crazy Ripples')
NAMES = [('NONE', ('color filter',), -1, MINE)] + [(n.upper(), ('%d of %d' % (i + 1, len(LOOKS)),), 0, MINE) for i, n in enumerate(LOOKS)]
# TBRBPanelLooks2.png: the names that don't fit on the first one, and Come Together's two favourites
NAMES2 = NAMES[32:] + [(n, ('color filter',), on, MINE) for n in ('INK', 'RIPPLES') for on in (-1, 0)]
# TBRBSign.png hangs over the filters' buttons
SIGN = ('STUCK ON A FILTER', (('Press', 'F'), ('In VR hold', 'jump')))
MORE = [('PREVIOUS', ('color filter',), -1, MINE), ('NEXT', ('color filter',), -1, MINE), ('OFF', ('no filter',), -1, MINE), ('OFF', ('no filter',), 0, MINE)] + [(n, ('color filter',), on, MINE) for n in ('B&W', 'SEPIA', 'SUPER 8', 'NEGATIVE', 'RED COPY', 'KALEIDO') for on in (-1, 0)] + \
       [(n, (w,), on, MINE) for n, w in (('OFF', 'mirror'), ('LOW', 'people only'), ('MID', 'people only'), ('HIGH', 'everything')) for on in (-1, 0)] + [('MIXER', ('REDD', 'TG'), 0, SHARED), ('MIXER', ('REDD', 'TG'), 1, SHARED), ('EMPTY BOX', ('for recording',), -1, MINE), ('GO BACK', ('to the studio',), -1, MINE)]
# TBRBPanelPlaces.png: where you can go, and the performance spaces' looks
PLACES = [(n, (w,), -1, MINE) for n, w in (('EMPTY BOX', 'for recording'), ('SPARKLES', 'curtain'), ('PATTERNS', 'color curtains'), ('UNION JACK', 'flags'), ('DARK STAGE', 'with amps'), ('FLOWERS', 'stage'), ('REVOLUTION', 'stage'), ('GO BACK', 'to Abbey Road'))] + \
         [(a, (w,), 0, SHARED) for a, ws in (('LAMP', ('plain', 'stripes', 'more stripes', 'rays')), ('CURTAIN', ('plain', 'lines', 'dots', 'blocks', 'clouds', 'zig zags')), ('PICTURE', ('none', 'earth', 'peace', 'soldiers', 'flowers', 'fists', 'all right', 'bombs'))) for w in ws]
# TBRBPanelPlaces2.png, counted on from there (32 and up)
PLACES2 = [('MICS', ('shown', 'put away'), i, SHARED) for i in (0, 1)] + [('FLOWERS', ('moving', 'off', 'hula girls'), i, SHARED) for i in (1, 0)] + [('SPOTLIGHT', (w,), 0, SHARED) for w in ('off', 'George', 'John', 'Paul', 'Ringo')] + \
          [('PICTURE', (w,), 0, SHARED) for w in ('factory', 'marching')] + [('YOUR CAMERA', ('put it in here', 'filming'), i, MINE) for i in (0, 1)]
# and the camera's own buttons, behind the two headings
SHOTS = [('CAMERA', ('last shot',), -1, MINE)] + [('HOLD', ('on', 'off'), i, MINE) for i in (0, 1)] + [('SHOTS', ('all', 'wide', 'close'), i, MINE) for i in range(3)] + [('ZOOM', ('off', 'in', 'closer'), i, MINE) for i in range(3)] + [('AIM', ('stage', 'at you'), i, MINE) for i in (0, 1)]
KEYS = ((('N', 'next'), ('M', 'last'), ('H', 'hold'), ('X', 'zoom')), (('G', 'shots'), ('T', 'aim at you'), ('B', 'leave')))
NAVY, DEEP, CREAM, GOLD, PALE, BOARD = (32, 58, 108), (24, 27, 38), (255, 244, 214), (230, 214, 154), (150, 170, 214), (15, 18, 27)


LIT = {'FLOWERS', 'CLAP', 'MOOD', 'MIXER', 'YOUR CAMERA', 'SHOTS', 'ZOOM', 'AIM'}                                                 # their last word doesn't mean off, so they never go dark


def is_off(name, words, on):
    return on > 0 and len(words) > 1 and on == len(words) - 1 and name not in LIT


# ---- the plain look
def font(text, size, wide):
    f = ImageFont.truetype(F, size)
    while f.getlength(text) > wide:
        size -= 2; f = ImageFont.truetype(F, size)
    return f


def plain_button(name, words, on, row):
    k = 2; im = Image.new('RGB', (512 * k, 256 * k), BOARD); d = ImageDraw.Draw(im); off = is_off(name, words, on)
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
    return im


def plain_head(h):
    im = Image.new('RGB', (1024, 512), BOARD); d = ImageDraw.Draw(im); d.text((512, 256), h, font=font(h, 96, 960), fill=GOLD, anchor='mm'); return im


def plain_keys():
    im = Image.new('RGB', (1024, 512), BOARD); d = ImageDraw.Draw(im); f = ImageFont.truetype(F, 50)
    for y, row in zip((205, 307), KEYS):
        x = 512 - (sum(f.getlength(k + ' ' + w) for k, w in row) + 56 * (len(row) - 1)) / 2
        for k, w in row:
            d.text((x, y), k, font=f, fill=GOLD, anchor='lm'); x += f.getlength(k + ' '); d.text((x, y), w, font=f, fill=CREAM, anchor='lm'); x += f.getlength(w) + 56
    return im


def plain_sign():
    im = Image.new('RGB', (1024, 512), BOARD); d = ImageDraw.Draw(im); d.rounded_rectangle([18, 18, 1006, 494], 40, fill=NAVY, outline=GOLD, width=10); d.text((512, 150), SIGN[0], font=font(SIGN[0], 90, 900), fill=CREAM, anchor='mm'); f = ImageFont.truetype(F, 66)
    for y, (a, b) in zip((280, 385), SIGN[1]):
        x = 512 - f.getlength(a + ' ' + b) / 2; d.text((x, y), a, font=f, fill=PALE, anchor='lm'); d.text((x + f.getlength(a + ' '), y), b, font=f, fill=GOLD, anchor='lm')
    return im


def plain_board():
    return Image.new('RGB', (1024, 512), BOARD)


# ---- the game's look
class Letters:
    """one of the game's fonts, cut out of its picture. first: the letters in the order they stand there"""
    AZ = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'

    def __init__(self, path, gap):
        a = np.array(Image.open(path).convert('RGBA'))[..., 3]; ink = a > 60; self.gap = gap; self.at = {}; left = list(self.AZ); y = 0; lines = ink.any(1)
        while y < len(lines) and left:
            if not lines[y]:
                y += 1; continue
            top = y
            while y < len(lines) and lines[y]:
                y += 1
            cols = ink[top:y].any(0); x = 0; base = None
            while x < len(cols) and left:
                if not cols[x]:
                    x += 1; continue
                x0 = x
                while x < len(cols) and cols[x]:
                    x += 1
                c = left.pop(0); rows = np.where(ink[top:y, x0:x].any(1))[0]
                if base is None and c not in 'gjpqyQ':
                    base = top + rows[-1] + 1                          # the line this row of letters stands on
                self.at[c] = [a[top:y, x0:x], top, base]
            for c, v in self.at.items():
                if v[2] is None:
                    v[2] = base
        self.cap = self.at['H'][2] - self.at['H'][1] - int(np.where((self.at['H'][0] > 60).any(1))[0][0])

    def width(self, text, size):
        s = size / self.cap; w = 0
        for c in text:
            w += (.3 * self.cap if c == ' ' else .42 * self.cap if c == '-' else .8 * self.cap if c == '&' else self.at[c][0].shape[1]) + self.gap * self.cap
        return (w - self.gap * self.cap) * s

    def draw(self, im, mid, line, text, size, fill, shadow=None):
        """size: how tall a capital is. line: what the letters stand on"""
        s = size / self.cap; ink = Image.new('L', im.size, 0); x = mid - self.width(text, size) / 2
        for c in text:
            if c == ' ':
                x += (.3 + self.gap) * size; continue
            if c == '-':
                ImageDraw.Draw(ink).rectangle([x, line - .47 * size, x + .42 * size, line - .24 * size], fill=255); x += (.42 + self.gap) * size; continue
            if c == '&':
                f = ImageFont.truetype(F, int(size * 1.3)); ImageDraw.Draw(ink).text((x, line), c, font=f, fill=255, anchor='ls'); x += (.8 + self.gap) * size * 1.2; continue
            g, top, base = self.at[c]; p = Image.fromarray(g).resize((max(1, round(g.shape[1] * s)), max(1, round(g.shape[0] * s))), Image.LANCZOS)
            ink.paste(p, (round(x), round(line - (base - top) * s)), p); x += g.shape[1] * s + self.gap * size
        if shadow:
            im.paste(shadow, (round(size * .06), round(size * .09)), ink)
        im.paste(fill, (0, 0), ink)


class Game:
    """the frames of the game's own menus round a flat card, in the game's letters. Nothing else on purpose"""
    # frame, card, quiet letters, the frame's colours from the outside in
    LOOK = {SHARED: ('options/gen/options_cal_border_TopBot.png', (84, 16, 20), (236, 166, 128), ((188, 38, 36), (224, 104, 26), (226, 168, 18))), MINE: ('main/gen/extras_cal_border_TopBot01.png', (12, 36, 82), (146, 188, 222), ((150, 205, 206), (46, 168, 240), (28, 98, 188)))}
    BOARD, CREAM, GOLD, OFF = (13, 11, 18), (250, 242, 222), (240, 184, 28), (34, 33, 38)

    def __init__(self, ui):
        self.p = lambda n: os.path.join(ui, n); self.big = Letters(self.p('gen/BureauGrotWide-Black(Bld54).png'), .07); self.small = Letters(self.p('track/gen/Agenda-Semibold(31).png'), .16)

    def edge(self, row):
        edge = Image.new('RGBA', (1024, 512)); e = Image.open(self.p(self.LOOK[row][0])).convert('RGBA'); edge.paste(e, (0, 384)); edge.paste(e.transpose(Image.FLIP_TOP_BOTTOM), (0, 0)); return edge

    def button(self, name, words, on, row):
        file, card, quiet, bands = self.LOOK[row]; off = is_off(name, words, on); edge = self.edge(row)
        solid = np.array(edge)[..., 3] > 128; inside = (np.cumsum(solid, 0) > 0) & (np.cumsum(solid[::-1], 0)[::-1] > 0); inside[:, :30] = inside[:, 994:] = False      # between the two frames, never past them
        im = Image.new('RGB', (1024, 512), self.BOARD); im.paste(card, (0, 0), Image.fromarray((inside * 255).astype('uint8'))); d = ImageDraw.Draw(im)
        for k, c in enumerate(bands):                                  # the sides, in the frame's own colours
            for x in (30 + k * 7, 987 - k * 7):
                d.rectangle([x, 70, x + 6, 441], fill=c)
        im.paste(edge, (0, 0), edge)
        if off:                                                        # the same, in the dark
            a = np.array(im).astype(float); g = a.mean(-1, keepdims=True); a = np.where((solid | inside)[..., None], (g * .75 + a * .25) * .42 + 8, a); im = Image.fromarray(a.astype('uint8'))
        d = ImageDraw.Draw(im)
        size = min(100, 100 * 850 / self.big.width(name, 100)); self.big.draw(im, 512, 204 + size / 2, name, size, (150, 147, 142) if off else self.CREAM)
        size, gap = 44, 70; wide = [self.small.width(w, size) for w in words]; all_ = sum(wide) + gap * (len(words) - 1)
        if all_ > 840:
            size, gap, wide = size * 840 / all_, gap * 840 / all_, [w * 840 / all_ for w in wide]; all_ = 840
        x = 512 - all_ / 2
        for i, (w, a) in enumerate(zip(words, wide)):
            self.small.draw(im, x + a / 2, 346, w, size, self.GOLD if i == on else (104, 102, 100) if off else quiet)
            if i == on:
                d.rectangle([x, 370, x + a, 376], fill=self.GOLD)
            x += a + gap
        return im

    def head(self, h):
        im = Image.new('RGB', (1024, 512), self.BOARD); size = 62; self.big.draw(im, 512, 256 + size / 2, h, size, (170, 166, 158)); return im

    def keys(self):
        im = Image.new('RGB', (1024, 512), self.BOARD); size = 42; l = self.small
        for y, row in zip((205, 307), KEYS):
            x = 512 - (sum(l.width(k, size) + l.width(w, size) + 24 for k, w in row) + 60 * (len(row) - 1)) / 2
            for k, w in row:
                a = l.width(k, size); l.draw(im, x + a / 2, y + size / 2, k, size, self.GOLD); x += a + 24; a = l.width(w, size); l.draw(im, x + a / 2, y + size / 2, w, size, self.CREAM); x += a + 60
        return im

    def sign(self):
        """a card like the buttons, with a line of what to press under the question"""
        im = self.button(' ', (' ',), -1, MINE); b, l = self.big, self.small; size = min(84, 84 * 860 / b.width(SIGN[0], 84)); b.draw(im, 512, 150 + size / 2, SIGN[0], size, self.CREAM); size = 62
        for y, (p, q) in zip((248, 336), SIGN[1]):
            gap = .42 * size; w = l.width(p, size) + gap + l.width(q, size); x = 512 - w / 2; l.draw(im, x + l.width(p, size) / 2, y + size / 2, p, size, self.LOOK[MINE][2]); l.draw(im, 512 + w / 2 - l.width(q, size) / 2, y + size / 2, q, size, self.GOLD)
        return im

    def board(self):
        return Image.new('RGB', (1024, 512), self.BOARD)


def save(cells, to, game):
    out = Image.new('RGB', (2048, 2048), Game.BOARD if game else BOARD)
    for n, c in enumerate(cells):
        out.paste(c.resize((512, 256), Image.LANCZOS), (n % 4 * 512, n // 4 * 256))
    out.save(to); print(len(cells), 'cells ->', to)


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__)); to = os.path.join(here, '..', 'unity', 'TBRBPanel.png'); button, head, board, keys = plain_button, plain_head, plain_board, plain_keys; sign = plain_sign
    kind = sys.argv[-1] if sys.argv[-1] in ('room', 'green', 'looks', 'looks2', 'more', 'places', 'places2', 'sign') else ''; sys.argv = sys.argv[:-1] if kind else sys.argv
    if kind:
        to = to.replace('TBRBPanel', 'TBRBSign' if kind == 'sign' else 'TBRBPanel' + kind.capitalize())
    game = len(sys.argv) > 2
    if game:
        g = Game(sys.argv[1]); to = sys.argv[2]; button, head, board, keys, sign = g.button, g.head, g.board, g.keys, g.sign
    if kind == 'green':
        cells = [button(*x) for x in GREEN] + [head('GREEN SCREENS')]; cells += [board()] * (64 - len(cells))
        save(cells[:32], to, game); save(cells[32:], to.replace('.png', '2.png'), game)
    elif kind == 'looks':
        save([button(*x) for x in NAMES[:32]], to, game)
    elif kind == 'looks2':
        cells = [button(*x) for x in NAMES2]; save(cells + [board()] * (32 - len(cells)), to, game)
    elif kind == 'sign':
        sign().save(to); print('the sign ->', to)
    elif kind == 'places':
        cells = [button(*x) for x in PLACES]; save(cells + [button('CAMERA', ('on', 'off'), i, MINE) for i in (0, 1)] + [button('CAMERA', ('next shot',), -1, MINE), head('CAMERA'), head('PLACES'), board()], to, game)
    elif kind == 'places2':
        cells = [button(*x) for x in PLACES2] + [head('B TO LEAVE'), head('CAMERA')] + [button(*x) for x in SHOTS] + [keys()] + [button(*x) for x in TONES[6:]] + [button('FLOWERS', ('moving', 'off', 'hula girls'), 2, SHARED)]; save(cells + [board()] * (32 - len(cells)), to, game)
    elif kind == 'more':
        save([button(*x) for x in MORE] + [head('COLOR FILTERS'), head('MIRROR'), head('PLACES'), board()], to, game)
    elif kind == 'room':
        cells = [button(n, w, on, SHARED) for n, w, on in ROOM] + [head('STUDIO TWO')] + [button(*x) for x in TONES[:6]]; save(cells + [board()] * (32 - len(cells)), to, game)
    else:
        save([button(name, words, on, row) for name, words, row in BUTTONS for on in range(len(words))] + [head(SHARED), head(MINE), board()] + [button('VIDEO', ('on', 'off'), i, SHARED) for i in (0, 1)], to, game)
