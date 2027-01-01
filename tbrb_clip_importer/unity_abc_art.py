"""The pictures of the ABC Cinema that the games don't have: the swirl ceiling, the ruched curtain, the seats, the carpet.
Painted the way the games paint theirs: the shading of a relief is in the picture itself, small, and a little worn. numpy only."""
import numpy as np


def noise(h, w, rough=1.6, seed=1):
    """even noise that repeats, 0 to 1. rough: 0 is sand, 2 is clouds"""
    r = np.random.default_rng(seed); f = np.fft.rfft2(r.standard_normal((h, w)))
    y, x = np.fft.fftfreq(h)[:, None] * h, np.fft.rfftfreq(w)[None] * w; k = np.hypot(y, x); k[0, 0] = 1
    a = np.fft.irfft2(f / k ** rough, (h, w)); a -= a.mean(); return np.clip(.5 + a / (a.std() * 5), 0, 1)


def blur(a, s):
    h, w = a.shape[:2]; y, x = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]; g = np.exp(-2 * (np.pi * s) ** 2 * (x * x + y * y))
    if a.ndim == 3:
        return np.stack([blur(a[..., i], s) for i in range(a.shape[2])], -1)
    return np.fft.irfft2(np.fft.rfft2(a) * g, (h, w))


def relief(H, deep=1.0, sun=(-.5, .75), soft=1.5):
    """a height map's shading: lit from sun (right, up), darker in its hollows. About 1 where it's flat"""
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * deep; gy = (np.roll(H, 1, 0) - np.roll(H, -1, 0)) * deep      # rows go down, up is up
    n = 1 / np.sqrt(1 + gx * gx + gy * gy); d = (-gx * sun[0] - gy * sun[1] + .8) * n / .8
    low = H - blur(H, 9 * soft); return np.clip(d, .25, 1.9) * np.clip(1 + low * 1.6, .45, 1.25)


def paint(rgb, shade, grime=None, warm=.12):
    """a colour x a shading. What's dark turns a bit warmer and richer, as in the games' pictures"""
    c = np.array(rgb, 'f')[None, None] / 255; s = shade[..., None]
    if grime is not None:
        s = s * grime[..., None]
    out = c * s * (1 + warm * (1 - np.clip(s, 0, 1)) * np.array([1.0, .1, -.6])[None, None]); return np.clip(out, 0, 1)


def im(rgb, a=None):
    h, w = rgb.shape[:2]; o = np.ones((h, w, 4), 'f'); o[..., :3] = rgb
    if a is not None:
        o[..., 3] = a
    return (np.clip(o, 0, 1) * 255 + .5).astype('u1')


def _stroke(h, w, pts, wide):
    """height of a raised line through pts (x, y, in tiles, repeating), wide: half its width at each point"""
    y, x = np.mgrid[0:h, 0:w]; x = (x + .5) / w; y = (y + .5) / h; H = np.zeros((h, w), 'f')
    for (px, py), r in zip(pts, wide):
        dx = (x - px + .5) % 1 - .5; dy = ((y - py + .5) % 1 - .5) * h / w; d = np.hypot(dx, dy) / r; H = np.maximum(H, np.sqrt(np.clip(1 - d * d, 0, 1)) * r / .035)
    return H


def swirls(n=512):
    """the ceiling: rows of scrolls, each a ring that opens into a tail reaching for the next one. Two by two on a tile of 1.1 m"""
    H = np.zeros((n, n), 'f'); t = np.linspace(0, 1, 260); R = .118
    for cx, cy in ((.25, .2), (.75, .2), (0, .7), (.5, .7)):           # round once and a bit, then off to the ring below on the right
        a = 1.9 + t * 2 * np.pi * 1.22; r = np.interp(t, [0, .25, 1], [R * .62, R, R * 1.06]); p = np.stack([cx + r * np.cos(a), cy - r * np.sin(a) * 1.12], 1)
        d = p[-1] - p[-4]; d /= np.hypot(*d); e = np.array([cx + .25 - R * .55, cy + .5 - R * 1.05]); k = np.linspace(0, 1, 90)[:, None]; c = p[-1] + d * .16; tail = (1 - k) ** 2 * p[-1] + 2 * k * (1 - k) * c + k * k * e
        H = np.maximum(H, _stroke(n, n, np.concatenate([p, tail]), np.concatenate([np.interp(t, [0, .2, 1], [.016, .034, .034]), np.linspace(.034, .012, 90)])))
    H = blur(H, 1.6) + .05 * noise(n, n, 1.1, 3); s = relief(H, 6.5); g = .8 + .4 * noise(n, n, 1.7, 5)
    c = paint((196, 142, 62), s, g); return im(c + .10 * np.clip(s - 1.1, 0, 1)[..., None] * np.array([1, .85, .5]))


def smooth(rgb, seed=1, n=512):
    """a painted wall: even, a little cloudy, with the faintest brush marks"""
    return im(paint(rgb, .93 + .12 * noise(n, n, 2.1, seed) + .025 * noise(n, n, .7, seed + 1)))


def plaster(rgb, n=256, seed=2, rough=1.7, much=.3):
    return im(paint(rgb, relief(.3 * noise(n, n, 1.4, seed), 2) * (1 - much / 2 + much * noise(n, n, rough, seed + 1))))


def _wave(n, k, r, rows=1, ring=False):
    """rows x n: soft random lines between 0 and 1, about k bumps long"""
    a = r.random((rows, k + 3)); a = np.concatenate([a[:, :k], a[:, :1]], 1) if ring else a[:, :k + 1]; x = np.linspace(0, k, n, endpoint=not ring); i = np.minimum(x.astype(int), k - 1); t = x - i; t = t * t * (3 - 2 * t); return a[:, i] * (1 - t) + a[:, i + 1] * t


def folds(v, count, r, ring=False, grow=1.0, deep=(.35, 1.0), bumps=3):
    """height of cloth gathered in folds. v (rows x columns): how far down the cloth each point is, 0 to 1. Every fold has its own width, and fades in and out along its way"""
    n = v.shape[1]; w = r.uniform(.55, 1.6, count) * np.linspace(1, grow, count); b = np.concatenate([[0], np.cumsum(w) / w.sum()]); q = v % 1 if ring else np.clip(v, 0, .99999); i = np.clip(np.searchsorted(b, q.ravel(), 'right').reshape(q.shape) - 1, 0, count - 1)
    t = (q - b[i]) / (b[i + 1] - b[i]); a = deep[0] + (deep[1] - deep[0]) * _wave(n, bumps, r, count, ring); lean = .55 + .5 * _wave(n, bumps, r, count, ring); c = np.broadcast_to(np.arange(n), q.shape); return np.sin(np.pi * t ** lean[i, c]) ** .85 * a[i, c] * np.sqrt((w / w.mean())[i])


def lit_cloth(P, H, rgb, sheen=.10, weave=.05, seed=5, hollow=1.3, wrap=False):
    """P: rows x columns x 3 (right, up, to you), metres. H: its folds, 0 to 1. -> the cloth's picture, lit from the upper left"""
    g = lambda ax: (np.roll(P, -1, ax) - np.roll(P, 1, ax)) if wrap else np.gradient(P, axis=ax); m = np.cross(g(0), g(1)); m /= np.linalg.norm(m, axis=2)[..., None] + 1e-12; m *= np.sign(m[..., 2:] + 1e-9)
    sun = np.array([-.38, .62, .69]); d = m @ sun; half = sun + [0, 0, 1]; half /= np.linalg.norm(half); shine = np.clip(m @ half, 0, 1) ** 18; low = (H - blur(H, H.shape[0] / 60)) * hollow + (H - blur(H, H.shape[0] / 170)) * .5
    s = (.34 + .86 * np.clip(.18 + .82 * d, 0, 1) ** 1.15) * np.clip(1 + low * 1.15, .3, 1.25); r = np.random.default_rng(seed); k = H.shape; s = s * (1 + weave * (r.random(k) + .6 * r.random((k[0], 1)) + .6 * r.random((1, k[1])) - 1.1)); return im(np.clip(paint(rgb, s) + (shine * sheen)[..., None] * (np.array(rgb) / 255 * .6 + .4), 0, 1))


SWAG = {}


def swag_form(kind, n=1024):
    """how one kind of swag hangs -> how deep it dips across (u -1 to 1), and its folds. The mesh and the picture both come from this"""
    if kind not in SWAG:
        r = np.random.default_rng({'cream': 11, 'red': 23}[kind]); u = np.linspace(-1, 1, n)[None]; v = np.linspace(0, 1, n)[:, None] + 0 * u; slow = (_wave(n, 2, r, 1) - .5) * .05 + sum((_wave(n, k, r, 1) - .5) * .05 / k * np.sin(v * (3 + k) + k) for k in (2, 3, 5))
        big, small = (15, 41) if kind == 'cream' else (10, 27); w = v + slow * np.sin(np.pi * v) * (1 - u ** 4); H = folds(w, big, r, grow=1.5); ends = np.abs(u) ** 1.5; H = H * (.75 + .25 * ends) + folds(w + .01 * np.sin(5 * u), small, r, grow=1.3, deep=(0, .55), bumps=5) * (.35 + .5 * ends); SWAG[kind] = blur(H, n / 400) / H.max()
    return SWAG[kind]


def swag_dip(u, kind):
    u = (np.sqrt(u * u + .012) - .1095) / .8965; return np.clip(1 - u ** 1.55, 0, 1) ** .86 if kind == 'cream' else np.clip(1 - u ** 1.8, 0, 1) ** .74


def drape(rgb, kind='red', wide=2.3, drop=1.9, n=1024, deep=.075):
    """cloth hung from two points: folds that run from corner to corner and crowd together there. The whole swag, once"""
    H = swag_form(kind, n); u = np.linspace(-1, 1, n)[None]; v = np.linspace(0, 1, n)[:, None]; P = np.stack([np.broadcast_to(u * wide / 2, H.shape), -(.12 + v ** 1.1 * drop) * swag_dip(u, kind) - .02 * v, H * deep * (.35 + .65 * (1 - u ** 4)) + .25 * np.sin(v * 2.8) * (1 - u ** 4)], 2)
    o = lit_cloth(P, H, rgb, .12 if kind == 'cream' else .07); hem = np.clip(1 - np.abs(v - .972) / .0035, 0, 1) * .3; o[..., :3] = (o[..., :3] * (1 - hem)[..., None]).astype('u1'); return o


def festoon_form(n=1024):
    if 'festoon' not in SWAG:
        r = np.random.default_rng(21); x = (np.arange(n) / n)[None]; y = (np.arange(n) / n)[:, None]; u = (x * 2) % 1; hang = (4 * u * (1 - u)) ** .8; w = y - hang * .17 * (1 + .25 * (_wave(n, 4, r, 1, True) - .5)) + .012 * np.sin(y * 4 * np.pi) * hang
        side = np.minimum(u, 1 - u); H = folds(w, 7, r, True, deep=(.7, 1), bumps=6) * (.45 + .55 * np.clip(side / .2, 0, 1)) + folds(w + .004 * np.sin(x * 8 * np.pi), 29, r, True, deep=(0, .5), bumps=8) * .55; pull = np.clip(side / .05, 0, 1) ** .5; SWAG['festoon'] = blur(H * (.25 + .75 * pull) + .9 * hang ** .5, 1.6) / 2.2
    return SWAG['festoon']


def festoon(n=1024, rgb=(88, 32, 32)):
    """the ruched curtain behind the drums: gathered every 0.7 m, the cloth between hanging in rows of swags, with glitter in it. A tile: 1.4 x 1.4 m, two gathers, seven swags"""
    H = festoon_form(n); x, y = np.meshgrid(np.arange(n) / n * 1.4, -np.arange(n) / n * 1.4); P = np.stack([x, y, H * .13], 2); o = lit_cloth(P, H, rgb, .12, hollow=1.6, wrap=True); g = np.random.default_rng(4).random((n, n)); g = blur((g > .992).astype('f'), .6) * 3
    return np.dstack([np.clip(o[..., :3] + (g * np.clip(H, 0, 1) * 90)[..., None] * np.array([1, .8, .7]), 0, 255).astype('u1'), o[..., 3]])


def seat(n=256):
    """one seat's picture. Left half: red velvet (buttonless, worn on top). Right half: the brown board of its back, with the cast iron below"""
    o = np.zeros((n, n, 3), 'f'); y, x = np.mgrid[0:n, 0:n // 2]; u, v = x / (n // 2), y / n; g = .82 + .36 * noise(n, n // 2, 1.5, 31); e = np.clip(np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) / .1, 0, 1)
    o[:, :n // 2] = paint((122, 36, 30), (.5 + .5 * e ** .7) * g * (1.12 - .25 * v)); w = .8 + .4 * noise(n, n // 2, 1.2, 33); grain = .9 + .2 * np.sin((u * 26 + 3 * noise(n, n // 2, 2, 34)) * 6.28) * .5
    o[:, n // 2:] = paint((96, 48, 32), (.55 + .45 * e ** .6) * w * grain); return im(o)


def carpet(n=512):
    """deep red, with a small thirties pattern of fans"""
    y, x = np.mgrid[0:n, 0:n] / n; c = np.zeros((n, n, 3), 'f') + np.array([104, 22, 24]) / 255
    for k, (cx, cy) in enumerate(((.25, .5), (.75, .5), (0, 1), (.5, 1), (0, .5 - .5), (.5, 0))):
        d = np.hypot(((x - cx + .5) % 1 - .5), ((y - cy + .5) % 1 - .5)) * 4; up = ((cy - y + .5) % 1 - .5) >= 0; a = np.arctan2(((cy - y + .5) % 1 - .5), ((x - cx + .5) % 1 - .5)); ring = (np.abs(d - .86) < .05) | (np.abs(d - .3) < .04); ray = (np.abs(((a / np.pi * 7) % 1) - .5) < .12) & (d > .36) & (d < .78)
        c[(ring & up) & (d < 1)] = np.array([158, 104, 52]) / 255; c[ray & up] = np.array([60, 18, 26]) / 255
    f = np.random.default_rng(6).random((n, n)); return im(np.clip(blur(c, .7) * (.74 + .3 * f[..., None]) * (.82 + .36 * noise(n, n, 1.7, 41))[..., None], 0, 1))


def planks(grey, bump, rgb=(132, 104, 84)):
    """the stage: the game's worn black boards and their gaps (Beatles: Rock Band, floor_black), in the film's bare brown wood"""
    g = grey.astype('f') / 255; g = g / max(g.mean(), 1e-3); k = bump.shape[0] // g.shape[0]; b = bump[::k, ::k, 1].astype('f') / 255 - .5 if k > 1 else bump[..., 1].astype('f') / 255 - .5
    if b.shape != g.shape:
        b = np.kron(b, np.ones((g.shape[0] // b.shape[0], g.shape[1] // b.shape[1])))
    r = np.random.default_rng(2).random(g.shape[0] // 16)[np.arange(g.shape[0]) // 16][:, None]; return im(paint(rgb, np.clip((.25 + .75 * g) * (1 + 1.1 * b) * (.9 + .2 * r), .15, 1.7)))


def dye(px, rgb, deep=1.0, least=.0):
    """one of the games' curtains in another colour: its light and dark stay"""
    g = px[..., :3].astype('f').max(2) / 255; row = np.percentile(g, 85, axis=1, keepdims=True); k = np.ones(31) / 31; row = np.convolve(np.pad(row[:, 0], 15, 'edge'), k, 'valid')[:, None]; g = g / row          # without its own fade to the floor: the light does that here
    return im(paint(rgb, np.clip(least + (1 - least) * np.clip(g, 0, 1.25) ** deep, .05, 1.25)))


def beans(w=128, h=32):
    """jelly beans: 8 colours side by side, from their shadow on the boards up to the shine on top"""
    cols = np.array([(196, 22, 24), (238, 178, 22), (30, 132, 52), (236, 104, 20), (232, 84, 138), (244, 238, 226), (34, 26, 28), (116, 42, 138)], 'f') / 255; v = np.linspace(0, 1, h)[:, None, None]
    c = cols[np.arange(w) * 8 // w][None] * (.32 + .78 * v) + np.exp(-((v - .9) / .07) ** 2) * .38; return im(c[::-1])
