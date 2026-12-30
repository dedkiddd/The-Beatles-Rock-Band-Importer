"""The light the game puts on the Beatles themselves, for Unity / VRChat: every green screen has its own, and so does every look of a
performance space.

    export_people(root, folder)      root: the folder that holds world/

writes <folder>/people.json: {'sets': [{'place', 'look', 'long', 'dirs': three directions the light travels in (Unity's axes), 'keys': rows of
13 numbers: seconds, the light from all around, then three lamps' colours}]}, and <folder>/studio.json: the studio's own looks (STUDIO). Colours are the game's own display colours. The first lamp is the
strongest. Everything is Paul's: his lamps carry the colours, and the others' mostly borrow them from his (their directions differ a little).
"""
import json
import os
import re
import tempfile

from . import unity_avatar as ua
from . import unity_green as ug
from .unity_world import BAND, light

FILMED = .35                                                           # how bright a filmed picture is on average, thrown on somebody
ROOF = 1.1                                                            # brighter than this only burns out ordinary avatars
SPOT = .55                                                             # the plain round spotlight's picture: as it is it's nearly twice white, and the band stands at its edge
# the frame of the space's own character animation that each look's trigger plays (gobo_earth_on.trig, dots_spin.trig...), and how much of the projector's picture lands on them
LOOKS = {'performancespace01': (None, None, (1, .5, .5, .5)), 'performancespace02': None, 'performancespace03': (None, None, (0, 0, 0)),
         'performancespace04': (None, None, (SPOT, .5, .5, .5)),
         'performancespace06': ('char_color.anim', (0, 40, 30, 10, 20, 50), (0,) * 6),
         # plain, Earth, Peace, Soldiers, Flowers, Fists, All right, Bombs, Factory, Marching. The pictures are mostly dark, and thrown from two lamps: their own colours, as they come out on the curtain
         'performancespace02rev': ('char_colors.anim', (4, 7, 5, 6, 0, 1, 2, 2, 7, 1), (0, (.15, .5, .45), (.45, .45, .25), (.35, .4, .4), (.6, .4, .4), (.65, .25, .12), (.45, .45, .25), (.6, .4, .2), 0, 0))}


# Studio Two's looks, as the game's file has them: (frame of Presets.anim, the animation that recolours the finished picture and its frame, the same for the Beatles).
# Presets.anim has three more, at 0, 4 and 10. In the room they hardly differ from the light it always has, only darker
STUDIO = (('normal', None, None, None), ('blue', 1, None, None), ('green', 3, None, None), ('black & white', None, ('color_BW_shift.anim', 300), ('Char_colors.anim', 300)),
          ('blue shadows', None, ('color_Blue_shift01.anim', 300), ('paul_sihllouette.anim', 575)), ('bulldog', None, ('color_Bulldog_shift.anim', 300), ('Char_colors_bulldog.anim', 1800)))
TONED = ('main_room.env', 'main_room_no_color.env', 'control_room.env')  # which materials take the recolouring, in the order the shader counts them
NAMES5 = ('hue', 'saturation', 'lightness', 'contrast', 'brightness', 'in_lo', 'in_hi', 'out_lo', 'out_hi')


def D(v):
    return [round(-v[0], 5), round(v[2], 5), round(-v[1], 5)]


def graded(M, amb, lamps):
    """the environ's colour settings, which really work on the finished picture: what they make of somebody in white, in the shade and in each lamp"""
    if not M:
        return amb, lamps
    see = lambda c: [min(1, max(0, sum(c[i] * M[i * 3 + j] for i in range(3)) + M[9 + j])) for j in range(3)]
    dark = see(amb); return dark, [(n, [max(0, x - y) for x, y in zip(see([p + q for p, q in zip(amb, c)]), dark)], d) for n, c, d in lamps]


def thin(rows):
    """leaves out the rows that lie on the line between their neighbours"""
    out = rows[:1]
    for i in range(1, len(rows) - 1):
        a, b, c = out[-1], rows[i], rows[i + 1]; u = (b[0] - a[0]) / max(c[0] - a[0], 1e-6)
        if any(abs(x + (z - x) * u - y) > .004 for x, y, z in zip(a[1:], b[1:], c[1:])):
            out.append(b)
    if len(rows) > 1 and any(abs(x - y) > .004 for r in rows for x, y in zip(rows[0][1:], r[1:])):
        out.append(rows[-1])
    return [[round(x, 4) for x in r] for r in out]


def make(place, look, long, times, at):
    """at(t) -> ambient, [(name, colour, direction)]"""
    rows = [(t, *at(t)) for t in times]; names = list(dict.fromkeys(n for _, _, L in rows for n, _, _ in L)); way = {n: d for _, _, L in rows for n, _, d in L}
    size = {n: sum(sum(c) for _, _, L in rows for m, c, _ in L if m == n) for n in names}; names = sorted((n for n in names if size[n] > .02 * len(rows)), key=lambda n: -size[n])[:3]
    keys = []
    for t, amb, L in rows:
        col = {n: c for n, c, _ in L}; row = [t, *[min(1, x) for x in amb]]
        for i in range(3):
            c = col.get(names[i], (0, 0, 0)) if i < len(names) else (0, 0, 0); k = min(1, ROOF / max(max(c), 1e-6)); row += [x * k for x in c]
        keys.append(row)
    keys = thin(keys)
    return {'place': place, 'look': look, 'long': round(long, 3), 'lamps': names, 'dirs': [x for i in range(3) for x in (D(way[names[i]]) if i < len(names) else [0, -1, 0])], 'keys': [x for r in keys for x in r]}


def way(L):
    from mathutils import Vector
    return tuple((L['world'].to_3x3() @ Vector((0, 1, 0))).normalized())


def green(c, path, name, tmp, log):
    mi, ti = c.milo_tool('mesh_importer'), c.milo_tool('texture_importer'); tx = ua.Textures(os.path.join(tmp, 'Textures'), lambda *a: 0); s = ug.scene(c, mi, ti, path, tx, bytearray(), lambda *a: 0, None); hx = c.read_milo_set(path)
    lit = {n: light(c, ch) for (k, n), ch in hx['fx'].items() if k == 'Light'}; env = s['env']; E = env.get('paul.env')
    if not E:
        return None
    own = E['owner'] if E['owner'] in env else 'paul.env'; line = {(w, p): k for w, p, k, _ in s['lines']}; hold = {(w, p): st for w, p, k, st in s['lines']}
    def val(w, p, t, d):
        k = line.get((w, p))
        if not k:
            return d
        v = ug.value([(v if isinstance(v, (tuple, list)) else (v,), x) for x, v in k], t, hold[(w, p)], ug.lerp); return list(v)
    gain = {n: 1 if lit[n]['type'] != 3 else 0 if not lit[n]['tex'] else .5 if 'stripes' in lit[n]['tex'] else FILMED for n in E['lights'] if n in lit}       # a projector without a picture throws nothing
    names5 = NAMES5; base = E['set'] or [0] * 5 + [0] * 3 + [1] * 3 + [0] * 3 + [1] * 3; graded_ = E['set'] or any(('paul.env', p) in line for p in names5)
    def at(t):
        M = None
        if graded_:
            now = [val('paul.env', p, t, base[j:j + 1] if j < 5 else base[5 + (j - 5) * 3:8 + (j - 5) * 3])[:1 if j < 5 else 3] for j, p in enumerate(names5)]; M = ug.colour_matrix(*[x for v in now for x in v])
            if all(abs(x - y) < 1e-4 for x, y in zip(now[5], now[6])):     # everything becomes one colour: the silhouettes
                M = [0] * 9 + list(now[7])
        L = []
        for n in E['lights']:
            if n in lit and gain[n] > 0:
                o = lit[n]['owner'] if lit[n]['owner'] in lit else n; c_ = val(o, 'color', t, lit[o]['color'])[:3]; k = val(o, 'intensity', t, [1])[0] * gain[n]; L.append((n, [x * k for x in c_], way(lit[n])))
        return graded(M, list(val(own, 'ambient_color', t, env[own]['ambient'])[:3]), L)
    mine = set(E['lights']) | {lit[n]['owner'] for n in E['lights'] if n in lit} | {own, 'paul.env'}; e = 2e-3; ts = {0.0}
    for (w, p), k in line.items():
        if w in mine:
            for t, _ in k:
                ts |= {max(0, t - e), t + e} if 0 < t < s['long'] else {min(max(t, 0), s['long'])}
    return make('green', name, s['long'], sorted(ts), at)


def space(c, path, name, log):
    from mathutils import Quaternion, Vector
    hx = c.read_milo_set(path); lit = {n: light(c, ch) for (k, n), ch in hx['fx'].items() if k == 'Light'}; env = {n: c._lk_env(ch) for (k, n), ch in hx['fx'].items() if k == 'Environ'}; out = []
    def val(anim, w, p, f, d):
        for what, prop, _, k, *_ in hx['propanims'].get(anim, ()) if anim else ():
            if what == w and prop == p:
                v = ug.value([(v if isinstance(v, (tuple, list)) else (v,), t) for v, t in k], f, False, ug.slerp if p == 'rotation' and len(k[0][0]) == 4 else ug.lerp); return list(v)
        return d
    if name == 'performancespace02':                                   # a spotlight for each: then the light is that Beatle's own
        looks = [('paul', 'char_default.anim', 0, 0)] + [(who, 'Char_highlights.anim', i, 0) for i, who in enumerate(BAND)]
    else:
        anim, frames, thrown = LOOKS.get(name) or (None, None, (0,)); looks = [('paul', anim, frames[i] if frames else 0, g) for i, g in enumerate(thrown)]
    for i, (who, anim, f, thrown) in enumerate(looks):
        E = env[who + '.env']; own = E['owner'] if E['owner'] in env else who + '.env'; L = []
        for n in E['lights']:
            if n not in lit:
                continue
            l = lit[n]; k = thrown if l['type'] == 3 else 1; col = val(anim, n, 'color', f, None); q = val(anim, n, 'rotation', f, None); d = way(l)
            col = [x * val(anim, n, 'intensity', f, [1])[0] for x in col[:3]] if col else (lit.get(l['owner']) or l)['color']
            if q:                                                      # turned inside whatever it hangs on
                R = l['world'].to_3x3() @ l['local'].to_3x3().inverted() @ Quaternion((q[3], *q[:3])).to_matrix(); d = tuple((R @ Vector((0, 1, 0))).normalized())
            L.append((n, list(k) if isinstance(k, tuple) else [x * k for x in col], d))
        amb = list(val(anim, own, 'ambient_color', f, env[own]['ambient'])[:3]); amb = amb if max(amb) > 0 or i == 0 else list(env['paul.env']['ambient'])
        out.append(make(name, i, 1, [0.0], lambda t: (amb, L)))
    return out


def studio(c, path, sets):
    """the looks as numbers: lamps {name: colour}, ambient, and for each of TONED 3 rows and what's added. Adds a set of lights for the people in it"""
    hx = c.read_milo_set(path); plain = next(s for s in sets if s['place'] == 'abbeyroad01'); looks = []
    def val(anim, w, p, f, d):
        for what, prop, _, k, *_ in hx['propanims'].get(anim, ()):
            if what == w and prop == p:
                return list(ug.value([(v if isinstance(v, (tuple, list)) else (v,), t) for v, t in k], f, False, ug.lerp))
        return d
    def matrix(anim, w, f):
        base = [0] * 5 + [0] * 3 + [1] * 3 + [0] * 3 + [1] * 3                # the room as it always is was matched to pictures without its environs' own settings
        return ug.colour_matrix(*[x for j, p in enumerate(NAMES5) for x in val(anim, w, p, f, base[j:j + 1] if j < 5 else base[5 + (j - 5) * 3:8 + (j - 5) * 3])[:1 if j < 5 else 3]])
    for i, (name, preset, tone, theirs) in enumerate(STUDIO):
        L = {'name': name, 'lamps': [], 'colors': [], 'ambient': [], 'tone': []}
        if preset is not None:
            for n in ('back_wall', 'main_room_light'):
                L['lamps'].append(n); L['colors'] += [round(x, 4) for x in val('Presets.anim', n + '.lit', 'color', preset, None)[:3]]
            L['ambient'] = [round(x, 4) for x in val('Presets.anim', 'main_room.env', 'ambient_color', preset, None)[:3]]
        if tone:
            L['tone'] = [x for w in TONED for x in matrix(tone[0], w, tone[1])]
            if name == 'bulldog':                                      # the control room's walls would be plain white all round you, too much in a headset
                L['tone'][24:] = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
        looks.append(L)
        if i:
            s = dict(plain, look=str(i), keys=list(plain['keys'][:13]))
            if theirs:
                M = matrix(theirs[0], 'paul.env', theirs[1]); k = s['keys']; amb, lamps = graded(M, k[1:4], [(j, k[4 + j * 3:7 + j * 3], None) for j in range(3)]); s['keys'] = [0, *[round(x, 4) for x in amb]] + [round(x, 4) for _, col, _ in lamps for x in col]
            sets.append(s)
    return looks


def export_people(root, folder, log=print):
    c = ua._core(); home = os.path.join(root, 'world', 'dreamscape'); at = os.path.join(home, 'greenscreen', 'scene', 'gen'); sets = []; os.makedirs(folder, exist_ok=True)
    for n in ['abbeyroad01'] + sorted(LOOKS):
        p = os.path.join(home, n, 'gen', n + '.milo_xbox')
        if os.path.isfile(p):
            sets += space(c, p, n, log)
        if n == 'abbeyroad01' and os.path.isfile(p):
            looks = studio(c, p, sets); json.dump({'looks': looks}, open(os.path.join(folder, 'studio.json'), 'w'))
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, 'Textures'), exist_ok=True)
        for f in sorted(os.listdir(at)):
            if f.endswith('.milo_xbox'):
                s = green(c, os.path.join(at, f), f.split('.')[0], tmp, log)
                if s:
                    sets.append(s)
    room = next((s for s in sets if s['place'] == 'abbeyroad01'), None)
    if room:                                                           # Come Together turns everybody to ink: what the light reaches is paper, the rest is black. That takes strong lamps and little else, and one from
        # each side, or a face is all black from half the room (tried out on an avatar)
        sets += [dict(room, place='green', look=n, dirs=room['dirs'][:3] + [-room['dirs'][0], room['dirs'][1] * 1.3, -room['dirs'][2]] + room['dirs'][6:], keys=[0, .16, .16, .16, 1.1, 1.1, 1.1, 1.1, 1.1, 1.1, 0, 0, 0]) for n in ug.FADES]
    for s in sets:
        s['look'] = str(s['look']); log('%-22s %-16s %5.1f s %3d rows  %s' % (s['place'], s['look'], s['long'], len(s['keys']) // 13, ', '.join('%s (%s)' % (n[:-4], ' '.join('%.2f' % x for x in s['keys'][4 + 3 * i:7 + 3 * i])) for i, n in enumerate(s['lamps']))) + '  around (%s)' % ' '.join('%.2f' % x for x in s['keys'][1:4]))
    json.dump({'sets': sets}, open(os.path.join(folder, 'people.json'), 'w')); return sets
