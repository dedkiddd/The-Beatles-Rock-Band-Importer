"""Paul's big Rooftop beard for the others. Each head in the game has its own shape, so the beard is fitted to the face it
goes on: spots found on both faces give the rough shape, then the skin under it does the rest.

Everything in here is in avatar space: metres, the face looking along -y, +x his left."""
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

# These move the same spot on everybody. The lip rolls, open smiles and open puckers don't: they sit somewhere else on each face
SPOTS = ('mouth_pucker', 'lip_pull', 'frown', 'uplip_up', 'lids', 'cheek_puff')
FLIP = np.array([-1.0, 1.0, 1.0])


def spots(V, shapes, eyes):
    """{name: point} on a face. V: its skin, shapes: {shape key: skin}, eyes: (left, right). Mirrored, so both sides match"""
    out = {}
    shapes = {k[5:]: v for k, v in shapes.items() if k.startswith('tbrb_')}

    def both(k, a, b):
        h = (a + b * FLIP) / 2
        out[k + 'L'], out[k + 'R'] = h, h * FLIP

    def middle(k):
        d = np.linalg.norm(shapes[k] - V, axis=1)
        g = d > d.max() * .75
        return (V[g] * d[g, None]).sum(0) / d[g].sum() if d.max() > 1e-4 else None
    for k in SPOTS:
        if 'l_' + k in shapes and 'r_' + k in shapes:
            a, b = middle('l_' + k), middle('r_' + k)
            if a is not None and b is not None:
                both(k, a if a[0] > b[0] else b, b if a[0] > b[0] else a)
    e = sorted((np.array(x, float) for x in eyes), key=lambda p: -p[0])
    both('eye', e[0], e[1])
    eye = (out['eyeL'] + out['eyeR']) / 2
    ears = []
    for s in (1, -1):
        q = V[(V[:, 0] * s > 0) & (np.abs(V[:, 2] - eye[2] + .02) < .035)]
        ears.append(q[np.argmax(np.abs(q[:, 0]))])
    both('ear', *ears)
    mid = np.array([0.0, 1.0, 1.0])
    out['nose'] = V[np.argmin(V[:, 1] + 10 * (np.abs(V[:, 0]) > .01))] * mid
    m = V[(np.abs(V[:, 0]) < .008) & (V[:, 2] < eye[2] - .085) & (V[:, 2] > eye[2] - .15) & (V[:, 1] < eye[1] + .03)]
    out['chin'] = m[np.argmin(m[:, 1] + .35 * (m[:, 2] - eye[2]))] * mid
    if 'jaw_open' in shapes:
        out['jaw'] = middle('jaw_open') * mid
    return out


def _warp(a, b, soft=3e-4):
    """the smoothest map that takes the points a to b"""
    n = len(a)
    P = np.c_[np.ones(n), a]
    A = np.block([[np.linalg.norm(a[:, None] - a[None], axis=2) + soft * n * np.eye(n), P], [P.T, np.zeros((4, 4))]])
    w = np.linalg.solve(A, np.r_[b, np.zeros((4, 3))])
    return lambda x: np.linalg.norm(x[:, None] - a[None], axis=2) @ w[:n] + np.c_[np.ones(len(x)), x] @ w[n:]


def _skin(V, F):
    """the outside of the head only: no lips' insides, nothing that looks at more face within 3 cm"""
    P = [Vector(v) for v in V]
    t = BVHTree.FromPolygons(P, F)
    keep = []
    for f in F:
        n = (P[f[1]] - P[f[0]]).cross(P[f[2]] - P[f[0]])
        if n.length > 1e-12:
            n.normalize()
            if t.ray_cast(sum((P[i] for i in f), Vector()) / len(f) + n * .0005, n, .03)[0] is None:
                keep.append(f)
    return BVHTree.FromPolygons(P, keep), keep


def _near(t, P):
    r = [t.find_nearest(Vector(p)) for p in P]
    return np.array([x[0] for x in r]), np.array([x[1] for x in r]), [x[2] for x in r]


def _smooth(at, val, src, r, k=60):
    """val, known at src, carried to `at` and evened out over r metres"""
    kd = KDTree(len(src))
    for i, p in enumerate(src):
        kd.insert(Vector(p), i)
    kd.balance()
    out = np.empty((len(at), val.shape[1]))
    for j, p in enumerate(at):
        g = kd.find_n(Vector(p), min(k, len(src)))
        w = np.exp(-(np.array([x[2] for x in g]) / r) ** 2) + 1e-9
        out[j] = (val[[x[1] for x in g]] * w[:, None]).sum(0) / w.sum()
    return out


def normals(V, F):
    """smooth normals, with the points a texture seam splits counted as one"""
    V = np.asarray(V, float)
    N = np.zeros_like(V)
    for f in F:
        for k in range(1, len(f) - 1):
            i = [f[0], f[k], f[k + 1]]
            N[i] += np.cross(V[i[1]] - V[i[0]], V[i[2]] - V[i[0]])
    _, g = np.unique(np.round(V / 2e-5).astype(np.int64), axis=0, return_inverse=True)
    g = g.ravel()
    S = np.zeros((g.max() + 1, 3)); np.add.at(S, g, N)
    N = S[g]
    return N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]


def _under(V, F, t, P):
    """the three corners of the skin under each point and how much each one counts"""
    q, _, faces = _near(t, P)
    I, W = [], []
    for p, i in zip(q, faces):
        f, best = F[i], None
        for k in range(1, len(f) - 1):
            c = (f[0], f[k], f[k + 1])
            m = np.linalg.lstsq(np.vstack([V[list(c)].T, [1, 1, 1]]), np.r_[p, 1], rcond=None)[0]
            if best is None or m.min() > best[0]:
                best = (m.min(), c, np.clip(m, 0, 1))
        I.append(best[1]); W.append(best[2] / best[2].sum())
    return np.array(I), np.array(W)


def fit(src, dst, log=lambda s: None):
    """src: {'V','F','shapes','eyes'} the beard's own head + {'beard': points}. dst: the head it goes on, 'shapes' with every
    shape key it has. -> (points, {shape key: points}) for that head"""
    a, b = spots(src['V'], src['shapes'], src['eyes']), spots(dst['V'], dst['shapes'], dst['eyes'])
    ks = [k for k in a if k in b]
    sure = [k for k in ks if k[:3] in ('eye', 'ear', 'nos', 'chi', 'jaw', 'lid')]
    at = lambda s, k: np.array([s[x] for x in k])
    f = _warp(at(a, sure), at(b, sure), 3e-3)
    off = np.linalg.norm(f(at(a, ks)) - at(b, ks), axis=1)     # John frowns and puckers inside his mouth, not at its corners
    ks = [k for k, d in zip(ks, off) if k in sure or d < .011]
    f = _warp(at(a, ks), at(b, ks))
    B = np.asarray(src['beard'], float)
    ts, td = _skin(src['V'], src['F'])[0], None
    td, tf = _skin(dst['V'], dst['F'])
    foot, n, _ = _near(ts, B)
    gap = ((B - foot) * n).sum(1)                             # how far off the skin every point of it stands on Paul
    y = f(B)
    P = np.asarray(src['V'], float)                           # his skin round the beard, carried over with it ..
    kd = KDTree(len(B))
    for i, p in enumerate(B):
        kd.insert(Vector(p), i)
    kd.balance()
    P = P[[kd.find(Vector(p))[2] < .02 for p in P]]
    q, _, _ = _near(ts, P)
    P = P[np.linalg.norm(q - P, axis=1) < 1e-4]
    x = f(P)
    for r in (.02, .014, .01, .008):                          # .. and laid on the real skin, more closely each time
        q, n, _ = _near(td, x)
        c = ((q - x) * n).sum(1)[:, None] * n
        ok = np.linalg.norm(c, axis=1) < .02
        s, c = x[ok], c[ok]
        y = y + _smooth(y, c, s, r)
        x = x + _smooth(x, c, s, r)
    for _ in range(4):                                        # nothing that showed on Paul may sink in
        q, n, _ = _near(td, y)
        d = np.clip(np.minimum(gap, .0015) - ((y - q) * n).sum(1), 0, .006)
        y = y + _smooth(y, d[:, None] * n * (gap > -.002)[:, None], y, .004, 20)
    q, n, _ = _near(td, y)
    sunk = int(((((y - q) * n).sum(1) < -.0005) & (gap > 0)).sum())

    # Talking: every point goes where the skin under it goes. Paul's own movement of it doesn't fit another mouth, his
    # skin comes 5 mm through the beard on an "oh"
    I, W = _under(dst['V'], tf, td, y)
    out = {}
    for k, v in dst['shapes'].items():
        out[k] = y + _smooth(y, ((np.asarray(v, float) - dst['V'])[I] * W[..., None]).sum(1), y, .003, 12)
    log("  big beard: %d matching spots, %d of %d points under the skin" % (len(ks), sunk, len(y)))
    return y, out


# ------------------------------------------------------------------ in and out of the importer
HIDE = 'Facial_big_beard'
LABEL = "Big Beard (Paul's Rooftop)"


def skin_of(obs):
    """the head itself, out of a headhands file's head, eyes, teeth, tongue and brows"""
    return max(obs, key=lambda o: len(o.data.vertices))


def _avatar(co, turn):
    T = np.array(turn)
    return np.asarray(co, float) @ T[:3, :3].T + T[:3, 3]


def _eyes(arm, keep, turn):
    at = {n: turn @ (arm.matrix_world @ arm.data.bones[b].matrix_local).to_translation() for b, n in keep.items() if n in ('LeftEye', 'RightEye')}
    return at['LeftEye'], at['RightEye']


def borrow(context, char, ps3_char, tx, log):
    """Paul's Rooftop beard with his head under it, from the game's files. Clears up after itself. None if they aren't there"""
    from . import unity_avatar as ua
    gen = os.path.join(char, 'paul', 'gen')
    roof = os.path.join(char, 'paul', 'outfit', 'gen', 'rooftop.milo_xbox')
    face = next((f for f in (os.path.join(gen, 'paul_headhands_%s.milo_xbox' % k) for k in ('long', 'short')) if os.path.exists(f)), '')
    if not face or not os.path.exists(roof):
        return None
    c = ua._core()
    coll = bpy.data.collections.new('_beard'); context.scene.collection.children.link(coll)
    acts = set(bpy.data.actions)
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(filepath=os.path.join(gen, 'paul_skeleton.milo_xbox'), import_collisions=False))
    arm = next(o for o in objs if o.type == 'ARMATURE')
    c._into(objs, coll)
    obs = c._pm_import(arm, face, coll, 'paul', None)
    head = skin_of([o for o in obs if 'hand' not in o.name.lower() and 'nail' not in o.name.lower()])
    beard = next((o for o in c._pm_import(arm, roof, coll, 'paul', None) if 'beard' in o.name.lower()), None)
    if beard is None:
        return None
    c._activate(arm)
    c.import_visemes(arm, os.path.join(gen, 'viseme.milo_xbox'), log)
    poses, neutral = c.viseme_poses(arm)
    if arm.animation_data:
        arm.animation_data.action = None
    from mathutils import Matrix
    import math
    turn = Matrix.Scale(ua.INCH, 4) @ Matrix.Rotation(math.pi, 4, 'Z')
    both = [head, beard]
    ua._pose(arm, c, poses, neutral, {}); rest = ua._coords(both, context)
    shapes = {}
    for k in [s + n for n in SPOTS for s in ('l_', 'r_')] + ['jaw_open']:
        if k in poses:
            ua._pose(arm, c, poses, neutral, {k: 1.0}); shapes['tbrb_' + k] = _avatar(ua._coords([head], context)[head.name], turn)
    keep = ua.kept_bones(arm)
    vmap = {b.name: keep[ua._final_bone(b, keep)] for b in arm.data.bones}
    names = {g.index: g.name for g in beard.vertex_groups}
    neck = np.array([sum(g.weight for g in v.groups if vmap.get(names[g.group]) == 'Neck') / (sum(g.weight for g in v.groups) or 1) for v in beard.data.vertices])
    me = beard.data
    uv = me.uv_layers[0].data
    mat = me.materials[0].name.split('.mat')[0]
    V = _avatar(rest[beard.name], turn)
    F = [tuple(p.vertices) for p in me.polygons]
    N = np.array([tuple(x.vector) for x in me.corner_normals]) @ (np.array(turn @ beard.matrix_world)[:3, :3] / ua.INCH).T
    ps = os.path.splitext(roof.replace(char, ps3_char))[0] + '.milo_ps3' if ps3_char else ''
    out = {'V': _avatar(rest[head.name], turn), 'F': [tuple(p.vertices) for p in head.data.polygons], 'shapes': shapes, 'eyes': _eyes(arm, keep, turn),
           'beard': V, 'faces': F, 'uv': np.array([tuple(uv[i].uv) for p in me.polygons for i in p.loop_indices]), 'normals': N, 'neck': neck,
           'material': ua.material_entries(roof, ps, tx, {mat + '.mat'})[0]}
    for o in list(coll.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(coll)
    for a in [a for a in bpy.data.actions if a not in acts]:
        bpy.data.actions.remove(a)
    return out


def _shade(folder, e, uvs, key='diffuse'):
    """(the picture, its average colour where the mesh uses it)"""
    im = bpy.data.images.load(os.path.join(folder, 'Textures', *e[key].split('/')))
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size
    px = np.empty(w * h * 4, 'f'); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    bpy.data.images.remove(im)
    at = px[(np.floor(uvs[:, 1] * h).astype(int)) % h, (np.floor(uvs[:, 0] * w).astype(int)) % w]
    on = at[:, 3] > .5
    return px, at[on if key == 'diffuse' and on.any() else slice(None), :3].mean(0)


def recolour(b, member, own, hair, folder, tx, log):
    """the beard's material in this Beatle's colour. own: [(material entry, uvs)] of his own facial hair, hair: [material entry]"""
    from . import unity_avatar as ua
    e = dict(b['material'])
    got = [(_shade(folder, m, u)[1] * np.array(m['color'][:3]), _shade(folder, m, u, 'specular')[1] * np.array(m['specRGB']) if m.get('specular') else None) for m, u in own if m.get('diffuse')]
    if not got:
        return e
    px, mine = _shade(folder, e, b['uv'])
    want = np.mean([g[0] for g in got], axis=0)
    k = np.clip(want / np.maximum(mine, 1e-3), .25, 4.0)
    px = np.array(px); px[..., :3] = np.clip(px[..., :3] * k, 0, 1)
    was, name = e['diffuse'], 'big_beard_%s_diff.png' % member
    ua.write_png(os.path.join(folder, 'Textures', name), (px[::-1] * 255 + .5).astype(np.uint8))
    tx.files.discard(was.lower())                             # Paul's own one isn't needed here
    if os.path.isfile(os.path.join(folder, 'Textures', was)):
        os.remove(os.path.join(folder, 'Textures', was))
    tx.done = {a: v for a, v in tx.done.items() if v != was}
    tx.files.add(name); e['diffuse'] = name
    shine = [g[1] for g in got if g[1] is not None]
    if shine and e.get('specular'):
        mine = _shade(folder, e, b['uv'], 'specular')[1]
        k2 = np.mean(shine, axis=0) / np.maximum(mine, 1e-3)
        e['specRGB'] = [float(x) for x in k2 * min(1.0, 1.0 / max(k2.max(), 1e-3))]
    if hair:                                                  # hair shines twice, the second time in its own colour. Paul's beard has a grey one
        e['spec2RGB'] = [float(x) for x in np.median([h['spec2RGB'] for h in hair], axis=0)]
    e['name'] = 'big_beard_' + member
    log("  big beard: colour x %s, shine %s and %s" % (k.round(2).tolist(), np.round(e['specRGB'], 2).tolist(), np.round(e['spec2RGB'], 2).tolist()))
    return e


def grow(b, skin, rest, shapes, eyes, turn, arm, coll, uv_name, mat, inside, log):
    """the fitted beard as a mesh with every shape key the head has, and one that folds it away into the head"""
    dst = {'V': _avatar(rest[skin.name], turn), 'F': [tuple(p.vertices) for p in skin.data.polygons], 'eyes': eyes,
           'shapes': {k: _avatar(cc[skin.name], turn) for k, cc in shapes}}
    y, moved = fit(b, dst, log)
    me = bpy.data.meshes.new(HIDE)
    me.from_pydata([tuple(p) for p in y], [], b['faces'])
    me.uv_layers.new(name=uv_name).data.foreach_set('uv', b['uv'].astype('f').ravel())
    me.materials.append(mat)
    # Paul's normals, each turned as far as the surface under it has turned
    a, n = normals(b['beard'], b['faces']), normals(y, b['faces'])
    ix = np.array([i for f in b['faces'] for i in f])
    N = []
    for i, v in zip(ix, b['normals']):
        N.append(tuple((Vector(a[i]).rotation_difference(Vector(n[i])) @ Vector(v)).normalized()))
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.normals_split_custom_set(N)
    o = bpy.data.objects.new(HIDE, me); coll.objects.link(o)
    o.shape_key_add(name='Basis')
    for k, _ in shapes:
        d = moved[k] - y; d[np.abs(d).max(1) < 1e-6] = 0
        sk = o.shape_key_add(name=k); sk.data.foreach_set('co', (y + d).astype('f').ravel()); sk.value = 0
    sk = o.shape_key_add(name='hide_' + HIDE); sk.data.foreach_set('co', np.tile(np.array(inside, 'f'), len(y))); sk.value = 0
    h, k = o.vertex_groups.new(name='Head'), o.vertex_groups.new(name='Neck')
    for i, w in enumerate(b['neck']):
        h.add([i], 1 - w, 'REPLACE')
        if w > .01:
            k.add([i], float(w), 'REPLACE')
    m = o.modifiers.new('Armature', 'ARMATURE'); m.object = arm; o.parent = arm
    return o
