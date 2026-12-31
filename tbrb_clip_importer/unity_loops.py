"""Playing loops for the Unity / VRChat Beatles: desktop players have no hands to play with, so the game does it for them.

A short made-up part (a chord run, a bass line, a beat) goes through the song importer like any song would: the game's own
body clip, its strum, fret and stick clips, his fingers on the neck, his sticks on the drums. It's baked three times over
and the middle one is kept, so it goes round without a seam. The result is loops.fbx, a take per loop on his skeleton.
"""
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import unity_avatar as ua
from . import unity_play as up
from . import wii

FPS = 30
JOIN = 12                                                     # frames the end of a loop spends turning into its start
# name, tempo, mood, singing, what the hands do
GUITAR = [('Stand', 'medium', 'idle', False, 'once'), ('Slow', 'slow', 'play', False, 'slow'), ('Medium', 'medium', 'play', False, 'medium'),
          ('Fast', 'fast', 'play', False, 'fast'), ('Sing and Play', 'medium', 'play', True, 'medium'), ('Solo', 'medium', 'play_energetic', False, 'solo')]
BEATS = [('Slow Beat', 'slow', 78, 2), ('Medium Beat', 'medium', 112, 4), ('Fast Beat', 'fast', 164, 4)]
# his own parts, read from the songs' charts: menu name, song, first bar, how many, which body clips
SONGS = [('I Feel Fine', 'ifeelfine', 14, 4, 'fast'), ('Ticket to Ride', 'tickettoride', 5, 2, 'medium'), ('Come Together', 'cometogether', 2, 2, 'slow'),
         ('Tomorrow Never Knows', 'tomorrowwithin', 11, 2, 'medium'), ('Birthday', 'birthday', 4, 4, 'fast'), ('The End Solo', 'theend', 12, 8, 'medium')]
D, U, PD, PU = 110, 111, 108, 109                             # strum down / up, pick down / up
STRUMS = {'once': [(0, D)], 'slow': [(0, D), (2, D), (4, D), (6, D), (7, U)], 'medium': [(0, D), (2, D), (3, U), (5, U), (6, D), (7, U)],
          'fast': [(0, D), (2, D), (3, U), (4, D), (5, U), (6, D), (7, U)]}
# (fret position note, shape note, its flag)
OPEN = [(41, 67, 76), (41, 64, 75), (41, 60, 76), (41, 62, 76)]                                 # G Em C D
BARRE = [(45, 84, None), (45, 87, None), (47, 87, None), (45, 84, None)]                        # A D E A
LICK = [(47, 98, 100), (47, 98, 104), (47, 99, 100), (47, 99, 104), (49, 99, 104), (47, 99, 100), (47, 98, 104), (47, 98, 102)]
BASS = [(43, 97, 100), (43, 97, 100), (43, 98, 104), (43, 97, 104), (45, 97, 100), (45, 97, 100), (45, 98, 104), (43, 96, 104)]
PADS = {26: 'Snare', 27: 'Snare', 30: 'HiHatClosed', 31: 'HiHatClosed', 46: 'LeftTom', 47: 'LeftTom', 50: 'FloorTom', 51: 'FloorTom',
        48: 'RightTom', 49: 'RightTom', 34: 'LeftCrash', 35: 'LeftCrash', 36: 'LeftCrash', 37: 'LeftCrash', 38: 'RightCrash', 39: 'RightCrash', 42: 'Ride',
        23: 'Kick', 24: 'Kick'}


class _Round:
    """one clip going round every `secs`, its end faded into its start"""
    def __init__(self, clip, secs):
        self.c, self.L, self.place, self.starts = clip, secs, [], []
        self.k = max(1, round(secs / clip.secs)) if clip.secs else 1          # short clips go round more than once
        self.rate = clip.secs / (secs / self.k) if clip.secs else 0

    def at(self, t):
        from . import blend, smooth
        S, x = self.c.secs, (t * self.rate) % max(self.c.secs, 1e-3)
        p, J = self.c.at(x), min(0.6, S / 4)
        return blend(self.c.at(0.0), p, 1 - smooth((x - S + J) / J)) if x > S - J else p


def _guitar_part(style, bars, beat, bass):
    """[(start, end, note, velocity)] for one loop"""
    out, e = [], beat / 2

    def put(t, n, d):
        if n:
            out.append((t, t + d, n, 100))
    for b in range(bars):
        t0 = b * 4 * beat
        if style != 'once' and (style == 'solo' or bass):
            line = BASS if bass and style != 'solo' else LICK
            step = 2 if style == 'slow' or (bass and style == 'medium') else 1
            for i in range(0, 8, step):
                fr, st, fl = line[(i // step + (4 if b % 2 else 0)) % 8]
                put(t0 + i * e, fr, step * e * 0.9); put(t0 + i * e, st, step * e * 0.9); put(t0 + i * e, fl, step * e * 0.9)
                put(t0 + i * e, PD if bass or i % 2 == 0 else PU, 0.1)
            continue
        if style == 'once' and b:
            continue
        fr, sh, fl = (BASS[4:] if bass else BARRE if style == 'fast' else OPEN)[b % 4]
        d = (bars if style == 'once' else 1) * 4 * beat - 0.05
        put(t0, fr, d); put(t0, sh, d); put(t0, fl, d)
        for i, n in STRUMS[style]:
            put(t0 + i * e, n if not bass else PD, 0.1)
    return out


def _beat_part(name, bars, beat):
    out = []
    put = lambda x, n: out.append((x * beat, x * beat + 0.08, n, 100))
    for b in range(bars):
        t = b * 4
        fill = bars == 4 and b == 3 and name.startswith('Medium')
        for i in range(8):
            x = i / 2
            if fill and x >= 3 or name.startswith('Fast') and i in (1, 3, 7) or b == 0 and i == 0 and bars == 4:
                continue
            put(t + x, 31)
        put(t + 1, 26)
        if not fill:
            put(t + 3, 26)
        for x in ((0, 2, 2.5) if b % 2 == 0 else (0, 1.5, 2)):
            put(t + x, 24)
        if fill:
            for x, n in ((3, 26), (3.25, 27), (3.5, 46), (3.75, 51)):
                put(t + x, n)
    if bars == 4:
        put(0, 38)
    return out


def _song_part(roots, song, first, bars):
    """(seconds, [(start, end, note, velocity)]) of some bars of Ringo's part, or None without that song's files"""
    c = ua._core()
    p = next((p for r in roots if r for d in ('songs', 'songss/songs') for p in [os.path.join(r, *d.split('/'), song, song + '.mid')] if os.path.isfile(p)), None)
    if p is None:
        return None
    m = c.read_midi(p)
    down = [n[0] for n in m.get('BEAT') or [] if n[2] == 12]
    if len(down) <= first + bars:
        return None
    a, b = down[first], down[first + bars]
    secs = round((b - a) * FPS) / FPS
    k = secs / (b - a)
    # a hit played a hair early belongs to the beat after it
    return secs, [(max(0.0, (s - a) * k), max(0.05, (e - a) * k), n, v) for s, e, n, v in m.get('RINGO') or [] if a - 0.04 <= s < b - 0.04 and n < 60]


class _Song:
    """lets the song importer plan a part that isn't in any file"""
    def __init__(self, root, member, notes, bpm, tempo, inst, body):
        c = self.c = ua._core()
        self.new = {'find_root': lambda p: root, 'read_midi': lambda p: {member.upper(): sorted(notes), '__TEMPO__': [(0.0, bpm)]},
                    'load_song_prefs': lambda d, s: {'Venue': 'sullivan', 'Tempo': tempo, member.capitalize() + 'Instruments': [inst]},
                    'BodyTrack': lambda *a, **k: body, 'song_lipsync': lambda *a: None}

    def __enter__(self):
        self.old = {k: getattr(self.c, k) for k in self.new}
        for k, v in self.new.items():
            setattr(self.c, k, v)

    def __exit__(self, *a):
        for k, v in self.old.items():
            setattr(self.c, k, v)


def _clip(char, member, tempo, mood, sing, eras=('early', 'dream')):
    c = ua._core()
    for era in eras:
        b = c.Bank(os.path.join(char, member, 'body', 'gen', 'guitar_%s_%s.milo_xbox' % (era, tempo)))
        n = c.body_candidates(b.names(), 'guitar', mood, sing, era) if b.chunks else []
        k = [b.get(x) for x in n]
        k = [x for x in k if x]
        good = [x for x in k if 5.4 <= x.secs <= 10.5] or k
        if good:
            return good[0]
    return None


def _stand_sing(char, member):
    c = ua._core()
    b = c.Bank(os.path.join(char, member, 'body', 'gen', '%s_dream_medium.milo_xbox' % ('drum' if member == 'ringo' else 'guitar')))
    n = [x for x in b.names() if 'stand_sing_norm' in x] or [x for x in b.names() if 'stand_sing' in x]
    return b.get(n[0]) if n else None


def _worn(arm, char, member):
    """a bone on his chest where the avatar wears its guitar: where the game's idle holds it (see export_play)"""
    c = ua._core()
    idle = c.Bank(os.path.join(char, member, 'body', 'gen', 'guitar_early_medium.milo_xbox'))
    idle = idle.get(next((x for x in idle.names() if 'idle' in x), idle.names()[0]))
    up._pose(arm, {b: v for b, v in idle.at(0.0).items() if b != 'bone_facing'}); up._update()
    cb, gb = c.find_bone(arm, 'bone_spine2'), c.find_bone(arm, 'bone_guitar')
    M = arm.data.bones[cb].matrix_local @ arm.pose.bones[cb].matrix.inverted() @ arm.pose.bones[gb].matrix
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    c._activate(arm)
    bpy.ops.object.mode_set(mode='EDIT')
    up._bone(arm.data, 'tbrb_worn', M, cb, 0.5)
    bpy.ops.object.mode_set(mode='OBJECT')
    return 'tbrb_worn'


def _kit(arm, coll, name, path):
    c = ua._core()
    if name == wii.PREMIER:
        wii.enable()
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(filepath=path, import_collisions=False))
    rig = next(o for o in objs if o.type == 'ARMATURE')
    rig['tbrb_instrument'], rig['tbrb_player'] = name, arm.name
    c._activate(rig)
    objs += c._new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(filepath=path, import_textures=False, parent_to_armature=True))
    c._into(objs, coll)
    if name == wii.PREMIER:
        wii.lend_bones([o for o in objs if o.type == 'MESH'])
    return rig


def export_loops(context, char, member, folder, kits, guitar, log, wii_root=''):
    """kits: [(name, path, pads)], guitar: his first one, or None -> [{name, kind, take, seconds, hits, kits}]"""
    c = ua._core()
    root = os.path.dirname(char)
    sc = context.scene
    c.ensure_30fps(sc)
    quiet = lambda s: None
    out, ao, keep, rest = [], None, None, None
    jobs = []
    if guitar and member != 'ringo':
        jobs += [('guitar',) + g for g in GUITAR]
    if kits and member == 'ringo':
        jobs += [('drum',) + b + (kits, None) for b in BEATS]           # the game puts the hits in the same places at every kit
        for name, song, first, bars, tempo in SONGS:
            part = _song_part((root, wii_root), song, first, bars)
            if part is None:
                log("  loop %s: its chart isn't with the game files, so it's left out" % name); continue
            want = {PADS[n[2]] for n in part[1] if n[2] in PADS} - {'Kick', 'HiHatClosed'}
            have = sorted(kits, key=lambda k: len(want - {p['name'] for p in k[2]}))              # one with every drum it needs
            jobs.append(('drum', name, tempo, bars * 240 / part[0], bars, [have[0]] + [k for k in kits if k is not have[0]], part))
    jobs.append(('sing', 'Sing', 'medium'))
    for job in jobs:
        kind, name, tempo = job[:3]
        coll = bpy.data.collections.new('_tbrb_loop'); sc.collection.children.link(coll)
        arm = up._skeleton(char, member, coll); arm.name = member
        if ao is None:
            ao, keep = up._human_rig(arm, coll)
            sc.collection.objects.link(ao)
            rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        if kind == 'guitar':
            clip = _clip(char, member, tempo, job[3], job[4])
            bars = max(1, round(clip.secs * {'slow': 84, 'medium': 120, 'fast': 150}[tempo] / 240))
            secs = round(clip.secs * FPS) / FPS
            beat = secs / bars / 4
            one = _guitar_part(job[5], bars, beat, guitar.startswith('bass'))
            inst = guitar
        elif kind == 'drum':
            bpm, bars, group_, part = job[3:]
            secs = part[0] if part else round(bars * 240 / bpm * FPS) / FPS
            beat = secs / bars / 4
            one = part[1] if part else _beat_part(name, bars, beat)
            b = c.Bank(os.path.join(char, member, 'body', 'gen', 'drum_early_%s.milo_xbox' % tempo))
            clip = b.get(next(n for n in b.names() if n.startswith('idle_play')))
            inst = group_[0][0]
        else:
            clip = _stand_sing(char, member)
            if clip is None:
                log("  loops: no standing and singing clip for %s" % member); continue
            secs, beat, one, inst = round(clip.secs * FPS) / FPS, 0.5, [], ''
        N = int(round(secs * FPS))
        body = _Round(clip, secs)
        if kind == 'sing':
            fr = lambda t: body.at(t)
            end, extra, rig = secs * 2.1, {}, None
            act = c.bake_song(arm, name, end, fr, 0, FPS, True)
        else:
            notes = [(s + r * secs, e + r * secs, n, v) for r in range(3) for s, e, n, v in one]
            opts = dict(era='early', tempo=tempo, body=False, hist=False, scenes=False, relaxed=True, groove=1.0 if kind == 'drum' else 0.0,
                        max_seconds=secs * 2 + 1.0)
            prefs = {member.capitalize() + 'Instruments': [inst]}
            if kind == 'guitar':
                worn = _worn(arm, char, member)
            if kind == 'drum':
                rig = _kit(arm, coll, group_[0][0], group_[0][1])
            else:
                rig, group = c.build_instrument(member, arm, coll, char, prefs, {'textures': False}, quiet)
                hold = next(o for o in group if o.name.startswith('%s guitar rig' % member))
                hold.constraints[0].subtarget = worn
            said = []
            with _Song(root, member, notes, beat and 60 / beat, tempo, inst, body):
                end, fn = c.plan_song(os.path.join(root, 'songs', 'loop', 'loop.mid'), member, opts, said.append)
            extra = opts['_extra']
            act = c.bake_song(arm, name, end, fn, 0, FPS, True)
        ad = arm.animation_data
        if hasattr(ad, 'action_slot') and act.slots:
            ad.action_slot = act.slots[0]
        if kind == 'guitar':
            g = extra['guitars'][0]
            c.setup_frets(arm, rig, g['side'], g.get('offset'), g['frets'], 0, FPS, 120, 'loop', said.append)
            ex = dict(extra); ex['fret_side'] = g['side']; ex['chord_track'] = g.get('chords'); ex['strum_track'] = g.get('strum')
            c.setup_guitar_hands(arm, rig, ex, said.append, act=act, start_frame=0, scene_fps=FPS)
        elif kind == 'drum':
            keys, nf = c.bake_song.last
            hits = c.stick_hits(extra['notes'], [])
            c.place_kit(arm, rig, Vector()); c.unsplit_stool(rig, quiet); c.rig_kit_meshes(rig, sc)
            c.setup_pedal_feet(arm, rig, said.append)
            c.setup_stick_pins(arm, rig, hits, act, 0, FPS, 5.0, said.append, hold=0.6, keys=keys, tracks=extra.get('stick_tracks'))
            kact = c.bake_song(rig, 'loop_kit', end, extra['kit_frame'], 0, FPS, True)
            if hasattr(rig.animation_data, 'action_slot') and kact.slots:
                rig.animation_data.action_slot = kact.slots[0]
        if hasattr(ad, 'action_slot') and act.slots:
            ad.action_slot = act.slots[0]

        # the middle time round, as the avatar's skeleton
        order = [b.name for b in arm.data.bones if b.name in keep]
        hip = next(b for b in order if keep[b] == 'Hips')
        frames = {}
        off, struck, miss = [], {}, {}
        if kind == 'drum':
            for t, h, piece in hits:
                if secs - 1e-3 <= t < 2 * secs - 1e-3:
                    struck.setdefault(int(round(t * FPS)), []).append((h, piece))
        for f in range(N - JOIN, 2 * N):
            sc.frame_set(f)
            ev = arm.evaluated_get(context.evaluated_depsgraph_get())
            frames[f] = {b: ev.pose.bones[b].matrix.copy() for b in order}
            if kind == 'drum':
                for h, piece in struck.get(f, ()):
                    k = rig.evaluated_get(context.evaluated_depsgraph_get())
                    tb = c.find_bone(rig, c.KIT_TARGETS[piece])
                    miss.setdefault(piece, []).append(((ev.matrix_world @ ev.pose.bones['bone_%s-tip_ik.mesh' % h].tail) - (k.matrix_world @ k.pose.bones[tb].head)).length)
            if kind == 'guitar':
                off.append(_miss(ev, rig.evaluated_get(context.evaluated_depsgraph_get()), g['side'], c))
        # over the spot he stands on: the drum stool goes there too, so his seat is where the kit's seat is
        if kind == 'drum':
            sit = c.Bank(os.path.join(char, 'ringo', 'body', 'gen', 'drum_early_medium.milo_xbox')).get('idle_play_112').at(0.0)
            up._pose(arm, {b: v for b, v in sit.items() if b != 'bone_facing'})
            hold_act = ad.action; ad.action = None; up._update()
            mid = arm.pose.bones[hip].matrix.to_translation(); ad.action = hold_act
        else:
            mid = sum((frames[f][hip].to_translation() for f in range(N, 2 * N)), Vector()) / N
        d = rest[hip].to_translation() - mid; d.z = 0
        move = Matrix.Translation(d)

        def basis(f):
            world, r = {}, {}
            for b in order:
                n = keep[b]
                M = up._out(move @ frames[f][b])
                p = ao.data.bones[n].parent
                r[n] = up._basis(ao, n, M, world[p.name] if p else None)
                world[n] = M
            return r
        keys, last = [], {}
        for i in range(N):
            k = basis(N + i)
            if i >= N - JOIN:
                w = c.smooth((i - (N - JOIN) + 1) / (JOIN + 1)); a = basis(i)
                k = {n: (l.lerp(a[n][0], w), q.slerp(a[n][1] if q.dot(a[n][1]) >= 0 else -a[n][1], w)) for n, (l, q) in k.items()}
            for n, (l, q) in k.items():
                if n in last and last[n].dot(q) < 0:
                    q = -q; k[n] = (l, q)
                last[n] = q
            keys.append(k)
        take = 'Loop_%02d' % (len(out) + 1)
        _keys(ao, take, keys + [keys[0]])
        hits = sorted({(PADS[n], round(s % secs, 4)) for s, e, n, v in one if n in PADS}) if kind == 'drum' else []
        out.append({'name': name, 'kind': kind, 'take': take, 'seconds': N / FPS,
                    'hits': [{'pad': p, 'time': t} for p, t in hits], 'kits': [k[0] for k in group_] if kind == 'drum' else []})
        fw = [up._out(frames[f][hip]).to_quaternion() @ (up._out(rest[hip]).to_quaternion().inverted() @ Vector((0, -1, 0))) for f in range(N, 2 * N, 10)]
        note = ', faces %.0f degrees' % math.degrees(sum(math.atan2(v.x, -v.y) for v in fw) / len(fw))
        if off:
            o = sorted(off)
            note += ", fret hand %.1f mm off its spot (worst %.0f)" % (o[len(o) // 2] * 25.4, o[-1] * 25.4)
        if miss:
            note += ", stick tips off their spots: " + ', '.join('%s %.0f mm' % (k, max(v) * 25.4) for k, v in sorted(miss.items()))
            inst = ' on ' + inst
        log("  loop %s%s: %s, %.1f s, %.0f bpm%s" % (name, inst if miss else '', clip.name, N / FPS, 60 / beat, note))
        for o in list(coll.objects):
            if o is not ao:
                bpy.data.objects.remove(o)
        for a in [a for a in bpy.data.actions if not a.name.startswith('Loop_')]:
            bpy.data.actions.remove(a)
    if not out:
        return []
    # Unity takes the pose it finds in the file for how he stands: a seated one would make him a shorter man
    sc.frame_set(-20)
    ua._fbx(os.path.join(folder, 'loops.fbx'), [ao], anim=True)
    return out


def _miss(arm, rig, side, c):
    """inches between his finger point and the spot on the neck the chord wants it on"""
    b = arm.pose.bones.get(c.find_bone(arm, 'bone_%s-tip' % side) or '')
    con = next((k for k in b.constraints if k.type == 'IK' and k.target), None) if b else None
    if not con:
        return 0.0
    t = con.target.matrix_world if not con.subtarget else con.target.matrix_world @ con.target.pose.bones[con.subtarget].matrix
    return ((arm.matrix_world @ b.tail) - t.to_translation()).length


def _keys(ob, name, keys):
    """like unity_play._strip, but quick enough for hundreds of frames"""
    c = ua._core()
    act = bpy.data.actions.new(name)
    ad = ob.animation_data or ob.animation_data_create()
    ad.action = act
    n = len(keys)
    for pb in ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    for b in keys[0]:
        for prop, size, k in (('location', 3, 0), ('rotation_quaternion', 4, 1)):
            for i in range(size):
                fc = c.new_fcurve(act, ob, 'pose.bones["%s"].%s' % (b, prop), i, b)
                fc.keyframe_points.add(n)
                fc.keyframe_points.foreach_set('co', [x for f in range(n) for x in (f, keys[f][b][k][i])])
                fc.update()
    ad.action = None
    tr = ad.nla_tracks.new(); tr.name = name
    st = tr.strips.new(name, 0, act); st.name = name
    st.extrapolation = 'NOTHING'
    if hasattr(st, 'action_slot') and act.slots:
        st.action_slot = act.slots[0]
    for pb in ob.pose.bones:
        pb.matrix_basis = Matrix()
