"""I Am the Walrus for a VRChat world (unity/Editor/TBRBWalrusBuilder.cs).

    export_walrus(root, folder)      root: the folder that holds world/ and songs/ (or songss/songs/)

Everything in the set but the concrete hangs on the game's live camera, in layers that turn, slide and shine through each other. A world has no
such camera, so the layers are filmed as a fisheye picture (half of everything round you) that a dome shows, mirrored behind you.
What the game's camera sees, the middle of the picture, is left as it is. Further out it's stretched, because the game's layers end there.
"""
import json
import math
import os
import struct

import numpy as np

from . import unity_avatar as ua
from .unity_green import adjust, colour_matrix, mesh_mat, trans
from .unity_world import light

INCH, SIZE, RIM = .0254, .01, 94.0                                     # RIM: how far round the picture reaches, in degrees. A little past half
# the hues of the game's own colour triggers (color.anim: 180 at frame 0 down to -180 at frame 4)
COLOURS = [('Blue', 0.0), ('Green', 180 - 90 * .68), ('Purple', 180 - 90 * 2.7), ('Red', 180 - 90 * 3.7)]
GROUPS = ['clouds.grp', 'waves.grp', 'bullzeye.grp', 'wave_tube.grp', 'pulser_tube.grp', 'walrus_wall.grp']
WILD, FADE, PAN = 1 << 6, 1 << 7, 1 << 8                               # the bullseye's big circle, a slow fade in, the tunnel swinging from side to side
BEAT = 60 / 83.5                                                       # seconds, the song's usual tempo. Drives the dots
# layers that turn: seconds for one keyed turn, and the trigger's speed is in it. (animation, frames)
SPINS = {'waves_01.mesh': ('waves_spin.anim', 600), 'waves_02.mesh': ('waves_spin.anim', 600), 'waves_sun_background.mesh': ('waves_spin.anim', 600),
         'wave_tunnel_01.mesh': ('wave_tunnel_spin.anim', 1800), 'wave_tunnel_02.mesh': ('wave_tunnel_spin.anim', 1800), 'wave_tunnel_sun_background.mesh': ('wave_tunnel_spin.anim', 1800)}
SLIDES = {'clouds_high.mat': (0, -1 / (570 / 30 / .35)), 'clouds_low.mat': (0, -1 / (285 / 30 / .35)), 'black_white_stripe.mat': (0, 5 / 40), 'pulse_tunnel01.mat': (0, 5 / 40)}      # how much of the picture passes a second


def _fades(ch):
    """how far away an Environ's things have faded out completely (inches). They start to at once"""
    at = ch.index(b'.lit') + 4 + 40; return round(next(v for v in (struct.unpack_from('>f', ch, at + k)[0] for k in range(24)) if 100 < v < 5000), 3)


def _dirs(p):
    d = np.linalg.norm(p, axis=1); return d, np.degrees(np.arccos(np.clip(p[:, 1] / np.maximum(d, 1e-6), -1, 1))), np.degrees(np.arctan2(p[:, 0], p[:, 2])) % 360


def _finer(P, T, F, times):
    """every triangle in four, as often as asked: the fisheye bends straight lines"""
    for _ in range(times):
        mid, P, T, out = {}, list(P), list(T), []

        def m(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                mid[k] = len(P); P.append((P[a] + P[b]) / 2); T.append((T[a] + T[b]) / 2)
            return mid[k]
        for a, b, c in F:
            x, y, z = m(a, b), m(b, c), m(c, a); out += [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]
        P, T, F = np.array(P), np.array(T), np.array(out)
    return P, T, F


def _bend(theta, keep, end):
    """further than `keep` degrees from the middle it's stretched, so that what ends at `end` ends at RIM"""
    s = np.clip((theta - keep) / np.maximum(end - keep, 1e-3), 0, None); return theta + (RIM - end) * s * s


def _reach(p, F):
    """where a shape that doesn't turn ends, for each of 360 directions round the middle"""
    a, b, c = p[F[:, 0]], p[F[:, 1]], p[F[:, 2]]; best = np.zeros(360)
    for i in range(13):
        for j in range(13 - i):
            u, v = i / 12, j / 12; _, t, f = _dirs(a * u + b * v + c * (1 - u - v)); np.maximum.at(best, f.astype(int) % 360, t)
    return np.array([min(best[(k + o) % 360] for o in range(-5, 6)) for k in range(360)])


def _clouds(c, mi, hx, raw, local, G, n, lit):
    """The game's cloud sheet is folded, with holes just out of the camera's sight. Here it's a whole sky instead: the same picture, as big in the
    middle, and as bright as the game's sheet is that far from the middle"""
    d = mi.parse_mesh_entry(raw(n), n); v = d['verts']; l = local(n); P, TN, F = _finer(np.array([q['co'] for q in v], float), np.array([(*q['uv'], *q['normal']) for q in v]), np.array(d['faces']), 1)
    W = (P @ l[:3] + l[3]) @ G[:3] + G[3]; N = TN[:, 2:] @ l[:3] @ G[:3]; N /= np.linalg.norm(N, axis=1, keepdims=True); C = lit(W, N); D, t, _ = _dirs(W); bins = np.arange(0, 13, 4)
    prof = np.array([[C[near].mean(), D[near].mean()] if (near := (t >= a) & (t < a + 8)).any() else [np.nan, np.nan] for a in bins]); ok = ~np.isnan(prof[:, 0]); scale = np.linalg.norm(P.max(0) - P.min(0)) / math.sqrt(2)
    th = np.linspace(0, RIM, 40); f = np.arange(64) * 2 * math.pi / 64; TH, FI = [x.ravel() for x in np.meshgrid(th, f, indexing='ij')]; r = np.radians(TH); X = np.stack([np.sin(r) * np.cos(FI), np.cos(r), np.sin(r) * np.sin(FI)], 1); depth = 130.0
    # (no stretching towards the sides: every degree is as many clouds as the last)
    T = np.stack([r * np.cos(FI), -r * np.sin(FI)], 1) * depth / scale + .5; q = [np.interp(TH, bins[ok] + 4, prof[ok, k]) for k in (0, 1)]; q[0] = q[0] * np.interp(TH, (20, 90), (1, .75))
    F = np.array([t_ for i in range(39) for j in range(64) for t_ in ((i * 64 + j, (i + 1) * 64 + j, (i + 1) * 64 + (j + 1) % 64), (i * 64 + j, (i + 1) * 64 + (j + 1) % 64, i * 64 + (j + 1) % 64))])
    return {}, X, T, np.repeat(q[0][:, None], 3, 1), q[1], F


def _effect(d, strips):
    M = d['xfm']; g = [1.0 if d['gradient_map'] == s and d['gradient'][0] else 0.0 for s in strips]
    v = [M[0], M[3], M[6], M[9], M[1], M[4], M[7], M[10], M[2], M[5], M[8], M[11]]
    v += [d['noise'] if d['noise_map'] else 0, d['noise_scale'][0], d['noise_scale'][1], g[0]]
    v += [d['poster'] if d['poster'] > 1 and d['poster_max'] > 0 else 0, 1 if d['kaleido'][0] >= 1 else 0, d['kaleido'][2], g[1]]
    v += [x * max(0, d['bloom']) for x in d['bloom_color'][:3]] + [d['bloom_at']]
    return [round(float(x), 5) for x in v]                             # 24 numbers: 6 vectors for TBRBWalrusLook


def export_walrus(root, folder, log=print):
    from PIL import Image
    c = ua._core(); mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer')
    path = os.path.join(root, 'world', 'dreamscape', 'walrus', 'gen', 'walrus.milo_xbox'); hx = c.read_milo_set(path)
    w = c._SetMilo(c.milo_unpack(open(path, 'rb').read())); top = w.directory(); ents = {e.name: e for e in top.entries if id(e) in w.spans}

    def raw(n):
        b = bytes(w.b[slice(*w.spans[id(ents[n])])]); return b[:-4] if b.endswith(b'\xad\xde\xad\xde') else b
    os.makedirs(os.path.join(folder, 'Textures'), exist_ok=True); tx = ua.Textures(os.path.join(folder, 'Textures'), log); parsed = {}

    def picture(n, texs=None):
        texs = texs or hx['texs']
        if n not in parsed:
            parsed[n] = ti.parse_tex(texs[n], n)
        return tx.write(parsed, n, normal=False)

    local = lambda n: np.array(trans(ents[n].type, raw(n))[0], float).reshape(4, 3)
    lights = {n: light(c, ch) for (t, n), ch in hx['fx'].items() if t == 'Light'}
    env = {n: dict(c._lk_env(ch), set=adjust(ch)) for (t, n), ch in hx['fx'].items() if t == 'Environ'}

    def lit(P, N, E, at):
        """the game works these layers' light out per corner, and stops at 1"""
        a = np.tile(np.array(env[E['owner']]['ambient'], float), (len(P), 1))
        for n in E['lights']:
            L = lights[n]; to = at[n] - P; d = np.linalg.norm(to, axis=1); k = np.clip((to / d[:, None] * N).sum(1), 0, 1) * np.clip((L['range'] - d) / max(L['range'] - L['fall'], 1e-3), 0, 1); a += k[:, None] * np.array(L['color'])
        return np.clip(a, 0, 1)

    blob = bytearray(); backdrops = []

    def put(P, T, C, D, F):
        """place, picture, light, how far from the camera (inches)"""
        at = len(blob); blob.extend(np.concatenate([P[:, [0, 2, 1]], T, C, D[:, None]], 1).astype('<f4').tobytes()); blob.extend(np.asarray(F, '<u4').tobytes())
        return {'at': at, 'verts': len(P), 'tris': len(F)}

    for bit, g in enumerate(GROUPS[:-1]):
        G = local(g); e_name = next(x for x in hx['groups'][g] if x.endswith('.env')) if any(x.endswith('.env') for x in hx['groups'][g]) else ''; E = env[e_name]
        names = [n for n in hx['groups'][g] if n.endswith('.mesh') and hx['showing'].get(n)] or [n for n in hx['groups'][g] if n.endswith('.mesh')]
        shapes = []
        if g == 'clouds.grp':
            layers = []; keep = end = 0
            for n in ('clouds_new_low.mesh', 'clouds_new_top.mesh'):
                L, X, T, C, D, F = _clouds(c, mi, hx, raw, local, G, n, lambda P, N: lit(P, N, E, {x: local(x)[3] @ G[:3] + G[3] for x in E['lights']})); mn = mesh_mat(raw(n), trans('Mesh', raw(n))[3]); m = c._lk_mat(c.plain_mat(hx['mats'][mn]))
                L.update({'name': n[:-5], 'mat': mn[:-4], 'tex': picture(m['tex']), 'blend': m['blend'], 'color': [round(x, 5) for x in m['color']], 'uv': [round(m['uv'][0], 5), round(m['uv'][4], 5), 0, 0], 'slide': list(SLIDES[mn]), 'yaw': 0, 'fade': _fades(raw(e_name)), 'warp': [0, 0], 'spin': 0, 'circle': [], 'beat': 0, 'from': [0, 0, 0], 'fades': False})
                L.update(put(X, T, C, D, F)); layers.append(L)
            backdrops.append({'name': 'clouds', 'layers': layers}); continue
        for n in names:
            ch = raw(n); d = mi.parse_mesh_entry(ch, n); v = d['verts']; P = np.array([q['co'] for q in v], float); N = np.array([q['normal'] for q in v], float); T = np.array([(q['uv'][0], 1 - q['uv'][1]) for q in v]); F = np.array(d['faces'])
            times = 5 if len(P) < 10 else 4 if len(P) < 40 else 1 if len(P) < 500 else 0; TN = np.concatenate([T, N], 1); P, TN, F = _finer(P, TN, F, times); T, N = TN[:, :2], TN[:, 2:]
            l = local(n); shapes.append((n, mesh_mat(ch, trans('Mesh', ch)[3]), P, T, N, F, l))
        cam = lambda P, l: (P @ l[:3] + l[3]) @ G[:3] + G[3]
        at = {x: local(x)[3] @ G[:3] + G[3] for x in E['lights']}
        # turned so that its middle is straight ahead: here there's no camera to frame it off centre
        spun = any(s[0] in SPINS for s in shapes) or g == 'pulser_tube.grp'; mid = cam(shapes[0][2], shapes[0][6]).mean(0) if spun or g == 'bullzeye.grp' else np.array([0, 1.0, 0]); mid /= np.linalg.norm(mid)
        side = np.cross(mid, (0, 0, 1)); side /= np.linalg.norm(side); Q = np.stack([side, mid, np.cross(side, mid)], 1) if spun or g == 'bullzeye.grp' else np.eye(3)       # rows in, x y z out
        keep = 34.0; end = 0; layers = []; face = lambda q: q
        if spun:
            # and turned round to face you, or it would end much sooner on one side
            q = cam(shapes[0][2], shapes[0][6]) @ Q; F = shapes[0][5]; n_ = np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]).sum(0); n_ /= np.linalg.norm(n_); n_ = n_ if n_[1] > 0 else -n_; hub = q.mean(0)
            ax = np.cross(n_, (0, 1, 0)); si, co = np.linalg.norm(ax), n_[1]; ax = ax / max(si, 1e-9); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); T_ = (np.eye(3) + K * si + K @ K * (1 - co)).T
            face = lambda q: (q - hub) @ T_ + hub
            q = face(q); r = _reach(q, F); end = float(r.min()); keep = min(34.0, end * .6)
        for i, (n, mn, P, T, N, F, l) in enumerate(shapes):
            m = c._lk_mat(c.plain_mat(hx['mats'][mn])); W = cam(P, l); WN = N @ l[:3] @ G[:3]; WN /= np.maximum(np.linalg.norm(WN, axis=1, keepdims=True), 1e-9); C = lit(W, WN, E, at); D = np.linalg.norm(W, axis=1); q = face(W @ Q)
            L = {'name': n[:-5], 'mat': mn[:-4], 'tex': picture(m['tex']), 'blend': m['blend'], 'color': [round(x, 5) for x in m['color']], 'uv': [round(m['uv'][0], 5), round(m['uv'][4], 5), round(m['uv'][9], 5), round(m['uv'][10], 5)], 'slide': list(SLIDES.get(mn, (0, 0))),
                 'yaw': 360 / 60 if mn == 'bullzeye_sun_background.mat' else 0, 'fade': _fades(raw(e_name)), 'warp': [0, 0], 'spin': 0, 'circle': [], 'beat': 0, 'from': [0, 0, 0], 'fades': g in ('waves.grp', 'bullzeye.grp')}
            if n in SPINS:
                # it turns about its own middle: the keys as angles, one after the other
                an, frames = SPINS[n]; ks = next(k for a, p, _, k, _ in hx['propanims'][an] if a == n and p == 'rotation'); last = 0; seq = []
                from mathutils import Quaternion as Qt
                first = Qt((ks[0][0][3], *ks[0][0][:3])); prev = first; way = None
                for v_, f in ks:
                    now = Qt((v_[3], *v_[:3])); ax, an_ = (now @ prev.inverted()).to_axis_angle(); an_ = an_ - 2 * math.pi if an_ > math.pi else an_
                    if abs(an_) > 1e-3:
                        ax = np.array(ax) @ G[:3] @ Q; ax /= np.linalg.norm(ax); ax = ax @ T_; last -= math.degrees(an_) * (1 if ax[1] > 0 else -1)       # (minus: Unity's axes are the game's with two swapped)
                    prev = now; seq.append([round(f / 30, 4), round(last, 3)])
                L['spin'] = round(seq[-1][1] / seq[-1][0], 4); L['warp'] = [round(keep, 3), round(end, 3)]; o = face((l[3] @ G[:3] + G[3]) @ Q); L['from'] = [round(float(x) * SIZE, 6) for x in o[[0, 2, 1]]]; X = q
                X = X * SIZE
            elif spun:
                L['warp'] = [round(keep, 3), round(end, 3)]; X = q * SIZE
            elif g == 'bullzeye.grp' and i > 0:
                X = q * SIZE                                           # the rings are circles you see all of, so they stay as they are
            else:
                r = _reach(q, F); dd, t, f = _dirs(q); far = np.interp(f, np.arange(361), np.append(r, r[0])); t2 = np.radians(_bend(t, np.minimum(34.0, far * .6), far)); s = np.linalg.norm(q[:, [0, 2]], axis=1); s = np.maximum(s, 1e-6); X = np.stack([q[:, 0] / s * np.sin(t2), np.cos(t2), q[:, 2] / s * np.sin(t2)], 1) * dd[:, None] * SIZE
            if n == 'bullzeye_02.mesh':
                for an in ('bullzeye_spin_small.anim', 'bullzeye_spin_big.anim'):
                    ks = next(k for a, p, _, k, _ in hx['propanims'][an] if a == n and p == 'position'); r_ = np.mean([math.hypot(v_[0], v_[2]) for v_, _ in ks]); L['circle'] += [round(r_ * SIZE, 5), round(ks[-1][1] / 30, 4)]
                X = X - ((l[3] @ G[:3]) @ Q) * SIZE + (np.array((0, l[3][1], 0)) @ G[:3] @ Q) * SIZE
            if mn == 'pulse_tunnel01.mat':
                L['beat'] = round(BEAT, 5); L['tex'] = picture('dot_spinning_01.tex'); L['color'][:3] = [round(x, 5) for x in next(k for a, p, _, k, _ in hx['propanims']['pulsing_mats.anim'] if p == 'color')[0][0][:3]]      # one picture of a dot: the others are the same one, flatter
            _, t, _ = _dirs(X); edge = 34.0; near = (t > edge - 4) & (t < edge + 1)
            if near.any() and t.max() > edge + 6:                      # the game's camera never saw further out, where its lamps don't reach. There it stays as it is at the edge of the picture
                out_ = t > edge; mix = np.clip((t - edge) / 12, 0, 1)[:, None]; C = np.where(out_[:, None], C * (1 - mix) + np.maximum(C[near].mean(0), .4) * mix, C); D = np.where(out_, D * (1 - mix[:, 0]) + D[near].mean() * mix[:, 0], D)
            L.update(put(X, T, C, D, F)); layers.append(L)
        backdrops.append({'name': g[:-4], 'layers': layers})
        log('%s: %d layers, picture ends at %.0f degrees, stretched from %.0f' % (g, len(layers), end, keep))

    # ---- the concrete, with its two lamps worked out into the corners (nothing there ever changes)
    wall = []; spot = np.asarray(Image.open(os.path.join(folder, 'Textures', picture('floor_spot.tex'))).convert('L')).astype(float) / 255; os.remove(os.path.join(folder, 'Textures', picture('floor_spot.tex')))
    floor = local('concrete_ground.mesh'); E = env['warm.env']
    for n in ('concrete_ground.mesh', 'walrus_wall.mesh'):
        ch = raw(n); d = mi.parse_mesh_entry(ch, n); M = c._xfm_matrix; W = np.array(next(m[2] for m in hx['meshes'] if m[0] == n)); v = d['verts']
        P = np.array([q['co'] for q in v]) @ W[:3, :3].T + W[:3, 3]; N = np.array([q['normal'] for q in v]) @ W[:3, :3].T; T = np.array([(q['uv'][0], 1 - q['uv'][1]) for q in v]); F = np.array(d['faces']); P, TN, F = _finer(P, np.concatenate([T, N], 1), F, 3); T, N = TN[:, :2], TN[:, 2:]; N /= np.linalg.norm(N, axis=1, keepdims=True)
        a = np.tile(np.array(E['ambient']), (len(P), 1)); L = lights['cool.lit']; to = np.array(L['world'].translation) - P; dd = np.linalg.norm(to, axis=1); a += (np.clip((to / dd[:, None] * N).sum(1), 0, 1) * np.clip(1 - dd / L['range'], 0, 1))[:, None] * np.array(L['color'])
        L = lights['floor_spot.lit']; A = np.array(L['world']); to = P - A[:3, 3]; way = A[:3, 1]; far = to @ way; r = L['top'] + (L['bottom'] - L['top']) * far / L['range']; u, vv = [(to @ A[:3, k] / r * .5 + .5) * (len(spot) - 1) for k in (0, 2)]
        s = np.where((u >= 0) & (vv >= 0) & (u < len(spot)) & (vv < len(spot)), spot[np.clip(vv, 0, len(spot) - 1).astype(int), np.clip(u, 0, len(spot) - 1).astype(int)], 0); a += (np.clip(-(N @ way), 0, 1) * s)[:, None] * np.array(L['color'])
        P = np.stack([P[:, 0], P[:, 1], P[:, 2] - 1.5], 1) * INCH
        U, UN = P[:, [0, 2, 1]], N[:, [0, 2, 1]]; back = (np.cross(U[F[:, 1]] - U[F[:, 0]], U[F[:, 2]] - U[F[:, 0]]) * UN[F].sum(1)).sum(1) < 0; F[back] = F[back][:, ::-1]      # Unity's way round, for walking into it
        m = c._lk_mat(c.plain_mat(hx['mats'][mesh_mat(ch, trans('Mesh', ch)[3])])); wall.append(dict(put(P, T, np.clip(a, 0, 1), P[:, 0] * 0, F), name=n[:-5], tex=picture(m['tex'])))

    # ---- the song's own script: which layers show when, and the picture effects
    for s in ('songs', os.path.join('songss', 'songs')):
        sp = os.path.join(root, s, 'iamthewalrus', 'gen', 'iamthewalrus.milo_xbox')
        if os.path.exists(sp):
            break
    from .unity_green import trigger
    trig = {n[:-5]: trigger(ch) for n, ch in hx['triggers'].items()}; song = c.read_milo_set(sp)['propanims']['song.anim']; track = {p: k for _, p, _, k, _ in song}
    on = {'clouds.grp', 'walrus_wall.grp'}; cues = []
    for name, f in track['scenetrigger']:
        a, show, hide = trig[name[len('walrus_'):]]; on |= set(show); on -= {x for x, _ in hide}
        cues.append([round(max(0, f) / 30, 4), sum(1 << GROUPS.index(x) for x in on if x in GROUPS) | (WILD if 'spin_big' in name else 0) | (FADE if '_fade' in name else 0) | (PAN if 'pan' in name else 0)])
    keys = [(n, f) for n, f in track['postproc']]; used = list(dict.fromkeys(n for n, _ in keys)); fx, texs = c.post_effects(root); strips = ['gradient_black_lightpurple.tex', 'gradient_black_orange.tex']
    px = [np.asarray(ti.decode_rgba(ti.parse_tex(texs[s], s))) for s in strips]; rows = [np.asarray(Image.fromarray(p.astype('u1') if p.max() > 1.01 else (p * 255).astype('u1')).convert('RGB').resize((256, p.shape[0])))[0:1] for p in px]
    Image.fromarray(np.concatenate([np.repeat(r, 8, 0) for r in rows], 0)[::-1]).save(os.path.join(folder, 'Textures', 'gradients.png')); n_ = ti.decode_rgba(ti.parse_tex(texs['noise_mono.tex'], 'noise_mono.tex')); n_ = np.asarray(n_); Image.fromarray((n_ if n_.max() > 1.01 else n_ * 255).astype('u1')[..., :3]).convert('L').save(os.path.join(folder, 'Textures', 'noise_mono.png'))
    last = max(f for _, f in track['scenetrigger'] + track['postproc'])
    pan = next(k for a, p, _, k, _ in hx['propanims']['wave_tunnel_pan_left.anim']); yaw = lambda q: round(-math.degrees(2 * math.atan2(q[2], q[3])), 3)
    out = {'long': 254.3, 'cues': [x for q in cues for x in q], 'keys': [x for n, f in keys for x in (round(max(0, f) / 30, 4), used.index(n))], 'effects': [x for n in used for x in _effect(fx[n], strips)], 'effectNames': used,
           'colours': [x for _, h in COLOURS for x in colour_matrix(h, 100, 0, 20, 0)], 'colourNames': [n for n, _ in COLOURS], 'pan': [yaw(pan[0][0]), yaw(pan[-1][0]), pan[-1][1] / 30], 'fade': 1 / (30 * .005), 'rim': RIM, 'backdrops': backdrops, 'wall': wall}
    with open(os.path.join(folder, 'walrus.json'), 'w') as f:
        json.dump(out, f)
    with open(os.path.join(folder, 'walrus.bytes'), 'wb') as f:
        f.write(blob)
    log('%d cues, %d effect changes, %.1f MB of shapes' % (len(cues), len(keys), len(blob) / 1e6))
    return out
