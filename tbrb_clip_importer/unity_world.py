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
# what differs from venue to venue. rooms: which parts are which (and get switched off by name in Unity). crowds: which of the
# game's seat lists to fill, and how many triangles a girl keeps close up. out: things the game itself never shows with the set
def _sullivan(chain, x):
    # by where it stands, not by its group: the supports under Ringo's stand are filed with the control room
    return ('TV shop' if x <= -1500 else 'Control room' if x < -1000 else
            'Audience' if 'balcony.grp' in chain or 'ceiling.grp' in chain else 'Stage')


VENUES = {'sullivan': {'room': _sullivan, 'crowds': (('crowd_low_all.crd', 700), ('crowd_top.crd', 450)), 'card': 75.0},
          'shea': {'room': lambda chain, x: 'Hallway' if 'hallway.grp' in chain else 'Stadium',
                   'crowds': (('crowd_main.crd', 600), ('crowd_left.crd', 600), ('crowd_right.crd', 600)), 'card': 85.0,
                   # The game films its girls on platforms that hang over home plate, for close-ups only. Here they get the stand
                   # behind home plate instead, one row for each painted row it replaces: (from, to) in metres
                   'bank': ((-16, -1, 47), (16, 5.8, 62)),
                   # Beams wider than this many metres are columns of haze you can walk through (TBRBAir.cginc), not cones
                   'wide': 24.0,
                   'flashes': 170,
                   },
          # the street with the pub and the taxis stands 110 m away, for the intro only. 'loose' = the light for props that name none
          'rooftop': {'room': lambda chain, x: 'Street' if 'street.grp' in chain or x < -4700 else 'Intro' if 'bird_intro.grp' in chain else 'Rooftop',
                      # the watchers on the other roofs, and across the street below. The game's double_/triple_ lists are the same places again
                      'crowds': tuple((n, 600) for n in ('crowd_close_right.crd', 'crowd_close_left.crd', 'crowd_behind.crd'))
                                + tuple((n, 300) for n in ('crowd_across_street.crd', 'crowd_across_street_left.crd', 'crowd_far.crd', 'crowd_street.crd')),
                      'card': 75.0, 'loose': 'stage01.env', 'film': True, 'measured': True,
                      # the film look of a running show, measured on two songs (Get Back, I've Got a Feeling): none of the game's saved looks is it by itself
                      'look': ([1.0152, 0.071, 0.0138, 0.018], [0.0335, 0.9737, 0.0128, 0.042], [0.0347, 0.0681, 0.9522, 0.1]),
                      'mood': 0, 'watch': (0.24, 0, -1.25),
                      # the game has moves just for this place. (women, men) for: standing about, and clapping when the song is over.
                      # '*1.4' = that much slower. The men keep the women's time, so the pairs are about as long as each other
                      'moves': ((('c_roof_idle_06', 'c_roof_idle_05*1.3', 'c_roof_idle_04*1.6'), ('c_roof_idle_09', 'c_roof_idle_03', 'c_roof_idle_08')),
                                (('c_applause_01', 'c_applause_02', 'c_applause_01*1.12'), ('c_applause_02', 'c_applause_03', 'c_applause_02'))),
                      # sun through the clouds: (middle, ring, lowest, highest) in metres. Sizes, lives and how many are the file's
                      'rays': ((51.3, 0, 17.9), 175, 6, 46)},
          # first try, not checked against the game yet
          'abbeyroad01': {'room': lambda chain, x: 'Studio', 'crowds': (), 'card': 75.0, 'film': True, 'measured': True, 'layouts': True, 'loose': 'main_room_no_color.env',
                          # the film look on top of the lamps, measured on Here Comes The Sun: the same room is (50, 36, 30) there and (45, 27, 21) without it
                          'look': ([.92, .04, .04, .027], [.04, .92, .04, .034], [.04, .04, .92, .029]),
                          # lights off: about twice the light the game dims this room to for its spots, so that people can still find their way. The control room stays on behind its window
                          'dim': (.06, .42, ('control_room_main_light.lit',), ('control_room.env',)),
                          'scroll': ('ashtray_smoke.mat',), 'lend': {'white_wall.mat': 'control_room.env'}, 'undimmed': ('altec.mat',),
                          # the control room's door stands open, and the shade painted on it is gone with it. Its back wall is gone too: the builder adds a room there
                          'hide': ('control_room_door.mesh', 'window_handle01.mesh'), 'cutout': (('oc_control_room', (-11.6, 3.5, -6.6), (-11.545, 5.7, -5.3)), ('oc_control_room', (-11.75, 4.3, -5.72), (-11.5, 4.55, -5.48)), ('oc_control_room', (-17.1, 3.4, -7.4), (-16.95, 6.7, -1.1)), ('white_wall', (-17.1, 3.4, -7.4), (-16.95, 6.7, -1.1)))},
          # every shot fills the room with a crowd list of its own, over the same floor. crowd_main is the one that covers all of it
          'cavern': {'room': lambda chain, x: 'Stage', 'crowds': (('crowd_main.crd', 600),), 'card': 75.0, 'film': True, 'measured': True, 'level': True, 'wide': 10.0,
                     # its wide lamp: how bright, and how much of its length shows. And a lamp whose cone is wider and weaker than its numbers say
                     'haze': (.5 / 2.65, .538), 'cones': {'floor_spot_right.lit': (2.0, .45)},
                     'smoke': True, 'mood': 0,
                     # the crowd: the game turns its lamps round with the camera, so from the stage you see faces and from the back of the
                     # room only shapes. One light from the stage does both. (way it shines, share of the lamp, all around, (from, to, how much is left))
                     'front': ((.2, -.35, .91), .62, .045, (4, 17, .4)),
                     'beam_full': True,       # its projected lamps are as bright at the end as at the start (measured on the back wall)
                     # (women, men) for: standing about, dancing, going wild
                     'moves': ((('c_idle_02', 'c_tapfoot_78_01', 'c_dance_mel_78_04'), ('c_idle_02', 'c_tapfoot_78_01', 'c_dance_mel_78_04')),
                               (('c_dance_mel_112_01', 'c_dance_mel_78_03', 'c_clap_112_01'), ('c_dance_mellow_112_01', 'c_dance_mel_78_03', 'c_clap_112_01')),
                               (('c_dance_int_112_02', 'c_excited_01', 'c_applause_03'), ('c_dance_int_112_03', 'c_dance_excited_112_01', 'c_applause_03')))}}
# The performance spaces (there is no 05; 02rev is Revolution's). 'drop': what belongs to the little pictures other cameras film. 'throws': the picture a lamp
# throws when a song begins. 'swap': looks of the same place, each with other materials on some meshes; 'pics' and 'scroll' come from the animation that runs then
GOBO = ('gobo01.mat', 'gobo02.mat', 'spotlight_mask.mat', 'white.mat')
# 'films': looks whose lamp throws a moving picture: (name, little scene, its seconds and (first, last frame, speed), lamp, how much brighter, frame of the lamp's own animations)
TURNING = tuple((n, s, 60, (0, 3600, 2.0)) for n, s in (('Stripes', 'gobo_bw_stripes01'), ('More stripes', 'gobo_bw_stripes02'), ('Rays', 'performance_space04_gobo')))
# the last two: the frames of light_trans01.anim and of pointlight_color.anim that the look's own trigger (gobo_earth.trig...) plays
REVOLT = (('Earth', 'rev_earth', 20, (0, 300, .5), 1, 0), ('Peace', 'rev_peace', 14.286, (0, 300, .7), 3, 1), ('Soldiers', 'rev_soldier', 3.333, (0, 10, .1), 11, 1), ('Flowers', 'rev_flower', 6.667, (0, 200, 1.0), 7, 2), ('Fists', 'rev_fist', 28.571, (0, 600, .7), 3, 1),
          ('All right', 'rev_peace', 14.286, (0, 300, .7), 3, 1), ('Bombs', 'rev_bomb', 9.333, (0, 280, 1.0), 7, 3))
FOG = (('fog', ('fog_left.part', 'fog_middle.part', 'fog_right.part'), 30),)      # 'bits': what floats in the air, for TBRBBits.shader
for _n, _v in {'01': {'bits': (('sparkles', ('sparkles.part',), 4),), 'films': tuple(x + ('floor_spot_drum.lit', 1, None) for x in TURNING), 'swap': (('Plain', {}),) + tuple((x[0], {}) for x in TURNING), 'throws': {'floor_spot_drum.lit': 'floor_spot.tex'}, 'drop': GOBO}, '02': {'bits': FOG, 'spots': True, 'drop': GOBO}, '04': {'drop': GOBO, 'films': tuple(x + ('union_jack_gobo.lit', 2.5, None) for x in TURNING), 'swap': (('Plain', {}),) + tuple((x[0], {}) for x in TURNING)},
               '02rev': {'bits': FOG, 'away': 1.3057, 'dry': ('stage_curtain', 'super_beatle'), 'hue': {'fist01.mat': (1.0, .315, .4), 'fist02.mat': (1.0, 1.0, 1.0)}, 'inside': {'fist01.mat': (1, 1, 1), 'fist02.mat': (1, .51, .58)},
                         'tint': {'Fists': (3.2, 2.3, 1.0), 'Peace': (2.0, 1.2, .55), 'All right': (2.0, 1.2, .55), 'Flowers': (2.0, 1.4, .55), 'Bombs': (1.7, 1.5, .65)}, 'films': tuple(x[:4] + ('projection01.lit', 1, x[4], x[5]) for x in REVOLT), 'swap': (('Plain', {}),) + tuple((x[0], {'stage_curtain.mesh': 'stage_curtain_render.mat'}) if x[0] != 'All right' else ('All right', {'stage_curtain.mesh': ('wall_text.mat', 'stage_curtain_render.mat')}) for x in REVOLT) + (('Factory', {'stage_curtain.mesh': 'wall_factory.mat'}), ('Marching', {'stage_curtain.mesh': 'wall_soldiers.mat'})),
                         # wall.anim: other pictures straight on the curtain. How bright: measured in a video of the song, they are much fainter than the file says
                         'like': {'wall_factory.mat': ('stage_curtain01.mat', 'factory.tex', (.55, .89, .39)), 'wall_soldiers.mat': ('stage_curtain01.mat', 'soldier_wall.tex', (1, 1, 1)), 'wall_text.mat': ('stage_curtain01.mat', 'allright.tex', (1, 1, 1))}, 'drifts': {'wall_factory.mat': [.6, 0]}, 'cues': (('Factory', 1), ('Marching', 0)),
                         # its second mic was left at the side of the stage. It goes in front of Paul, as far from him as John's is from John, where they stand for a song John sings
                         'beside': ('mic_budokan01', 'mic_budokan', 'paul', 'john', 4),
                         'shown': {'stage_curtain_render.mat': .4, 'wall_factory.mat': .45, 'wall_soldiers.mat': .5, 'wall_text.mat': .2},
                         'drop': GOBO + ('all.mat', 'earth.mat', 'explosion_anim.mat', 'fist01.mat', 'fist02.mat', 'flower.mat', 'light.mat', 'peace.mat', 'right.mat', 'soldier01.mat', 'stars.mat')},
               '03': {'films': (('Flowers', ('flowers', ('flower02.part', 'flower01.part', 'light_projector.mesh'), 'render_cam.cam'), 40, None, 'flower_projection01.lit', 1, None),), 'swap': (('Plain', {}), ('Flowers', {}), ('Hula girls', {})), 'throws': {'flower_projection01.lit': 'light_projector.tex', 'flower_projection02.lit': 'light_projector.tex'},
                      'drop': ('dancer.mat', 'light_projector.mat', 'rainbow.mat', 'renderlady.mat', 'renderlady_back01.mat', 'renderlady_back02.mat', 'renderlady_back03.mat', 'stage_curtain_nopix.mat', 'render_curtain_nopix.mat')},
               '06': {'shown': {'clouds.mat': 1.0, 'zig_zags.mat': 1.0}, 'hide': ('curtain_render.mesh', 'curtain_mask.mesh'), 'pics': {'point_lines.mat': 'point_lines_spin.tex', 'dots.mat': 'dots_spin.tex', 'blocks.mat': 'blocks_spin.tex'},
                      'scroll': ('point_lines.mat', 'dots.mat', 'blocks.mat', 'clouds.mat', 'cloud_mask.mat', 'zig_zags.mat', 'zig_zag_mask.mat'), 'scroll_in': 'curtain_mat_spins.anim',
                      'swap': (('Plain', {}), ('Lines', {'curtain_render.mesh': 'point_lines.mat'}), ('Dots', {'curtain_render.mesh': 'dots.mat'}), ('Blocks', {'curtain_render.mesh': 'blocks.mat'}),
                               ('Clouds', {'curtain_render.mesh': 'clouds.mat', 'curtain_mask.mesh': 'cloud_mask.mat'}), ('Zig zags', {'curtain_render.mesh': 'zig_zags.mat', 'curtain_mask.mesh': 'zig_zag_mask.mat'}))}}.items():
    VENUES['performancespace' + _n] = dict({'room': lambda chain, x: 'Mics' if any(c.startswith('mic_') for c in chain) else 'Stage', 'crowds': (), 'card': 75.0, 'film': True, 'measured': True, 'still': True}, **_v)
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
    m = re.search(rb'\x00\x00\x00[\x05-\x40]([\w .-]{1,60}\.lit)', chunk[o:])
    L['owner'] = m.group(1).decode() if m else ''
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
            'lens': lens, 'size': size, 'offset': off, 'color': _beam(chunk)}


def _beam(chunk):
    """the colour saved with a lamp's beam, times its strength"""
    i = chunk.find(b'light_beam_x_section')
    i = chunk.find(b'.tex', i) + 4
    if i < 4 or i + 57 > len(chunk):
        return (1.0, 1.0, 1.0)
    try:                                                               # a list of who it follows comes first
        o = i + 8
        for _ in range(struct.unpack_from('>I', chunk, o)[0]):
            o += len(_s(chunk, o + 4)[0]) + 4
        i = o - 8
    except (ValueError, struct.error, UnicodeDecodeError):
        pass
    v = _f(chunk, i + 37, 5)
    return tuple(v[4] * x for x in v[:3]) if all(0 <= x < 20 for x in v) else (1.0, 1.0, 1.0)


def _bank(me, box, rows):
    """takes the painted strips inside a box out of a mesh and notes where each one's feet were, in Unity's metres"""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); todo = set(bm.faces); gone = []
    T = lambda p: Vector((-p.x, p.z, -p.y))
    while todo:
        f = todo.pop(); one, look = {f}, [f]
        while look:
            for e in look.pop().edges:
                for g in e.link_faces:
                    if g in todo:
                        todo.discard(g); one.add(g); look.append(g)
        P = [T(v.co) for f in one for v in f.verts]; low = min(p.y for p in P)
        if all(a <= x <= b for p in P for x, a, b in zip(p, *box)):
            feet = [p for p in P if p.y < low + .3]; a = min(feet, key=lambda p: p.x); rows.append((a, max(feet, key=lambda p: (p - a).length))); gone += one
    if gone:
        bmesh.ops.delete(bm, geom=gone, context='FACES'); bm.to_mesh(me)
    bm.free()


def _curve(keys, frames):
    """a PropAnim's smooth keys (value, frame), one value per frame"""
    out = []
    for f in range(frames):
        i = max(0, next((j for j, k in enumerate(keys) if k[1] > f), len(keys)) - 1); a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
        u = min(1, max(0, (f - a[1]) / (b[1] - a[1]))) if b[1] > a[1] else 0; u = u * u * (3 - 2 * u)
        out.append(a[0] + (b[0] - a[0]) * u)
    return out


def _colours(mi, chunk, name):
    md = mi.parse_mesh_entry(chunk, name)
    return [v['colour'] if isinstance(v, dict) else v.colour for v in md['verts']]


def export_world(root, venue, folder, log=print):
    c = ua._core()
    mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer')
    V = VENUES.get(venue, {'room': lambda chain, x: 'Stage'})
    path = os.path.join(root, 'world', venue, 'gen', venue + V.get('file', '') + '.milo_xbox')
    if not os.path.exists(path):                                       # Abbey Road and the performance spaces live one folder down
        path = os.path.join(root, 'world', 'dreamscape', venue, 'gen', venue + '.milo_xbox')
    hx = c.read_milo_set(path)
    os.makedirs(os.path.join(folder, 'Textures'), exist_ok=True)
    coll = bpy.data.collections.new(venue); bpy.context.scene.collection.children.link(coll)
    objs = c.build_set_walk(path, coll, log, venue)
    for f, (names, e_) in V.get('rigged', {}).items():                 # a prop that hangs on bones (the singers' mics) is no set piece to the importer: every copy, as it stands
        its = [(n, W, has) for n, W, p, has in hx['insts'] if p.endswith('/' + f + '.milo')]; first = next((W for _, W, has in its if has), None); objs = list(objs)
        for m in hx['meshes'] if first is not None else ():
            if m[0] not in names:
                continue
            o = mi.build_mesh_object(bpy.context, mi.parse_mesh_entry(m[1], m[0]), None, path); me = o.data
            for g in list(o.vertex_groups):
                o.vertex_groups.remove(g)
            for n, W, _ in its:
                q = bpy.data.objects.new(m[0], me); coll.objects.link(q); q.matrix_world = W @ first.inverted() @ m[2]
                q['milo_material'] = o.get('milo_material', ''); q['tbrb_milo'] = m[0]; q['tbrb_chain'] = [n]; q['tbrb_env'] = e_; objs.append(q)
            bpy.data.objects.remove(o, do_unlink=True)
    for f, keep in V.get('also', ()):                                  # screens and painted people are in another file
        p2 = os.path.join(root, 'world', venue, 'gen', venue + f + '.milo_xbox'); h2 = c.read_milo_set(p2)
        objs = list(objs) + [o for o in c.build_set_walk(p2, coll, log, venue) if keep(o.get('tbrb_milo') or '')]
        for k in ('mats', 'texs', 'fx', 'group_chunks', 'groups', 'showing'):
            for n, x in h2[k].items():
                hx[k].setdefault(n, x)
        hx['meshes'] = list(hx['meshes']) + [m for m in h2['meshes'] if keep(m[0])]

    # ---- lights, environs, groups
    lit, env, spots, looks = {}, {}, {}, {}
    for (t, n), ch in hx['fx'].items():
        if t == 'Light':
            lit[n] = light(c, ch)
        elif t == 'Environ':
            env[n] = c._lk_env(ch)
    # a light can borrow its colour from another one, whose name it carries. What it has saved itself is then a leftover
    for n, L in list(lit.items()):
        o = lit.get(L['owner'])
        if o and o is not L:
            L['color'] = o['color']
    for n, t in V.get('throws', {}).items():
        lit[n]['tex'] = t
    was = {n: e['ambient'] for n, e in env.items()}
    for e in env.values():
        if not V.get('measured'):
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
    if V.get('dim') and not off['lit']:
        k_, a_, keep, rooms = V['dim']; off = {'lit': {n: (tuple(x * k_ for x in (V.get('lamps', {}).get(n) or L['color'])), L['range']) for n, L in lit.items() if n not in keep},
                                               'env': {n: tuple(x * a_ for x in e['ambient']) for n, e in env.items() if n not in rooms}, 'spot': {'': (0, 0, 0)}}
    for n, (col, rng) in on['lit'].items():                            # what's saved in a Light is often a leftover
        if n in lit:
            lit[n]['color'] = col; lit[n]['range'] = rng
    for n, col in V.get('lamps', {}).items():
        if n in lit:
            lit[n]['color'] = col
    grp_env = {}
    for g, ch in hx['group_chunks'].items():
        n = next((n for n in env if struct.pack('>I', len(n)) + n.encode() in ch), None)
        if n:
            grp_env[g] = n

    mats = {}

    def material(n, ch, key=None):
        s = ti.parse_mat(ch, n); s['lk'] = c._lk_mat(c.plain_mat(ch)); mats[key or n] = s
        if 'per_pixel_lit' not in s:                                   # Green Day says how: 0 per corner, more is per pixel
            s['per_pixel_lit'] = s.get('lighting_mode', 0) > 0
    for n, ch in hx['mats'].items():
        material(n, ch)
    for n, t in V.get('pics', {}).items():
        mats[n]['diffuse'] = t
    for n, (src, t, col) in V.get('like', {}).items():
        mats[n] = dict(mats[src], diffuse=t, color=(*col, 1.0), lk=dict(mats[src]['lk'], color=(*col, 1.0), env=False))
    # Props come from different files that may use one name for different materials: most of the rooftop's are called '01 - Default'
    own = {}; from_file = {getattr(e.obj, 'file_path', ''): e.dir for e in top.entries if e.type == 'WorldInstance' and getattr(e, 'dir', None)}
    for e in top.entries:
        d = (getattr(e, 'dir', None) or from_file.get(getattr(e.obj, 'file_path', ''))) if e.type == 'WorldInstance' else None
        for x in d.entries if d else ():
            if x.type == 'Mat' and id(x) in walk.spans:
                a, b = walk.spans[id(x)]; ch = walk.b[a:b]; ch = ch[:-4] if ch.endswith(b'\xad\xde\xad\xde') else ch
                if ch != hx['mats'].get(x.name):
                    key = '%s %s' % (os.path.basename(getattr(e.obj, 'file_path', '') or e.name).split('.')[0], x.name)
                    if key not in mats:
                        material(x.name, ch, key)
                    own[(e.name, x.name)] = key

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

    # ---- what moves: pictures that slide (Shea's crowd) and pieces that shake (its banners)
    scroll = dict(V.get('drifts', {})); slides, moves, hidden = {}, {}, {n for n, v in hx['showing'].items() if not v} - set(V.get('show', ())) | set(V.get('hide', ()))
    for an, ks in hx['propanims'].items():
        for what, prop, _, keys, *_ in ks:
            if V.get('scroll_in', an) == an and what in V.get('scroll', ()) and prop in ('tex_xfm x', 'tex_xfm y'):
                scroll.setdefault(what, [0, 0])['xy'.index(prop[-1])] = round((keys[-1][0] - keys[0][0]) / (keys[-1][1] - keys[0][1]) * 30, 4)
            elif prop == 'tex_xfm y' and not V.get('still'):
                slides.setdefault(what, keys)
    slide_ix = {n: i for i, n in enumerate(sorted(slides))}
    for an, ks in hx['propanims'].items():
        if 'banner' in an:
            for what, prop, _, keys, *_ in ks:
                if prop in ('position', 'rotation'):
                    moves.setdefault(what, {})[prop] = keys
    move_ix = {n: i for i, n in enumerate(sorted(moves))}

    # the clouds drift: which of them, and how many times their picture passes a second. The venue starts it all off at once
    drift, start = {}, hx['triggers'].get('ns_start.trig', b'')
    for e in top.entries:
        if e.type == 'MatAnim' and id(e) in walk.spans and start.find(e.name.encode()) > 0:
            a, b = walk.spans[id(e)]; m = re.search(rb'[\w .-]+\.mat', walk.b[a:b]); t = _f(start, start.find(e.name.encode()) + len(e.name) + 22)
            if m and 1 < t < 1e4:
                drift[m.group().decode().strip()] = round(1 / t, 6)

    chunks = {m[0]: m[1] for m in hx['meshes']}
    parts, skipped = {}, []
    if V.get('layouts'):
        _whose(objs, top, hx)
    lay = {} if V.get('file') else c.read_venue_layout(path) or {}
    lay = lay[0] if isinstance(lay, tuple) else lay
    # a song starts by putting the mics in front of the band. In the file they're parked wherever they were last left
    stands = {n: lay[n][0][0] @ W.inverted() for n, W, *_ in hx['insts'] if lay.get(n) and ('mic' in n or 'km54' in n) and lay[n][0][0].translation.length > 0}
    if V.get('beside'):
        stray, like, who, him, i = V['beside']; at = {n: W for n, W, *_ in hx['insts']}
        stands[stray] = Matrix.Translation(lay[who][i][0].translation - lay[him][i][0].translation) @ at[like] @ at[stray].inverted()
    for o in objs:
        n = next((x for x in list(o.get('tbrb_chain') or []) if x in stands), None)
        if n:
            o.matrix_world = stands[n] @ o.matrix_world
    # Abbey Road's file holds a whole room for each of its band layouts: where the mics, rugs, screens, couch and all the rest stand
    fits, fit_of, blocks = {}, {}, []
    if V.get('layouts'):
        inst = {n: W for n, W, *_ in hx['insts']}; rest = lambda n: lay[n][0][0] if n in stands else inst[n] if n in inst else hx['nodes'][n][1]
        moved = {n for n, v in lay.items() if n in inst or n in hx['nodes'] if not n.endswith(('.lit', '.trans', '.intr')) and any(m and (m[0].translation - rest(n).translation).length > .01 or m and (m[0].to_quaternion().rotation_difference(rest(n).to_quaternion())).angle > .001 for m in v)}
        for o in objs:
            w_ = tuple(dict.fromkeys(x for x in [o.get('tbrb_milo') or ''] + list(o.get('tbrb_chain') or []) if x in moved))
            if w_:
                fit_of[o.name] = w_; fits.setdefault(w_, len(fits)); blocks.append((w_, o.name, o.matrix_world.copy(), [Vector(x) for x in o.bound_box]))
    # the looks: copies of a few meshes, each wearing that look's material
    for i, (nm, wear) in enumerate(V.get('swap', ())):
        for o in [o for o in objs if o.get('tbrb_milo') in wear and 'tbrb_room' not in o]:
            for m_ in (lambda x: x if isinstance(x, tuple) else (x,))(wear[o['tbrb_milo']]):      # one picture, or some on top of each other
                q = o.copy(); coll.objects.link(q); q['milo_material'] = m_; q['tbrb_room'] = 'Look %d %s' % (i, nm); objs.append(q)
    twin_env = {}
    for o in objs:
        chain = list(o.get('tbrb_chain') or []); e_ = o.get('tbrb_env') or next((grp_env[x] for x in chain if x in grp_env), None)
        for x in chain if e_ else ():
            twin_env.setdefault(x.rstrip('0123456789'), e_)
    for o in objs:
        n = o.get('tbrb_milo') or ''
        mn = o.get('milo_material') or ''
        chain = list(o.get('tbrb_chain') or [])
        if o.type != 'MESH' or not o.data.polygons:
            continue
        mn = next((own[(x, mn)] for x in chain if (x, mn) in own), mn)
        if (n in cans and 'tbrb_env' not in o) or mn not in mats or mn in V.get('drop', ()) or n in hidden and 'tbrb_room' not in o or mn.startswith('cop_bone') or 'Crowd_mesh.grp' in chain or 'Crowd_mesh_street.grp' in chain:
            skipped.append(o.name); continue
        s = mats[mn]
        lk = s['lk']
        en = o.get('tbrb_env') or next((grp_env[x] for x in chain if x in grp_env), None)
        if en is None and chain:                                       # a second copy of a prop (John's mic) stands in the same light as the first
            en = twin_env.get(chain[0].rstrip('0123456789'))
        if en is None and ('mic' in o.name or 'mic' in mn):
            en = 'mics.env' if 'mics.env' in env else V.get('loose')
        en = en or V.get('lend', {}).get(mn)
        if V.get('place') and lk['env']:
            en = V['place'](en, sum((o.matrix_world @ Vector(b) for b in o.bound_box), Vector()) / 8 * INCH, env)
        if en is None and V.get('loose') and any(x[0] in chain for x in hx['insts']):
            en = V['loose']
        x = sum((o.matrix_world @ Vector(b)).x for b in o.bound_box) / 8
        room = o.get('tbrb_room') or V['room'](chain, x)
        r3 = lambda v: tuple(round(x, 4) for x in v)
        sky = hx['groups'].get('skybox.grp', []); layer = sky.index(n) + 1 if n in sky and V.get('rays') else 0
        key = (room, en if lk['env'] else '', s['diffuse'], s['normal'], s['specular'], s['emissive'], lk['blend'], lk['cull'],
               r3(s['specular_rgb']), round(s['specular_power'], 3), r3(s['rim_rgb']), round(s['rim_power'], 3),
               bool(s['rim_always_show']), bool(s['per_pixel_lit']), bool(s['proj_lights']), round(s['de_normal'], 3),
               r3(lk['uv']) if lk['gen'] == 1 and mn not in slides else (), bool(lk['repeat']), bool(s.get('environ_map')), s.get('next_pass') or '', round(s.get('emissive_multiplier') or 0, 3) if s['emissive'] else 1, round(lk['cut_at'], 3) if lk['cut'] else 0, mn in slides, n in moves, layer, drift.get(mn, 0) if layer else tuple(scroll.get(mn, ())) or 0)
        if o.name in fit_of:                                           # what moves with the layouts is drawn apart from what never does
            key = key[:-3] + (True,) + key[-2:]
        if mn in slides:                                               # one draw call a tier: where the picture sits goes into the mesh
            key = key[:6] + (1,) + key[7:]
        # a clean copy in metres, with material colour x the mesh's own vertex colour baked into the vertices
        me = o.data.copy(); W3 = o.matrix_world.to_3x3(); raw = [tuple((W3 @ x.vector).normalized()) for x in me.corner_normals] if V.get('measured') else None
        me.transform(o.matrix_world)
        if raw:                                                        # normals go through the same matrix as the corners, stretched and mirrored as it may be: Blender would put that right, the game doesn't
            me.normals_split_custom_set(raw)
        # (a mirrored piece stays inside out: the game doesn't turn it back, and Shea's lit galleries only show because of that)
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
        # where a lamp throws a picture (the rooftop's planks), the game leaves the material's own colour out (measured there)
        lamp_floor = V.get('measured') and not V.get('beam_full') and s['proj_lights'] and s['per_pixel_lit'] and any(lit[x]['type'] == 3 for x in (env.get(en) or {}).get('lights', ()) if x in lit)
        vals = []
        for l in me.loops:
            k = lk['color'] if not lamp_floor else (1, 1, 1, lk['color'][3])
            if o.get('milo_material') in V.get('shown', {}) and 'tbrb_room' in o:      # faded in by an animation
                k = _painted(V, o['milo_material'], room, s, k)[0]
            if vc:                                                     # 'prelit': the vertices' own colours instead of the material's (measured: Shea's stage)
                u = vc[l.vertex_index]
                k = ((u >> 16 & 255) / 255, (u >> 8 & 255) / 255, (u & 255) / 255, k[3] * (u >> 24 & 255) / 255)
            vals += [min(1.0, max(0.0, x)) for x in k]
        a.data.foreach_set('color_srgb', vals)
        me.color_attributes.active_color = a
        if me.uv_layers:
            me.uv_layers[0].name = 'UVMap'
        if mn in slides and lk['gen'] == 1:
            for u in me.uv_layers[0].data:
                u.uv = (u.uv[0] + lk['uv'][9], u.uv[1] - lk['uv'][10])
        if mn in slides or n in moves or o.name in fit_of:                                 # which curve, which moving piece
            u2 = me.uv_layers.new(name='Which'); w2 = (slide_ix.get(mn, 0), fits[fit_of[o.name]] if o.name in fit_of else move_ix.get(n, 0))
            u2.data.foreach_set('uv', list(w2) * len(me.loops))
        q = bpy.data.objects.new(o.name, me); coll.objects.link(q)
        q.matrix_world = Matrix()
        parts.setdefault(key, []).append((q, mn))

    # ---- one mesh per material, light list and room
    floor = min((v.co.z for k, v_ in parts.items() for q, mn in v_ if mn.startswith('stage_area') for v in q.data.vertices), default=0.0)
    floor = -18.25 if floor < -40 else floor
    zs = [v.co.z for k, v_ in parts.items() for q, mn in v_ if q.name.startswith('stage_area.mesh') for v in q.data.vertices]
    floor = sum(zs) / len(zs) if zs else floor
    if (not zs or V.get('level')) and lay.get('john'):                                     # y 0 is where John stands
        floor = next((v[0].translation.z for v in lay['john'] if v[0].translation.length > 0), floor)
    M = Matrix.Scale(INCH, 4) @ Matrix.Translation((0, 0, -floor))
    U = lambda v: [round(-x, 5) if i == 0 else round(x, 5) for i, x in enumerate((lambda p: (p.x, p.z, -p.y))(M @ Vector(v)))]
    D = lambda v: [round(-v[0], 5), round(v[2], 5), round(-v[1], 5)]

    # (measured on the rooftop's brick and door: what is lit per corner shines all over, its shine map isn't looked at)
    materials, used = [], set()
    e_amb = lambda n: env[n]['owner'] if n in env and env[n]['owner'] in env and not V.get('measured') else n
    tx = ua.Textures(os.path.join(folder, 'Textures'), log)
    parsed = {}
    # what the mics and glass reflect. Every copy in a venue's file is the same six little pictures
    cubes = [walk.b[slice(*walk.spans[id(e)])] for e in top.entries if e.type == 'CubeTex' and id(e) in walk.spans]
    cube = tx.cube_faces(cubes[0], 'reflection.bytes') if cubes else None
    other = next((x for x in cubes if bytes(x) != bytes(cubes[0])), None)     # the props (mics, the organ) bring their own
    cube2 = tx.cube_faces(other, 'reflection_props.bytes') if other else None
    # which one a material reflects goes by the name it gives, in the file it comes from (Abbey Road: its own picture of the room is for the windows only)
    def of_file(d):
        have = {}
        for x in d:
            if x.type == 'CubeTex' and id(x) in walk.spans:
                have.setdefault(x.name, bytes(walk.b[slice(*walk.spans[id(x)])]))      # the props' copies come after the room's own
        for x in d:
            if x.type == 'Mat' and id(x) in walk.spans:
                b = have.get(next((n.decode() for n in re.findall(rb'[ -~]+\.cube', bytes(walk.b[slice(*walk.spans[id(x)])]))), ''))
                if b is not None:
                    reflect.setdefault(x.name, b)
    reflect = {}
    for e in top.entries:
        if e.type == 'WorldInstance' and getattr(e, 'dir', None):
            of_file(e.dir.entries)
    of_file(top.entries)

    for f in V.get('pictures', ()):                                    # props share their pictures in a file of their own
        for (ty, n), x in zip(*c.milo_entries(c.milo_unpack(open(os.path.join(root, *f.split('/')) + '.milo_xbox', 'rb').read()))):
            if ty == 'Tex':
                hx['texs'].setdefault(n, x)
    lost = set()

    def tex(name, kind):
        if name and name not in hx['texs'] and name not in lost:
            lost.add(name); log('  MISSING picture %s: no file that was read has it' % name)
        if not name or name not in hx['texs']:
            return ''
        if name not in parsed:
            try:
                parsed[name] = ti.parse_tex(hx['texs'][name], name)
            except Exception as x:
                log('  no picture %s: %s' % (name, x)); parsed[name] = None
        return tx.write(parsed, name, normal=kind == 'normal') if parsed[name] else ''

    def solid(name, obs):
        """Marked see-through, but really solid with holes in it at most? Then it's drawn as solid: it sorts itself, and nothing
        behind it is painted for nothing. Gives the alpha to cut at (0 = no holes), or None for real glass and glows"""
        import numpy as np
        for q, _ in obs:
            b = np.empty(4 * len(q.data.loops), 'f'); q.data.color_attributes[0].data.foreach_get('color', b)
            if b[3::4].min() < .99:
                return None
        if not name:
            return 0
        if not parsed.get(name):
            return None
        a = np.asarray(ti.decode_rgba(parsed[name]))[..., 3].astype('f'); a = a / 255 if a.max() > 1.001 else a
        if a.min() > .97:
            return 0
        return .5 if ((a > .1) & (a < .9)).mean() < .08 and a.mean() > .3 else None

    out, rows = [], []
    for key, obs in sorted(parts.items(), key=lambda x: (x[0][0], x[1][0][1])):
        room, en, dif, nrm, spc, emi, blend, cull, srgb, spow, rim, rpow, ralw, ppx, proj, deno, uv, rep, shiny, nxt, emul, cut, slide, move, layer, moving = key
        base = re.sub(r'[^\w-]+', '_', obs[0][1][:-4]).strip('_')
        name = '%s_%s' % (base, en[:-4]) if en else base
        k = name; i = 2
        while k in used:
            k = '%s_%d' % (name, i); i += 1
        used.add(k)
        e = env.get(en)
        ls = []; own_ = any(m in V.get('undimmed', ()) for _, m in obs)      # hangs in the control room, so it stays lit
        lamps = 0
        for ln in (e or {}).get('lights', []):
            L = lit.get(ln)
            # the game lights a thing with the first two ordinary lamps on its list and no more, dark ones included
            # (measured on Shea's outfield wall, barricades and stage, which list three)
            if L is not None and L['type'] in (0, 2):
                lamps += 1
                if lamps > 2:
                    continue
            if L is None or max(max(L['color']), max(off['lit'].get(ln, (L['color'],))[0])) <= 0 or (L['type'] == 3 and not proj):
                continue
            W = L['world']; cone = V.get('cones', {}).get(ln)
            if cone:
                L = dict(L, bottom=L['bottom'] * cone[0], top=L['top'] * cone[0], color=[x * cone[1] for x in L['color']])
            dark = off['lit'].get(ln, (L['color'], L['range'])) if not own_ else (L['color'], L['range'])
            ls.append({'name': ln[:-4], 'dark': [round(x, 4) for x in dark[0]], 'type': L['type'], 'pos': U(W.translation), 'color': [round(x, 4) for x in L['color']],
                       'dir': D((W.to_3x3() @ Vector((0, 1, 0))).normalized()), 'range': round(L['range'] * INCH, 4), 'fall': round((L['range'] if L['type'] == 3 and V.get('beam_full') else L['fall']) * INCH, 4),
                       'right': D((W.to_3x3() @ Vector((1, 0, 0))).normalized()), 'up': D((W.to_3x3() @ Vector((0, 0, 1))).normalized()),
                       'top': round(L['top'] * INCH, 4), 'bottom': round(L['bottom'] * INCH, 4), 'tex': tex(L['tex'], 'diffuse') if L['type'] == 3 else ''})
        if len(ls) > V.get('many', 4):
            log('  %s has %d lights, only 4 are kept' % (en, len(ls)))
        dif_file = tex(dif, 'diffuse')
        if blend == 3 and not base.startswith('sky') and not layer and not room.startswith('Look '):
            hole = cut or solid(dif, obs)
            if hole is not None:
                blend, cut = 1, hole
        glow, gcol = tex(emi, 'emissive'), [emul] * 3 + [0]                 # a second, additive layer is the same thing as a glow map
        n2 = mats.get(nxt)
        if n2 and n2['lk']['blend'] in (2, 4) and not glow and n2['diffuse']:
            a2 = n2['color'][3] if n2['lk']['blend'] == 4 else 1
            glow, gcol = tex(n2['diffuse'], 'diffuse'), [round(x * a2, 4) for x in n2['color'][:3]] + [float(n2['lk']['blend'] == 4)]
        elif n2:
            log('  %s: second layer %s left out' % (k, nxt))
        mat = bpy.data.materials.new(k); mat.use_nodes = False
        materials.append({'name': k, 'game': sorted({m for _, m in obs}), 'env': en, 'lit': bool(e), 'dim': V['dim'][1] if V.get('dim') and not e and blend == 1 else 1, 'ambient': [round(x, 4) for x in on['env'].get(e_amb(en), e['ambient'])] if e else [0, 0, 0],
                          'ambientDark': [round(x, 4) for x in (e['ambient'] if own_ else off['env'].get(e_amb(en), e['ambient']))] if e else [0, 0, 0],
                          'back': base.startswith('sky') or layer > 0, 'order': layer, 'drift': moving[0] if isinstance(moving, tuple) else moving, 'driftY': -moving[1] if isinstance(moving, tuple) else 0, 'lights': ls[:V.get('many', 4)], 'diffuse': dif_file, 'normal': tex(nrm, 'normal'), 'specularMap': tex(spc, 'specular') if ppx or not V.get('measured') else '', 'reflects': bool(shiny and cube), 'propCube': bool(cube2 and reflect.get(obs[0][1], bytes(cubes[0])) != bytes(cubes[0])),
                          'emissive': glow, 'glowColor': gcol, 'blend': blend, 'cull': cull, 'specular': srgb, 'power': spow, 'rim': rim, 'rimPower': rpow,
                          'cut': cut, 'bright': _painted(V, obs[0][1], key[0], mats[obs[0][1]], mats[obs[0][1]]['lk']['color'])[1] if obs[0][1] in V.get('shown', {}) and key[0].startswith('Look') else 0, 'dry': any(k.startswith(x) for x in V.get('dry', ())), 'slides': slide, 'moves': move, 'rimAlways': ralw, 'perPixel': bool(ppx), 'mixed': bool(not ppx and V.get('still') and any(l['type'] == 3 for l in ls)), 'deNormal': deno, 'tiling': [uv[0], uv[4], round(uv[9] + (.5 - .5 * uv[0] if V.get('still') else 0), 5), round(uv[10] + (.5 - .5 * uv[4] if V.get('still') else 0), 5)] if uv else [1, 1, 0, 0],      # the game turns and stretches a picture round its middle
                           'repeat': rep})
        for q, _ in obs:
            q.data.transform(M)
            for what, lo, hi in V.get('cutout', ()):
                if not base.startswith(what):
                    continue
                import bmesh
                bm = bmesh.new(); bm.from_mesh(q.data)
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(a <= x <= b for v in f.verts for a, x, b in zip(lo, (-v.co.x, v.co.z, -v.co.y), hi))], context='FACES'); bm.to_mesh(q.data); bm.free()
            if slide and V.get('bank'):
                _bank(q.data, V['bank'], rows)
            q.data.materials.clear(); q.data.materials.append(mat)
            for p in q.data.polygons:
                p.material_index = 0
        o = ua._join([q for q, _ in obs], '%s - %s' % (room, k))
        out.append(o)
    ua._fbx(os.path.join(folder, 'set.fbx'), out)

    man = {'measured': bool(V.get('measured')), 'cube': (cube or {}).get('file', ''), 'cubeSize': (cube or {}).get('size', 0), 'cubeMips': (cube or {}).get('mips', 0), 'cube2': (cube2 or {}).get('file', ''), 'cube2Size': (cube2 or {}).get('size', 0), 'cube2Mips': (cube2 or {}).get('mips', 0), 'venue': venue, 'materials': materials,
           'parts': [{'name': o.name, 'room': o.name.split(' - ')[0], 'tris': sum(len(p.vertices) - 2 for p in o.data.polygons)} for o in out],
           'lamps': [{'name': n[:-5], 'pos': U(s['world'].translation), 'dir': D((s['world'].to_3x3() @ Vector((0, 1, 0))).normalized()),
                      'length': round(s['length'] * INCH, 4), 'top': round(s['top'] * INCH, 4), 'bottom': round(s['bottom'] * INCH, 4),
                      'lens': s['lens'][:-4], 'color': [round(x, 3) for x in on['spot'].get(n, s['color'])], 'dark': [round(x, 3) for x in off['spot'].get(n, (0, 0, 0) if off['spot'] else s['color'])], 'size': round(s['size'] * INCH, 4), 'offset': round(s['offset'] * INCH, 4)} for n, s in spots.items() if s['can'] or (s['length'] and max(s['color']) > 0 and s['bottom'] * INCH < V.get('wide', 1e9))],
           'beam': tex('light_beam_x_section_3.tex', 'diffuse'), 'lensTex': tex('spot_lens.tex', 'diffuse'), 'lensTex01': tex('spot_lens01.tex', 'diffuse'),
           'people': []}
    for who in BAND + ('crowd',):
        e = env.get(who + '.env')
        if e:
            man['people'].append({'name': who, 'ambient': [round(x, 4) for x in e['ambient']],
                                  'lights': [{'color': [round(x, 4) for x in lit[n]['color']],
                                              'dir': D((lit[n]['world'].to_3x3() @ Vector((0, 1, 0))).normalized())}
                                             for n in e['lights'] if n in lit and max(lit[n]['color']) > 0]})
    if V.get('spots'):
        # a spotlight for each Beatle, off until somebody asks for one. The game's follow them about, so here they hang over their places the way Ringo's hangs over his
        r = next(l for l in man['lamps'] if l['name'] == 'ringo'); man['lamps'] = [l for l in man['lamps'] if l['name'] not in BAND]; man['spots'] = []
        place = {n: Vector(U(lay[n][0][0].translation)) for n in BAND}
        for n in BAND:
            feet = place[n]; up = Vector((feet.x, r['pos'][1], feet.z + (r['pos'][2] - place['ringo'].z))); way = (feet - up).normalized(); side = Vector((1, 0, 0)); side = (side - way * side.dot(way)).normalized()
            man['spots'].append({'name': n, 'type': 3, 'pos': [round(x, 4) for x in up], 'dir': [round(x, 4) for x in way], 'right': [round(x, 4) for x in side], 'up': [round(x, 4) for x in way.cross(side)], 'color': [2.6, 2.6, 2.6], 'range': r['length'], 'fall': r['length'], 'top': r['top'], 'bottom': r['bottom'], 'length': r['length']})
    man['setups'] = []
    for i in range(max((len(v) for v in lay.values()), default=0)):
        spots_ = []
        for who, v in lay.items():
            if i < len(v) and (who in BAND or 'mic' in who or 'km54' in who) and v[i][0].translation.length > 0:
                W = v[i][0]
                spots_.append({'name': who, 'pos': U(W.translation), 'dir': D((W.to_3x3() @ Vector((0, 1, 0))).normalized())})
        man['setups'].append({'spots': spots_})
    try:
        people(c, mi, ti, root, walk, top, hx, env, lit, off, folder, man, M, log, rows)
    except Exception as x:
        log('  no people: %r' % x); raise
    post(c, root, venue, folder, man)
    if V.get('look'):
        man['looks'].insert(0, dict({'name': 'film_%s_seen' % venue}, **dict(zip('rgb', V['look']))))
    # ---- flares: soft lights that always face you, sized by how much of the view they fill
    man['flares'] = []
    for e in top.entries:
        if e.type == 'Flare' and id(e) in walk.spans:
            ch = walk.b[slice(*walk.spans[id(e)])]; m = re.search(rb'[\w. ]+\.mat', ch)
            s = mats.get(m.group().decode().strip()) if m else None
            if s and s['diffuse'] and s['diffuse'] in hx['texs']:
                man['flares'].append({'pos': U(c._xfm_matrix(_f(ch, 69, 12)).translation), 'size': list(_f(ch, m.end(), 2)), 'tex': tex(s['diffuse'], 'diffuse'), 'color': [round(x, 4) for x in s['color'][:3]]})
    # ---- the cameras going off in the crowd: anywhere there's somebody painted
    if V.get('flashes') and 'cam_flash.tex' in hx['texs']:
        import random
        rnd = random.Random(3); at = [(q, p) for q in out if 'Which' in q.data.uv_layers for p in q.data.polygons]; man['flashes'] = []
        for q, p in rnd.sample(at, min(V['flashes'], len(at))):
            v = [q.data.vertices[i].co for i in p.vertices]; w = [rnd.random() + .01 for _ in v]; x = sum((a * b for a, b in zip(v, w)), Vector()) / sum(w); man['flashes'] += [round(-x.x, 3), round(x.z, 3), round(-x.y, 3)]
        man['flashTex'] = tex('cam_flash.tex', 'diffuse')
    if V.get('wide'):
        # The game draws a beam as a flat picture that turns with the camera, which can't work in VR. These are the same beams with
        # a real shape. Strength, width and fade were measured in the game: 2.65 times the lamp's colour at the most, which is a
        # seventh of the way down, then fading evenly to the end
        man['columns'] = [{'name': n[:-5], 'pos': U(s['world'].translation), 'dir': D((s['world'].to_3x3() @ Vector((0, 1, 0))).normalized()), 'length': round(s['length'] * V.get('haze', (1, 1))[1] * INCH, 3),
                           'width': round(.354 * s['top'] * INCH, 3), 'widens': round(1.06 * (s['bottom'] - s['top']) / s['length'], 4), 'color': [round(2.65 * V.get('haze', (1, 1))[0] * x, 4) for x in s['color']]}
                          for n, s in sorted(spots.items()) if s['length'] and not s['can'] and max(s['color']) > 0 and s['bottom'] * INCH >= V['wide']]
        man['filmed'] = True
    if V.get('film'):
        man['filmed'] = True
    if V.get('rays'):
        _sky(c, ti, walk, top, hx, mats, tex, U, D, V['rays'], man, folder)
    if V.get('smoke'):
        _smoke(c, walk, top, mats, tex, U, D, man)
    if V.get('layouts') or V.get('still'):
        _shots(path, U, D, folder, log)
    if V.get('bits'):
        from . import unity_green as ug
        ug.export_green(root, folder, None, log, (path, [((n, things, None), long, None) for n, things, long in V['bits']]), 'bits')
    if V.get('films'):
        _films(hx, V['films'], V.get('cues', ()), lit, U, D, path, folder, root, man, log, V)
    if venue == 'performancespace03':
        _hula(c, mi, hx, walk, root, folder, U, log)
    man['slideFrames'], man['slideSeconds'] = 20, 2.0; man['lookNames'] = [n for n, _ in V.get('swap', ())]
    man['slides'] = [{'name': n, 'at': [round(x, 5) for x in _curve(slides[n], 20)]} for n in sorted(slides)]
    if moves:
        _moves(hx, moves, M, folder, man)
    if fits:
        _layouts(fits, lay, rest, M, blocks, out, folder, man); _lamps_moved(hx, lit, materials, U, man)
    json.dump(man, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1)
    log('%s: %d meshes, %d materials, %d textures, %d triangles, %d lamps. Left out: %s' % (
        venue, len(out), len(materials), len(tx.files), sum(p['tris'] for p in man['parts']), len(man['lamps']), ', '.join(sorted(set(skipped)))))
    return man, out, U



def _hula(c, mi, hx, walk, root, folder, U, log):
    """the flower stage's hula girls (hula01.trig): one filmed dancer on 72 cards along the curtains, three of them one behind the other in changing
    colours. The song never switches them on. Writes dancers.json: for each colour a mesh (place, picture) and its colours over a loop"""
    from . import unity_dancer, unity_green as ug
    flip = unity_dancer.film(c, root, 'performancespace03', bytes(walk.b), os.path.join(folder, 'Textures', 'dancer.png'), log); out = []
    if not flip:
        return
    chunks = {m[0]: m for m in hx['meshes']}
    def shape(n):
        g = ug.plain_mesh(chunks[n][1])
        if g is None:
            try:
                d = mi.parse_mesh_entry(chunks[n][1], n); return [v['co'] for v in d['verts']], [(v['uv'][0], 1 - v['uv'][1]) for v in d['verts']], d['faces']
            except Exception:
                return shape(chunks[n][3]) if chunks[n][3] not in ('', n) else None
        return g[0], g[2], g[4]
    for mat in ('renderlady_back01.mat', 'renderlady_back02.mat', 'renderlady_back03.mat'):
        k = c._lk_mat(c.plain_mat(hx['mats'][mat])); uv = k['uv']; P, T, F = [], [], []
        for n in sorted(chunks):
            if not re.fullmatch(r'girl\d+\.mesh', n) or mat.encode() not in chunks[n][1]:
                continue
            W = hx['nodes'][n][1]; co, tx, fs = shape(n); a = len(P) // 3
            for v, t in zip(co, tx):
                P += U(W @ Vector([float(q) for q in v])); T += [round(float(t[0] * uv[0] + t[1] * uv[3] + uv[9]), 5), round(float(t[0] * uv[1] + t[1] * uv[4] + uv[10]), 5)]      # sized from the corner here: then each card shows just the whole of her
            F += [int(i) + a for f in fs for i in f]
        keys = next(x[3] for x in hx['propanims']['renderlady_back.anim'] if x[0] == mat and x[1] == 'color')       # 10 frames at one a beat
        out.append({'name': mat[:-4], 'at': P, 'uv': T, 'tris': F, 'alpha': round(k['color'][3], 4), 'long': 10 * ug.BEAT, 'peak': round(keys[1][1] * ug.BEAT, 4), 'one': [round(x, 4) for x in keys[0][0][:3]], 'two': [round(x, 4) for x in keys[1][0][:3]]})
    json.dump({'flip': flip, 'layers': out}, open(os.path.join(folder, 'dancers.json'), 'w')); log('  hula girls: %s cards' % ' + '.join(str(len(x['tris']) // 6) for x in out))


def _sky(c, ti, walk, top, hx, mats, tex, U, D, rays, man, folder):
    """the game's particles in the rooftop's sky, as cards the shader moves by itself (unity/TBRBSky.shader): sunbeams that come
    and go, and birds. Each row: place, way it goes (metres a second), size, seconds it lasts, when in that time it starts, strength"""
    import random
    import numpy as np
    rnd = random.Random(5); man['sky'] = []
    for e in top.entries:
        if e.type != 'ParticleSys' or id(e) not in walk.spans or 'intro' in e.name:
            continue
        a, b = walk.spans[id(e)]; d = walk.b[a:b]
        o = next((o for o in range(150, 240) if 20 <= _f(d, o) <= 2000 and _f(d, o) <= _f(d, o + 4) <= 5000 and _f(d, o + 8) == 1.0), None)
        v = _f(d, o, 48) if o else None; m = re.search(rb'[\w .-]+\.mat', d); mat = mats.get(m.group().decode().strip()) if m else None
        if not v or not mat:
            continue
        # life, box, speed, pitch, yaw, how many a frame, ..., size, ..., colours. The game counts 30 frames to the second
        life, speed, size, alpha = v[0:2], v[9:11], sorted(v[24:26]), (v[31] + v[35]) / 2
        if 'sun_rays' in e.name:
            mid, ring, low, high = rays; k = round(v[15] * sum(life) / 2 / 30); rows = []
            for i in range(k):
                t = (i + rnd.random()) / k * 2 * math.pi; rows += [round(x, 3) for x in (mid[0] + ring * math.sin(t), rnd.uniform(low, high), mid[2] + ring * math.cos(t), 0, 0, 0, rnd.uniform(*size) * INCH, rnd.uniform(*life) / 30, rnd.random(), 1)]
            man['sky'].append({'name': 'Sunbeams', 'tex': tex(mat['diffuse'], 'diffuse'), 'blend': mat['lk']['blend'], 'color': list(mat['color']), 'bird': False, 'middle': list(mid), 'rows': rows})
        elif alpha > .01:
            i = d.find(b'\x00\x00\x00\x09'); W = c._xfm_matrix(_f(d, i + 4, 12)); k = max(1, min(4, round(v[15] * life[0]))); rows = []
            for i in range(k):
                q = W @ Vector((rnd.uniform(v[3], v[6]), rnd.uniform(v[4], v[7]), rnd.uniform(*sorted((v[5], v[8]))))); w = (W.to_3x3() @ Vector((rnd.uniform(-.06, .06), 1, rnd.uniform(-.03, .03)))).normalized()
                rows += [round(x, 3) for x in U(q) + [x * rnd.uniform(*speed) * 30 * INCH for x in D(w)] + [rnd.uniform(*size) * INCH, life[0] / 30, (i + rnd.random() * .7) / k, alpha]]
            grp = next((g for g in man['sky'] if g['bird']), None)
            if grp is None:
                px = [np.array(ti.decode_rgba(ti.parse_tex(hx['texs']['bird02_0%d.tex' % j], '')), 'f')[::1] for j in (1, 2, 3, 4, 5)]     # the wings: five pictures side by side
                px = [(q * (255 if q.max() <= 1.001 else 1)).reshape(128, 2, 128, 2, 4).mean((1, 3)) for q in px]
                ua.write_png(os.path.join(folder, 'Textures', 'birds.png'), np.concatenate(px, 1).clip(0, 255).astype('uint8'))
                man['sky'].append({'name': 'Birds', 'tex': 'birds.png', 'blend': 3, 'color': [.1176, .1176, .1176, 1], 'bird': True, 'middle': [0, 0, 0], 'rows': rows})
            else:
                grp['rows'] += rows


def _smoke(c, walk, top, mats, tex, U, D, man):
    """the Cavern's smoke in the side arches, the smoke that shows in the wide lamp's light, and the dust over the stage. As many
    puffs as the file keeps alive. Rows as in _sky, but 'way' is half the box a puff turns up in"""
    import random
    rnd = random.Random(9); man['sky'] = []; kinds = {}
    for e in top.entries:
        if e.type != 'ParticleSys' or id(e) not in walk.spans:
            continue
        a, b = walk.spans[id(e)]; d = walk.b[a:b]; m = re.search(rb'[\w .-]+\.mat', d); mat = mats.get(m.group().decode().strip()) if m else None
        kind = 'Smoke' if 'blue' in e.name else 'Dust' if 'dust' in e.name else None
        if not mat or not kind:
            continue
        v, W = _f(d, 180, 28), c._xfm_matrix(_f(d, 94, 12)); lo, hi = Vector(v[3:6]), Vector(v[6:9]); w, h = sorted(v[0:2]), v[24:26]
        box = [abs(y - x) / 2 for x, y in zip(lo, hi)]
        g = kinds.setdefault(kind, {'name': kind, 'tex': tex(mat['diffuse'], 'diffuse'), 'blend': 4, 'bird': False, 'puff': True, 'middle': [0, 0, 0], 'rows': [],
                                    'color': [x * mat['color'][3] for x in mat['color'][:3]] + [1.0], 'color2': [1, 1, 1], 'tall': v[2]})
        p = U(W @ ((lo + hi) / 2)); half = [abs(x) for x in D(W.to_3x3() @ Vector((box[0], 0, 0)))]
        for k in ((0, box[1], 0), (0, 0, box[2])):
            half = [x + abs(y) for x, y in zip(half, D(W.to_3x3() @ Vector(k)))]
        n = max(1, round((v[15] + v[16]) / 2 * sum(w) / 2))
        for i in range(n):
            g['rows'] += [round(x, 4) for x in p + [x * INCH for x in half] + [sum(h) / 2 * INCH, rnd.uniform(*w) / 30, (i + rnd.random() * .8) / n, 1]]
    if 'Smoke' in kinds:
        kinds['Smoke']['color'][:3] = [.111, .139, .12]; kinds['Smoke']['color2'] = [.93, .79, 1.13]            # its two colours, the second as a share of the first
    # the puffs that show in the wide lamp's light, under the arch of the roof
    col = (man.get('columns') or [None])[0]; fog = mats.get('beam_fog03.mat')
    if col and fog:
        man['fog'] = tex(fog['diffuse'], 'diffuse'); g = kinds['Fog'] = {'name': 'Fog', 'tex': man['fog'], 'blend': 4, 'bird': False, 'puff': True, 'middle': [0, 0, 0], 'rows': [], 'color': [.22 * x for x in col['color']] + [1.0], 'color2': [1, 1, 1], 'tall': .7}
        for i in range(6):
            g['rows'] += [round(x, 4) for x in [col['pos'][0], 3.3, col['pos'][2] - 2] + [2.2, .5, 4.5] + [3.2, 34 + i, (i + rnd.random() * .8) / 6, 1]]
    man['sky'] = [kinds[k] for k in sorted(kinds)]


def _whose(objs, top, hx):
    """Three mics use one stand, and a board on the wall has the same name as a mic's arm. Which copy belongs to what goes by
    where it stands, not by the name"""
    has = {}
    for e in top.entries:
        d = getattr(e, 'dir', None) if e.type == 'WorldInstance' else None
        for x in d.entries if d else ():
            if x.type == 'Mesh':
                has.setdefault(x.name, []).append(e.name)
    at = {n: W.translation for n, W, *_ in hx['insts']}; room = {e.name for e in top.entries if e.type == 'Mesh'}; twins = {}
    for o in objs:
        n = o.get('tbrb_milo')
        if n and len(has.get(n, ())) + (n in room) > 1:
            twins.setdefault(n, []).append(o)
    for n, obs in twins.items():
        if len(obs) < 2:
            continue
        ways = sorted(((o.matrix_world.translation - at[i]).length, k, i) for k, o in enumerate(obs) for i in has[n] if i in at); done = set(); used = set()
        for far, k, i in ways:
            if k in done or i in used or far > 80:
                continue
            done.add(k); used.add(i); o = obs[k]; tail = [x for x in list(o.get('tbrb_chain') or []) if x.endswith('.grp') and x != 'shared.grp']; o['tbrb_chain'] = [n, i] + tail
        for k, o in enumerate(obs):
            if k not in done:                                          # the room's own
                o['tbrb_chain'] = [n]


def _layouts(fits, lay, rest, M, blocks, out, folder, man):
    """Every layout of the room, as matrices the shader stands each piece up with (one row a layout, whole numbers of 4 bytes),
    and a box round every piece, for something to bump into"""
    import numpy as np
    T = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1))) @ M; Ti = T.inverted(); n = max(len(v) for v in lay.values()); rows = np.zeros((n, len(fits) * 3, 4), 'f')
    for w, i in fits.items():
        for k in range(n):
            d = Matrix()
            for x in w:                                                # from the piece itself out to the group it stands in
                d = ((lay[x][k][0] @ rest(x).inverted()) if lay[x][k] else Matrix()) @ d
            rows[k, i * 3:i * 3 + 3] = np.array(T @ d @ Ti)[:3]
    rows.astype('<f4').tofile(os.path.join(folder, 'layouts.bytes')); man['moveWidth'], man['moveFrames'], man['layouts'] = len(fits) * 3, n, n
    box = {}
    for o in out:
        if 'Which' in o.data.uv_layers:
            u, W = o.data.uv_layers['Which'].data, o.matrix_world
            for p in o.data.polygons:
                b = box.setdefault(round(u[p.loop_indices[0]].uv[1]), [[1e9] * 3, [-1e9] * 3])
                for v in p.vertices:
                    c = W @ o.data.vertices[v].co; c = (-c.x, c.z, -c.y)
                    for a in range(3):
                        b[0][a] = min(b[0][a], c[a]); b[1][a] = max(b[1][a], c[a])
    man['pieces'] = [{'name': '/'.join(w), 'low': [round(x, 4) for x in box[i][0]], 'high': [round(x, 4) for x in box[i][1]]} for w, i in fits.items() if i in box]
    # something to bump into for each thing big enough: not what lies on the floor, and not the mics, which people should be able to walk up to
    man['solids'] = []
    for w, name, W, bb in blocks:
        lo, hi = [min(b[a] for b in bb) for a in range(3)], [max(b[a] for b in bb) for a in range(3)]; ax = [T.to_3x3() @ (W.to_3x3() @ Vector([hi[a] - lo[a] if a == j else 0 for a in range(3)])) for j in range(3)]
        up = max(range(3), key=lambda j: abs(ax[j].normalized().y) if ax[j].length > 1e-6 else 0)
        if ax[up].length < .2 or any(x in ''.join(w) for x in ('wires', 'rug', 'clutter', 'ashtray', 'neumann', 'akg', 'stc', 'music_stand', 'pillow', 'guitar_stand')):
            continue
        if 'shadow' in name and 'screen_drum' in ''.join(w):              # three screens in one mesh: each one's shadow on the floor tells where it stands
            c = T @ (W @ ((Vector(lo) + Vector(hi)) / 2)); a = max(ax, key=lambda x: x.length).normalized()
            man['solids'].append({'piece': fits[w], 'name': name, 'pos': [round(c.x, 4), 1.05, round(c.z, 4)], 'up': [0, 1, 0], 'side': [round(x, 5) for x in a], 'size': [1.35, 2.1, .12]}); continue
        if 'shadow' in name or name.startswith(('screen_drum', 'couch_retro_legs', 'steinwaygrand_a')):
            continue
        side = (up + 1) % 3
        man['solids'].append({'piece': fits[w], 'name': name, 'pos': [round(x, 4) for x in T @ (W @ ((Vector(lo) + Vector(hi)) / 2))], 'up': [round(x, 5) for x in ax[up].normalized()], 'side': [round(x, 5) for x in ax[side].normalized()],
                              'size': [round(ax[side].length, 4), round(ax[up].length, 4), round(ax[(up + 2) % 3].length, 4)]})
    # where the four stand, and which way they look
    U = lambda W: [round(x, 4) for x in (T @ W.translation)]
    man['bands'] = [{'spots': [{'name': who, 'pos': U(lay[who][k][0]), 'dir': [round(x, 4) for x in (T.to_3x3() @ (lay[who][k][0].to_3x3() @ Vector((0, 1, 0)))).normalized()]} for who in BAND if lay[who][k]]} for k in range(n)]


def _lamps_moved(hx, lit, materials, U, man):
    """The game moves the room's lamps along with the furniture: one frame of this animation for each layout"""
    ks = {}
    for what, prop, _, keys, *_ in hx['propanims'].get('room_lights.anim', ()):
        ks[(what, prop)] = keys

    def at(what, prop, f, own):
        k = ks.get((what, prop))
        if not k:
            return own
        j = max(0, next((j for j, x in enumerate(k) if x[1] > f), len(k)) - 1); a, b = k[j], k[min(j + 1, len(k) - 1)]; u = min(1, max(0, (f - a[1]) / (b[1] - a[1]))) if b[1] > a[1] else 0
        return [x + (y - x) * u for x, y in zip(a[0], b[0])] if isinstance(a[0], (tuple, list)) else a[0] + (b[0] - a[0]) * u
    man['moved'] = []
    for n in sorted({l['name'] for m in materials for l in m['lights']}):
        n += '.lit'
        if (n, 'position') in ks:
            L = lit[n]; rows = [(U(at(n, 'position', f, None)), at(n, 'range', f, L['range']) * INCH, at(n, 'color', f, L['color'])[:3]) for f in range(man['layouts'])]
            man['moved'].append({'name': n[:-4], 'pos': [x for r in rows for x in r[0]], 'range': [round(r[1], 4) for r in rows], 'color': [round(x, 4) for r in rows for x in r[2]]})


def _shots(path, U, D, folder, log):
    """the game's own camera shots, a dozen or so for every band layout: where the camera starts and ends, how wide, how long"""
    import random
    from . import cam_shots_of
    rnd = random.Random(9); every, _ = cam_shots_of(path); out = []
    kind = lambda d: 0 if d['cat'] in ('GJPR_FAR', 'GJPR_NEAR', 'OUTRO_MULTI') or d['cat'].startswith('dc_lyrics') else 1 if d['cat'] in ('GJP_NEAR', 'GJ_NEAR', 'GP_NEAR', 'JP_NEAR', 'NO_BAND') else 2 if d['cat'].endswith('_NEAR') else 9
    fine = [d for d in every if kind(d) < 9 and not d['path'] and not any(k['parent'][0] for k in d['keys'])]
    for i in range(11):
        mine = [d for d in fine if d['flags'] & (1 << i)]; got = []
        for k, most in ((0, 8), (1, 5), (2, 4)):
            # one that follows a Beatle about has nobody to follow here, so those come last
            some = [d for d in mine if kind(d) == k]; rnd.shuffle(some); some.sort(key=lambda d: any(q['targets'] for q in d['keys'])); got += some[:most]
        shots = []
        for d in got:
            a, b = d['keys'][0], d['keys'][-1]; s = sum(q['dur'] + q['blend'] for q in d['keys']) / 30.0; e = {'cat': d['cat'], 'seconds': round(min(9.0, max(4.0, s)), 2)}
            for n, q in (('a', a), ('b', b)):
                x = q['xfm']; e.update({n + 'Pos': U(x[9:12]), n + 'Way': D(x[3:6]), n + 'Up': D(x[6:9]), n + 'Fov': round(math.degrees(q['fov']), 2)})
            shots.append(e)
        out.append({'shots': shots})
    json.dump({'layouts': out}, open(os.path.join(folder, 'shots.json'), 'w')); log('  camera shots: %d in the file, %s kept' % (len(every), [len(x['shots']) for x in out]))


def _painted(V, mn, room, s, k):
    """the colour of a picture painted on a curtain in one of the looks, and how much brighter than the corners can say. 'intensify' doubles a colour, and the game
    fades display colours, so the fading goes into the colour. 'tint': the song's own colour filter, measured in the owner's videos of Revolution"""
    a = V['shown'][mn]; wall = mn in V.get('like', {})
    if not (s.get('intensify') or wall):
        return (*k[:3], a), 1.0
    t = (1, 1, 1) if wall else V.get('tint', {}).get(room.split(' ', 2)[-1], (1, 1, 1))
    c = [x * (1 if wall else 2) * a * y for x, y in zip(k[:3], t)]; top = max(1.0, *c)
    return (*(x / top for x in c), 1), round(top, 4)


def _inside(folder, name, hue):
    """a copy of a drawn picture whose faint inside is stronger and has a colour of its own: that's what the filter does to the fists (yellow lines, red inside)"""
    import bpy, numpy as np
    new = '%s_%02x%02x%02x.png' % (name[:-4], *(int(x * 255) for x in hue)); im = bpy.data.images.load(os.path.join(folder, name), check_existing=False); im.colorspace_settings.name = 'Non-Color'; im.alpha_mode = 'CHANNEL_PACKED'
    p = np.empty(len(im.pixels), 'f'); im.pixels.foreach_get(p); p = p.reshape(-1, 4); a = p[:, 3:].copy(); t = np.clip((a - .25) / .5, 0, 1)
    p[:, :3] *= np.array(hue, 'f') * (1 - t) + t; p[:, 3:] = a ** .65
    im.pixels.foreach_set(p.ravel()); im.filepath_raw = os.path.join(folder, new); im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im); return new


def _films(hx, films, cues, lit, U, D, path, folder, root, man, log, V_={}):
    """the little pictures that some lamps throw, each a scene of its own like a green screen, and the lamp as it hangs for each"""
    from mathutils import Quaternion
    from . import unity_green as ug
    keys = {}
    for an in ('light_trans01.anim', 'lit_color01.anim', 'pointlight_color.anim'):
        for what, prop, _, ks, *_ in hx['propanims'].get(an, ()):
            keys[(what, prop)] = [(k if isinstance(k, (tuple, list)) else (float(k),), f) for k, f in ks if k is not None]
    c = ua._core(); w = c._SetMilo(c.milo_unpack(open(path, 'rb').read())); lens = 45.0
    for e in w.directory().entries:                                    # the camera that films them
        if e.type == 'Cam' and e.name in ('rendercam.cam', 'gobo_render.cam', 'render01.cam') and id(e) in w.spans:
            ch = bytes(w.b[slice(*w.spans[id(e)])]); lens = math.degrees(_f(ch, ug.trans('Cam', ch)[3] + 8))
    man['films'] = []; todo = []
    def hang(lamp, gain, frame):
        L = lit[lamp]; W = L['world']; size = 1.0; col = [x * gain for x in L['color']]
        at = lambda prop, f, who=lamp: ug.value(keys[(who, prop)], f, False, ug.lerp)
        if frame is not None:
            r = at('rotation', frame); W = Matrix.Translation(at('position', frame)) @ Quaternion((r[3], *r[:3])).normalized().to_matrix().to_4x4(); size = at('scale', frame)[0]
            col = [x * at('intensity', 0, L['owner'])[0] for x in at('color', 10, L['owner'])[:3]]      # some lamps take their colour from another one
        T = W.to_3x3()
        return {'type': 3, 'pos': U(W.translation), 'color': [round(x, 4) for x in col], 'dir': D((T @ Vector((0, 1, 0))).normalized()), 'right': D((T @ Vector((1, 0, 0))).normalized()), 'up': D((T @ Vector((0, 0, 1))).normalized()),
                             'range': round(L['range'] * INCH * size, 4), 'fall': round(L['fall'] * INCH * size, 4), 'top': round(L['top'] * INCH * size, 4), 'bottom': round(L['bottom'] * INCH * size, 4)}
    def colours(f):
        out = []
        for n in ('performance_space_01.lit', 'performance_space_02.lit'):
            c = ug.value(keys[(n, 'color')], f, False, ug.lerp); k = ug.value(keys[(n, 'intensity')], f, False, ug.lerp)[0]; far = ug.value(keys[(n, 'range')], f, False, ug.lerp)[0] if (n, 'range') in keys else lit[n]['range']
            out.append({'name': n[:-4], 'color': [round(x * k, 4) for x in c[:3]], 'range': round(far * INCH, 4)})
        return out
    for name, scene, long, play, lamp, gain, frame, *cue in films:
        F = dict(hang(lamp, gain, frame), away=V_.get('away', 0), name=name, scene=scene if isinstance(scene, str) else scene[0], lamp=lamp[:-4], lens=round(lens, 3), sides=[], points=[])
        if cue:
            # the same picture is thrown to both sides as well, and the ordinary lamps change their colours with it
            F['sides'] = [hang(n, gain, frame) for n in ('projection02.lit', 'projection03.lit')]
            F['points'] = colours(cue[0])
        man['films'].append(F)
        todo.append((scene, long, [ug.Play(0.0, 0, play[0], play[1], 0.0, 'loop', play[2])] if play else None))
    for name, cue in cues:
        # looks without a thrown picture: only the lamps' colours change
        F = {'name': name, 'scene': '', 'lamp': '', 'lens': 0, 'pos': [0, 0, 0], 'color': [0, 0, 0], 'dir': [0, -1, 0], 'right': [1, 0, 0], 'up': [0, 0, 1], 'range': 1, 'fall': 0, 'top': 1, 'bottom': 1, 'sides': [], 'points': []}
        F['points'] = colours(cue); man['films'].append(F)
    ug.export_green(root, folder, None, log, (path, todo))
    if V_.get('hue'):                                                  # together with 'tint': what the song's colour filter makes of them
        import json
        f = os.path.join(folder, 'films.json'); d = json.load(open(f))
        for m in (m for s in d['scenes'] for m in s['mats'] if m['name'] in V_['hue']):
            m['color'] = [*V_['hue'][m['name']], *m['color'][3:]]
            if m['name'] in V_.get('inside', {}):
                m['tex'] = _inside(os.path.join(folder, 'Textures'), m['tex'], V_['inside'][m['name']])
        json.dump(d, open(f, 'w'))


def _moves(hx, moves, M, folder, man):
    """Shea's banners: where each one is on every frame, as matrices the shader turns the resting mesh with"""
    import numpy as np
    from mathutils import Quaternion
    T = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1))) @ M; Ti = T.inverted(); N = 30; rows = np.zeros((N, len(moves) * 3, 4), 'f')
    for i, n in enumerate(sorted(moves)):
        node = hx['nodes'].get(n) or (Matrix(), Matrix(), None); L, W = node[0], node[1]; parent = W @ L.inverted()
        for f in range(N):
            m = L.copy(); ks = moves[n]
            loc, rot, sca = L.decompose()

            def at(keys):
                j = max(0, next((j for j, k in enumerate(keys) if k[1] > f), len(keys)) - 1); a, b = keys[j], keys[min(j + 1, len(keys) - 1)]
                return a[0], b[0], (min(1, max(0, (f - a[1]) / (b[1] - a[1]))) if b[1] > a[1] else 0)
            if 'position' in ks:
                a, b, u = at(ks['position']); loc = Vector(a).lerp(Vector(b), u)
            if 'rotation' in ks:
                a, b, u = at(ks['rotation']); rot = Quaternion((a[3], *a[:3])).normalized().slerp(Quaternion((b[3], *b[:3])).normalized(), u)
            now = parent @ (Matrix.Translation(loc) @ rot.to_matrix().to_4x4() @ Matrix.Diagonal((*sca, 1)))
            rows[f, i * 3:i * 3 + 3] = np.array(T @ now @ W.inverted() @ Ti)[:3]
    rows.astype('<f2').tofile(os.path.join(folder, 'moves.bytes')); man['moveWidth'], man['moveFrames'] = len(moves) * 3, N


# ---------------------------------------------------------------------------------------------------- crowd and crew
# The game draws its crowd flat: it films a few animated girls and pastes the picture on a card at every seat. So does the
# world: a small camera films the 8 girls from 12 sides, and every seat's card shows the side its viewer would see. Cards
# look like cardboard from close by in VR, so a girl you walk up to is the real one, thinned out, in the same pose.
# unity/TBRBPeople.shader does all of it, from a picture of the game's own bone movement.
CROWD_MOVES = (('c_idle_01', 'c_idle_02', 'c_tapfoot_78_01'),                              # calm
               ('c_dance_mel_112_01', 'c_clap_112_01', 'c_clap_hi_112_01'),                # into it
               ('c_excited_01', 'c_dance_int_112_03', 'c_applause_03'))                    # screaming
CREW_TRIS = 2400
FPS = 30


def _crowd(chunk):
    """a WorldCrowd: {character: [(position, colour)]}"""
    i = re.search(rb'\x00\x00\x00.(?:crowd_(?:fe)?male\w+|Crowds_\d\d)', chunk, re.S).start()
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


def people(c, mi, ti, root, walk, top, hx, env, lit, off, folder, man, M, log, bank=()):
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

    def skeleton(es, prefix='bone_'):
        """[(name, parent, local rest)], parents first"""
        raw = {}
        for x in es:
            if x.name.startswith(prefix) and x.type in ('Trans', 'Mesh'):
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

    out = []; SEATS = VENUES.get(man['venue'], {}).get('crowds', ()); half = VENUES.get(man['venue'], {}).get('card', 75.0) / 2
    # ---- the crowd
    girls = {e.name: e.dir.entries for e in top.entries if e.type == 'Character' and e.name.startswith('crowd_') and getattr(e, 'dir', None)}
    crds = {e.name: _crowd(chunk(e)) for e in top.entries if e.type == 'WorldCrowd'}
    clips = {}
    A = os.path.join(root, 'char', 'crowd', 'anim')
    men = {}
    for f in ('gen/female_base', 'female/tempo/gen/slow', 'female/tempo/gen/medium', 'female/tempo/gen/fast', 'gen/male_base', 'male/tempo/gen/slow', 'male/tempo/gen/medium', 'male/tempo/gen/fast'):
        q = os.path.join(A, *f.split('/')) + '.milo_xbox'
        if os.path.exists(q):
            for (ty, n), x in zip(*c.milo_entries(c.milo_unpack(open(q, 'rb').read()))):
                if ty == 'CharClipSamples':
                    (men if f.split('/')[-1] == 'male_base' or f.startswith('male') else clips)[n] = x
    for f in VENUES.get(man['venue'], {}).get('both', ()):              # Green Day's: moves the men and the women share
        for (ty, n), x in zip(*c.milo_entries(c.milo_unpack(open(os.path.join(A, *f.split('/')) + '.milo_xbox', 'rb').read()))):
            if ty == 'CharClipSamples':
                x = VENUES[man['venue']]['plain'](x); men.setdefault(n, x); clips.setdefault(n, x)
    if girls and clips and SEATS:
        order, frames, moves, guys = sorted(girls), [], [], []
        plan = VENUES[man['venue']].get('moves') or tuple((g, g) for g in CROWD_MOVES)

        def played(bank, name):
            name, slow = name.split('*') if '*' in name else (name, 1)
            _, fr = c.sample_clip(bank[name], FPS * float(slow)); k = 12; m = len(fr) - k                  # the end fades into the start
            loop = [c.lerp_channels(fr[i + m], fr[i], i / k) if i < k else fr[i] for i in range(m)]
            for ch in loop:                                                                # she stays at her seat
                if 'pos' in ch.get('bone_pelvis', {}):
                    ch['bone_pelvis'] = dict(ch['bone_pelvis'], pos=ch['bone_pelvis']['pos'].copy())
            mid = sum((Vector((ch['bone_pelvis']['pos'].x, ch['bone_pelvis']['pos'].y, 0)) for ch in loop), Vector()) / len(loop)
            for ch in loop:
                ch['bone_pelvis']['pos'] -= mid
            return loop
        for her, his in ((a, b) for g in plan for a, b in zip(*g)):
            loop = played(clips, her); moves.append([len(frames), len(loop)]); frames += loop
            if any('_male' in g for g in order):                                           # the men keep the women's time
                his = played(men, his); guys += [his[int(i * len(his) / len(loop))] for i in range(len(loop))]
        while len(moves) < 9:                                                              # two moods will do: the third is the second again
            moves.append(moves[len(moves) - 3])
        models, index, cols = [], {}, []
        at = 0
        for g in order:
            es = girls[g]; sk = skeleton(es)
            md = mi.parse_mesh_entry(chunk(next(x for x in es if x.type == 'Mesh')), g)
            corner = tile(g, picture(next(x for x in es if x.type == 'Tex')))
            inv = {n[:-5]: c._xfm_matrix(m) for n, m in zip(md['bone_names'], md['bone_mats'])}
            for crd, tris in SEATS:
                if crds.get(crd) and any(same != crd and t == tris and (g, same) in index for same, t in SEATS):       # the same body does for every list that asks for as many triangles
                    index[(g, crd)] = next(index[(g, same)] for same, t in SEATS if t == tris and (g, same) in index); continue
                index[(g, crd)] = len(models); models.append(model(*_thin(md, tris, g), sk, corner) + (at,))
            cols.append(np.stack([skins(sk, pose(sk, ch), inv).reshape(-1, 4) for ch in (guys if '_male' in g else frames)])); at += len(sk) * 3
        rows = np.concatenate(cols, 1)
        import random
        rnd = random.Random(7); seats = []
        if bank:
            stage = next((Vector(x['pos']) for x in man['setups'][0]['spots'] if x['name'] == 'john'), Vector())
            everyone = [(crd, g, col) for crd, _ in SEATS for g, ps in crds.get(crd, {}).items() for _, col in ps]; rnd.shuffle(everyone); k = 0
            for a, b in sorted(bank, key=lambda x: (round(x[0].z, 1), x[0].x)):
                n = max(1, round((b - a).length / .62))
                for i in range(n):
                    crd, g, col = everyone[k % len(everyone)]; k += 1
                    q = a.lerp(b, (i + .5) / n) + Vector((rnd.uniform(-.09, .09), 0, rnd.uniform(-.08, .08))); f = stage - q
                    seats.append((index[(g, crd)], q.x, q.y, q.z, math.atan2(-f.x, -f.z) + rnd.uniform(-.2, .2), rnd.random() < .5, order.index(g), rnd.uniform(.94, 1.06), 0, *col))
        watch = VENUES[man['venue']].get('watch')
        if watch and not bank:                                         # spread out over several roofs: each turned to the band, in the light where they stand
            shade = {}

            def light_at(q, en):
                E = env[en]; a = on_amb.get(en, E['ambient']); t = [0, 0, 0]
                for n in E['lights']:
                    if n in lit:
                        k = .5 * min(1, max(0, 1 - (where(lit[n]['world'].translation) - q).length / max(.1, lit[n]['range'] * INCH))); t = [x + y * k for x, y in zip(t, lit[n]['color'])]
                return [min(1, x + y) for x, y in zip(a, t)]
            on_amb = {k[0]: k[3][-1][0][:3] for k in hx['propanims'].get('crowd_lighting.anim', ()) if k[1] == 'ambient_color'}      # as the venue rests: its last key
            home = {x: next((y for y in m if y.endswith('.env')), None) for m in hx['groups'].values() for x in m if x.endswith('.crd')}
            for crd, _ in SEATS:
                for g, ps in crds.get(crd, {}).items():
                    for p, col in ps:
                        q = where((p[0], p[1], p[2] - half)); f = Vector(watch) - q; L = light_at(q + Vector((0, 1.2, 0)), home[crd])
                        shade[len(seats)] = L; seats.append((index[(g, crd)], q.x, q.y, q.z, math.atan2(-f.x, -f.z) + rnd.uniform(-.5, .5), rnd.random() < .5, order.index(g), rnd.uniform(.94, 1.06), 0, *col))
            ref = [max(L[i] for L in shade.values()) for i in range(3)]
            seats = [s[:9] + tuple(x * shade[i][k] / ref[k] for k, x in enumerate(s[9:])) for i, s in enumerate(seats)]
        for crd, _ in SEATS if not bank and not watch else ():
            for g, ps in crds.get(crd, {}).items():
                for p, col in ps:
                    q = where((p[0], p[1], p[2] - half))                                   # the card's middle, so half a girl down
                    seats.append((index[(g, crd)], q.x, q.y, q.z, rnd.uniform(-.2, .2), rnd.random() < .5, order.index(g), rnd.uniform(.94, 1.06), 0, *col))
        e = env.get('crowd.env'); L = [lit[n] for n in e['lights'] if n in lit] if e else []; share = VENUES[man['venue']].get('light', 1)
        lamp = VENUES[man['venue']].get('front')
        if lamp:                                                       # lit by the stage: bright at the front, dark from behind and at the back of the room
            way, on_, low, (near, far, least) = lamp; way = Vector(way).normalized()
            seats = [s[:9] + tuple(x * (1 + (least - 1) * min(1, max(0, (s[3] - near) / (far - near)))) for x in s[9:]) for s in seats]
            out.append(dict(write('crowd', models, rows, moves, seats), girls=len(order), mood=VENUES[man['venue']].get('mood', 1), ambient=[low] * 3, ambientDark=[low] * 3, color=[round(x * on_, 4) for x in L[0]['color']], dark=[round(x * on_, 4) for x in L[0]['color']], dir=[round(x, 5) for x in way]))
        elif watch:                                                      # their light is in their own colour already: two thirds from all around, the rest from above
            out.append(dict(write('crowd', models, rows, moves, seats), girls=len(order), ambient=[round(x * .68, 4) for x in ref], ambientDark=[round(x * .68, 4) for x in ref], mood=VENUES[man['venue']].get('mood', 1),
                            color=[round(x * .64, 4) for x in ref], dark=[round(x * .64, 4) for x in ref], dir=[-.3, -.85, -.43]))
        else: out.append(dict(write('crowd', models, rows, moves, seats), girls=len(order), ambient=[round(x, 4) for x in e['ambient']], ambientDark=[round(x, 4) for x in off['env'].get('crowd.env', e['ambient'])],
                        dark=[round(x * share, 4) for x in off['lit'].get(e['lights'][0], (L[0]['color'],))[0]],
                        color=[round(x * share, 4) for x in L[0]['color']], dir=[round(x, 5) for x in toU.to_3x3() @ (L[0]['world'].to_3x3() @ Vector((0, 1, 0))).normalized()]))

    # ---- the cameramen, or Shea's policemen
    who, prefix = next(((w, b) for w, b in (('cameraman', 'bone_'), ('cop', 'cop_bone_')) if any(x[0].startswith(w) for x in hx['insts'])), ('cameraman', 'bone_'))
    crew = [e for e in top.entries if e.type == 'WorldInstance' and e.name.startswith(who)]
    first = next((e for e in crew if getattr(e, 'dir', None)), None)
    if first is not None:
        es = first.dir.entries; sk = skeleton(es, prefix); inv = {}
        texs = {x.name: x for x in es if x.type == 'Tex'}; mats = {x.name: ti.parse_mat(c.plain_mat(chunk(x)), x.name) for x in es if x.type == 'Mat'}
        shapes = [(x, mi.parse_mesh_entry(chunk(x), x.name)) for x in es if x.type == 'Mesh' and not x.name.startswith(prefix) and 'tv_camera' not in x.name]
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
        for i, (n, W, _, _) in enumerate(sorted((x for x in hx['insts'] if x[0].startswith(who)), key=lambda x: x[0])):
            q = where(W.translation); f = toU.to_3x3() @ (W.to_3x3() @ Vector((0, 1, 0))); k = lit.get('tv_cam0%d.lit' % (i + 1))
            near = where(k['world'].translation) if k else q
            seats.append((0, q.x, q.y, q.z, math.atan2(-f.x, -f.z), 0, (i * .37) % 1, 1, 0, near.x, near.y, near.z))
        if who == 'cop':                                               # their two lights come from one side: the same as lamps very far away
            e = env['cops.env']; mid = where(crew_at(hx, who)); amb = e['ambient']; one, two = e['lights'][:2]; o3 = None
            far = lambda L: {'pos': [round(x, 2) for x in mid - (toU.to_3x3() @ (L['world'].to_3x3() @ Vector((0, 1, 0)))).normalized() * 2000] + [0], 'range': 1e6, 'fall': 9e5}
        else:
            one, two, o3, amb = 'Omni01.lit', 'arrow_lights.lit', lit['tv_cam01.lit'], (0, 0, 0)
            far = lambda L: {'pos': [round(x, 4) for x in where(L['world'].translation)] + [0], 'range': round(L['range'] * INCH, 4), 'fall': round(L['fall'] * INCH, 4)}
        out.append(dict(write('crew', [(V, N, T, B, F, 0)], rows, [[0, len(rows)]], seats), ambient=[round(x, 4) for x in amb], ambientDark=[round(x, 4) for x in amb], girls=0,
                        near=[round(x, 4) for x in o3['color']] if o3 else [0, 0, 0], nearRange=round(o3['range'] * INCH, 4) if o3 else 1, nearFall=round(o3['fall'] * INCH, 4) if o3 else 0,
                        omni=[dict(far(lit[n]), color=[round(x, 4) for x in lit[n]['color']], dark=[round(x, 4) for x in off['lit'].get(n, (lit[n]['color'],))[0]]) for n in (one, two)]))
    ua.write_png(os.path.join(folder, 'Textures', 'people.png'), atlas)
    man['crowds'] = out


def crew_at(hx, who):
    at = [x[1].translation for x in hx['insts'] if x[0].startswith(who)]
    return sum(at, Vector()) / len(at)


# the game has 254 screen effects. These are the ones that work as a filter: a name for the button (tools/make_panel.py has the same list), the game's own
FILTERS = (('Abbey Film', 'abbey_color_film_vignette'), ('Black & White', 'abbey_B+W_film_vignette'), ('Bright B&W', 'film_b+w_grainy.vignette'), ('Silver', 'film_silvertone_contrast'), ('Sepia', 'film_sepia_ink02_vignette'),
           ('Old Film', 'film_sepia_inksat01'), ('Super 8', 'super_08_vignette'), ('16mm', 'film_16mm_ussr'), ('Rooftop', 'rooftop_film_16mm'), ('Shea', 'film_shea'), ('Cavern', 'film_cavern_vignette'), ('Lucy Blue', 'lucy_blue'),
           ('Lucy Pink', 'lucy_pink'), ('Lucy Orange', 'lucy_orange'), ('Lucy Green', 'lucy_green'), ('Purple', 'film_contrast_purple'), ('Walrus', 'bright_walrus'), ('Blue Blamo', 'film_blue_blamo'), ('Red Blamo', 'film_red_blamo'),
           ('Yellow Blamo', 'film_yellow_blamo'), ('Blue & Red', 'ProFilm_psychedelic_blue_red'), ('Negative', 'photo_negative'), ('Orange', 'negative_orange'), ('Photocopy', 'photocopy'), ('Night Copy', 'photocopycolor'),
           ('Blue Copy', 'photocopy_blue'), ('Red Copy', 'photocopy_red'), ('Good Morning', 'good_morning_posterize'), ('Hall Of Time', 'h_o_t_film_01'), ('Kaleido', 'kaleido_a'), ('Kaleido 20', 'kaleido_e'),
           # Come Together's own, in the order the song brings them
           ('Ink', 'film_b+w_dark'), ('Sepia Ink', 'film_sepia_ink2'), ('Contrast', 'film_b+w_grainy_cometogether'), ('Color Split', 'film_sepia_ink_abberant'), ('Ripples', 'underwater_distortion_concentric02'), ('Crazy Ripples', 'underwater_distortion_crazy'))
# these three move. In the song a ripple hits on the beat (82 a minute) and dies away into the ink look; the colours drift apart once, over 2.8 seconds: here there and back. (the look it goes to, how, seconds)
MOVING = {'Color Split': ('Sepia Ink', 1, 5.6), 'Ripples': ('Ink', 2, .732), 'Crazy Ripples': ('Ink', 2, .732)}

GRAINY = ('Abbey Film', 'Black & White', 'Bright B&W', 'Silver', 'Sepia', 'Old Film', 'Super 8', '16mm', 'Rooftop')      # the game puts grain on nearly all of them. The owner: only where it's meant to be film


def post(c, root, venue, folder, man):
    """the venue's film looks: how much of each colour, and an offset, make each colour that comes out"""
    pp, _ = c.post_effects(root); man['looks'] = []                    # _: the pictures some of them use
    if venue == 'abbeyroad01':                                         # the ones with a button: matrix rows, then steps, below, grain, dark edges
        out = []; ti = c.milo_tool('texture_importer'); maps = []
        for show, n in FILTERS:
            d = pp[n + '.pp']; x = d['xfm']; most = d['poster_max']; f = d['refract']; to, how, long = MOVING.get(show, (show, 0, 1)); pic = d['refract_map'] if how == 2 else ''
            if pic and pic not in maps:
                tex = _[pic]; tex = tex[:-4] if tex.endswith(b'\xad\xde\xad\xde') else tex; ua.Textures(os.path.join(folder, 'Textures'), print).write({pic: ti.parse_tex(tex, pic)}, pic); maps.append(pic)
            out.append(dict({'name': show, 'game': n, 'more': [d['poster'] if d['poster'] > 1 else 0, most if 0 < most < .999 else 1.01 if most > 0 else -1, d['noise'] if d['noise_map'] and show in GRAINY else 0, d['vignette']], 'edge': list(d['vignette_color'][:4]), 'kal': list(d['kaleido']),
                             'bend': [f[0], f[1], f[2], d['chroma'] / 1280] if how else [0, 1, 1, 0], 'map': os.path.splitext(pic)[0], 'to': [q for q, _ in FILTERS].index(to), 'how': how, 'long': long},
                            **{k: [round(x[j * 3 + i], 5) for j in range(4)] for i, k in enumerate('rgb')}))
        json.dump({'list': out}, open(os.path.join(folder, 'filters.json'), 'w'), default=float)
    for n in ('film_%s.pp' % venue, 'film_%s_bw.pp' % venue):
        if n in pp:
            x = pp[n]['xfm']; man['looks'].append(dict({'name': n[:-3]}, **{k: [round(x[j * 3 + i], 5) for j in range(4)] for i, k in enumerate('rgb')}))
