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


def presets(chunk):
    """a LightPreset: {'env': {name: ambient}, 'lit': {name: (colour, range)}, 'spot': {name: colour x strength}}"""
    def names(o):
        n = struct.unpack_from('>I', chunk, o)[0]; o += 4; r = []
        for _ in range(n):
            x, o = _s(chunk, o); r.append(x)
        return r, o
    ns = struct.unpack_from('>I', chunk, 21)[0]; a = 25 + 45 * ns
    ne = struct.unpack_from('>I', chunk, a)[0]; b = a + 4 + 41 * ne
    nl = struct.unpack_from('>I', chunk, b)[0]; b += 4
    o = chunk.find(struct.pack('>I', ns), b + 52 * nl)
    while True:                                                        # the names follow the last frame
        try:
            S, q = names(o); E, q = names(q); L, q = names(q)
            if len(S) == ns and len(E) == ne and len(L) == nl:
                break
        except (ValueError, struct.error, UnicodeDecodeError):
            pass
        o = chunk.find(struct.pack('>I', ns), o + 1)
        if o < 0:
            raise ValueError('preset')
    out = {'env': {n: _f(chunk, a + 4 + 41 * i, 3) for i, n in enumerate(E)}, 'lit': {}, 'spot': {}}
    for i, n in enumerate(L):
        v = _f(chunk, b + 52 * i, 13)
        out['lit'][n] = (v[7:10], v[11])
    for i, n in enumerate(S):
        v = _f(chunk, 25 + 45 * i, 9)
        out['spot'][n] = tuple(v[0] * x for x in v[5:8])
    return out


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
    lit, env, spots, looks = {}, {}, {}, {}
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
        if e.type == 'LightPreset' and id(e) in walk.spans:
            a, b = walk.spans[id(e)]
            looks['off' if 'off' in e.name else 'on'] = presets(walk.b[a:b])
    on, off = looks.get('on') or {'env': {}, 'lit': {}, 'spot': {}}, looks.get('off') or {'env': {}, 'lit': {}, 'spot': {}}
    for n, (col, rng) in on['lit'].items():                            # what's saved in a Light is often a leftover
        if n in lit:
            lit[n]['color'] = col; lit[n]['range'] = rng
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
        # by where it stands, not by its group: the supports under Ringo's stand are filed with the control room
        x = sum((o.matrix_world @ Vector(b)).x for b in o.bound_box) / 8
        room = ('TV shop' if x <= -1500 else 'Control room' if x < -1000 else
                next((r for g, r in ROOMS if g in chain and r == 'Audience'), 'Stage'))
        r3 = lambda v: tuple(round(x, 4) for x in v)
        key = (room, en if lk['env'] else '', s['diffuse'], s['normal'], s['specular'], s['emissive'], lk['blend'], lk['cull'],
               r3(s['specular_rgb']), round(s['specular_power'], 3), r3(s['rim_rgb']), round(s['rim_power'], 3),
               bool(s['rim_always_show']), bool(s['per_pixel_lit']), bool(s['proj_lights']), round(s['de_normal'], 3),
               r3(lk['uv']) if lk['gen'] == 1 else (), bool(lk['repeat']), bool(s.get('environ_map')))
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
    e_amb = lambda n: env[n]['owner'] if n in env and env[n]['owner'] in env else n
    tx = ua.Textures(os.path.join(folder, 'Textures'), log)
    parsed = {}
    # what the mics and glass reflect. Every copy in a venue's file is the same six little pictures
    cubes = [walk.b[slice(*walk.spans[id(e)])] for e in top.entries if e.type == 'CubeTex' and id(e) in walk.spans]
    if len({bytes(x) for x in cubes}) > 1:
        log('  %d different reflections, only the first is used' % len({bytes(x) for x in cubes}))
    cube = tx.cube_faces(cubes[0], 'reflection.bytes') if cubes else None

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
        room, en, dif, nrm, spc, emi, blend, cull, srgb, spow, rim, rpow, ralw, ppx, proj, deno, uv, rep, shiny = key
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
            if L is None or max(max(L['color']), max(off['lit'].get(ln, (L['color'],))[0])) <= 0 or (L['type'] == 3 and not proj):
                continue
            W = L['world']
            dark = off['lit'].get(ln, (L['color'], L['range']))
            ls.append({'name': ln[:-4], 'dark': [round(x, 4) for x in dark[0]], 'type': L['type'], 'pos': U(W.translation), 'color': [round(x, 4) for x in L['color']],
                       'dir': D((W.to_3x3() @ Vector((0, 1, 0))).normalized()), 'range': round(L['range'] * INCH, 4), 'fall': round(L['fall'] * INCH, 4),
                       'right': D((W.to_3x3() @ Vector((1, 0, 0))).normalized()), 'up': D((W.to_3x3() @ Vector((0, 0, 1))).normalized()),
                       'top': round(L['top'] * INCH, 4), 'bottom': round(L['bottom'] * INCH, 4), 'tex': tex(L['tex'], 'diffuse') if L['type'] == 3 else ''})
        if len(ls) > 4:
            log('  %s has %d lights, only 4 are kept' % (en, len(ls)))
        mat = bpy.data.materials.new(k); mat.use_nodes = False
        materials.append({'name': k, 'game': sorted({m for _, m in obs}), 'env': en, 'lit': bool(e), 'ambient': [round(x, 4) for x in on['env'].get(e_amb(en), e['ambient'])] if e else [0, 0, 0],
                          'ambientDark': [round(x, 4) for x in off['env'].get(e_amb(en), e['ambient'])] if e else [0, 0, 0],
                          'lights': ls[:4], 'diffuse': tex(dif, 'diffuse'), 'normal': tex(nrm, 'normal'), 'specularMap': tex(spc, 'specular'), 'reflects': bool(shiny and cube),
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

    man = {'cube': (cube or {}).get('file', ''), 'cubeSize': (cube or {}).get('size', 0), 'cubeMips': (cube or {}).get('mips', 0), 'venue': venue, 'materials': materials,
           'parts': [{'name': o.name, 'room': o.name.split(' - ')[0], 'tris': sum(len(p.vertices) - 2 for p in o.data.polygons)} for o in out],
           'lamps': [{'name': n[:-5], 'pos': U(s['world'].translation), 'dir': D((s['world'].to_3x3() @ Vector((0, 1, 0))).normalized()),
                      'length': round(s['length'] * INCH, 4), 'top': round(s['top'] * INCH, 4), 'bottom': round(s['bottom'] * INCH, 4),
                      'lens': s['lens'][:-4], 'color': [round(x, 3) for x in on['spot'].get(n, (1, 1, 1))], 'dark': [round(x, 3) for x in off['spot'].get(n, (1, 1, 1))], 'size': round(s['size'] * INCH, 4), 'offset': round(s['offset'] * INCH, 4)} for n, s in spots.items() if s['can']],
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
    try:
        people(c, mi, ti, root, walk, top, hx, env, lit, off, folder, man, M, log)
    except Exception as x:
        log('  no people: %r' % x); raise
    post(c, root, venue, folder, man)
    json.dump(man, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1)
    log('%s: %d meshes, %d materials, %d textures, %d triangles, %d lamps. Left out: %s' % (
        venue, len(out), len(materials), len(tx.files), sum(p['tris'] for p in man['parts']), len(man['lamps']), ', '.join(sorted(set(skipped)))))
    return man, out, U



# ---------------------------------------------------------------------------------------------------- crowd and crew
# The game draws its crowd flat: it films a few animated girls and pastes the picture on a card at every seat. So does the
# world: a small camera films the 8 girls from 12 sides, and every seat's card shows the side its viewer would see. Cards
# look like cardboard from close by in VR, so a girl you walk up to is the real one, thinned out, in the same pose.
# unity/TBRBPeople.shader does all of it, from a picture of the game's own bone movement.
CROWD_MOVES = (('c_idle_01', 'c_idle_02', 'c_tapfoot_78_01'),                              # calm
               ('c_dance_mel_112_01', 'c_clap_112_01', 'c_clap_hi_112_01'),                # into it
               ('c_excited_01', 'c_dance_int_112_03', 'c_applause_03'))                    # screaming
SEATS = (('crowd_low_all.crd', 700), ('crowd_top.crd', 450))                               # and triangles per girl
CREW_TRIS = 2400
FPS = 30


def _crowd(chunk):
    """a WorldCrowd: {character: [(position, colour)]}"""
    i = re.search(rb'\x00\x00\x00.crowd_(?:fe)?male\w+', chunk, re.S).start()
    n = struct.unpack_from('>I', chunk, i - 4)[0]
    o, names = i, []
    for _ in range(n):
        x, o = _s(chunk, o); names.append(x); o += 13
    _, o = _s(chunk, o); _, o = _s(chunk, o)
    out = {}
    for x in names:
        k = struct.unpack_from('>I', chunk, o)[0]; o += 4
        out[x] = [(_f(chunk, o + 64 * j + 36, 3), _f(chunk, o + 64 * j + 48, 3)) for j in range(k)]
        o += 64 * k
    return out


def _thin(md, tris, name):
    """a parsed skinned mesh as (verts, normals, uvs, weights [(bone, w) x 3], triangles), brought down to about tris"""
    import bmesh
    me = bpy.data.meshes.new(name)
    me.from_pydata([v['co'] for v in md['verts']], [], [tuple(f) for f in md['faces']]); me.update()
    uv = me.uv_layers.new(name='uv')
    for l in me.loops:
        uv.data[l.index].uv = md['verts'][l.vertex_index]['uv']
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    used = sorted({b for v in md['verts'] for b, w in zip(v['bones'], v['weights']) if w > 0})
    g = {b: o.vertex_groups.new(name=md['bone_names'][b]) for b in used if b < len(md['bone_names'])}
    for i, v in enumerate(md['verts']):
        for b, w in zip(v['bones'], v['weights']):
            if w > 0 and b in g:
                g[b].add([i], w, 'ADD')
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3); bm.to_mesh(me); bm.free()
    if len(me.polygons) > tris:
        d = o.modifiers.new('d', 'DECIMATE'); d.ratio = tris / len(me.polygons); d.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); m = e.to_mesh(); m.calc_loop_triangles()
    names = [x.name for x in o.vertex_groups]
    V, N, T, B, F, seen = [], [], [], [], [], {}
    for t in m.loop_triangles:
        if t.area < 1e-7:
            continue
        f = []
        for li in t.loops:
            vi = m.loops[li].vertex_index; u = m.uv_layers[0].data[li].uv; k = (vi, round(u[0], 4), round(u[1], 4))
            if k not in seen:
                seen[k] = len(V); v = m.vertices[vi]; V.append(tuple(v.co)); N.append(tuple(v.normal)); T.append((u[0], u[1]))
                w = sorted(((names[q.group], q.weight) for q in v.groups if q.weight > 0), key=lambda x: -x[1])[:3] or [(md['bone_names'][0], 1.0)]
                s = sum(x for _, x in w); B.append([(b, x / s) for b, x in w])
            f.append(seen[k])
        F.append(f)
    e.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    return V, N, T, B, F


def people(c, mi, ti, root, walk, top, hx, env, lit, off, folder, man, M, log):
    import numpy as np

    def chunk(e):
        a, b = walk.spans[id(e)]; x = walk.b[a:b]
        return x[:-4] if x.endswith(b'\xad\xde\xad\xde') else x
    toU = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1))); fromU = toU.inverted()
    big = Matrix.Scale(INCH, 4)
    where = lambda p: (toU @ (M @ Vector(p)))
    atlas = np.zeros((1024, 1024, 4), 'uint8'); atlas[..., 3] = 255; tiles = {}

    def tile(key, px=None, colour=None):
        """a 256 square of the shared picture -> its (u, v) corner"""
        if key not in tiles:
            i = len(tiles); y, x = i // 4 * 256, i % 4 * 256
            if px is not None:
                h, w = px.shape[:2]
                atlas[y:y + 256, x:x + 256] = px[(np.arange(256) * h // 256)][:, (np.arange(256) * w // 256)]
            else:
                atlas[y:y + 256, x:x + 256, :3] = [int(255 * q + .5) for q in colour[:3]]
            tiles[key] = (x / 1024, 1 - (y + 256) / 1024)
        return tiles[key]

    def picture(e):
        px = np.array(ti.decode_rgba(ti.parse_tex(chunk(e), e.name)))
        return (px * (255 if px.max() <= 1.001 else 1)).clip(0, 255).astype('uint8')

    def skeleton(es):
        """[(name, parent, local rest)], parents first"""
        raw = {}
        for x in es:
            if x.name.startswith('bone_') and x.type in ('Trans', 'Mesh'):
                tr = x.obj if x.type == 'Trans' else x.obj.trans
                par = (getattr(x.obj, 'trans_parent', '') if x.type == 'Mesh' else '') or getattr(tr, 'parent', '') or ''
                raw[x.name[:-5]] = (par[:-5] if par.endswith('.mesh') else '', c._xfm_matrix(tr.local_xfm))
        out, todo = [], dict(raw)
        while todo:
            for n in [n for n, (p, _) in todo.items() if p not in todo]:
                out.append((n, todo[n][0] if todo[n][0] in raw else '', todo[n][1])); del todo[n]
        return out

    def pose(sk, ch):
        W = {}
        for n, p, L in sk:
            k = ch.get(n) or {}; R, t = L.to_3x3(), L.translation.copy()
            if 'quat' in k:
                R = k['quat'].to_matrix()
            for ax in 'xyz':
                if 'rot' + ax in k:
                    R = Matrix.Rotation(k['rot' + ax], 3, ax.upper())
            if 'pos' in k:
                t = k['pos'].copy()
            W[n] = (W[p] if p else Matrix()) @ (Matrix.Translation(t) @ R.to_4x4())
        return W

    def skins(sk, W, inv):
        """each bone's matrix for the shader: metres, Unity's axes"""
        r = np.zeros((len(sk), 3, 4), 'f')
        for i, (n, _, _) in enumerate(sk):
            if n in inv:
                r[i] = np.array(toU @ big @ (W[n] @ inv[n]) @ big.inverted() @ fromU)[:3]
        return r

    def write(name, models, rows, moves, seats):
        """rows: frames x texels x 4. Everything little-endian: the builder reads it straight in"""
        a = np.asarray(rows, 'f'); h, w = a.shape[:2]
        with open(os.path.join(folder, name + '.bytes'), 'wb') as f:
            f.write(struct.pack('<iii', w, h, len(models)))
            for V, N, T, B, F, start in models:
                f.write(struct.pack('<iii', len(V), len(F), start))
                for v, n, t, b in zip(V, N, T, B):
                    b = b + [(0, 0.0)] * (3 - len(b))
                    f.write(struct.pack('<14f', *v, *n, *t, *[x for x, _ in b], *[x for _, x in b]))
                f.write(np.asarray(F, '<i4').tobytes())
            f.write(struct.pack('<i', len(seats)))
            for s in seats:
                f.write(struct.pack('<i11f', *s))
            f.write(a.astype('<f2').tobytes())
        log('  %s: %d people, %d triangles, %d frames of movement' % (name, len(seats), sum(len(models[s[0]][4]) for s in seats), h))
        return {'name': name, 'width': w, 'height': h, 'moves': [{'start': a, 'length': b} for a, b in moves], 'people': len(seats)}

    def model(V, N, T, B, F, sk, corner):
        ix = {n: i for i, (n, _, _) in enumerate(sk)}
        P = [tuple(toU @ (big @ Vector(v))) for v in V]; Q = [tuple(toU.to_3x3() @ Vector(n)) for n in N]
        inset = 1 / 1024
        uv = [(corner[0] + inset + min(1, max(0, u % 1.0 if u > 1.001 or u < -0.001 else u)) * (.25 - 2 * inset),
               corner[1] + inset + min(1, max(0, v % 1.0 if v > 1.001 or v < -0.001 else v)) * (.25 - 2 * inset)) for u, v in T]
        return P, Q, uv, [[(ix[b[:-5] if b.endswith('.mesh') else b], w) for b, w in x] for x in B], F

    out = []
    # ---- the crowd
    girls = {e.name: e.dir.entries for e in top.entries if e.type == 'Character' and e.name.startswith('crowd_') and getattr(e, 'dir', None)}
    crds = {e.name: _crowd(chunk(e)) for e in top.entries if e.type == 'WorldCrowd'}
    clips = {}
    A = os.path.join(root, 'char', 'crowd', 'anim')
    for f in ('gen/female_base', 'female/tempo/gen/slow', 'female/tempo/gen/medium', 'female/tempo/gen/fast'):
        q = os.path.join(A, *f.split('/')) + '.milo_xbox'
        if os.path.exists(q):
            for (ty, n), x in zip(*c.milo_entries(c.milo_unpack(open(q, 'rb').read()))):
                if ty == 'CharClipSamples':
                    clips[n] = x
    if girls and clips:
        order, frames, moves = sorted(girls), [], []
        for n in [n for g in CROWD_MOVES for n in g]:
            _, fr = c.sample_clip(clips[n], FPS); k = 12; m = len(fr) - k                  # the end fades into the start
            loop = [c.lerp_channels(fr[i + m], fr[i], i / k) if i < k else fr[i] for i in range(m)]
            for ch in loop:                                                                # she stays at her seat
                if 'pos' in ch.get('bone_pelvis', {}):
                    ch['bone_pelvis'] = dict(ch['bone_pelvis'], pos=ch['bone_pelvis']['pos'].copy())
            mid = sum((Vector((ch['bone_pelvis']['pos'].x, ch['bone_pelvis']['pos'].y, 0)) for ch in loop), Vector()) / len(loop)
            for ch in loop:
                ch['bone_pelvis']['pos'] -= mid
            moves.append([len(frames), len(loop)]); frames += loop
        models, index, cols = [], {}, []
        at = 0
        for g in order:
            es = girls[g]; sk = skeleton(es)
            md = mi.parse_mesh_entry(chunk(next(x for x in es if x.type == 'Mesh')), g)
            corner = tile(g, picture(next(x for x in es if x.type == 'Tex')))
            inv = {n[:-5]: c._xfm_matrix(m) for n, m in zip(md['bone_names'], md['bone_mats'])}
            for crd, tris in SEATS:
                index[(g, crd)] = len(models); models.append(model(*_thin(md, tris, g), sk, corner) + (at,))
            cols.append(np.stack([skins(sk, pose(sk, ch), inv).reshape(-1, 4) for ch in frames])); at += len(sk) * 3
        rows = np.concatenate(cols, 1)
        import random
        rnd = random.Random(7); seats = []
        for crd, _ in SEATS:
            for g, ps in crds.get(crd, {}).items():
                for p, col in ps:
                    q = where((p[0], p[1], p[2] - 37.5))                                   # the card's middle, so half a girl down
                    seats.append((index[(g, crd)], q.x, q.y, q.z, rnd.uniform(-.2, .2), rnd.random() < .5, order.index(g), rnd.uniform(.94, 1.06), 0, *col))
        e = env.get('crowd.env'); L = [lit[n] for n in e['lights'] if n in lit]
        out.append(dict(write('crowd', models, rows, moves, seats), girls=len(order), ambient=[round(x, 4) for x in e['ambient']], ambientDark=[round(x, 4) for x in off['env'].get('crowd.env', e['ambient'])],
                        dark=[round(x, 4) for x in off['lit'].get(e['lights'][0], (L[0]['color'],))[0]],
                        color=[round(x, 4) for x in L[0]['color']], dir=[round(x, 5) for x in toU.to_3x3() @ (L[0]['world'].to_3x3() @ Vector((0, 1, 0))).normalized()]))

    # ---- the cameramen
    crew = [e for e in top.entries if e.type == 'WorldInstance' and 'cameraman' in e.name]
    first = next((e for e in crew if getattr(e, 'dir', None)), None)
    if first is not None:
        es = first.dir.entries; sk = skeleton(es); meshes, inv = [], {}
        texs = {x.name: x for x in es if x.type == 'Tex'}; mats = {x.name: ti.parse_mat(c.plain_mat(chunk(x)), x.name) for x in es if x.type == 'Mat'}
        shapes = [(x, mi.parse_mesh_entry(chunk(x), x.name)) for x in es if x.type == 'Mesh' and not x.name.startswith('bone_') and 'tv_camera' not in x.name]
        shapes = [(x, md) for x, md in shapes if md and md.get('faces') and md.get('bone_names') and 'lens' not in md['mat']]
        whole = sum(len(md['faces']) for _, md in shapes); V, N, T, B, F = [], [], [], [], []
        for x, md in shapes:
            s = mats.get(md['mat']) or {}; d = s.get('diffuse')
            corner = tile(d, picture(texs[d])) if d in texs else tile(md['mat'], colour=s.get('color', (.5, .5, .5)))
            for n, m in zip(md['bone_names'], md['bone_mats']):
                inv[n[:-5]] = c._xfm_matrix(m)
            P, Q, uv, W, G = model(*_thin(md, max(40, int(CREW_TRIS * len(md['faces']) / whole)), x.name), sk, corner)
            F += [[i + len(V) for i in f] for f in G]; V += P; N += Q; T += uv; B += W
        keys = {n[:-5]: (rot, pos) for n, rot, pos, _ in hx['anims']}
        from mathutils import Quaternion
        length = max((r[-1][1] for r, _ in keys.values() if r), default=0)

        def value(ks, t, quat):
            i = max(0, next((j for j, k in enumerate(ks) if k[1] > t), len(ks)) - 1); a, b = ks[i], ks[min(i + 1, len(ks) - 1)]
            u = (t - a[1]) / (b[1] - a[1]) if b[1] > a[1] else 0; u = min(1, max(0, u)); u = u * u * (3 - 2 * u)
            if not quat:
                return Vector(a[0]).lerp(Vector(b[0]), u)
            qa, qb = (Quaternion((q[3], q[0], q[1], q[2])).normalized() for q in (a[0], b[0]))
            return qa.slerp(qb, u)
        rows = []
        for t in range(int(length)):
            ch = {n: {**({'quat': value(r, t, True)} if r else {}), **({'pos': value(p, t, False)} if p else {})} for n, (r, p) in keys.items()}
            rows.append(skins(sk, pose(sk, ch), inv).reshape(-1, 4))
        seats = []
        for i, (n, W, _, _) in enumerate(sorted((x for x in hx['insts'] if 'cameraman' in x[0]), key=lambda x: x[0])):
            q = where(W.translation); f = toU.to_3x3() @ (W.to_3x3() @ Vector((0, 1, 0))); k = lit.get('tv_cam0%d.lit' % (i + 1))
            near = where(k['world'].translation) if k else q
            seats.append((0, q.x, q.y, q.z, math.atan2(-f.x, -f.z), 0, (i * .37) % 1, 1, 0, near.x, near.y, near.z))
        o1, o2, o3 = lit['Omni01.lit'], lit['arrow_lights.lit'], lit['tv_cam01.lit']
        P4 = lambda L: [round(x, 4) for x in where(L['world'].translation)] + [0]
        out.append(dict(write('crew', [(V, N, T, B, F, 0)], rows, [[0, len(rows)]], seats), ambient=[0, 0, 0], girls=0, near=[round(x, 4) for x in o3['color']],
                        nearRange=round(o3['range'] * INCH, 4), nearFall=round(o3['fall'] * INCH, 4),
                        omni=[{'pos': P4(L), 'color': [round(x, 4) for x in L['color']], 'dark': [round(x, 4) for x in off['lit'].get(n, (L['color'],))[0]],
                               'range': round(L['range'] * INCH, 4), 'fall': round(L['fall'] * INCH, 4)} for n, L in (('Omni01.lit', o1), ('arrow_lights.lit', o2))]))
    ua.write_png(os.path.join(folder, 'Textures', 'people.png'), atlas)
    man['crowds'] = out


def post(c, root, venue, folder, man):
    """the venue's film looks: how much of each colour, and an offset, make each colour that comes out"""
    pp, _ = c.post_effects(root); man['looks'] = []
    for n in ('film_%s.pp' % venue, 'film_%s_bw.pp' % venue):
        if n in pp:
            x = pp[n]['xfm']; man['looks'].append(dict({'name': n[:-3]}, **{k: [round(x[j * 3 + i], 5) for j in range(4)] for i, k in enumerate('rgb')}))
