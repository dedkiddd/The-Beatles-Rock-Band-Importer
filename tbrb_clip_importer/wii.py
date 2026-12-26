"""Lets the Milo Toolset read The Beatles: Rock Band's Wii files as well: their meshes (plain floats instead of the packed
Xbox vertices) and textures (CMPR). Everything around them is the same as on Xbox 360.

Worth it for the one thing only the Wii has: Ringo's real Cavern kit, the Premier (the other consoles recolour the Ed
Sullivan Ludwig). `drum_wii_premier` in the Unity export is that kit, wearing the Xbox version's chrome, heads and cymbals.
"""
import os
import struct

CMPR = 72
VERTEX = 72


def _string(c, p):
    n = struct.unpack_from('>I', c, p)[0]
    if n > 200 or p + 4 + n > len(c):
        return None, p
    s = c[p + 4:p + 4 + n]
    if any(b < 32 or b > 126 for b in s):
        return None, p
    return s.decode('ascii'), p + 4 + n


def parse_mesh(mi, c, name):
    """a Wii mesh, as the toolset's parse_mesh_entry gives an Xbox one"""
    if struct.unpack_from('>I', c, 0)[0] != 0x24:
        raise ValueError("not a Beatles mesh")
    for s in range(8, min(len(c) - 40, 700)):                # material and geometry owner, then 9 bytes, then the vertices
        mat, a = _string(c, s)
        if not mat or not mat.endswith('.mat') and mat != '':
            continue
        own, b = _string(c, a)
        if own and own.endswith('.mesh'):
            n, packed = struct.unpack_from('>IB', c, b + 9)
            if packed == 0 and b + 14 + n * VERTEX + 4 <= len(c):
                break
    else:
        raise ValueError("no vertices found in " + name)
    at = b + 14
    raw = [struct.unpack_from('>16f', c, at + i * VERTEX)[:12] + struct.unpack_from('>4H', c, at + i * VERTEX + 48) for i in range(n)]
    p = at + n * VERTEX
    nf = struct.unpack_from('>I', c, p)[0]
    faces = [struct.unpack_from('>3H', c, p + 4 + 6 * i) for i in range(nf)]
    p += 4 + 6 * nf
    p += 4 + struct.unpack_from('>I', c, p)[0]
    nb = struct.unpack_from('>I', c, p)[0]; p += 4
    names, mats = [], []
    if nb <= 64:
        for _ in range(nb):
            s, p = _string(c, p)
            if s is None:
                raise ValueError("bad bone table in " + name)
            names.append(s); mats.append(struct.unpack_from('>12f', c, p)); p += 48
    # with bones the four floats after the normal are weights, without them a colour
    verts = [dict(co=v[:3], normal=v[3:6], uv=(v[10], 1.0 - v[11]), colour=0xffffffff,
                  weights=v[6:10] if names else (0.0, 0.0, 0.0, 0.0), bones=v[12:16]) for v in raw]
    t = mi._find_trans(c, at)
    return dict(name=name, version=0x24, mat=mat, geom_owner=own, verts=verts, faces=faces, bone_names=names, bone_mats=mats,
                local_xfm=t[0] if t else None, world_xfm=t[1] if t else None, trans_parent=t[2] if t else '',
                is_lod=mi.is_lod_name(name), is_shadow=mi.is_shadow_name(name), is_helper=not names and not mat,
                over_documented_bone_cap=False)


def parse_tex(c):
    """-> dict like the toolset's, with 'pixels' (height, width, 4 floats 0-255) already decoded"""
    import numpy as np
    p = struct.unpack_from('>I', c, 0)[0]
    if p != 10:
        raise ValueError("not a Beatles texture")
    p = 17 + 12
    _, p = _string(c, p)
    p += 4 + 4 + 1 + 1
    bpp, enc, mips, w, h = struct.unpack_from('>BIBHH', c, p)
    p += 10 + 4 + 17
    if enc != CMPR:
        raise ValueError("Wii texture encoding %d" % enc)
    img = np.zeros((h, w, 4), 'f')
    for by in range(0, h, 8):
        for bx in range(0, w, 8):
            for sy, sx in ((0, 0), (0, 4), (4, 0), (4, 4)):
                a, b, bits = struct.unpack_from('>HHI', c, p); p += 8
                P = [((x >> 11) * 255 / 31, (x >> 5 & 63) * 255 / 63, (x & 31) * 255 / 31, 255) for x in (a, b)]
                if a > b:
                    P += [tuple((5 * x + 3 * y) / 8 for x, y in zip(*P)), tuple((3 * x + 5 * y) / 8 for x, y in zip(*P[:2]))]
                else:
                    m = tuple((x + y) / 2 for x, y in zip(*P))
                    P += [m, m[:3] + (0,)]
                for i in range(16):
                    img[by + sy + i // 4, bx + sx + i % 4] = P[bits >> (30 - 2 * i) & 3]
    return dict(width=w, height=h, bpp=bpp, encoding=enc, mips=mips, data=c[-1:], pixels=img)


# ------------------------------------------------------------------ the Premier kit
PREMIER = 'drum_wii_premier'
PREMIER_FILE = 'char/instrument/gen/drum_cavern.milo_wii'
# the Wii draws it with flat colours. Its layout is the Xbox kit's with some parts changed, so it can wear that kit's
# materials (chrome, reflections, shine), with its own pictures and the normal maps made below
LIKE = {'premier_chrome': 'ludwig_chrome', 'premier_rims': 'ludwig_rims', 'premier_hoops': 'ludwig_basshoop', 'premier_shells': 'ludwig_shells',
        'premier_badge': 'ludwig_badge', 'premier_bassdrumhead': 'ludwig_bass2', 'premier_cloth': 'ludwig_bass2'}
XBOX_KIT = 'drum_cavern'


def lend_bones(obs):
    """the Wii splits a drum into a mesh per material, and only the first says which bone it's on"""
    stem = lambda o: o.name.split('.mesh')[0].split('.')[0]
    first = {stem(o): o for o in obs if o.vertex_groups and '.' not in o.name.split('.mesh')[0]}
    for o in obs:
        if not o.vertex_groups and stem(o) in first:
            bone = max(first[stem(o)].vertex_groups, key=lambda g: sum(1 for v in first[stem(o)].data.vertices for x in v.groups if x.group == g.index)).name
            o.vertex_groups.new(name=bone).add(range(len(o.data.vertices)), 1.0, 'REPLACE')
    # the badges lie exactly in the drum's skin, where they'd flicker or vanish: stand them off it a little
    from mathutils import Vector
    mid = lambda o: sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
    look = lambda o, w: any(m and m.name.startswith(w) for m in o.data.materials)
    for o in obs:
        if look(o, 'premier_badge'):
            shell = next((x for x in obs if stem(x) == stem(o) and look(x, 'premier_shells')), None)
            if shell:
                out = (mid(o) - mid(shell)).normalized() * 0.09
                for v in o.data.vertices:
                    v.co += out


def _grow(a, n):
    """n times bigger, smoothly. The picture repeats, so its edges blend round"""
    import numpy as np
    h, w = a.shape[:2]
    for ax, size in ((0, h), (1, w)):
        x = (np.arange(size * n) + 0.5) / n - 0.5
        i = np.floor(x).astype(int); t = (x - i).reshape([-1 if k == ax else 1 for k in range(a.ndim)])
        p = [np.take(a, (i + k) % size, axis=ax) for k in (-1, 0, 1, 2)]                  # Catmull-Rom keeps the grain sharp
        a = p[1] + 0.5 * t * (p[2] - p[0] + t * (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3] + t * (3 * (p[1] - p[2]) + p[3] - p[0])))
    return np.clip(a, 0, 255)


def _normal(height, strength):
    """a normal map (green up, blue the shader's way doesn't matter: it's rebuilt) from a height picture"""
    import numpy as np
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.concatenate([n * 127.5 + 127.5, np.full(dx.shape + (1,), 255.0)], -1)


def _islands(obs, name, S):
    """which texels of an S x S map this material's mesh uses, inside the 0-1 square"""
    import numpy as np
    m = np.zeros((S, S), bool)
    yy, xx = np.mgrid[0:S, 0:S] + 0.5
    for o in obs:
        uv = o.data.uv_layers[0].data
        for p in o.data.polygons:
            mat = o.data.materials[p.material_index] if o.data.materials else None
            if mat is None or mat.name.split('.mat')[0] != name:
                continue
            q = np.array([uv[i].uv[:] for i in p.loop_indices])
            if (np.ptp(q, 0) > 0.3).all():                      # a few slivers are stretched right across the picture
                continue
            q -= np.floor(q.min(0) + 1e-4)
            q = np.stack([q[:, 0], 1 - q[:, 1]], 1) * S
            lo, hi = np.maximum(np.floor(q.min(0)).astype(int), 0), np.minimum(np.ceil(q.max(0)).astype(int) + 1, S)
            if (hi <= lo).any():
                continue
            X, Y = xx[lo[1]:hi[1], lo[0]:hi[0]], yy[lo[1]:hi[1], lo[0]:hi[0]]
            e = [(b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0]) for a, b in zip(q, np.roll(q, -1, 0))]
            m[lo[1]:hi[1], lo[0]:hi[0]] |= np.all([x >= 0 for x in e], 0) | np.all([x <= 0 for x in e], 0)
    return m


def _bevel(mask, width):
    """height that rises over `width` texels from the edge of every part, rounded off"""
    import numpy as np
    d, m = np.zeros(mask.shape), mask.copy()
    for _ in range(width):
        d += m
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    d = d / width
    return np.sqrt(np.clip(1 - (1 - d) ** 2, 0, 1)) * width


def premier_normals(texs, obs):
    """{material: normal map} for the parts the Wii left flat. Where a part has the Xbox kit's layout it gets that kit's
    own normals. The Premier's own parts get rounded edges, and grip lines on the pedals"""
    import numpy as np
    from . import milo_tool
    ti = milo_tool('texture_importer')
    S, out = 512, {}
    big = lambda n, w, h: np.array(_grow(np.array(ti.decode_normal(texs[n], True), 'f') * (255.0 if np.array(ti.decode_normal(texs[n], True)).max() <= 1.001 else 1.0), h // texs[n]['height']))[:h, :w]
    chrome = big('ludwig_chrome_norm.tex', S, S)
    mask = _islands(obs, 'premier_chrome', S)
    own = _normal(_bevel(mask, 9), 0.45)
    y, x = np.mgrid[0:S, 0:S] / S
    shared = (x < 0.215) | ((x < 0.34) & (y < 0.22))              # the tubes, nuts and wing nuts
    grip = (x > 0.44) & (x < 0.56) & (y > 0.6)                     # the pedals' footboards
    own[grip & mask] = _normal(_bevel(mask, 9) + 0.7 * np.sin(y * S * 2 * np.pi / 14) * grip, 0.45)[grip & mask]
    out['premier_chrome'] = np.where(shared[..., None], chrome, own)
    rims = big('ludwig_rims_norm.tex', S // 2, S)                  # the same rims, half as wide again in this layout
    mask = _islands(obs, 'premier_rims', S)
    m = _normal(_bevel(mask, 9), 0.45)
    w = int(S * 0.63)
    src = np.clip((np.arange(w) / S / 1.5 / 0.5 * (S // 2)).astype(int), 0, S // 2 - 1)
    m[:, :w] = rims[:, src]
    out['premier_rims'] = m
    return out


def premier_materials(char, path, tx, used):
    """manifest entries for the Premier kit"""
    import numpy as np
    from . import unity_avatar as ua
    xbox = os.path.join(char, 'instrument', 'gen', XBOX_KIT + '.milo_xbox')
    texs, mats = tx.read(path)
    xt, xm = tx.read(xbox)
    names = [n.split('.mat')[0] for n in used]
    like = {e['name']: e for e in ua.material_entries(xbox, '', tx, {LIKE.get(n, n) + '.mat' for n in names} & set(xm))}
    import bpy
    obs = [o for o in bpy.data.objects if o.type == 'MESH' and any(m and m.name.split('.mat')[0].startswith('premier') for m in o.data.materials)]
    norm = premier_normals(xt, obs)
    out = []

    def put(name, px):
        ua.write_png(os.path.join(tx.folder, name + '.png'), np.clip(px, 0, 255))
        tx.files.add(name.lower() + '.png')
        return name + '.png'
    for n in sorted(names):
        e = dict(like[LIKE.get(n, n)], name=n)
        if n in LIKE and n not in ('premier_chrome', 'premier_rims'):
            t = texs[mats[n + '.mat']['diffuse']]['pixels']
            px = _grow(t, 4 if t.shape[0] < 256 else 2)
            e['color'] = [1.0, 1.0, 1.0, 1.0]
            if n == 'premier_shells':
                lum = px[..., :3].mean(-1)
                # warmer, with the light streaks standing out, like the artist's own render of the kit. The console kits get
                # their gloss from a reflection the Ludwigs are tinted for: on this one it turns the wood grey
                k = np.clip((lum - 34) / 60, 0, 1)[..., None]
                px[..., :3] = px[..., :3] * (np.array([1.35, 1.05, 0.85]) * (1 - k) + np.array([1.75, 1.45, 1.1]) * k)
                e['cube'] = ''; e['rimRGB'] = [0.2, 0.17, 0.14]
                e['normal'] = put('wii_premier_shells_norm', _normal(lum, 0.012)); e['normalPS3'] = ''
            elif n != 'premier_hoops':
                e['normal'] = e['normalPS3'] = ''
            e['diffuse'] = put('wii_' + n + '_diff', px)
        if n in norm:
            e['normal'] = put('wii_' + n + '_norm', norm[n]); e['normalPS3'] = ''
        e['deNormal'] = 0.0
        if n == 'premier_badge':
            e['cull'] = False; e['specRGB'] = [0.12] * 3; e['rimRGB'] = [0.1] * 3
        out.append(e)
    return out


def enable():
    """teaches the installed toolset the Wii formats. Xbox files are read exactly as before"""
    from . import milo_tool
    mi, ti = milo_tool('mesh_importer'), milo_tool('texture_importer')
    if mi is None or ti is None or hasattr(mi, '_tbrb_parse_mesh'):
        return
    mi._tbrb_parse_mesh, ti._tbrb_parse_tex, ti._tbrb_decode = mi.parse_mesh_entry, ti.parse_tex, ti.decode_rgba

    def mesh(chunk, name):
        try:
            return mi._tbrb_parse_mesh(chunk, name)
        except mi.MeshImportError:
            try:
                return parse_mesh(mi, chunk, name)
            except (ValueError, struct.error):
                pass
            raise

    def tex(data, name):
        try:
            return ti._tbrb_parse_tex(data, name)
        except ti.TextureImportError:
            try:
                return parse_tex(data)
            except (ValueError, struct.error):
                pass
            raise
    mi.parse_mesh_entry, ti.parse_tex = mesh, tex
    ti.decode_rgba = lambda t: t['pixels'] if 'pixels' in t else ti._tbrb_decode(t)
