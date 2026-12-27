"""The 39 green screens of the dreamscapes and the two of Come Together, for Unity (unity/TBRBGreenBuilder.cs).

Each is a little scene that hangs on the game's live camera, so it's locked to the screen. Here it's written out in that camera's
own space, with one looping timeline worked out from the game's own triggers and animations. How they work: context/GREEN-SCREENS.md

    export_green(root, folder)      root: the folder that holds world/
"""
import json
import math
import os
import re
import shutil
import struct

from . import unity_avatar as ua
from . import unity_dancer
from .unity_world import light

FILM = '@film'                                                         # the picture a scene's second camera makes
SIZE = .01                                                             # Unity units an inch. Only a small camera ever sees it
BEAT = .5                                                              # seconds. Songs drive some of it by the beat; 120 a minute here
PER_SECOND = {0: 30.0, 1: 480 / BEAT, 2: 30.0, 3: 1 / BEAT, 4: 30.0}   # an animation's rate: frames a second, or a beat
HOLDS = ('Mesh', 'Group', 'Trans', 'ParticleSys', 'Light', 'Cam')
STARTS = {'Mesh': 21, 'Light': 21, 'Cam': 21, 'Group': 33, 'Trans': 17, 'ParticleSys': 46}

# What plays, and for how long: (seconds, [triggers fired together]). In the game the songs do this. Anything not named here plays
# its start trigger, then each of its own looks in turn
CUES = {
    'cloudy': [(19, ['ns_start'])],
    'vines01': [(4, ['ns_start', 'vines_all_grow', 'color02'])] + [(4, [x]) for x in ('color03', 'color04', 'color05', 'color06', 'color01')] + [(2, ['vines_all_shrink', 'color02'])],
    'russr': [(4, ['ns_start', 'background']), (9, ['skycircle']), (6, ['textin']), (8, ['raycircle']), (8, ['girls01']), (6, ['gear']), (9, ['plane']), (5, ['flickers']), (6, ['skycircle01']), (6, ['flickers01']), (6, ['motion'])],
    'rhelter': [(60, ['color_cycle'])],
    'kaleido01': [(30, ['ns_start', 'band'])],
    'kaleido02': [(60, ['ns_start', 'cycle_slow'])],
    'rkaleido03': [(10, [x]) for x in ('red', 'yellow', 'teal', 'purple')],
    'lucykaleido': [(12, ['ns_start', 'lucy_cut_01', 'stars']), (12, ['lucy_cut_02', 'rainbow']), (12, ['lucy_cut_03', 'madness'])],
    'withinkaleido': [(8, ['ns_start', 'kaleid_mandala_blue']), (8, ['kaleid_mandala_orange']), (8, ['kaleid_nebula_blue']), (8, ['kaleid_nebula_red']), (8, ['kaleid_nebula_soundwave']), (8, ['kaleid_nebula_rift'])],
    'whitebackground': [(8, ['ns_start', 'white'])] + [(8, [x]) for x in ('yellow', 'green', 'red', 'purple')],
    'moire03': [(12, ['ns_start', 'waves_spin', 'red']), (12, ['waves_tunnel_center', 'blue']), (12, ['waves_tunnel_pan_down', 'green']), (12, ['waves_spin', 'purple'])],
    'projection': [(20, ['ns_start', 'color_spots']), (20, ['stripes01']), (20, ['stripes02'])],
    'projectionbird': [(20, ['ns_start', 'white', 'lights_on']), (20, ['black'])],
    'herecomesthesun01': [(45, ['ns_start']), (35, ['trippy_transition']), (10, ['<trippy_transition'])],
    'releanor': [(90, ['ns_start'])],
    'dotpaths01': [(6, ['dots_01']), (6, ['dots_02']), (5, ['dots_03'])],
    'flowersgrow01': [(30, ['ns_start', 'flowers_grow']), (3, ['flowers_shrink'])],
    'birdwallpaper': [(20, ['ns_start'])],
    'birds': [(15, ['ns_start', 'deepblue07']), (15, ['green07']), (15, ['green03']), (15, ['black11'])],
    'fireworks01': [(20, ['fireworks'])],
    'fireworks02': [(10, ['ns_start', 'fireworks', 'fireworks_black']), (6, ['fireworks_blue']), (6, ['fireworks_pink']), (6, ['fireworks_yellow'])],
}

# Come Together's backdrops aren't with the others: Studio Two itself fades into them (dreamscape/abbeyroad01wallfade). The first is its stripes and spots in
# the order of the song's second half, the second the plain white it has behind "hold you in his armchair"
FADES = {'cometogether': [(8, ['ctanim04']), (9, ['ctanim02']), (5, ['ctanim08']), (4, ['ctanim03']), (5, ['ctdee03']), (9, ['ctdee01']), (9, ['ctdee02']), (9, ['ctdee01'])],
         'cometogether2': [(10, ['cometogether_contrastgrey'])]}
CUES.update(FADES)
# With them everybody and everything in the room turns to ink (Char_colors.anim and color_BW_highconstrast.anim, their last frame): hue, saturation, lightness,
# contrast, brightness, then the levels. And the film over all of it: the song slides from the first of a pair to the second. (how far along it is here)
INK = (0, -100, 20, 100, 0, 0, 0, 0, .6314, .6314, .6314, 0, 0, 0, .0706, .0706, .0863)
FILM_OVER = {'cometogether': ('film_sepia_ink2.pp', 'film_sepia_inksat01.pp', .6), 'cometogether2': ('film_b+w_dark.pp', 'film_b+w_dark.pp', 0)}
BLENDS = {'kBlendDest': 0, 'kBlendSrc': 1, 'kBlendAdd': 2, 'kBlendSrcAlpha': 3, 'kBlendSrcAlphaAdd': 4, 'kBlendSubtract': 5, 'kBlendMultiply': 6}


class Reader:
    def __init__(self, b, o=0):
        self.b, self.o = b, o

    def f(self, n=1):
        v = struct.unpack_from('>%df' % n, self.b, self.o); self.o += 4 * n
        return v if n > 1 else v[0]

    def i(self):
        v, = struct.unpack_from('>I', self.b, self.o); self.o += 4
        return v

    def flag(self):
        self.o += 1
        return bool(self.b[self.o - 1])

    def s(self):
        n = self.i()
        if n > 200 or self.o + n > len(self.b):
            raise ValueError('not a name')
        self.o += n
        return self.b[self.o - n:self.o].decode('latin1')


def trans(kind, ch):
    """the Trans inside an entry: (local 12 floats, constraint, parent, where it ends)"""
    for at in [STARTS[kind]] + list(range(8, 80)):
        try:
            if struct.unpack_from('>I', ch, at - 4)[0] != 9 and not (kind == 'Trans' and at == 17):
                continue
            r = Reader(ch, at); local = r.f(12); r.f(12)
            if max(abs(v) for v in local[:9]) < 1e-6 or max(abs(v) for v in local) > 1e7:
                continue
            con = r.i(); r.s(); r.flag(); parent = r.s()
            if con < 10:
                return local, con, parent, r.o
        except (struct.error, ValueError, IndexError):
            continue
    return None


def swap(v):
    return (v[0], v[2], v[1])


def split(l):
    """a game matrix (rows = axes) as Unity's place, turn (x y z w) and size. The two spaces differ by swapping y and z"""
    from mathutils import Matrix
    m = Matrix(((l[0], l[3], l[6], l[9]), (l[1], l[4], l[7], l[10]), (l[2], l[5], l[8], l[11]), (0, 0, 0, 1)))
    s = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); m = s @ m @ s; p = m.translation; a = m.to_3x3()
    k = [a.col[i].length for i in range(3)]
    if a.determinant() < 0:                                            # mirrored: the game turns its third axis over, which is Unity's second
        k[1] = -k[1]
    q = Matrix([[a[r][i] / (k[i] or 1) for i in range(3)] for r in range(3)]).to_quaternion()
    return [round(x * SIZE, 6) for x in p], [round(x, 6) for x in (q.x, q.y, q.z, q.w)], [round(x, 6) for x in k]


def turn(q):
    """a game quaternion (x y z w) in Unity"""
    return (-q[0], -q[2], -q[1], q[3])


def plain_mesh(ch):
    """the older kind of mesh: 80 bytes a corner"""
    import numpy as np
    for m in re.finditer(rb'\x00\x00\x00(.)([ -~]+?\.mesh)\x00\x00\x00.\x00\x00\x00.\x00', ch, re.S):
        o = m.end(); n, = struct.unpack_from('>I', ch, o) if o + 5 < len(ch) else (0,)
        if len(m.group(2)) != m.group(1)[0] or not 0 < n < 60000 or ch[o + 4] or o + 9 + 80 * n > len(ch):
            continue
        v = np.frombuffer(ch, '>f4', 20 * n, o + 5).reshape(n, 20).astype('f'); o += 5 + 80 * n; t, = struct.unpack_from('>I', ch, o)
        if not t or o + 4 + 6 * t > len(ch):
            continue
        f = np.frombuffer(ch, '>u2', 3 * t, o + 4).reshape(t, 3).astype(int)
        if f.max() < n:
            return v[:, :3], v[:, 4:7], v[:, 12:14], v[:, 8:12], f
    return None


def mesh_mat(ch, start):
    m = re.compile(rb'\x00\x00\x00([\x05-\x60])([ -~]+?\.mat)').search(ch, start)
    return m.group(2).decode() if m and len(m.group(2)) == m.group(1)[0] else ''


def particles(ch, at):
    r = Reader(ch, at); p = {}
    p['life'] = r.f(2); p['heightRatio'] = r.f(); p['low'] = r.f(3); p['high'] = r.f(3); p['speed'] = r.f(2); p['pitch'] = r.f(2); p['yaw'] = r.f(2); p['rate'] = r.f(2)
    p['burst'] = r.i(); p['burstEvery'] = r.f(2); p['burstPeak'] = r.f(2); p['burstLength'] = r.f(2)
    p['size'] = r.f(2); p['grow'] = r.f(2); p['c0'] = r.f(4); p['c1'] = r.f(4); p['e0'] = r.f(4); p['e1'] = r.f(4)
    r.s(); p['force'] = r.f(3); p['mat'] = r.s(); p['type'] = r.i(); p['growRatio'], p['shrinkRatio'], p['midRatio'] = r.f(3); p['m0'] = r.f(4); p['m1'] = r.f(4); p['max'] = r.i()
    p['bubblePeriod'] = r.f(2); p['bubbleSize'] = r.f(2); p['bubble'] = r.flag(); p['turns'] = r.flag(); p['spin'] = r.f(2); p['spinDrag'] = r.f(); p['spinBoth'] = r.flag(); p['drag'] = r.f()
    r.f(4); p['align'] = r.flag(); p['stretch'] = r.flag(); r.flag(); p['stretchBy'] = r.f(); r.flag(); p['relative'] = r.f(); r.s(); p['from'] = r.s()
    return p


def mat_anim(ch):
    """{'color': [(rgba, frame)], 'alpha', 'move', 'scale', 'turn', 'tex'}, the material, and whose keys it uses"""
    r = Reader(ch, 17); r.i(); r.f(); r.i(); mat = r.s(); owner = r.s()
    keys = lambda n: [(r.f(n) if n > 1 else (r.f(),), r.f()) for _ in range(r.i())]
    d = {'color': keys(4), 'alpha': keys(1), 'move': keys(3), 'scale': keys(3), 'turn': keys(3)}
    d['tex'] = [(r.s(), r.f()) for _ in range(r.i())]
    return mat, owner, d


def trans_anim(ch):
    r = Reader(ch, 17); r.i(); r.f(); r.i(); who = r.s()
    rot = [(r.f(4), r.f()) for _ in range(r.i())]; pos = [(r.f(3), r.f()) for _ in range(r.i())]; owner = r.s(); spline = r.flag(); r.flag(); sca = [(r.f(3), r.f()) for _ in range(r.i())]
    return who, owner, {'rotation': rot, 'position': pos, 'scale': sca}


def trigger(ch):
    """what an EventTrigger does: anims [(name, rate, start, end, period, type, scale, delay)], shows, hides"""
    r = Reader(ch); r.i(); r.i(); r.s(); r.flag(); r.s()
    for _ in range(r.i()):
        r.s()
    anims = []
    for _ in range(r.i()):
        n = r.s(); r.f(); delay = r.f(); r.flag(); r.flag(); rate = r.i(); a, b, period = r.f(3); kind = r.s(); anims.append((n, rate, a, b, period, kind, r.f(), delay))
    for _ in range(r.i()):
        r.s()
    shows = [r.s() for _ in range(r.i())]; hides = []
    for _ in range(r.i()):
        hides.append((r.s(), r.f()))
    return anims, shows, hides


def mesh_anim(ch):
    """a mesh whose corners move (the vines' leaves): the mesh, whose keys, [(corners, frame)]"""
    r = Reader(ch, 17); r.i(); r.f(); r.i(); who = r.s(); keys = []
    for _ in range(r.i()):
        n = r.i(); v = r.f(3 * n); keys.append((v, r.f()))
    return who, keys


def adjust(ch):
    """an Environ's own colour settings: [hue, saturation, lightness, contrast, brightness, then the levels: in from, in to, out from,
    out to, each r g b], or None"""
    m = re.search(rb'[ -~]{1,80}\.env\x01\x00{4}', ch[40:])
    if not m or 40 + m.end() + 68 > len(ch):
        return None
    o = 40 + m.end() + 48; v = list(struct.unpack_from('>5f', ch, o))
    return v + ([x for k in range(4) for x in struct.unpack_from('>3f', ch, o + 20 + 16 * k)] if o + 84 <= len(ch) else [0, 0, 0, 1, 1, 1, 0, 0, 0, 1, 1, 1])


def colour_matrix(h, s, l, c, b, *levels):
    """the game's sum for them (RndColorXfm): 3 rows for a row vector, and what's added"""
    import numpy as np
    M, v = np.eye(3), np.zeros(3)
    def then(m, a=(0, 0, 0)):
        nonlocal M, v
        M, v = M @ m, v @ m + np.array(a, float)
    x = np.zeros((3, 3)); a = (abs(h) - 120 if abs(h) >= 120 else abs(h)) / 120 * math.pi / 2; co, si = math.cos(a), math.sin(a)
    d, p, q = (0, co, si) if h >= 120 else (co, si, 0) if h > 0 else (0, si, co) if h <= -120 else (co, 0, si) if h < 0 else (1, 0, 0)
    for i in range(3):
        x[i][i] = d; x[(i + 1) % 3][i] = p; x[(i + 2) % 3][i] = q
    then(x); k = s / 100; k = k + 1 if k > 0 else 1 + k * .6666666; x = np.full((3, 3), (1 - k) / 2); np.fill_diagonal(x, k); then(x)
    k = l / 100; then(np.eye(3) * (1 - k if k >= 0 else 1 + k), [k if k >= 0 else 0] * 3)
    k = c / 100; k = 1 / (1 - k * .9921875) if k > 0 else 1 + k * .992126; then(np.eye(3) * k, [.5 - .5 * k] * 3)
    then(np.eye(3), [b / 200] * 3)
    if levels:
        q = np.array(levels, float).reshape(4, 3); d = q[1] - q[0]; k = np.where(np.abs(d) > 1e-6, (q[3] - q[2]) / np.where(np.abs(d) > 1e-6, d, 1), 1)      # from the same to the same: nothing
        then(np.diag(k), np.where(np.abs(d) > 1e-6, q[2] - k * q[0], 0))
    return [round(float(x), 5) for x in M.flatten()] + [round(float(x), 5) for x in v]


def value(keys, f, step, mix):
    if f <= keys[0][1] or len(keys) == 1:
        return keys[0][0]
    for (a, fa), (b, fb) in zip(keys, keys[1:]):
        if fa <= f < fb:
            return a if step else mix(a, b, (f - fa) / (fb - fa))
    return keys[-1][0]


def lerp(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def slerp(a, b, u):
    from mathutils import Quaternion as Q
    p, q = Q((a[3], *a[:3])), Q((b[3], *b[:3])); r = p.slerp(q, u)
    return (r.x, r.y, r.z, r.w)


class Play:
    """one animation running: which frame it is on at a time"""
    def __init__(self, t0, rate, a, b, period, kind, scale):
        if scale < 0:                                                  # from the end to the start at minus speed is forwards again: the clouds
            a, b, scale = b, a, -scale
        self.t0, self.a, self.b, self.kind = t0, a, b, kind
        fps = PER_SECOND.get(rate, 30.0) * (scale or 1)
        unit = 1.0 if rate in (0, 2, 4) else BEAT
        self.long = abs(b - a) / fps if not period else period * unit
        if kind == 'loop' and abs(b - a) <= 1.01 and self.long < .1:   # a loop of one frame: the game's way to stand still
            self.b, self.long = a, 0.0

    def frame(self, t):
        if self.long <= 1e-6:
            return self.b if self.kind != 'loop' else self.a
        u = (t - self.t0) / self.long
        if self.kind == 'loop':
            u = u % 1.0
        elif self.kind == 'shuttle':
            u = u % 2.0; u = 2 - u if u > 1 else u
        return self.a + (self.b - self.a) * min(1.0, max(0.0, u))

    def times(self, frames, until):
        """when it passes these frames, up to a time"""
        if self.long <= 1e-6 or self.a == self.b:
            return []
        us = sorted((f - self.a) / (self.b - self.a) for f in frames if min(self.a, self.b) - 1e-6 <= f <= max(self.a, self.b) + 1e-6)
        out, n = [], 0
        while self.t0 + n * self.long < until and n < 4000:
            for u in us:
                t = self.t0 + (n + (1 - u if self.kind == 'shuttle' and n % 2 else u)) * self.long
                if t < until:
                    out.append(t)
            if self.kind == 'loop':                                    # the jump back
                out += [self.t0 + (n + 1) * self.long - 1e-3, self.t0 + (n + 1) * self.long]
            n += 1
            if self.kind not in ('loop', 'shuttle'):
                break
        return [t for t in out if t < until]


def turns(b, a, n, v):
    """n times the turn from a to b, and then v"""
    from mathutils import Quaternion as Q
    q = lambda x: Q((x[3], *x[:3])).normalized(); d = q(b) @ q(a).inverted(); w = q(v)
    for _ in range(n):
        w = (d @ w).normalized()
    return (w.x, w.y, w.z, w.w)


def bend_to(a, b, u, v):
    """v, with u of the turn that takes b back to a"""
    from mathutils import Quaternion as Q
    q = lambda x: Q((x[3], *x[:3])).normalized(); w = Q().slerp(q(a) @ q(b).inverted(), min(1.0, max(0.0, u))) @ q(v)
    return (w.x, w.y, w.z, w.w)


def root_of(b, end):
    """where the whole scene hangs in front of the camera: the directory's own Trans, before its first entry"""
    for q in range(0, end - 130):
        if b[q:q + 4] != b'\0\0\0\x09':
            continue
        f = struct.unpack_from('>24f', b, q + 4)
        if all(v == v and abs(v) < 1e6 for v in f) and all(.2 < sum(x * x for x in f[i:i + 3]) < 30 for i in (0, 3, 6)):
            return f[:12]
    return (1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0)


def inner_scenes(b):
    """the little scenes inside a scene, each a whole file of its own: {name: its bytes}"""
    out = {}
    for m in re.finditer(rb'\x00\x00\x00\x19\x00\x00\x00\x06RndDir(....)', b, re.S):
        n, = struct.unpack('>I', m.group(1)); out[b[m.end():m.end() + n].decode('latin1')] = b[m.start():]
    return out


def scene(c, mi, ti, path, tx, blob, log, within=None):
    """within: for a little scene that another camera films: (how long, [Play] for all its animations, or None for its own start, and to take
    only some things out of a whole set: their names, and the camera that films them or None)"""
    import numpy as np
    from mathutils import Matrix, Vector
    name = os.path.basename(path).split('.')[0]
    hx = c.read_milo_set(path); w = c._SetMilo(c.milo_unpack(open(path, 'rb').read())); top = w.directory(); ents = [e for e in top.entries if id(e) in w.spans]
    inner = inner_scenes(bytes(w.b)); cut = [w.spans[id(e)] for e in ents if e.type == 'Character' or e.type == 'RndDir' and e.name in inner]; ents = [e for e in ents if not any(a < w.spans[id(e)][0] < z for a, z in cut)]      # theirs isn't ours, and nor are a filmed dancer's parts
    raw = lambda e: (lambda b: b[:-4] if b.endswith(b'\xad\xde\xad\xde') else b)(bytes(w.b[slice(*w.spans[id(e)])]))
    by = {e.name: e for e in ents}
    for k in ('groups', 'masks', 'triggers', 'propanims'):
        if cut and hx.get(k):
            hx[k] = {n: v for n, v in hx[k].items() if n in by}
    for e in ents:
        if cut and e.type == 'EventTrigger':
            hx['triggers'][e.name] = raw(e)                            # both can have an ns_start
    nodes, ix, info = [], {}, {}
    for e in ents:
        if e.type in HOLDS and e.name not in info:
            t = trans(e.type, raw(e))
            if t:
                info[e.name] = (e, t)

    info[name] = (None, (root_of(bytes(w.b), min(w.spans[id(e)][0] for e in ents)), 0, '', 0))        # what hangs on the scene itself
    filmed = {x.decode() for e in ents if e.type == 'TexRenderer' for x in re.findall(rb'[\w .-]+\.tex', raw(e))}        # pictures another camera makes

    def node(n, deep=0):
        if n not in info or deep > 30:
            return -1
        if n not in ix:
            l, con, parent, _ = info[n][1]; p = node(parent, deep + 1) if parent != n else -1; q = split(l); ix[n] = len(nodes)
            nodes.append({'name': n, 'parent': p, 'pos': q[0], 'rot': q[1], 'size': q[2], 'faces': con in (2, 5, 6, 7, 8)})
        return ix[n]

    def world(n):
        l, _, parent, _ = info[n][1]; m = Matrix(((l[0], l[3], l[6], l[9]), (l[1], l[4], l[7], l[10]), (l[2], l[5], l[8], l[11]), (0, 0, 0, 1)))
        return world(parent) @ m if parent in info and parent != n else m

    # lights and environs, in camera space
    env, lit = {}, {}
    for (kind, n), ch in (hx.get('fx') or {}).items():
        if kind == 'Light' and n in info:
            L = light(c, ch); W = world(n); L['at'] = W.translation; L['way'] = (W.to_3x3() @ Vector((0, 1, 0))).normalized(); lit[n] = L
        elif kind == 'Environ':
            env[n] = c._lk_env(ch); env[n]['set'] = adjust(ch)
    for L in lit.values():
        if L['owner'] in lit:
            L['color'] = lit[L['owner']]['color']
    groups = {g: list(dict.fromkeys(v)) for g, v in hx['groups'].items()}
    first = min(w.spans[id(e)][0] for e in ents); own = [x for x in re.findall(rb'[ -~]{1,60}\.env', bytes(w.b)[max(0, first - 240):first])]; own = own[-1].decode() if own else ''      # the whole scene's light, for what is in no group
    env_of = {}
    for g, ch in (hx.get('group_chunks') or {}).items():
        n = next((n for n in env if struct.pack('>I', len(n)) + n.encode() in ch), None)
        if n:
            env_of[g] = n

    # what is drawn, in the game's order: loose things and groups by their own order, a group's things in its list's
    masks = hx.get('masks') or {}
    order, shown = {}, {}
    for n, (e, t) in info.items():
        if e and e.type in ('Mesh', 'Group', 'ParticleSys'):
            ch = raw(e); r = Reader(ch, t[3]); r.i(); shown[n] = r.flag(); r.f(4); order[n] = r.f()
    for n, m in masks.items():
        order[n] = m['order']; shown[n] = m['showing']
    inside = {x for g, v in groups.items() for x in v if x in order and not (g in info and x == info[g][1][2])}
    seq, holders = [], {}

    def walk(n, up):
        if n in up:
            return
        if n in groups and n in order and n in by and by[n].type == 'Group':
            for x in groups[n]:
                if x in order and x != info[n][1][2]:
                    walk(x, up + [n])
        elif n not in holders:
            holders[n] = up; seq.append(n)
    far = lambda n: -world(n).translation.y if n in info and by.get(n) is not None and by[n].type == 'Mesh' else 0.0
    for n in sorted((n for n in order if n not in inside), key=lambda n: (order[n], far(n))):        # loose things of one order: the farthest first
        walk(n, [])

    keep = within[2] if within and len(within) > 2 else None
    if keep:
        seq = [n for n in seq if n in keep]
    mats, mat_ix = [], {}

    def material(n, en, extra=None):
        """a material in the light of an environ (extra: a mask's colour and place, or another picture)"""
        key = (n, en, json.dumps(extra, sort_keys=True) if extra else '')
        if key in mat_ix:
            return mat_ix[key]
        ch = hx['mats'].get(n); k = c._lk_mat(c.plain_mat(ch)) if ch else {'blend': 3, 'color': (1, 1, 1, 1), 'env': False, 'prelit': False, 'cut': False, 'cut_at': 0, 'gen': 0, 'repeat': False, 'uv': (1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0), 'tex': '', 'cull': False}
        z = struct.unpack_from('>I', c.plain_mat(ch), 39)[0] if ch else 0
        pic = (extra or {}).get('tex') or k['tex']; uv = k['uv'] if k['gen'] in (1, 4) else (1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0)
        s = ti.parse_mat(ch, n) if ch else {}
        m = {'name': n, 'env': en if k['env'] else '', 'blend': k['blend'], 'color': [round(x, 5) for x in k['color']], 'tex': picture(pic), 'z': z, 'cull': bool(k['cull']), 'cut': k['cut_at'] if k['cut'] else 0, 'prelit': k['prelit'],
             'repeat': bool(k['repeat']), 'uv': [round(x, 5) for x in (uv[0], uv[1], uv[3], uv[4])], 'move': [round(uv[9], 5), round(uv[10], 5)], 'pixel': bool(s.get('per_pixel_lit')), 'tint': (extra or {}).get('tint', [1, 1, 1, 1]), 'ambient': [1, 1, 1], 'adjust': [], 'lights': []}
        if pic in dancer:
            m['flip'] = dancer[pic]
        E = env.get(en) if k['env'] else None
        if (extra or {}).get('bits'):                                  # bits in the air have only their own colour, and the light's: the birds, the sun
            m['color'] = [1, 1, 1, 1]; m['bits'] = True
        if E:
            m['adjust'] = colour_matrix(*E['set']) if E['set'] else []
            m['ambient'] = [round(x, 4) for x in (env.get(E['owner']) or E)['ambient']]; names = [x for x in E['lights'] if x in lit and lit[x]['type'] in (0, 1, 2)][:3]
            m['lights'] = [{'name': x, 'type': lit[x]['type'], 'pos': [round(v * SIZE, 5) for v in swap(lit[x]['at'])], 'dir': [round(v, 5) for v in swap(lit[x]['way'])], 'color': [round(v, 4) for v in lit[x]['color']],
                            'range': round(lit[x]['range'] * SIZE, 5), 'fall': round(lit[x]['fall'] * SIZE, 5)} for x in names]
        mat_ix[key] = len(mats); mats.append(m)
        return mat_ix[key]

    parsed = {}; dancer = {}
    if name in unity_dancer.CLIPS and 'renderlady.tex' in filmed and not within:
        flip = unity_dancer.film(c, os.path.abspath(os.path.join(os.path.dirname(path), *['..'] * 5)), name, bytes(w.b), os.path.join(tx.folder, 'dancer.png'), log)
        if flip:
            dancer['renderlady.tex'] = flip; tx.files.add('dancer.png')

    def picture(t):
        if t in dancer:
            return 'dancer.png'
        if t in filmed and inner:
            return FILM
        if not t or t not in hx['texs']:
            return ''
        if t not in parsed:
            try:
                parsed[t] = ti.parse_tex(hx['texs'][t], t)
            except Exception as x:
                log('  %s: no picture %s: %s' % (name, t, x)); parsed[t] = None
        return tx.write(parsed, t, normal=False) if parsed[t] else ''

    chunks = {m[0]: m for m in hx['meshes']}

    def geometry(n, seen=()):
        ch = chunks[n][1]
        try:
            d = mi.parse_mesh_entry(ch, n); v = d['verts']; f = np.array(d['faces'])
            if not len(v) or not len(f):
                raise ValueError('empty')
            nn = next((k for k in ('normal', 'no', 'n') if k in v[0]), None)
            return np.array([q['co'] for q in v], 'f'), np.array([q[nn] for q in v], 'f') if nn else None, np.array([(q['uv'][0], 1 - q['uv'][1]) for q in v], 'f'), None, f
        except Exception:
            g = plain_mesh(ch)
            if g is None and chunks[n][3] and chunks[n][3] != n and chunks[n][3] in chunks and n not in seen:
                return geometry(chunks[n][3], seen + (n,))             # it borrows another one's shape
            return g

    bends = {}
    for e in ents:
        if e.type == 'MeshAnim':
            who, ks = mesh_anim(raw(e)); bends[who] = (e.name, ks)
    draws, left = [], []
    def layers(mn):
        """a material and the ones the game paints over it (next_pass)"""
        out = []
        while mn and mn not in out and len(out) < 4:
            out.append(mn); mn = (ti.parse_mat(hx['mats'][mn], mn).get('next_pass') or '') if mn in hx['mats'] else ''
        return out
    for i, n in enumerate(seq):
        up = holders[n]; en = next((env_of[g] for g in reversed(up) if g in env_of), own if own in env else '')
        if n in masks:
            m = masks[n]
            draws.append({'name': n, 'kind': 'mask', 'node': -1, 'mat': material(m['mat'], en, {'tint': [round(x, 5) for x in m['color']] if m['mat'] not in hx['mats'] else [1, 1, 1, 1]}), 'rect': [round(x, 5) for x in m['rect']], 'groups': up, 'shown': shown[n], 'verts': 0, 'at': 0, 'tris': 0, 'behind': m['order'] < 0})
            continue
        e, t = info[n]; ch = raw(e); d = {'name': n, 'node': node(n), 'groups': up, 'shown': shown[n], 'behind': True}
        if e.type == 'ParticleSys':
            try:
                p = particles(ch, t[3] + 25)
            except (struct.error, ValueError) as x:
                left.append('%s (%s)' % (n, x)); continue
            p = {k: ([round(float(x), 5) for x in v] if isinstance(v, tuple) else round(v, 5) if isinstance(v, float) else v) for k, v in p.items()}
            if p['from'] in info:
                node(p['from'])
            draws.append(dict(d, kind='part', mat=material(p['mat'], en, {'bits': True}), part=p, verts=0, at=0, tris=0)); continue
        if filmed and not inner and hx['mats'].get(mesh_mat(ch, t[3])) and c._lk_mat(c.plain_mat(hx['mats'][mesh_mat(ch, t[3])]))['tex'] in filmed - set(dancer):
            left.append(n + ' (needs a camera of its own)'); continue
        g = geometry(n)
        if g is None:
            left.append(n); continue
        P, N, T, C, F = g
        a, b, k = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
        if N is None:
            fn = np.cross(b - a, k - a); N = np.zeros_like(P)
            for j in range(3):
                np.add.at(N, F[:, j], fn)
            N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        if C is None:
            C = np.ones((len(P), 4), 'f')
        mn = mesh_mat(ch, t[3]); hide = 0
        if hx['mats'].get(mn) and c._lk_mat(c.plain_mat(hx['mats'][mn]))['cull'] and (N @ N.T if len(N) < 3000 else N[:3000] @ N[:3000].T).min() < -.5:
            hide = 2 if np.einsum('ij,ij->i', np.cross(b - a, k - a), N[F[:, 0]]).sum() < 0 else 1       # a solid thing's far side isn't drawn. Unity's Cull, and swapping y and z turns the corners round
        of = n if n in bends else chunks[n][3] if chunks[n][3] in bends else ''; Q = P
        if of and len(bends[of][1]) > 1 and len(bends[of][1][0][0]) == 3 * len(P):       # P: the first shape, Q: the last
            P, Q = (np.array(bends[of][1][j][0], 'f').reshape(-1, 3) for j in (0, -1)); d['bends'] = bends[of][0]; d['bendFrames'] = [bends[of][1][0][1], bends[of][1][-1][1]]
        V = np.concatenate([P[:, [0, 2, 1]] * SIZE, N[:, [0, 2, 1]], T, C, Q[:, [0, 2, 1]] * SIZE], 1).astype('<f4')
        draws += [dict(d, kind='mesh', hide=hide, mat=material(x, en), verts=len(P), at=len(blob), tris=len(F)) for x in layers(mn) or ['']]; blob += V.tobytes() + F.astype('<u2').tobytes()
        if len(blob) % 4:
            blob += b'\0\0'

    # ---- the timeline
    anims = {}
    for n, ks in hx['propanims'].items():
        anims[n] = [(what, prop, [(k if isinstance(k, (tuple, list, str, bool)) else (float(k),), f) for k, f in keys if k is not None], 'Step' in str(mode) or prop in ('showing', 'blend')) for what, prop, _, keys, mode in ks if keys]
        # a picture's turn (in degrees here) and size come one number at a time: put together, they are the same thing as a MatAnim's
        for mat in {x[0] for x in anims[n] if x[1] in ('tex_xfm yaw', 'tex_xfm x_scale', 'tex_xfm y_scale') and x[0] in hx['mats']}:
            got = {x[1]: x for x in anims[n] if x[0] == mat}; k = c._lk_mat(c.plain_mat(hx['mats'][mat]))['uv']; was = (math.hypot(k[0], k[1]), math.hypot(k[3], k[4]))
            yaw = got.get('tex_xfm yaw'); sx, sy = got.get('tex_xfm x_scale'), got.get('tex_xfm y_scale')
            fs = sorted({f for x in (sx, sy) if x for _, f in x[2]}) or [0.0]; size = lambda x, i, f: value(x[2], f, False, lerp)[0] if x else was[i]
            if yaw and (len({v for v, _ in yaw[2]}) > 1 or abs(yaw[2][0][0][0]) > .01):
                anims[n].append((mat, 'tex turn', [((0.0, 0.0, math.radians(v[0])), f) for v, f in yaw[2]], yaw[3]))
            if sx or sy or yaw:
                anims[n].append((mat, 'tex scale', [((size(sx, 0, f), size(sy, 1, f), 1.0), f) for f in fs], False))
    owned = {}
    for e in ents:
        try:
            if e.type == 'MatAnim':
                mat, owner, d = mat_anim(raw(e)); owned[e.name] = (mat, owner, d)
            elif e.type == 'TransAnim':
                who, owner, d = trans_anim(raw(e)); owned[e.name] = (who, owner, d)
        except (struct.error, ValueError) as x:
            log('  %s: %s not read (%s)' % (name, e.name, x))
    for n, (who, owner, d) in owned.items():
        d = owned[owner][2] if owner in owned else d
        anims[n] = [(who, {'move': 'tex move', 'scale': 'tex scale', 'turn': 'tex turn', 'tex': 'diffuse_tex'}.get(k, k), keys, k == 'tex') for k, keys in d.items() if keys]
    trig = {}
    for n, ch in hx['triggers'].items():
        try:
            trig[n[:-5]] = trigger(ch)
        except (struct.error, ValueError, IndexError):
            log('  %s: trigger %s not read' % (name, n))
    cues = CUES.get(name)
    if not cues:
        own = [n for n in trig if n != 'ns_start' and not re.search(r'char|off$|hide|_out|spot|BW', n)]
        looks = {}
        for n in own:                                                  # black01 to black11 are one look in eleven shades
            looks.setdefault(re.sub(r'\d+$', '', n), n)
        own = list(looks.values()) if len(looks) > 1 else own
        cues = [(12, ['ns_start'])] if not own else [(10, (['ns_start'] if i == 0 else []) + [n]) for i, n in enumerate(own[:8])]
    if within:
        cues = [(within[0], [] if within[1] or keep else ['ns_start'])]
    films = []                                                         # (from when, which little scene, how it plays)
    runs, shows, now = [], {}, 0.0                                     # runs: (when, anim, Play)

    def start(n, p, seen=()):
        if n in anims:
            was = next((r[2] for r in reversed(runs) if r[1] == n), None)
            if not (was and p.kind == was.kind == 'loop' and (p.a, p.b, p.long) == (was.a, was.b, was.long)):      # it's turning already, so it just goes on
                runs.append((now, n, p))
        elif n in inner:
            films.append((now, n, p))
        elif n in groups and n not in seen:
            for x in anim_groups.get(n, ()):
                start(x, p, seen + (n,))
    anim_groups = {}
    for g, ch in (hx.get('group_chunks') or {}).items():
        anim_groups[g] = [x.decode() for x in re.findall(rb'[\w .-]+\.(?:anim|mnm|tnm)', ch) if x.decode() in anims]
    for p in (within[1] if within else None) or []:
        runs += [(0.0, n, p) for n in anims]
    for long, names in cues:
        for n in names:
            back = n.startswith('<'); n = n.lstrip('<')                 # <name: that trigger, played backwards
            if n not in trig:
                continue
            a, on, hide = trig[n]; a = [(q[0], q[1], q[3], q[2], *q[4:]) for q in a] if back else a
            for an, rate, f0, f1, period, kind, scale, delay in a:
                start(an, Play(now + delay * (1 if rate in (0, 2, 4) else BEAT), rate, f0, f1, period, kind, scale))
            for x in on:
                shows.setdefault(x, []).append((now, True))
            for x, wait in hide:
                shows.setdefault(x, []).append((now + wait, False))
        now += long
    total = now
    # one look all the way: long enough for its slowest turn, and every loop a little faster or slower, so that they all end together
    loops = [p for t0, _, p in runs if p.kind == 'loop' and p.long > .2 and p.a != p.b]
    if len(cues) == 1 and not within and any(abs(total / p.long - round(total / p.long)) > .02 for p in loops):
        total *= max(1, math.ceil(min(100, max(60, max(p.long for p in loops))) / total))
    for t0, _, p in runs:
        if t0 == 0 and p.kind in ('loop', 'shuttle') and p.long > .2 and p.a != p.b:
            two = 2 if p.kind == 'shuttle' else 1; n = round(total / p.long / two); p.fit = total / max(1, n) / two; p.long = p.fit if n else p.long
    tracks = {}
    for i, (t0, n, p) in enumerate(runs):
        for what, prop, keys, step in anims[n]:
            tracks.setdefault((what, prop), []).append((t0, p, keys, step))
    lines = []
    for (what, prop), segs in tracks.items():
        out = []; segs.sort(key=lambda s: s[0]); spin = prop == 'rotation' and len(segs[0][2][0][0]) == 4
        slide = prop in ('tex move', 'tex_xfm x', 'tex_xfm y') and what in hx['mats'] and bool(c._lk_mat(c.plain_mat(hx['mats'][what]))['repeat']); twist = prop in ('tex turn', 'tex_xfm yaw')
        if not (spin or slide or twist) and len(segs) == 1 and hasattr(segs[0][1], 'fit'):
            segs[0][1].long = segs[0][1].fit                           # colours and the like have to come round to where they began
        for j, (t0, p, keys, step) in enumerate(segs):
            end = segs[j + 1][0] if j + 1 < len(segs) else total
            if end <= t0:
                continue
            if slide:                                                  # a jump by a whole picture isn't seen, so it's left out and the picture just goes on
                off, on = tuple(0.0 for _ in keys[0][0]), [keys[0]]
                for (v0, f0), (v1, f1) in zip(keys, keys[1:]):
                    gap = tuple(x - y for x, y in zip(v0, v1)); jump = f1 - f0 < 1e-3 and any(abs(x) > .5 for x in gap) and all(abs(x - round(x)) < 2e-3 for x in gap)
                    off = tuple(x + y for x, y in zip(off, gap)) if jump else off
                    if not jump:
                        on.append((tuple(x + y for x, y in zip(v1, off)), f1))
                keys = on
            quat = prop == 'rotation' and len(keys[0][0]) == 4; mix = slerp if quat else lerp
            marks = [f for _, f in keys]
            if quat:
                marks = sorted({f0 + (f1 - f0) * s / 6 for f0, f1 in zip(marks, marks[1:]) for s in range(7)} | set(marks))
            twice = [f0 for f0, f1 in zip(marks, marks[1:]) if f1 - f0 < 1e-3]      # two keys on one frame: a jump, so just before it counts too
            ts = sorted({t0, max(t0, p.t0), end - 1e-3, *[t for t in p.times(marks, end) if t >= t0], *[t - 1e-3 for t in p.times(twice, end) if t - 1e-3 > t0]})
            if not step and isinstance(keys[0][0], (tuple, list)) or prop == 'showing':
                pass
            for t in ts:
                f = p.frame(max(t, p.t0)); v = value(keys, f + (1e-4 if step else 0), step or isinstance(keys[0][0], (str, bool)), mix)
                if p.kind == 'loop' and p.long > 1e-6 and p.a != p.b and (spin or slide or twist):
                    n = int(max(0.0, t - p.t0) / p.long + 1e-7); a, b = (value(keys, x, False, mix) for x in (p.a, p.b))       # round again from where it is, not from where it began
                    v = turns(b, a, n, v) if spin else tuple(x + (z - y) * n for x, y, z in zip(v, a, b))
                out.append((round(t, 4), v))
        if len(segs) == 1 and segs[0][1].kind == 'loop' and len(out) > 1 and segs[0][0] == 0 and (spin or slide or twist):
            # and by the end it has to look the way it did at the start: the last bit is spread over the whole time
            a, b = out[0][1], out[-1][1]; whole = 2 * math.pi if twist else 1.0
            if spin:
                out = [(t, bend_to(a, b, t / total, v)) for t, v in out]
            else:
                off = [round((y - x) / whole) * whole - (y - x) for x, y in zip(a, b)]; out = [(t, tuple(x + o * t / total for x, o in zip(v, off))) for t, v in out]
        if spin:                                                       # q and -q are the same turn, but not on the way between two keys
            for i in range(1, len(out)):
                if sum(x * y for x, y in zip(out[i - 1][1], out[i][1])) < 0:
                    out[i] = (out[i][0], tuple(-x for x in out[i][1]))
        if out:
            lines.append((what, prop, out, any(s[3] for s in segs) or isinstance(out[0][1], (str, bool))))
    lens = None
    for e in ents:
        if e.type == 'TexRenderer' and inner:
            ch = raw(e); cam = next(n for n in info if n.endswith('.cam') and n.encode() in ch); lens = math.degrees(struct.unpack_from('>f', raw(by[cam]), info[cam][1][3] + 8)[0])
            films = films or [(0.0, n, None) for n in inner if n.encode() in ch]
    eye = None
    if keep and within[3]:
        W = world(within[3]); lens = math.degrees(struct.unpack_from('>f', raw(by[within[3]]), info[within[3]][1][3] + 8)[0]); R3 = W.to_3x3()
        eye = {'pos': [round(x * SIZE, 5) for x in swap(W.translation)], 'dir': [round(x, 5) for x in swap(R3 @ Vector((0, 1, 0)))], 'up': [round(x, 5) for x in swap(R3 @ Vector((0, 0, 1)))], 'lens': round(lens, 3)}
    return {'eye': eye, 'films': [] if keep else films, 'inner': inner, 'lens': lens, 'name': name, 'long': round(total, 3), 'nodes': nodes, 'mats': mats, 'draws': draws, 'left': left, 'lines': lines, 'shows': shows, 'env': env, 'material': material, 'picture': picture, 'owner_mat': lambda i: mats[i]['name'], 'lit': lit}


def finish(s, log):
    """turns the timeline into plain numbers on plain things: {'on': 'node' | 'mat' | 'draw', 'ix', 'what', 'step', 'keys': [t, v...]}"""
    out, mats, draws = [], s['mats'], s['draws']; place = {n['name']: i for i, n in enumerate(s['nodes'])}
    mixed = lambda t, v: [round(x, 5) for x in (t, *v)]
    lines = s['lines']
    seen_by = lambda n: [i for i, d in enumerate(draws) if d['name'] == n]
    # another picture or material: a second copy of the thing with it on, and only one of them shows
    swaps = {}
    for what, prop, keys, _ in lines:
        if prop in ('diffuse_tex', 'mat', 'material'):
            hit = [i for i, m in enumerate(mats) if m['name'] == what] if prop == 'diffuse_tex' else None
            for i, d in list(enumerate(draws)):
                if d.get('twin') is not None or (hit is not None and d['mat'] not in hit) or (hit is None and d['name'] != what):
                    continue
                m0 = mats[d['mat']]; pictures = list(dict.fromkeys(str(v) for _, v in keys))
                for v in pictures:
                    if prop == 'diffuse_tex':
                        mi_ = s['material'](m0['name'], m0['env'] or d.get('env', ''), dict({'tex': v, 'tint': m0['tint']}, **({'bits': True} if d['kind'] == 'part' else {})))
                    else:
                        mi_ = s['material'](v, m0['env'], {'tint': m0['tint']})
                    twin = dict(d, mat=mi_, twin=i); draws.append(twin); swaps.setdefault(len(draws) - 1, (keys, v))
                swaps[i] = (keys, None)
    # shown or not: its own switch and every group's it is in, from animations and triggers
    switch = {}
    for what, prop, keys, _ in lines:
        if prop == 'showing':
            switch.setdefault(what, []).extend((t, bool(v[0]) if isinstance(v, (tuple, list)) else bool(v)) for t, v in keys)
    for what, ev in s['shows'].items():
        switch.setdefault(what, []).extend(ev)
    for v in switch.values():
        v.sort(key=lambda x: x[0])
    shown0 = s['shown0']
    for i, d in enumerate(draws):
        names = [d['name']] + list(d['groups']); times = sorted({0.0} | {t for n in names for t, _ in switch.get(n, ())} | ({t for t, _ in swaps[i][0]} if i in swaps else set()))
        keys = []
        for t in times:
            on = all(next((v for a, v in reversed(switch.get(n, [])) if a <= t + 1e-6), shown0.get(n, True)) for n in names)
            if i in swaps:
                on = on and swaps[i][1] is not None and swaps[i][1] == str(next((v for a, v in reversed(swaps[i][0]) if a <= t + 1e-6), swaps[i][0][0][1]))
            if not keys or keys[-1][1] != on:
                keys.append((t, on))
        d['shown'] = keys[0][1]
        if len(keys) > 1:
            out.append({'on': 'draw', 'ix': i, 'what': 'shown', 'step': True, 'size': 1, 'keys': [x for t, v in keys for x in (round(t, 4), float(v))]})
    unknown = set(); names5 = ('hue', 'saturation', 'lightness', 'contrast', 'brightness', 'in_lo', 'in_hi', 'out_lo', 'out_hi'); done5 = set()
    for d in draws:
        if d.get('bends'):
            k = next((x for x in lines if x[0] == d['bends'] and x[1] == 'frame'), None); a, b = d['bendFrames']; i = draws.index(d); g = lambda f: round(min(1, max(0, (f - a) / max(b - a, 1e-6))), 5)
            d['bend'] = g(k[2][0][1][0]) if k else 1
            if k:
                out.append({'on': 'draw', 'ix': i, 'what': 'bend', 'step': False, 'size': 1, 'keys': [x for t, v in k[2] for x in (round(t, 5), g(v[0]))]})
    for what, prop, keys, step in lines:
        if prop == 'frame':
            continue
        if prop in names5 and what in s['env']:
            hits = [i for i, m in enumerate(mats) if m['env'] == what]
            if hits and what not in done5:
                done5.add(what); all5 = {p: k for w, p, k, _ in lines if w == what and p in names5}; base = s['env'][what]['set'] or [0] * 5 + [0] * 3 + [1] * 3 + [0] * 3 + [1] * 3; ts = sorted({t for k in all5.values() for t, _ in k}); many = []
                for a, b in zip(ts, ts[1:]):
                    n = max(1, min(24, int((b - a) / .1))); many += [a + (b - a) * j / n for j in range(n)]
                many.append(ts[-1]); row = []
                for t in many:
                    now = [x for j, p in enumerate(names5) for x in ((base[j:j + 1] if j < 5 else base[5 + (j - 5) * 3:8 + (j - 5) * 3]) if p not in all5 else value([(v, x) for x, v in all5[p]], t, False, lerp)[:1 if j < 5 else 3])]; row += [round(t, 5)] + colour_matrix(*now)
                for i in hits:
                    out.append({'on': 'mat', 'ix': i, 'what': 'adjust', 'step': False, 'size': 12, 'keys': row}); mats[i]['adjust'] = row[1:13]
            continue
        if prop == 'blend':                                            # one for the whole loop: no scene changes it as it plays
            k = keys[0][1]; k = k[0] if isinstance(k, (tuple, list)) else k
            for m in mats:
                if m['name'] == what:
                    m['blend'] = BLENDS.get(k, m['blend'])
            continue
        if prop in ('showing', 'diffuse_tex', 'mat', 'material'):
            continue
        if what in place and prop in ('position', 'rotation', 'scale'):
            f = {'position': lambda v: [x * SIZE for x in swap(v)], 'rotation': turn, 'scale': swap}[prop]
            if prop == 'rotation' and len(keys[0][1]) == 3:
                unknown.add('%s %s' % (what, prop)); continue
            out.append({'on': 'node', 'ix': place[what], 'what': prop, 'step': step, 'size': 4 if prop == 'rotation' else 3, 'keys': [x for t, v in keys for x in mixed(t, f(v))]}); continue
        hits = [i for i, m in enumerate(mats) if m['name'] == what and not (m.get('bits') and prop in ('color', 'alpha'))]; mask = [d['mat'] for d in draws if d['name'] == what and d['kind'] == 'mask']; envs = [i for i, m in enumerate(mats) if m['env'] and m['env'] == what]
        lamps = [(i, j) for i, m in enumerate(mats) for j, l in enumerate(m['lights']) if l['name'] == what]
        parts = [i for i, d in enumerate(draws) if d['name'] == what and d['kind'] == 'part']
        put = lambda i, w, n, f: out.append({'on': 'mat', 'ix': i, 'what': w, 'step': step, 'size': n, 'keys': [x for t, v in keys for x in mixed(t, f(v))]})
        done = True
        if hits and prop == 'color':
            [put(i, 'color', 3, lambda v: v[:3]) for i in hits]
        elif hits and prop == 'alpha':
            [put(i, 'alpha', 1, lambda v: v[:1]) for i in hits]
        elif hits and prop in ('tex move', 'tex_xfm x', 'tex_xfm y'):
            for i in hits:
                a = {'tex move': None, 'tex_xfm x': 'moveX', 'tex_xfm y': 'moveY'}[prop]
                put(i, a, 1, lambda v: v[:1]) if a else put(i, 'move', 2, lambda v: v[:2])
        elif hits and prop in ('tex turn', 'tex scale'):
            k = next((x for x in lines if x[0] == what and x[1] == ('tex scale' if prop == 'tex turn' else 'tex turn')), None)
            if prop == 'tex scale' and k:
                continue                                               # done together with the turning
            at = lambda ks, t, d: next((v for a, v in reversed(ks) if a <= t + 1e-6), d) if ks else d
            def turned(v, t):
                a = v[2] if prop == 'tex turn' else 0; q = at(k[2], t, (1, 1, 1)) if prop == 'tex turn' and k else v if prop == 'tex scale' else (1, 1, 1)
                return (math.cos(a) * q[0], math.sin(a) * q[0], -math.sin(a) * q[1], math.cos(a) * q[1])
            for i in hits:
                many = []
                for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
                    n = max(1, int(abs(v1[2] - v0[2]) / .15)) if t1 - t0 > .002 else 1
                    many += [(t0 + (t1 - t0) * j / n, lerp(v0, v1, j / n)) for j in range(n)]
                many.append(keys[-1])
                out.append({'on': 'mat', 'ix': i, 'what': 'uv', 'step': step, 'size': 4, 'keys': [x for t, v in many for x in mixed(t, turned(v, t))]})
        elif mask and prop == 'color':
            [put(i, 'tint', 3, lambda v: v[:3]) for i in mask if not mats[i]['name']]
        elif mask and prop == 'alpha':
            [put(i, 'tintA', 1, lambda v: v[:1]) for i in mask if not mats[i]['name']]
        elif envs and prop == 'ambient_color':
            [put(i, 'ambient', 3, lambda v: v[:3]) for i in envs]
        elif lamps and prop == 'color':
            [put(i, 'light%d' % j, 3, lambda v: v[:3]) for i, j in lamps]
        elif parts and prop in ('emit_rate', 'emit_rate x', 'emit_rate y'):
            for i in parts:
                out.append({'on': 'draw', 'ix': i, 'what': prop.replace(' ', ''), 'step': step, 'size': len(keys[0][1]), 'keys': [x for t, v in keys for x in mixed(t, v)]})
        else:
            done = False
        if not done and not re.match(r'(george|john|paul|ringo|char|band)', what) and 'tex_xfm' not in prop:
            unknown.add('%s: %s' % (what, prop))
    for i, d in enumerate(draws):
        d['groups'] = []; d['order'] = d.get('twin', i) if d.get('twin') is not None else i; d.pop('twin', None)
    return {'name': s['name'], 'long': s['long'], 'nodes': s['nodes'], 'mats': mats, 'draws': draws, 'tracks': out}, unknown


ROW = 28                                                               # numbers a particle, see particles_over


def at_time(keys, n, t, step=False):
    """a track's value at a time. keys: t, n values, t, n values..."""
    k = n + 1; lo, hi = 0, len(keys) // k - 1
    while lo < hi:
        m = (lo + hi + 1) // 2; lo, hi = (m, hi) if keys[m * k] <= t + 1e-6 else (lo, m - 1)
    a = keys[lo * k + 1:lo * k + k]
    if step or lo == len(keys) // k - 1 or t < keys[lo * k]:
        return a
    b = keys[(lo + 1) * k + 1:(lo + 1) * k + k]; u = (t - keys[lo * k]) / max(keys[(lo + 1) * k] - keys[lo * k], 1e-6)
    return [x + (y - x) * u for x, y in zip(a, b)]


def particles_over(s, tracks, d, ix, shapes):
    """every particle a system lets go of in one loop, by the game's rules. A row: born (seconds), lives (frames), place, speed (a frame),
    size, how much it grows, angle, turn a frame, grows until, shrinks from, middle colour at, 0, then its three colours"""
    import random
    from mathutils import Matrix, Quaternion, Vector
    p = d['part']; rnd = random.Random(ix * 7 + 1); long = s.get('partLong') or s['long']; rows = []; R = lambda v: rnd.uniform(v[0], v[1])
    moving = {(t['ix'], t['what']): t for t in tracks if t['on'] == 'node'}; rate = {t['what']: t for t in tracks if t['on'] == 'draw' and t['ix'] == ix and 'rate' in t['what']}

    def world(i, t):
        n = s['nodes'][i]; g = lambda w, k, z: at_time(moving[(i, w)]['keys'], z, t) if (i, w) in moving else n[k]
        q = g('rotation', 'rot', 4); m = Matrix.LocRotScale(Vector(g('position', 'pos', 3)), Quaternion((q[3], *q[:3])).normalized(), Vector(g('scale', 'size', 3)))
        return world(n['parent'], t) @ m if n['parent'] >= 0 else m
    still = not any((i, w) in moving for i in range(len(s['nodes'])) for w in ('position', 'rotation', 'scale')); W = world(d['node'], 0)
    shape = shapes.get(p['from']); count = 0.0; alive = []; warm = min(long, max(p['life']) / 30)
    per = p['rate']
    for f in range(int((long + warm) * 30)):
        t = f / 30 - warm; tt = t % long; r = list(per)
        if 'emit_rate' in rate:
            r = at_time(rate['emit_rate']['keys'], rate['emit_rate']['size'], tt); r = r * 2 if len(r) == 1 else r
        for j, w in enumerate(('emit_ratex', 'emit_ratey')):
            if w in rate:
                r[j] = at_time(rate[w]['keys'], 1, tt)[0]
        count += max(0.0, R(r)); alive = [x for x in alive if x > f]
        if count >= 1 and not still:
            W = world(d['node'], tt)
        while count >= 1:
            count -= 1
            if len(alive) >= p['max'] or len(rows) > 24000 * ROW:
                count = 0; break
            life = max(1.0, R(p['life'])); alive.append(f + life); v = Vector((0, 0, 0))
            if shape:
                M = world(p['fromNode'], tt); a, b, c = (Vector(x) for x in shape[rnd.randrange(len(shape))]); u, w_ = rnd.random(), rnd.random(); u, w_ = (1 - u, 1 - w_) if u + w_ > 1 else (u, w_); pos = M @ (a + (b - a) * u + (c - a) * w_)
                v = (M.to_3x3() @ (b - a).cross(c - a)).normalized() * SIZE
            else:
                pos = W @ (Vector(swap([rnd.uniform(*sorted(x)) for x in zip(p['low'], p['high'])])) * SIZE); a, b = R(p['pitch']), R(p['yaw'])
                v = W.to_3x3() @ (Vector(swap((-math.cos(a) * math.sin(b), math.cos(a) * math.cos(b), math.sin(a)))) * SIZE)
            v = v * R(p['speed']); size = R(p['size']); grow = max(R(p['grow']), -size); spin = R(p['spin']) * .0034906587 * (rnd.choice((-1, 1)) if p['spinBoth'] else 1) if p['turns'] else 0
            mix = lambda x, y: [a_ + (b_ - a_) * k for (a_, b_), k in zip(zip(x, y), [rnd.random()] * 3 + [rnd.random()])]
            c0, c1, e = mix(p['c0'], p['c1']), mix(p['m0'], p['m1']), mix(p['e0'], p['e1']); fancy = p['type'] == 1
            if not fancy:
                c1 = [(x + y) / 2 for x, y in zip(c0, e)]
            rows += [t, life, *pos, *v, size * SIZE, grow * SIZE, rnd.uniform(0, 2 * math.pi) if p['turns'] else 0, spin, p['growRatio'] if fancy else 0, p['shrinkRatio'] if fancy else 1, p['midRatio'] if fancy else .5, 0, *c0, *c1, *e]
    M3 = world(d['node'], 0).to_3x3(); d['force'] = [round(x, 6) for x in M3 @ (Vector(swap(p['force'])) * SIZE)]
    return rows


def film(r, k, spans):
    """puts a little scene k into r, on a spot behind the camera where only the second camera looks. spans: when it's the one filmed"""
    if not r.get('filmLens'):
        r['filmNode'] = len(r['nodes']); r['nodes'].append({'name': 'film', 'parent': -1, 'pos': [0, 0, -60], 'rot': [0, 0, 0, 1], 'size': [1, 1, 1], 'faces': False})
    n, m, d, o = len(r['nodes']), len(r['mats']), len(r['draws']), max([x['order'] for x in r['draws']] + [0]) + 1; whole = spans == [(0, r['long'])]; on = lambda t: any(a <= t + 1e-6 < b for a, b in spans); tracks = [dict(t, ix=t['ix'] + {'node': n, 'mat': m, 'draw': d}[t['on']]) for t in k['tracks']]
    r['nodes'] += [dict(x, parent=x['parent'] + n if x['parent'] >= 0 else r['filmNode']) for x in k['nodes']]; r['mats'] += k['mats']
    for i, x in enumerate(k['draws']):
        x = dict(x, node=x['node'] + n if x['node'] >= 0 else r['filmNode'], mat=x['mat'] + m, order=x['order'] + o, film=True); r['draws'].append(x)
        if not whole:                                                  # only up while it's its turn
            t = next((t for t in tracks if t['on'] == 'draw' and t['ix'] == d + i and t['what'] == 'shown'), None); was = t['keys'] if t else [0.0, float(x['shown'])]; tracks = [y for y in tracks if y is not t]
            ts = sorted({0.0, *was[::2], *[v for s in spans for v in s if v < r['long']]}); keys = [v for q in ts for v in (q, float(bool(at_time(was, 1, q, True)[0]) and on(q)))]
            x['shown'] = keys[1] > .5; tracks.append({'on': 'draw', 'ix': d + i, 'what': 'shown', 'step': True, 'size': 1, 'keys': keys})
    r['tracks'] += tracks


def export_green(root, folder, only=None, log=print, inner_of=None, call='films'):
    """inner_of: (a set's file, [(little scene inside it, seconds, [Play])]) makes just those, for the pictures its lamps throw. Instead of a
    little scene's name: (a name to give it, the things to take out of the set, the camera that films them or None)"""
    c = ua._core(); mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer')
    at = os.path.join(root, 'world', 'dreamscape', 'greenscreen', 'scene', 'gen'); os.makedirs(os.path.join(folder, 'Textures'), exist_ok=True)
    tx = ua.Textures(os.path.join(folder, 'Textures'), log); blob = bytearray(); out = []; twice = {}; import tempfile

    def whole(path, within=None):
        hx_ = c.read_milo_set(path); hx_shown = hx_.get('showing') or {}; twice.update({n: bool(ti.parse_mat(ch, n).get('intensify')) for n, ch in hx_['mats'].items()}); s = scene(c, mi, ti, path, tx, blob, log, within)
        s['shown0'] = {d['name']: d['shown'] for d in s['draws']}; s['shown0'].update(hx_shown); r, unknown = finish(s, log); import numpy as np
        shapes = {}; at_node = {q['name']: i for i, q in enumerate(r['nodes'])}
        for d in s['draws']:
            if d['kind'] == 'mesh' and d['tris'] and any(x['kind'] == 'part' and x['part']['from'] == d['name'] for x in s['draws']):
                V = np.frombuffer(bytes(blob[d['at']:d['at'] + 60 * d['verts']]), '<f4').reshape(-1, 15)[:, :3]; F = np.frombuffer(bytes(blob[d['at'] + 60 * d['verts']:d['at'] + 60 * d['verts'] + 6 * d['tris']]), '<u2').reshape(-1, 3); shapes[d['name']] = V[F].tolist()
        same = {}; moves = {t['ix'] for t in r['tracks'] if t['on'] == 'node'}; up = lambda i: i >= 0 and (i in moves or up(r['nodes'][i]['parent']))
        if r['long'] > 45 and not any('rate' in t['what'] for t in r['tracks']) and not any(d['kind'] == 'part' and up(d['node']) for d in r['draws']):
            r['partLong'] = r['long'] / round(r['long'] / 30)           # bits in the air have a shorter loop of their own
        for i, d in enumerate(r['draws']):
            if d['kind'] == 'part':
                d['part']['fromNode'] = at_node.get(d['part']['from'], -1); twin = same.get(d['order'])
                if twin is not None:                                   # the same bits with the next picture on: a bird's wings
                    d.update(at=twin['at'], count=twin['count'], force=twin['force']); continue
                rows = particles_over(r, r['tracks'], d, i, shapes if d['part']['fromNode'] >= 0 else {}); d['at'] = len(blob); d['count'] = len(rows) // ROW; blob.extend(np.array(rows, '<f4').tobytes()); same[d['order']] = d
        r['tracks'] = [t for t in r['tracks'] if 'rate' not in t['what']]
        for j, (t0, n, p) in enumerate(s['films']):                    # what its second camera films
            with tempfile.TemporaryDirectory() as tmp:
                f = os.path.join(tmp, n + '.milo_xbox'); body = s['inner'][n]; open(f, 'wb').write((struct.pack('<5I', 0xCABEDEAF, 2064, 1, len(body), len(body))).ljust(2064, b'\0') + body)
                k, _, _ = whole(f, (r['long'], [p] if p else None))
            film(r, k, [(t0 if j else 0, s['films'][j + 1][0] if j + 1 < len(s['films']) else r['long'])]); r['filmLens'] = round(s['lens'], 4)
        return r, s, unknown
    if inner_of:
        inside = inner_scenes(bytes(c._SetMilo(c.milo_unpack(open(inner_of[0], 'rb').read())).b))
        for n, long, plays in inner_of[1]:
            if isinstance(n, tuple):
                r, s, unknown = whole(inner_of[0], (long, None, n[1], n[2])); r['name'] = n[0]; r['eye'] = s['eye'] or {}; out.append(r); log('  %s: %d draws, %d bits%s' % (n[0], len(r['draws']), sum(d.get('count', 0) for d in r['draws']), '. Not read: ' + ', '.join(s['left']) if s['left'] else ''))
                continue
            with tempfile.TemporaryDirectory() as tmp:
                f = os.path.join(tmp, n + '.milo_xbox'); body = inside[n]; open(f, 'wb').write((struct.pack('<5I', 0xCABEDEAF, 2064, 1, len(body), len(body))).ljust(2064, b'\0') + body)
                r, s, unknown = whole(f, (long, plays)); out.append(r)
            log('  %s: %d draws, %d tracks%s' % (n, len(r['draws']), len(r['tracks']), '. Not used: ' + ', '.join(sorted(unknown)) if unknown else ''))
    fade = os.path.join(root, 'world', 'dreamscape', 'abbeyroad01wallfade', 'gen', 'abbeyroad01wallfade.milo_xbox')
    for f in sorted(os.listdir(at) + ([n + '.milo_xbox' for n in FADES] if os.path.isfile(fade) else [])) if not inner_of else ():
        n = f.split('.')[0]
        if not f.endswith('.milo_xbox') or only and n not in only:
            continue
        if n in FADES:
            with tempfile.TemporaryDirectory() as tmp:
                r, s, unknown = whole(shutil.copy(fade, os.path.join(tmp, f)))
            pp, _ = c.post_effects(root); a, b, u = FILM_OVER[n]; rows = lambda m: [round(m[j * 3 + i], 5) for i in range(3) for j in range(4)]       # for each colour that comes out: how much of each, and what's added
            r['ink'] = rows(colour_matrix(*INK)); r['look'] = rows([x + (y - x) * u for x, y in zip(pp[a]['xfm'], pp[b]['xfm'])])
        else:
            r, s, unknown = whole(os.path.join(at, f))
        out.append(r)
        log('%-16s %5.1f s, %2d nodes, %2d materials, %2d draws, %3d tracks%s%s' % (n, r['long'], len(r['nodes']), len(r['mats']), len(r['draws']), len(r['tracks']), '. Not read: ' + ', '.join(s['left']) if s['left'] else '', '. Not used: ' + ', '.join(sorted(unknown)[:12]) if unknown else ''))
    if inner_of and call == 'films':                                   # 'intensify' doubles a material's colour. (The green screens were matched to pictures without it)
        for r in out:
            for i, m in enumerate(r['mats']):
                ch = twice.get(m['name'])
                if not ch:
                    continue
                m['color'] = [x * 2 for x in m['color'][:3]] + m['color'][3:]
                for t in r['tracks']:
                    if t['on'] == 'mat' and t['ix'] == i and t['what'] == 'color':
                        t['keys'] = [x if j % 4 == 0 else x * 2 for j, x in enumerate(t['keys'])]
    if inner_of and call == 'bits':                                    # the fog hardly shows in the owner's videos of the game; as the file has it, it stands there in grey balls
        for m in (m for r in out for m in r['mats'] if m['name'].startswith('fog_')):
            m['color'] = [1, 1, 1, .35]
    nm = call if inner_of else 'green'; json.dump({'scenes': out}, open(os.path.join(folder, nm + '.json'), 'w')); open(os.path.join(folder, nm + '.bytes'), 'wb').write(blob)
    return out
