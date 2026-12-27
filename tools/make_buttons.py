"""Draws new buttons in the look the owner approved (context/BUTTONS.md), without touching the worlds' own pictures.

  python tools/make_buttons.py <the game's ui folder> <picture.png> "SPAWN|upstairs" "MUSIC|on,off" "RAIN|on,off||you"
  python tools/make_buttons.py <the game's ui folder> <picture.png> ref          the reference sheet

A button is  NAME|word,word|which word is on|who.  Leave "which" out and every state is drawn, one cell each, in order. A single word
has nothing to choose, so it gets no underline; put 0 there to draw it picked. who: 'all' (red, everybody sees it) or 'you' (blue).
The last of several words counts as off and is drawn dark. If yours doesn't mean off, end the name with a !, as in "WEATHER!|sun,rain".
The picture is 2048 x 2048, 4 x 8 cells of 512 x 256, as in make_panel.py. With - for the ui folder the frames and letters are plain
stand-ins: only those may go in this repo.
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_panel as P


class Plain(P.Game):
    """the same button with no game art in it: straight bars for the frames, DejaVu for the letters"""
    def __init__(self):
        outer = self

        class Ink:
            def width(self, text, size):
                return outer.f(size).getlength(text)

            def draw(self, im, mid, line, text, size, fill, shadow=None):
                ImageDraw.Draw(im).text((mid, line), text, font=outer.f(size), fill=fill, anchor='ms')
        self.big = self.small = Ink()

    def f(self, size):
        return ImageFont.truetype(P.F, max(6, round(size / .73)))          # a capital is .73 of the size

    def edge(self, row):
        e = Image.new('RGBA', (1024, 512)); d = ImageDraw.Draw(e)
        for k, c in enumerate(self.LOOK[row][3]):
            d.rectangle([30 + 7 * k, 40 + 10 * k, 993 - 7 * k, 49 + 10 * k], fill=c + (255,)); d.rectangle([30 + 7 * k, 462 - 10 * k, 993 - 7 * k, 471 - 10 * k], fill=c + (255,))
        return e


def cells(line):
    """[(name, words, on, who)] for one written button"""
    a = (line.split('|') + ['', '', ''])[:4]; words = tuple(w.strip() for w in a[1].split(',')); who = P.MINE if a[3].strip().lower().startswith('you') else P.SHARED
    name = a[0].strip().upper()
    if name.endswith('!'):
        name = name[:-1].strip(); P.LIT.add(name)
    on = [int(a[2])] if a[2].strip() else list(range(len(words))) if len(words) > 1 else [-1]
    return [(name, words, i, who) for i in on]


def ref(g, plain):
    W, H = 2400, 2370; im = Image.new('RGB', (W, H), (30, 28, 34)); d = ImageDraw.Draw(im); G = P.Game; T = lambda s: ImageFont.truetype(P.F, s); white, grey, mark = (250, 242, 222), (168, 163, 156), (120, 220, 255)
    text = lambda x, y, s, size=24, c=grey, a='ls': d.text((x, y), s, font=T(size), fill=c, anchor=a)
    head = lambda x, y, s: text(x, y, s, 34, white)
    head(70, 84, 'TBRB WORLD BUTTONS'); text(620, 84, 'plain stand-ins for the game\'s frames and letters: sizes and colours are right, the look is not' if plain else 'the approved look. Has the game\'s art in it: never put this picture in the public repo', 24)
    # 1: one button, measured
    X, Y = 330, 210; head(70, 160, '1  One button, drawn at 1024 x 512'); im.paste(g.button('MUSIC', ('on', 'off'), 0, P.SHARED), (X, Y))
    def up(x, a, b, s, right=False):                                       # a height, marked beside the button
        d.line([(x, Y + a), (x, Y + b)], fill=mark, width=3)
        for q in (a, b):
            d.line([(x - 9, Y + q), (x + 9, Y + q)], fill=mark, width=3)
        for i, t in enumerate(s.split('\n')):
            text(x + 22 if right else x - 22, Y + (a + b) / 2 + 9 + 30 * (i - (s.count('\n')) / 2), t, 23, mark, 'ls' if right else 'rs')
    up(X - 30, 0, 128, 'frame, top\n128 high'); up(X - 30, 384, 512, 'frame, bottom\n128 high'); up(X + 1054, 154, 254, 'name: capitals 100 high, on y 254. Too long for 850 wide: make it smaller', True)
    up(X + 1054, 302, 346, 'words: capitals 44 high, on y 346, 70 apart, 840 wide at most', True); up(X + 1054, 370, 376, 'gold line: y 370 to 376, just as wide as the word that\'s on', True)
    for i, t in enumerate(('Sides: three bars 7 wide, from x 30 in, y 70 to 441,', 'in the frame\'s own colours from the outside in.', 'Everything in the middle, x 512. Card is one flat colour.')):
        text(X + 1076, Y + 28 + 32 * i, t, 23, mark)
    for i, t in enumerate(('Shrunk to 512 x 256 for the picture (4 across, 8 down, 2048 x 2048).', 'On the wall it\'s .40 x .20 m.')):
        text(X + 1076, Y + 452 + 32 * i, t, 23, mark)
    # 2: the states
    y = 860; head(70, y - 34, '2  Every state'); demo = [(('MUSIC', ('on', 'off'), 0, P.SHARED), 'Everybody: red', 'the setting that\'s on: gold, underlined'), (('MUSIC', ('on', 'off'), 1, P.SHARED), 'Off', 'the same in the dark. The last word is off'), (('RAIN', ('on', 'off'), 0, P.MINE), 'Just for you: blue', 'only you see the change'), (('RAIN', ('on', 'off'), 1, P.MINE), 'Just for you, off', ''),
                                                             (('NEXT', ('layout',), -1, P.SHARED), 'Does one thing', 'nothing to choose, so no gold line'), (('VINES', ('green screen',), 0, P.SHARED), 'Picked', 'one of a row of choices, this one is on'), (('MOOD', ('calm', 'into it', 'screaming'), 1, P.SHARED), 'Three settings', 'none of them is "off", so never dark'), (('HERE COMES THE SUN', ('9 of 39',), 0, P.SHARED), 'A long name', 'smaller letters, still one line')]
    for i, (b, t, s) in enumerate(demo):
        x, yy = 70 + i % 4 * 572, y + i // 4 * 370; im.paste(g.button(*b).resize((544, 272), Image.LANCZOS), (x, yy)); text(x, yy + 304, t, 24, white); text(x, yy + 334, s, 20)
    # 3: colours
    y = 1690; head(70, y - 34, '3  Colours')
    rows = [('Everybody', [('card', G.LOOK[P.SHARED][1]), ('other words', G.LOOK[P.SHARED][2])] + [('side %d' % (i + 1), c) for i, c in enumerate(G.LOOK[P.SHARED][3])]), ('Just for you', [('card', G.LOOK[P.MINE][1]), ('other words', G.LOOK[P.MINE][2])] + [('side %d' % (i + 1), c) for i, c in enumerate(G.LOOK[P.MINE][3])]),
            ('Both', [('name', G.CREAM), ('on + line', G.GOLD), ('board', G.BOARD), ('row title', (170, 166, 158)), ('name, off', (150, 147, 142))])]
    for r, (n, cs) in enumerate(rows):
        yy = y + r * 134; text(70, yy + 48, n, 24, white)
        for i, (s, c) in enumerate(cs):
            x = 270 + i * 176; d.rectangle([x, yy, x + 160, yy + 56], fill=c, outline=(90, 86, 96)); text(x, yy + 82, s, 18); text(x, yy + 104, '%02X%02X%02X' % c, 18, white)
    # 4: on the wall
    head(1290, y - 34, '4  On the wall'); s = 560; ox, oy = 1290 + 30, y; bw, bh = int((4 * .42 + .06) * s), int(.66 * s); d.rectangle([ox, oy, ox + bw, oy + bh], fill=G.BOARD)
    for r, (row, h, yy) in enumerate((([('LIGHTS', ('bright', 'dark'), 0, P.SHARED), ('MOOD', ('calm', 'into it', 'screaming'), 0, P.SHARED), ('STAGE GEAR', ('out', 'put away'), 0, P.SHARED)], P.SHARED, .165), ([('CROWD', ('shown', 'hidden'), 0, P.MINE), ('PICTURE', ('film', 'plain'), 0, P.MINE), ('SMOKE', ('on', 'off'), 1, P.MINE)], P.MINE, -.165))):
        t = g.head(h).crop((0, 180, 1024, 332)).resize((int(.4 * s), int(.06 * s)), Image.LANCZOS); im.paste(t, (ox + bw // 2 - t.width // 2, int(oy + bh / 2 - (yy + .118) * s - t.height / 2)))
        for i, b in enumerate(row):
            q = g.button(*b).resize((int(.4 * s), int(.2 * s)), Image.LANCZOS); im.paste(q, (int(ox + bw / 2 + (i - 1) * .42 * s - q.width / 2), int(oy + bh / 2 - (yy - .02) * s - q.height / 2)))
    text(1290 + 30, oy + bh + 34, 'One dark board. Red row on top, blue row under it. Buttons .42 m apart, rows .33 m.', 20)
    # 5: no
    y = 2170; head(70, y, '5  Never')
    for i, t in enumerate(('No gradients, flowers, sparkles, beads or pills: tried and turned down, they make it look AI-made. No icons, glows or shadows either.', 'No new colours, no second font, no words on the card besides the name and its settings. Short words, the way you\'d say them.', 'Too plain is wrong too: the frame and the letters have to be the game\'s own.')):
        text(70, y + 46 + 36 * i, t, 24)
    return im


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    ui, to = sys.argv[1:3]; plain = ui == '-'; g = Plain() if plain else P.Game(ui)
    if sys.argv[3] == 'ref':
        ref(g, plain).save(to); print('reference sheet ->', to)
    else:
        all_ = [c for a in sys.argv[3:] for c in cells(a)]
        if len(all_) > 32:
            sys.exit('%d cells: one picture holds 32' % len(all_))
        P.save([g.button(*c) for c in all_] + [g.board()] * (32 - len(all_)), to, True)
        for i, c in enumerate(all_):
            print('cell %2d  %s  [%s]%s' % (i, c[0], ', '.join(c[1]), '  on: ' + c[1][c[2]] if c[2] >= 0 else ''))
