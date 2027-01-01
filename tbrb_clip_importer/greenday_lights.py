"""Green Day: Rock Band's stages and light shows in Blender.

A venue's light file holds its stage lights (Spotlight: where each hangs, its beam, lens and housing) and about a hundred looks
(LightPreset). A look has one or more moments, and each moment has the colour, strength and aim of every stage light and the colour of
every lamp that lights the set and the band. The song's director track says which look is on when.

stage(...)  the venue's set, each part knowing which lamps light it
lights(...) the lights, keyed for the whole song
How looks are stored was worked out for the VRChat Fox Theater (gdrb_world.py on the branch fox-theater).
"""
import bisect
import json
import math
import os
import re
import struct
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

core = sys.modules[__package__]
MEMBER = {'billie': 'billiejoe', 'mike': 'mikedirnt', 'tre': 'trecool'}
LENS = 1.7                                                            # how much brighter than its colour a lens looks
_f = lambda b, o, n: struct.unpack_from('>%df' % n, b, o)
_i = lambda b, o: struct.unpack_from('>I', b, o)[0]
_lin = lambda c: tuple(max(0.0, x) ** 2.2 for x in c)


def _names(b, o):
    n = _i(b, o); o += 4; r = []
    if n > 500:
        raise ValueError('list')
    for _ in range(n):
        x, o = core._lk_str(b, o); r.append(x)
    return r, o


def look(b):
    """a LightPreset -> dict: beats (or 30ths of a second), moments. A moment: hold, fade, spots {name: (strength, turn, colour, who)},
    lamps {name: (turn, place, colour, range, kind)}, ambient {environ: colour}"""
    beats, n, o, K = _i(b, 25) == 3, _i(b, 29), 33, []                 # the rate: 3 is one a beat, 0 is 30 a second
    for k in range(n):
        if k:                                                         # a moment ends with something of no fixed length
            while _i(b, o + 8) != K[0]['n'] or not (0 <= _f(b, o, 1)[0] < 1e4 and 0 <= _f(b, o + 4, 1)[0] < 1e4):
                o += 1
        m = {'hold': _f(b, o, 1)[0], 'fade': _f(b, o + 4, 1)[0], 'n': _i(b, o + 8), 's': [], 'e': [], 'l': []}; o += 12
        for _ in range(m['n']):
            v = _f(b, o, 9); who, o = core._lk_str(b, o + 36); _, o = core._lk_str(b, o); o += 5
            m['s'].append((v[0], v[1:5], v[5:8], who))
        c = _i(b, o); o += 4
        for _ in range(c):
            m['e'].append(_f(b, o, 3)); o += 41
        c = _i(b, o); o += 4
        for _ in range(c):
            v = _f(b, o, 12); m['l'].append((v[:4], v[4:7], v[7:10], v[11], _i(b, o + 48))); o += 52
        K.append(m)
    want = struct.pack('>I', K[0]['n']); o = b.find(want, o)
    while o >= 0:
        try:
            S, q = _names(b, o)
            if len(S) == K[0]['n'] and all(x.endswith('.spot') for x in S):
                break
        except (ValueError, struct.error):
            pass
        o = b.find(want, o + 1)
    if o < 0:
        raise ValueError('no names')
    E, q = _names(b, q); L, q = _names(b, q)
    return {'beats': beats, 'moments': [{'hold': m['hold'], 'fade': m['fade'], 'spots': dict(zip(S, m['s'])), 'lamps': dict(zip(L, m['l'])),
                                         'ambient': dict(zip(E, m['e']))} for m in K]}


def spot(b):
    """a Spotlight -> where it hangs, its beam (length, width at both ends), housing and lens (size, how far in front)"""
    W = core._xfm_matrix(_f(b, 98, 12)); o = 146
    _, o = core._lk_str(b, o); _, o = core._lk_str(b, o + 1); _, o = core._lk_str(b, o); o += 8
    length, wide, thin = _f(b, o + 1, 3); can = re.search(rb'\w+\.mesh', b[o:]); lens = re.search(rb'spot_lens\w*\.mat', b[o:]); size, off = 0.0, 0.0
    if lens:
        size, off = _f(b, o + lens.start() - 12, 2)
        if not (0 < size < 100 and abs(off) < 100):
            size, off = 9.0, 11.5
    return {'world': W, 'length': length if b[o] else 0.0, 'wide': wide, 'thin': thin, 'can': can.group().decode() if can else '', 'size': size, 'off': off}


# ------------------------------------------------------------------ materials
def _nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes.clear(); nd, ln = m.node_tree.nodes, m.node_tree.links

    def math_(op, *a):
        n = nd.new('ShaderNodeMath'); n.operation = op
        for i, v in enumerate(a):
            if hasattr(v, 'is_output'):
                ln.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]
    return m, nd, ln, math_


def _glow(nd, ln, strength):
    """the light's own colour (the object's, keyed) x strength, as the game would put it on the screen"""
    c = nd.new('ShaderNodeObjectInfo').outputs['Color']; s = nd.new('ShaderNodeVectorMath'); s.operation = 'SCALE'; ln.new(c, s.inputs[0])
    if hasattr(strength, 'is_output'):
        ln.new(strength, s.inputs['Scale'])
    else:
        s.inputs['Scale'].default_value = strength
    lo = nd.new('ShaderNodeVectorMath'); lo.operation = 'MINIMUM'; lo.inputs[1].default_value = (1.4,) * 3; ln.new(s.outputs[0], lo.inputs[0])
    g = nd.new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2; ln.new(lo.outputs[0], g.inputs[0])
    e = nd.new('ShaderNodeEmission'); ln.new(g.outputs[0], e.inputs['Color']); return e.outputs[0]


def _beam_mat():
    m, nd, ln, mt = _nodes('GDRB light beam')
    geo = nd.new('ShaderNodeNewGeometry'); uv = nd.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'; xy = nd.new('ShaderNodeSeparateXYZ'); ln.new(uv.outputs[0], xy.inputs[0]); y = xy.outputs[1]
    d = nd.new('ShaderNodeVectorMath'); d.operation = 'DOT_PRODUCT'; ln.new(geo.outputs['Normal'], d.inputs[0]); ln.new(geo.outputs['Incoming'], d.inputs[1])
    f = d.outputs['Value']; round_ = mt('SUBTRACT', 1.0, mt('SQRT', mt('MAXIMUM', mt('SUBTRACT', 1.0, mt('MULTIPLY', f, f)), 0.0)))
    down = mt('MULTIPLY', mt('MINIMUM', mt('MULTIPLY', y, 10.0), 1.0), mt('MINIMUM', mt('DIVIDE', mt('SUBTRACT', 1.0, y), .9), 1.0))
    # the spots on the band (x = 1) are fainter and shorter, and a beam right at the camera fades out, so it can't flood the picture
    down = mt('MULTIPLY', down, mt('SUBTRACT', 1.0, mt('MULTIPLY', xy.outputs[0], mt('ADD', .45, mt('MULTIPLY', y, .55)))))
    near = nd.new('ShaderNodeMapRange'); near.interpolation_type = 'SMOOTHSTEP'; near.inputs['From Min'].default_value = 40; near.inputs['From Max'].default_value = 170
    ln.new(nd.new('ShaderNodeCameraData').outputs['View Distance'], near.inputs['Value'])
    a = mt('MULTIPLY', mt('MULTIPLY', mt('MULTIPLY', round_, down), near.outputs['Result']), mt('SUBTRACT', 1.0, geo.outputs['Backfacing']))
    add = nd.new('ShaderNodeAddShader'); ln.new(nd.new('ShaderNodeBsdfTransparent').outputs[0], add.inputs[0]); ln.new(_glow(nd, ln, a), add.inputs[1])
    ln.new(add.outputs[0], nd.new('ShaderNodeOutputMaterial').inputs[0])
    for k, v in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND'), ('use_transparency_overlap', True), ('show_transparent_back', True)):
        try:
            setattr(m, k, v)
        except Exception:
            pass
    m.use_backface_culling = True; m.diffuse_color = (0, 0, 0, 0); return m          # not there in the solid view


def _lens_mat():
    m, nd, ln, mt = _nodes('GDRB light lens'); ln.new(_glow(nd, ln, LENS), nd.new('ShaderNodeOutputMaterial').inputs[0]); m.use_backface_culling = True; return m


def _can_mat(image):
    m, nd, ln, mt = _nodes('GDRB light housing'); b = nd.new('ShaderNodeBsdfDiffuse'); b.inputs[0].default_value = (.03, .03, .03, 1)
    if image:
        t = nd.new('ShaderNodeTexImage'); t.image = image; ln.new(t.outputs[0], b.inputs[0])
    ln.new(b.outputs[0], nd.new('ShaderNodeOutputMaterial').inputs[0]); m.diffuse_color = (.05, .05, .05, 1); return m


def _shape(s, can, mats, made):
    """one mesh per kind of light: beam, lens and housing together, pointing down +Y like the game's"""
    key = (round(s['length'], 1), round(s['wide'], 1), round(s['thin'], 1), s['can'] if can else '', round(s['size'], 1), round(s['off'], 1), s['band'])
    if key in made:
        return made[key]
    V, F, M, N = [], [], [], 28
    ring = lambda r, y: [(r * math.cos(2 * math.pi * i / N), y, r * math.sin(2 * math.pi * i / N)) for i in range(N)]
    uv = []
    if s['length'] > 1:
        V += ring(s['thin'] / 2, 0) + ring(s['wide'] / 2, s['length'])
        for i in range(N):
            j = (i + 1) % N; F.append((i, N + i, N + j, j)); M.append(0); x = float(s['band']); uv += [(x, 0), (x, 1), (x, 1), (x, 0)]
    if s['size']:
        n = len(V); V += ring(s['size'] / 2, s['off'] + .3); F.append(tuple(n + i for i in reversed(range(N)))); M.append(1); uv += [(0, 0)] * N
    if can:
        n = len(V); V += [v['co'] for v in can['verts']]
        for f in can['faces']:
            F.append(tuple(n + i for i in f[:3])); M.append(2); uv += [(can['verts'][i]['uv'][0], 1 - can['verts'][i]['uv'][1]) for i in f[:3]]
    me = bpy.data.meshes.new('light %d' % len(made)); me.from_pydata(V, [], F)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', M); me.polygons.foreach_set('use_smooth', [k != 1 for k in M])
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', [x for p in uv for x in p]); me.update(); made[key] = me
    return me


# ------------------------------------------------------------------ the song's looks, as keys
class Show:
    """[(frame, moment, moment after, how far between, interpolation)]: what every light does from that frame on"""
    def __init__(self, cuts, looks, tempo, end):
        tempo = tempo or [(0.0, 120.0)]; self.beat = [0.0]; self.tempo = tempo
        for (a, bpm), (b, _) in zip(tempo, tempo[1:]):
            self.beat.append(self.beat[-1] + (b - a) * bpm / 60)
        self.keys = []; self.used = []; self.end = end
        cuts = [(f, n) for f, n in cuts if n in looks and f <= end]
        for i, (f0, n) in enumerate(cuts):
            f1 = min(cuts[i + 1][0] if i + 1 < len(cuts) else end + 1, end + 1); self._one(looks[n], f0, f1); self.used.append(n)

    def at_beat(self, b):
        k = max(0, bisect.bisect_right(self.beat, b) - 1); return (self.tempo[k][0] + (b - self.beat[k]) * 60 / self.tempo[k][1]) * 30

    def to_beat(self, f):
        k = max(0, bisect.bisect_right([t for t, _ in self.tempo], f / 30) - 1); return self.beat[k] + (f / 30 - self.tempo[k][0]) * self.tempo[k][1] / 60

    def _one(self, L, f0, f1):
        K = L['moments']; out = self.keys
        if len(K) == 1 or sum(k['hold'] + k['fade'] for k in K) < .02:
            out.append((f0, K[0], K[0], 0.0, 'CONSTANT')); return
        t = self.to_beat(f0) if L['beats'] else f0; when = self.at_beat if L['beats'] else (lambda x: x); i = 0
        while when(t) < f1 - .01:
            a, b = K[i], K[(i + 1) % len(K)]
            if a['hold'] > 0:
                out.append((when(t), a, a, 0.0, 'CONSTANT')); t += a['hold']
            if a['fade'] > 0 and when(t) < f1 - .01:
                g, h = when(t), when(t + a['fade']); out.append((g, a, a, 0.0, 'LINEAR')); t += a['fade']
                if h > f1 - .05:                                     # the next look cuts in before it gets there
                    out.append((f1 - .06, a, b, (f1 - .06 - g) / max(h - g, .01), 'CONSTANT'))
                elif b['hold'] > 0 or b['fade'] <= 0:
                    out.append((h - .02, b, b, 0.0, 'CONSTANT'))
            i = (i + 1) % len(K)

    def write(self, block, path, get, size, start, tag, turn=False):
        """key one thing of an object. get(moment) -> its numbers, or None to leave it as it was"""
        rows, last = [], None
        for f, a, b, u, mode in self.keys:
            x = get(a); x = last if x is None else x
            if x is None:
                continue
            if u:
                y = get(b) or x
                x = tuple(p + (q - p) * u for p, q in zip(x, y))
            if turn and last is not None and sum(p * q for p, q in zip(last, x)) < 0:
                x = tuple(-p for p in x)
            rows.append((start + f, x, mode)); last = x
        keep = []
        for i, r in enumerate(rows):                                  # only where something changes
            same = lambda s: max(abs(p - q) for p, q in zip(s[1], r[1])) < 1e-4
            if keep and same(keep[-1]) and (i + 1 == len(rows) or same(rows[i + 1])):
                continue
            keep.append(r)
        if not keep:
            return
        if len(keep) == 1 or all(max(abs(p - q) for p, q in zip(keep[0][1], r[1])) < 1e-4 for r in keep):
            where, _, name = path.rpartition('.'); setattr(block.path_resolve(where) if where else block, name, keep[0][1][0] if size == 1 else keep[0][1])
            return
        ad = block.animation_data_create()
        if ad.action is None:
            ad.action = bpy.data.actions.new(tag)
        for j in range(size):
            fc = core.new_fcurve(ad.action, block, path, j, 'Light'); k = fc.keyframe_points; k.clear(); k.add(len(keep))
            k.foreach_set('co', [x for r in keep for x in (r[0], r[1][j])])
            k.foreach_set('interpolation', [0 if r[2] == 'CONSTANT' else 1 for r in keep]); fc.update()
        if hasattr(ad, 'action_slot') and ad.action_slot is None and ad.action.slots:
            ad.action_slot = ad.action.slots[0]


# ------------------------------------------------------------------ the set
def _group_lights(hx):
    """group -> environ, environ -> (its lamps, its ambient), lamp -> what the file has for it"""
    env, lit, grp = {}, {}, {}
    for (t, n), c in hx['fx'].items():
        try:
            if t == 'Environ':
                e = core._lk_env(c); env[n] = (e['lights'], e['ambient'])
            elif t == 'Light':
                l = core._lk_light(c); o = 121; _, o = core._lk_str(c, o); _, o = core._lk_str(c, o + 1); l['wide'] = _f(c, o + 34, 1)[0]; lit[n] = l
        except Exception:
            pass
    for g, c in (hx.get('group_chunks') or {}).items():
        e = next((n for n in env if struct.pack('>I', len(n)) + n.encode() in c), None)
        if e:
            grp[g] = e
    return grp, env, lit


class _Glow:
    """the lamps that light the set, worked out in its materials the way the game does it: colour x how much a surface faces the lamp x how far
    off it is, all added up, then once over the picture. One node group per lamp (so a lamp is keyed in one place), one per surrounding"""
    def __init__(self, env, lit):
        self.env, self.lit, self.lamps, self.rooms = env, lit, {}, {}

    def _tree(self, name):
        g = bpy.data.node_groups.new(name, 'ShaderNodeTree'); g.interface.new_socket('Light', in_out='OUTPUT', socket_type='NodeSocketVector'); nd, ln = g.nodes, g.links

        def vec(op, a, b=None, name=''):
            n = nd.new('ShaderNodeVectorMath'); n.operation = op
            for i, v in ((0, a), (1, b)):
                if hasattr(v, 'is_output'):
                    ln.new(v, n.inputs['Scale'] if op == 'SCALE' and i else n.inputs[i])
                elif v is not None:
                    n.inputs[i].default_value = v
            if name:
                n.name = name
            return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH') else n.outputs['Vector']

        def num(op, a, b=None, clamp=False, name=''):
            n = nd.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
            for i, v in ((0, a), (1, b)):
                if hasattr(v, 'is_output'):
                    ln.new(v, n.inputs[i])
                elif v is not None:
                    n.inputs[i].default_value = v
            if name:
                n.name = name
            return n.outputs[0]
        return g, vec, num, nd.new('NodeGroupOutput').inputs[0]

    def lamp(self, n):
        if n in self.lamps:
            return self.lamps[n]
        l = self.lit.get(n)
        if l is None or l['type'] not in (0, 1, 3):
            return None
        g, vec, num, out = self._tree('GDRB lamp ' + n[:-4]); geo = g.nodes.new('ShaderNodeNewGeometry'); N = geo.outputs['Normal']; way = tuple((l['world'].to_3x3() @ Vector((0, 1, 0))).normalized())
        if l['type'] == 1:
            k = num('MAXIMUM', vec('DOT_PRODUCT', N, vec('SCALE', vec('ADD', way, (0, 0, 0), 'aim'), None)), 0.0); pass
            next(x for x in g.nodes if x.type == 'VECT_MATH' and x.operation == 'SCALE').inputs['Scale'].default_value = -1
        else:
            to = vec('SUBTRACT', vec('ADD', tuple(l['world'].translation), (0, 0, 0), 'place'), geo.outputs['Position']); L = vec('NORMALIZE', to)
            far = num('SUBTRACT', 1.0, num('DIVIDE', vec('LENGTH', to), max(1.0, l['range']), False, 'range'), True)
            k = num('MULTIPLY', num('MAXIMUM', vec('DOT_PRODUCT', N, L), 0.0), far)
            if l['type'] == 3:                                        # a round patch of light thrown down a cone
                edge = math.cos(min(1.3, math.atan((l['wide'] if 0 < l.get('wide', 0) < 1000 else 50) / max(l['range'], 1))))
                f = num('MULTIPLY', vec('DOT_PRODUCT', L, vec('ADD', way, (0, 0, 0), 'aim')), -1.0)
                k = num('MULTIPLY', num('MULTIPLY', k, num('DIVIDE', num('SUBTRACT', f, edge), max(1e-4, (1 - edge) * .5), True)), .28)
        ln = g.links; ln.new(vec('SCALE', vec('ADD', tuple(l['color']), (0, 0, 0), 'colour'), k), out); self.lamps[n] = g; return g

    def room(self, en):
        """everything that lights one surrounding, as a multiplier for the picture"""
        if en not in self.rooms:
            names, amb = self.env[en]; g, vec, num, out = self._tree('GDRB light on ' + en[:-4]); t = vec('ADD', tuple(amb), (0, 0, 0))
            for n in names:
                x = self.lamp(n)
                if x:
                    i = g.nodes.new('ShaderNodeGroup'); i.node_tree = x; t = vec('ADD', t, i.outputs[0])
            gm = g.nodes.new('ShaderNodeGamma'); gm.inputs[1].default_value = 2.2; g.links.new(vec('MAXIMUM', t, (0, 0, 0)), gm.inputs[0]); g.links.new(gm.outputs[0], out); self.rooms[en] = g
        return self.rooms[en]


def _set_mat(name, d, img, amb, room=None):
    """one of the set's materials as the game has it: picture x tint, lit, and the light around it that comes from nowhere"""
    m, nd, ln, mt = _nodes(name); col, alpha = None, d['color'][3]; tint = _lin(d['color'][:3])
    if img:
        t = nd.new('ShaderNodeTexImage'); t.image = img; t.extension = 'REPEAT' if d['repeat'] else 'EXTEND'; nd.active = t
        x = nd.new('ShaderNodeVectorMath'); x.operation = 'MULTIPLY'; x.inputs[1].default_value = tint; ln.new(t.outputs[0], x.inputs[0]); col = x.outputs[0]
        if d['blend'] != 1 or d['cut']:
            alpha = mt('MULTIPLY', t.outputs[1], d['color'][3])
    def paint(sock):
        if col is not None:
            ln.new(col, sock)
        else:
            sock.default_value = tint + (1.0,)
    see = nd.new('ShaderNodeBsdfTransparent')
    if d['blend'] == 6:                                               # darkens what's behind it
        x = nd.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.inputs[6].default_value = (1, 1, 1, 1); paint(x.inputs[7]); x.inputs[0].default_value = d['color'][3]
        ln.new(x.outputs[2], see.inputs[0]); sh = see.outputs[0]
    else:
        b = nd.new('ShaderNodeBsdfDiffuse'); paint(b.inputs[0]); sh = b.outputs[0]
        if room or max(amb) > .02:                                    # (the plain surface under it is for lamps somebody adds himself)
            e = nd.new('ShaderNodeEmission'); x = nd.new('ShaderNodeVectorMath'); x.operation = 'MULTIPLY'; x.inputs[1].default_value = _lin(amb); add = nd.new('ShaderNodeAddShader')
            if room:
                i = nd.new('ShaderNodeGroup'); i.node_tree = room; ln.new(i.outputs[0], x.inputs[1])
            if col is not None:
                ln.new(col, x.inputs[0])
            else:
                x.inputs[0].default_value = tint
            ln.new(x.outputs[0], e.inputs[0]); ln.new(sh, add.inputs[0]); ln.new(e.outputs[0], add.inputs[1]); sh = add.outputs[0]
        if d['blend'] in (2, 3, 4) or d['cut']:
            x = nd.new('ShaderNodeMixShader'); ln.new(see.outputs[0], x.inputs[1]); ln.new(sh, x.inputs[2]); sh = x.outputs[0]
            if d['cut']:
                alpha = mt('GREATER_THAN', alpha, d['cut_at'])
            if hasattr(alpha, 'is_output'):
                ln.new(alpha, x.inputs[0])
            else:
                x.inputs[0].default_value = alpha
    ln.new(sh, nd.new('ShaderNodeOutputMaterial').inputs[0]); soft = d['blend'] in (2, 3, 4, 6) and not d['cut']
    for k, v in (('surface_render_method', 'BLENDED' if soft else 'DITHERED'), ('blend_method', 'BLEND' if soft else 'HASHED' if d['cut'] else 'OPAQUE')):
        try:
            setattr(m, k, v)
        except Exception:
            pass
    m.use_backface_culling = d['cull']; m.diffuse_color = tint + (1.0,); return m


SHARED = ('world/shared/props/cabs/gen/cabs_shared', 'world/shared/amps/gen/amps_shared', 'world/shared/props/gen/props_shared', 'char/gen/microphone_stand_shared',
          'world/shared/media/gen/media_shared', 'world/shared/props/clutter/gen/clutter_shared')


class _Shared:
    """props whose pictures aren't in the venue's file take them from ones they share"""
    def __init__(self, root):
        self.root, self.tex = root, None

    def get(self, name):
        if self.tex is None:
            self.tex = {}
            for f in SHARED:
                p = os.path.join(self.root, *f.split('/')) + '.milo_xbox'
                if os.path.exists(p):
                    for (t, n), c in zip(*core.milo_entries(core.milo_unpack(open(p, 'rb').read()))):
                        if t == 'Tex':
                            self.tex.setdefault(n, c)
        ti = core.milo_tool('texture_importer'); c = self.tex.get(name)
        if c is None or ti is None:
            return None
        try:
            im = ti.build_image(name, ti.parse_tex(c, name), 'diffuse'); im.alpha_mode = 'CHANNEL_PACKED'; return im
        except Exception:
            return None


def stage(root, venue, coll, log):
    """the venue's set -> {environ: its objects}, and the lamps the file has"""
    p = os.path.join(root, 'world', venue, 'gen', venue + '_geom.milo_xbox')
    if not os.path.exists(p):
        log("  stage: no %s" % p); return None
    quiet = []
    had = set(bpy.data.images)
    objs = core.build_set(p, coll, lambda s: quiet.append(s), venue); hx = core.read_milo_set(p); grp, env, lit = _group_lights(hx)
    lost = [s.split(': ')[-1] for s in quiet if 'MISSING' in s]; color = {}
    for n, c in hx['mats'].items():
        try:
            color[n] = core._lk_mat(c)
        except Exception:
            pass
    for i in bpy.data.images:
        if i not in had and i.source == 'FILE' and i.alpha_mode == 'STRAIGHT':
            i.alpha_mode = 'CHANNEL_PACKED'
    made, shared, no_pic, glow = {}, _Shared(root), set(), _Glow(env, lit)
    spots_ = [(o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8), e) for o in objs if o.type == 'MESH' for e in [next((grp[g] for g in list(o.get('tbrb_chain') or []) if g in grp), None)] if e]
    for o in objs:
        if o.type != 'MESH':
            continue
        en = next((grp[g] for g in list(o.get('tbrb_chain') or []) if g in grp), None); mn = o.get('milo_material') or ''; d = color.get(mn)
        if d is None or not o.material_slots:
            continue
        if en is None and d['env'] and spots_:                         # names no lights: the ones its neighbour stands in
            at = o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8); en = min(spots_, key=lambda x: (x[0] - at).length)[1]
        amb = (0, 0, 0) if d['env'] else (1, 1, 1) if d['blend'] == 1 else (.25, .25, .25)
        room = en if d['env'] else None; key = (mn, room, tuple(round(x, 2) for x in amb))
        if key not in made:
            img = core._lk_image(o.material_slots[0].material) if d['tex'] else None
            if d['tex'] and img is None:
                img = shared.get(d['tex'])
                if img is None:
                    no_pic.add(d['tex']); d = dict(d, color=tuple(.35 * x for x in d['color'][:3]) + (d['color'][3],))
            made[key] = _set_mat(mn, d, img, amb, glow.room(room) if room else None)
        for s in o.material_slots:
            s.link = 'OBJECT'; s.material = made[key]
    for o in objs:                                                    # the ones that come with the props are gone from view, so gone from the file
        if o.type == 'MESH' and o.data.users >= 1 and o.material_slots and all(x.link == 'OBJECT' for x in o.material_slots):
            for i in range(len(o.data.materials)):
                o.data.materials[i] = None
    log("  stage: %s, %d parts%s" % (venue, len(objs), ", %d props without their file" % len(lost) if lost else ""))
    if no_pic:
        log("  stage: pictures not found: %s" % ', '.join(sorted(no_pic)))
    return {'glow': glow, 'lit': lit, 'parts': [o for o in objs if o.type == 'MESH']}


# ------------------------------------------------------------------ the lights
def _receive(light, things):
    """only these are lit by it, like the game's. Blender 4.0 and on"""
    try:
        c = bpy.data.collections.new('lit by ' + light.name)
        for x in things:
            (c.children if isinstance(x, bpy.types.Collection) else c.objects).link(x)
        light.light_linking.receiver_collection = c
    except Exception:
        pass


def clear(scene, set_, arms, end, start, log):
    """every shot has a list of what it doesn't show. On top of that, a lamp right at the camera and whatever stands close between it and the
    band are hidden for that shot"""
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    cam = scene.camera
    if cam is None:
        return
    cuts = sorted({m.frame for m in scene.timeline_markers if start <= m.frame <= start + end} | {start}); gone = {}
    parts = (set_ or {}).get('parts', []); lamps = [o for o in scene.objects if o.get('gd_spot')]
    byname = {}
    for o in parts:
        for n in set(o.get('tbrb_chain') or []) | {o.get('tbrb_milo') or ''}:
            byname.setdefault(n, []).append(o); byname.setdefault(n + '.inst', []).append(o)
    for o in lamps:
        byname.setdefault(o['gd_spot'], []).append(o)
    for f, names in json.loads(cam.get('gd_hide', '[]')):
        for n in names:
            for o in byname.get(n, ()):
                gone.setdefault(o, set()).add(f)
    V, F, who = [], [], []
    for k, o in enumerate(parts):
        M = o.matrix_world; n = len(V); V += [M @ v.co for v in o.data.vertices]
        for p in o.data.polygons:
            F.append([i + n for i in p.vertices]); who.append(k)
    tree = BVHTree.FromPolygons(V, F) if F else None; now = scene.frame_current
    for a, b in zip(cuts, cuts[1:] + [start + end + 1]):
        for f in {a, a + (b - a) // 2, max(a, b - 2)}:
            scene.frame_set(f); eye = cam.matrix_world.translation.copy()
            for o in lamps:
                if (o.location - eye).length < 70:
                    gone.setdefault(o, set()).add(a)
            for arm in arms.values() if tree else ():
                for bone in ('bone_head.mesh', 'bone_neck.mesh', 'bone_pelvis.mesh', 'bone_spine3.mesh', 'bone_L-knee.mesh', 'bone_R-hand.mesh', 'bone_L-hand.mesh'):
                    if bone not in arm.pose.bones:
                        continue
                    to = arm.matrix_world @ arm.pose.bones[bone].head; v = world_to_camera_view(scene, cam, to)
                    if not (-.05 < v.x < 1.05 and -.05 < v.y < 1.05 and v.z > 0):
                        continue
                    d = to - eye; reach = min(150, d.length * .6); d.normalize(); at = eye.copy()
                    for _ in range(24):
                        p, n, i, _d = tree.ray_cast(at, d, max(0, reach - (at - eye).length))
                        if p is None:
                            break
                        if n.dot(d) < 0:                              # only what shows from this side
                            gone.setdefault(parts[who[i]], set()).add(a)
                        at = p + d * .05
    scene.frame_set(now); props = {}
    for o in parts:                                                   # a prop of several pieces goes as a whole
        ch = list(o.get('tbrb_chain') or [])
        if len(ch) > 1 and not any(x.endswith('_geom') for x in ch):
            props.setdefault(ch[-1], []).append(o)
    for group in props.values():
        when = set().union(*(gone.get(o, set()) for o in group))
        if when:
            for o in group:
                gone[o] = when
    for o, when in gone.items():
        last = None
        for a in cuts:
            h = a in when
            if h != last:
                core._lk_key_hide(o, [(a, h)]); last = h
    log("  the view: %d parts and %d lights step out of some shots" % (sum(o in gone for o in parts), sum(o in gone for o in lamps)))


def lights(scene, root, info, arms, tempo, end, start, coll, set_, track, log):
    venue = info['venue']; p = os.path.join(root, 'world', venue, 'xbx', 'gen', venue + '_lighting.milo_xbox')
    if not os.path.exists(p):
        log("  lights: no %s" % p); return 0
    E = core.milo_tree_entries(core.milo_unpack(open(p, 'rb').read())); cuts = track(info['director'], 'lighting_preset'); want = {n for _, n in cuts}
    looks, spots, bad = {}, {}, []
    for t, n, c in E:
        try:
            if t == 'LightPreset' and n in want:
                looks[n] = look(c)
            elif t == 'Spotlight' and n != '_Char_Shadow.spot':
                spots[n] = spot(c)
        except Exception:
            bad.append(n)
    if not looks:
        log("  lights: this song names no look this stage has"); return 0
    show = Show(cuts, looks, tempo, end); file = {n: c for t, n, c in E if t in ('Mesh', 'Tex')}
    mi, ti = core.milo_tool('mesh_importer'), core.milo_tool('texture_importer'); cans, image = {}, None
    for n in {s['can'] for s in spots.values()} & set(file):
        try:
            cans[n] = mi.parse_mesh_entry(file[n], n)
        except Exception:
            pass
    for n in ('light_can.tex', 'light_moving_robe.tex'):
        if ti and n in file and image is None:
            try:
                image = bpy.data.images.get(n) or ti.build_image(n, ti.parse_tex(file[n], n), 'diffuse')
            except Exception:
                pass
    mats, made, hung = (_beam_mat(), _lens_mat(), _can_mat(image)), {}, 0

    # ---- the stage lights themselves
    c = bpy.data.collections.new('stage lights'); coll.children.link(c)
    for n, s in spots.items():
        own = next((v for k, v in MEMBER.items() if n.lower().startswith('_' + k)), None); s['band'] = own is not None
        mine = [k['spots'][n] for l in looks.values() for k in l['moments'] if n in k['spots']]
        if not any(x[0] > .01 and max(x[2]) > .01 for x in mine) and s['can'] not in cans:
            continue
        o = bpy.data.objects.new(n[:-5], _shape(s, cans.get(s['can']), mats, made)); c.objects.link(o); o.location = s['world'].translation; o.rotation_mode = 'QUATERNION'
        base = s['world'].to_3x3().normalized().to_quaternion(); o['gd_spot'] = n; o.visible_shadow = False; hung += 1

        def colour(m, n=n):
            x = m['spots'].get(n); return tuple(v * x[0] for v in x[2]) + (1.0,) if x else (0.0, 0.0, 0.0, 1.0)

        def turn(m, n=n, base=base):
            x = m['spots'].get(n); q = x[1] if x else (0, 0, 0, 0)
            return tuple(Quaternion((q[3], q[0], q[1], q[2])).normalized()) if sum(v * v for v in q) > .1 else tuple(base)
        show.write(o, 'color', colour, 4, start, n, False); show.write(o, 'rotation_quaternion', turn, 4, start, n, True)
        for m in sorted({x[3] for x in mine} & set(arms) | ({own} & set(arms))):       # these follow somebody around
            k = o.constraints.new('DAMPED_TRACK'); k.target = arms[m]; k.subtarget = 'bone_pelvis.mesh' if 'bone_pelvis.mesh' in arms[m].pose.bones else ''; k.track_axis = 'TRACK_Y'
            if m != own:
                f = lambda z, n=n, m=m: (1.0 if z['spots'].get(n, (0, 0, 0, ''))[3] == m else 0.0,)
                keys = sorted({(round(a[0], 2), f(a[1])[0]) for a in show.keys}); last = None
                for fr, v in keys:
                    if v != last:
                        k.influence = v; k.keyframe_insert('influence', frame=start + fr); last = v
                for fc in core._act_fcurves(o.animation_data.action) if o.animation_data and o.animation_data.action else []:
                    if fc.data_path.endswith('influence'):
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'CONSTANT'


    # ---- what lights the set
    n_lamp = 0
    for n, g in (set_['glow'].lamps if set_ else {}).items():
        has = [m['lamps'][n] for l in looks.values() for m in l['moments'] if n in m['lamps']]; n_lamp += 1
        if not has:
            continue
        get = lambda f, n=n: (lambda m: f(m['lamps'][n]) if n in m['lamps'] else None)
        show.write(g, 'nodes["colour"].inputs[0].default_value', get(lambda x: tuple(x[2])), 3, start, n)
        if 'place' in g.nodes:
            show.write(g, 'nodes["place"].inputs[0].default_value', get(lambda x: tuple(x[1])), 3, start, n); show.write(g, 'nodes["range"].inputs[1].default_value', get(lambda x: (max(1.0, x[3]),)), 1, start, n)
        if 'aim' in g.nodes:
            show.write(g, 'nodes["aim"].inputs[0].default_value', get(lambda x: tuple(Quaternion((x[0][3],) + tuple(x[0][:3])) @ Vector((0, 1, 0)))), 3, start, n)

    # ---- what lights the band: two or so for each of them, like in the game
    lc = bpy.data.collections.new('band lights'); coll.children.link(lc)
    for n in dict.fromkeys(x for l in looks.values() for m in l['moments'] for x in m['lamps']):
        who = next((m for m in arms if n.startswith(m)), None)
        if not who:
            continue
        da = bpy.data.lights.new(n[:-4], 'SUN'); da.use_shadow = False; da.angle = .05; lo = bpy.data.objects.new(da.name, da); lc.objects.link(lo); lo.rotation_mode = 'QUATERNION'
        lin = lambda m, n=n: _lin(m['lamps'][n][2]) if n in m['lamps'] else (0, 0, 0)
        show.write(da, 'energy', lambda m, lin=lin: (math.pi * max(lin(m)),), 1, start, n)
        show.write(da, 'color', lambda m, lin=lin: tuple(v / max(lin(m)) for v in lin(m)) if max(lin(m)) > 1e-9 else None, 3, start, n)
        show.write(lo, 'rotation_quaternion', lambda m, n=n: tuple((Quaternion((m['lamps'][n][0][3],) + tuple(m['lamps'][n][0][:3])) @ core._CAM_TO_BL.to_quaternion()).normalized()) if n in m['lamps'] else None, 4, start, n, True)
        lo.location = next(m['lamps'][n][1] for l in looks.values() for m in l['moments'] if n in m['lamps']); _receive(lo, [arms[who].users_collection[0]]); n_lamp += 1

    # ---- the dark, and the little light on the band that comes from nowhere
    w = bpy.data.worlds.new('%s dark' % venue); scene.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    bg = nt.nodes.new('ShaderNodeBackground'); bk = nt.nodes.new('ShaderNodeBackground'); bk.inputs[0].default_value = (0, 0, 0, 1); ray = nt.nodes.new('ShaderNodeLightPath'); mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(ray.outputs['Is Camera Ray'], mix.inputs[0]); nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(bk.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], nt.nodes.new('ShaderNodeOutputWorld').inputs[0])
    amb = next((m['ambient'][e] for l in looks.values() for m in l['moments'] for e in ('john.env', 'band.env') if e in m['ambient']), (.1, .1, .1))
    bg.inputs[0].default_value = _lin(amb) + (1.0,); scene.view_settings.view_transform = 'Standard'
    log("  lights: %d looks in %d changes, %d stage lights, %d lamps%s" % (len(looks), len(show.used), hung, n_lamp, ", not read: %s" % ', '.join(bad) if bad else ""))
    lacking = sorted(want - set(looks) - {''})
    if lacking:
        log("  lights: this stage has no %s" % ", ".join(lacking))
    return hung
