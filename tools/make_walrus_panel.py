"""Draws the Walrus world's buttons: make_buttons.py's cells (context/BUTTONS.md), with nothing round the frames, so the board shows there.

    python tools/make_walrus_panel.py                 the plain one in this repo, unity/TBRBPanelWalrus.png
    draw(<the game's ui folder>)                      the real one (pack_walrus.py does that). It's the game's art, so it isn't in the repo

TBRBWalrusBuilder.cs counts the cells in this order: add at the end.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(HERE, 'tools'))
import make_buttons as B  # noqa: E402
import make_panel as P  # noqa: E402

PICKS = [('SONG SHOW', 'from the start')] + [(n, 'backdrop') for n in ('WALL', 'CLOUDS', 'WAVES', 'BULLSEYE', 'STRIPES', 'DOTS')]


def bare(im):
    """the board's colour round a cell taken away: only what hangs together with the corners"""
    a = np.array(im.convert('RGB')); same = Image.fromarray(((np.abs(a.astype(int) - P.Game.BOARD).max(-1) < 3) * 255).astype('uint8'))
    big = Image.new('L', (same.width + 2, same.height + 2), 255); big.paste(same, (1, 1)); ImageDraw.floodfill(big, (0, 0), 128); return np.array(big)[1:-1, 1:-1] == 128


def draw(ui=None):
    g = P.Game(ui) if ui else B.Plain(); lines = ['%s|%s|%s' % (n, w, on) for n, w in PICKS for on in ('', '0')] + ['COLOUR!|blue,green,purple,red', 'EFFECTS|on,off||you', 'FLOOR|on,off||you']
    ims = [g.button(*c) for l in lines for c in B.cells(l)]; buttons = len(ims); ims += [g.head(h) for h in (P.SHARED, P.MINE, 'I AM THE WALRUS')]; out = Image.new('RGBA', (2048, 2048), P.Game.BOARD + (0,))
    for i, im in enumerate(ims):
        rgb = np.array(im.convert('RGB')).astype('f'); solid = (~bare(im)).astype('f') if i < buttons else np.clip((rgb.max(-1) - 18) / 148, 0, 1)      # a row's title is only its letters
        rgb = rgb if i < buttons else np.full_like(rgb, (170, 166, 158)); small = lambda x: np.array(Image.fromarray(x.astype('f')).resize((512, 256), Image.BOX)); a = small(solid)
        c = np.stack([small(rgb[..., k] * solid) for k in range(3)], -1) / np.maximum(a, 1e-3)[..., None]; c[a < 1e-3] = P.Game.BOARD
        out.paste(Image.fromarray(np.concatenate([c, a[..., None] * 255], -1).clip(0, 255).astype('uint8'), 'RGBA'), (i % 4 * 512, i // 4 * 256))
    return out


if __name__ == '__main__':
    draw().save(os.path.join(HERE, 'unity', 'TBRBPanelWalrus.png'), optimize=True)
