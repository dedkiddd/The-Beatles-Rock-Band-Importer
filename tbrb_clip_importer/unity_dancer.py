"""The dancer the game films for two of its scenes: the woman on the wall in Something, and the hula girls of Hello Goodbye's flower stage.

The game has a whole character dance in front of a camera nobody sees, all in one flat colour, and paints that picture on cards. Only her
outline ever shows, so here she's danced and filmed ahead of time: one square picture of 16 x 16 little outlines. Each holds how far every
spot is from the edge, not the shape itself, so the shader can draw it sharp at any size and slide from one frame to the next.
"""
import math
import os
import re
import struct

SIDE, TILE, SOFT = 16, 128, 8                                          # frames across and down, their size, and how far from the edge the picture knows
CLIPS = {'rsomething': 'c_dreamscape_dance_snake', 'performancespace03': 'c_dreamscape_dance_hula'}


def lens(scene):
    """the camera she's filmed with, which hangs on herself: (its place, how wide it sees). scene: a scene's unpacked bytes"""
    for m in re.finditer(rb'\0\0\0\x0ffemale_extras15', scene):       # what it hangs on, then near, far and the angle
        near, far, angle = struct.unpack_from('>3f', scene, m.end())
        if .1 < near < far < 1e6 and .01 < angle < 2:
            return struct.unpack_from('>12f', scene, m.start() - 9 - 96), angle
    raise ValueError('no camera for the dancer')


def film(c, root, name, scene, to, log=print):
    """writes the picture 'to'. -> (frames across, down, how many, how many a second), or None without her files. root: the folder that holds world/ and char/"""
    import numpy as np
    from mathutils import Matrix
    try:
        import cv2
    except ImportError:
        log('  %s: no dancer (needs OpenCV: pip install opencv-python)' % name); return None
    body = os.path.join(root, 'char', 'extras', 'gen', 'female_extras15.milo_xbox'); dance = os.path.join(root, 'char', 'extras', 'body_female', 'venues', 'gen', 'dreamscape.milo_xbox')
    if not (os.path.isfile(body) and os.path.isfile(dance)):
        log('  %s: no dancer (needs char/extras)' % name); return None
    mi = c.milo_tool('mesh_importer'); w = c._SetMilo(c.milo_unpack(open(body, 'rb').read())); es = w.directory().entries; raw, parts = {}, []; up = lambda n: (n or '').replace('.mesh', '')
    for e in es:
        if e.type == 'Trans' and e.name.startswith('bone_'):
            raw[up(e.name)] = (up(getattr(e.obj, 'parent', '')), c._xfm_matrix(e.obj.local_xfm))
    order, todo = [], dict(raw)
    while todo:
        for n in [n for n, (p, _) in todo.items() if p not in todo]:
            order.append((n, todo[n][0] if todo[n][0] in raw else '', todo[n][1])); del todo[n]
    for e in es:
        md = mi.parse_mesh_entry(bytes(w.b[slice(*w.spans[id(e)])]), e.name) if e.type == 'Mesh' else None
        if not md or not md.get('faces'):
            continue
        V = np.array([(*v['co'], 1.0) for v in md['verts']]); names = [up(n) for n in md.get('bone_names') or ()]
        if names:
            four = lambda x: (list(x) + [0] * 4)[:4]; inv = [np.array(c._xfm_matrix(m)) for m in md['bone_mats']]; B = np.minimum(np.array([four(v['bones']) for v in md['verts']]), len(names) - 1); W = np.array([four(v['weights']) for v in md['verts']], float)
        else:                                                          # her hair and eyes just hang on a bone
            tr = e.obj.trans; bone = up(getattr(e.obj, 'trans_parent', '') or getattr(tr, 'parent', ''))
            if bone not in raw:
                continue
            names, inv = [bone], [np.array(c._xfm_matrix(tr.local_xfm))]; B = np.zeros((len(V), 1), int); W = np.ones((len(V), 1))
        parts.append((V, names, inv, B, W, np.array(md['faces'])))
    clip = next(x for (t, n), x in zip(*c.milo_entries(c.milo_unpack(open(dance, 'rb').read()))) if t == 'CharClipSamples' and n == CLIPS[name])
    long, frames = c.sample_clip(clip, 30); step = max(1, math.ceil(len(frames) / SIDE ** 2)); frames = frames[::step]
    cam, angle = lens(scene); R, T, k = np.array(cam[:9]).reshape(3, 3), np.array(cam[9:]), 1 / math.tan(angle / 2); big = TILE * 4; sheet = np.zeros((SIDE * TILE, SIDE * TILE), 'uint8')
    for i, f in enumerate(frames):
        P = {}
        for n, p, L in order:
            ch = f.get(n) or {}; r, t = L.to_3x3(), L.translation.copy()
            if 'quat' in ch:
                r = ch['quat'].to_matrix()
            for ax in 'xyz':
                if 'rot' + ax in ch:
                    r = Matrix.Rotation(ch['rot' + ax], 3, ax.upper())
            if 'pos' in ch:
                t = ch['pos'].copy()
            P[n] = (P[p] if p else Matrix()) @ (Matrix.Translation(t) @ r.to_4x4())
        im = np.zeros((big, big), 'uint8')
        for V, names, inv, B, W, F in parts:
            M = np.stack([np.array(P[n]) @ j if n in P else np.eye(4) for n, j in zip(names, inv)]); X = np.einsum('vb,vbij,vj->vi', W, M[B], V)[:, :3]; d = (X - T) @ R.T       # right, forward, up
            q = np.round(np.stack([.5 + .5 * k * d[:, 0] / d[:, 1], .5 - .5 * k * d[:, 2] / d[:, 1]], 1) * big * 16).astype('int32')
            for t in q[F]:
                cv2.fillConvexPoly(im, t, 255, cv2.LINE_8, 4)
        far = lambda x: cv2.distanceTransform(x, cv2.DIST_L2, 5)
        gap = (far(im) - far(255 - im)) / 4 / SOFT; y, x = i // SIDE * TILE, i % SIDE * TILE
        sheet[y:y + TILE, x:x + TILE] = cv2.resize(np.clip(127.5 + 127.5 * gap, 0, 255).astype('uint8'), (TILE, TILE), interpolation=cv2.INTER_AREA)
    cv2.imwrite(to, sheet); log('  %s: a dancer, %d frames over %.1f seconds' % (name, len(frames), long)); return [SIDE, SIDE, len(frames), round(30 / step, 3)]
