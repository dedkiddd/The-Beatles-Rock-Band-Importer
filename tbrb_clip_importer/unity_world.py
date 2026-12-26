"""The game's venues for a VRChat world (Unity 2022, built-in pipeline).

The game never lights a set with "all the lights in the room". Every group of objects names an Environ, and an Environ
names up to four lights: only those touch it. So each material here carries its own short light list, the shader
(unity/TBRBSet.shader) does the game's sums with it, and the world needs no Unity lights at all.

export_world(root, venue, folder) -> <folder>/set.fbx, Textures/, manifest.json
"""
import json
import math
import os
import re
import struct

import bpy
from mathutils import Matrix, Vector

from . import unity_avatar as ua

INCH = 0.0254
ROOMS = (('control_center.grp', 'Control room'), ('tv_shop.grp', 'TV shop'), ('tv_shop01.grp', 'TV shop'),
         ('tv_screens.grp', 'TV shop'), ('balcony.grp', 'Audience'), ('ceiling.grp', 'Audience'))
BAND = ('george', 'john', 'paul', 'ringo')


def _f(c, o, n=1):
    v = struct.unpack_from('>%df' % n, c, o)
    return v[0] if n == 1 else v


def _s(c, o):
    n = struct.unpack_from('>I', c, o)[0]
    if n > 200:
        raise ValueError
    return c[o + 4:o + 4 + n].decode('latin1'), o + 4 + n


def light(c, chunk):
    """a Light, and for a projected one (type 3) the cone and the picture it throws"""
    L = c._lk_light(chunk)
    o = 121
    _, o = _s(chunk, o)
    _, o = _s(chunk, o + 1)
    o += 16 + 12 + 2                                                   # colour, range / type / falloff, two switches
    L['top'], L['bottom'] = _f(chunk, o, 2)
    L['tex'] = ''
    if L['type'] == 3:
        m = re.search(rb'([ -~]{1,80}\.tex)', chunk[o:])
        L['tex'] = m.group(1).decode().lstrip() if m else ''
    return L


def spotlight(c, chunk):
    """a stage lamp: where it hangs, which can it uses, its beam and its lens"""
    W = c._xfm_matrix(_f(chunk, 94, 12))
    o = 94 + 48 + 4
    target, o = _s(chunk, o)
    holder, o = _s(chunk, o + 1)
    o += 8
    has = chunk[o]
    length, bottom, top = _f(chunk, o + 1, 3)
    i = chunk.find(b'lightcan', o)
    can, o = _s(chunk, i - 4) if i > 0 else ('', o)
    lens, size, off = '', 0.0, 0.0
    m = re.search(rb'spot_lens\w*\.mat', chunk[o:])
    if m:
        p = o + m.start() - 4
        lens = m.group().decode()
        size, off = _f(chunk, p - 8, 2)
    return {'world': W, 'can': can, 'holder': holder, 'length': length if has else 0.0, 'top': top, 'bottom': bottom,
            'lens': lens, 'size': size, 'offset': off}


def _colours(mi, chunk, name):
    md = mi.parse_mesh_entry(chunk, name)
    return [v['colour'] if isinstance(v, dict) else v.colour for v in md['verts']]


def export_world(root, venue, folder, log=print):
    c = ua._core()
    mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer')
    path = os.path.join(root, 'world', venue, 'gen', venue + '.milo_xbox')
    hx = c.read_milo_set(path)
    os.makedirs(os.path.join(folder, 'Textures'), exist_ok=True)
    coll = bpy.data.collections.new(venue); bpy.context.scene.collection.children.link(coll)
    objs = c.build_set_walk(path, coll, log, venue)

    # ---- lights, environs, groups
    lit, env, spots = {}, {}, {}
    for (t, n), ch in hx['fx'].items():
        if t == 'Light':
            lit[n] = light(c, ch)
        elif t == 'Environ':
            env[n] = c._lk_env(ch)
    was = {n: e['ambient'] for n, e in env.items()}
    for e in env.values():
        e['ambient'] = was.get(e['owner'], e['ambient'])
    walk = c._SetMilo(c.milo_unpack(open(path, 'rb').read())); top = walk.directory()
    for e in top.entries:
        if e.type == 'Spotlight' and id(e) in walk.spans:
            a, b = walk.spans[id(e)]
            spots[e.name] = spotlight(c, walk.b[a:b])
    grp_env = {}
    for g, ch in hx['group_chunks'].items():
        n = next((n for n in env if struct.pack('>I', len(n)) + n.encode() in ch), None)
        if n:
            grp_env[g] = n

    mats = {}
    for n, ch in hx['mats'].items():
        s = ti.parse_mat(ch, n); s['lk'] = c._lk_mat(c.plain_mat(ch)); mats[n] = s

    # ---- the stage lamps: one can for each Spotlight, where the file aims it
    by = {}
    for o in objs:
        by.setdefault(o.get('tbrb_milo'), o)
    cans = {n for s in spots.values() for n in [s['can']] if n}
    env_spots = grp_env.get('Spotlights.grp')
    for n, s in spots.items():
        src = by.get(s['can'])
        if src is None:
            continue
        o = bpy.data.objects.new(n, src.data); coll.objects.link(o)
        o.matrix_world = s['world']
        o['milo_material'] = src.get('milo_material', ''); o['tbrb_milo'] = s['can']; o['tbrb_env'] = env_spots or ''
        objs.append(o)

    chunks = {m[0]: m[1] for m in hx['meshes']}
    parts, skipped = {}, []
    for o in objs:
        n = o.get('tbrb_milo') or ''
        mn = o.get('milo_material') or ''
        chain = list(o.get('tbrb_chain') or [])
        if o.type != 'MESH' or not o.data.polygons:
            continue
        if (n in cans and 'tbrb_env' not in o) or mn not in mats or 'Crowd_mesh.grp' in chain or 'Crowd_mesh_street.grp' in chain:
            skipped.append(o.name); continue
        s = mats[mn]
        lk = s['lk']
        en = o.get('tbrb_env') or next((grp_env[x] for x in chain if x in grp_env), None)
        if en is None and ('mic' in o.name or 'mic' in mn):
            en = 'mics.env'
        room = next((r for g, r in ROOMS if g in chain), None)
        if room is None:
            x = (o.matrix_world @ Vector(o.bound_box[0])).x
            room = 'Control room' if x < -1000 and x > -1500 else 'TV shop' if x <= -1500 else 'Stage'
        r3 = lambda v: tuple(round(x, 4) for x in v)
        key = (room, en if lk['env'] else '', s['diffuse'], s['normal'], s['specular'], s['emissive'], lk['blend'], lk['cull'],
               r3(s['specular_rgb']), round(s['specular_power'], 3), r3(s['rim_rgb']), round(s['rim_power'], 3),
               bool(s['rim_always_show']), bool(s['per_pixel_lit']), bool(s['proj_lights']), round(s['de_normal'], 3),
               r3(lk['uv']) if lk['gen'] == 1 else (), bool(lk['repeat']))
        # a clean copy in metres, with material colour x the mesh's own vertex colour baked into the vertices
        me = o.data.copy(); me.transform(o.matrix_world)
        flip = o.matrix_world.determinant() < 0
        if flip:
            me.flip_normals()
        vc = None
        if lk['prelit'] and chunks.get(n):
            try:
                vc = _colours(mi, chunks[n], n)
            except Exception:
                vc = None
            if vc is not None and len(vc) != len(me.vertices):
                log('  %s: vertex colours do not line up' % n); vc = None
        while me.color_attributes:
            me.color_attributes.remove(me.color_attributes[0])
        a = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        vals = []
        for l in me.loops:
            k = lk['color']
            if vc:
                u = vc[l.vertex_index]
                k = (k[0] * (u >> 16 & 255) / 255, k[1] * (u >> 8 & 255) / 255, k[2] * (u & 255) / 255, k[3] * (u >> 24 & 255) / 255)
            vals += [min(1.0, max(0.0, x)) for x in k]
        a.data.foreach_set('color_srgb', vals)
        me.color_attributes.active_color = a
        if me.uv_layers:
            me.uv_layers[0].name = 'UVMap'
        q = bpy.data.objects.new(o.name, me); coll.objects.link(q)
        q.matrix_world = Matrix()
        parts.setdefault(key, []).append((q, mn))

    # ---- one mesh per material, light list and room
    floor = min((v.co.z for k, v_ in parts.items() for q, mn in v_ if mn.startswith('stage_area') for v in q.data.vertices), default=0.0)
    floor = -18.25 if floor < -40 else floor
    zs = [v.co.z for k, v_ in parts.items() for q, mn in v_ if q.name.startswith('stage_area.mesh') for v in q.data.vertices]
    floor = sum(zs) / len(zs) if zs else floor
    M = Matrix.Scale(INCH, 4) @ Matrix.Translation((0, 0, -floor))
    U = lambda v: [round(-x, 5) if i == 0 else round(x, 5) for i, x in enumerate((lambda p: (p.x, p.z, -p.y))(M @ Vector(v)))]
    D = lambda v: [round(-v[0], 5), round(v[2], 5), round(-v[1], 5)]

    materials, used = [], set()
    tx = ua.Textures(os.path.join(folder, 'Textures'), log)
    parsed = {}

    def tex(name, kind):
        if not name or name not in hx['texs']:
            return ''
        if name not in parsed:
            try:
                parsed[name] = ti.parse_tex(hx['texs'][name], name)
            except Exception as x:
                log('  no picture %s: %s' % (name, x)); parsed[name] = None
        return tx.write(parsed, name, normal=kind == 'normal') if parsed[name] else ''

    out = []
    for key, obs in sorted(parts.items(), key=lambda x: (x[0][0], x[1][0][1])):
        room, en, dif, nrm, spc, emi, blend, cull, srgb, spow, rim, rpow, ralw, ppx, proj, deno, uv, rep = key
        base = re.sub(r'[^\w-]+', '_', obs[0][1][:-4]).strip('_')
        name = '%s_%s' % (base, en[:-4]) if en else base
        k = name; i = 2
        while k in used:
            k = '%s_%d' % (name, i); i += 1
        used.add(k)
        e = env.get(en)
        ls = []
        for ln in (e or {}).get('lights', []):
            L = lit.get(ln)
            if L is None or max(L['color']) <= 0 or (L['type'] == 3 and not proj):
                continue
            W = L['world']
            ls.append({'name': ln[:-4], 'type': L['type'], 'pos': U(W.translation), 'color': [round(x, 4) for x in L['color']],
                       'dir': D((W.to_3x3() @ Vector((0, 1, 0))).normalized()), 'range': round(L['range'] * INCH, 4), 'fall': round(L['fall'] * INCH, 4),
                       'right': D((W.to_3x3() @ Vector((1, 0, 0))).normalized()), 'up': D((W.to_3x3() @ Vector((0, 0, 1))).normalized()),
                       'top': round(L['top'] * INCH, 4), 'bottom': round(L['bottom'] * INCH, 4), 'tex': tex(L['tex'], 'diffuse') if L['type'] == 3 else ''})
        if len(ls) > 4:
            log('  %s has %d lights, only 4 are kept' % (en, len(ls)))
        mat = bpy.data.materials.new(k); mat.use_nodes = False
        materials.append({'name': k, 'game': sorted({m for _, m in obs}), 'env': en, 'lit': bool(e), 'ambient': [round(x, 4) for x in e['ambient']] if e else [0, 0, 0],
                          'lights': ls[:4], 'diffuse': tex(dif, 'diffuse'), 'normal': tex(nrm, 'normal'), 'specularMap': tex(spc, 'specular'),
                          'emissive': tex(emi, 'emissive'), 'blend': blend, 'cull': cull, 'specular': srgb, 'power': spow, 'rim': rim, 'rimPower': rpow,
                          'rimAlways': ralw, 'perPixel': ppx, 'deNormal': deno, 'tiling': [uv[0], uv[4], uv[9], uv[10]] if uv else [1, 1, 0, 0], 'repeat': rep})
        for q, _ in obs:
            q.data.transform(M)
            q.data.materials.clear(); q.data.materials.append(mat)
            for p in q.data.polygons:
                p.material_index = 0
        o = ua._join([q for q, _ in obs], '%s - %s' % (room, k))
        out.append(o)
    ua._fbx(os.path.join(folder, 'set.fbx'), out)

    man = {'venue': venue, 'materials': materials,
           'parts': [{'name': o.name, 'room': o.name.split(' - ')[0], 'tris': sum(len(p.vertices) - 2 for p in o.data.polygons)} for o in out],
           'lamps': [{'name': n[:-5], 'pos': U(s['world'].translation), 'dir': D((s['world'].to_3x3() @ Vector((0, 1, 0))).normalized()),
                      'length': round(s['length'] * INCH, 4), 'top': round(s['top'] * INCH, 4), 'bottom': round(s['bottom'] * INCH, 4),
                      'lens': s['lens'][:-4], 'size': round(s['size'] * INCH, 4), 'offset': round(s['offset'] * INCH, 4)} for n, s in spots.items() if s['can']],
           'beam': tex('light_beam_x_section_3.tex', 'diffuse'), 'lensTex': tex('spot_lens.tex', 'diffuse'), 'lensTex01': tex('spot_lens01.tex', 'diffuse'),
           'people': []}
    for who in BAND + ('crowd',):
        e = env.get(who + '.env')
        if e:
            man['people'].append({'name': who, 'ambient': [round(x, 4) for x in e['ambient']],
                                  'lights': [{'color': [round(x, 4) for x in lit[n]['color']],
                                              'dir': D((lit[n]['world'].to_3x3() @ Vector((0, 1, 0))).normalized())}
                                             for n in e['lights'] if n in lit and max(lit[n]['color']) > 0]})
    lay = c.read_venue_layout(path) or {}
    lay = lay[0] if isinstance(lay, tuple) else lay
    man['setups'] = []
    for i in range(max((len(v) for v in lay.values()), default=0)):
        spots_ = []
        for who, v in lay.items():
            if i < len(v) and (who in BAND or 'mic' in who or 'km54' in who) and v[i][0].translation.length > 0:
                W = v[i][0]
                spots_.append({'name': who, 'pos': U(W.translation), 'dir': D((W.to_3x3() @ Vector((0, 1, 0))).normalized())})
        man['setups'].append({'spots': spots_})
    json.dump(man, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1)
    log('%s: %d meshes, %d materials, %d textures, %d triangles, %d lamps. Left out: %s' % (
        venue, len(out), len(materials), len(tx.files), sum(p['tris'] for p in man['parts']), len(man['lamps']), ', '.join(sorted(set(skipped)))))
    return man, out, U

