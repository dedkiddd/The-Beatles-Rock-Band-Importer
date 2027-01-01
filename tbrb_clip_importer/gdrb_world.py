"""Green Day: Rock Band's Fox Theater (21st Century Breakdown) for a VRChat world.

The same engine as The Beatles: Rock Band, one year on, so the room goes through unity_world.export_world. What's different:
the lighting, the people and the room are in three files, and a show is one of 105 light looks. A look holds the colour and the
aim of all 94 stage lights and 40 lamps, at one or more moments, timed in beats. All of them go into one small table (looks.bytes)
that the graphics card blends by itself.

export(root, folder) -> what unity_world writes, plus looks.bytes, looks.json, stage.bytes and crowd.bytes
"""
import json
import math
import os
import re
import struct

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import unity_avatar as ua
from . import unity_world as uw

INCH = 0.0254
C3 = Matrix(((-1, 0, 0), (0, 0, 1), (0, -1, 0)))                       # the game's axes to Unity's
U = lambda v: [round(-v[0] * INCH, 5), round(v[2] * INCH, 5), round(-v[1] * INCH, 5)]
D = lambda v: [-v[0], v[2], -v[1]]


def _place(en, at, env):
    """which lights a thing stands in (at: metres, the game's axes). The second copy of a prop is filed without any, or with those
    of the first one, across the stage"""
    left = at.x < 0
    if en is None:
        en = ('StageProps_%s.env' if at.y > -1 else 'Wall_Front_%s.env' if at.y > -13 else 'Terrace_Walls_%s.env' if at.z < 5 else 'Balcony_Walls_%s.env') % 'Left'
        en = en if en in env else en.replace('Left', 'L')
    for a, b in (('Left', 'Right'), ('_L.env', '_R.env')):
        if abs(at.x) > .5 and a in en and not left:
            en = en.replace(a, b) if en.replace(a, b) in env else en
        elif abs(at.x) > .5 and b in en and left:
            en = en.replace(b, a) if en.replace(b, a) in env else en
    return en


def _plain(b):
    """a clip without the notes some carry (which hand shape goes with it): the importer's reader expects none"""
    o = 16 + _i(b, 12)
    if b[o] != 1:
        return b
    p = o + 7
    for _ in range(struct.unpack_from('>H', b, o + 1)[0]):
        kind = _i(b, p); p += 4; p += 4 if kind in (0, 1, 6, 8, 9) else 4 + _i(b, p)
    return b[:o] + b'\0' + b[p:]


MOVES = ((('crowd_mel_med_08', 'crowd_mel_slow_09', 'crowd_norm_med_01'), ('crowd_mel_med_01', 'crowd_mel_slow_01', 'crowd_norm_med_09')),
         (('crowd_norm_fast_09', 'crowd_norm_fast_08', 'c_fistpump_long_01'), ('crowd_norm_fast_04', 'crowd_norm_fast_02', 'c_fistpump_long_02')),
         (('c_pogo_01', 'crowd_ext_fast_01', 'c_fistpump_short_01'), ('c_pogo_02', 'crowd_ext_fast_09', 'c_pogo_03')))
_SHARED = {'file': '_geom', 'room': lambda chain, x: 'Stage', 'crowds': (), 'card': 92.0, 'film': True, 'measured': True, 'many': 5, 'moves': MOVES, 'mood': 1, 'both': ('gen/shared_base',), 'plain': _plain,
           'pictures': ('world/shared/props/cabs/gen/cabs_shared', 'world/shared/amps/gen/amps_shared', 'char/gen/microphone_stand_shared')}


def _field(en, at, env):
    """Milton Keynes: what names no lights. Nearly everything is in a group that does"""
    return en or ('LEnv_Stage.env' if at.y > -14 and abs(at.x) < 14 else 'LEnv_Field.env')


_MIC = ('mic.mesh', 'mic_stand.mesh', 'mic_stand_base.mesh')
uw.VENUES['twentyfirst'] = dict(_SHARED, place=_place, rigged={'mic_static': (_MIC, 'Stage_Main_no_shadows.env')})
uw.VENUES['americanidiot'] = dict(_SHARED, place=_field, rigged={'mic_static': (_MIC, 'LEnv_Stage_no_shadows.env')}, also=(('_char', lambda n: n.startswith(('Static_Crowd', 'JumboTron_Screen', 'Videoscreen_Stage')) and 'Scanlines' not in n),),
                                  pictures=_SHARED['pictures'] + ('world/shared/props/gen/props_shared',))

# What's different about a venue. stand: where the three are on stage (Unity's metres). In the files they're wherever they last walked, so these are
# places behind their mics. gang: which six people the crowd is made of, by the number the seats use. star: the picture of the strobes' glare
INFO = {
    'twentyfirst': {'stand': {'billiejoe': (1.8, 1.0, -2.2), 'mikedirnt': (-1.8, 1.0, -2.2), 'trecool': (0, 1.6, -6.9)}, 'star': 'flare_star.tex', 'lists': lambda n: 'Mocap' not in n,
                    'gang': ('crowd_female02', 'crowd_female03', 'crowd_female04', 'crowd_male02', 'crowd_male03', 'crowd_male04')},
    'americanidiot': {'stand': {'billiejoe': (1.99, 4.0, 7.6), 'mikedirnt': (-1.99, 4.0, 7.6), 'trecool': (0, 4.6, 2.5)}, 'star': 'flare.tex', 'lists': lambda n: 'cam' not in n,
                      'gang': ('crowd_female01', 'crowd_female02', 'crowd_female03', 'crowd_male01', 'crowd_male02', 'crowd_male03'), 'apart': .32}}


class _Files:
    """several files read as one: what unity_world.people asks for by entry"""
    def __init__(self, c, paths):
        self.b, self.spans, self.top, self.dirs = b'', {}, [], []
        for p in paths:
            w = c._SetMilo(c.milo_unpack(open(p, 'rb').read())); t = w.directory(); n = len(self.b)
            for k, (x, y) in w.spans.items():
                self.spans[k] = (x + n, y + n)
            self.b += bytes(w.b); self.dirs.append(t); self.top.append(w)

    def chunk(self, e):
        a, b = self.spans[id(e)]; x = self.b[a:b]
        return x[:-4] if x.endswith(b'\xad\xde\xad\xde') else x


# ------------------------------------------------------------------ the light looks
def _f(b, o, n):
    return struct.unpack_from('>%df' % n, b, o)


def _i(b, o):
    return struct.unpack_from('>I', b, o)[0]


def look(b):
    """a LightPreset -> (frames, names of the stage lights, of the environs, of the lamps). A frame: how long it stays and how long it
    takes to the next one (beats), and for each light its strength, aim and colour, and who it follows"""
    def names(o):
        r = []
        n = _i(b, o); o += 4
        for _ in range(n):
            x, o = uw._s(b, o); r.append(x)
        return r, o
    n, o, K = _i(b, 29), 33, []
    for k in range(n):
        if k:                                                          # what ends a frame has no fixed length: the next one starts two numbers before its 94
            while _i(b, o + 8) != K[0]['n'] or not 0 <= _f(b, o, 1)[0] < 100:
                o += 1
        f = {'hold': _f(b, o, 1)[0], 'fade': _f(b, o + 4, 1)[0], 'n': _i(b, o + 8), 'spots': [], 'lamps': []}; o += 12
        for _ in range(f['n']):
            v = _f(b, o, 9); who, o = uw._s(b, o + 36); _, o = uw._s(b, o); o += 5
            f['spots'].append((v[0], v[1:5], v[5:8], who))
        o += 4 + 41 * _i(b, o)
        m = _i(b, o); o += 4
        for _ in range(m):
            v = _f(b, o, 12); f['lamps'].append((v[:4], v[4:7], v[7:10], v[11], _i(b, o + 48))); o += 52
        K.append(f)
    o = b.find(struct.pack('>I', K[0]['n']), o)
    while True:
        try:
            S, q = names(o)
            if len(S) == K[0]['n'] and all(x.endswith('.spot') for x in S):
                break
        except (ValueError, struct.error):
            pass
        o = b.find(struct.pack('>I', K[0]['n']), o + 1)
    E, q = names(q); L, q = names(q)
    return K, S, E, L


def _quat(M):
    """a turn in the game's axes, as Unity's quaternion (x, y, z, w)"""
    q = (C3 @ M @ C3.transposed()).to_quaternion().normalized()
    return q.x, q.y, q.z, q.w


def spot(c, b):
    W = c._xfm_matrix(_f(b, 98, 12)); o = 146; _, o = uw._s(b, o); _, o = uw._s(b, o + 1); _, o = uw._s(b, o); o += 8
    length, bottom, top = _f(b, o + 1, 3); m = re.search(rb'[\w]+\.mesh', b[o:])
    return {'world': W, 'length': length * INCH if b[o] else 0, 'bottom': bottom * INCH, 'top': top * INCH, 'can': m.group().decode() if m else '', 'star': b'Flare_Star' in b}


def _looks(c, files, static, folder, log, info):
    e_ = [e for e in files.dirs[0].entries if id(e) in files.spans]
    spots = {e.name: spot(c, files.chunk(e)) for e in e_ if e.type == 'Spotlight'}
    all_ = {}
    for e in e_:
        if e.type == 'LightPreset':
            try:
                all_[e.name[:-4]] = look(files.chunk(e))
            except ValueError:                                         # two intros that start off with something else
                log('  the look %s was not read' % e.name)
    _, S, _, L = next(iter(all_.values())); lamps = list(dict.fromkeys(x[:-4] for v in all_.values() for x in v[3])); lamps += sorted(x for x in static if x not in lamps)
    # Where the three stand. In the files they're wherever they last walked, so these are their places on stage, at the height a lamp aims at:
    # Billie Joe and Mike behind their monitors, either side of the middle like their lamps, and Tre on the riser
    stand = {k: Vector((-x / INCH, -z / INCH, y / INCH)) for k, (x, y, z) in info['stand'].items()}
    floor = {'billie_floor_spot': 'billiejoe', 'mike_floor_spot': 'mikedirnt', 'tre_floor_spot': 'trecool'}
    rows, meta, W = [], [], len(S) * 2 + len(lamps) * 3
    for name, (K, S_, _, L_) in sorted(all_.items()):
        ix, lx = {n: i for i, n in enumerate(S_)}, {n[:-4]: i for i, n in enumerate(L_)}; at = len(rows)
        for k in K:
            row = []
            for n in S:
                power, q, col, who = k['spots'][ix[n]]; s = spots[n]
                M = Quaternion((q[3], q[0], q[1], q[2])).to_matrix() if sum(x * x for x in q) > .1 else s['world'].to_3x3().normalized()
                if who in stand:
                    M = (stand[who] - s['world'].translation).normalized().to_track_quat('Y', 'Z').to_matrix()
                row += [*(x * power for x in col), power, *_quat(M)]
            for n in lamps:
                if n in lx:
                    q, p, col, rng, kind = k['lamps'][lx[n]]; way = Quaternion((q[3], q[0], q[1], q[2])).to_matrix() @ Vector((0, 1, 0))
                    if n in floor:
                        way = (stand[floor[n]] - Vector(p)).normalized()
                    row += [*U(p), rng * INCH, *col, float(kind), *D(way), static.get(n, {}).get('bottom', 50) * INCH]
                elif n not in static:                                  # not on in this look, and nowhere else either
                    row += [0.0] * 12
                else:
                    l = static[n]; row += [*U(l['world'].translation), l['range'] * INCH, *l['color'], float(l['type']), 0, -1, 0, 1]
            rows.append(row)
        beats = [k['hold'] + k['fade'] for k in K]
        meta.append({'name': name, 'first': at, 'count': len(K), 'hold': [round(k['hold'], 4) for k in K], 'fade': [round(k['fade'], 4) for k in K],
                     'strobe': bool('trobe' in name or 'RapidSpot' in name or 'Burst' in name or (len(K) > 1 and min(beats) < .9))})
    import numpy as np
    a = np.asarray(rows, '<f4').reshape(len(rows), W, 4); a.tofile(os.path.join(folder, 'looks.bytes'))
    json.dump({'width': W, 'rows': len(rows), 'spots': [n[:-5] for n in S], 'lamps': lamps, 'looks': meta, 'stand': [{'name': k, 'pos': U(v)} for k, v in stand.items()],
               'lights': [{'name': n[:-5], 'pos': U(spots[n]['world'].translation), 'length': round(spots[n]['length'], 3), 'top': round(spots[n]['top'], 4), 'bottom': round(spots[n]['bottom'], 4), 'can': spots[n]['can'], 'star': spots[n]['star']} for n in S]},
              open(os.path.join(folder, 'looks.json'), 'w'), indent=1)
    log('  %d looks, %d moments, %d stage lights, %d lamps' % (len(meta), len(rows), len(S), len(lamps)))
    return spots, S


def _cans(c, files, spots, S, folder, log, info):
    """the lamps' housings, each corner knowing which light it turns with: (x y z, nx ny nz, u v, which)"""
    mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer')
    ents = {e.name: e for e in files.dirs[0].entries if id(e) in files.spans}; out = {}
    def add(mesh, which, W=None):
        md = mi.parse_mesh_entry(files.chunk(ents[mesh]), mesh); V, T = out.setdefault(md['mat'], ([], [])); n = len(V)
        for v in md['verts']:
            p, q = Vector(v['co']), Vector(v.get('normal') or v.get('no') or (0, 0, 1))
            if W is not None:
                p, q = W @ p, W.to_3x3() @ q
            V.append((*U(p), *D(q), *v['uv'], float(which)))
        for f in md['faces']:
            T.extend(i + n for i in (f[0], f[2], f[1]))
    for i, n in enumerate(S):
        if spots[n]['can'] in ents:
            add(spots[n]['can'], i)
    for n, e in ents.items():
        if e.type == 'Mesh' and n.startswith('light_cannon_base'):
            tr = e.obj.trans; add(n, -1, c._xfm_matrix(tr.world_xfm if hasattr(tr, 'world_xfm') else tr.local_xfm))
    tx = ua.Textures(os.path.join(folder, 'Textures'), log); parsed = {}; kinds = []
    def tex(name):
        parsed[name] = ti.parse_tex(files.chunk(ents[name]), name); return tx.write(parsed, name)
    with open(os.path.join(folder, 'stage.bytes'), 'wb') as f:
        f.write(struct.pack('<i', len(out)))
        for m, (V, T) in out.items():
            d = ti.parse_mat(files.chunk(ents[m]), m)['diffuse']; kinds.append({'name': m[:-4], 'tex': tex(d)}); f.write(struct.pack('<ii', len(V), len(T)))
            for v in V:
                f.write(struct.pack('<9f', *v))
            f.write(struct.pack('<%di' % len(T), *T))
    log('  housings: %d triangles' % sum(len(T) // 3 for _, T in out.values()))
    return {'cans': kinds, 'star': tex(info['star']), 'lens': tex('spot_lens.tex')}


def _stand_up(path, log):
    """the balcony's seats are noted a little over their floor: everybody down onto what's under them"""
    from mathutils.bvhtree import BVHTree
    V, F = [], []
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.name.startswith('Stage - ') and 'StaticCrowd' not in o.name and 'Flare' not in o.name:
            n = len(V); V += [(-v.co.x, v.co.z, -v.co.y) for v in o.data.vertices]; F += [[i + n for i in p.vertices] for p in o.data.polygons]
    tree = BVHTree.FromPolygons([Vector(v) for v in V], F); b = bytearray(open(path, 'rb').read()); _, _, k = struct.unpack_from('<iii', b); o = 12
    for _ in range(k):
        a, t, _ = struct.unpack_from('<iii', b, o); o += 12 + a * 56 + t * 12
    n = struct.unpack_from('<i', b, o)[0]; o += 4; moved = 0
    for i in range(n):
        x, y, z = struct.unpack_from('<3f', b, o + 48 * i + 4); hit = tree.ray_cast(Vector((x, y + .9, z)), Vector((0, -1, 0)), 2.4)
        if hit[0] and abs(hit[0].y - y) > .02:
            struct.pack_into('<f', b, o + 48 * i + 8, hit[0].y); moved += 1
    open(path, 'wb').write(b); log('  %d of %d people moved onto the floor under them' % (moved, n))


def _at(keys, f):
    """a track's value at a frame: two keys on one frame are a jump"""
    i = max((i for i, k in enumerate(keys) if k[1] <= f), default=0); a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
    if not isinstance(a[0], (float, tuple)) or b[1] <= a[1] or f <= a[1]:
        return a[0]
    k = (f - a[1]) / (b[1] - a[1])
    return a[0] + (b[0] - a[0]) * k if isinstance(a[0], float) else tuple(x + (y - x) * k for x, y in zip(a[0], b[0]))


def _sign(c, ti, root, here, folder, log):
    """the sign of lights over the stage. Four animations of 1000 frames (30 a second) hold all its patterns, one after another in every colour, and a trigger
    plays a piece of one in a loop. sign.bytes: two rows an animation (colour and whether the rainbow shows, then where the rainbow and the waves are)"""
    import numpy as np
    from . import gdrb_anim as ga
    files = _Files(c, [os.path.join(here, 'gen', 'americanidiot_geom.milo_xbox')]); d = next(e.dir for e in files.dirs[0].entries if e.name == 'greendaysign' and e.type == 'RndDir')
    E = {x.name: bytes(files.chunk(x)) for x in d.entries if id(x) in files.spans}; names = ('HorizWipe', 'Mosaic', 'Pulse', 'Rain'); waves = ('Waves', 'WavesNoise', 'WavesNoise01', 'HorizWipe')
    def picture(chunk, name):
        a = np.array(ti.decode_rgba(ti.parse_tex(chunk, name)), 'f'); return a / 255 if a.max() > 1.001 else a
    rows, looks = [], []
    for n in names:
        T = {(w, p): k for w, p, _, k in ga.tracks(E[n + '.anim'])}; get = lambda w, p, f, other: _at(T[(w, p)], f) if (w, p) in T else other
        rows.append([(*get('Rainbow.mat', 'color', f, (1, 1, 1, 1))[:3], float(get('Rainbow.mat', 'diffuse_tex', f, '') != '')) for f in range(1001)])
        rows.append([(get('Rainbow.mat', 'tex_xfm x', f, 0.0), get('Waves.mat', 'tex_xfm x', f, 0.0), get('Waves.mat', 'tex_xfm y', f, 0.0), 0.0) for f in range(1001)])
        looks.append({'wave': waves.index(get('Waves.mat', 'diffuse_tex', 50, 'Waves.tex')[:-4]), 'x': get('Waves.mat', 'tex_xfm x_scale', 50, 1.0), 'y': get('Waves.mat', 'tex_xfm y_scale', 50, 1.0),
                      'turn': get('Waves.mat', 'tex_xfm yaw', 50, 0.0), 'alpha': get('Waves.mat', 'alpha', 50, .45)})
    np.asarray(rows, '<f4').tofile(os.path.join(folder, 'sign.bytes')); patterns = []
    for n, b in sorted(E.items()):
        if n.startswith('GD_') and n != 'GD_OFF.trig':
            k = next(k for k in names if k.encode() + b'.anim' in b); i = b.find(k.encode() + b'.anim') + len(k) + 5; a, z = _f(b, i + 14, 2); patterns.append({'name': n[3:-5], 'anim': names.index(k), 'start': a, 'end': z})
    def save(name, a):
        h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=True); q = np.ones((h, w, 4), 'f'); q[..., :a.shape[2]] = a; im.pixels.foreach_set(q[::-1].ravel()); im.filepath_raw = os.path.join(folder, 'Textures', name); im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    save('sign_waves.png', np.concatenate([np.repeat(picture(E[n + '.tex'], n)[..., 3:4], 3, 2) for n in waves], 1)); save('sign_rainbow.png', picture(E['Rainbow.tex'], 'Rainbow')[:4, :, :3])
    for f, pics in (('particles_shared', ('Flame', 'Glow', 'Smoke')),):
        for (t, n), x in zip(*c.milo_entries(c.milo_unpack(open(os.path.join(root, 'world', 'shared', 'fx', 'particles', 'gen', f + '.milo_xbox'), 'rb').read()))):
            if t == 'Tex' and n[:-4] in pics:
                save('fx_%s.png' % n[:-4].lower(), picture(x, n))
    log('  the sign: %d patterns' % len(patterns)); return {'patterns': patterns, 'waves': looks, 'drop': round((488 - 325) * INCH, 4)}


def export(root, folder, log=print, venue='twentyfirst'):
    info = INFO[venue]
    c = ua._core(); mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer'); here = os.path.join(root, 'world', venue)
    uw.export_world(root, venue, folder, log)
    hx = c.read_milo_set(os.path.join(here, 'gen', venue + '_geom.milo_xbox'))
    static = {n[:-4]: uw.light(c, ch) for (t, n), ch in hx['fx'].items() if t == 'Light' and 'fake' not in n}
    if venue == 'americanidiot':                                       # the lamps on the painted people are with the people
        h2 = c.read_milo_set(os.path.join(here, 'gen', venue + '_char.milo_xbox')); static.update({n[:-4]: uw.light(c, ch) for (t, n), ch in h2['fx'].items() if t == 'Light' and 'Crowd' in n})
    files = _Files(c, [os.path.join(here, 'xbx', 'gen', venue + '_lighting.milo_xbox')])
    spots, S = _looks(c, files, static, folder, log, info)
    extra = _cans(c, files, spots, S, folder, log, info)

    # ---- the crowd: six people, twelve lists of seats
    gang = {i + 1: n for i, n in enumerate(info['gang'])}
    who = _Files(c, [os.path.join(here, 'gen', venue + '_char.milo_xbox')] + [os.path.join(root, 'char', 'crowd', 'gen', n + '.milo_xbox') for n in gang.values()])

    class Entry:
        pass
    fake, people = [], who.dirs[1:]
    for n, d in zip(gang.values(), people):
        x = Entry(); x.type, x.name, x.dir = 'Character', n, d; fake.append(x)
        d.entries.sort(key=lambda e: e.type == 'Mesh' and e.name.startswith('bone_'))                # people() takes the first mesh: the body
    lists = [e for e in who.dirs[0].entries if e.type == 'WorldCrowd']
    top = Entry(); top.entries = fake + lists; walk = Entry(); walk.b, walk.spans = who.b, who.spans
    was, read = uw.VENUES[venue], uw._crowd
    near, apart = {}, info.get('apart', 0) / INCH

    def seats(b):                                                      # Milton Keynes' lists overlap: nobody stands in somebody else
        out = {}
        for k, v in read(b).items():
            keep = []
            for p, col in v:
                q = tuple(int(math.floor(x / apart)) for x in p[:2]) if apart else ()
                if apart and any(math.dist(p[:2], z) < apart for i in (-1, 0, 1) for j in (-1, 0, 1) for z in near.get((q[0] + i, q[1] + j), ())):
                    continue
                near.setdefault(q, []).append(p[:2]); keep.append((p, col))
            out[gang[int(k[-2:])]] = keep
        return out
    uw._crowd = seats
    uw.VENUES[venue] = dict(was, crowds=tuple((e.name, 260) for e in lists if info['lists'](e.name)), front=((0, -.45, .89), 1, .1, (4, 40, 1)))
    man = json.load(open(os.path.join(folder, 'manifest.json'))); man['setups'] = []
    lit = {'x.lit': {'color': (1, 1, 1), 'world': Matrix()}}; env = {'crowd.env': {'lights': ['x.lit'], 'ambient': (0, 0, 0)}}
    try:
        uw.people(c, mi, ti, root, walk, top, dict(hx, insts=[], anims=()), env, lit, {'env': {}, 'lit': {}}, folder, man, Matrix.Scale(INCH, 4), log)
    finally:
        uw.VENUES[venue], uw._crowd = was, read
    _stand_up(os.path.join(folder, 'crowd.bytes'), log)
    man['stage'] = extra
    if venue == 'americanidiot':
        man['sign'] = _sign(c, ti, root, here, folder, log)
    json.dump(man, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1)
