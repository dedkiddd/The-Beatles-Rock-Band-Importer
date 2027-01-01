"""The ABC Cinema in Manchester (Ardwick), as it was on 20 November 1963: the hall and the stage. No game has this room. Its shape comes from
photos, the seating plan and the colour film, and it's built here out of plain sums. The band's gear, the curtains, the boards, the gold and the
lamps are the games' own: The Beatles: Rock Band and Green Day: Rock Band (`collect`).

    collect(tbrb world+char root, gdrb world root, file)      reads the games, once
    build(file, folder)                                       writes set.fbx, Textures/ and manifest.json for TBRBWorldBuilder

Metres. x to the right as the audience sees it, y away from the audience (the stage is at +y, the seats at -y), z up. 0, 0, 0 is the stage floor
in the middle of the mics. Every surface gets a place in one shared light picture; `bake` fills it with Cycles, one layer for each kind of lamp."""
import json, math, os, pickle
import numpy as np
try:
    from . import unity_abc_art as art
except ImportError:
    import unity_abc_art as art

INCH = .0254
HALF = 13.45                            # half the hall's width
REAR = -43.2
SIDES = (-1, 1)


def near(y):
    """The room is laid out with rows 0.865 m apart. In 1938 they were tighter: everything past the front of the stalls moves up by this much"""
    return np.where(np.asarray(y) < -3.5, -3.5 + (np.asarray(y) + 3.5) * .84, y)


def near3(p):
    p = np.array(p, 'f8'); p[..., 1] = near(p[..., 1]); return p


def curve(pts, n, closed=False):
    """a smooth line through points, n steps of even length"""
    P = np.asarray(pts, 'f8'); k = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1) ** .5)]); t = np.linspace(0, k[-1], 400); out = []
    m = np.zeros_like(P); d = np.diff(P, axis=0) / np.diff(k)[:, None]; m[1:-1] = (d[:-1] * np.diff(k)[1:, None] + d[1:] * np.diff(k)[:-1, None]) / (np.diff(k)[1:] + np.diff(k)[:-1])[:, None]; m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(k, t, 'right') - 1, 0, len(P) - 2); h = (k[i + 1] - k[i])[:, None]; u = (t[:, None] - k[i][:, None]) / h
    Q = (2 * u ** 3 - 3 * u ** 2 + 1) * P[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i] + (-2 * u ** 3 + 3 * u ** 2) * P[i + 1] + (u ** 3 - u ** 2) * h * m[i + 1]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]); return np.stack([np.interp(np.linspace(0, s[-1], n), s, Q[:, j]) for j in range(P.shape[1])], 1)


def along(P):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])


class Set:
    """all the meshes, by room and material. A chart is a rectangle of the light picture, in metres"""
    def __init__(s):
        s.parts, s.charts = {}, []

    def _into(s, room, mat):
        return s.parts.setdefault((room, mat), {'v': [], 'f': [], 'uv': [], 'lit': [], 'col': [], 'smooth': [], 'n': 0})

    def chart(s, w, h, dense=1.0):
        s.charts.append([w, h, dense]); return len(s.charts) - 1

    def grid(s, mat, P, uv=None, room='Hall', flip=False, dense=1.0, smooth=True, tile=1.0, col=1.0):
        """P: rows x columns x 3. Seen from the side where the columns go right and the rows go up, unless flipped. tile: metres of one picture"""
        P = np.asarray(P, 'f8'); a, b = P.shape[:2]; U = np.linalg.norm(np.diff(P, axis=1), axis=2); V = np.linalg.norm(np.diff(P, axis=0), axis=2); su = np.concatenate([np.zeros((a, 1)), np.cumsum(U, 1)], 1); sv = np.concatenate([np.zeros((1, b)), np.cumsum(V, 0)], 0)
        w, h = max(su[:, -1].max(), .02), max(sv[-1].max(), .02); mu = su.mean(0); mv = sv.mean(1); lu = mu / max(mu[-1], 1e-6); lv = mv / max(mv[-1], 1e-6)
        if uv is None:
            uv = np.stack([np.broadcast_to(mu[None], (a, b)), np.broadcast_to(mv[:, None], (a, b))], 2) / np.asarray(tile)
        c = s.chart(w, h, dense); o = s._into(room, mat); at = o['n']; o['v'].append(P.reshape(-1, 3)); o['n'] += a * b
        col = np.broadcast_to(np.asarray(col, 'f8') if np.ndim(col) else np.full((a, b), col), (a, b)).reshape(-1)
        i, j = np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing='ij'); q = (i * b + j).ravel(); F = np.stack([q, q + 1, q + b + 1, q + b], 1)
        bad = np.linalg.norm(np.cross(P.reshape(-1, 3)[F[:, 2]] - P.reshape(-1, 3)[F[:, 0]], P.reshape(-1, 3)[F[:, 3]] - P.reshape(-1, 3)[F[:, 1]]), axis=1) < 1e-7; F = F[~bad]
        if flip:
            F = F[:, ::-1]
        L = np.stack([np.broadcast_to(lu[None], (a, b)), np.broadcast_to(lv[:, None], (a, b))], 2).reshape(-1, 2)
        o['f'] += [tuple(x) for x in F + at]; G = F.ravel(); o['uv'].append(np.asarray(uv, 'f8').reshape(-1, 2)[G]); o['lit'].append(np.concatenate([np.full((len(G), 1), c), L[G]], 1)); o['col'].append(col[G]); o['smooth'] += [smooth] * len(F); return c

    def flat(s, mat, pts, room='Hall', down=False, tile=1.0, dense=1.0, turn=0):
        """a level floor or ceiling with any outline (x, y, z)"""
        from mathutils import Vector
        from mathutils.geometry import tessellate_polygon
        P = np.asarray(pts, 'f8'); T = [t for t in tessellate_polygon([[Vector((p[0], p[1], 0)) for p in P]])]; lo, hi = P[:, :2].min(0), P[:, :2].max(0); c = s.chart(*(hi - lo), dense); o = s._into(room, mat); at = o['n']; o['v'].append(P); o['n'] += len(P)
        for t in T:
            a, b, d = (P[i] for i in t); up = np.cross(b - a, d - a)[2] > 0; t = tuple(t) if up != down else tuple(t)[::-1]
            o['f'].append(tuple(i + at for i in t)); q = P[list(t)]; uv = q[:, :2] / np.asarray(tile); uv = uv[:, ::-1] if turn else uv; o['uv'].append(uv); o['lit'].append(np.concatenate([np.full((3, 1), c), (q[:, :2] - lo) / (hi - lo)], 1)); o['col'].append(np.ones(3)); o['smooth'].append(False)

    def quad(s, mat, a, b, c, d, **k):
        """left bottom, right bottom, right top, left top, as you look at it"""
        n = k.pop('n', 1); m = k.pop('m', 1); a, b, c, d = (np.asarray(x, 'f8') for x in (a, b, c, d)); u = np.linspace(0, 1, n + 1)[None, :, None]; v = np.linspace(0, 1, m + 1)[:, None, None]
        if k.pop('whole', False):
            k['uv'] = np.stack(np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1)), 2)
        return s.grid(mat, (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v, smooth=k.pop('smooth', False), **k)

    def box(s, mat, lo, hi, sides='lrfbtd', **k):
        """l, r: -x and +x; f: to the audience; b: away; t: top; d: under"""
        x0, y0, z0 = lo; x1, y1, z1 = hi; Q = {'f': ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), 'b': ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)), 'l': ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
                                               'r': ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), 't': ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), 'd': ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0))}
        for x in sides:
            s.quad(mat, *Q[x], **k)

    def sweep(s, mat, path, prof, out, room='Hall', tile=1.0, dense=1.0, flip=False, uv=None, smooth=True, col=1.0):
        """a profile (out, up) drawn along a path. out: for each point of the path, which way 'out' is"""
        path = np.asarray(path, 'f8'); prof = np.asarray(prof, 'f8'); out = np.asarray(out, 'f8'); P = path[None] + out[None] * prof[:, None, :1] + np.array([0, 0, 1.0])[None, None] * prof[:, None, 1:2]
        if uv == 'strip':                                              # the picture once from edge to edge, going on along the path
            l = along(path) / tile; v = along(prof); uv = np.stack(np.broadcast_arrays(l[None], (v / v[-1])[:, None]), 2)
        return s.grid(mat, P, uv, room, flip, dense, smooth, tile, col)

    def tube(s, mat, path, r, n=6, room='Hall', **k):
        """a rail or a cable"""
        P = np.asarray(path, 'f8'); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9; up = np.where(np.abs(T[:, 2:]) > .9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]])); X = np.cross(T, up); X /= np.linalg.norm(X, axis=1)[:, None]; Y = np.cross(X, T)
        a = np.linspace(0, 2 * np.pi, n + 1)[:, None, None]; s.grid(mat, P[None] + r * (np.cos(a) * X[None] + np.sin(a) * Y[None]), room=room, **k)

    def part(s, mat, game, M, room='Gear', light=None, flip=False):
        """a piece of one of the games: {'co', 'tri', 'uv', 'n'}, put where the 4 x 4 matrix says. light: a chart spot for all of it, or none (it's lit by lamps)"""
        o = s._into(room, mat); V = np.c_[game['co'], np.ones(len(game['co']))] @ np.asarray(M, 'f8').T[:, :3]; at = o['n']; o['v'].append(V); o['n'] += len(V); F = game['tri'][:, ::-1] if flip else game['tri']; uv = game['uv'][:, ::-1] if flip else game['uv']
        o['f'] += [tuple(x) for x in F + at]; o['uv'].append(uv.reshape(-1, 2)); l = np.zeros((len(F) * 3, 3)); l[:] = light if light is not None else (-1, 0, 0); o['lit'].append(l); o['col'].append(np.ones(len(F) * 3)); o['smooth'] += [True] * len(F)
        if game.get('n') is not None:
            honest(game); N = game['n'][:, ::-1] if flip else game['n']; R = np.asarray(M, 'f8')[:3, :3]; n = N.reshape(-1, 3) @ np.linalg.inv(R); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9; o.setdefault('n_', []).append((sum(len(x) for x in o['uv']) - len(n), n))


def honest(g):
    """a few props come out with normals that have nothing to do with their faces (the AC30): those are worked out again, hard at edges over 40 degrees"""
    if g.get('ok'):
        return
    g['ok'] = True; c = g['co'][g['tri']].astype('f8'); n = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]); f = n / (np.linalg.norm(n, axis=1)[:, None] + 1e-12)
    if (f * g['n'].mean(1)).sum(1).mean() > .5:
        return
    _, ix = np.unique(np.round(c.reshape(-1, 3), 3), axis=0, return_inverse=True); ix = ix.ravel(); order = np.argsort(ix); cut = np.split(order, np.where(np.diff(ix[order]))[0] + 1); out = np.zeros((len(ix), 3))
    for k in cut:
        t = k // 3; like = f[t] @ f[t].T > .766; x = like @ n[t]; out[k] = x / (np.linalg.norm(x, axis=1)[:, None] + 1e-12)
    g['n'] = out.reshape(-1, 3, 3).astype('f')


def place(at, turn=0, size=INCH):
    """turn: degrees round the upright, 0 as the game has it"""
    a = math.radians(turn); M = np.eye(4); M[:3, :3] = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]) * size; M[:3, 3] = at; return M


# ---------------------------------------------------------------- the room
ARCH = [(0, 1), (.25, .992), (.5, .955), (.63, .9), (.74, .815), (.84, .715), (.93, .61), (1, .53)]      # the opening, like a wide bell: how far out, how high
TOP, WIDE, ARCH_Y = 8.0, 13.2, .7


def arch(n=65, grow=0.0):
    a = np.array(ARCH); R = np.c_[a[:, 0] * (WIDE + grow), a[:, 1] * (TOP + grow)]; P = np.concatenate([R[::-1] * [-1, 1], R[1:]]); P = curve(P, n); u = np.abs(P[:, 0]) / WIDE; return np.c_[P[:, 0], ARCH_Y - 1.2 * u ** 3, P[:, 1]]


def rim(n=65):
    """the back edge of the gold ceiling: flat across the middle, then down the side walls to the foot of the opening"""
    foot = arch(3)[-1]; R = np.array([(0, -13.6, 11.0), (4, -13.4, 10.85), (7.6, -12.9, 10.3), (10.6, -11.9, 9.1), (12.7, -10.1, 7.7), (13.3, -7.4, 6.6), (13.3, -4.2, 5.5), foot]); P = np.concatenate([R[::-1] * [-1, 1, 1], R[1:]]); return curve(P, n)


NOSE = np.array([(14.0, -10.4, 7.35), (13.55, -7.6, 6.25), (13.15, -4.4, 5.1), (12.8, -2.2, 4.15), (12.2, -.5, 3.35), (11.75, .5, 2.5), (11.6, .75, 1.7), (11.75, .45, .95), (12.2, -.5, .25), (12.8, -1.9, -.1), (13.3, -3.6, -.25)])
STAIRS = 20; DEEP, RISE = .86, .25; CIRCLE, C0 = 3.2, -25.9             # the circle: rows, depth and height of a step, its front floor, where the first row starts
STALL = lambda y: np.interp(y, [REAR, -25.2, -23.8, -3.5, 3], [.78, -.28, -.36, -1.25, -1.25])


def edge(x):
    """the front of the stage"""
    x = np.abs(x); return -1.45 + .0165 * x * x


def front(n=49):
    """the front of the circle, from the last box on the left to the one on the right"""
    return curve([(-9.0, -23.0, CIRCLE), (-6.5, -24.35, CIRCLE), (-3, -25.05, CIRCLE), (0, -25.2, CIRCLE), (3, -25.05, CIRCLE), (6.5, -24.35, CIRCLE), (9.0, -23.0, CIRCLE)], n)


BOXES = [(11.3, -10.9, -14.6, 1.7), (10.7, -14.0, -17.9, 2.2), (9.95, -17.2, -21.0, 2.7), (9.15, -20.2, -25.9, CIRCLE)]      # side boxes: how far in, front, back, floor


def outline(xi, yf, yb, r=1.5, n=9):
    """a side box seen from above, on the right: from the wall along its front, round the corner, back along its side"""
    a = np.linspace(-np.pi / 2, -np.pi, n); c = np.array([xi + r, yf - r]); arc = np.c_[c[0] + r * np.sin(a + np.pi / 2 + np.pi / 2) * 0 + 0 * a, 0 * a]
    arc = np.c_[c[0] - r * np.sin(np.linspace(0, np.pi / 2, n)), c[1] + r * np.cos(np.linspace(0, np.pi / 2, n))]; return np.concatenate([[(HALF, yf)], [(xi + r + (HALF - xi - r) / 2, yf)], arc, [(xi, (yf - r + yb) / 2)], [(xi, yb)]])


def outward(path, side=1):
    """level, square to a path, to its left (1) or right (-1)"""
    T = np.gradient(np.asarray(path, 'f8'), axis=0)[:, :2]; T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9; return np.c_[-T[:, 1], T[:, 0], 0 * T[:, 0]] * side


FACE_IN = [(-.34, 0), (-.34, .84)]
RIM = [(-.36, .84), (-.38, .93), (-.2, 1.0), (0, 1.0), (.12, .94), (.14, .85), (.1, .79), (.03, .78)]
GOLD = [(.03, .78), (.03, .24)]
ROLL = [(.03, .24), (.13, .2), (.17, .1), (.14, 0), (.03, -.06)]
UNDER = [(.03, -.06), (-.14, -.2), (-.5, -.34), (-.9, -.42)]


def parapet(s, path, out, room, open_=None):
    """what goes round the circle and the boxes: a padded burgundy rim, a band of gold relief, a roll, and plaster curving away underneath"""
    s.sweep('wall_cream', path, UNDER, out, room, 1.6, 1, flip=True)
    if open_ is not None:                                              # a way through, next to the wall: only the underside goes on there
        path, out = path[open_], out[open_]
    s.sweep('wall_cream', path, FACE_IN, out, room, 1.6, .7, flip=True); s.sweep('burgundy', path, RIM, out, room, 1.2, 1.2, flip=True); s.sweep('gold_relief', path, GOLD, out, room, 1.08, 1.5, flip=True, uv='strip')
    s.sweep('burgundy', path, ROLL, out, room, 1.2, 1.2, flip=True)


def hall(s, T):
    # ---- the gold ceiling, from the opening to its back edge
    A, B = arch(97), rim(97); k = np.linspace(0, 1, 19); mid = (A + B) / 2; u = np.abs(A[:, 0]) / WIDE
    P = A[None] * (1 - k)[:, None, None] + B[None] * k[:, None, None]; lift = (np.sin(k * np.pi) * .9)[:, None] * (1 - u ** 2)[None]; P[..., 2] += lift * .55; P[..., 0] *= 1 + .03 * (np.sin(k * np.pi)[:, None] * u[None])
    P[..., 0] = np.clip(P[..., 0], -HALF, HALF); l = along(mid); L = np.linalg.norm(B - A, axis=1); uv = np.stack(np.broadcast_arrays(l[None] / 1.5, (k[:, None] * L[None]) / 1.5), 2); s.grid('ceiling_swirl', P, uv, flip=False, dense=1)
    # ---- round the opening: gold line, a dark step, burgundy
    def trim(mat, a, b, y0, y1, n=3, dense=1.0):
        X, Y = arch(97, a), arch(97, b); X[:, 1] = X[:, 1] + y0; Y[:, 1] = Y[:, 1] + y1; g = np.linspace(0, 1, n)[:, None, None]; s.grid(mat, X[None] * (1 - g) + Y[None] * g, dense=dense, tile=1.2)
    trim('burgundy', -.62, -.3, .55, .05); trim('gold_line', -.3, -.24, .05, -.06, 2); trim('gold_line', -.24, -.14, -.06, -.06, 2); trim('gold_line', -.14, -.1, -.06, .03, 2); trim('burgundy', -.1, 0, .03, 0)
    trim('black', -.62, -1.0, .55, 1.0)
    # ---- the back edge: an amber glow in a slot, a burgundy lip under it with a gold line, then whatever's needed up to the dark ceiling
    N = outward(B, -1); N = np.where((N[:, 1:2] > 0), -N, N); w = np.clip((11.6 - np.abs(B[:, 0])) / 1.2, 0, 1)
    wall = np.clip((np.abs(B[:, 0]) - 12.4) / .8, 0, 1)[:, None]; N = N * (1 - wall) - np.sign(B[:, :1]) * np.array([[1.0, 0, 0]]) * wall; N /= np.linalg.norm(N, axis=1)[:, None]
    def lip(mat, prof, ix, flip=False, **q):
        s.sweep(mat, B[ix], prof, N[ix], flip=flip, **q)
    mid_ = np.where(w > 0)[0]; al = slice(None); lip('black', [(0, 0), (.1, .25), (.5, .28)], al, True); lip('cove_glow', [(.5, .28), (.55, -.3), (.42, -.78)], slice(mid_[0], mid_[-1] + 1), True, uv='strip'); sides = [slice(0, mid_[0] + 1), slice(mid_[-1], len(B))]
    for x in sides:
        lip('burgundy', [(.5, .28), (.55, -.3), (.42, -.78)], x, True)
    lip('burgundy', [(.42, -.78), (.2, -.74), (.04, -.78)], al, True); lip('gold_line', [(.04, -.78), (0, -.83), (.02, -.89)], al, True); lip('burgundy', [(.02, -.89), (-.02, -1.05), (.06, -1.24), (.3, -1.36), (.62, -1.38)], al, True)
    lo = B + N * .62 + [0, 0, -1.38]; hi = np.c_[lo[:, :2], np.maximum(lo[:, 2], CEIL(B[:, 1]))]; by = np.c_[np.sign(B[:, 0]) * HALF, B[:, 1], lo[:, 2] + .02]; up = np.stack([lo, hi * (1 - wall) + by * wall]); s.grid('ceiling_dark', up, tile=2)
    # ---- the dark ceiling behind, with four troughs of amber light, each a bit narrower
    y = [B[:, 1].min() - .3]; X = np.linspace(-HALF, HALF, 15)
    for i, (at, half) in enumerate(((-17.4, 4.9), (-22.2, 4.4), (-27.0, 4.0), (-31.8, 3.7), (-36.6, 3.4))):
        z = CEIL(at); d = .62; f, b = at, at - 1.9
        s.quad('cove_glow', (half, f, z - d), (-half, f, z - d), (-half, f - .12, z), (half, f - .12, z), whole=True, n=6) if False else None
        s.quad('cove_glow', (-half, f, z - d), (half, f, z - d), (half, f, z), (-half, f, z), whole=True, flip=True, n=6); s.quad('ceiling_dark', (-half, b, CEIL(b)), (half, b, CEIL(b)), (half, f, z - d), (-half, f, z - d), flip=False, tile=2); s.quad('gold_line', (-half, f + .05, z - d - .05), (half, f + .05, z - d - .05), (half, f + .05, z - d + .08), (-half, f + .05, z - d + .08), flip=True)
        for q in SIDES:
            s.quad('burgundy', (q * half, f, z), (q * half, f, z - d), (q * half, b, CEIL(b)), (q * half, b, CEIL(b) + .01), flip=q < 0)
    Z = B + N * .62; Z = Z[Z[:, 1] > -13]; 
    for q in SIDES:
        z = Z[Z[:, 0] * q > 0]; z = z[np.argsort(z[:, 0])]; s.grid('ceiling_dark', np.stack([np.stack([z[:, 0], 0 * z[:, 0] - 13.02, 0 * z[:, 0] + CEIL(-13)], 1), np.stack([z[:, 0], z[:, 1], 0 * z[:, 0] + CEIL(-13)], 1)]), tile=2, flip=True)
    yy = np.linspace(-13.0, REAR, 20); G = np.stack([np.stack([X, 0 * X + q, 0 * X + CEIL(q)], 1) for q in yy]); s.grid('ceiling_dark', G, tile=2, flip=False, smooth=True)
    # ---- side walls
    for q in SIDES:
        ys = np.concatenate([np.linspace(1.6, -13, 20), np.linspace(-14.5, REAR, 16)]); top = np.maximum(CEIL(ys), 9.7); low = STALL(ys) - .05; mid = rail(ys) - .1
        for mat, a, b, n in (('wall_green', low, mid, 7), ('wall_maroon', mid, top, 6)):       # smooth plaster, dark green up to the rail and maroon over it
            s.grid(mat, np.stack([np.stack([0 * ys + q * HALF, ys, a + (b - a) * x], 1) for x in np.linspace(0, 1, n)]), flip=q > 0, smooth=False, tile=2.6)
        # the band and its rounded nose beside the stage
        R = NOSE * [q, 1, 1]; C = curve(R, 46); Tn = np.gradient(C, axis=0); Tn /= np.linalg.norm(Tn, axis=1)[:, None]; inn = np.array([-q, 0, 0.0]); sq = np.cross(Tn, inn) * q; sq /= np.linalg.norm(sq, axis=1)[:, None]      # sq: away from the middle of the panel
        def band(mat, prof, **w_):
            s.grid(mat, np.stack([C + inn * a + sq * b for a, b in prof]), flip=q > 0, tile=1.2, dense=1.3, **w_)
        band('burgundy', [(.02, -.36), (.2, -.33), (.34, -.22), (.38, -.06)]); band('gold_line', [(.38, -.06), (.43, -.02), (.43, .06), (.38, .1)]); band('burgundy', [(.38, .1), (.36, .24), (.24, .36), (-.1, .4), (-1.9, .42)])
        # what it frames
        hi, lo = C[:24][::-1], C[23:]; t = np.linspace(0, 1, 15); H = np.stack([np.interp(t, np.linspace(0, 1, len(hi)), hi[:, j]) for j in range(3)], 1); W = np.stack([np.interp(t, np.linspace(0, 1, len(lo)), lo[:, j]) for j in range(3)], 1); g = np.linspace(0, 1, 7)[:, None, None]; P = W[None] * (1 - g) + H[None] * g; s.grid('wall_cream', P, flip=q < 0, tile=1.6)
        # a strip of burgundy along the wall, climbing with the circle's rows, and the wall lights
        ys = np.array(RAIL[0]); zs = np.array(RAIL[1])
        s.grid('burgundy', np.stack([np.stack([0 * ys + q * (HALF - .035), ys, zs + d], 1) for d in (-.34, .0)]), flip=q > 0, tile=1.2); s.grid('gold_line', np.stack([np.stack([0 * ys + q * (HALF - .05), ys, zs + d], 1) for d in (.0, .05)]), flip=q > 0)
        for y_, z_ in ((-9.4, 4.75), (-13.4, 5.7), (-17.8, 6.2), (-22.4, 6.8), (-27.5, 7.5), (-33, 8.9), (-38, 9.9)):
            lamp(s, (q * (HALF - .03), y_, z_), q)
        # ways out: the game's doors under a fretted screen, and the sign
        for y_ in (-7.2, -21.8, -38.5):
            door(s, q, y_, float(STALL(y_)))
        door(s, q, -26.6, CIRCLE, 0)
    # ---- the back wall
    X = np.linspace(-HALF, HALF, 9); lo = STALL(REAR) - .05; P = np.stack([np.stack([X, 0 * X + REAR, 0 * X + z], 1) for z in np.linspace(lo, CEIL(REAR), 7)]); s.grid('wall_green', P, flip=True, smooth=False, tile=2.6)
    s.box('burgundy', (-5.4, REAR, 9.35), (5.4, REAR + .5, 10.25), 'bltrd', tile=1.2); s.box('gold_line', (-5.44, REAR, 9.3), (5.44, REAR + .54, 9.35), 'bltrd')
    for i in range(6):
        x = -3.6 + 1.44 * i; s.quad('port_glow', (x + .3, REAR + .51, 9.6), (x - .3, REAR + .51, 9.6), (x - .3, REAR + .51, 10.0), (x + .3, REAR + .51, 10.0), whole=True, room='Lamps')
    # ---- the floor: carpet that drops to the stage, and bare boards right in front of it
    ys = np.linspace(-3.5, REAR, 26); X = np.linspace(-HALF, HALF, 15); s.grid('carpet', np.stack([np.stack([X, 0 * X + y, 0 * X + STALL(y)], 1) for y in ys[::-1]]), np.stack([np.stack([X / 1.3, 0 * X + y / 1.3], 1) for y in ys[::-1]]), smooth=True)
    Y = np.array([edge(x) - .45 for x in X]); s.grid('carpet', np.stack([np.stack([X, 0 * X - 3.5, 0 * X + STALL(-3.5)], 1), np.stack([X, np.maximum(Y, -3), 0 * X + STALL(-2)], 1), np.stack([X, 0 * X + 1.4, 0 * X + STALL(0)], 1)]), np.stack([np.stack([X / 1.3, 0 * X + y / 1.3], 1) for y in (-3.5, -2, 1.4)]))


RAIL = (-4, -10.5, -14, -17.5, -21, -25.6, -31, -37, REAR), (3.2, 3.85, 4.3, 4.8, 5.3, 5.7, 7.2, 8.85, 10.4)          # the strip along the side walls


def rail(y):
    return np.interp(-np.asarray(y), -np.array(RAIL[0]), RAIL[1])


def CEIL(y):
    return np.interp(y, [REAR, -13], [10.75, 9.65])


def lamp(s, at, q):
    """the oval lights on the walls"""
    x, y, z = at; a = np.linspace(0, 2 * np.pi, 17); w, h = .42, .15
    ring = lambda r, d: np.stack([0 * a + x - q * d, y + q * np.cos(a) * (w + r), z + np.sin(a) * (h + r)], 1); s.grid('gold_line', np.stack([ring(.07, 0), ring(.07, .07), ring(.0, .07), ring(-.01, .03)]), dense=1.5)
    s.grid('wall_glow', np.stack([ring(-.01, .03), ring(-.149, .05)]), np.stack([np.stack([.5 + .5 * np.cos(a), .5 + .5 * np.sin(a)], 1), np.full((17, 2), .5)]), room='Lamps')


def door(s, q, y, z, fret=1):
    x = q * (HALF - .06); W, H = 1.9, 2.15; A = lambda d, a, b: (x - q * d, y + q * a, z + b)
    for a in (-1, 1):
        s.quad('door', A(0, 0 if a > 0 else -W / 2, 0), A(0, W / 2 if a > 0 else 0, 0), A(0, W / 2 if a > 0 else 0, H), A(0, 0 if a > 0 else -W / 2, H), whole=True, dense=1.5)
    for lo, hi, b, t in ((-W / 2 - .14, -W / 2, 0, H + .14), (W / 2, W / 2 + .14, 0, H + .14), (-W / 2, W / 2, H, H + .14)):
        ys = sorted((y + q * lo, y + q * hi)); xs = sorted((x + q * .05, x - q * .07)); s.box('burgundy', (xs[0], ys[0], z + b), (xs[1], ys[1], z + t), 'fb' + ('l' if q > 0 else 'r') + 't', tile=1.2)
    s.quad('exit_sign', A(.05, -.17, H + .2), A(.05, .17, H + .2), A(.05, .17, H + .54), A(.05, -.17, H + .54), whole=True, room='Lamps')
    if fret:
        for i in range(4):
            a = -1.5 + i * .75; s.quad('fretwork', A(.03, a, H + .62), A(.03, a + .75, H + .62), A(.03, a + .75, H + 1.37), A(.03, a, H + 1.37), whole=True)


# ---------------------------------------------------------------- the circle and its boxes
def circle(s, T):
    R = 'Circle'; F = front(); parapet(s, F, outward(F, 1), R)
    X = np.linspace(-9.0, 9.0, 49); out = [tuple(p) for p in F] + [(HALF, F[-1, 1], CIRCLE), (HALF, C0, CIRCLE), (-HALF, C0, CIRCLE), (-HALF, F[0, 1], CIRCLE)]; s.flat('carpet', out, R, tile=1.3)
    for q in SIDES:
        for xi, yf, yb, z in BOXES:
            o = outline(xi, yf, yb); P = np.c_[o[:, 0] * q, o[:, 1], 0 * o[:, 0] + z]; N = outward(P, 1)
            N = np.where(((P[:, :2] - [q * HALF, yb]) * N[:, :2]).sum(1)[:, None] < 0, -N, N); N[0] = N[1] = (0, 1, 0); N[-1] = N[-2] = (-q, 0, 0)
            way = HALF - .98; E, EN = P, N; keep = None
            if z == CIRCLE:                                            # the last one is open to the circle
                E = np.concatenate([P[:-2], [[q * xi, -23.0, z]]]); EN = N[:-1]
            if z > BOXES[0][3]:                                        # each but the first: a gap to the box below, a step, and a post where the rim ends
                E = np.concatenate([E[:1], [[q * way, yf, z]], E[np.abs(E[:, 0]) < way - .05]]); EN = np.concatenate([N[:1], N[:1], EN[len(EN) - len(E) + 2:]]); keep = slice(1, None) if q < 0 else slice(None, -1)
                xs = sorted((q * (way - .06), q * (way + .05))); s.box('burgundy', (xs[0], yf - .4, z - .06), (xs[1], yf + .19, z + 1.03), 'lrfbt', room=R, tile=1.2)
                xs = sorted((q * (way + .05), q * HALF)); s.box('carpet', (xs[0], yf - .05, z - .5), (xs[1], yf + .02, z + .002), 'ft', room=R, tile=1.3); s.box('carpet', (xs[0], yf + .02, z - .5), (xs[1], yf + .32, z - .25), 'ft' + ('l' if q > 0 else 'r'), room=R, tile=1.3)
            (parapet if q < 0 else _mirror)(s, E, EN, R, keep); fl = [tuple(p) for p in P] + [(q * HALF, yb, z)]; s.flat('carpet', fl, R, tile=1.3); s.flat('wall_cream', [(a + n[0] * -.88, b + n[1] * -.88, c - .42) for (a, b, c), n in zip(P[1:], N[1:])] + [(q * HALF, yb, z - .42), (q * HALF, yf - .88, z - .42)], R, True, 1.6)
            if z < CIRCLE:                                             # the step up to the next one
                up = BOXES[[b[3] for b in BOXES].index(z) + 1]; s.quad('carpet', (q * HALF, up[1] + .0, z), (q * up[0], up[1], z), (q * up[0], up[1], up[3]), (q * HALF, up[1], up[3]), room=R, flip=q > 0) if False else None
    # steps with the seats on them
    prof = []; y, z = C0, CIRCLE
    for i in range(STAIRS):
        prof += [(y, z), (y, z + RISE)] if i else [(y, z)]; z += RISE if i else 0; y -= DEEP; prof.append((y, z))
    prof.append((REAR, z)); X = np.linspace(-HALF, HALF, 13)
    for i in range(0, len(prof) - 1):
        (a, b), (c, d) = prof[i], prof[i + 1]
        if abs(a - c) + abs(b - d) > 1e-4:
            s.grid('carpet', np.stack([np.stack([X, 0 * X + c, 0 * X + d], 1), np.stack([X, 0 * X + a, 0 * X + b], 1)]), np.stack([np.stack([X / 1.3, 0 * X - (c + d) / 1.3], 1), np.stack([X / 1.3, 0 * X - (a + b) / 1.3], 1)]), R, smooth=False, flip=b != d and False)
    # its underside
    F2 = F.copy(); F2[:, 1] -= .88; P = np.stack([np.stack([np.linspace(-HALF, HALF, 49), 0 * F[:, 0] + REAR, 0 * F[:, 0] + 3.5], 1), np.stack([np.linspace(-HALF, HALF, 49), 0 * F[:, 0] - 32, 0 * F[:, 0] + 3.08], 1), np.stack([F2[:, 0] * HALF / 9, np.minimum(F2[:, 1], -23.9), 0 * F[:, 0] + CIRCLE - .42], 1)]); s.grid('wall_cream', P, room=R, tile=1.6, flip=True)
    for y_ in (-28, -33.5, -39):
        for x in (-9, -3, 3, 9):
            down(s, (x, y_, float(np.interp(y_, [REAR, -32, -26], [3.5, 3.08, 2.78])) - .02))
    for x in np.arange(-10.5, 11, 4.2):
        for y_ in (-15.6, -20.4, -25.2, -30, -34.8, -40):
            if abs(x) > 5.2:
                down(s, (x, y_, CEIL(y_) - .02))
    # brass rail on the rim
    s.tube('brass', F + outward(F, 1) * -.1 + [0, 0, 1.12], .022, 6, R)
    for p in (F + outward(F, 1) * -.1)[2::4]:
        s.tube('brass', np.stack([p + [0, 0, .98], p + [0, 0, 1.12]]), .014, 5, R)


def _mirror(s, P, N, room, open_=None):
    parapet(s, P[::-1], N[::-1], room, open_)


def down(s, at, r=.11):
    a = np.linspace(0, 2 * np.pi, 13); ring = lambda q, d: np.stack([at[0] + np.cos(a) * q, at[1] - np.sin(a) * q, 0 * a + at[2] - d], 1); s.grid('gold_line', np.stack([ring(r + .05, 0), ring(r, .03)])); s.grid('wall_glow', np.stack([ring(r, .03), ring(.004, .02)]), np.stack([np.stack([.5 + .5 * np.cos(a), .5 + .5 * np.sin(a)], 1), np.full((13, 2), .5)]), room='Lamps')


def seat_plan():
    """from the theatre's own plan: rows across, 47 seats (1-15, 16-32, 33-47) and two aisles. [(x, y, z, bank)], everyone faces the stage"""
    P, gap = .512, .98; xs = np.array([(i - 23) * P + (gap if i > 31 else 0 if i > 14 else -gap) * (1 if i > 31 or i < 15 else 0) for i in range(47)]); xs = np.array([(i - 23) * P + (gap if i >= 32 else -gap if i < 15 else 0) for i in range(47)]); out = []
    for r in range(22):                                                # stalls A to V: the front corners are cut off
        y = -4.9 - r * .865; cut = max(0, 6 - r)
        out += [(x, y, float(STALL(y)), 0) for i, x in enumerate(xs) if cut <= i < 47 - cut]
    for r in range(20):                                                # W to PP, with the ways out at the sides
        y = -25.9 - r * .845; out += [(x, y, float(STALL(y)), 1) for i, x in enumerate(xs) if not ((i < 4 or i > 42) and r in (0, 1, 14, 15))]
    for r in range(STAIRS):
        y = C0 - r * DEEP - .48; out += [(x, y, CIRCLE + r * RISE, 2) for i, x in enumerate(xs) if not ((i < 4 or i > 42) and r < 2)]
    for b, (xi, yf, yb, z) in enumerate(BOXES):
        for k in range(3 if b == 3 else 2):
            y = yf - 1.15 - k * .95
            for j in range(6):                                         # a way along the wall stays free
                x = HALF - 1.24 - j * P
                if x > xi + (1.05 if k == 0 else .62):
                    out += [(q * x, y, z, 2) for q in SIDES]
    return out


def seat_shape():
    """one seat, facing +y: [(points, uv box, shade at the bottom)], a back with a round top, the cushion, two arms"""
    W = .245; t = np.linspace(-1, 1, 6); arch_ = lambda z: [(W * a, z - .07 * a ** 4) for a in t]; out = []
    lean = lambda z: -.16 - (z - .42) * .2
    F = np.array([[(x, lean(b), b) for x, b in [(W * a, .4) for a in t]], [(x, lean(z), z) for x, z in arch_(.94)]]); K = F.copy(); K[:, :, 1] -= .07; K[0, :, 2] = .3
    out.append((F, (0, 0, .5, 1), (.45, 1), False)); out.append((K[:, ::-1], (.5, 0, 1, 1), (.35, .9), False)); out.append((np.stack([F[1], K[1]]), (0, .9, .5, 1), (1, 1), False))
    C = np.array([[(-W, .26, .415), (W, .26, .415)], [(-W, -.16, .40), (W, -.16, .40)]]); out.append((C, (0, .5, .5, 1), (.95, .5), False)); out.append((np.array([[(-W, .25, .32), (W, .25, .32)], [(-W, .26, .415), (W, .26, .415)]]), (0, 0, .5, .2), (.4, .8), False))
    return out


def seats(s, plan):
    shape = seat_shape(); names = ('Stalls front', 'Stalls rear', 'Circle seats'); soft = {}
    ys = np.linspace(-3.9, -24.2, 20); X = np.linspace(-HALF + .1, HALF - .1, 20)      # what light a seat gets: a sheet over each bank, baked but never drawn
    soft[0] = s.grid('_sheet', np.stack([np.stack([X, 0 * X + y, STALL(y) + 0 * X + .95], 1) for y in ys[::-1]]), room='_bake'); ys1 = np.linspace(-25.4, REAR + .15, 18); soft[1] = s.grid('_sheet', np.stack([np.stack([X, 0 * X + y, STALL(y) + 0 * X + .95], 1) for y in ys1[::-1]]), room='_bake')
    Cz = lambda y: np.interp(y, [C0 - STAIRS * DEEP, C0, -20.2, -17.2, -14, -10.9], [CIRCLE + RISE * 19.5, CIRCLE, CIRCLE, 2.7, 2.2, 1.7]) + 1.0; ys2 = np.linspace(-11.1, REAR + .15, 34); soft[2] = s.grid('_sheet', np.stack([np.stack([X, 0 * X + y, 0 * X + Cz(y)], 1) for y in ys2[::-1]]), room='_bake')
    for c in s.parts[('_bake', '_sheet')]['v']:
        c[:, 1] = near(c[:, 1])
    span = {0: (-24.2, -3.9), 1: (REAR + .15, -25.4), 2: (REAR + .15, -11.1)}; where = []
    for x, y, z, b in plan:
        lo, hi = (float(near(q)) for q in span[b]); where.append((soft[b], float(np.clip((x + HALF - .1) / (2 * HALF - .2), .01, .99)), float(np.clip((y - lo) / (hi - lo), .01, .99))))
    r = np.random.default_rng(5)
    for b in range(3):
        o = s._into(names[b], 'seat_velvet'); pick = [i for i, p in enumerate(plan) if p[3] == b]; V, F, UV, LI, CO = [], [], [], [], []; n = 0
        at = np.array([plan[i][:3] for i in pick]); li = np.array([where[i] for i in pick]); tone = .88 + .24 * r.random(len(pick))
        for P, (u0, v0, u1, v1), (c0, c1), flip in shape:
            a, k = P.shape[:2]; i, j = np.meshgrid(np.arange(a - 1), np.arange(k - 1), indexing='ij'); q = (i * k + j).ravel(); f = np.stack([q, q + 1, q + k + 1, q + k], 1); f = f[:, ::-1] if not flip else f; m = len(pick); pv = P.reshape(-1, 3)
            su = np.linspace(u0, u1, k); sv = np.linspace(v0, v1, a); uv = np.stack(np.broadcast_arrays(su[None], sv[:, None]), 2).reshape(-1, 2); cc = np.repeat(np.linspace(c0, c1, a), k)
            V.append((at[:, None] + pv[None]).reshape(-1, 3)); F.append((f[None] + np.arange(m)[:, None, None] * len(pv)).reshape(-1, 4) + n); n += m * len(pv); g = f.ravel(); UV.append(np.tile(uv[g], (m, 1))); LI.append(np.repeat(li, len(g), 0)); CO.append((tone[:, None] * cc[g][None]).ravel())
        o['v'] = [np.concatenate(V)]; F = np.concatenate(F); o['f'] = [tuple(x) for x in F]; o['uv'] = [np.concatenate(UV)]; o['lit'] = [np.concatenate(LI)]; o['col'] = [np.clip(np.concatenate(CO), 0, 1)]; o['smooth'] = [True] * len(F); o['n'] = n
    return where


# ---------------------------------------------------------------- the stage
DRAPE = [(0, 6.1), (2.2, 6.1), (3.0, 6.0), (4.5, 5.6), (5.05, 4.9), (5.9, 4.1), (6.9, 3.5), (8.4, 2.7)]      # where the coloured curtains hang, on the right (from the film)


def pleats(s, mat, path, z0, z1, wave=.3, deep=.09, room='Curtains', tile=1.5, seed=1, dense=2.4, foot=None, flip=True, n=3, over=0.0):
    """a curtain along a line on the floor"""
    L = along(np.asarray(path))[-1]; C = curve(path, max(8, int(L / wave * 7))) if len(path) > 2 else np.linspace(path[0], path[1], max(8, int(L / wave * 7))); l = along(C); r = np.random.default_rng(seed); ph = np.interp(l, np.linspace(0, L, 9), r.random(9) * 2.2); N = outward(np.c_[C, 0 * l], 1)[:, :2]
    row = []; zs = np.linspace(z0, z1, n)
    for z in zs:
        t = (z - z0) / (z1 - z0); d = deep * (1.15 - .35 * t) * np.sin(l / wave * 2 * np.pi + ph * (1 + .25 * (1 - t))) + over; row.append(np.c_[C + N * d[:, None], 0 * l + (z if t > 0 or foot is None else foot(l / L))])
    uv = np.stack([np.stack([l / tile, 0 * l + (z - z0) / 5.0], 1) for z in zs]); return s.grid(mat, np.stack(row), uv, room, flip, dense)


def swag(s, mat, a, b, drop, room='Curtains', fine=(20, 24), deep=.075, thick=.25, lean=0.0, way=(0, -1), dense=2.4):
    """cloth hung between two points. Its folds are the picture's own (unity_abc_art.swag_form). fine: columns and rows of the mesh"""
    kind = 'cream' if mat == 'drape_cream' else 'red'; H = art.swag_form(kind); n = len(H); a, b = np.asarray(a, 'f8'), np.asarray(b, 'f8'); u = np.sin(np.linspace(-1, 1, fine[0] + 1) * np.pi / 2) * .5 + np.linspace(-1, 1, fine[0] + 1) * .5; v = np.linspace(0, 1, fine[1] + 1); way = np.array([way[0], way[1], 0.0]); P = []; g = art.blur(H, n / fine[1] * .3)
    for q in v:
        dip = (.05 + .95 * q ** 1.1) * drop * art.swag_dip(u + lean * (1 - u * u), kind); pinch = 1 - .1 * q; c = (a + b) / 2; base = c + (b - a)[None] / 2 * (u * pinch)[:, None]; h = g[min(n - 1, int(q * n)), np.clip(((u + 1) / 2 * n).astype(int), 0, n - 1)]; out = thick * np.sin(q * np.pi * .9) * (1 - u ** 4) + deep * h * (.35 + .65 * (1 - u ** 4))
        P.append(base + np.array([0, 0, -1.0]) * dip[:, None] + way[None] * out[:, None])
    uv = np.stack(np.broadcast_arrays((u / 2 + .5)[None], (1 - v)[:, None]), 2); uv[..., 0] = np.clip(uv[..., 0], .004, .996); uv[..., 1] = np.clip(uv[..., 1], .004, .996); s.grid(mat, np.stack(P)[::-1], uv[::-1], room, True, dense)


def ruched(s, mat, path, z0, z1, deep=.13, tile=1.4, dense=2.4, room='Curtains'):
    """the festoon curtain: gathered on cords, and the cloth between them really bulges"""
    H = art.blur(art.festoon_form(), 9); n = len(H); L = along(np.asarray(path))[-1]; C = curve(path, int(L / tile * 20) + 1); l = along(C); N = outward(np.c_[C, 0 * l], 1)[:, :2]; zs = np.linspace(z0, z1, int((z1 - z0) / tile * 24)); P = []
    for z in zs:
        h = H[int((1 - z / tile % 1) * n) % n, (l / tile * n).astype(int) % n]; P.append(np.c_[C + N * (deep * h)[:, None], 0 * l + z])
    return s.grid(mat, np.stack(P), np.stack([np.stack([l / tile, 0 * l + z / tile], 1) for z in zs]), room, True, dense)


FOOT = ('foot_red', 'foot_white', 'foot_blue')


def stage(s, T):
    R = 'Stage'; X = np.linspace(-11.2, 11.2, 45); Y = edge(X)
    k = np.linspace(0, 1, 13)[:, None]; back = 9.0; P = np.stack([np.stack([X, Y * (1 - t) + back * t, 0 * X], 1) for t in np.linspace(0, 1, 15)]); floor = s.grid('stage_boards', P, np.stack([P[..., 0] / 2.6, P[..., 1] / 2.6], 2), R, dense=2.6)
    # its front: a dark lip, the trough with the footlights, black boards down to the floor
    C = np.stack([X, Y, 0 * X], 1); N = outward(C, -1); s.sweep('stage_edge', C, [(0, 0), (.05, -.01), (.06, -.05), (.06, -.15)], N, R, dense=2, flip=True); s.sweep('black', C, [(.06, -.15), (.36, -.15), (.38, .065), (.205, .09), (.2, .115), (.43, .095), (.48, -.02), (.5, -.14)], N, R, dense=2, flip=True); s.sweep('stage_front', C, [(.5, -.14), (.47, -.3), (.47, -1.32)], N, R, 1.3, flip=True, uv='strip')
    for q in SIDES:                                                    # and from its ends to the walls
        a = (q * 11.1, float(edge(11.2)) - .3); b = (q * HALF, .9); s.quad('stage_front', (*(a if q > 0 else b), -1.32), (*(b if q > 0 else a), -1.32), (*(b if q > 0 else a), .0), (*(a if q > 0 else b), .0), room=R, whole=True); s.flat('stage_boards', [(q * 11.0, float(edge(11.2)) - .3, 0), (q * HALF, .9, 0), (q * HALF, 2.6, 0), (q * 11.0, 2.6, 0)], R, tile=2.6)
    # coloured curtains: a horseshoe. The film shows the right; the left is the owner's own reading of it, from a stage he built himself
    D = np.array(DRAPE); one = curve(D, 200); l = along(one); cut = lambda a, b: one[(l >= a - 1e-6) & (l <= b + 1e-6)][::8]; C_ = 'Curtains'
    for q in SIDES:
        side = lambda p: (np.asarray(p) * [q, 1])[::-1] if q < 0 else np.asarray(p)
        row = (('curtain_green', 2.75, 4.6, .30, 0), ('curtain_red', 4.35, 5.55, .28, -.04), ('curtain_cream', 5.4, 7.0, .34, 0), ('curtain_gold', 6.9, 8.15, .27, -.12), ('curtain_dark', 8.05, 9.6, .30, 0)) if q > 0 else (('curtain_gold', 2.75, 4.5, .29, 0), ('curtain_red', 4.35, 5.95, .31, -.04), ('curtain_rose', 5.8, 7.2, .31, 0), ('curtain_cream', 7.1, 8.5, .34, -.08), ('curtain_dark', 8.4, 9.6, .30, 0))
        for i, (m, x0, x1, w, d) in enumerate(row):
            pleats(s, m, side(cut(x0, x1) + [0, d]), 0, 6.3, w, .09, seed=3 + 2 * i + q)
        # beside the drums: cream pleats, and over them two big swags, the lower one down to the height of the riser
        pleats(s, 'curtain_cream', side([(1.75, 5.98), (2.95, 5.88)]), 0, 5.2, .24, .1, seed=13 + q); E = lambda x0, x1, y, z0, z1: ((x0, y, z0), (x1, y, z1)) if q > 0 else ((-x1, y, z1), (-x0, y, z0))
        swag(s, 'drape_cream', *E(.55, 3.15, 5.78, 5.1, 4.85), 3.75, fine=(32, 46), lean=-.16 * q, thick=.36); swag(s, 'drape_cream', *E(.5, 2.95, 5.5, 5.25, 5.1), 2.0, fine=(32, 46), lean=.12 * q, thick=.34)
        ruched(s, 'curtain_ruched' if q > 0 else 'curtain_ruched_cream', side([(.5, 6.27), (1.2, 6.24), (1.9, 6.17)]), 0, 5.6)
    pleats(s, 'curtain_rose', [(-.62, 6.12), (0, 6.14), (.62, 6.12)], 0, 5.6, .21, .07, seed=31)
    for q in SIDES:
        # the house curtain, drawn to the sides, and the black behind it
        o = lambda p: (np.asarray(p, 'f8') * [q, 1]); W = [(7.3, 2.1), (9.0, 1.95), (11.0, 1.8), (13.4, 1.6)]; pleats(s, 'curtain_house', o(W)[::q] if q > 0 else o(W)[::-1], 0, 7.9, .42, .15, 'Curtains', 2.1, 17 + q, 1.6)
        pleats(s, 'black_cloth', o([(7.4, 2.4), (8.6, 2.55), (9.9, 2.6)]) if q > 0 else o([(7.4, 2.4), (8.6, 2.55), (9.9, 2.6)])[::-1], 0, 7.9, .5, .12, 'Curtains', 2.1, 21 + q, .8)
    # red swags over the top of them
    for x, w, d, y in ((-3.75, 3.3, 2.05, 5.0), (-1.55, 1.5, 1.0, 5.3), (0, 2.2, 1.95, 4.95), (1.55, 1.5, 1.0, 5.3), (3.75, 3.3, 2.05, 5.0)):
        swag(s, 'drape_red', (x - w / 2, y, 5.75), (x + w / 2, y, 5.75), d, fine=(28, 36), thick=.3)
    # and a whole row of them along the front of the stage
    for i in range(9):
        x = -7.6 + 1.9 * i; swag(s, 'drape_red', (x - 1.0, 1.75 + .1 * (i % 2), 6.75), (x + 1.0, 1.75 + .1 * (i % 2), 6.75), 1.45, fine=(18, 22), thick=.3, dense=2)
    for i in range(8):
        x = -6.65 + 1.9 * i; swag(s, 'drape_red', (x - 1.0, 1.55, 7.25), (x + 1.0, 1.55, 7.25), 1.0, fine=(16, 16), thick=.28, dense=2)
    # above: black borders, and the house curtain's top hanging in scallops under the arch
    for y, z in ((2.1, 6.55), (3.6, 6.0), (4.75, 5.65)):
        pleats(s, 'black_cloth', [(-9.9, y), (0, y + .01), (9.9, y)], z, 8.6, .6, .07, 'Curtains', 2.1, int(y * 10), .6)
    n = 9; W = 26.4 / n
    A = arch(97); 
    for i in range(n):
        x0 = -13.2 + i * W; x1 = x0 + W; z = lambda x: float(np.interp(x, A[:, 0], A[:, 2])); z0, z1 = z(x0), z(x1)
        if min(z0, z1) > 6.1:
            swag(s, 'drape_house', (x0 - .05, .95, z0 + .35), (x1 + .05, .95, z1 + .35), 1.2, fine=(16, 16), thick=.2, dense=1.6)
    # the black box behind it all
    s.quad('black', (-12, 9, 0), (12, 9, 0), (12, 9, 8.7), (-12, 9, 8.7), room=R, dense=.3); s.quad('black', (-12, 9, 8.6), (12, 9, 8.6), (12, .9, 8.6), (-12, .9, 8.6), room=R, dense=.3)
    for q in SIDES:
        s.quad('black', (q * 11.9, 1.5, 0), (q * 11.9, 9, 0), (q * 11.9, 9, 8.7), (q * 11.9, 1.5, 8.7), room=R, flip=q > 0, dense=.3)
    # footlights: red, white and blue in turn, each in its own box, closed to the hall and open to the band
    lights = []; cell = .21
    for i in range(92):
        x = -9.66 + cell * i; m = outward(np.array([[x - .1, edge(x - .1), 0], [x, edge(x), 0], [x + .1, edge(x + .1), 0]]), -1)[1]; p = np.array([x, edge(x), 0]); t = np.array([-m[1], m[0], 0]); at = lambda out, z, o=0: p + m * out + t * o + np.array([0, 0, z])
        s.grid('black', np.stack([np.stack([at(.37, a, -.005), at(k, a, -.005), at(k, a, .005), at(.37, a, .005)]) for a, k in ((-.15, .15), (.08, .215))]), room=R, dense=1.5, smooth=False)
        if i == 91:
            break
        x += cell / 2; m = outward(np.array([[x - .1, edge(x - .1), 0], [x, edge(x), 0], [x + .1, edge(x + .1), 0]]), -1)[1]; p = np.array([x, edge(x), 0]); t = np.array([-m[1], m[0], 0]); f = -m * .93 + np.array([0, 0, .36]); up = np.cross(f, t); up *= np.sign(up[2]); c = at(.315, -.035); a = np.linspace(0, 2 * np.pi, 15); ring = lambda r, d: c + np.outer(np.cos(a) * r, t) + np.outer(np.sin(a) * r, up) + f * d
        s.grid(FOOT[i % 3], np.stack([ring(.07, 0), ring(.045, .035), ring(.002, .05)]), np.stack([np.stack([.5 + .5 * k * np.cos(a), .5 + .5 * k * np.sin(a)], 1) for k in (1, .6, 0)]), 'Lamps'); lights.append((at(.13, .03), f, i))
    s.foot = lights
    for q in SIDES:
        x = q * 9.6; y1 = float(edge(x)) - .5; n = 6
        for i in range(n):
            z = -1.25 + (i + 1) * 1.23 / n; s.box('steps', (x - .65, y1 - .36 * (n - i), -1.3), (x + .65, y1 - .36 * (n - i - 1), z), 'lrft', room=R, dense=1.6, tile=1.3)
    beans(s, X, Y, back, floor)


def beans(s, X, Y, back, floor, n=330):
    """the jelly beans the girls threw: 2 cm long, each in the light of the boards under it"""
    r = np.random.default_rng(12); a = np.arange(6) * np.pi / 3; rings = [(-.34, .8), (0, 1), (.34, .8)]; L, R_ = .022, .0062
    V = [(-.5 * L, 0, 0)] + [(x * L, math.cos(t) * k * R_, math.sin(t) * k * R_) for x, k in rings for t in a] + [(.5 * L, 0, 0)]; V = np.array(V); V[:, 1] += (V[:, 0] / L) ** 2 * .012
    F = [(0, 1 + (i + 1) % 6, 1 + i) for i in range(6)] + [f for k in (0, 1) for i in range(6) for f in ((1 + k * 6 + i, 1 + k * 6 + (i + 1) % 6, 7 + k * 6 + i), (1 + k * 6 + (i + 1) % 6, 7 + k * 6 + (i + 1) % 6, 7 + k * 6 + i))] + [(19, 13 + i, 13 + (i + 1) % 6) for i in range(6)]; F = np.array(F)
    c = V[F]; out = (np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]) * (c.mean(1) - [0, .002, 0])).sum(1); F = np.where((out < 0)[:, None], F[:, ::-1], F); heaps = [(r.normal(0, 2.9), r.uniform(-1.0, 2.4)) for _ in range(26)]
    for i in range(n):
        h = heaps[r.integers(26)]; x, y = (h[0] + r.normal(0, .28), h[1] + r.normal(0, .22)) if r.random() < .62 else (r.normal(0, 3.3), r.uniform(-1.3, 3.4)); front = float(np.interp(x, X, Y)); y = max(y, front + .2)
        if abs(x) > 7.5:
            continue
        t = r.uniform(0, 6.28); k = r.uniform(.9, 1.12); M = np.array([[math.cos(t) * k, -math.sin(t) * k, 0, x], [math.sin(t) * k, math.cos(t) * k, 0, y], [0, 0, k, R_ * k + .0005], [0, 0, 0, 1]]); col = int(r.choice(8, p=[.2, .15, .15, .13, .1, .1, .09, .08]))
        uv = np.stack([np.full(F.shape, (col + .5) / 8), .06 + .88 * (V[F][..., 2] / R_ * .5 + .5)], 2); s.part('beans', {'co': V, 'tri': F, 'uv': uv}, M, 'Stage', light=(floor, (x - X[0]) / (X[-1] - X[0]), (y - front) / (back - front)))


def gear(s, K):
    """where the film has them"""
    G = {(k, m['name']): m for k, v in K['parts'].items() for m in v['meshes']}; get = lambda k, n: G[(k, n)]
    def put(k, names, M, room='Gear', **w):
        for n in names:
            m = get(k, n); s.part(m['props']['milo_material'][:-4], m, M, room, **w)
    def centre(k, n):
        c = get(k, n)['co']; return (c.min(0) + c.max(0)) / 2
    # Ringo's riser: 0.85 m, draped in black
    (x0, y0, x1, y1), h = RISER, .85; cols = 9; s.grid('riser_top', np.stack([np.stack([np.linspace(x0, x1, cols), np.full(cols, y), np.full(cols, h)], 1) for y in np.linspace(y0, y1, 9)]), tile=2.6, room='Gear', dense=3, smooth=False)
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); m = int(L / .12); t = np.linspace(0, 1, m + 1); N = np.array([(b[1] - a[1]) / L, -(b[0] - a[0]) / L]); rw = []
        for z in (0, .4, h):
            d = (.012 + .03 * (1 - z / h)) * (1 + np.sin(t * L / .23 * 6.283 + a[0])); rw.append(np.c_[np.outer(1 - t, a) + np.outer(t, b) + N[None] * d[:, None], 0 * t + z])
        s.grid('riser_cloth', np.stack(rw), np.stack([np.stack([.03 + .66 * ((t * L / 1.1) % 1.0001), 0 * t + .07 + .9 * v], 1) for v in (0, .47, 1)]), 'Gear', dense=3)
    drum = [m['name'] for m in K['parts']['drum_sullivan']['meshes'] if 'lod00' in m['name'] or 'basshead' in m['name']]; put('drum_sullivan', drum, place((DRUMS[0], DRUMS[1], h), DRUMS[2]))
    own = lambda k, M: [s.part(m['props']['milo_material'][:-4], m, M) for m in K['parts']['own ' + k]['meshes']]
    amp = lambda at, turn, z=0, k='ac_30_black': put(k, [k], place((at[0], at[1], z + 10.9 * INCH), turn))
    def on_stand(at, turn, k='ac_30_black'):                           # the stand is made as low as the film's, and the amp stands on it
        put(k, [k], place((at[0], at[1], STAND + 10.9 * INCH), turn)); put(k, [k + '_stand'], place((at[0], at[1], 0), turn) @ np.diag([1, 1, STAND / (21.6 * INCH), 1]))
    for at, turn, kind in AMPS:
        if kind == 'stand':
            on_stand(at, turn)
        elif kind == 'column':
            own('cab', place((at[0], at[1], 0), turn))
        elif kind == 'small':
            for m in K['parts']['own small']['meshes']:
                M = place((at[0], at[1], 0), turn); s.part(m['props']['milo_material'][:-4], m, M @ np.diag([1, 1, LOW / (20.95 * INCH), 1]) if 'stand' in m['name'] else place((at[0], at[1], LOW - 20.95 * INCH), turn))
        elif kind == 'head':
            own(kind, place((at[0], at[1], 0), turn))
        elif kind == 'stool':
            stool(s, at, turn); amp(at, turn, .5)
        elif kind == 'top':
            amp(at, turn, .55)
        else:
            amp(at, turn)
    for (x, y), turn, low in MICS:
        own('mic', place((x, y, 0), turn + 180))
    # cables, from the mics and guitars back to the amps
    r = np.random.default_rng(3)
    for a, b in CABLES:
        a, b = np.array(a), np.array(b); pts = [a]; n = 6
        for i in range(1, n):
            pts.append(a + (b - a) * i / n + r.normal(0, .16, 2))
        pts.append(b); C = curve(np.array(pts), 46); s.tube('cables', np.c_[C, np.full(len(C), .009)], .0075, 5, 'Gear', dense=1)
    for c in ((-.35, .75), (2.9, 1.1), (-2.6, .5)):
        t = np.linspace(0, 6 * np.pi, 80); s.tube('cables', np.c_[c[0] + np.cos(t) * (.16 + .02 * np.sin(t * .7)), c[1] + np.sin(t * 1.01) * .11, .009 + .006 * t / 9], .0075, 4, 'Gear', dense=1)
    # a spotlight on a stand each side, as in the film: pointed at the seats
    for q in SIDES:
        at = np.array([q * 10.2, .35, 0]); put('light_cannon', ['light_cannon'], aim(at + [0, 0, 2.35], near3((q * 2.0, -24, 3.6)))); s.tube('stand_iron', np.stack([at, at + [0, 0, 2.3]]), .025, 6, 'Gear')
        for k in range(3):
            a = k * 2.094 + .5; s.tube('stand_iron', np.stack([at + [0, 0, .45], at + [math.cos(a) * .45, math.sin(a) * .3, .02]]), .016, 5, 'Gear')


def aim(at, to):
    f = np.asarray(to, 'f8') - at; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2] = r * INCH * 1.7, f * INCH * 1.7, u * INCH * 1.7; M[:3, 3] = at; return M


OWN = {'cab': (-29.45, ('ac_100_bass',)), 'head': (0, ('ac_50_supertwin',)), 'small': (-106.87, ('ac_50_supertwin', 'ac_30_black_stand')), 'mic': (84.67, ('mic_shea', 'mic_stand_sullivan'))}


def own_props(file, fbx):
    """adds the owner's own amps and mic to the parts: the games' models, cut and put together by him after the film (ABC_prop_pack.fbx, in inches, side by side)"""
    import bpy
    K = pickle.load(open(file, 'rb')); was = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=fbx); new = [o for o in bpy.data.objects if o not in was and o.type == 'MESH']
    for key, (x, names) in OWN.items():
        got = []
        for o in new:
            b = o.name.split('.mesh')[0]; M = np.array(o.matrix_world)
            if not b.startswith(names) or abs(M[0, 3] - x) > 1:
                continue
            me = o.data; me.calc_loop_triangles(); tl = np.array([t.loops[:] for t in me.loop_triangles]).ravel(); uv = me.uv_layers[0].data; co = np.c_[np.array([v.co[:] for v in me.vertices]), np.ones(len(me.vertices))] @ M.T[:, :3] - [x, 0, 0]
            got.append({'name': b, 'co': co, 'tri': np.array([t.vertices[:] for t in me.loop_triangles], 'i4'), 'uv': np.array([uv[i].uv[:] for i in tl], 'f').reshape(-1, 3, 2), 'n': (np.array([me.corner_normals[i].vector[:] for i in tl]) @ np.linalg.inv(M[:3, :3])).reshape(-1, 3, 3), 'props': {'milo_material': o.data.materials[0].name.split('.mat')[0] + '.mat'}})
        assert len(got) >= len(names), key; K['parts']['own ' + key] = {'meshes': got, 'materials': {}}
    for o in new:
        bpy.data.objects.remove(o)
    pickle.dump(K, open(file, 'wb'), 4)


def stool(s, at, turn):
    a = math.radians(turn); R = lambda x, y: (at[0] + x * math.cos(a) - y * math.sin(a), at[1] + x * math.sin(a) + y * math.cos(a)); w, d = .27, .17
    for x, y in ((-w, -d), (w, -d), (w, d), (-w, d)):
        p = R(x, y); s.tube('wood_stool', np.array([(p[0], p[1], 0), (p[0], p[1], .46)]), .022, 4, 'Gear')
    c = [R(-w - .03, -d - .03), R(w + .03, -d - .03), R(w + .03, d + .03), R(-w - .03, d + .03)]
    for i in range(4):
        p, q = c[i], c[(i + 1) % 4]; s.quad('wood_stool', (*p, .42), (*q, .42), (*q, .495), (*p, .495), room='Gear')
    s.quad('wood_stool', *[(*p, .495) for p in c], room='Gear')


# worked out from the colour film's wide shot (the camera solved from the men, the mics and the amps, a few centimetres off at most)
OFF = 0.0
HEAD = 76.0
RISER = (-1.55 + OFF, 2.6, 1.15 + OFF, 4.95); DRUMS = (.05 + OFF, 3.6, 167); STAND, LOW = .38, .32      # how high the stands are
AMPS = [((x + OFF, y), t, k) for x, y, t, k in ((-3.3, 2.98, 4, 'floor'), (-2.55, 2.92, 6, 'stool'), (-1.98, 2.6, 3, 'floor'), (-1.6, 1.84, 0, 'column'), (-.7, 1.98, 2, 'stand'), (.84, 2.04, -2, 'small'), (1.62, 2.1, 0, 'stand'), (1.95, 2.85, 0, 'floor'), (1.98, 2.9, 0, 'top'), (2.2, 2.52, 1, 'head'), (2.72, 2.86, 2, 'floor'), (3.42, 2.8, 4, 'floor'))]
MICS = [((-1.28 + OFF, -.62), 20, 0), ((1.23 + OFF, -.75), -15, 0)]
CABLES = [((-1.25, -.55), (-3.0, .4)), ((-3.0, .4), (-4.6, 2.3)), ((.9, -.65), (2.4, .7)), ((2.4, .7), (3.3, 2.5)), ((-1.3, .1), (-1.2, 1.6)), ((-.9, .5), (1.2, 1.9)), ((1.1, -.2), (.5, 1.8)), ((-4.6, 1.9), (-2.2, 2.4)), ((3.6, 2.4), (5.4, 1.0)), ((5.4, 1.0), (7.6, 1.4))]


def pictures(K):
    """every material: {name: (picture, glow or None, how)}. how: cut (holes at), blend, two (both sides), glow"""
    t = K['tex']; top = lambda k: t[k][..., :3].max(2); sp = t['sparkly_curtain.tex']; A = art; n = 256
    def strip(k, y0, y1, gold=(214, 166, 84), deep=.9):
        a = t[k]; h = a.shape[0]; a = a[int(y0 * h):int(y1 * h)]; g = a[..., :3].astype('f').max(2) / 255; return A.im(A.paint(gold, np.clip(g / np.percentile(g, 88), .12, 1.25) ** deep))
    hot = lambda c: A.im(np.clip(np.array(c, 'f')[None, None] / 255 * np.clip(1.5 - np.hypot(x - .5, y - .5) * 1.5, .5, 1)[..., None] + np.exp(-((x - .5) ** 2 + (y - .5) ** 2) / .035)[..., None] * .75, 0, 1))
    glow = lambda c, f: A.im(np.clip(np.array(c, 'f')[None, None] / 255 * f[..., None], 0, 1)); y, x = np.mgrid[0:64, 0:64] / 63; cove = np.clip(1.25 - 1.0 * y[::-1], .2, 1.2); disc = np.clip(1.15 - np.hypot(x - .5, y - .5) * .9, 0, 1.2)
    M = {'ceiling_swirl': A.swirls(), 'wall_green': A.smooth((40, 76, 64), 31), 'wall_maroon': A.smooth((104, 38, 44), 35), 'wall_cream': A.plaster((196, 172, 142), seed=3, much=.22), 'burgundy': A.plaster((112, 32, 42), seed=5), 'gold_line': A.plaster((206, 156, 74), seed=7, much=.35), 'ceiling_dark': A.plaster((92, 54, 52), seed=9), 'black': A.plaster((20, 18, 19), 64), 'stage_edge': A.plaster((70, 54, 44), 128, 4),
         'gold_relief': strip('Altar_WarriorBase.tex', .02, .98), 'carpet': A.carpet(), 'brass': A.plaster((190, 150, 80), 64), 'stage_boards': A.planks(top('floor_black.tex'), t['floor_black_NORM.tex'], (116, 98, 86)), 'steps': A.planks(top('floor_black.tex'), t['floor_black_NORM.tex'], (84, 58, 48)), 'riser_top': A.planks(top('floor_black.tex'), t['floor_black_NORM.tex'], (58, 48, 44)), 'stage_front': A.dye(t['Stage_Front_Edge_Diff.tex'], (54, 30, 30)),
         'curtain_green': A.dye(sp, (30, 86, 62)), 'curtain_red': A.dye(sp, (132, 58, 42)), 'curtain_cream': A.dye(sp, (160, 144, 127)), 'curtain_gold': A.dye(sp, (136, 99, 64)), 'curtain_house': A.dye(sp, (168, 128, 82)), 'black_cloth': A.dye(sp, (26, 23, 24)), 'curtain_ruched': A.festoon(), 'curtain_ruched_cream': A.festoon(rgb=(146, 116, 96)), 'curtain_rose': A.dye(sp, (150, 74, 66)), 'curtain_dark': A.dye(sp, (74, 34, 38)), 'drape_cream': A.drape((170, 155, 138), 'cream', 2.6, 3.0), 'drape_red': A.drape((138, 46, 34)), 'drape_house': A.drape((168, 128, 82)),
         'seat_velvet': A.seat(), 'riser_cloth': A.dye(t['drum_riser_cloth.tex'], (40, 37, 38), 1, .1), 'cables': A.plaster((22, 20, 20), 32), 'stand_iron': A.plaster((48, 46, 46), 32), 'ac_30_black_stand': A.plaster((186, 184, 180), 32, much=.15), 'wood_stool': A.plaster((104, 66, 40), 64), 'door': t['Door.tex'], 'beans': A.beans(),
         'cove_glow': glow((255, 150, 58), cove), 'wall_glow': glow((255, 196, 120), disc), 'port_glow': glow((150, 120, 84), disc * .6), 'foot_red': hot((255, 52, 22)), 'foot_white': hot((255, 244, 226)), 'foot_blue': hot((34, 78, 255)), 'exit_sign': t['Exit_Diff.tex']}
    f = t['Window_Frame_Balcony_Deco.tex']; c = f[:, int(f.shape[1] * .27):]; a = A.im(A.paint((214, 186, 130), np.full(c.shape[:2], .9) * (.85 + .3 * A.noise(c.shape[0], c.shape[1], 1.2, 4)[:c.shape[0], :c.shape[1]]))); a[..., 3] = 255 - c[..., 0]; M['fretwork'] = a
    return M


GLOWS = ('cove_glow', 'wall_glow', 'port_glow', *FOOT, 'exit_sign'); CUTS = ('fretwork',)


EYES = near3([(0, -3, 1.6), (-4, 4, 1.7), (4, 4, 1.7), (0, -12, .5), (-9, -9, .4), (9, -9, .4), (0, -24, 1.2), (-9, -22, 1.2), (9, -22, 1.2), (-6, -38, 2.2), (6, -38, 2.2), (0, -28, 5.4), (-9, -30, 6), (9, -30, 6), (0, -40, 9), (-12, -12.5, 3.3), (12, -12.5, 3.3), (-11.6, -19, 4.3), (11.6, -19, 4.3), (0, -17, 5), (-8, 1, 3), (8, 1, 3)])


def face_people(s, log=print):
    """turns every piece so its front is the side that can be seen from where people are"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    V, F, at = [], [], 0; todo = [(k, o) for k, o in s.parts.items() if k[0] not in ('Gear', '_bake', 'Lamps') and k[1] not in ('seat_velvet', 'beans', 'stage_boards')]
    for k, o in todo:
        v = np.concatenate(o['v']); V.append(v); F += [tuple(i + at for i in f) for f in o['f']]; at += len(v)
    tree = BVHTree.FromPolygons([tuple(x) for v in V for x in v], F); eyes = [Vector(e) for e in EYES]; turned = total = 0; r = np.random.default_rng(1)
    for (k, o), v in zip(todo, V):
        uv, lit, col = (np.concatenate(o[x]) for x in ('uv', 'lit', 'col')); n = np.array([len(f) for f in o['f']]); first = np.concatenate([[0], np.cumsum(n)[:-1]]); chart = lit[first, 0].astype(int)
        for c in np.unique(chart):
            fs = np.where(chart == c)[0]; total += 1; vote = 0
            for i in fs if len(fs) <= 24 else r.choice(fs, 24, replace=False):
                p = [Vector(v[j]) for j in o['f'][i]]; m = sum(p, Vector()) / len(p); q = (p[1] - p[0]).cross(p[2] - p[0]) if len(p) == 3 else (p[2] - p[0]).cross(p[3] - p[1]); q.normalize()
                for e in eyes:
                    d = e - m; l = d.length; d /= l; a = d.dot(q)
                    if abs(a) > .04 and tree.ray_cast(m + d * .012, d, l)[0] is None:
                        vote += 1 if a > 0 else -1
            if k[1] == 'carpet':                                       # floors look up, whoever sees them
                i = fs[0]; p = [Vector(v[j]) for j in o['f'][i]]; up = (p[1] - p[0]).cross(p[2] - p[0]); up.normalize(); vote = up.z if abs(up.z) > .9 else vote
            if vote < 0:
                turned += 1
                for i in fs:
                    o['f'][i] = o['f'][i][::-1]; x = slice(first[i], first[i] + n[i]); uv[x] = uv[x][::-1].copy(); lit[x] = lit[x][::-1].copy(); col[x] = col[x][::-1].copy()
        o['uv'], o['lit'], o['col'] = [uv], [lit], [col]
    log('%d of %d pieces turned round' % (turned, total))


def model(file):
    K = pickle.load(open(file, 'rb')); s = Set(); hall(s, K); circle(s, K); stage(s, K)
    for o in s.parts.values():
        o['v'] = [near3(v) for v in o['v']]
    s.plan = [(x, float(near(y)), z, b) for x, y, z, b in seat_plan()]; s.where = seats(s, s.plan); gear(s, K); face_people(s); return s, K


def meshes(s, skip=()):
    """Blender objects out of it: one for each room and material. Light uv: which chart, and where in it (packed later)"""
    import bpy
    out = {}
    for (room, mat), o in s.parts.items():
        if room in skip:
            continue
        V = np.concatenate(o['v']); F = o['f']; me = bpy.data.meshes.new('%s - %s' % (room, mat)); n = len(F); ls = np.array([len(f) for f in F]); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype('f').ravel()); me.loops.add(int(ls.sum())); me.loops.foreach_set('vertex_index', np.concatenate([np.asarray(f) for f in F]).astype('i4')); me.polygons.add(n); me.polygons.foreach_set('loop_start', np.concatenate([[0], np.cumsum(ls)[:-1]]).astype('i4'))
        me.polygons.foreach_set('use_smooth', np.array(o['smooth'])); u = me.uv_layers.new(name='UVMap'); UV = np.concatenate(o['uv']); u.data.foreach_set('uv', UV.astype('f').ravel()); me.update(calc_edges=True)
        C = np.concatenate(o['col']); a = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER'); a.data.foreach_set('color_srgb', np.stack([C, C, C, np.ones_like(C)], 1).astype('f').ravel())
        if o.get('n_'):
            N = np.array([x.vector[:] for x in me.corner_normals]) if len(me.corner_normals) else np.zeros((len(UV), 3))
            for at, x in o['n_']:
                N[at:at + len(x)] = x
            me.normals_split_custom_set([tuple(x) for x in N])
        q = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(q); q['room'] = room; q['mat'] = mat; out[(room, mat)] = (q, np.concatenate(o['lit']))
    return out


def pack(charts, size=2048, pad=2):
    """charts (w, h in metres, density) -> where each goes: [(x, y, w, h)] in pixels, and pixels to a metre. Shelves, tallest first"""
    C = np.array([(w * d, h * d) for w, h, d in charts]); turn = C[:, 1] > C[:, 0]; L = np.where(turn[:, None], C[:, ::-1], C); order = np.argsort(-L[:, 1])
    def fit(k):
        P = np.maximum(np.ceil(L * k), 2); x = y = row = 0; at = np.zeros((len(L), 2)); free = []
        if P[:, 0].max() + 2 * pad > size:
            return None
        for i in order:
            w, h = P[i] + 2 * pad
            for j, (fx, fy, fh) in enumerate(free):                    # the ends of the shelves before, for what's small enough
                if h <= fh and fx + w <= size:
                    at[i] = fx, fy; free[j] = (fx + w, fy, fh); break
            else:
                if x + w > size:
                    free.append((x, y, row)); y += row; x = row = 0
                row = max(row, h); at[i] = x, y; x += w
                if y + row > size:
                    return None
        return np.c_[at + pad, P]
    lo, hi = .5, 400.0
    for _ in range(26):
        m = (lo * hi) ** .5; lo, hi = (m, hi) if fit(m) is not None else (lo, m)
    return fit(lo), turn, lo


def light_uv(lit, where, turn, size=2048):
    """(chart, across, up) -> a place in the picture, half a pixel in from the chart's edge"""
    c = lit[:, 0].astype(int); ok = c >= 0; R = where[np.maximum(c, 0)]; u, v = lit[:, 1], lit[:, 2]; t = turn[np.maximum(c, 0)]; u, v = np.where(t, v, u), np.where(t, u, v)
    return np.where(ok[:, None], np.stack([R[:, 0] + .5 + u * (R[:, 2] - 1), R[:, 1] + .5 + v * (R[:, 3] - 1)], 1) / size, 0)


# ---------------------------------------------------------------- the light
LAYERS = ('stage', 'spots', 'house', 'film')


COLD = (.76, .89, 1)                     # the follow spots
# the film crew's lamps, one at each side of the stage: on the first rows, and hard on the side boxes and the circle behind them. From, to, watts, cone, softness, and how many metres it takes the heads in front to eat it
FILM = [((q * 10.0, -.5, 2.5), (q * 1.5, -24, 2.6), 2300, 74, .7, 9) for q in SIDES] + [((q * 10.0, -.5, 2.7), (q * 10.9, -20, 4.3), 3600, 54, .6, 40) for q in SIDES]


def rig(s, layer):
    """the lamps of one layer, for Cycles"""
    import bpy
    from mathutils import Vector
    made = []
    def lamp_(kind, at, watt, col, to=None, size=.3, cone=60, soft=.3):
        L = bpy.data.lights.new('rig', kind); L.energy = watt; L.color = col
        if kind == 'AREA':
            L.size = size; L.spread = math.radians(cone)
        elif kind == 'SPOT':
            L.spot_size = math.radians(cone); L.spot_blend = soft; L.shadow_soft_size = size
        else:
            L.shadow_soft_size = size
        o = bpy.data.objects.new('rig', L); bpy.context.scene.collection.objects.link(o); o.location = at = near3(at); made.append(o)
        if to is not None:
            o.rotation_euler = (Vector(near3(to)) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    warm, white, amber = (1, .86, .70), (1, .94, .86), (1, .62, .28)
    if layer == 'stage':                                               # the film's: one strong lamp from the left front, a weaker one from the right, battens over the stage, and the footlights
        lamp_('SPOT', (-8.6, -14.6, 6.9), 7000, white, (.2, 2.0, 1.3), .5, 46, .55); lamp_('SPOT', (8.8, -14.4, 6.9), 2500, warm, (.2, 2.6, 1.4), .8, 50, .6); lamp_('AREA', (0, 1.2, 6.9), 210, warm, (0, 4.2, 2), 7, 150); lamp_('AREA', (0, 3.2, 5.9), 110, amber, (0, 6, 1), 7, 150)
        for at, f, i in s.foot:
            if i // 3 % 2 == 0:
                lamp_('SPOT', at, 30, ((1, .13, .06), (1, .94, .84), (.16, .36, 1))[i % 3], np.asarray(at) + f, .05, 165, 1)
    if layer == 'spots':                                               # two follow spots from the back of the circle
        lamp_('SPOT', (-2.4, -42, 9.75), 52000, COLD, (-1.4, .1, .9), .15, 5.2, .12); lamp_('SPOT', (2.4, -42, 9.75), 52000, COLD, (1.0, .0, .9), .15, 5.2, .12)
    if layer == 'film':
        for at, to, watt, cone, soft, _ in FILM:
            lamp_('SPOT', at, watt, white, to, .2, cone, soft)
    return made


GLOW_POWER = {'house': {'cove_glow': 7.5, 'wall_glow': 14.0, 'port_glow': 1, 'exit_sign': 2.0}, 'stage': dict.fromkeys(FOOT, 1)}


def bake(s, K, M, size=2048, samples=32, layers=LAYERS, log=print, only=None):
    """-> {layer: height x width x 3, real light}, where each chart went, and which are turned"""
    import bpy, time
    obs = meshes(s); where, turn, k = pack(s.charts, size); log('light picture: %d charts, %.1f pixels to a metre' % (len(s.charts), k)); col = {}
    for n, px in M.items():
        a = px[..., 3:].astype('f') / 255; col[n] = ((px[..., :3].astype('f') / 255) ** 2.2 * a).sum((0, 1)) / max(a.sum(), 1)
    im = bpy.data.images.new('light', size, size, float_buffer=True, alpha=False); sc = bpy.context.scene; mats = {}; seats_ = []; targets = []
    for (room, mat), (o, lit) in obs.items():
        if mat not in mats:
            m = mats[mat] = bpy.data.materials.new('bake ' + mat); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); out = nt.nodes.new('ShaderNodeOutputMaterial')
            if mat in GLOWS:
                e = nt.nodes.new('ShaderNodeEmission'); e.name = 'glow'; c = M[mat][..., :3].reshape(-1, 3).astype('f').max(0) / 255; e.inputs[0].default_value = (*(c ** 2.2), 1); nt.links.new(e.outputs[0], out.inputs[0])
            else:
                b = nt.nodes.new('ShaderNodeBsdfDiffuse'); b.inputs[0].default_value = (*np.clip(col.get(mat, np.array([.1] * 3)), .01, .85), 1); nt.links.new(b.outputs[0], out.inputs[0])
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; nt.nodes.active = t
        o.data.materials.append(mats[mat])
        if room == 'Gear' or mat in GLOWS:
            o.hide_render = room == 'Gear'; continue
        if mat == 'seat_velvet':
            seats_.append(o); continue
        if mat == 'beans':                                             # they borrow the light of the boards
            o.hide_render = True; continue
        if mat == '_sheet':
            o.visible_camera = o.visible_diffuse = o.visible_glossy = o.visible_shadow = o.visible_transmission = False
        u = o.data.uv_layers.new(name='Light'); u.data.foreach_set('uv', light_uv(lit, where, turn, size).astype('f').ravel()); o.data.uv_layers.active = u; targets.append(o)
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples; sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 4; sc.cycles.use_adaptive_sampling = False; sc.cycles.sample_clamp_indirect = 4; sc.world = bpy.data.worlds.new('none'); sc.world.color = (0, 0, 0)
    sc.render.bake.use_pass_direct = sc.render.bake.use_pass_indirect = True; sc.render.bake.use_pass_color = False; sc.render.bake.margin = 3; sc.render.bake.margin_type = 'EXTEND'
    for o in bpy.context.selected_objects:
        o.select_set(False)
    if only:                                                           # just these (room, material), to mend an older picture with `mend`
        targets = [obs[k][0] for k in only]
    for o in targets:
        o.select_set(True)
    bpy.context.view_layer.objects.active = targets[0]; res = {}
    for L in layers:
        t = time.time(); lamps = rig(s, L)
        for n in GLOWS:
            if n in mats:
                mats[n].node_tree.nodes['glow'].inputs[1].default_value = GLOW_POWER.get(L, {}).get(n, 0)
        bpy.ops.object.bake(type='DIFFUSE', use_clear=True); a = np.empty(size * size * 4, 'f'); im.pixels.foreach_get(a); res[L] = a.reshape(size, size, 4)[..., :3].copy()
        for o in lamps:
            bpy.data.objects.remove(o)
        log('  %s: %.0f s, brightest %.2f' % (L, time.time() - t, res[L].max()))
    return res, where, turn


def mend(s, old, new, only):
    """puts the pieces baked again into the picture from before. Only while the charts are still the same"""
    assert np.allclose(old[1], new[1]); cs = {int(c) for k in only for l in s.parts[k]['lit'] for c in np.unique(l[:, 0]) if c >= 0}
    for c in cs:
        x, y, w, h = new[1][c].astype(int)
        for L in new[0]:
            old[0][L][y - 1:y + h + 1, x - 1:x + w + 1] = new[0][L][y - 1:y + h + 1, x - 1:x + w + 1]
    return old


def smooth(a, where, r=1.3):
    """the grain of the sums, blurred away inside each chart and never across to the next"""
    out = a.copy(); R = int(math.ceil(r * 2)); g = np.exp(-np.arange(-R, R + 1) ** 2 / (2 * r * r)); g /= g.sum()
    for x, y, w, h in where.astype(int):
        if w < 4 or h < 4:
            continue
        p = a[y:y + h, x:x + w]; q = np.median(np.stack([np.pad(p, ((1, 1), (1, 1), (0, 0)), 'edge')[i:i + h, j:j + w] for i in range(3) for j in range(3)]), 0); q = np.minimum(p, q * 1.6 + .01)
        for ax in (0, 1):
            z = np.pad(q, [(R, R) if i == ax else (0, 0) for i in range(3)], 'edge'); q = sum(k * (z[i:i + h] if ax == 0 else z[:, i:i + w]) for i, k in enumerate(g))
        out[y:y + h, x:x + w] = q
        out[y - 1, x:x + w] = q[0]; out[y + h, x:x + w] = q[-1]; out[y - 1:y + h + 1, x - 1] = out[y - 1:y + h + 1, x]; out[y - 1:y + h + 1, x + w] = out[y - 1:y + h + 1, x + w - 1]
    return out


SHADE = (-5.3, -1.9, 4.9, 5.7)           # where the gear's shadow falls on the boards


def bake_shade(s, M, size=1024, samples=64):
    """how much of the stage's light the gear takes away from the boards: a picture to lay over them, put away together with the gear"""
    import bpy
    x0, y0, x1, y1 = SHADE; gear_ = [o for o in bpy.data.objects if o.get('room') == 'Gear']; me = bpy.data.meshes.new('shade'); me.from_pydata([(x0, y0, .002), (x1, y0, .002), (x1, y1, .002), (x0, y1, .002)], [], [(0, 1, 2, 3)]); u = me.uv_layers.new(name='Light'); u.data.foreach_set('uv', [0, 0, 1, 0, 1, 1, 0, 1]); o = bpy.data.objects.new('shade', me); bpy.context.scene.collection.objects.link(o)
    h = int(size * (y1 - y0) / (x1 - x0)); im = bpy.data.images.new('shade', size, h, float_buffer=True); m = bpy.data.materials.new('shade'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); out = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfDiffuse'); nt.links.new(b.outputs[0], out.inputs[0]); t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; nt.nodes.active = t; me.materials.append(m)
    for q in bpy.context.selected_objects:
        q.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.context.scene.cycles.samples = samples; lamps = rig(s, 'stage'); got = []
    for away in (True, False):
        for g in gear_:
            g.hide_render = away
        bpy.ops.object.bake(type='DIFFUSE', use_clear=True); a = np.empty(size * h * 4, 'f'); im.pixels.foreach_get(a); got.append(a.reshape(h, size, 4)[..., :3].mean(2))
    for x in lamps + [o]:
        bpy.data.objects.remove(x)
    k = np.clip(got[1] / np.maximum(got[0], 1e-4), 0, 1); k = art.blur(np.pad(k, 8, constant_values=1), 1.2)[8:-8, 8:-8]; y, x = np.mgrid[0:h, 0:size]; e = np.clip(np.minimum(np.minimum(x, size - 1 - x), np.minimum(y, h - 1 - y)) / 40, 0, 1); a = (1 - np.clip(k, 0, 1) ** (1 / 2.2)) * e; o = np.zeros((h, size, 4), 'u1'); o[..., 3] = np.clip(a * 255, 0, 255); return o


# how strong each layer is in the two looks. Bright: the film, where the stage is lit, the film crew's lamps hit the first rows and the hall behind them is almost black. Dark: the follow spots, and next to nothing else
MIX = {'bright': {'stage': 1.25, 'house': .075, 'film': 1.5, 'spots': .28}, 'dark': {'stage': .07, 'house': .04, 'film': .0, 'spots': 1.7}}


def light_picture(res, where, mix, dither=True):
    """layers -> the picture the shader reads: half the light, as a display colour"""
    a = sum(smooth(res[k], where) * v for k, v in mix.items() if v and k in res); a = np.clip(a, 0, None); a = np.where(a > 1, 1 + np.log(np.maximum(a, 1)) * .55, a) ** (1 / 2.2) / 2
    if dither:
        a = a + (np.random.default_rng(0).random(a.shape[:2])[..., None] - .5) / 255
    return art.im(a)


U = lambda p: [round(float(-p[0]), 4), round(float(p[2]), 4), round(float(-near(p[1])), 4)]                    # Unity's axes


def _way(a, b):
    d = near3(b) - near3(a); return d / np.linalg.norm(d)


KEY, FILL = ((-8.6, -14.6, 6.9), (1, .95, .87)), ((8.8, -14.4, 6.9), (1, .88, .74)); FOLLOW = (((-2.4, -42, 9.75), (-1.5, .1, .9)), ((2.4, -42, 9.75), (.95, .0, .9)))


def _lamp(name, at, col, bright, dark, reach=80):
    c = [round(x * bright, 4) for x in col]; k = [round(x * dark, 4) for x in col]; return {'name': name, 'type': 0, 'pos': U(at), 'color': c, 'dark': k, 'dir': [0, -1, 0], 'right': [1, 0, 0], 'up': [0, 0, 1], 'range': reach, 'fall': reach - 1, 'top': 0, 'bottom': 0, 'tex': ''}


def material(name, **k):
    m = {'name': name, 'game': [name], 'env': '', 'lit': False, 'dim': 1, 'ambient': [0, 0, 0], 'ambientDark': [0, 0, 0], 'back': False, 'order': 0, 'drift': 0, 'driftY': 0, 'lights': [], 'diffuse': '', 'normal': '', 'specularMap': '', 'reflects': False, 'propCube': False, 'emissive': '', 'glowColor': [1, 1, 1, 0], 'blend': 1, 'cull': True, 'specular': [0, 0, 0], 'power': 10,
         'rim': [0, 0, 0], 'rimPower': 4, 'cut': 0, 'bright': 0, 'dry': False, 'slides': False, 'moves': False, 'rimAlways': False, 'perPixel': False, 'mixed': False, 'deNormal': 0, 'tiling': [1, 1, 0, 0], 'repeat': True, 'baked': False}
    m.update(k); return m


BOTH = ('fretwork', 'black_cloth', 'curtain_house', 'curtain_green', 'curtain_red', 'curtain_cream', 'curtain_gold', 'curtain_rose', 'curtain_dark', 'drape_cream', 'drape_red', 'drape_house', 'black', 'riser_cloth', 'cables')

OUT = {'cove_glow': .16, 'wall_glow': .3, 'port_glow': .3}             # the house lights, turned down during the show


def export(s, K, M, baked, shade, folder, write, join, fbx, log=print):
    """write, join, fbx: unity_avatar's write_png, _join and _fbx"""
    import bpy
    T = os.path.join(folder, 'Textures'); os.makedirs(T, exist_ok=True); res, where, turn = baked; size = next(iter(res.values())).shape[0]
    for f, k in (('light.png', 'bright'), ('light_dark.png', 'dark')):
        write(os.path.join(T, f), light_picture(res, where, MIX[k])[::-1])
    write(os.path.join(T, 'gear_shadow.png'), shade[::-1])
    obs = meshes(s, ('_bake',)); mats, done, parts = [], {}, []; lights = [_lamp('key', *KEY, .72, .0), _lamp('fill', *FILL, .30, .0), _lamp('follow', (0, -42, 9.75), COLD, .16, 1.1), _lamp('footlights', (0, -1.6, -.05), (1, .22, .14), .2, .3, 9)]
    used = set()

    def tex(n):
        if not n or n not in K['tex']:
            return ''
        f = n.replace('.tex', '.png').replace(' ', '_'); (f in used) or (used.add(f), write(os.path.join(T, f), K['tex'][n])); return f
    for (room, mat), (o, lit) in obs.items():
        if mat not in done:
            done[mat] = True
            if mat in M:
                write(os.path.join(T, mat + '.png'), (M[mat] * np.array([*[OUT.get(mat, 1)] * 3, 1])).astype('u1'))
            if mat in GLOWS:
                mats.append(material(mat, diffuse=mat + '.png', cull=False))
            elif room == 'Gear':
                g = next((v['materials'][mat + '.mat'] for v in K['parts'].values() if mat + '.mat' in v['materials']), None) or {}
                mats.append(material(mat, env='gear', lit=True, ambient=[.25, .235, .225], ambientDark=[.09, .085, .09], lights=lights, diffuse=mat + '.png' if mat in M else tex(g.get('diffuse')), normal=tex(g.get('normal')), specularMap=tex(g.get('specular')), emissive=tex(g.get('emissive')), reflects=bool(g.get('environ_map')) or 'chrome' in mat or 'rims' in mat or mat == 'ac_30_black_stand',
                                     specular=[round(x, 4) for x in g.get('specular_rgb', (0, 0, 0))], power=g.get('specular_power', 10), rim=[round(x * .5, 4) for x in g.get('rim_rgb', (0, 0, 0))], rimPower=g.get('rim_power', 4), perPixel=True, cull=mat not in BOTH and bool(g.get('cull', True))))
            else:
                mats.append(material(mat, diffuse=mat + '.png', baked=True, cull=mat not in BOTH, cut=.5 if mat in CUTS else 0, repeat=mat not in ('beans', 'door', 'fretwork')))
            bpy.data.materials.new(mat)
        g = o.get('room') == 'Gear' and next((v['materials'][mat + '.mat'] for v in K['parts'].values() if mat + '.mat' in v['materials']), None)
        if g and not g.get('diffuse'):                                 # plain colours go into the corners, as everywhere
            c = np.tile(np.array([*[min(1, x) for x in g['color'][:3]], 1.0], 'f'), len(o.data.loops)); o.data.color_attributes[0].data.foreach_set('color_srgb', c)
        u = o.data.uv_layers.new(name='Light'); u.data.foreach_set('uv', light_uv(lit, where, turn, size).astype('f').ravel()); o.data.materials.clear(); o.data.materials.append(bpy.data.materials[mat]); o.name = '%s - %s' % (room, mat); parts.append({'name': o.name, 'room': room, 'tris': sum(len(p.vertices) - 2 for p in o.data.polygons)})
    x0, y0, x1, y1 = SHADE; me = bpy.data.meshes.new('Gear - gear_shadow'); n = 12; X, Y = np.meshgrid(np.linspace(x0, x1, n), np.linspace(y0, y1, n)); me.from_pydata([(a, b, .0035) for a, b in zip(X.ravel(), Y.ravel())], [], [(i * n + j, i * n + j + 1, i * n + j + n + 1, i * n + j + n) for i in range(n - 1) for j in range(n - 1)])
    u = me.uv_layers.new(name='UVMap'); u.data.foreach_set('uv', np.array([((me.vertices[l.vertex_index].co.x - x0) / (x1 - x0), (me.vertices[l.vertex_index].co.y - y0) / (y1 - y0)) for l in me.loops], 'f').ravel()); me.uv_layers.new(name='Light'); a = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER'); a.data.foreach_set('color_srgb', np.ones(4 * len(me.loops), 'f')); o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); bpy.data.materials.new('gear_shadow'); me.materials.append(bpy.data.materials['gear_shadow']); obs[('Gear', 'gear_shadow')] = (o, None); mats.append(material('gear_shadow', diffuse='gear_shadow.png', blend=3, repeat=False)); parts.append({'name': o.name, 'room': 'Gear', 'tris': 242})
    fbx(os.path.join(folder, 'set.fbx'), [o for o, _ in obs.values()])
    beam = lambda name, a, b, length, top, bottom, c, lens=0, tint=(1, .96, .88), dark=0: {'name': name, 'lens': 'spot_lens', 'pos': U(a), 'dir': [round(float(x), 4) for x in np.array([-1, 1, -1]) * _way(a, b)[[0, 2, 1]]], 'length': length, 'top': top, 'bottom': bottom, 'size': lens, 'offset': 0, 'color': [c * x for x in tint], 'dark': [dark * x for x in tint]}
    look = lambda name, sat, mul, add: dict({'name': name}, **{k: [round(mul[i] * (sat * (i == j) + (1 - sat) * w), 4) for j, w in enumerate((.30, .59, .11))] + [add[i]] for i, k in enumerate('rgb')})
    way = lambda a, b: [round(float(x), 4) for x in np.array([-1, 1, -1]) * _way(a, b)[[0, 2, 1]]]; on = {'ambient': [.30, .28, .26], 'lights': [{'color': [.72, .68, .62], 'dir': way(KEY[0], (0, 1, 1))}, {'color': [.34, .29, .24], 'dir': way(FILL[0], (0, 1, 1))}]}
    man = {'measured': True, 'venue': 'abc', 'cube': 'reflection.bytes', 'cubeSize': 32, 'cubeMips': 2, 'materials': mats, 'parts': parts, 'filmed': False, 'slideFrames': 20, 'slideSeconds': 2.0, 'slides': [], 'lookNames': [], 'light': 'light.png', 'lightDark': 'light_dark.png',
           'lamps': [beam('follow %d' % i, *f, 46.0, .15, 2.4, .2, 0, (.34, .68, 1), .2) for i, f in enumerate(FOLLOW)] + [beam('film lamp %d' % i, (q * 9.85, -.55, 2.38), (q * 10.6, -20, 4.0), 14.0, .2, 4.0, .17, .42, (.86, .95, 1)) for i, q in enumerate(SIDES)],
           'beam': tex('beam_fog02_nomip.tex'), 'lensTex': tex('spot_lens.tex'), 'lensTex01': '', 'people': [dict({'name': n}, **on) for n in ('john', 'paul', 'george', 'ringo')] + [{'name': 'crowd', 'ambient': [.17, .14, .12], 'lights': [{'color': [.26, .22, .18], 'dir': way((0, 2, 4), (0, -14, 0))}]}],
           'looks': [look('abc_film', .64, (.84, .82, .84), (.052, .048, .09)), look('abc_bw', 0, (1.08, 1.08, 1.08), (.01, .01, .012))], 'flares': [{'pos': U((q * 9.8, -.75, 2.4)), 'size': [.035, .035], 'tex': tex('Lamp_Flare.tex'), 'color': [.16, .16, .16], 'tight': -1} for q in SIDES] + [{'pos': U(a), 'size': [w, w], 'tex': tex('Lamp_Flare.tex'), 'color': [x * k for x in c], 'dir': way(a, b), 'tight': 1} for a, b in FOLLOW for w, c, k in ((1.5, (.26, .68, 1), .042), (.09, (.8, .92, 1), .14))],
           'setups': [{'spots': [{'name': n, 'pos': U((*p, z)), 'dir': [0, 0, 1]} for n, p, z in (('paul', (-1.6, -.1), 0), ('george', (-.8, -.05), 0), ('john', (1.2, -.2), 0), ('ringo', (DRUMS[0] - .1, DRUMS[1] + .55), .85))]}]}
    json.dump(man, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1); log('%d objects, %d materials, %d triangles' % (len(parts), len(mats), sum(p['tris'] for p in parts))); return man, obs


def crowd(s, baked, source, folder, share=.9, real=420, seed=4):
    """The girls of the Ed Sullivan Theater in these seats (Beatles: Rock Band; `source` is that venue's export). Each in the light that falls on her seat"""
    import struct
    b = open(os.path.join(source, 'crowd.bytes'), 'rb').read(); w, h, n = struct.unpack_from('<iii', b); o = 12
    for _ in range(n):
        nv, nt, _s = struct.unpack_from('<iii', b, o); o += 12 + nv * 56 + nt * 12
    k = struct.unpack_from('<i', b, o)[0]; end = o + 4 + k * 48; r = np.random.default_rng(seed); res, where, turn = baked; L = sum(res[k] * v for k, v in MIX['bright'].items()); size = L.shape[0]; lit = np.array([(c, u, v) for c, u, v in s.where]); uv = light_uv(lit, where, turn, size) * size
    got = np.stack([L[np.clip(uv[:, 1].astype(int) + d, 0, size - 1), np.clip(uv[:, 0].astype(int) + e, 0, size - 1)] for d in (-1, 0, 1) for e in (-1, 0, 1)]).mean(0); rows = []; order = np.argsort([-p[1] for p in s.plan])
    was_ = np.frombuffer(b, np.dtype([('m', '<i4'), ('f', '<f4', 11)]), k, o + 4)['f']; hair = [was_[was_[:, 5] == g][:, 8:] for g in range(8)]      # the colours the game gives each of the 8 girls: hair, or a blouse
    lamps = [(near3(a), _way(a, b), w, math.cos(math.radians(c / 2)), k, m) for a, b, w, c, k, m in FILM]
    def film(x, y, z):                                                 # on a face turned to the stage, which the level sheet doesn't see
        e = 0
        for p, way, w, c, soft, m in lamps:
            d = np.array([x, y, z + 1.2]) - p; l = np.linalg.norm(d); k = np.clip((float(d @ way) / l - c) / ((1 - c) * soft), 0, 1); e += w / (4 * np.pi ** 2) / l ** 2 * k * k * (3 - 2 * k) * math.exp(-max(0, l - 5) / m)
        return e * MIX['bright']['film'] * np.array([1, .95, .88])
    for i in order:
        x, y, z, bank = s.plan[i]
        if r.random() > share:
            continue
        c = np.clip(got[i] + film(x, y, z) * r.uniform(.45, 1.15), 0, 3); c = float((np.where(c > 1, 1 + np.log(np.maximum(c, 1)) * .5, c) ** (1 / 2.2)).mean()) * r.uniform(.85, 1.12); g = int(r.integers(8)); stand = .0
        rows.append(struct.pack('<i11f', g * 2 + 1, -(x + r.uniform(-.05, .05)), z + stand, -(y + .14 + r.uniform(-.04, .06)), float(math.atan2(-x * .25, -y) * .5 * 0 + r.uniform(-.25, .25) + math.atan((x) / max(4, 3 - y)) * .8), float(r.random() < .5), g, r.uniform(.9, 1.03), (0.0 if len(rows) < real else 2.0) + min(1.6, c * 1.25), *[float(q) for q in hair[g][r.integers(len(hair[g]))]]))
    open(os.path.join(folder, 'crowd.bytes'), 'wb').write(b[:o] + struct.pack('<i', len(rows)) + b''.join(rows) + b[end:]); was = json.load(open(os.path.join(source, 'manifest.json')))['crowds'][0]; import shutil; shutil.copy(os.path.join(source, 'Textures', 'people.png'), os.path.join(folder, 'Textures', 'people.png'))
    m = json.load(open(os.path.join(folder, 'manifest.json'))); m['crowds'] = [dict(was, people=len(rows), mood=2, ambient=[.62, .6, .6], ambientDark=[.17, .165, .17], color=[.5, .47, .42], dark=[.12, .12, .13], dir=[0, -.25, .97])]; json.dump(m, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1); return len(rows)


def collect(tbrb, gdrb, file, log=print):
    """Reads the pieces out of both games, once, in Blender with the Milo Toolset. tbrb: the folder with char and world; gdrb: the one with world"""
    import bpy
    from . import unity_avatar as ua
    c = ua._core(); mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer'); S = os.path.join(tbrb, 'world', 'shared'); gen = lambda *p: os.path.join(*p[:-1], 'gen', p[-1] + '.milo_xbox')
    want = {n: (gen(S, 'amps', n), None) for n in ('ac_30_black',)}; want['drum_sullivan'] = (gen(tbrb, 'char', 'instrument', 'drum_sullivan'), None); D = os.path.join(tbrb, 'world', 'dreamscape')
    want['sullivan'] = (gen(tbrb, 'world', 'sullivan', 'sullivan'), ('mic_stand_sullivan', 'mic_sullivan')); want['space01'] = (gen(D, 'performancespace01', 'performancespace01'), ('curtain_normal',)); want['space02'] = (gen(D, 'performancespace02', 'performancespace02'), ('vox_ac_100_body_01', 'stage_curtain'))
    want['fox'] = (gen(gdrb, 'world', 'twentyfirst', 'twentyfirst_geom'), ('Balcony_Front',)); want['light_cannon'] = (gen(gdrb, 'world', 'shared', 'props', 'lightrig', 'light_cannon'), None); parts, tex = {}, {}
    for key, (path, names) in want.items():
        hx = c.read_milo_set(path); got = []
        for m in hx['meshes']:
            b = str(m[0]).replace('.mesh', '').strip()
            if names is not None and b not in names or b.startswith('bone_') or b in [g['name'] for g in got]:
                continue
            o = mi.build_mesh_object(bpy.context, mi.parse_mesh_entry(m[1], str(m[0])), None, key); me = o.data; me.calc_loop_triangles(); tl = np.array([t.loops[:] for t in me.loop_triangles]).reshape(-1, 3); uv = me.uv_layers[0].data
            got.append({'name': b, 'co': np.array([v.co[:] for v in me.vertices], 'f'), 'tri': np.array([t.vertices[:] for t in me.loop_triangles], 'i4').reshape(-1, 3), 'uv': np.array([uv[i].uv[:] for i in tl.ravel()], 'f').reshape(-1, 3, 2), 'n': np.array([me.corner_normals[i].vector[:] for i in tl.ravel()], 'f').reshape(-1, 3, 3), 'props': {k: str(v)[:200] for k, v in o.items()}}); bpy.data.objects.remove(o)
        ms = {n: ti.parse_mat(ch, n) for n, ch in hx['mats'].items()}; parts[key] = {'meshes': got, 'materials': ms}; used = {v.get(x) for v in ms.values() for x in ('diffuse', 'normal', 'specular', 'emissive')}
        for n, d in hx['texs'].items():
            if n not in tex and (n in used or key == 'space01'):
                try:
                    t = ti.parse_tex(d, n); a = np.asarray(ti.decode_normal(t, True) if t['encoding'] == ti.ENC_ATI2 else ti.decode_rgba(t)).astype('f'); tex[n] = np.clip(a if a.max() > 1.001 else a * 255, 0, 255).astype('u1')
                except Exception as x:
                    log('  no picture %s: %s' % (n, x))
    pickle.dump({'parts': parts, 'tex': tex}, open(file, 'wb'), 4)
