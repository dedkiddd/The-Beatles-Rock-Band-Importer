"""The Fox Theater's buttons: one picture with every button in every state, 4 across and 8 down. python tools/make_fox_panel.py <out.png>
A name with 'idiot' in it gives the American Idiot stage's: unity/Fox/IdiotPanel.png"""
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 512, 256
FONT = '/usr/share/fonts/truetype/google-fonts/ofl/roboto/Roboto[wdth,wght].ttf'
RED, WHITE, GREY, BLACK = (222, 24, 32), (244, 240, 232), (120, 116, 112), (14, 13, 14)
# big word, small word, lit
IDIOT = "idiot" in sys.argv[1].lower()
CELLS = [('AUTO SHOW', 'on: changes by itself', 1), ('AUTO SHOW', 'off', 0), ('NEXT LOOK', '105 from the game', 0), ('HOUSE LIGHTS', 'off', 0),
         ('HOUSE LIGHTS', 'on', 1), ('STROBES', 'off', 0), ('STROBES', 'on: flashing lights!', 1), ('CROWD MOOD', 'taking it easy', 0),
         ('CROWD MOOD', 'into it', 1), ('CROWD MOOD', 'POGO!', 1), ('CROWD', 'everywhere', 1), ('CROWD', 'out of the pit', 1),
         ('CROWD', 'nobody', 0), ('BEAMS', 'on', 1), ('BEAMS', 'off', 0), ('MIRROR', 'off', 0),
         ('MIRROR', 'on', 1), ('STAGE', 'take me there', 0), ('PIT', 'take me there', 0), ('BALCONY', 'take me there', 0),
         ('FOR EVERYBODY', '', 2), ('JUST FOR YOU', '', 2), ('GO TO', '', 2), ('', '', 3)]
if IDIOT:                                                              # the American Idiot stage: a few others, and eight more
    CELLS[2], CELLS[3], CELLS[4] = ('NEXT LOOK', '114 from the game', 0), ('FIELD LIGHTS', 'off', 0), ('FIELD LIGHTS', 'on', 1)
    CELLS[11], CELLS[18], CELLS[19] = ('CROWD', 'room at the front', 1), ('RUNWAY', 'take me there', 0), ('SOUND TOWER', 'take me there', 0)
    CELLS[23:] = [('SIGN', 'on', 1), ('SIGN', 'off', 0), ('SIGN MOTOR', 'down', 1), ('SIGN MOTOR', 'up', 0), ('SCREENS', 'live camera', 1), ('SCREENS', 'just colors', 0),
                  ('FLAMES', 'fire!', 1), ('SPARKS', 'light them', 1), ('FIREWORKS', 'over the roof', 1)]


def font(size, wide, heavy):
    f = ImageFont.truetype(FONT, size); f.set_variation_by_axes([heavy, wide] if f.get_variation_axes()[0]['name'] in (b'Weight', 'Weight') else [wide, heavy]); return f


def rough(size, seed, amount):
    """the specks a cheap photocopier leaves"""
    r = random.Random(seed); m = Image.new('L', size, 255); d = ImageDraw.Draw(m)
    for _ in range(amount):
        x, y, s = r.random() * size[0], r.random() * size[1], r.choice((1, 1, 2, 3)); d.ellipse((x, y, x + s, y + s), fill=r.choice((0, 90)))
    return m.filter(ImageFilter.GaussianBlur(.6))


def cell(big, small, kind, seed):
    im = Image.new('RGB', (W, H), BLACK); d = ImageDraw.Draw(im)
    if kind == 3:
        return im
    if kind == 2:
        f = font(74, 75, 900); d.text((W / 2, H / 2), big, WHITE, f, 'mm'); return im
    ink = Image.new('RGB', (W, H), BLACK); q = ImageDraw.Draw(ink); back, fore, low = (RED, WHITE, BLACK) if kind else ((38, 36, 37), WHITE, GREY)
    r = random.Random(seed); edge = [(10 + r.random() * 8, 12 + r.random() * 8), (W - 10 - r.random() * 8, 8 + r.random() * 10), (W - 8 - r.random() * 10, H - 10 - r.random() * 8), (12 + r.random() * 8, H - 8 - r.random() * 10)]
    q.polygon(edge, back); size = 120
    while font(size, 75, 900).getlength(big) > W - 70:
        size -= 3
    q.text((W / 2, 104), big, fore, font(size, 75, 900), 'mm'); q.text((W / 2, 196), small, low if kind else (176, 170, 164), font(40, 85, 700), 'mm')
    im.paste(ink, (0, 0), rough((W, H), seed, 420)); return im


out = Image.new('RGB', (W * 4, H * 8), BLACK)
for i, (a, b, k) in enumerate(CELLS):
    out.paste(cell(a, b, k, i), (i % 4 * W, i // 4 * H))
out.save(sys.argv[1])
