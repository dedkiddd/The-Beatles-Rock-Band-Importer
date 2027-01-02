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
METAL = ('premier_chrome', 'premier_rims', 'premier_metal')
METAL_MAP = 'wii_premier_metal_norm.png'
LIKE = {'premier_chrome': 'ludwig_chrome', 'premier_metal': 'ludwig_chrome', 'premier_rims': 'ludwig_rims', 'premier_hoops': 'ludwig_basshoop', 'premier_shells': 'ludwig_shells',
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


def _pieces(me):
    """the separate bits of a mesh: [[polygon index]], by corners in the same spot"""
    import numpy as np
    co = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', co)
    _, vid = np.unique(np.round(co.reshape(-1, 3), 4), axis=0, return_inverse=True)
    vid = vid.ravel(); par = list(range(vid.max() + 1))

    def top(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for p in me.polygons:
        v = [top(vid[i]) for i in p.vertices]
        for x in v[1:]:
            par[top(x)] = top(v[0])
    out = {}
    for p in me.polygons:
        out.setdefault((p.material_index, top(vid[p.vertices[0]])), []).append(p.index)
    return list(out.values()), co.reshape(-1, 3)


_baked = {}


def premier_metal(kit, path, size=2048):
    """The Wii has no normal maps, and lays the Premier's lugs, claws, brackets and pedals out in ways none could fit (some are
    smeared right across the picture). The metal is one flat colour, so those parts get a layout of their own here, as material
    `premier_metal`, and a normal map baked from their shape: rounded edges, grooved lugs and the pedals' grip.
    Tubes, stands and rims already lie on the Xbox kit's strips and keep its real normals."""
    import bpy
    import numpy as np
    me = kit.data
    names = [m.name.split('.mat')[0] for m in me.materials]
    pieces, co = _pieces(me)
    uv = me.uv_layers[0].data
    corner = lambda i: np.array([uv[k].uv[:] for k in me.polygons[i].loop_indices])
    smeared = lambda i: (np.ptp(corner(i), 0) > 0.3).all()
    radius, along, across, kind = (np.zeros(len(me.vertices), 'f') for _ in range(4))
    moved = []
    for ps in pieces:
        n = names[me.polygons[ps[0]].material_index]
        if n not in ('premier_chrome', 'premier_rims'):
            continue
        vs = sorted({v for i in ps for v in me.polygons[i].vertices}); c = co[vs]
        box = np.concatenate([corner(i) for i in ps])
        if np.ptp(c, 0).max() > 0.35:                                    # hoops and poles keep their strips
            for i in ps:
                if smeared(i):
                    for k in me.polygons[i].loop_indices:
                        uv[k].uv = (0.25, 0.35)                           # a flat spot
            continue
        if n == 'premier_chrome' and box[:, 0].min() > -0.01 and box[:, 0].max() < 0.215:
            continue
        d = c - c.mean(0)
        w, v = np.linalg.eigh(d.T @ d)
        thick = np.ptp(d @ v[:, 0])
        radius[vs] = np.clip(thick * 0.3, 0.0008, 0.004)
        along[vs] = d @ v[:, 2]; across[vs] = d @ v[:, 1]
        if len(ps) == 40 and np.ptp(d @ v[:, 2]) > 0.18:
            kind[vs] = 2                                                   # a pedal, measured from its heel
            t = d @ v[:, 2]; t = t if v[1, 2] > 0 else -t                    # he sits on the +y side
            along[vs] = t - t.max()
        elif len(ps) == 22 and np.ptp(d @ v[:, 2]) > 0.05:
            kind[vs] = 1                                                   # a lug
        moved += ps
    slot = len(me.materials)
    metal = bpy.data.materials.new('premier_metal'); me.materials.append(metal)
    for a, x in (('r', radius), ('along', along), ('across', across), ('kind', kind)):
        me.attributes.new('tbrb_' + a, 'FLOAT', 'POINT').data.foreach_set('value', x)
    pick = np.zeros(len(me.polygons), bool); pick[moved] = True
    me.polygons.foreach_set('select', pick)
    for i in moved:
        me.polygons[i].material_index = slot
    ctx = bpy.context
    for o in ctx.view_layer.objects:
        o.select_set(o is kit)
    ctx.view_layer.objects.active = kit
    ctx.tool_settings.mesh_select_mode = (False, False, True)
    me.uv_layers.active = me.uv_layers[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.smart_project(angle_limit=1.2, island_margin=0.0015, area_weight=0.0, correct_aspect=False, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    key = (len(moved), size, round(float(sum(abs(x.uv[0]) for x in me.uv_layers[0].data)), 1))
    if key not in _baked:                                                # one kit can be made for all four of them
        _baked[key] = _bake_metal(kit, slot, size)
    for a in ('r', 'along', 'across', 'kind'):
        me.attributes.remove(me.attributes['tbrb_' + a])
    from .unity_avatar import write_png
    write_png(path, _baked[key])
    return len(moved)


def _bake_metal(kit, slot, size):
    import bpy
    import numpy as np
    ctx, me = bpy.context, kit.data
    im = bpy.data.images.new('_tbrb_bake', size, size, float_buffer=True); im.colorspace_settings.name = 'Non-Color'
    none = bpy.data.images.new('_tbrb_none', 8, 8)
    old = list(me.materials); tmp = []
    for i in range(len(old)):                                             # only the metal is baked, the rest go nowhere
        m = bpy.data.materials.new('_tbrb_bake'); tmp.append(m); m.use_nodes = True
        nt = m.node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = im if i == slot else none
        nt.nodes.active = t
        if i == slot:
            new, link = nt.nodes.new, nt.links.new
            at = {}
            for a in ('r', 'along', 'across', 'kind'):
                at[a] = new('ShaderNodeAttribute'); at[a].attribute_name = 'tbrb_' + a

            def maths(op, a, b=0.0, c=0.0):
                q = new('ShaderNodeMath'); q.operation = op
                for k, x in enumerate((a, b, c)):
                    if isinstance(x, (int, float)):
                        q.inputs[k].default_value = x
                    else:
                        link(x, q.inputs[k])
                return q.outputs[0]
            x, y, k = at['across'].outputs['Fac'], at['along'].outputs['Fac'], at['kind'].outputs['Fac']
            lug, pedal = maths('COMPARE', k, 1.0, 0.1), maths('COMPARE', k, 2.0, 0.1)
            # two grooves down a lug
            g = maths('ABSOLUTE', maths('SUBTRACT', maths('ABSOLUTE', x), 0.0022))
            groove = maths('MULTIPLY', maths('SMOOTH_MIN', maths('DIVIDE', g, 0.0011), 1.0, 0.5), 0.0007)
            # wavy ribs across a pedal, and rings on its round heel plate
            wave = maths('MULTIPLY', maths('SINE', maths('MULTIPLY', x, 95.0)), 0.005)
            rib = maths('SINE', maths('MULTIPLY', maths('ADD', y, wave), 2 * 3.14159 / 0.017))
            far = maths('SQRT', maths('ADD', maths('MULTIPLY', x, x), maths('POWER', maths('ABSOLUTE', maths('ADD', y, 0.038)), 2.0)))
            ring = maths('MULTIPLY', maths('SINE', maths('MULTIPLY', far, 2 * 3.14159 / 0.0125)), maths('LESS_THAN', far, 0.0281))
            foot = maths('LESS_THAN', y, -0.076)
            rib = maths('MULTIPLY', maths('ADD', maths('MULTIPLY', rib, foot), ring), 0.0013)
            h = maths('ADD', maths('MULTIPLY', groove, lug), maths('MULTIPLY', rib, pedal))
            b = new('ShaderNodeBevel'); b.samples = 8; link(at['r'].outputs['Fac'], b.inputs['Radius'])
            bump = new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0
            link(h, bump.inputs['Height']); link(b.outputs[0], bump.inputs['Normal'])
            s = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); link(bump.outputs[0], s.inputs['Normal'])
        me.materials[i] = m
    sc = ctx.scene; keep = sc.render.engine
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 8; sc.cycles.use_denoising = False
    try:
        bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=6, use_clear=True)
    finally:
        sc.render.engine = keep
        for i, m in enumerate(old):
            me.materials[i] = m
    px = np.empty(size * size * 4, 'f'); im.pixels.foreach_get(px); px = px.reshape(size, size, 4)[::-1]
    n = px[..., :3] * 2 - 1; hit = px[..., 3] > 0
    # the game rebuilds z as 1 - x*x - y*y, so the slopes are written for that
    t = np.hypot(n[..., 0], n[..., 1]) / np.maximum(n[..., 2], 0.05)
    s = np.where(t > 1e-4, (np.sqrt(1 + 4 * t * t) - 1) / np.maximum(2 * t, 1e-6), 0)
    l = np.maximum(np.hypot(n[..., 0], n[..., 1]), 1e-6)
    out = np.full((size, size, 4), 255.0)
    out[..., 0] = np.where(hit, 127.5 + 127.5 * n[..., 0] / l * s, 127.5)
    out[..., 1] = np.where(hit, 127.5 + 127.5 * n[..., 1] / l * s, 127.5)
    for m in tmp:
        bpy.data.materials.remove(m)
    bpy.data.images.remove(im); bpy.data.images.remove(none)
    return out


def premier_rims(texs):
    """the Xbox kit's own rim normals, in the Premier's layout: the same rims, half as wide again"""
    import numpy as np
    from . import milo_tool
    from .unity_avatar import normal_map
    px = np.array(normal_map(milo_tool('texture_importer'), texs['ludwig_rims_norm.tex']), 'f')
    px = px * 255.0 if px.max() <= 1.001 else px
    h, w = px.shape[:2]
    out = np.tile(np.array([127.5, 127.5, 255.0, 255.0], 'f'), (h, w * 2, 1))
    n = int(w * 2 * 0.63)
    out[:, :n, :3] = px[:, np.clip((np.arange(n) / 1.5).astype(int), 0, w - 1), :3]
    return out


def premier_materials(char, path, tx, used):
    """manifest entries for the Premier kit: the Wii's own pictures exactly as they are, in the Xbox kit's materials"""
    from . import unity_avatar as ua
    xbox = os.path.join(char, 'instrument', 'gen', XBOX_KIT + '.milo_xbox')
    texs, mats = tx.read(path)
    xt, xm = tx.read(xbox)
    names = [n.split('.mat')[0] for n in used]
    like = {e['name']: e for e in ua.material_entries(xbox, '', tx, {LIKE.get(n, n) + '.mat' for n in names} & set(xm))}
    out = []

    def put(name, px):
        ua.write_png(os.path.join(tx.folder, name + '.png'), px)
        tx.files.add(name.lower() + '.png')
        return name + '.png'
    for n in sorted(names):
        e = dict(like[LIKE.get(n, n)], name=n)
        if n in LIKE and n not in METAL:
            e['diffuse'] = put('wii_' + n + '_diff', texs[mats[n + '.mat']['diffuse']]['pixels'])
            e['color'] = [1.0, 1.0, 1.0, 1.0]
            if n != 'premier_hoops':
                e['normal'] = e['normalPS3'] = ''                        # the shells are smooth
        if n == 'premier_rims':
            e['normal'] = put('wii_premier_rims_norm', premier_rims(xt)); e['normalPS3'] = ''
        if n == 'premier_metal':
            e['normal'] = METAL_MAP; e['normalPS3'] = ''; tx.files.add(METAL_MAP.lower())
        if n in METAL or n == 'ludwig_chrome':
            # the Xbox chrome shines all over (power 0): under anything but the game's dim stage lights it goes flat white and
            # hides its normals. This keeps the shine and tightens it, as in the artist's render of the kit
            e['specPower'] = 6.0
        if n == 'premier_shells':
            e['specRGB'] = [e['specRGB'][0]] * 3                         # the Xbox recolour's shine is tinted for its own wood
        if n in ('premier_badge', 'share_cymbals'):
            e['cull'] = False                                            # one-sided on the Wii: seen from both sides here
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
