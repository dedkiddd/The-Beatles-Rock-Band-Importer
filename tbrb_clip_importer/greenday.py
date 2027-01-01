"""Green Day: Rock Band songs: Billie Joe, Mike and Tre, each with his own filmed performance of the whole song.

Same engine and the same kind of files as the Beatles, with these differences:
- every member has ONE clip per song, char/<member>/song/gen/<song>.milo_xbox 'main_anim', as long as the song. Nothing has to be put
  together from notes: fingers, sticks and the runs down the ramp are all in it, and the hands sit right on the strings by themselves.
- the song's settings and its director track (camera cuts, faces) are in songs/<song>/gen/<song>_ap.milo_xbox. <song>.milo_xbox only
  has the singing (song.lipsync, 30 a second, Billie Joe's). Everybody's other faces are director keys laid over that.
- the director track names each camera shot. The venue's file has them under those names, <song>_cams.milo_xbox has the three cameras
  that were filmed with the band: a follows Billie Joe, b Mike, c Tre.
- a director key for a thing is two names (folder, thing) and a frame (see track()).
"""
import bisect
import json
import math
import os
import re
import struct
import sys

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy_extras.io_utils import ImportHelper
from mathutils import Matrix, Quaternion, Vector

core = sys.modules[__package__]
BAND = ('billiejoe', 'mikedirnt', 'trecool')
NAMES = {'billiejoe': 'Billie Joe', 'mikedirnt': 'Mike', 'trecool': 'Tre'}
HEADS = {'dookie': 'dookie', 'americanidiot': 'idiot', '21st': '21'}
# where each stadium puts the filmed performance (its floor point, the band facing the crowd). Measured on Milton Keynes: the drums,
# both mics and the venue's own cameras agree within a foot or two
# The other two are that same spot moved by how far their stages stand from it
STAGE = {'americanidiot': (-10.3, -385.0, 119.0), 'dookie': (-16.0, -26.0, 0.0), 'twentyfirst': (-11.0, -6.0, 0.0)}
AUDIO = r"D:\Music\mogg\gdrb"
# folders of separate tracks whose names don't start like the game's song names
FOLDERS = {'boulevardof': 'boulevardofbroken', 'lobotomy': 'beforethelobotomy', 'novacaineshesarebel': 'givemenovacaine', 'fod': 'fod',
           'niceguys': 'niceguysfinish', 'sassafrasroots': 'sassafras', 'seethelight': 'seethelight', 'littlegirl': 'littlegirl',
           'murdercity': 'murdercity', 'intheend': 'intheend', 'wakemeup': 'wakemeup', 'whenicomearound': 'whenicome',
           'arewethewaitingstjimmy': 'arewethewaiting', 'brainstewjaded': 'brainstew', 'geekstink': 'geekstink'}


def entries(path):
    return list(zip(*core.milo_entries(core.milo_unpack(open(path, 'rb').read()))))


def track(b, prop):
    """one director track: [(frame, value)], values are numbers or names"""
    nb = prop.encode()
    i = b.find(struct.pack('>I', len(nb)) + nb)
    if i < 0:
        return []
    p = i + 4 + len(nb) + 4
    p += 4 + struct.unpack_from('>I', b, p)[0] + 4          # what blends it
    cnt, = struct.unpack_from('>I', b, p); p += 4

    def name(q):
        n, = struct.unpack_from('>I', b, q)
        s = b[q + 4:q + 4 + n]
        if n > 80 or not all(32 <= c < 127 for c in s):
            raise ValueError
        return s.decode(), q + 4 + n
    for kind in 'osf':
        q = p; out = []
        try:
            for _ in range(cnt):
                if kind == 'o':
                    _d, q = name(q)
                if kind == 'f':
                    v, = struct.unpack_from('>f', b, q); q += 4
                else:
                    v, q = name(q)
                f, = struct.unpack_from('>f', b, q); q += 4
                if not 0 <= f < 1e5 or (out and f < out[-1][0] - .01):
                    raise ValueError
                out.append((f, v))
            if kind != 'f' and not any(v for _, v in out):       # zeros look like empty names
                continue
            return out
        except (ValueError, struct.error):
            pass
    out = []                                                    # switches: a byte and a frame
    for k in range(cnt):
        if p + 5 * k + 5 > len(b):
            return []
        v = b[p + 5 * k]; f, = struct.unpack_from('>f', b, p + 5 * k + 1)
        if v > 1 or not 0 <= f < 1e5 or (out and f < out[-1][0] - .01):
            return []
        out.append((f, v))
    return out


def value(keys, f):
    if not keys:
        return 0.0
    k = bisect.bisect_right([x[0] for x in keys], f) - 1
    if k < 0:
        return keys[0][1]
    if k + 1 >= len(keys):
        return keys[-1][1]
    (a, v), (b, w) = keys[k], keys[k + 1]
    return v + (w - v) * (f - a) / max(b - a, 1e-6)


def song_info(song_dir, song):
    """-> dict: venue, outfit, instruments per member, and the director track"""
    for (t, n), d in entries(core.song_file(song_dir, song, song + '_ap.milo_xbox')):
        if t == 'P9SongPref':
            s = [x.decode().strip('" !#') for x in re.findall(rb'[\x20-\x7e]{4,}', d)]
            pick = lambda a, no='~': next((x for x in s if x.startswith(a) and not x.startswith(no)), '')
            i = next((k for k, x in enumerate(s) if x.startswith('PART ')), 0)
            out = dict(venue=s[0], outfit=s[i + 1] if i else s[0], tempo=next((x for x in s if x in ('slow', 'medium', 'fast')), 'medium'),
                       inst={'billiejoe': pick('guitar_'), 'mikedirnt': pick('bass_', 'bass_lh'), 'trecool': pick('drum_')})
        elif t == 'PropAnim':
            dirn = d
    out['director'] = dirn
    return out


# ------------------------------------------------------------------ faces
class Face(core.FaceTrack):
    """the singing, then the song's face, brow and eyelid keys over it. There's one singing track, Billie Joe's. The others copy it while
    their vox_clone_<member>_enabled switch is on, and the song fades their own face keys out for just that long"""
    def __init__(self, arm, lips, director, member, log):
        self.ok = False
        self.poses, self.neutral = core.viseme_poses(arm)
        if not self.poses:
            return
        names, frames = core.parse_lipsync(lips) if lips else ([], [[]])
        sings = None if member == 'billiejoe' else track(director, 'vox_clone_%s_enabled' % member)
        last = {}
        cur, self.active, self.changes, self.bones = {}, [], {n: [] for n in names}, set()
        for fi, ch in enumerate(frames):
            for i, w in ch:
                cur[names[i]] = w / 255.0
            on = 1 if sings is None else next((v for f, v in reversed(sings) if f <= fi + .5), 0)
            self.active.append([(v, self.poses[n]) for n, v in cur.items() if on and v > 1e-4 and n in self.poses])
            for n, v in cur.items():
                if last.get(n, 0.0) != v * on:
                    last[n] = v * on; self.changes[n].append((fi, v * on))
        for e in list(self.poses.values()) + ([self.neutral] if self.neutral else []):
            for k in ('loc', 'quat', 'euler'):
                self.bones |= set(e[k])
        T = lambda k: track(director, '%s_%s' % (k, member))
        self.layers = [(g, T(g + '_clip'), T(g + '_clip_b'), T(g + '_weight'), T(g + '_clip_balance')) for g in ('face', 'brow', 'lid', 'add_face')]
        if not self.layers[3][1]:
            self.layers[3] = ('add_face', T('add_face_clip'), [], T('add_face_weight'), [])
        else:
            self.layers[3] = self.layers[3][:3] + (T('add_face_weight'), [])
        self.ok = True

    def _name(self, keys, f):
        k = bisect.bisect_right([x[0] for x in keys], f) - 1
        n = keys[k][1] if k >= 0 else ''
        return n.split('_', 1)[1] if isinstance(n, str) and '_' in n else ''

    def at(self, t):
        f = t * 30.0
        loc, quat, eul = core.blend_visemes(self.active[min(int(round(f)), len(self.active) - 1)])
        loc = {k: Vector(v) for k, v in loc.items()}
        for g, ka, kb, kw, kbal in self.layers:
            w = value(kw, f)
            if w < 1e-3:
                continue
            a, b = self._name(ka, f), self._name(kb, f)
            bal = value(kbal, f) if b else 0.0
            act = ([(1.0 - bal, self.poses[a])] if a in self.poses else []) + ([(bal, self.poses[b])] if b in self.poses else [])
            if not act:
                continue
            L, Q, E = core.blend_visemes(act)
            own = set(L) | set(Q) | set(E)
            if g in ('lid', 'add_face'):
                for k, v in L.items():
                    loc[k] = loc.get(k, Vector()) + Vector(v) * w
                for k, v in Q.items():
                    quat[k] = quat.get(k, Quaternion()) @ Quaternion().slerp(v, w)
                for k, v in E.items():
                    eul[k] = eul.get(k, 0.0) + v * w
                continue
            whole = g == 'face'                      # a face clip replaces the face, a brow clip only its own bones
            for k in (set(loc) | own) if whole else own:
                loc[k] = loc.get(k, Vector()).lerp(Vector(L.get(k, (0, 0, 0))), w)
            for k in (set(quat) | own) if whole else own:
                quat[k] = quat.get(k, Quaternion()).slerp(Q.get(k, Quaternion()), w)
            for k in (set(eul) | set(E)) if whole else set(E):
                eul[k] = eul.get(k, 0.0) * (1 - w) + E.get(k, 0.0) * w
        out = {}
        nl = self.neutral['loc'] if self.neutral else {}; nq = self.neutral['quat'] if self.neutral else {}
        for b in self.bones:
            q = Quaternion(nq.get(b, (1, 0, 0, 0))) @ quat.get(b, Quaternion())
            if b in eul:
                q = q @ Quaternion((0, 0, 1), eul[b])
            out[b] = (Vector(nl.get(b, (0, 0, 0))) + loc.get(b, Vector()), q)
        return out


# ------------------------------------------------------------------ the band
def his_mic(arm, member, char, coll):
    """his mic and its stand. Read piece by piece, because older versions of Milo Toolset can't open the character's own file. Each point
    goes through its bone's table entry, like the game does"""
    mi, ti = core.milo_tool('mesh_importer'), core.milo_tool('texture_importer')
    own = lambda m: os.path.join(char, m, 'gen', m + '.milo_xbox')
    objs = []; src = member + '.milo_xbox'
    for (t, n), d in entries(own(member)):
        if t != 'Mesh' or not n.startswith('mic') or 'Detachable' in n:       # Detachable: the same one again, for off the stand
            continue
        md = mi.parse_mesh_entry(d, n)
        o = mi.build_mesh_object(bpy.context, md, arm, src)
        B = [arm.data.bones[b].matrix_local @ core._xfm_matrix(x) for b, x in zip(md['bone_names'], md['bone_mats'])]
        for v, r in zip(o.data.vertices, md['verts']):
            w = [(x, B[i]) for x, i in zip(r['weights'], r['bones']) if x > 0 and i < len(B)]
            if w:
                v.co = sum((x * (M @ Vector(r['co'])) for x, M in w), Vector()) / sum(x for x, _ in w)
        o.data.update(); objs.append(o)
    core._into(objs, coll)
    shared = os.path.join(char, 'gen', 'microphone_stand_shared.milo_xbox')
    if objs and ti and os.path.exists(shared):
        texs = {n: ti.parse_tex(d, n) for n, d in core.read_milo_set(shared)['texs'].items()}
        slots = next(ti.parse_mat(d, n) for m in (member, 'billiejoe') for (t, n), d in entries(own(m)) if t == 'Mat' and n == 'mic.mat')
        imgs = {r: ti.build_image(slots[r], texs[slots[r]], r) if slots.get(r) in texs else None for r in ('diffuse', 'normal', 'specular')}
        imgs.update(emissive=None, detail=None)
        mat = mi.milo_material('mic.mat', src); ti.build_material_tree(mat, slots, imgs); ti.fill_material_settings(mat, slots, imgs)
    return objs


def bring(arm, path, coll, member, log):
    """an outfit or a head. Mike's skeleton file has no place for his hips (they're at 0), so his meshes stay as the importer puts them"""
    core._activate(arm)
    objs = core._drop_blend_meshes(core._new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(
        filepath=path, import_textures=True, import_file_bones=True, parent_to_armature=True)))
    W = core.game_rest(path, member); b = 'bone_head.mesh'
    if b in W and (W[b].translation - arm.data.bones[b].head_local).length < 2:
        core._place_file_bone_meshes(arm, path, objs, member, log)
    core._into(objs, coll)
    for o in objs:                       # the three outfits share file and material names: without this, everybody ends up in Tre's clothes
        for m in o.data.materials if o.type == 'MESH' else ():
            if m and m.get('milo_source') == os.path.basename(path):
                m['milo_source'] = member + '/' + os.path.basename(path)


def build(member, root, info, coll, log):
    """skeleton, head, outfit, mic and faces -> armature"""
    char = os.path.join(root, 'char'); gen = os.path.join(char, member, 'gen')
    objs = core._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(filepath=os.path.join(gen, member + '_skeleton.milo_xbox'), import_collisions=False))
    arm = next(o for o in objs if o.type == 'ARMATURE')
    core._into(objs, coll); arm.name = NAMES[member]; arm['gdrb_member'] = member
    head = os.path.join(gen, '%s_head_%s.milo_xbox' % (member, HEADS.get(info['outfit'], '21')))
    for p in (head, os.path.join(char, member, 'outfit', 'gen', info['outfit'] + '.milo_xbox')):
        if os.path.exists(p):
            bring(arm, p, coll, member, log)
        else:
            log("%s: missing %s" % (NAMES[member], p))
    if member != 'trecool':
        try:
            his_mic(arm, member, char, coll)
        except Exception as e:
            log("%s: no mic (%s)" % (NAMES[member], e))
    if member == 'trecool':
        core._activate(arm); core.attach_drumsticks(arm, coll, log, root)
    vis = os.path.join(gen, 'viseme.milo_xbox')
    mine = []
    if os.path.exists(vis):
        have = set(bpy.data.actions); core._activate(arm); core.import_visemes(arm, vis, log)
        mine = [a for a in bpy.data.actions if a not in have]
        for a in mine:
            a.use_fake_user = True
    return arm, mine


def kit_track(char, notes, tempo):
    """the drums' own movement (cymbals, pedals, heads) from the notes -> t -> {bone: channels}"""
    D = os.path.join(char, 'rigging', 'drum', 'gen'); layers = []
    hits = [(s, n) for s, e, n, v in notes if n in (23, 24)]
    bank = core.Bank(os.path.join(D, 'pedal_right.milo_xbox')); c = bank.get('kick_01') or (bank.get(bank.names()[0]) if bank.names() else None)
    if c and hits:
        layers.append((core.HitTrack([(s, (bank.get('kick_big') or c) if n == 23 else c) for s, n in sorted(hits)], hold=True), set(c.bones)))
    spans = sorted((s, max(e, s + .05)) for s, e, n, v in notes if n == 25)
    bank = core.Bank(os.path.join(D, 'pedal_left.milo_xbox')); dn, up = bank.get('hihat_down'), bank.get('hihat_open')
    if dn and up:
        layers.append((core.PedalTrack(dn, up, spans), set(dn.bones) | set(up.bones)))
    per = core.game_kit_clips(notes, tempo); per['hihat'] = [(s, None) for s in sorted(s for s, e, n, v in notes if n in (30, 31))]
    for piece, hs in per.items():
        f = core.KIT_PIECES.get(piece, (None,))[0]
        if not f or not hs:
            continue
        bank = core.Bank(os.path.join(D, f + '.milo_xbox')); got = []; last = -1
        for s, grp in sorted(hs, key=lambda x: x[0]):
            if s - last < 1 / 30.0:
                continue
            last = s
            if piece == 'hihat':
                c = (bank.get(core.HIHAT_OPEN_CLIP) if any(a - .02 <= s <= b + .02 for a, b in spans) else None) or bank.get('hit_closed')
            else:
                g = bank.group(grp); c = bank.get(g[0] if g else grp) or bank.get(core.KIT_PIECES[piece][2])
            if c:
                got.append((s, c))
        if got:
            layers.append((core.HitTrack(got, fade=.2), set().union(*(c.bones for _, c in got))))

    def at(t):
        pose = {}
        for trk, bones in layers:
            p, w = trk.at(t)
            if p and w > 0:
                pose = core.blend(pose, p, w, bones)
        return {b: c for b, c in pose.items() if '-toe' not in b}        # where his feet go, not a part of the kit
    return at if layers else None


# ------------------------------------------------------------------ the song's sound
def find_tracks(folder, song):
    """[files]: the song's folder of separate tracks (any name that starts like the song), or one file named like it"""
    flat = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
    if not os.path.isdir(folder):
        return []
    want = FOLDERS.get(song, song)
    for d in sorted(os.listdir(folder)):
        p = os.path.join(folder, d); n = re.sub('^greenday', '', flat(d))
        if os.path.isdir(p) and n and (n.startswith(want) or want.startswith(n)):
            got = [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith(('.ogg', '.wav', '.mp3', '.flac'))]
            if got:
                return got
    p = core.find_song_audio(folder, song)
    return [p] if p else []


def sound_start(paths, midi, log):
    """seconds the sound has to wait after the animation's start. Tracks cut from the game's files lose the silence at the front, a
    different bit per song, so it's measured: the kick and snare notes against the drum tracks, the sung notes against the voice (the
    drums alone could be right a whole bar off)."""
    try:
        import aud
        import numpy as np
    except ImportError:
        return None
    N = 200                                                            # steps a second

    def level(p):
        s = aud.Sound(p); x = s.data(); r = s.specs[0]; x = np.abs(x).max(1) if x.ndim > 1 else np.abs(x)
        k = int(r / N); x = x[:len(x) // k * k].reshape(-1, k).max(1); return x / max(np.percentile(x, 99), 1e-6), r / k

    def score(lv, rate, notes, held):
        out = np.zeros(1201)                                            # -2 to +4 seconds
        n = int(rate * (max(e for s, e in notes) + 6)); want = np.zeros(n)
        for s, e in notes:
            if held:
                want[int(s * rate):int(e * rate)] = 1
            else:
                want[int(s * rate)] = 1
        if not held:
            lv = np.maximum(np.diff(lv, prepend=0), 0)
        have = np.minimum(lv, 1)
        for i in range(1201):
            d = int(round((i - 400) * rate / N)); a = want[max(0, d):max(0, d) + len(have)]; h = have[max(0, -d):max(0, -d) + len(a)]; a = a[:len(h)]
            out[i] = (a * h).sum() / max(want.sum(), 1) - a.mean() * h.mean() * len(a) / max(want.sum(), 1)
        return out / max(out.max(), 1e-9)
    total = 0
    for p in paths:
        n = os.path.basename(p).lower()
        if 'vocal' in n and 'back' not in n:
            notes, held = [(s, e) for s, e, k, v in midi.get('PART VOCALS', []) if 36 <= k <= 84], True
        elif 'kick' in n:
            notes, held = [(s, e) for s, e, k, v in midi.get('PART DRUMS', []) if k == 96], False
        elif 'snare' in n:
            notes, held = [(s, e) for s, e, k, v in midi.get('PART DRUMS', []) if k == 97], False
        else:
            continue
        if len(notes) > 20:
            lv, rate = level(p); total = total + score(lv, rate, notes, held)
    if isinstance(total, int):
        return None
    w = (int(total.argmax()) - 400) / N
    log("  sound: starts %.2f s after the animation (measured)" % w)
    return w


# ------------------------------------------------------------------ cameras
def parse_shot(d):
    """a BandCamShot -> its keys (duration, blend, ease, fov, matrix, screen offset, targets, parent), and whether it plays a filmed camera"""
    def name(o):
        n, = struct.unpack_from('>I', d, o); s = d[o + 4:o + 4 + n]
        if n > 64 or not all(32 <= c < 127 for c in s):
            raise ValueError
        return s.decode(), o + 4 + n

    def ref(o):
        if struct.unpack_from('>I', d, o)[0] > 255:
            raise ValueError
        a, o = name(o + 4); b, o = name(o); return (a, b), o

    def key(o):
        k = dict(zip(('dur', 'blend', 'ease', 'fov'), struct.unpack_from('>4f', d, o))); m = struct.unpack_from('>12f', d, o + 16)
        if not 0 <= k['fov'] < 3.15 or not all(abs(x) < 1e5 for x in m) or not all(1e-3 < sum(x * x for x in m[r:r + 3]) < 1e6 for r in (0, 3, 6)):
            raise ValueError
        k['xfm'] = m; k['offs'] = struct.unpack_from('>2f', d, o + 64); o += 88; n, = struct.unpack_from('>I', d, o); o += 4
        if n > 16:
            raise ValueError
        k['targets'] = []
        for _ in range(n):
            t, o = ref(o); k['targets'].append(t)
        k['focus'], o = ref(o); k['parent'], o = ref(o)
        if d[o] > 1 or d[o + 21] > 1:
            raise ValueError
        k['turn'] = bool(d[o])                   # the camera turns with what it's on
        return k, o + 22
    for c in range(8, min(len(d) - 4, 4096)):
        n, = struct.unpack_from('>I', d, c)
        if not 1 <= n <= 64:
            continue
        o, out = c + 4, []
        try:
            for _ in range(n):
                k, o = key(o); out.append(k)
            film = re.search(rb'(cam_\w+)\.tnm', d)
            gone = {x.decode() for x in re.findall(rb'[\w .\-]+\.(?:mesh|grp|inst|spot|trans)', d[o:])}       # what it doesn't show
            return dict(keys=out, film=film.group(1).decode() if film else '', hide=sorted(x for x in gone if not x.startswith('bone_')))
        except (ValueError, struct.error, IndexError):
            pass
    return None


PARTS = {'neck.coll': ('bone_neck.mesh', 0), 'head.coll': ('bone_head.mesh', 4), 'face.coll': ('bone_head.mesh', 3), 'forehead.coll': ('bone_head.mesh', 6),
         'ear.coll': ('bone_head.mesh', 3), 'chest.coll': ('bone_spine3.mesh', 4), 'back.coll': ('bone_spine3.mesh', 4), 'instrument0': ('bone_guitar.mesh', 0),
         'mic.mesh': ('bone_mic.mesh', 0), '': ('bone_pelvis.mesh', -38)}


def cameras(scene, root, song_dir, song, info, arms, W, end, start, log):
    """the song's own cuts on one camera, with a marker on each. Shots of somebody who isn't built go to whoever is"""
    shots, film = {}, {}
    V = os.path.join(root, 'world', info['venue'], 'gen')
    for p in [core.song_file(song_dir, song, song + '_cams.milo_xbox')] + [os.path.join(V, info['venue'] + x + '.milo_xbox') for x in ('', '_mocams', '_bank')]:
        if not os.path.exists(p):
            continue
        for t, n, d in core.milo_tree_entries(core.milo_unpack(open(p, 'rb').read())):
            if t == 'BandCamShot' and n not in shots:
                s = parse_shot(d)
                if s:
                    shots[n] = s
            elif t in ('TransAnim', 'CamAnim') and n.startswith('cam_') and 'cams' in os.path.basename(p):
                r = core._CamRd(d); r.u(); r.u(); r.s()
                if r.y():
                    r.node()
                r.s(); r.u(); r.f(); r.u(); r.s()
                if t == 'CamAnim':
                    film.setdefault(n[:-4], {})['fov'] = [(r.f(), r.f())[::-1] for _ in range(r.u())]
                else:
                    F = film.setdefault(n[:-4], {}); F['rot'] = [(r.f(4), r.f())[::-1] for _ in range(r.u())]; F['pos'] = [(r.f(3), r.f())[::-1] for _ in range(r.u())]
    cuts = [(f, n) for f, n in track(info['director'], 'shot') if n]
    if not cuts:
        log("  cameras: this song has no cuts"); return None
    # where everybody is, every frame, evened out so the camera doesn't shake with every step
    need = {}
    for m, a in arms.items():
        need[m] = {b: [] for b in {x for x, _ in PARTS.values()} | {'bone_L-hand.mesh', 'bone_R-hand.mesh', 'bone_L-tip.mesh', 'bone_R-tip.mesh', 'bone_drumbase.mesh'} if b in a.pose.bones}
    held = {m: next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.get('tbrb_player') == a.name), None) for m, a in arms.items()}
    fixed = {m: {} for m in arms}                     # what cameras are mounted on, turning with it: (rig, bone) -> its matrix every frame
    for m, a in arms.items():
        for b in ('bone_guitar.mesh', 'bone_nut.mesh', 'bone_spine3.mesh', 'bone_drumbase.mesh', 'bone_pelvis.mesh'):
            o = next((o for o in (a, held[m]) if o and b in o.pose.bones), None)
            if o:
                fixed[m][b] = (o, [])
    for f in range(end + 1):
        scene.frame_set(start + f)
        for m, a in arms.items():
            for b, l in need[m].items():
                l.append(a.matrix_world @ a.pose.bones[b].head)
            for b, (o, l) in fixed[m].items():
                l.append(o.matrix_world @ o.pose.bones[b].matrix)
    sharp = {m: {b: list(l) for b, l in x.items()} for m, x in need.items()}
    for m in need:
        for b, l in need[m].items():
            for _ in (0, 1):
                c = l[0].copy(); r = []
                for v in l:
                    c = c * .75 + v * .25; r.append(c)
                l = r[::-1]
            need[m][b] = l
    only = next(iter(arms)) if len(arms) == 1 else None

    def spot(ref, f, need=need):
        m = ref[0] if ref[0] in need else only
        if m is None:
            return None
        b, up = PARTS.get(ref[1], (ref[1], 0))
        l = need[m].get(b) or need[m].get('bone_neck.mesh')
        return l[min(int(f), end)] + Vector((0, 0, up))

    def pose(k, f):
        M = core._xfm_matrix(k['xfm']); on = need
        if k['parent'][0]:
            P = spot(k['parent'], f)
            who = k['parent'][0] if k['parent'][0] in need else only
            at_ = fixed.get(who, {}).get(PARTS.get(k['parent'][1], (k['parent'][1], 0))[0]) if k['turn'] else None
            if at_:
                M = at_[1][min(int(f), end)] @ M; on = sharp              # bolted on: nothing evened out
            elif P is not None:
                M = Matrix.Translation(P) @ M
        T = [p for p in (spot(t, f, on) for t in k['targets']) if p is not None]
        if T:
            eye = M.translation.copy(); d = sum(T, Vector()) / len(T) - eye
            if d.length > 1:
                d.normalize(); h = math.tan(k['fov'] / 2); vx, vz = k['offs'][0] * h * 16 / 9, k['offs'][1] * h
                M = Matrix.Translation(eye) @ Matrix.Rotation(math.atan2(-d.x, d.y) + math.atan(vx), 4, 'Z') @ \
                    Matrix.Rotation(math.asin(max(-1, min(1, d.z))) - math.atan2(vz, math.hypot(vx, 1)), 4, 'X')
        return M

    def between(keys, f):
        i = max(0, bisect.bisect_right([k[0] for k in keys], f) - 1); j = min(i + 1, len(keys) - 1); a, b = keys[i], keys[j]
        return a[1], b[1], 0.0 if i == j else max(0, min(1, (f - a[0]) / (b[0] - a[0])))
    whose = {'cam_a': 'billiejoe', 'cam_b': 'mikedirnt', 'cam_c': 'trecool'}       # who each one follows, aimed within about 12 degrees

    def filmed(c, f):
        if whose.get(c) not in arms:
            c = next((x for x, m in whose.items() if m in arms and x in film), c)
        F = film[c]; a, b, u = between(F['pos'], f); p = Vector(a).lerp(Vector(b), u); a, b, u = between(F['rot'], f)
        q = Quaternion((a[3],) + tuple(a[:3])).slerp(Quaternion((b[3],) + tuple(b[:3])), u); a, b, u = between(F['fov'], f)
        return W @ Matrix.Translation(p) @ q.to_matrix().to_4x4(), a + (b - a) * u

    def at(s, f, f0):
        if s['film'] and film.get(s['film'], {}).get('pos'):
            return filmed(s['film'], f)
        t = f - f0
        for i, k in enumerate(s['keys']):
            if t < k['dur'] or i + 1 == len(s['keys']):
                return pose(k, f), k['fov']
            t -= k['dur']
            if t < k['blend']:
                u = core._cam_ease(t / k['blend'], k['ease']); q = s['keys'][i + 1]; A, B = pose(k, f), pose(q, f)
                return Matrix.Translation(A.translation.lerp(B.translation, u)) @ A.to_quaternion().slerp(B.to_quaternion(), u).to_matrix().to_4x4(), \
                    k['fov'] + (q['fov'] - k['fov']) * u
            t -= k['blend']

    def about(s):
        return {c for k in s['keys'] for c, _ in k['targets'] + [k['parent']] if c}
    usable = {n: s for n, s in shots.items() if about(s) and about(s) <= set(arms) and not s['film']}
    spare = [n for n in sorted(usable) if re.match('(BJ|MD|TC)_(Face|Front|Med|CU|Long)', n) and not re.search('Back|Hide|_R2|_L2', n)]
    cam = bpy.data.objects.new('%s camera' % song, bpy.data.cameras.new('%s camera' % song)); scene.collection.objects.link(cam); scene.camera = cam
    cam.rotation_mode = 'QUATERNION'; cam.data.sensor_fit = 'VERTICAL'; cam.data.sensor_height = 24; cam.data.clip_start = 2; cam.data.clip_end = 20000
    co = {('location', i): [] for i in range(3)}; co.update({('rotation_quaternion', i): [] for i in range(4)}); lens = []
    swapped = missing = 0; hide = []
    for i, (f0, n) in enumerate(cuts):
        f0 = int(round(f0))
        if f0 > end:
            break
        f1 = int(round(cuts[i + 1][0])) if i + 1 < len(cuts) else end + 1
        s = shots.get(n)
        if s is None:
            missing += 1
        if s is None or (not s['film'] and about(s) and not about(s) & set(arms)):
            twin = re.sub('^(BJ|MD|TC)_', {'billiejoe': 'BJ_', 'mikedirnt': 'MD_', 'trecool': 'TC_'}[next(iter(arms))], n)
            n = twin if twin in usable else (spare[(i * 7) % len(spare)] if spare else n); s = shots.get(n); swapped += 1
        if s is None:
            continue
        scene.timeline_markers.new(n.replace('.shot', ''), frame=start + f0); pq = None
        if s['hide']:
            hide.append([start + f0, s['hide']])
        for f in range(max(0, f0), min(f1, end + 1)):
            M, fov = at(s, f, f0); M = M @ core._CAM_TO_BL; q = M.to_quaternion()
            if pq and q.dot(pq) < 0:
                q.negate()
            pq = q
            for j in range(3):
                co['location', j] += [start + f, M.translation[j]]
            for j in range(4):
                co['rotation_quaternion', j] += [start + f, q[j]]
            lens += [start + f, 12 / math.tan(fov / 2)]
    for block, tag, curves in ((cam, 'camera', co), (cam.data, 'lens', {('lens', 0): lens})):
        a = bpy.data.actions.new('%s %s' % (song, tag)); block.animation_data_create(); block.animation_data.action = a
        for (path, j), v in curves.items():
            fc = core.new_fcurve(a, block, path, j, tag); k = fc.keyframe_points; k.add(len(v) // 2); k.foreach_set('co', v)
            k.foreach_set('interpolation', [0] * (len(v) // 2)); fc.update()
        if hasattr(block.animation_data, 'action_slot') and a.slots:
            block.animation_data.action_slot = a.slots[0]
    cam['gd_hide'] = json.dumps(hide)
    log("  cameras: %d cuts, the song's own%s%s" % (len(cuts), ", %d swapped (of somebody who isn't here)" % swapped if swapped else "",
                                                    ", %d not found" % missing if missing else ""))
    return cam


# ------------------------------------------------------------------ the button
@core.with_see_through
class IMPORT_OT_gdrb_song(bpy.types.Operator, ImportHelper):
    """Build Green Day and bake their filmed performance of a whole song: bodies, hands, faces, singing, instruments, cameras and sound"""
    bl_idname = "import_anim.gdrb_song"
    bl_label = "Import Green Day Song"
    bl_options = {'REGISTER', 'UNDO'}
    filename_ext = ".mid"
    filter_glob: StringProperty(default="*.mid", options={'HIDDEN'})
    billiejoe: BoolProperty(name="Billie Joe", default=True)
    mikedirnt: BoolProperty(name="Mike", default=True)
    trecool: BoolProperty(name="Tre", default=True)
    instruments: BoolProperty(name="Instruments", default=True)
    cams: BoolProperty(name="The song's cameras", default=True)
    place: EnumProperty(name="Stage", default='STAGE', items=(
        ('STAGE', "Stage and lights", "The song's venue with its light show"),
        ('LIGHTS', "Just the band and the lights", "No map: the band, their mics and instruments, and the venue's beams and changing lights on black"),
        ('NONE', "Nothing", "Only the band, no lights")), description="The lights change like in the game. Fast songs flash a lot")
    grade: BoolProperty(name="Picture effects", default=True, description="The song's contrast, colour grades and film looks, in the compositor (Blender 5)")
    audio: BoolProperty(name="Sound", default=True, description="The song's folder of separate tracks, each on its own strip, or one file named like the song")
    audio_folder: StringProperty(name="Sound folder", default=AUDIO, subtype='DIR_PATH')
    start_frame: IntProperty(name="Start frame", default=1)
    max_seconds: FloatProperty(name="Limit (s)", default=0.0, min=0.0, description="Only this many seconds (0 = the whole song)")

    def execute(self, context):
        log = lambda s: print("[Green Day]", s)
        root = core.find_root(self.filepath); song_dir = os.path.dirname(os.path.abspath(self.filepath)); song = os.path.splitext(os.path.basename(self.filepath))[0]
        if not root or not os.path.isdir(os.path.join(root, 'char', 'billiejoe')):
            self.report({'ERROR'}, "This isn't a song from Green Day: Rock Band (no char/billiejoe above it)"); return {'CANCELLED'}
        scene = context.scene; core.ensure_30fps(scene)
        try:
            info = song_info(song_dir, song)
        except Exception as e:
            self.report({'ERROR'}, "Can't read the song's settings: %s" % e); return {'CANCELLED'}
        midi = core.read_midi(self.filepath); char = os.path.join(root, 'char')
        log("%s: %s, outfit %s, %s" % (song, info['venue'], info['outfit'], ", ".join(x for x in info['inst'].values() if x)))
        lips = next((d for (t, n), d in entries(core.song_file(song_dir, song, song + '.milo_xbox')) if t == 'CharLipSync'), None)
        W = Matrix.Translation(STAGE.get(info['venue'], (0, 0, 0))) @ Matrix.Rotation(math.pi, 4, 'Z')
        coll = bpy.data.collections.new('%s band' % song); scene.collection.children.link(coll); arms = {}; end = 0; put_back = []; had = set(bpy.data.images)
        for m in BAND:
            if not getattr(self, m):
                continue
            clip = os.path.join(char, m, 'song', 'gen', song + '.milo_xbox')
            d = next((d for (t, n), d in entries(clip) if n.startswith('main_anim')), None) if os.path.exists(clip) else None
            if d is None:
                log("%s isn't in this song" % NAMES[m]); continue
            c = bpy.data.collections.new(NAMES[m]); coll.children.link(c)
            arm, mine = build(m, root, info, c, log)
            secs, frames = core.sample_clip(d, 30)
            if self.max_seconds:
                secs = min(secs, self.max_seconds)
            face = Face(arm, lips, info['director'], m, log)
            act = core.bake_song(arm, '%s_%s' % (song, m), secs - .05, lambda t: frames[min(int(round(t * 30)), len(frames) - 1)], self.start_frame, 30.0, True,
                                 face=face if face.ok else None)
            if hasattr(arm.animation_data, 'action_slot') and act.slots:
                arm.animation_data.action_slot = act.slots[0]
            core._autotwist(arm)
            for a in mine:                               # out of the way of the next member's, which have the same names
                a.name = '%s %s' % (NAMES[m], a.name)
                for k in ('milo_viseme', 'milo_viseme_neutral'):
                    if a.get(k):
                        del a[k]; put_back.append((a, k))
            inst = info['inst'][m]
            if self.instruments and inst:
                try:
                    got = core.build_instrument(m, arm, c, char, {}, {'textures': True}, log, inst=inst)
                    if got and m == 'trecool':
                        base = next((x['bone_drumbase']['pos'] for x in frames if 'pos' in x.get('bone_drumbase', {})), Vector())
                        rest = got[0].data.bones['bone_drumbase.mesh'].matrix_local.translation
                        core.place_kit(arm, got[0], base - rest)
                        k = kit_track(char, midi.get('PART DRUMS', []), midi.get('__TEMPO__'))
                        if k:
                            a = core.bake_song(got[0], '%s_kit' % song, secs - .05, k, self.start_frame, 30.0, True)
                            if hasattr(got[0].animation_data, 'action_slot') and a.slots:
                                got[0].animation_data.action_slot = a.slots[0]
                except Exception as e:
                    log("%s: %s failed (%s)" % (NAMES[m], inst, e))
            arm.matrix_world = W; arms[m] = arm; end = max(end, int(secs * 30) - 2)
            log("%s: %.0f seconds baked" % (NAMES[m], secs))
        for a, k in put_back:
            a[k] = True
        if not arms:
            self.report({'ERROR'}, "Nobody to import"); return {'CANCELLED'}
        scene.frame_start = self.start_frame; scene.frame_end = self.start_frame + end
        for i in bpy.data.images:                        # a texture's alpha is its shine, not see-through (older Milo Toolsets say otherwise)
            if i not in had and i.source == 'FILE' and i.alpha_mode == 'STRAIGHT':
                i.alpha_mode = 'CHANNEL_PACKED'
        if self.cams:
            try:
                cameras(scene, root, song_dir, song, info, arms, W, end, self.start_frame, log)
            except Exception as e:
                log("  cameras failed: %s" % e)
        set_ = gl = None
        if self.place != 'NONE':
            from . import greenday_lights as gl
            sc_ = bpy.data.collections.new('%s stage' % song); scene.collection.children.link(sc_)
            if self.place == 'STAGE':
                try:
                    set_ = gl.stage(root, info['venue'], sc_, log)
                except Exception as e:
                    log("  stage failed: %s" % e)
            if gl:
                try:
                    if 'trecool' in arms:                          # a kit's shine is meant for the game's darker highlights
                        for mt in {s.material for o in arms['trecool'].users_collection[0].all_objects if o.type == 'MESH' and o.find_armature() != arms['trecool'] for s in o.material_slots if s.material and s.material.node_tree}:
                            for n in mt.node_tree.nodes:
                                for k in ('Specular Color', 'Rim Color'):
                                    if n.type == 'GROUP' and k in n.inputs:
                                        n.inputs[k].default_value = [.3 * x for x in n.inputs[k].default_value[:3]] + [1.0]
                    gl.lights(scene, root, info, arms, midi.get('__TEMPO__'), end, self.start_frame, sc_, set_, track, log)
                except Exception as e:
                    log("  lights failed: %s" % e)
        if gl and self.cams:
            try:
                gl.clear(scene, set_, arms, end, self.start_frame, log)
            except Exception as e:
                log("  clearing the view failed: %s" % e)
        if self.grade:
            try:
                P = [(f, n) for f, n in track(info['director'], 'postproc') if f <= end]; cut = P[:1]
                for (_, was), (f, n) in zip(P, P[1:]):                # they cut, they don't blend
                    cut += [(f, was), (f, n)]
                core.import_post_effects(context, root, song_dir, song, lambda s: log("  " + s), cut, self.start_frame)
            except Exception as e:
                log("  picture effects failed: %s" % e)
        if self.audio:
            files = find_tracks(bpy.path.abspath(self.audio_folder), song)
            if files:
                wait = sound_start(files, midi, log) if len(files) > 1 else 0.0
                se = scene.sequence_editor or scene.sequence_editor_create(); strips = se.strips if hasattr(se, 'strips') else se.sequences
                used = {s.channel for s in strips}; ch = 1
                for p in files:
                    while ch in used:
                        ch += 1
                    s = strips.new_sound(name=re.sub(r'^\d+ - ', '', os.path.splitext(os.path.basename(p))[0]), filepath=p, channel=ch,
                                         frame_start=self.start_frame + int(round((wait or 0.0) * 30)))
                    used.add(ch); s.volume = .7 if len(files) > 1 else 1.0
                scene.sync_mode = 'AUDIO_SYNC'
                log("  sound: %d track(s)" % len(files))
            else:
                log("  sound: nothing for %s in %s" % (song, self.audio_folder))
        scene.frame_set(self.start_frame)
        self.report({'INFO'}, "%s: %s" % (song, ", ".join(NAMES[m] for m in arms)))
        return {'FINISHED'}

    def draw(self, context):
        L = self.layout
        r = L.row(align=True)
        for m in BAND:
            r.prop(self, m, toggle=True)
        for p in ('instruments', 'cams', 'place', 'grade', 'audio', 'audio_folder', 'start_frame', 'max_seconds'):
            L.prop(self, p)
