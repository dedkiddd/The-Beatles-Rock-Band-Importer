bl_info = {
    "name": "Rock Band / TBRB Character Clips (.milo_xbox)",
    "author": "made for dedkiddd's port",
    "version": (2, 10, 1),
    "blender": (4, 5, 0),
    "location": "File > Import > TBRB ...; 3D View > Sidebar > TBRB (GMod export)",
    "description": "Imports the game's CharClipSamples animations as Actions onto the game's own rigs",
    "category": "Import-Export",
}

# How it works
#   A character milo (char/<member>/body/gen/*.milo_xbox, char/<member>/song/gen/*.milo_xbox,
#   char/<member>/venue/gen/dreamscape.milo_xbox, ...) holds CharClipSamples: per-bone keyed channels
#   (position, quaternion, or a single Z rotation) in each bone's parent space, in inches, the same space the
#   milo rigs are built in. Rigs imported from the game's milos have each bone's rest matrix equal to the
#   game's own bone transform, so each sample goes straight onto the bone, no retargeting:
#       pose basis = (rest local)^-1 @ (animated local)
#   Bones a clip doesn't key stay at their rest pose. Each clip becomes one Action (30 fps, frame 1 = clip start).

import struct
import zlib
import types
import sys
import fnmatch
import itertools
import math

import bpy
from bpy.props import StringProperty, BoolProperty, IntProperty, FloatProperty
from bpy_extras.io_utils import ImportHelper
from mathutils import Matrix, Quaternion, Vector, Euler

POS_SCALE = 1300 / 32767.0
ROTZ_SCALE = 20 / 32767.0


# ------------------------------------------------------------------ Milo Toolset (jimmyeatwaffles' add-on)
def milo_tool(name):
    """a module of the installed Milo Toolset, whatever its folder is called (GitHub's zip makes it milotoolset-main)"""
    m = sys.modules.get('milotoolset-main.' + name)
    if m is None:
        for k in list(sys.modules):
            if k.endswith('.' + name) and 'milotoolset' in k.lower().replace('_', '').replace('-', '').replace(' ', ''):
                m = sys.modules[k]
                break
    if name == 'texture_importer' and hasattr(m, 'parse_mat') and not hasattr(m, '_tbrb_parse_mat'):
        m._tbrb_parse_mat = m.parse_mat
        m.parse_mat = lambda chunk, *a, **k: m._tbrb_parse_mat(plain_mat(chunk), *a, **k)
    return m


def plain_mat(c):
    """a material with the notes some carry at the front taken off (Paul's stripped Rickenbacker has "dreamscape_switch"
    and four more): the toolset expects none, and would read its colours from the wrong place"""
    def text(p):
        n = struct.unpack_from('>I', c, p)[0]
        if n > 256:
            raise ValueError
        return p + 4 + n
    try:
        if struct.unpack_from('>I', c, 0)[0] != 55:
            return c
        p = text(8)
        if p == 12 and c[12] == 0:
            return c
        if c[p]:
            n = struct.unpack_from('>H', c, p + 1)[0]
            p += 7
            for _ in range(n):
                kind = struct.unpack_from('>I', c, p)[0]
                if kind in (0, 1, 6):                           # a number
                    p += 8
                elif kind in (2, 4, 5, 18):                     # a word
                    p = text(p + 4)
                else:
                    return c
        else:
            p += 1
        return c[:8] + bytes(5) + c[p:]
    except (struct.error, IndexError, ValueError):
        return c


# ------------------------------------------------------------------ milo container
def milo_unpack(data):
    magic, off, nb, mx = struct.unpack('<IIII', data[:16])
    sizes = struct.unpack('<%dI' % nb, data[16:16 + 4 * nb])
    o = off
    out = []
    for s in sizes:
        packed = magic != 0xCABEDEAF and not (magic == 0xCDBEDEAF and s >> 24)
        s &= 0x00FFFFFF
        blk = data[o:o + s]
        o += s
        best = None
        # some milos put the block's unpacked size (4 bytes) in front of it. Read at the wrong place a block can
        # still "unpack" to a few junk bytes, so the longer of the two readings is the real one
        for b in ((blk, blk[4:]) if packed else ()):
            try:
                r = zlib.decompress(b, -15)
                if best is None or len(r) > len(best):
                    best = r
            except Exception:
                pass
        out.append(blk if best is None else best)
    return b''.join(out)


def milo_entries(body):
    o = 4
    L, = struct.unpack('>I', body[o:o + 4]); o += 4 + L
    L, = struct.unpack('>I', body[o:o + 4]); o += 4 + L
    o += 8
    n, = struct.unpack('>I', body[o:o + 4]); o += 4
    ents = []
    for _ in range(n):
        L, = struct.unpack('>I', body[o:o + 4]); t = body[o + 4:o + 4 + L].decode('latin1'); o += 4 + L
        L, = struct.unpack('>I', body[o:o + 4]); nm = body[o + 4:o + 4 + L].decode('latin1'); o += 4 + L
        ents.append((t, nm))
    marks = []
    i = body.find(b'\xad\xde\xad\xde', o)
    while i >= 0:
        marks.append(i)
        i = body.find(b'\xad\xde\xad\xde', i + 4)
    chunks = []
    for k in range(len(ents)):
        a = marks[k] + 4 if k < len(marks) else None
        b = marks[k + 1] if k + 1 < len(marks) else len(body)
        chunks.append(body[a:b] if a else b'')
    return ents, chunks


def group_clips(ch):
    o = 17
    n, = struct.unpack('>I', ch[o:o + 4]); o += 4
    out = []
    for _ in range(n):
        L, = struct.unpack('>I', ch[o:o + 4]); out.append(ch[o + 4:o + 4 + L].decode('latin1')); o += 4 + L
    return out


# ------------------------------------------------------------------ CharClipSamples
def clip_header(d):
    o = 12
    L, = struct.unpack('>I', d[o:o + 4]); o += 4 + L
    rev, = struct.unpack('>I', d[8:12])
    if rev > 0:
        L, = struct.unpack('>I', d[o:o + 4]); o += 4 + L
    o += 1
    return struct.unpack('>fff', d[o:o + 12])  # start beat, end beat, beats per second


REAL_TIME = 0x200       # a clip's play flags: this one runs at the speed it was recorded; without it, on the song's beat
def clip_play(d):
    """-> (play flags, blend beats, {next clip: [(beat here, beat there)]}): the spots where the game hands over to another clip"""
    o = 12
    L, = struct.unpack('>I', d[o:o + 4]); o += 4 + L
    if struct.unpack('>I', d[8:12])[0] > 0:
        L, = struct.unpack('>I', d[o:o + 4]); o += 4 + L
    o += 13
    _, flags, width = struct.unpack('>IIf', d[o:o + 12]); o += 12
    nodes = {}
    try:
        for p in range(o, o + 48):      # a few numbers whose size differs per version, then: count, name, pairs of beats
            n, L = struct.unpack('>II', d[p:p + 8])
            nm = d[p + 8:p + 8 + L]
            if 0 < n < 400 and 2 < L < 64 and len(nm) == L and all(48 <= c < 123 for c in nm):
                o = p + 4; got = {}
                for _ in range(n):
                    L, = struct.unpack('>I', d[o:o + 4]); nm = d[o + 4:o + 4 + L].decode('ascii'); o += 4 + L
                    k, = struct.unpack('>I', d[o:o + 4]); o += 4
                    if L > 64 or k > 2000:
                        raise ValueError
                    f = struct.unpack('>%df' % (2 * k), d[o:o + 8 * k]); o += 8 * k
                    got[nm] = list(zip(f[::2], f[1::2]))
                nodes = got
                break
    except (ValueError, struct.error, UnicodeDecodeError):
        pass
    return flags, width, nodes


def read_group(d, o):
    ver, n = struct.unpack('>II', d[o:o + 8]); o += 8
    names = []
    for _ in range(n):
        L, = struct.unpack('>I', d[o:o + 4]); names.append(d[o + 4:o + 4 + L].decode('latin1')); o += 4 + L + 4
    counts = struct.unpack('>7I', d[o:o + 28]); o += 28
    comp, nsamp = struct.unpack('>II', d[o:o + 8]); o += 8
    nfr, = struct.unpack('>I', d[o:o + 4]); o += 4
    frames = struct.unpack('>%df' % nfr, d[o:o + 4 * nfr]); o += 4 * nfr
    npos = counts[1] - counts[0]; nscl = counts[2] - counts[1]; nq = counts[3] - counts[2]
    nr = counts[6] - counts[3]
    if comp == 1:                               # Green Day's short drum clips: positions in inches (4 floats each), the rest as usual
        ss = (npos * 16 + nscl * 16 + nq * 8 + nr * 2 + 15) & ~15
        samples = []
        for s in range(nsamp):
            q = o + s * ss
            pos = tuple(v / POS_SCALE for i in range(npos) for v in struct.unpack('>3f', d[q + 16 * i:q + 16 * i + 12])); q += 16 * (npos + nscl)
            qu = struct.unpack('>%dh' % (4 * nq), d[q:q + 8 * nq]); q += 8 * nq
            samples.append((pos, qu, struct.unpack('>%dh' % nr, d[q:q + 2 * nr])))
        return dict(names=names, counts=counts, nsamp=nsamp, frames=frames, samples=samples), o + nsamp * ss
    ss = (npos * 6 + nscl * 6 + nq * 8 + nr * 2 + 15) & ~15
    samples = []
    for s in range(nsamp):
        q = o + s * ss
        pos = struct.unpack('>%dh' % (3 * npos), d[q:q + 6 * npos]); q += 6 * npos
        q += 6 * nscl
        qu = struct.unpack('>%dh' % (4 * nq), d[q:q + 8 * nq]); q += 8 * nq
        rot = struct.unpack('>%dh' % nr, d[q:q + 2 * nr])
        samples.append((pos, qu, rot))
    o += nsamp * ss
    return dict(names=names, counts=counts, nsamp=nsamp, frames=frames, samples=samples), o


def load_clip(d):
    i = d.find(b'bone_') - 12
    g1, o = read_group(d, i)
    g2 = None
    j = d.find(b'bone_', o) - 12
    if j > 0:
        try:
            g2, _ = read_group(d, j)
        except Exception:
            g2 = None
    return g1, g2


def channels(g, s):
    """bone name -> {'pos': Vector, 'quat': Quaternion, 'rotz': float}"""
    n = g['names']; c = g['counts']
    pos, qu, rot = g['samples'][s]
    out = {}
    for k, nm in enumerate(n[c[0]:c[1]]):
        out.setdefault(nm[:-4], {})['pos'] = Vector(pos[3 * k:3 * k + 3]) * POS_SCALE
    for k, nm in enumerate(n[c[2]:c[3]]):
        x, y, z, w = (v / 32767.0 for v in qu[4 * k:4 * k + 4])
        q = Quaternion((w, x, y, z)); q.normalize()
        out.setdefault(nm[:-5], {})['quat'] = q
    # x / y / z single-axis rotations (the game uses z)
    for axis, (a, b) in (('rotx', (c[3], c[4])), ('roty', (c[4], c[5])), ('rotz', (c[5], c[6]))):
        for k, nm in enumerate(n[a:b]):
            out.setdefault(nm[:-5], {})[axis] = rot[(a - c[3]) + k] * ROTZ_SCALE
    return out


def lerp_channels(a, b, t):
    out = {}
    for bone, ch in a.items():
        cb = b.get(bone, ch)
        o = {}
        for k, v in ch.items():
            w = cb.get(k, v)
            if k == 'quat':
                o[k] = v.slerp(w, t)
            elif k == 'pos':
                o[k] = v.lerp(w, t)
            else:
                o[k] = v + (w - v) * t
        out[bone] = o
    return out


def sample_clip(d, fps):
    """-> (seconds, [ {bone: channels} per frame ])"""
    sb, eb, bps = clip_header(d)
    g1, g2 = load_clip(d)
    secs = (eb - sb) / (bps or 1)
    n = g1['nsamp']; table = g1['frames']
    const = channels(g2, 0) if g2 and g2['nsamp'] else {}
    nf = max(1, int(round(secs * fps))) + 1
    frames = []
    for k in range(nf):
        idx = min(k / fps, secs) * 30
        if table:
            i0 = max(0, min(int(idx), len(table) - 1)); i1 = min(i0 + 1, len(table) - 1); t = idx - i0
            sp = table[i0] * (1 - t) + table[i1] * t
        else:
            sp = idx / max(secs * 30, 1e-6) * (n - 1)
        sp = max(0, min(sp, n - 1)); s0 = int(sp); s1 = min(s0 + 1, n - 1)
        ch = lerp_channels(channels(g1, s0), channels(g1, s1), sp - s0)
        for bone, c in const.items():
            dst = ch.setdefault(bone, {})
            for kk, v in c.items():
                dst.setdefault(kk, v)
        frames.append(ch)
    return secs, frames


# ------------------------------------------------------------------ onto the rig
def find_bone(arm, name):
    bones = arm.data.bones
    for cand in (name + '.mesh', name, name.replace('bone_', '') + '.mesh'):
        if cand in bones:
            return cand
    return None


def rest_local(bone):
    if bone.parent:
        return bone.parent.matrix_local.inverted() @ bone.matrix_local
    return bone.matrix_local.copy()


def build_action(arm, clip_name, frames, root_motion, start_frame, fps_scale):
    act = bpy.data.actions.new(clip_name)
    act.use_fake_user = True
    # layered actions (Blender 4.4+) make their curves for the rig they're on
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    names = {}
    for ch in frames:
        for b in ch:
            if b not in names:
                names[b] = find_bone(arm, b)
    curves = {}
    prev_q = {}
    for fi, ch in enumerate(frames):
        frame = start_frame + fi * fps_scale
        for b, c in ch.items():
            bn = names.get(b)
            if not bn:
                continue
            bone = arm.data.bones[bn]
            rl = rest_local(bone)
            R = rl.to_3x3()
            t = rl.translation.copy()
            if 'quat' in c:
                R = c['quat'].to_matrix()
            if 'rotz' in c:
                R = Matrix.Rotation(c['rotz'], 3, 'Z')
            if 'roty' in c:
                R = Matrix.Rotation(c['roty'], 3, 'Y')
            if 'rotx' in c:
                R = Matrix.Rotation(c['rotx'], 3, 'X')
            if 'pos' in c:
                t = c['pos'].copy()
            if not root_motion and bone.parent is None and 'pos' in c:
                # keep the height and lean, not the travel across the floor
                t = Vector((rl.translation.x, rl.translation.y, t.z))
            anim = Matrix.Translation(t) @ R.to_4x4()
            basis = rl.inverted() @ anim
            loc, rot, _ = basis.decompose()
            if bn in prev_q and prev_q[bn].dot(rot) < 0:
                rot.negate()
            prev_q[bn] = rot
            path = 'pose.bones["%s"]' % bn
            for prop, vals in (('location', loc), ('rotation_quaternion', rot)):
                for i, v in enumerate(vals):
                    key = (path, prop, i)
                    fc = curves.get(key)
                    if fc is None:
                        fc = new_fcurve(act, arm, '%s.%s' % (path, prop), i, bn)
                        curves[key] = fc
                    fc.keyframe_points.insert(frame, v, options={'FAST'})
    for fc in curves.values():
        fc.update()
    return act


def new_fcurve(act, arm, data_path, index, group):
    # Blender 4.4+ (layered actions): curves live in the slot made for this rig
    ensure = getattr(act, "fcurve_ensure_for_datablock", None)
    if ensure is not None:
        try:
            return ensure(arm, data_path, index=index, group_name=group)
        except TypeError:
            # Blender 4.4 / 4.5: no group_name argument yet (added in 5.0)
            fc = ensure(arm, data_path, index=index)
            try:
                if group and fc.group is None:
                    cb = act.layers[0].strips[0].channelbag(act.slots[0])
                    grp = cb.groups.get(group) or cb.groups.new(group)
                    fc.group = grp
            except Exception:
                pass
            return fc
    return act.fcurves.new(data_path, index=index, action_group=group)


PLAY_BONE_KEYS = ('upperarm', 'forearm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb', 'pick', 'strum',
                  'tip', 'twist', 'wrist')


def _act_fcurves(act):
    try:
        return list(act.fcurves)
    except Exception:
        out = []
        for l in act.layers:
            for st in l.strips:
                for cb in st.channelbags:
                    out += list(cb.fcurves)
        return out


def split_nla_tracks(arm, act, log, play_label="Playing"):
    """the baked action -> 3 NLA tracks on the rig: Body (everything else), <play_label> (arms, hands, fingers,
    pick and the instrument IK switches) and Visemes (the face), so each can be muted on its own"""
    face = set(act.get('tbrb_face_bones', []))

    def bone_of(path):
        if path.startswith('pose.bones["'):
            return path[len('pose.bones["'):].split('"]', 1)[0]
        return None

    def group(fc):
        p = fc.data_path
        b = bone_of(p)
        if '.constraints[' in p:
            return 'play'
        if b is None:
            return 'body'
        if b in face:
            return 'face'
        lb = b.lower()
        if (lb.startswith('bone_l-') or lb.startswith('bone_r-')) and any(k in lb for k in PLAY_BONE_KEYS):
            return 'play'
        return 'body'
    names = {'body': 'Body', 'play': play_label, 'face': 'Visemes'}
    buckets = {}
    for fc in _act_fcurves(act):
        n = len(fc.keyframe_points)
        co = [0.0] * (2 * n)
        fc.keyframe_points.foreach_get('co', co)
        ip = [0] * n
        try:
            fc.keyframe_points.foreach_get('interpolation', ip)
        except Exception:
            ip = None
        buckets.setdefault(group(fc), []).append((fc.data_path, fc.array_index, co, ip))
    ad = arm.animation_data
    acts = {}
    counts = {}
    for g, curves in buckets.items():
        a = bpy.data.actions.new('%s_%s' % (act.name, names[g].lower()))
        a.use_fake_user = True
        ad.action = a          # new curves are made for the slot of the action the rig has
        if hasattr(ad, 'action_slot') and a.slots:
            ad.action_slot = a.slots[0]
        for path, idx, co, ip in curves:
            nf = new_fcurve(a, arm, path, idx, bone_of(path) or names[g])
            nf.keyframe_points.add(len(co) // 2)
            nf.keyframe_points.foreach_set('co', co)
            if ip:
                try:
                    nf.keyframe_points.foreach_set('interpolation', ip)
                except Exception:
                    pass
            nf.update()
        acts[g] = a
        counts[g] = len(curves)
    for t in [t for t in ad.nla_tracks if t.name in names.values()]:
        ad.nla_tracks.remove(t)
    start = int(act.frame_range[0])
    for g in ('body', 'play', 'face'):       # bottom to top: the upper tracks replace only the channels they key
        a = acts.get(g)
        if a is None:
            continue
        tr = ad.nla_tracks.new()
        tr.name = names[g]
        st = tr.strips.new(names[g], start, a)
        if hasattr(st, 'action_slot') and a.slots:
            st.action_slot = a.slots[0]
        st.blend_type = 'REPLACE'
    ad.action = None
    log("  NLA: %s" % ", ".join("%s (%d curves)" % (names[g], counts[g]) for g in ('body', 'play', 'face')
                               if g in counts))
    return acts


def action_end(act, default):
    try:
        return int(math.ceil(act.frame_range[1]))
    except Exception:
        return default


# ================================================================== song mode
#   A whole song's performance for one Beatle, baked into a single Action:
#     body   - the song's director track (body_<member> / hist_clip_<member> in songs/<song>/gen/<song>.milo_xbox)
#              picks the body-set clips (char/<member>/body/gen/<set>_<era>_<tempo>) and the song clips
#              (char/<member>/song/gen/<SongClips>).
#     hands  - the song MIDI's member track (JOHN / PAUL / GEORGE / RINGO):
#              Ringo: Rock Band drum-animation notes 24-51 -> stick clips (char/rigging/drum/gen/stick_<hand>_<tempo>)
#                     and the kick / hi-hat pedal clips, each lined up so it hits on the note.
#              guitar / bass: notes 108-111 -> pick / strum clips (char/guitar/gen/strum_<hand>),
#                     chord notes -> finger shapes from char/rigging/gen/guitar_<rh|lh> (fingers only).
import os
import re
import json
import bisect

EARLY_VENUES = {'cavern', 'sullivan', 'shea', 'budokan'}
DRUM_KITS = ('drum_rooftop', 'drum_cavern', 'drum_sullivan', 'drum_shea', 'drum_budokan', 'drum_pepper',
             'drum_dream01', 'drum_dream02', 'drum_dream03', 'drum_dream04')
SONG_FPS = 30.0

# The game's drum MIDI, from config/midi_parsers.dta (drums_right_hand / drums_left_hand / drums_<piece>):
#   each hand only reacts to its own notes; which clip a hit gets (big / norm / tap / hover) comes from the SPACE to the
#   previous and next note on that parser (rt_test_space), never from velocity. 40 / 41 are the only cymbal grabs.
TAP_SPACE, NORM_SPACE, BIG_SPACE = 0.22, 0.37, 0.75
HAND_NOTES = {
    'R': {27: 'snare', 31: 'hihat', 36: 'crash_l', 37: 'crash_l', 38: 'crash_r', 39: 'crash_r', 42: 'ride',
          47: 'tom_l', 49: 'tom_r', 51: 'floortom'},
    'L': {26: 'snare', 30: 'hihat', 34: 'crash_l', 35: 'crash_l', 46: 'tom_l', 48: 'tom_r', 50: 'floortom'},
}
HAND_ALLOWED = {'R': (27, 31, 32, 36, 37, 38, 39, 40, 41, 42, 47, 49, 51),     # 32: allowed, unhandled (spacing only)
                'L': (26, 30, 34, 35, 40, 41, 46, 48, 50)}
DRUM_NOTES = {n: (h, p, 0) for h, m in HAND_NOTES.items() for n, p in m.items()}   # note: (hand, piece, -)
# cymbal grabs (chokes): note 41 = left cymbal, 40 = right cymbal. BOTH hand parsers play <cymbal>_grab on the note and
# the cymbal plays hit_grab. In the game's grab clips the right stick does the hit (its tip reaches the cymbal at the
# clip's impact) and the left hand grabs (holds by the edge ~0.7-1.5 s in) - for both cymbals.
CHOKE_NOTES = {41: ('R', 'L', 'crash_l'), 40: ('R', 'L', 'crash_r')}   # note: (hitting hand, grabbing hand, cymbal)
STRUM_CENTRE = 1.0       # how far the strum offset empty starts pulling the game's pick spot onto bone_target_strum
CHOKE_DELAY = 0.0        # both hands play the choke clip from the note (the clip itself has the grab after the hit)
GRAB_NOTES = {n: (v[1], v[2]) for n, v in CHOKE_NOTES.items()}   # the grab part of each choke
GRAB_RIM = 0.9           # where his hand takes the cymbal: this much of its radius out (its edge)
GRAB_LEAN_MAX = math.radians(22.0)   # a cymbal grab out of reach: his upper body bends toward it, up to this
GRAB_BEFORE, GRAB_AFTER, GRAB_RAMP = 0.5, 0.9, 0.4   # seconds: his hand is on the cymbal from before the grab to
#                                                         after it, easing in / out
KIT_PIECES = {   # piece: (char/rigging/drum/gen file, clip for hard hits, clip for normal hits)
    'snare': ('snare', 'hit_norm', 'hit_tap'), 'hihat': ('hihat', 'hit_closed', 'hit_closed'),
    'ride': ('ride', 'norm', 'tap'), 'crash_l': ('cymbal_left', 'big', 'norm'), 'crash_r': ('cymbal_right', 'big', 'norm'),
    'tom_l': ('tom_left', 'hit_norm', 'hit_tap'), 'tom_r': ('tom_right', 'hit_norm', 'hit_tap'),
    'floortom': ('floortom', 'hit_norm', 'hit_tap'), 'kick': ('kick', 'kick', 'kick'),
    'crash_l_grab': ('cymbal_left', 'cymbal_grab_01', 'cymbal_grab_01'),
    'crash_r_grab': ('cymbal_right', 'cymbal_grab_01', 'cymbal_grab_01'),
}
HIHAT_OPEN_CLIP = 'hit_open'    # the hi-hat cymbals' wobble when it's hit while his foot has it open (note 25)
STRUM_NOTES = {108: 'pick_down', 109: 'pick_up', 110: 'strum_down', 111: 'strum_up',
               112: 'pick_thumb', 113: 'pick_index', 114: 'pick_middle'}
DEFAULT_CHORDS = ""      # extra "note:clip" overrides; the game's own mapping (FRET_GROUP_NOTES) is always used
# The game's fret MIDI (config/midi_parsers.dta, GUITARFRETMAPPINGS / GUITARFRETFLAGS): one note picks a clip GROUP
# (which string, which chord), flag notes at the same time pick the clip inside it (which finger + vibrato, or the
# chord quality). The groups live in char/rigging/gen/guitar_rh|lh.milo_xbox (the fret_left / fret_right clip set).
FRET_GROUP_NOTES = {96: 'single_string_low', 97: 'single_string_2', 98: 'single_string_3', 99: 'single_string_high',
                    60: 'chord_c', 62: 'chord_d', 64: 'chord_e', 67: 'chord_g', 69: 'chord_a',
                    84: 'e_major_barre', 85: 'e_minor_barre', 86: 'e_sus6_barre', 87: 'a_major_barre',
                    88: 'a_minor_barre', 89: 'a_sus4_barre', 90: 'open', 91: 'all_down', 92: 'e_7_barre',
                    93: 'a_7_barre', 94: 'bend_up_g', 95: 'bend_up_e', 115: 'a_sus6_barre'}
FRET_FINGER_FLAGS = {100: ('index', False), 101: ('index', True), 102: ('middle', False), 103: ('middle', True),
                     104: ('ring', False), 105: ('ring', True), 106: ('pinky', False), 107: ('pinky', True)}
FRET_CHORD_FLAGS = {76: '', 75: 'm', 77: 'sus4', 81: 'sus6', 82: '7'}   # major / minor / sus4 / sus6 / seven
FRET_FLAG_WINDOW = 0.04   # s: a flag note counts for a shape note starting within this of it
FRET_MAX_GAP = 0.5        # s: a shape holds this long past its note (the parser's max_gap) ...
FRET_IDLE = True          # ... then the 'open' group (all_up) plays until the next shape (insert_idle open)


def fret_pick_clip(groups, group, finger, vib, quality):
    names = groups.get(group) or []
    if not names:
        return None
    if group.startswith('single_string'):
        f = finger or 'index'
        for want_vib in (vib, False):
            for n in names:
                if n.startswith(f + '_') and (('vibrato' in n) == want_vib):
                    return n
        return names[0]
    if group.startswith('chord_'):
        letter = group[-1]
        for want in (letter + (quality or '') + '_chord', letter + '_chord'):
            if want in names:
                return want
        return names[0]
    return names[0]


def _vlq(d, i):
    v = 0
    while True:
        b = d[i]; i += 1; v = (v << 7) | (b & 0x7f)
        if b < 0x80:
            return v, i


def read_midi(path):
    """-> {TRACK NAME: [(start s, end s, note, velocity)]}"""
    d = open(path, 'rb').read()
    div, = struct.unpack('>H', d[12:14]); i = 14; tracks = []
    while i + 8 <= len(d):
        ln, = struct.unpack('>I', d[i + 4:i + 8]); tr = d[i + 8:i + 8 + ln]; i += 8 + ln
        j = 0; t = 0; run = 0; ev = []
        while j < len(tr):
            dt, j = _vlq(tr, j); t += dt; s = tr[j]
            if s == 0xff:
                ty = tr[j + 1]; l, j = _vlq(tr, j + 2); ev.append((t, 'meta', ty, tr[j:j + l])); j += l
            elif s in (0xf0, 0xf7):
                l, j = _vlq(tr, j + 1); j += l
            else:
                if s & 0x80:
                    run = s; j += 1
                hi = run & 0xf0
                if hi in (0xc0, 0xd0):
                    j += 1
                else:
                    a, b = tr[j], tr[j + 1]; j += 2
                    if hi == 0x90 and b > 0:
                        ev.append((t, 'on', a, b))
                    elif hi in (0x80, 0x90):
                        ev.append((t, 'off', a, b))
        name = next((x[3].decode('latin1') for x in ev if x[1] == 'meta' and x[2] == 3), '')
        tracks.append((name, ev))
    tempos = sorted((t, struct.unpack('>I', b'\0' + x)[0]) for _, ev in tracks for (t, k, ty, x) in ev
                    if k == 'meta' and ty == 0x51)
    if not tempos or tempos[0][0] != 0:
        tempos.insert(0, (0, 500000))
    base = [0.0]
    for k in range(1, len(tempos)):
        base.append(base[-1] + (tempos[k][0] - tempos[k - 1][0]) * tempos[k - 1][1] / 1e6 / div)
    ticks = [t for t, _ in tempos]

    def sec(tick):
        k = bisect.bisect_right(ticks, tick) - 1
        return base[k] + (tick - tempos[k][0]) * tempos[k][1] / 1e6 / div
    out = {'__TEMPO__': [(sec(t), 60e6 / tp) for t, tp in tempos]}
    for name, ev in tracks:
        notes = []; opened = {}
        for t, k, a, b in ev:
            if k == 'on':
                opened.setdefault(a, []).append((t, b))
            elif k == 'off' and opened.get(a):
                t0, vel = opened[a].pop(0)
                notes.append((sec(t0), sec(t), a, vel))
        out.setdefault(name.strip().upper(), []).extend(sorted(notes))
    return out


def _counted_keys(body, o):
    """a symbol track read by its own key count. Tracks can start a little before the song (I Am the Walrus: frame -8);
    those keys are what is on at frame 0"""
    best = []
    for start in range(o + 4, min(o + 64, len(body) - 8)):
        n, = struct.unpack('>I', body[start - 4:start])
        if not 1 <= n <= 5000:
            continue
        q, ks = start, []
        while len(ks) < n and q + 8 <= len(body):
            k, = struct.unpack('>I', body[q:q + 4])
            v = body[q + 4:q + 4 + k] if k <= 64 else None
            if v is None or not all(32 <= c < 127 for c in v) or q + 8 + k > len(body):
                break
            fr, = struct.unpack('>f', body[q + 4 + k:q + 8 + k])
            if not -3000 < fr < 200000 or (ks and fr < ks[-1][1] - 0.01):
                break
            ks.append((v.decode(), fr)); q += 8 + k
        if len(ks) == n > len(best) and any(v for v, _ in ks):
            best = [(v, max(0.0, f)) for v, f in ks]
    return best


def director_props(body):
    """P9Director prop-anim keys -> {prop name: [(value, frame)]}"""
    out = {}
    for mm in re.finditer(rb'P9Director\x01\x00\x01', body):
        o = mm.end() + 8
        L, = struct.unpack('>I', body[o:o + 4]); name = body[o + 4:o + 4 + L].decode('latin1'); o += 4 + L
        keys = _counted_keys(body, o)
        for start in range(o, o + 64) if not keys else ():
            q = start; ks = []
            while q + 8 <= len(body):
                n, = struct.unpack('>I', body[q:q + 4])
                if n > 64:
                    break
                s = body[q + 4:q + 4 + n]
                if not all(32 <= c < 127 for c in s):
                    break
                fr, = struct.unpack('>f', body[q + 4 + n:q + 8 + n])
                if not (0 <= fr < 200000) or (ks and fr < ks[-1][1] - 0.01):
                    break
                ks.append((s.decode(), fr)); q += 8 + n
            if ks and (ks[0][0] or len(ks) > 1):
                keys = ks; break
        out.setdefault(name, keys)
    return out


def song_directions(body, member):
    P = director_props(body)
    res = {}
    for kind, prop in (('Body', 'body_' + member), ('Hist', 'hist_clip_' + member)):
        seq = []
        for s, fr in P.get(prop, []):
            if fr != 0 and fr <= 1e-3:      # at the very start: empty ones are leftovers, the rest counts (Lovely Rita: Paul at the piano)
                if not s:
                    continue
                fr = 0.0
            t = fr / 30.0
            if seq and seq[-1][1] == s:
                continue
            seq.append((t, s))
        while seq and seq[0][1] == '':
            seq.pop(0)
        res[kind] = seq
    return res


class Clip:
    def __init__(self, name, chunk, fps=SONG_FPS):
        sb, eb, bps = clip_header(chunk)
        self.name = name
        self.fps = fps
        self.secs, self.frames = sample_clip(chunk, fps)
        self.impact = max(0.0, -sb / (bps or 1))
        self.beat0, self.beat1, self.bps = sb, eb, (bps or 1.0)
        self.flags, self.blend_beats, self.nodes = clip_play(chunk)
        self.bones = set()
        for f in self.frames:
            self.bones.update(f)

    def at(self, t, loop=False):
        if loop and self.secs > 0:
            t = t % self.secs
        i = int(round(t * self.fps))
        return self.frames[max(0, min(len(self.frames) - 1, i))]


class Bank:
    """The clips and groups of one milo, including inline CharClipSets; clips are sampled when first used."""
    def __init__(self, path):
        self.path = path
        self.chunks = {}
        self.groups = {}
        self.cache = {}
        if not path or not os.path.exists(path):
            return
        body = milo_unpack(open(path, 'rb').read())
        ents, chunks = milo_entries(body)
        self._take(ents, chunks)
        marks = []
        i = body.find(b'\xad\xde\xad\xde')
        while i >= 0:
            marks.append(i); i = body.find(b'\xad\xde\xad\xde', i + 4)
        for k, (ty, name) in enumerate(ents):
            if ty != 'CharClipSet' or k + 1 >= len(marks):
                continue
            try:
                ie, _ = milo_entries(body[marks[k] + 4:marks[k + 1]])
            except Exception:
                continue
            if not ie or k + 1 + len(ie) >= len(marks):
                continue
            ich = [body[marks[k + 1 + j] + 4:marks[k + 2 + j]] for j in range(len(ie))]
            self._take(ie, ich)

    def _take(self, ents, chunks):
        for (ty, name), ch in zip(ents, chunks):
            if ty == 'CharClipGroup':
                try:
                    self.groups.setdefault(name, group_clips(ch))
                except Exception:
                    pass
            elif ty == 'CharClipSamples' and ch:
                self.chunks.setdefault(name, ch)

    def names(self):
        return list(self.chunks)

    def get(self, name):
        if name not in self.chunks:
            return None
        if name not in self.cache:
            try:
                self.cache[name] = Clip(name, self.chunks[name])
            except Exception as e:
                print("[TBRB song] can't read clip", name, e)
                self.cache[name] = None
        return self.cache[name]

    def group(self, name):
        return [c for c in self.groups.get(name, []) if c in self.chunks]


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def blend(base, top, w, bones=None):
    """base <- top on the given bones, weight w"""
    if w <= 0:
        return base
    out = dict(base)
    for b, c in top.items():
        if bones is not None and b not in bones:
            continue
        if b in base and w < 1:
            out[b] = lerp_channels({b: base[b]}, {b: c}, w)[b]
        else:
            out[b] = c
    return out


# ---------------------------------------------------------------- body plan
KEYS_SONG = ''      # the song being planned (for its own keys clip: hellogoodbye, weeps)
MOOD_TOKENS = {'play': 'play_norm', 'play_mellow': 'play_mel', 'play_energetic': 'play_int',
               'idle': 'idle', 'idle_realtime': 'idle', 'idle_mellow': 'idle_mel', 'hold': 'playhold'}


def body_candidates(names, kind, mood, sing, era):
    era_tag = '_e_' if era == 'early' else '_d_'
    if kind == 'drum':
        if mood.startswith('idle'):
            c = [n for n in names if n.startswith('r_idle') or n.startswith('idle_c')]
        else:
            c = [n for n in names if n.startswith('idle_play')]
    elif kind.startswith('keys'):
        # keys_<tempo> sets: <m>_sit_* / <m>_stand_* clips; seated at a grand / upright / organ, standing at the Vox.
        # The rhythm in the clip name goes with the director's mood: mellow -> long notes, play -> quarters,
        # energetic -> eighths / quarters-and-s. A song's own clip (p_sit_hellogoodbye, p_sit_weeps) plays instead.
        pose = '_stand_' if kind == 'keys_stand' else '_sit_'
        mine = [n for n in names if pose in n] or [n for n in names if '_sit_' in n or '_stand_' in n] or list(names)
        song_ = (KEYS_SONG or '').lower()
        own = [n for n in mine if song_ and n.split(pose, 1)[-1] not in ('idle',) and
               len(n.split(pose, 1)[-1]) > 4 and n.split(pose, 1)[-1] in song_ and
               not any(x in n for x in ('lh_', 'rh_', 'idle'))]
        if mood.startswith('idle'):
            c = [n for n in mine if n.endswith(pose + 'idle')] or [n for n in mine if 'idle' in n]
        elif own:
            c = own
        else:
            if mood == 'play_mellow':
                want = ('whole', 'half', 'hold')
            elif mood == 'play_energetic':
                want = ('eighth', 'qtrands')
            else:
                want = ('_qtr_', 'qtr_lh', 'qtr_rh', '1and3')
            pats = [n for n in mine if ('lh_' in n or 'rh_' in n)]
            c = [n for n in pats if any(w in n for w in want)] or pats
    elif kind == 'seated':
        c = [n for n in names if ('idle' in n) == mood.startswith('idle')] or list(names)
    elif kind == 'sitar':
        if mood.startswith('idle'):
            c = [n for n in names if 'idle' in n]
        else:
            c = [n for n in names if ('singplay' in n) == bool(sing) and 'play' in n] or \
                [n for n in names if 'play' in n]
    else:
        tok = MOOD_TOKENS.get(mood, 'play_norm')
        bad = ('seated', 'stand_', 'sing_to_mic', 'wave', 'step_')
        pool = [n for n in names if not any(x in n for x in bad)]
        if sing:
            stok = 'singidle' if tok.startswith('idle') else 'sing' + tok
            c = [n for n in pool if stok in n]
        else:
            c = []
        if not c:
            if tok.startswith('idle'):
                c = [n for n in pool if tok in n and 'sing' not in n]
            else:
                c = [n for n in pool if tok in n and 'singplay' not in n]
        if not c:
            c = [n for n in pool if 'play_norm' in n and 'singplay' not in n]
    if not c:
        c = [n for n in names if n != 'still'] or list(names)
    pref = [n for n in c if era_tag in n]
    return sorted(pref or c)


def clip_motion(c):
    """how much a clip moves the upper body (degrees, summed over arm / spine / head bones)"""
    fr = c.frames
    if len(fr) < 2:
        return 0.0
    tot = 0.0
    for bn in fr[0]:
        if 'quat' not in fr[0][bn] or not any(k in bn for k in ('upperArm', 'foreArm', 'hand', 'clav', 'spine', 'neck', 'head')):
            continue
        q0 = fr[0][bn]['quat']
        tot += max(q0.rotation_difference(f[bn]['quat']).angle for f in fr[::3] if bn in f)
    return math.degrees(tot)


class Beats:
    """the song's beat at any second, from its tempo map, and back"""
    def __init__(self, tempo):
        self.t = []; self.b = []; self.r = []; b = 0.0
        for i, (s, q) in enumerate(tempo or [(0.0, 120.0)]):
            if i:
                b += (s - self.t[-1]) * self.r[-1]
            self.t.append(s); self.b.append(b); self.r.append(q / 60.0)

    def at(self, s):
        k = max(0, bisect.bisect_right(self.t, s) - 1)
        return self.b[k] + (s - self.t[k]) * self.r[k]

    def when(self, b):
        k = max(0, bisect.bisect_right(self.b, b) - 1)
        return self.t[k] + (b - self.b[k]) / self.r[k]


class BeatClip:
    """a clip the way the game plays it: one of its beats per beat of the song, landing on the beat (Paul dips once a beat in Lovely
    Rita, 1.45 times a second; the same clip at the speed it was recorded: 2.35). Clips marked real-time, the idles and the song's own
    mocap, keep their speed. start: when it goes on, beat: where in the clip it comes in (None = from its beginning)"""
    def __init__(self, clip, beats, start, beat=None):
        self.clip = clip; self.beats = beats; self.start = start
        self.name = clip.name; self.bones = clip.bones; self.frames = clip.frames; self.fps = clip.fps
        self.nodes = clip.nodes; self.real = bool(clip.flags & REAL_TIME); self.fade = None
        song = beats.at(start); lo = clip.beat0
        b = lo if beat is None else min(max(beat, lo), clip.beat1)
        if not self.real:
            step = max(1, (clip.flags >> 12) & 15)      # on every beat, every other one or every fourth
            # the song moment it starts on is the same spot within the beat as the clip's
            b = lo + (song - lo) % step if beat is None else b + ((song - b + .5) % 1.0 - .5)
            if b < lo:
                b += 1.0
        self.beat = b; self._song = song
        self.secs = self.when(clip.beat1)

    def when(self, beat):
        """seconds after its start that it gets to this beat of its own"""
        if self.real:
            return (beat - self.beat) / self.clip.bps
        return self.beats.when(self._song + beat - self.beat) - self.start

    def at(self, t, loop=False):
        b = self.beat + (t * self.clip.bps if self.real else self.beats.at(self.start + t) - self._song)
        f = max(0.0, min(len(self.frames) - 1, (b - self.clip.beat0) / self.clip.bps * self.fps)); i = int(f); f -= i
        if self.real or f < .02 or i + 1 >= len(self.frames):
            return self.frames[min(len(self.frames) - 1, int(round(i + f)))]
        return blend(self.frames[i], self.frames[i + 1], f)     # slower than it was recorded: in between, or it stutters

    def handover(self, nxt):
        """-> (seconds after its start, beat of the next clip, seconds to blend): where the game goes over to that clip, near the end"""
        c = self.clip
        for here, there in reversed(self.nodes.get(nxt.name, [])):
            if here > self.beat + .5 and here <= c.beat1:
                t = self.when(here)
                return t, there, max(.2, min(self.when(min(here + c.blend_beats, c.beat1)) - t, 1.2))
        return max(self.secs, 0.5), None, None


SHORT_IDLE = 12.0   # seconds: an idle stretch between two playing parts shorter than this is a short rest in the song


class BodyTrack:
    XF = 0.4

    def __init__(self, bank, kind, era, seq, end, tempo=None):
        self.place = []  # (start, Clip)
        beats = Beats(tempo)
        names = bank.names()
        if kind == 'seated':
            names = [n for n in names if 'seated' in n]
        rot = {}
        motion = {}

        def pick(cands):
            key = tuple(cands)
            i = rot.get(key, 0); rot[key] = i + 1
            return bank.get(cands[i % len(cands)])

        def calm(cands):
            """the small idles (look around, shift a bit), not the big ones (fixing the kit, stretching) that only
            fit before / after the song"""
            for n in cands:
                if n not in motion:
                    c = bank.get(n)
                    motion[n] = clip_motion(c) if c else 1e9
            lo = min(motion[n] for n in cands)
            return [n for n in cands if motion[n] <= max(lo * 1.5, lo + 30)]
        mood = 'idle'; sing = False
        events = [(0.0, 'idle')] + [(t, s) for t, s in seq if s]
        events.sort(key=lambda x: x[0])
        plays = [t for t, s in events if s in MOOD_TOKENS and not s.startswith('idle')]
        for k, (t, s) in enumerate(events):
            t_end = events[k + 1][0] if k + 1 < len(events) else end
            short_rest = False
            if s.startswith('idle') and plays and plays[0] < t:
                nxt = [p for p in plays if p > t]
                short_rest = bool(nxt) and nxt[0] - t < SHORT_IDLE
            if s == 'lean_in':
                sing = True
            elif s == 'lean_out':
                sing = False
            elif s in ('step_out', 'step_in'):
                step = [n for n in names if ('step_back' if s == 'step_out' else 'step_fwd') in n]
                if step:
                    c = bank.get(step[0])
                    if c:
                        self.place.append((t, c)); t += c.secs
            elif s in MOOD_TOKENS:
                mood = s
            cands = body_candidates(names, kind, mood, sing, era)
            if short_rest and mood.startswith('idle') and len(cands) > 1:
                cands = calm(cands)
            play_through(self.place, lambda: pick(cands), beats, t, t_end)
        self.starts = [p[0] for p in self.place]

    def at(self, t):
        if not self.place:
            return {}
        return self._pose(max(0, bisect.bisect_right(self.starts, t) - 1), t)

    def _pose(self, k, t, deep=0):
        s, c = self.place[k]
        pose = c.at(t - s)
        xf = getattr(c, 'fade', None) or self.XF
        if k > 0 and t - s < xf:    # from wherever he was, also halfway into the one before: two quick changes made him jump
            old = self._pose(k - 1, t, deep + 1) if deep < 4 else self.place[k - 1][1].at(t - self.place[k - 1][0])
            pose = blend(old, pose, smooth((t - s) / xf))
        return pose


def play_through(place, pick, beats, t, t_end):
    """fill t..t_end with the clips pick() hands out, each going over to the next where the game does"""
    cur = None
    while t < t_end:
        c = pick()
        if c is None:
            break
        beat = fade = None
        if cur is not None:
            dt, beat, fade = cur.handover(c)
            t = cur.start + dt
            if t >= t_end:
                break
        cur = BeatClip(c, beats, t, beat); cur.fade = fade or max(.3, min(cur.when(cur.beat + c.blend_beats), 1.2))
        place.append((t, cur))


class NamedBody:
    """the song picks moves by name (hist_clip_paul: song_dlc_singplay_norm_03, keys_stand_lh_rest_rh_qtr). Most DLC songs, and parts of
    songs on the disc like Come Together's piano, have no clips of their own: the names are groups in his normal sets, and the group
    plays on until the next name. The rest of the time his body follows the director's moods"""
    XF = BodyTrack.XF

    def __init__(self, body, spans, beats):
        self.body = body; self.trk = BodyTrack.__new__(BodyTrack); self.trk.place = []; self.spans = []
        for a, b, clips in spans:
            turn = itertools.cycle(clips); n = len(self.trk.place)
            play_through(self.trk.place, lambda: next(turn), beats, a, b)
            if len(self.trk.place) > n:
                self.spans.append((a, b, self.trk.place[n][1].fade))
        self.trk.starts = [p[0] for p in self.trk.place]
        inside = lambda t: any(a <= t < b for a, b, _ in self.spans)
        self.place = sorted([p for p in body.place if not inside(p[0])] + self.trk.place, key=lambda p: p[0])

    def at(self, t):
        w = 0.0
        for a, b, xf in self.spans:
            if a <= t < b + self.XF:
                w = max(w, 1.0 if t < b and (t >= a + xf or any(abs(q - a) < 1e-3 for _, q, _ in self.spans)) else
                        smooth((t - a) / xf) if t < b else 1.0 - smooth((t - b) / self.XF))
        if w <= 0:
            return self.body.at(t)
        if w >= 1:
            return self.trk.at(t)
        return blend(self.body.at(t), self.trk.at(t), w)


class WalkClip:
    """a walk that outlasts its clip: it goes on from where the last round left him (his root motion adds up), so he
    keeps going instead of popping back. The next round starts at the moment of the clip where his legs are doing what
    they do at its end, and the two fade over the last steps of the round - no skipped or sliding step"""
    JOIN = 0.25
    LEGS = ('thigh', 'knee', 'ankle', 'pelvis')

    def __init__(self, clip, off=0.0):
        self.clip = clip; self.off = off; self.name = clip.name; self.fps = clip.fps
        self.bones = clip.bones; self.secs = 1e6; self.impact = getattr(clip, 'impact', 0.0)
        self._back = None

    def _gap(self, a, b):
        d = 0.0
        for n in a:
            if n in b and any(k in n for k in self.LEGS):
                p, q = a[n], b[n]
                if 'quat' in p and 'quat' in q:
                    d += 1.0 - min(1.0, abs(sum(x * y for x, y in zip(p['quat'], q['quat']))))
                if 'rotz' in p and 'rotz' in q:
                    d += 1.0 - math.cos((p['rotz'] - q['rotz']) / 2.0)
                if 'pos' in p and 'pos' in q:
                    d += 0.002 * sum((x - y) ** 2 for x, y in zip(p['pos'], q['pos']))
        return d

    def back(self):
        """the time in the clip the next round starts from"""
        if self._back is None:
            S, J = self.clip.secs, self.JOIN
            ends = [self.clip.at(S - x) for x in (0.0, J / 2, J)]
            t, best = J, None
            while t < S * 0.6:
                g = sum(self._gap(e, self.clip.at(t - x)) for e, x in zip(ends, (0.0, J / 2, J)))
                if best is None or g < best[0]:
                    best = (g, t)
                t += 1.0 / 30.0
            self._back = best[1] if best else 0.0
        return self._back

    def _root(self, a, b, base):
        """base (x, y, yaw) moved the way the clip's root goes from pose a to pose b"""
        pa, pb = a.get('pos'), b.get('pos')
        t = base[2] - a.get('rotz', 0.0)
        dx, dy = (pb[0] - pa[0], pb[1] - pa[1]) if pa and pb else (0.0, 0.0)
        return (base[0] + dx * math.cos(t) - dy * math.sin(t), base[1] + dx * math.sin(t) + dy * math.cos(t),
                base[2] + b.get('rotz', 0.0) - a.get('rotz', 0.0))

    def at(self, t, loop=False):
        S, J = self.clip.secs, self.JOIN; t = max(0.0, t) + self.off
        if S <= 4 * J:
            return self.clip.at(min(t, S))
        if t <= S - J:
            return self.clip.at(t)
        u0 = self.back(); n = 0; u = t
        if t > S:
            n = int((t - S) // (S - u0)) + 1; u = t - n * (S - u0)
        pose = self.clip.at(u)
        out = dict(blend(pose, self.clip.at(u - S + u0), smooth((u - S + J) / J)) if u > S - J else pose)
        F = pose.get('bone_facing') or {}
        if 'pos' in F:
            f = dict(F)
            if n:
                F0 = self.clip.at(u0)['bone_facing']; F1 = self.clip.at(S)['bone_facing']
                at_ = (F1['pos'][0], F1['pos'][1], F1.get('rotz', 0.0))
                for _ in range(n - 1):
                    at_ = self._root(F0, F1, at_)
                x, y, z = self._root(F0, F, at_)
                f['pos'] = (x, y) + tuple(F['pos'][2:]); f['rotz'] = z
            out['bone_facing'] = f
        return out


class OffsetClip:
    """a clip played from `off` seconds in (venue mocap picked up mid-way by a camera shot)"""
    def __init__(self, c, off):
        self.c = c; self.off = off
        self.name = c.name; self.bones = c.bones
        self.secs = max(0.0, c.secs - off)
        self.frames = c.frames

    def at(self, t):
        return self.c.at(min(self.c.secs, t + self.off))


_SCENE_CACHE = {}
SHOT_MERGE_GAP = 2.5     # seconds: the same scene mocap cut by a short camera cut-away plays on through it
MEMBERS = ('john', 'paul', 'george', 'ringo')


def _scene_bodies(world_dir, triggers):
    """unpacked venue scene milos named by the song's scenetriggers (abbeyroad01default -> .../abbeyroad01.milo_xbox)"""
    bases = []
    for n in triggers:
        n = (n or '').lower()
        mm = re.match(r'([a-z_]+?\d+)', n)
        for cand in ((mm.group(1),) if mm else ()) + (n.split('_')[0], n):
            if cand and cand not in bases:
                bases.append(cand)
    out = []
    if not os.path.isdir(world_dir):
        return out
    want = {b + '.milo_xbox' for b in bases}
    for dp, dn, fn in os.walk(world_dir):
        for f in fn:
            if f in want:
                pth = os.path.join(dp, f)
                if pth not in _SCENE_CACHE:
                    try:
                        _SCENE_CACHE[pth] = milo_unpack(open(pth, 'rb').read())
                    except Exception:
                        _SCENE_CACHE[pth] = b''
                out.append(_SCENE_CACHE[pth])
    return out


def parse_scene_shot(bodies, shot):
    """a venue camera shot's character staging: {member: (yaw radians, (x, y, z), clip group, start seconds)}"""
    key = struct.pack('>I', len(shot)) + shot.encode()
    for body in bodies:
        i = body.find(key)
        while i >= 0:
            win = body[i + len(key):i + len(key) + 1200]
            ent = {}
            for mem in MEMBERS:
                mp = struct.pack('>I', len(mem)) + mem.encode() + b'\x01'
                j = win.find(mp)
                if j < 0:
                    continue
                q = j + len(mp)
                try:
                    fl = struct.unpack('>12f', win[q:q + 48]); q += 48
                    n, = struct.unpack('>I', win[q:q + 4]); q += 4
                    if not (0 < n < 64):
                        continue
                    grp = win[q:q + n].decode('ascii'); q += n + 1
                    off, = struct.unpack('>f', win[q + 5:q + 9])      # frame the shot picks the clip up at
                except Exception:
                    continue
                yaw = math.atan2(fl[1], fl[0])
                ent[mem] = (yaw, fl[9:12], grp, max(0.0, off) / 30.0 if 0 <= off < 100000 else 0.0)
            if ent:
                return ent
            i = body.find(key, i + 1)
    return {}


def venue_shots(root, venue, P, end):
    """-> [(start, end, {member: staging})] for the song's camera shots that stage the band with scene mocap
    (Birthday's dc_trio_jam: John, Paul and George come together and jam). Shots of the same clip group with only
    a short cut-away between them are merged so the jam plays through."""
    shots = []
    # (on whole frames, like the camera cuts: a cut at 1649.02 showed the old pose for one frame)
    seq = [(round(fr) / 30.0, nm) for nm, fr in P.get('shot', []) if nm]
    seq.sort()
    if not seq or not venue:
        return []
    bodies = _scene_bodies(os.path.join(root, 'world', venue), [n for n, _ in P.get('scenetrigger', [])])
    if not bodies:
        return []
    cache = {}
    for k, (t, nm) in enumerate(seq):
        if t >= end:
            break
        if nm not in cache:
            cache[nm] = parse_scene_shot(bodies, nm)
        ent = {m_: v for m_, v in cache[nm].items() if v[2]}
        if not ent:
            continue
        t1 = seq[k + 1][0] if k + 1 < len(seq) else end
        shots.append((t, min(t1, end), ent))
    return shots


ARM_PARTS = ('clavicle', 'upperArm', 'foreArm', 'hand', 'Twist', 'thumb', 'index', 'middle', 'ring', 'pinky',
             'tip', 'stick')


def is_arm_bone(b):
    return ('bone_L-' in b or 'bone_R-' in b) and any(k in b for k in ARM_PARTS)


class HistTrack:
    XF = 0.3

    def __init__(self, bank, seq, member, beats=None):
        self.member = member
        self.held = None        # guitarists: t -> 0..1 how much a guitar is in his hands (the playing keeps his arms)
        self.no_inst = []       # staged clips where he has put the instrument down (the mocap gets his arms)
        self.spans = []  # (start, end, Clip, arms)
        for k, (t, g) in enumerate(seq):
            if not g:
                continue
            names = bank.group(g) or ([g] if g in bank.chunks else [])
            if not names:
                continue
            c = bank.get(names[0])
            if not c:
                continue
            if beats and not c.flags & REAL_TIME:
                c = BeatClip(c, beats, t)
            nxt = seq[k + 1][0] if k + 1 < len(seq) else t + c.secs
            # a song mocap that keys the arms takes them over: no strum / pick, chord fingers or hand IK under it
            arms = ('sync' in c.name or (member == 'paul' and 'intro' in c.name)
                    or any('upperArm' in b or 'foreArm' in b for b in c.bones))
            if member == 'ringo':
                arms = True     # Ringo's song mocap runs everything: sticks, feet, body
            self.spans.append((t, min(nxt, t + c.secs), c, arms))

    def arms_weight(self, t):
        """0..1: how much a song mocap owns the arms at time t (never while a guitarist has his guitar)"""
        w = 0.0
        for s, e, c, arms in self.spans:
            if arms and isinstance(c, (WalkClip, OffsetClip)):
                w = max(w, 1.0 if s - 1e-4 <= t < e - 1e-4 else 0.0)
            elif arms and s - self.XF < t < e + self.XF:
                w = max(w, smooth((t - (s - self.XF)) / self.XF) if t < s else (1 - smooth((t - e) / self.XF) if t > e else 1.0))
        if w > 0 and self.held is not None:
            w *= 1.0 - self.held(t)
        return w

    def at(self, t):
        best = None
        for s, e, c, arms in self.spans:
            if isinstance(c, (WalkClip, OffsetClip)):       # staged by a camera shot: on and off with the cut
                if s - 1e-4 <= t < e - 1e-4 and (best is None or best[0] < 1.0 or s > best[1]):
                    best = (1.0, s, c, arms)
                continue
            if s - self.XF < t < e + self.XF:
                w = smooth((t - (s - self.XF)) / self.XF) if t < s else (1 - smooth((t - e) / self.XF) if t > e else 1.0)
                if best is None or w > best[0] or (w == best[0] and s > best[1]):
                    best = (w, s, c, arms)
        if best is None:
            return None, 0.0, False
        w, s, c, arms = best
        if any(s2 < s <= e2 + 1e-3 for s2, e2, _, _ in self.spans if s2 != s) and t >= s:
            w = 1.0                       # a shot right after another: straight cut, no dip
        return c.at(min(max(t - s, 0), c.secs)), w, arms


class HitTrack:
    """One limb playing clips that each land their impact on a note time."""
    def __init__(self, hits, bones=None, fade=0.3, xf=0.12, xf_share=0.5, hold=False):
        self.hold = hold   # like NLA "Hold Forward": keep the last frame until the next clip, and the first clip's
        #                    last frame before the first note
        self.hits = sorted(hits, key=lambda h: h[0])  # (time, Clip)
        self.times = [h[0] for h in self.hits]
        self.bones = bones
        self.fade = fade
        self.xf = xf
        self.xf_share = xf_share

    def at(self, t):
        k = bisect.bisect_right(self.times, t) - 1
        pa = None; wa = 0.0
        if k >= 0:
            h, c = self.hits[k]
            la = c.impact + (t - h)
            pa = c.at(min(la, c.secs))
            tail = la - c.secs
            wa = 1.0 if (tail <= 0 or self.hold) else 1 - smooth(tail / self.fade)
        elif self.hold and self.hits:
            c0 = self.hits[0][1]
            pa = c0.at(c0.secs); wa = 1.0
        if k + 1 < len(self.hits):
            h2, c2 = self.hits[k + 1]
            lb = c2.impact - (h2 - t)
            if lb >= 0:
                s = h2 - c2.impact
                if k >= 0:
                    s = max(s, self.hits[k][0])
                win = max(h2 - s, 1e-4)
                xf = min(self.xf if wa > 0 else max(self.xf, 0.25), win * self.xf_share)
                w = smooth((t - s) / xf) if xf > 1e-4 else 1.0
                pb = c2.at(lb)
                if pa is None or wa <= 0:
                    return pb, w
                return blend(pa, pb, w), wa * (1 - w) + w
        if pa is None:
            return {}, 0.0
        return pa, wa


class StickTrack:
    """A drumstick hand, the way the game moves it (checked against in-game footage of I Feel Fine):
      - after a stroke the hand stays where that stroke left it (holds the clip's last frame) until the next one,
        instead of drifting back to the body clip;
      - going to a different drum it travels there smoothly before the stroke starts (MOVE seconds ahead), so it
        arrives in time instead of snapping;
      - repeated hits on the same drum hand straight over from stroke to stroke;
      - only in a real break (REST seconds without a hit) does the hand let go to the body clip, coming back in
        ahead of the next stroke."""
    MOVE = 0.3
    REST = 1.6
    def __init__(self, hits):
        self.hits = sorted(hits, key=lambda h: h[0])   # (time, Clip, piece)
        self.times = [h[0] for h in self.hits]

    def at(self, t):
        k = bisect.bisect_right(self.times, t) - 1
        pa = None; wa = 0.0
        if k >= 0:
            h, c, _ = self.hits[k]
            la = c.impact + (t - h)
            pa = c.at(min(la, c.secs)); wa = 1.0
            gap = (self.hits[k + 1][0] - h) if k + 1 < len(self.hits) else 1e9
            if gap > self.REST:   # a break: let go a little after the stroke is done
                rel = h + (c.secs - c.impact) + 0.3
                wa = 1.0 - smooth((t - rel) / 0.5)
        if k + 1 < len(self.hits):
            h2, c2, p2 = self.hits[k + 1]
            s_clip = h2 - c2.impact
            moving = k < 0 or wa < 1.0 or p2 != self.hits[k][2]
            if moving:
                t0 = s_clip - self.MOVE
                if k >= 0:
                    t0 = max(t0, self.hits[k][0] + 0.03)
                dur = max(s_clip - t0, 0.0) + min(0.1, c2.impact * 0.5)
            else:
                t0 = max(s_clip, self.hits[k][0])
                dur = min(0.12, (h2 - t0) * 0.5)
            if t >= t0:
                pb = c2.at(max(0.0, c2.impact - (h2 - t)))
                w = smooth((t - t0) / max(dur, 1e-3))
                if pa is None or wa <= 0:
                    return pb, w
                return blend(pa, pb, w), wa * (1 - w) + w
        if pa is None:
            return {}, 0.0
        return pa, wa


def _stick_pieces(self, t):
    """{piece: weight} of the stroke(s) a StickTrack is playing at t (same timing as StickTrack.at)"""
    k = bisect.bisect_right(self.times, t) - 1
    pa = self.hits[k][2] if k >= 0 else None
    if k + 1 < len(self.hits):
        h2, c2, p2 = self.hits[k + 1]
        s_clip = h2 - c2.impact
        moving = k < 0 or p2 != self.hits[k][2] or (self.hits[k + 1][0] - self.hits[k][0]) > self.REST
        if moving:
            t0 = s_clip - self.MOVE
            if k >= 0:
                t0 = max(t0, self.hits[k][0] + 0.03)
            dur = max(s_clip - t0, 0.0) + min(0.1, c2.impact * 0.5)
        else:
            t0 = max(s_clip, self.hits[k][0])
            dur = min(0.12, (h2 - t0) * 0.5)
        if t >= t0:
            w = smooth((t - t0) / max(dur, 1e-3))
            if pa is None or pa == p2:
                return {p2: 1.0}
            return {pa: 1.0 - w, p2: w}
    return {pa: 1.0} if pa else {}


StickTrack.pieces_at = _stick_pieces


class PedalTrack:
    """a foot that always rests on its pedal in one pose (base) and switches to another (alt) during note spans"""
    def __init__(self, base, alt, spans, xf=2.0 / 30.0):
        self.base = base.frames[-1]
        self.alt = alt.frames[-1]
        self.spans = sorted(spans)
        self.starts = [s for s, e in self.spans]
        self.xf = xf

    def at(self, t):
        k = bisect.bisect_right(self.starts, t + self.xf) - 1
        w = 0.0
        for i in (k - 1, k):
            if 0 <= i < len(self.spans):
                s, e = self.spans[i]
                if s - self.xf < t < e + self.xf:
                    w = max(w, smooth((t - (s - self.xf)) / self.xf) if t < s else (1 - smooth((t - e) / self.xf) if t > e else 1.0))
        if w <= 0:
            return self.base, 1.0
        return blend(self.base, self.alt, w), 1.0


def hihat_travel(down, up, travel):
    """push the closed hi-hat further: scale bone_hihat_pos's drop (open -> down) by `travel`"""
    if abs(travel - 1.0) < 1e-3:
        return down
    import copy
    d = copy.copy(down)
    d.frames = []
    for fd, fu in zip(down.frames, up.frames * len(down.frames)):
        f = dict(fd)
        if 'bone_hihat_pos' in fd and 'bone_hihat_pos' in fu and 'pos' in fd['bone_hihat_pos']:
            pd = fd['bone_hihat_pos']['pos']; pu = fu['bone_hihat_pos']['pos']
            c = dict(fd['bone_hihat_pos']); c['pos'] = pu + (pd - pu) * travel
            f['bone_hihat_pos'] = c
        d.frames.append(f)
    return d


class IdleHitTrack:
    """A HitTrack that rests in an idle clip between hits (the game's open_strum hover) instead of holding the last
    frame; the idle hands back to the body clip when no hit is near (a real break in the part)."""
    def __init__(self, hits, idle, near=1.5, fade=0.5):
        self.hits = hits
        self.idle = idle
        self.near = near
        self.fade = fade

    def at(self, t):
        p, w = self.hits.at(t)
        ts = self.hits.times
        k = bisect.bisect_right(ts, t)
        d = min([abs(t - ts[i]) for i in (k - 1, k) if 0 <= i < len(ts)] or [1e9])
        iw = 1.0 if d <= self.near else max(0.0, 1.0 - (d - self.near) / self.fade)
        if iw <= 0 or self.idle is None:
            return p, w
        ip = self.idle.at(t, loop=True)
        pose = blend(ip, p, w) if p and w > 0 else ip
        return pose, w + (1.0 - w) * iw



ADD_MOOD = {'play': 'norm', 'play_mellow': 'mel', 'play_energetic': 'int', 'hold': 'norm'}


def clip_bpm_of(name):
    """the tempo a clip was recorded at, from its name (play_norm_150_fast -> 150, idle_play_164 -> 164)"""
    for x in name.split('_'):
        if x.isdigit() and 60 <= int(x) <= 260:
            return float(x)
    return None


def tempo_rate(song_bpm, clip_bpm):
    """playback rate that puts a clip on the song's beat. Charts are often written at half or double time (I Feel
    Fine's MIDI says ~92 BPM for a ~184 BPM song), so the song tempo is doubled or halved to whichever is nearest."""
    if not song_bpm or not clip_bpm:
        return 1.0
    eff = min((song_bpm * m for m in (0.5, 1.0, 2.0)), key=lambda b: abs(b - clip_bpm))
    return eff / clip_bpm


def _bpm_at(tempo, t):
    k = 0
    for i, (s, b) in enumerate(tempo):
        if s <= t:
            k = i
    return tempo[k][1] if tempo else 120.0


class AddTrack:
    """Ringo's additive groove (char/ringo/body_add): (play - base) laid over his body, looped on the song's beat,
    chosen by mood (norm / mel / int, sing when leaning in) and the clip tempo closest to the song's."""
    XF = 0.6

    def __init__(self, bank, seq, tempo, end, strength=1.0):
        self.segs = []   # (start, end, play BeatClip, base frame)
        beats = Beats(tempo)
        self._rot = 0
        self.strength = strength
        names = bank.names()
        mood = 'idle'; sing = False
        events = [(0.0, 'idle')] + [(t, s) for t, s in seq if s]
        events.sort(key=lambda x: x[0])
        for k, (t, s) in enumerate(events):
            if s == 'lean_in':
                sing = True
            elif s == 'lean_out':
                sing = False
            elif s in MOOD_TOKENS or s.startswith('idle'):
                mood = s
            t_end = events[k + 1][0] if k + 1 < len(events) else end
            tok = ADD_MOOD.get(mood)
            if not tok or t_end <= t:
                continue
            pref = ['play_sing_%s_' % tok, 'play_sing_'] if sing else []
            pref += ['play_%s_' % tok, 'play_norm_']
            cands = []
            for p in pref:
                cands = [n for n in names if n.startswith(p) and clip_bpm_of(n)]
                if cands:
                    break
            if not cands:
                continue
            bpm = _bpm_at(tempo, t)
            # the clips recorded closest to the song's real tempo (half / double time sorted out), rotated so the
            # groove doesn't repeat one take for the whole song
            dist = {n: abs(math.log(tempo_rate(bpm, clip_bpm_of(n)))) for n in cands}
            best = min(dist.values())
            pool = sorted([n for n in cands if dist[n] <= best + 0.12], key=lambda n: dist[n])
            tt = t
            while tt < t_end - 0.05:
                n = pool[self._rot % len(pool)]; self._rot += 1
                play = bank.get(n)
                base = bank.get(n.replace('play_', 'base_', 1))
                if not play or not base or play.secs <= 0.1:
                    break
                play = BeatClip(play, beats, tt)
                self.segs.append((tt, min(t_end, tt + play.secs), play, base.frames[0]))
                tt += max(play.secs, 0.1)
        self.starts = [s[0] for s in self.segs]

    def _delta(self, seg, t):
        """the play clips are already offsets (zero pose on their first frame); base is only the reference pose"""
        s, e, play, base = seg
        p = play.at(t - s)
        d = {}
        for b, c in p.items():
            o = {k: v for k, v in c.items() if k in ('quat', 'pos', 'rotx', 'roty', 'rotz')}
            if o:
                d[b] = o
        return d

    def at(self, t):
        k = bisect.bisect_right(self.starts, t) - 1
        if k < 0:
            return {}, 0.0
        seg = self.segs[k]
        if t > seg[1] + self.XF:
            return {}, 0.0
        w = smooth((t - seg[0]) / self.XF)
        if t > seg[1]:
            w = min(w, 1 - smooth((t - seg[1]) / self.XF))
        d = self._delta(seg, t)
        if k > 0 and t - seg[0] < self.XF and self.segs[k - 1][1] + self.XF > seg[0]:
            prev = self._delta(self.segs[k - 1], t)
            ident = {b: {kk: (Quaternion() if kk == 'quat' else (Vector() if kk == 'pos' else 0.0)) for kk in c} for b, c in d.items()}
            d = lerp_channels(lerp_channels(prev, ident, 0.0) if prev else ident, d, w) if prev else d
            w = 1.0
        return d, w * self.strength


def add_into(pose, delta, w):
    if w <= 0 or not delta:
        return pose
    out = dict(pose)
    for b, d in delta.items():
        if b not in pose:
            continue
        c = dict(pose[b])
        if 'quat' in d and 'quat' in c:
            c['quat'] = c['quat'] @ Quaternion().slerp(d['quat'], w)
        if 'pos' in d and 'pos' in c:
            c['pos'] = c['pos'] + d['pos'] * w
        for ax in ('rotx', 'roty', 'rotz'):
            if ax in d and ax in c:
                c[ax] = c[ax] + d[ax] * w
        out[b] = c
    return out


class HoldTrack:
    """Sustained notes (chord shapes): hold the clip's pose while the note is down."""
    def __init__(self, notes, fade=0.17):
        self.notes = sorted(notes, key=lambda n: n[0])  # (start, end, Clip)
        self.starts = [n[0] for n in self.notes]
        self.fade = fade

    def pose(self, k, t):
        s, e, c = self.notes[k]
        return c.at(t - s, loop='vibrato' in c.name)

    def at(self, t):
        k = bisect.bisect_right(self.starts, t) - 1
        if k < 0:
            return {}, 0.0
        s, e, c = self.notes[k]
        p = self.pose(k, t)
        win = smooth((t - s) / self.fade)
        out = 1.0 if t <= e else 1 - smooth((t - e) / self.fade)
        if k > 0 and win < 1:
            ps, pe, pc = self.notes[k - 1]
            if pe + self.fade > s:
                return blend(self.pose(k - 1, min(t, pe)), p, win), out
        return p, win * out



def inst_kind(member, inst):
    """-> (kind, lefty): drum / sitar / keys / guitar"""
    if member == 'ringo' or inst.startswith('drum'):
        return 'drum', False
    if 'sitar' in inst:
        return 'sitar', False
    if 'piano' in inst or 'keys' in inst or 'organ' in inst or 'vox' in inst:
        return 'keys', False
    return 'guitar', ('bass_lh' in inst or 'guitar_lh' in inst or (member == 'paul' and not inst))


def inst_segments(body_seq, insts, end):
    """the director's inst0 / inst1 / inst2 keys -> [(start, end, instrument)]"""
    ev = [(t, int(s[4:])) for t, s in body_seq if s.startswith('inst') and s[4:].isdigit()]
    ev.sort()
    if not ev or ev[0][0] > 0.01:
        ev.insert(0, (0.0, 0))
    segs = []
    for k, (t, i) in enumerate(ev):
        t1 = ev[k + 1][0] if k + 1 < len(ev) else end
        inst = insts[i] if i < len(insts) else insts[0]
        if t1 <= t:
            continue
        if segs and segs[-1][2] == inst:
            segs[-1] = (segs[-1][0], t1, inst)
        else:
            segs.append((t, t1, inst))
    return segs or [(0.0, end, insts[0])]


def span_mask(spans, t, edge=0.4):
    m = 0.0
    for a, b in spans:
        if a - edge < t < b + edge:
            v = 1.0
            if t < a:
                v = smooth((t - (a - edge)) / edge)
            elif t > b:
                v = 1.0 - smooth((t - b) / edge)
            m = max(m, v)
    return m


class MaskTrack:
    """a layer that only plays during its instrument's sections"""
    def __init__(self, trk, spans):
        self.trk = trk
        self.spans = spans

    def at(self, t):
        m = span_mask(self.spans, t)
        if m <= 0:
            return {}, 0.0
        p, w = self.trk.at(t)
        return p, w * m


class SwitchBody:
    """body clips from the set of whichever instrument is in hand, blended at each switch"""
    XF = 0.6

    def __init__(self, segs):
        self.segs = segs   # (start, end, BodyTrack)
        self.starts = [s[0] for s in segs]
        self.place = [p for s in segs for p in s[2].place]

    def at(self, t):
        k = max(0, bisect.bisect_right(self.starts, t) - 1)
        s, e, trk = self.segs[k]
        pose = trk.at(t)
        if k > 0 and t - s < self.XF and self.segs[k - 1][2] is not trk:
            pose = blend(self.segs[k - 1][2].at(t), pose, smooth((t - s) / self.XF))
        return pose


class SeatSwitch:
    """his standing body clips, and the seated ones while the set's band layout has him on a chair or a couch"""
    def __init__(self, stand, sit, plan):
        self.stand = stand; self.sit = sit
        self.plan = plan            # [(second, seated)]
        self.times = [t for t, _ in plan]
        self.place = [p for p in stand.place if not self.seated(p[0])] + [p for p in sit.place if self.seated(p[0])]
        self.place.sort(key=lambda p: p[0])

    def seated(self, t):
        k = bisect.bisect_right(self.times, t + 1e-4) - 1
        return k >= 0 and self.plan[k][1]

    def at(self, t):
        return (self.sit if self.seated(t) else self.stand).at(t)


def seat_spots(root, song_dir, song, prefs, P, member):
    """[(second, seated, set, mic setup, set layout)]: the set's waypoint table says for every mic setup whether each Beatle stands or sits (the
    game's george_stand, john_stand ...); follows the song's set changes and mic setups"""
    venue = (prefs.get('Venue') or '').strip()
    cfgs = _song_configs(song_dir, song) or [(0.0, VENUE_DEFAULT_CONFIG)]
    names = [n for n in list(prefs.get('MiniVenues') or []) + list(prefs.get('Scenes') or []) if n]
    seq = []
    for f, n in sorted((f, n) for n, f in P.get('scenetrigger', []) if n):
        k = next((k for k in sorted(names, key=len, reverse=True) if n.lower().startswith(k.lower())), None)
        if k and (not seq or seq[-1][1] != k):
            seq.append((f, k))
    if names and (not seq or seq[0][0] > 1.0):
        seq.insert(0, (0.0, names[0]))
    lay = {}
    for k in {k for _, k in seq} or {venue}:
        path = find_set_milo(root, k) if seq else venue_file(root, venue)
        lay[k] = _set_layout(root, path) if path else None
    seq = seq or [(0.0, venue)]
    out = []
    for f in sorted({0.0} | {round(x[0]) for x in seq} | {round(x[0]) for x in cfgs}):
        k = [x[1] for x in seq if x[0] <= f + 1.5][-1:] or [seq[0][1]]
        c = [x[1] for x in cfgs if x[0] <= f + 1.5][-1:] or [cfgs[0][1]]
        L = lay.get(k[0])
        run = (L[0].get(member) or []) if L else []
        i = min(VENUE_CONFIGS.index(c[0]), len(run) - 1) if run else 0
        sit = bool(run and run[i] is not None and not run[i][1])
        out.append((round(f) / 30.0, sit, k[0], i, L[0] if L else {}))
    return out


def seat_plan(root, song_dir, song, prefs, P, member):
    """[(second, seated)]"""
    out = []
    for t, sit, _, _, _ in seat_spots(root, song_dir, song, prefs, P, member):
        if not out or out[-1][1] != sit:
            out.append((t, sit))
    return out


SEAT_NEAR = 32.0      # inches: a couch, chair or stool this close is his seat


def seat_chairs(context, root, song_dir, song, log):
    """some mic setups sit a guitarist where the set has nothing to sit on. He gets a copy of the studio's own chair,
    placed under him the way the game places John's in the sitar setup (a stand-in: not something the game's files show)"""
    scene = context.scene
    prefs = load_song_prefs(song_dir, song)
    sm = song_file(song_dir, song, song + '.milo_xbox')
    body = milo_unpack(open(sm, 'rb').read())
    P = director_props(body); end = scene.frame_end / 30.0
    for o in [o for o in scene.objects if o.get('tbrb_seat')]:
        bpy.data.objects.remove(o, do_unlink=True)
    n = 0
    for member, arm in _cam_members(scene).items():
        if member == 'ringo':
            continue
        insts = prefs.get(member.capitalize() + 'Instruments') or ['']
        segs = inst_segments(song_directions(body, member)['Body'], insts, end)
        rows, src, rel = [], None, None
        spots = seat_spots(root, song_dir, song, prefs, P, member)
        times = sorted({(t, i) for i, (t, _, _, _, _) in enumerate(spots)} | {(a, None) for a, _, _ in segs}, key=lambda x: x[0])
        for t, _ in times:
            _, sit, k, i, lay = [x for x in spots if x[0] <= t + 1e-4][-1]
            inst = ([x[2] for x in segs if x[0] <= t + 1e-4] or [insts[0]])[-1]
            need = sit and inst_kind(member, inst)[0] not in ('keys', 'sitar', 'drum')
            if need:
                me = lay[member][i][0].translation
                for nm, run in lay.items():
                    if re.search('chair|couch|stool|pillow', nm) and i < len(run) and run[i] is not None \
                            and (run[i][0].translation.xy - me.xy).length < SEAT_NEAR and run[i][0].translation.z > -100:
                        need = False
            if need and src is None:
                src = next((o for o in scene.objects if o.type == 'MESH' and o.get('tbrb_set') == k
                            and o.name.lower().startswith('chair0') and len(o.data.vertices)), None)
                j = VENUE_CONFIGS.index('kP9Sitar') if 'kP9Sitar' in VENUE_CONFIGS else -1
                a, b = lay.get('john') or [], lay.get('chair02.mesh') or []
                rel = a[j][0].inverted() @ b[j][0] if 0 <= j < min(len(a), len(b)) and a[j] and b[j] else Matrix()
            rows.append((1 + int(round(t * 30)), not (need and src is not None)))
        if src is None:
            continue
        o = src.copy(); o.animation_data_clear(); o.name = '%s chair' % member.capitalize()
        o['tbrb_seat'] = 1
        if 'tbrb_set' in o:
            del o['tbrb_set']
        arm.users_collection[0].objects.link(o)
        o.parent = arm; o.matrix_parent_inverse = Matrix(); o.matrix_basis = rel
        keep = [r for q, r in enumerate(rows) if not q or rows[q - 1][1] != r[1]]
        _lk_key_hide(o, keep); n += 1
        log("  sitting: %s had no seat in this mic setup, so he gets a studio chair" % member)
    return n


def song_file(song_dir, song, *rel):
    """a file of a song's extracted data, wherever the extraction put it: on-disc songs have it in <song>/gen/...,
    some DLC songs one level deeper in gen/<song>/... or <song>/gen/..."""
    for base in (('gen',), ('gen', song), (song, 'gen'), (song,), ()):
        p = os.path.join(song_dir, *(base + rel))
        if os.path.exists(p):
            return p
    return os.path.join(song_dir, 'gen', *rel)


_SONG_MILO = {}


def song_milo_body(song_dir, song):
    """the song's own .milo_xbox, unpacked (the last one is kept: every Beatle asks for it)"""
    p = song_file(song_dir, song, song + '.milo_xbox')
    if not os.path.exists(p):
        # a .mid named differently from its folder / milo
        for q in (song_file(song_dir, song, os.path.basename(song_dir) + '.milo_xbox'),):
            if os.path.exists(q):
                p = q
    key = (p, os.path.getmtime(p))
    if key not in _SONG_MILO:
        body = milo_unpack(open(p, 'rb').read())
        _SONG_MILO.clear(); _SONG_MILO[key] = body
    return _SONG_MILO[key]


def parse_song_pref(body):
    """the song milo's P9SongPref object: the same facts song.json holds (venue, sets, outfits, instruments, tempo...)"""
    for mk in re.finditer(re.escape(b'\x00\x00\x00\x14\x00\x00\x00\x02' + bytes(9)), body):
        o = mk.end()

        def u32():
            nonlocal o
            v, = struct.unpack_from('>I', body, o); o += 4
            return v

        def text():
            nonlocal o
            n = u32()
            if n > 128 or not all(32 <= c < 127 for c in body[o:o + n]):
                raise ValueError
            v = body[o:o + n].decode(); o += n
            return v

        def texts():
            n = u32()
            if n > 64:
                raise ValueError
            return [text() for _ in range(n)]
        try:
            d = {'Venue': text(), 'MiniVenues': texts(), 'Scenes': texts()}
            text()
            d['DreamscapeOutfit'] = text(); d['StudioOutfit'] = text()
            for w in ('George', 'John', 'Paul', 'Ringo'):
                d[w + 'Instruments'] = texts()
            for w in ('Tempo', 'SongClips', 'DreamscapeFont', 'GeorgeAmp', 'JohnAmp', 'PaulAmp', 'Mixer'):
                d[w] = text()
            cam = {1: 'kP9DreamSlow', 2: 'kP9DreamFast', 4: 'kP9DreamPsych'}.get(u32() >> 16)
            d['DreamscapeCamera'] = cam or 'None'
            d['LyricPart'] = text()
        except (ValueError, struct.error):
            continue
        if d['Venue'] and body[o:o + 4] == b'\xad\xde\xad\xde':
            return d
    return {}


def load_song_prefs(song_dir, song):
    """song.json when the song was unpacked with p9songtool, else straight from the song's milo"""
    try:
        p = json.load(open(song_file(song_dir, song, 'song.json'))).get('Preferences', {})
        if p:
            return p
    except Exception:
        pass
    try:
        return parse_song_pref(song_milo_body(song_dir, song))
    except Exception:
        return {}


def song_lipsync(song_dir, song, member):
    """<member>.lipsync's bytes: the unpacked file, else the same object out of the song's milo. None when neither"""
    want = member + '.lipsync'
    path = song_file(song_dir, song, 'lipsync', want)
    if os.path.exists(path):
        return open(path, 'rb').read()
    try:
        body = song_milo_body(song_dir, song)
    except Exception:
        return None
    for t, n, c in milo_tree_entries(body):
        if t == 'CharLipSync' and n == want:
            return c
    return None


def find_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isdir(os.path.join(d, 'char')):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            return None
        d = nd


def guess_member(arm):
    n = (arm.name + ' ' + arm.data.name).lower()
    for m in ('john', 'paul', 'george', 'ringo'):
        if m in n:
            return m
    return None


def plan_song(mid_path, member, opts, log):
    """-> (end seconds, frame function t -> {bone: channels})"""
    root = find_root(mid_path)
    if not root:
        raise RuntimeError("Can't find the 'char' folder above " + mid_path)
    song_dir = os.path.dirname(os.path.abspath(mid_path))
    song = os.path.splitext(os.path.basename(mid_path))[0]
    prefs = load_song_prefs(song_dir, song)
    if not prefs:
        log("no song info for %s: neither song.json nor a readable %s.milo_xbox in its gen folder" % (song, song))
    tempo = opts.get('tempo') or prefs.get('Tempo') or 'medium'
    venue = prefs.get('Venue', '')
    era = opts.get('era') or ('early' if venue in EARLY_VENUES else 'dream')
    insts = prefs.get(member.capitalize() + 'Instruments') or ['']
    inst = insts[0]
    char = os.path.join(root, 'char')

    def set_for(i):
        k, _ = inst_kind(member, i)
        sn = {'drum': 'drum_%s_%s' % (era, tempo), 'sitar': 'sitar_' + tempo,
              'keys': 'keys_' + tempo}.get(k, 'guitar_%s_%s' % (era, tempo))
        if k == 'keys':
            k = 'keys_stand' if keys_standing(i) else 'keys_sit'
        return k, sn
    global KEYS_SONG
    KEYS_SONG = song
    kind, setname = set_for(inst)
    body_bank = Bank(os.path.join(char, member, 'body', 'gen', setname + '.milo_xbox'))
    log("song %s  member %s  venue %s  tempo %s  era %s  set %s (%d clips)  instrument %s"
        % (song, member, venue or '?', tempo, era, setname, len(body_bank.chunks), inst or '?'))

    dirs = {'Body': [], 'Hist': []}
    sm = song_file(song_dir, song, song + '.milo_xbox')
    if os.path.exists(sm):
        dirs = song_directions(milo_unpack(open(sm, 'rb').read()), member)
    midi = read_midi(mid_path)
    notes = midi.get(member.upper(), [])
    end = max([n[1] for n in notes] + [t for t, _ in dirs['Body']] + [t for t, _ in dirs['Hist']] + [5.0]) + 2.0
    if opts.get('max_seconds'):
        end = min(end, opts['max_seconds'])

    segs = inst_segments(dirs['Body'], insts, end) if opts.get('switch', True) else [(0.0, end, inst)]
    bodies = {}
    body_segs = []
    for a, b, i in segs:
        k, sn = set_for(i)
        if sn not in bodies:
            bk = body_bank if sn == setname else Bank(os.path.join(char, member, 'body', 'gen', sn + '.milo_xbox'))
            bodies[sn] = BodyTrack(bk, k, era, dirs['Body'] if opts.get('body', True) else [], end,
                                   tempo=midi.get('__TEMPO__'))
        body_segs.append((a, b, bodies[sn]))
    body = SwitchBody(body_segs) if len(body_segs) > 1 else body_segs[0][2]
    if member != 'ringo' and opts.get('body', True) and os.path.exists(sm) \
            and any(set_for(i)[0] not in ('keys_sit', 'keys_stand', 'sitar', 'drum') for _, _, i in segs):
        try:
            plan = seat_plan(root, song_dir, song, prefs, director_props(milo_unpack(open(sm, 'rb').read())), member)
        except Exception as e:
            plan = []; log("  sitting: can't tell (%s)" % e)
        if any(x for _, x in plan):
            sb = body_bank if any('seated' in n for n in body_bank.names()) else \
                Bank(os.path.join(char, member, 'body', 'gen', 'guitar_dream_%s.milo_xbox' % tempo))
            if any('seated' in n for n in sb.names()):
                chair = BodyTrack(sb, 'seated', era, dirs['Body'], end, tempo=midi.get('__TEMPO__'))
                gtr = [(a, b, set_for(i)[0]) for a, b, i in segs]
                if len(gtr) > 1:        # at the piano or on the sitar he has his own seated clips
                    cuts = sorted({t for t, _ in plan} | {a for a, _, _ in gtr})
                    full = []
                    for t in cuts:
                        kd = [k for a, b, k in gtr if a <= t + 1e-4][-1]
                        sit = [x for q, x in plan if q <= t + 1e-4][-1]
                        full.append((t, sit and kd not in ('keys_sit', 'keys_stand', 'sitar')))
                    plan = full
                body = SeatSwitch(body, chair, plan)
                log("  sitting: " + ", ".join("%s from %.1fs" % ('sits' if x else 'stands', t) for t, x in plan))
    if len(segs) > 1:
        log("  instruments: " + ", ".join("%s %.0f-%.0fs" % (i, a, b) for a, b, i in segs))
    if opts.get('hist', True) and dirs['Hist']:
        own = Bank(os.path.join(char, member, 'song', 'gen', (prefs.get('SongClips') or song) + '.milo_xbox'))
        more = {}

        def named(g, i):
            """the clips of that name in his sets: the one for the instrument in hand first"""
            k_, sn_ = set_for(i)
            for sn in dict.fromkeys([sn_, 'keys_' + tempo] + [set_for(x)[1] for x in insts]
                                    + ['guitar_%s_%s' % (era, tempo), 'sitar_' + tempo]):
                if sn not in more:
                    more[sn] = body_bank if sn == setname else Bank(os.path.join(char, member, 'body', 'gen', sn + '.milo_xbox'))
                got = [c for c in (more[sn].get(n) for n in more[sn].group(g)) if c]
                if got:
                    return got
            return []
        seq = dirs['Hist']; spans = []; lost = set(); rest = []
        for k, (t, g) in enumerate(seq):
            rest.append((t, g))
            if not g or t >= end:
                continue
            mine = own.group(g) or ([g] if g in own.chunks else [])
            if mine:
                # his own clips for this song: the ones on the beat go on until the next name too (4 seconds of A Hard Day's Night fill
                # 41). The real-time ones are mocap that plays once, and Ringo's brings its own sticks: those are HistTrack's
                got = [c for c in map(own.get, mine) if c and not c.flags & REAL_TIME] if member != 'ringo' else []
            else:
                i = [x for a, b, x in segs if a <= t + 1.0][-1]     # (the move starts a moment before the instrument is there)
                got = named(g, i)
                if not got:
                    lost.add(g)
            if got:
                spans.append((t, min(seq[k + 1][0] if k + 1 < len(seq) else end, end), got)); rest[-1] = (t, '')
        dirs['Hist'] = rest
        if spans:
            body = NamedBody(body, spans, Beats(midi.get('__TEMPO__')))
            log("  moves the song picks from his sets: %d" % len(spans))
        if lost:
            log("  moves not found: " + ", ".join(sorted(lost)))
    hist = None
    if opts.get('hist', True):
        hb = Bank(os.path.join(char, member, 'song', 'gen', (prefs.get('SongClips') or song) + '.milo_xbox'))
        hist = HistTrack(hb, dirs['Hist'], member, Beats(midi.get('__TEMPO__')))
        log("  body clips placed: %d, song clips: %d" % (len(body.place), len(hist.spans)))
        vshots = []
        if opts.get('scenes', True) and os.path.exists(sm):
            try:
                vshots = venue_shots(root, venue, director_props(milo_unpack(open(sm, 'rb').read())), end)
            except Exception as e:
                log("  scene mocap: skipped (%s)" % e)
        banks = {}; added = []; roots = []

        def vclip(mem_, grp_):
            if mem_ not in banks:
                banks[mem_] = Bank(os.path.join(char, mem_, 'venue', 'gen', venue + '.milo_xbox'))
            vb_ = banks[mem_]
            names_ = vb_.group(grp_) or ([grp_] if grp_ in vb_.chunks else [])
            return vb_.get(names_[0]) if names_ else None
        mine = [(s0, e0, ent) for s0, e0, ent in vshots if member in ent]
        head = None
        for k_, (s0, e0, ent) in enumerate(mine):
            yaw, pos, grp, off = ent[member]
            c = vclip(member, grp)
            if not c:
                continue
            arms = any('upperArm' in b or 'foreArm' in b for b in c.bones) or member == 'ringo'
            walks = 'walk' in (grp + c.name).lower() and 'pos' in c.at(0.0).get('bone_facing', {})
            oc = WalkClip(c, off) if walks else OffsetClip(c, off)
            # like the game: while its camera shot is up. A short cut-away before the next shot of the same scene
            # mocap keeps it playing on (the next shot then re-stages him, as the game does at the cut)
            e1 = e0
            chained = False
            if k_ + 1 < len(mine):
                ns, ne, nent = mine[k_ + 1]
                if nent[member][2] == grp and ns - e0 <= SHOT_MERGE_GAP:
                    e1 = ns; chained = True
            e1 = min(e1, s0 + oc.secs, end)
            if head is None:
                head = ent
            gb = c.at(c.secs * 0.5).get('bone_guitar', {}).get('pos')
            empty = member == 'ringo' or (gb is not None and Vector(gb).length > 60.0)   # game parks it far away
            if empty and member != 'ringo':
                hist.no_inst.append((s0, e1))
            hist.spans.append((s0, e1, oc, arms))
            added.append("%s %.1f-%.1fs%s" % (c.name, s0, e1, " (no instrument)" if empty and member != 'ringo' else ""))
            if 'bone_facing' in c.bones:
                # root motion: every Beatle's clip in the shot shares one mocap space; their starting spots let
                # the walk be fitted onto the band's layout
                p0 = {}; others = {}
                for m_, v_ in ent.items():
                    c_ = c if m_ == member else vclip(m_, v_[2])
                    if c_ is not None and 'bone_facing' in c_.bones:
                        f_ = c_.at(min(c_.secs, v_[3])).get('bone_facing', {})
                        if 'pos' in f_:
                            p0[m_] = (f_['pos'][0], f_['pos'][1])
                            if m_ != member:
                                others[m_] = OffsetClip(c_, v_[3])
                roots.append({'s': s0, 'e': e1, 'clip': oc, 'p0': p0, 'others': others, 'ent': ent, 'fit': head,
                              'empty': empty})
            if not chained:
                head = None
        if added:
            hist.spans.sort(key=lambda x: x[0])
            log("  scene mocap (camera shots): " + ", ".join(added))
        opts['_venue_shots'] = vshots
        opts['_venue_roots'] = roots

    layers = []  # (track, bones or None)
    guitar_info = []
    kit_layers = []
    strum_track = None
    tempo_map = midi.get('__TEMPO__', [])
    grabs = []      # (time, grabbing hand, cymbal): the chart's grab notes 40 / 41
    if member == 'ringo':
        grabs = cymbal_grabs(notes)
    relaxed = opts.get('relaxed', True)
    add_track = None
    if member == 'ringo' and opts.get('groove', 0.0) > 0:
        ab = Bank(os.path.join(char, member, 'body_add', 'gen', 'drum_add_%s_%s.milo_xbox' % (era, tempo)))
        if ab.chunks:
            add_track = AddTrack(ab, dirs['Body'], midi.get('__TEMPO__', []), end, opts.get('groove', 1.0))
            used = sorted({sg[2].name for sg in add_track.segs})
            log("  groove (body_add): %d takes in a row from %s, on the song's beat (x%.2f): %s"
                % (len(add_track.segs), os.path.basename(ab.path),
                   add_track.segs[0][2].clip.secs / max(add_track.segs[0][2].secs, .01) if add_track.segs else 1.0, ", ".join(used)))
    stick_tracks = {}
    if opts.get('hands', True) and member == 'ringo':
        rot = {}
        for hand, side in (('R', 'right'), ('L', 'left')):
            bank = Bank(os.path.join(char, 'rigging', 'drum', 'gen', 'stick_%s_%s.milo_xbox' % (side, tempo)))
            # the game's own pick (config/midi_parsers.dta drums_<hand>_hand): spacing decides the clip group
            hits = []
            n_fig = 0
            for s, n, grp in game_hand_clips(notes, hand, tempo_map):
                if n in CHOKE_NOTES:
                    hit_h, grab_h, cym = CHOKE_NOTES[n]
                    piece = cym if hand == hit_h else cym + '_grab'
                elif grp.startswith('fig8'):
                    piece = 'hihat'; n_fig += 1
                else:
                    piece = HAND_NOTES[hand][n]
                names = bank.group(grp)
                if not names:      # a group this bank lacks: the nearest one the game would fall back to
                    for alt in (grp.rsplit('_', 1)[0] if grp.endswith(('_big', '_tap', '_soft', '_hover', '_side')) else None,
                                piece if not piece.endswith('_grab') else None):
                        if alt and bank.group(alt):
                            names = bank.group(alt); break
                if not names:
                    continue
                key = (hand, grp)
                i = rot.get(key, 0); rot[key] = i + 1
                c = bank.get(names[i % len(names)])
                if c:
                    hits.append((s, c, piece))
            if hits:
                pre = 'bone_%s-' % hand
                bones = set()
                for _, c, _p in hits:
                    bones |= {b for b in c.bones if b.startswith(pre) and not any(x in b for x in ('thigh', 'knee', 'ankle', 'toe'))}
                trk_ = StickTrack(hits)
                layers.append((trk_, bones))
                stick_tracks[hand] = trk_
            n_grab = sum(1 for _, _, p in hits if p.endswith('_grab'))
            log("  %s stick hits: %d%s%s" % (side, len(hits), (" (%d figure-8 hi-hat)" % n_fig) if n_fig else "",
                                            (", %d cymbal grab%s" % (n_grab, 's' if n_grab > 1 else '')) if n_grab else ""))
        if opts.get('feet', True):
            # kick: each kick clip lands on its note and its last frame holds (foot stays on the pedal) until the next
            bank = Bank(os.path.join(char, 'rigging', 'drum', 'gen', 'pedal_right.milo_xbox'))
            c = bank.get('kick_01') or (bank.get(bank.names()[0]) if bank.names() else None)
            cb = bank.get('kick_big') or c      # drums_right_foot: 23 -> kick_big, 24 -> kick_01
            hits = sorted((s, cb if n == 23 else c) for s, e, n, v in notes if n in (23, 24)) if c else []
            if hits:
                trk = HitTrack(hits, hold=True)
                layers.append((trk, set(c.bones)))
                kit_layers.append((trk, set(c.bones)))   # the pedal clips also move the kit's pedal bones
            log("  kick pedal hits: %d (foot holds on the pedal)" % len(hits))
            # hi-hat: the foot rests with the pedal pressed (hihat_down, cymbals closed); note 25 opens it for its length
            bank = Bank(os.path.join(char, 'rigging', 'drum', 'gen', 'pedal_left.milo_xbox'))
            down, up = bank.get('hihat_down'), bank.get('hihat_open')
            if down and up:
                down = hihat_travel(down, up, opts.get('hihat_travel', 1.0))
                spans = [(s, max(e, s + 0.05)) for s, e, n, v in notes if n == 25]
                trk = PedalTrack(down, up, spans)
                bones = set(down.bones) | set(up.bones)
                layers.append((trk, bones))
                kit_layers.append((trk, bones))
                log("  hi-hat pedal: held down, opened %d times" % len(spans))
    if member == 'ringo' and opts.get('kit', True):
        # the kit's own parsers (drums_snare / _left_tom / _right_tom / _floortom / _left_crash / _right_crash /
        # _ride / _kick / _hihat): same spacing rule, cymbal grab = hit_grab on that cymbal (stops its swing)
        per = game_kit_clips(notes, tempo_map)
        hh = sorted(s for s, e, n, v in notes if n in (30, 31))
        if hh:
            per['hihat'] = [(s_, None) for s_ in hh]
        open_spans = sorted((s, max(e, s + 0.05)) for s, e, n, v in notes if n == 25)
        open_starts = [a for a, b in open_spans]
        n_open = 0
        for piece, hs in per.items():
            fname = KIT_PIECES.get(piece, (None,))[0]
            if not fname:
                continue
            bank = Bank(os.path.join(char, 'rigging', 'drum', 'gen', fname + '.milo_xbox'))
            hits = []
            last = -1.0
            for s, grp in sorted(hs, key=lambda x: x[0]):
                if s - last < 1.0 / SONG_FPS:
                    continue
                last = s
                c = None
                if piece == 'hihat':
                    # drums_hihat: a hit while note 25 holds the hi-hat open -> hit_open, else hit_closed
                    k = bisect.bisect_right(open_starts, s + 0.02) - 1
                    is_open = k >= 0 and open_spans[k][0] - 0.02 <= s <= open_spans[k][1] + 0.02
                    c = bank.get(HIHAT_OPEN_CLIP if is_open else 'hit_closed') or bank.get('hit_closed')
                    n_open += 1 if is_open else 0
                else:
                    names = bank.group(grp)
                    nm = names[0] if names else (grp[4:] if grp.startswith('hit_') and bank.get(grp[4:]) else grp)
                    c = bank.get(nm) or bank.get(KIT_PIECES[piece][2])
                if c:
                    hits.append((s, c))
            if hits:
                bones = set()
                for _, c in hits:
                    bones |= c.bones
                kit_layers.append((HitTrack(hits, fade=0.2), bones))
        log("  kit pieces: %s%s" % (", ".join("%s %d" % (p, len(h)) for p, h in sorted(per.items())),
                                     ("; open hi-hat hits %d" % n_open) if n_open else ""))
    guitar_insts = []
    if member != 'ringo':
        for a_, b_, i_ in segs:
            if inst_kind(member, i_)[0] == 'guitar' and i_ not in guitar_insts:
                guitar_insts.append(i_)
    for inst in guitar_insts:
        spans = [(a_, b_) for a_, b_, i_ in segs if i_ == inst]
        n_before = len(layers)
        lefty = 'bass_lh' in inst or 'guitar_lh' in inst or (member == 'paul' and not inst)
        strum_side = 'left' if lefty else 'right'
        fret_pre = 'bone_R-' if lefty else 'bone_L-'
        acoustic = any(x in inst for x in ('j160', 'j200', 'martin', 'acoustic'))
        if opts.get('hands', True):
            sb = Bank(os.path.join(char, 'guitar', 'gen', 'strum_%s%s.milo_xbox' % (strum_side, '_acoustic' if acoustic else '')))
            if not sb.chunks:
                sb = Bank(os.path.join(char, 'guitar', 'gen', 'strum_%s.milo_xbox' % strum_side))
            hits = []
            for s, e, n, v in notes:
                g = STRUM_NOTES.get(n)
                names = sb.group(g) if g else []
                if names:
                    c = sb.get(names[0])
                    if c:
                        hits.append((s, c))
            if hits:
                bones = set()
                for _, c in hits:
                    bones |= c.bones
                strum_track = HitTrack(hits, fade=0.15, xf=5.0 / 30.0, hold=True)
                layers.append((strum_track, bones))
            log("  strum/pick (%s hand%s): %d, holding each strum / pick until the next" % (strum_side, ', acoustic' if acoustic else '', len(hits)))
        chord_trk = None
        if opts.get('chords', True):
            cb = Bank(os.path.join(char, 'rigging', 'gen', 'guitar_%s.milo_xbox' % ('lh' if lefty else 'rh')))
            cmap = {}
            for part in (opts.get('chord_map') or DEFAULT_CHORDS).split(','):
                if ':' in part:
                    a, b = part.split(':', 1)
                    try:
                        cmap[int(a)] = b.strip().replace('.ccs', '')
                    except ValueError:
                        pass
            fflags = [(s, e, n) for s, e, n, v in notes if n in FRET_FINGER_FLAGS]
            qflags = [(s, e, n) for s, e, n, v in notes if n in FRET_CHORD_FLAGS]

            def _flag(lst, t):
                near = [x for x in lst if abs(x[0] - t) <= FRET_FLAG_WINDOW]
                if near:
                    return min(near, key=lambda x: abs(x[0] - t))[2]
                act = [x for x in lst if x[0] <= t < x[1]]
                return act[-1][2] if act else None
            held = []
            used = {}
            for s, e, n, v in notes:
                nm = cmap.get(n)
                if nm is None and n in FRET_GROUP_NOTES:
                    fn = _flag(fflags, s)
                    qn = _flag(qflags, s)
                    finger, vib = FRET_FINGER_FLAGS.get(fn, (None, False))
                    nm = fret_pick_clip(cb.groups, FRET_GROUP_NOTES[n], finger, vib, FRET_CHORD_FLAGS.get(qn))
                c = cb.get(nm) if nm else None
                if c:
                    held.append((s, max(e, s + 0.1), c))
                    used[nm] = used.get(nm, 0) + 1
            held.sort(key=lambda x: x[0])
            if FRET_IDLE and held:
                idle = cb.get(fret_pick_clip(cb.groups, 'open', None, False, None) or 'all_up')
                if idle:
                    extra_ = []
                    for i_, (s_, e_, c_) in enumerate(held):
                        nxt = held[i_ + 1][0] if i_ + 1 < len(held) else None
                        if nxt is not None and nxt - e_ > FRET_MAX_GAP + 0.02:
                            extra_.append((e_ + FRET_MAX_GAP, nxt - 0.01, idle))
                    held = sorted(held + extra_, key=lambda x: x[0])
            # like the chord strips: each shape holds until the next chord, the last one a while longer
            held.sort(key=lambda x: x[0])
            held = [(s, (held[i + 1][0] if i + 1 < len(held) else e + 2.0), c) for i, (s, e, c) in enumerate(held)]
            if held:
                bones = set()
                for _, _, c in held:
                    bones |= {b for b in c.bones if b.startswith(fret_pre) and
                              any(x in b for x in ('index', 'middle', 'ring', 'pinky', 'thumb'))}
                chord_trk = HoldTrack(held)
                layers.append((chord_trk, bones))
            log("  chord shapes: %d, picked the game's way (string / chord note + finger / quality flags): %s"
                % (len(held), ', '.join('%s %d' % kv for kv in sorted(used.items(), key=lambda kv: -kv[1])[:12])))

        if len(segs) > 1:
            for li in range(n_before, len(layers)):
                trk_, bones_ = layers[li]
                layers[li] = (MaskTrack(trk_, spans), bones_)
                if trk_ is not None and isinstance(trk_, IdleHitTrack) and strum_track is not None:
                    pass
        guitar_info.append({'inst': inst, 'spans': spans, 'lefty': lefty,
                            'strum': strum_track, 'chords': chord_trk})
    if hist is not None and member != 'ringo' and guitar_info:
        held_spans = sorted(sp for gi in guitar_info for sp in gi['spans'])
        hist.held = lambda t, _s=held_spans, _n=hist.no_inst: span_mask(_s, t, 0.2) * (
            1.0 - (span_mask(_n, t, 0.2) if _n else 0.0))
    extra = {'song': song, 'lipsync': song_lipsync(song_dir, song, member),
             'kind': kind, 'frets': [], 'fret_side': None, 'fret_offset': None,
             'segments': segs, 'guitars': guitar_info}
    all_frets = [(s, e, n - FRET_NOTE0) for s, e, n, v in notes if FRET_NOTE0 < n <= FRET_NOTE0 + 17]
    for g in guitar_info:
        g['frets'] = [(s, e, f) for s, e, f in all_frets if any(a - 0.5 <= s < b for a, b in g['spans'])]
        g['side'] = 'R' if g['lefty'] else 'L'
    if guitar_info:
        lefty = guitar_info[0]['lefty']
        side = 'R' if lefty else 'L'
        extra['fret_side'] = side
        extra['frets'] = guitar_info[0]['frets']
        hf = 'bone_%s-hand_fret' % side
        for nm in body_bank.names():
            c = body_bank.get(nm)
            if c and hf in c.frames[0] and 'pos' in c.frames[0][hf]:
                extra['fret_offset'] = tuple(c.frames[0][hf]['pos']); break
        if extra['fret_offset'] is None:
            extra['fret_offset'] = (-4.959, 2.38, -1.825) if side == 'L' else (4.959, 2.38, -1.825)
        for g in guitar_info:
            g['offset'] = extra['fret_offset']
    extra['strum_track'] = strum_track
    extra['hist'] = hist
    extra['venue_shots'] = opts.get('_venue_shots') or []
    extra['venue_roots'] = opts.get('_venue_roots') or []
    extra['end'] = end

    def kit_frame(t):
        pose = {}
        for trk, bones in kit_layers:
            p, w = trk.at(t)
            if p and w > 0:
                pose = blend(pose, p, w, bones)
        return pose
    extra['kit_frame'] = kit_frame if kit_layers else None
    extra['notes'] = notes
    extra['stick_tracks'] = stick_tracks
    opts['_extra'] = extra

    def frame(t):
        pose = body.at(t)
        arms_lock = 0.0
        if add_track is not None:
            d, aw = add_track.at(t)
            if d and aw > 0 and not (hist is not None and hist.at(t)[1] > 0.5):
                pose = add_into(pose, d, aw)
        if hist is not None:
            hp, hw, harms = hist.at(t)
            if hp:
                g = hist.held(t) if hist.held is not None else 0.0
                if g > 0:
                    # guitar in hand: the mocap moves his body, the guitar playing keeps his arms
                    body_b = {b for b in hp if not is_arm_bone(b)}
                    pose = blend(pose, hp, hw, body_b)
                    if g < 1:
                        pose = blend(pose, hp, hw * (1 - g), set(hp) - body_b)
                else:
                    pose = blend(pose, hp, hw)
                if harms:
                    arms_lock = hw * (1 - g)
        for trk, bones in layers:
            p, w = trk.at(t)
            if p and w > 0:
                pose = blend(pose, p, w * (1 - arms_lock), bones)
        return pose
    return end, frame


def bake_song(arm, name, end, frame_fn, start_frame, scene_fps, root_motion, progress=None, face=None):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    nframes = int(end * scene_fps) + 1
    face_bones = set()
    rests = {}
    cache_names = {}
    keys = {}  # bone -> list of (loc, quat) per frame (None = rest)
    prev_q = {}
    for fi in range(nframes):
        if progress and fi % 300 == 0:
            progress(fi, nframes)
        pose = frame_fn(fi / scene_fps)
        for b, c in pose.items():
            bn = cache_names.get(b, 0)
            if bn == 0:
                bn = cache_names[b] = find_bone(arm, b)
            if not bn:
                continue
            if bn not in rests:
                bone = arm.data.bones[bn]
                rests[bn] = (rest_local(bone), bone.parent is None)
                keys[bn] = [None] * nframes
            rl, is_root = rests[bn]
            R = rl.to_3x3(); t = rl.translation.copy()
            if 'quat' in c:
                R = c['quat'].to_matrix()
            if 'rotz' in c:
                R = Matrix.Rotation(c['rotz'], 3, 'Z')
            if 'roty' in c:
                R = Matrix.Rotation(c['roty'], 3, 'Y')
            if 'rotx' in c:
                R = Matrix.Rotation(c['rotx'], 3, 'X')
            if 'pos' in c:
                t = c['pos'].copy()
            if is_root and not root_motion and 'pos' in c:
                t = Vector((rl.translation.x, rl.translation.y, t.z))
            loc, rot, _ = (rl.inverted() @ (Matrix.Translation(t) @ R.to_4x4())).decompose()
            if bn in prev_q and prev_q[bn].dot(rot) < 0:
                rot.negate()
            prev_q[bn] = rot
            keys[bn][fi] = (loc, rot)
        if face is not None:
            for b, (fl, fq) in face.at(fi / scene_fps).items():
                if b not in arm.pose.bones:
                    continue
                face_bones.add(b)
                if b not in keys:
                    bone = arm.data.bones[b]
                    rests[b] = (rest_local(bone), bone.parent is None)
                    keys[b] = [None] * nframes
                cur = keys[b][fi]
                bl, bq = (cur if cur else (Vector((0, 0, 0)), Quaternion()))
                q = bq @ fq
                if b in prev_q and prev_q[b].dot(q) < 0:
                    q.negate()
                prev_q[b] = q
                keys[b][fi] = (bl + fl, q)
    act['tbrb_face_bones'] = sorted(face_bones)
    ident = (Vector((0, 0, 0)), Quaternion((1, 0, 0, 0)))
    for bn, seq in keys.items():
        path = 'pose.bones["%s"]' % bn
        frames = [start_frame + i for i in range(nframes)]
        for prop, idx_n, pick in (('location', 3, 0), ('rotation_quaternion', 4, 1)):
            for i in range(idx_n):
                fc = new_fcurve(act, arm, '%s.%s' % (path, prop), i, bn)
                vals = []
                last = ident
                for k in range(nframes):
                    v = seq[k] or ident
                    vals.extend((frames[k], v[pick][i]))
                fc.keyframe_points.add(nframes)
                fc.keyframe_points.foreach_set('co', vals)
                fc.update()
    if face is not None:
        face.key_weights(arm, act, start_frame, scene_fps)
    bake_song.last = (keys, nframes)
    return act


# ---------------------------------------------------------------- lipsync (visemes)
#   songs/<song>/gen/lipsync/<member>.lipsync holds only viseme names and 30 Hz weights (each frame lists the
#   visemes whose weight changed; values hold until changed). The poses are the VISEME_* Actions made by
#   milotoolset's viseme importer (Action property milo_viseme_name), optionally over its VISEME_Base neutral.
#   The face is keyed straight into the song Action; the weights are also keyed as viseme_<name> properties
#   on the rig (milotoolset's names) so they stay editable.
LIPSYNC_FPS = 30.0
WEIGHT_PREFIX = "viseme_"


def parse_lipsync(d):
    p = 0

    def u32():
        nonlocal p
        v = struct.unpack_from('>I', d, p)[0]; p += 4
        return v

    def nstr():
        nonlocal p
        n = u32(); s = d[p:p + n].decode('latin-1'); p += n
        return s
    version = u32(); sub = u32()
    if sub != 2:
        raise RuntimeError("lipsync layout %d isn't supported" % sub)
    nstr(); p += 1; u32()
    names = [nstr() for _ in range(u32())]
    count = u32(); u32()
    frames = []
    for _ in range(count):
        n = d[p]; p += 1
        frames.append([(d[p + 2 * k], d[p + 2 * k + 1]) for k in range(n)]); p += 2 * n
    return names, frames


def _channelbag(act):
    try:
        return act.layers[0].strips[0].channelbag(act.slots[0], ensure=False).fcurves
    except Exception:
        return getattr(act, 'fcurves', [])


def viseme_poses(arm):
    poses = {}
    neutral = None
    for act in bpy.data.actions:
        if act.get('milo_viseme_neutral') and act.get('milo_viseme_armature') in (arm.name, None):
            target = 'neutral'
        elif act.get('milo_viseme'):
            target = act.get('milo_viseme_name') or act.name.replace('VISEME_', '')
        else:
            continue
        e = {'loc': {}, 'quat': {}, 'euler': {}}
        for fc in _channelbag(act):
            if not len(fc.keyframe_points) or not fc.data_path.startswith('pose.bones["'):
                continue
            bone = fc.data_path[len('pose.bones["'):fc.data_path.index('"]')]
            v = fc.keyframe_points[0].co[1]
            if fc.data_path.endswith('.location'):
                e['loc'].setdefault(bone, [0.0, 0.0, 0.0])[fc.array_index] = v
            elif fc.data_path.endswith('.rotation_quaternion'):
                e['quat'].setdefault(bone, [1.0, 0.0, 0.0, 0.0])[fc.array_index] = v
            elif fc.data_path.endswith('.rotation_euler') and fc.array_index == 2:
                e['euler'][bone] = v
        if target == 'neutral':
            neutral = e
        else:
            poses[target] = e
    return poses, neutral


def import_visemes(arm, path, log=print):
    """The viseme set with its resting face. The set is made for the head at the size it was modelled; the game shrinks it with
    the head, and so does this (see game_rest). Then every resting face fits, eyelids and tongue included."""
    have = set(bpy.data.actions)
    bpy.ops.import_scene.tbrb_viseme_set(filepath=path, neutral_from_base=True)
    size = head_size(path)
    for act in bpy.data.actions:
        if act in have:
            continue
        rest = bool(act.get('milo_viseme_neutral'))
        for fc in _channelbag(act):
            if not fc.data_path.startswith('pose.bones["') or not fc.data_path.endswith('.location'):
                continue
            b = arm.data.bones.get(fc.data_path[len('pose.bones["'):fc.data_path.index('"]')])
            if b is None or b.parent is None or not any(p.name == FILE_BONE_ROOT for p in b.parent_recursive):
                continue
            # the resting face is an exact place, measured here from a bone that already sits closer in. The rest are moves
            add = (rest_local(b).to_3x3().inverted() @ rest_local(b).to_translation())[fc.array_index] * (size - 1.0) if rest else 0.0
            for k in fc.keyframe_points:
                k.co[1] = k.co[1] * size + add
                k.handle_left[1] = k.handle_left[1] * size + add
                k.handle_right[1] = k.handle_right[1] * size + add
            fc.update()
    log("  resting face: the game's own (eyelids and all), head at %.0f%%" % (size * 100))


def blend_visemes(active):
    """Weighted visemes against rest: positions add, rotations are a weighted quaternion average."""
    loc = {}; euler = {}; qa = {}; qw = {}
    for w, e in active:
        for b, v in e['loc'].items():
            a = loc.setdefault(b, [0.0, 0.0, 0.0])
            for i in range(3):
                a[i] += v[i] * w
        for b, v in e['euler'].items():
            euler[b] = euler.get(b, 0.0) + v * w
        for b, q in e['quat'].items():
            a = qa.setdefault(b, [0.0, 0.0, 0.0, 0.0]); sgn = -1.0 if q[0] < 0 else 1.0
            for i in range(4):
                a[i] += q[i] * w * sgn
            qw[b] = qw.get(b, 0.0) + w
    quat = {}
    for b, a in qa.items():
        a[0] += 1.0 - min(qw[b], 1.0)
        q = Quaternion(a)
        quat[b] = q.normalized() if q.magnitude > 1e-8 else Quaternion()
    return loc, quat, euler


class FaceTrack:
    def __init__(self, arm, data, log):
        self.ok = False
        if not data:
            log("  lipsync: this song has none for him"); return
        self.poses, self.neutral = viseme_poses(arm)
        if not self.poses:
            log("  lipsync: found the file, but no VISEME_* actions in this .blend - import the viseme set "
                "with milotoolset first"); return
        names, frames = parse_lipsync(data)
        self.names = names
        cur = {}
        self.active = []
        self.changes = {n: [] for n in names}
        for fi, ch in enumerate(frames):
            for idx, w in ch:
                v = w / 255.0
                if cur.get(names[idx]) != v:
                    cur[names[idx]] = v
                    self.changes[names[idx]].append((fi, v))
            self.active.append([(v, self.poses[n]) for n, v in cur.items() if v > 1e-4 and n in self.poses])
        missing = [n for n in names if n not in self.poses]
        self.bones = set()
        for e in list(self.poses.values()) + ([self.neutral] if self.neutral else []):
            for k in ('loc', 'quat', 'euler'):
                self.bones |= set(e[k])
        self.ok = True
        log("  lipsync: %d frames, %d visemes%s" % (len(frames), len(names),
            (", no pose for: " + ", ".join(missing)) if missing else ""))

    def at(self, t):
        """-> {bone: (loc offset Vector, Quaternion)} in pose-basis space"""
        fi = min(int(round(t * LIPSYNC_FPS)), len(self.active) - 1)
        loc, quat, eul = blend_visemes(self.active[fi]) if fi >= 0 and self.active[fi] else ({}, {}, {})
        out = {}
        nl = self.neutral['loc'] if self.neutral else {}
        nq = self.neutral['quat'] if self.neutral else {}
        for b in self.bones:
            l = Vector(nl.get(b, (0, 0, 0))) + Vector(loc.get(b, (0, 0, 0)))
            q = Quaternion(nq.get(b, (1, 0, 0, 0))) @ quat.get(b, Quaternion())
            if b in eul:
                q = q @ Quaternion((0, 0, 1), eul[b])
            out[b] = (l, q)
        return out

    def key_weights(self, arm, act, start_frame, scene_fps):
        for n, ch in self.changes.items():
            key = WEIGHT_PREFIX + n
            if key not in arm:
                arm[key] = 0.0
            try:
                arm.id_properties_ui(key).update(min=0.0, max=1.0)
            except Exception:
                pass
            fc = new_fcurve(act, arm, '["%s"]' % key, 0, "Viseme weights")
            pts = ch or [(0, 0.0)]
            fc.keyframe_points.add(len(pts))
            fc.keyframe_points.foreach_set('co', [v for fi, w in pts
                                                  for v in (start_frame + fi / LIPSYNC_FPS * scene_fps, w)])
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'
            fc.update()


# ---------------------------------------------------------------- fret hand (copy transforms + IK)
#   Like the game's fret.ikhand: the guitar's bone_target_fret copies spot_neck_fretNN (constraints Fret_1..Fret_17,
#   influence keyed from the member track's notes 41-57), and an IK pulls the hand's fret point
#   (bone_<L|R>-hand_fret, made from the game's own offset if the rig lacks it) onto that target.
FRET_NOTE0 = 40


def find_guitar(arm, inst=None):
    if inst:
        for o in bpy.context.scene.objects:
            if o.type == 'ARMATURE' and o.get('tbrb_instrument') == inst and o.get('tbrb_player') in (None, arm.name):
                return o
    for o in bpy.data.objects:
        if o.type != 'ARMATURE' or o is arm or 'bone_target_fret.mesh' not in o.data.bones:
            continue
        p = o
        while p is not None:   # the guitar may sit under helper empties (offset -> guitar rig -> bone_guitar)
            if p.parent is arm or any(getattr(c, 'target', None) is arm for c in p.constraints):
                return o
            p = p.parent
    return None


def ensure_hand_fret(arm, side, offset):
    """bone_<side>-hand_fret: the point of the hand that goes onto the fret (the game's own offset from the
    hand). Kept tiny, because Blender's IK pulls a bone's TAIL onto the target."""
    name = 'bone_%s-hand_fret.mesh' % side
    hand = find_bone(arm, 'bone_%s-hand' % side)
    if not hand:
        return None
    if name in arm.data.bones and arm.data.bones[name].length <= 0.05:
        return name
    view = bpy.context.view_layer
    prev_active = view.objects.active
    prev_mode = arm.mode
    view.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        eb = arm.data.edit_bones
        par = eb[hand]
        b = eb.get(name) or eb.new(name)
        head = par.matrix @ Vector(offset)
        b.head = head - par.matrix.to_3x3() @ Vector((0, 0.02, 0))
        b.tail = head
        b.parent = par
        b.use_deform = False
    finally:
        bpy.ops.object.mode_set(mode='POSE' if prev_mode == 'POSE' else 'OBJECT')
        view.objects.active = prev_active
    return name


def setup_frets(arm, guitar, side, offset, fret_notes, start_frame, scene_fps, max_gap, song, log):
    """Fret hand position, the way D:\\Docs\\TBRB\\MIDI.py does it: notes 41-57 switch Fret_1..Fret_17 copy-transforms
    on the guitar's bone_target_fret. Each fret is held (influence 1) for the whole note; when the next note is a
    different fret no more than `max_gap` frames later, the old fret ramps 1 -> 0 and the new one 0 -> 1 across the
    gap, so the hand slides up / down the neck; a longer gap lets go (0 the frame after the note ends).
    One change from MIDI.py: two notes in a row on the same fret stay held, instead of dropping out between them."""
    tgt = guitar.pose.bones['bone_target_fret.mesh']
    cons = {}
    for n in range(1, 18):
        spot = 'spot_neck_fret%02d.mesh' % n
        if spot not in guitar.data.bones:
            continue
        c = tgt.constraints.get('Fret_%d' % n)
        if c is None:
            c = tgt.constraints.new('COPY_TRANSFORMS'); c.name = 'Fret_%d' % n
        c.target = guitar; c.subtarget = spot
        cons[n] = c
    if not cons:
        log("  frets: %s has no spot_neck_fret bones" % guitar.name); return
    if guitar.animation_data is None:
        guitar.animation_data_create()
    act = bpy.data.actions.new('%s_frets' % song); act.use_fake_user = True
    guitar.animation_data.action = act
    if hasattr(guitar.animation_data, 'action_slot') and act.slots:
        guitar.animation_data.action_slot = act.slots[0]
    ev = []
    for s, e, f in sorted(fret_notes):
        if f not in cons:
            continue
        fs = int(round(start_frame + s * scene_fps))
        fe = max(fs, int(round(start_frame + e * scene_fps)))
        ev.append({'con': f, 'start': fs, 'end': fe})
    keys = {n: {} for n in cons}

    def put(n, f, v):
        keys[n][f] = v
    slides = 0
    for i, cur in enumerate(ev):
        n = cur['con']
        put(n, cur['start'], 1.0)
        put(n, cur['end'], 1.0)
        nxt = ev[i + 1] if i + 1 < len(ev) else None
        gap = (nxt['start'] - cur['end']) if nxt else None
        if nxt and nxt['con'] != n and 0 < gap <= max_gap:
            put(n, cur['end'], 1.0); put(n, nxt['start'], 0.0)          # slide out of this fret ...
            put(nxt['con'], cur['end'], 0.0); put(nxt['con'], nxt['start'], 1.0)   # ... into the next one
            slides += 1
        elif nxt and nxt['con'] == n and gap <= max_gap:
            pass                                                         # same fret again soon: keep holding it
        elif nxt and nxt['con'] != n and gap <= 0:
            # the next note starts before this one ends: hand over on its first frame
            keys[n].pop(cur['end'], None)
            if nxt['start'] - 1 > cur['start']:
                put(n, nxt['start'] - 1, 1.0)
            put(n, max(nxt['start'], cur['start'] + 1), 0.0)
            put(nxt['con'], nxt['start'] - 1, 0.0)
            put(nxt['con'], nxt['start'], 1.0)
        else:
            put(n, cur['end'] + 1, 0.0)
    if not ev:
        keys[min(cons)][start_frame] = 1.0
    for n, kd in keys.items():
        if not kd:
            kd[start_frame] = 0.0
        fc = new_fcurve(act, guitar, 'pose.bones["bone_target_fret.mesh"].constraints["Fret_%d"].influence' % n, 0, 'Frets')
        pts = sorted(kd.items())
        fc.keyframe_points.add(len(pts))
        fc.keyframe_points.foreach_set('co', [v for p in pts for v in p])
        for kp in fc.keyframe_points:      # keyframe_insert's default: eased Bezier, so the slides ease in and out
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()
    log("  frets: %d fret notes, %d slides (gaps up to %d frames) on %s (%s)"
        % (len(ev), slides, max_gap, guitar.name, act.name))


# ---------------------------------------------------------------- guitar hands (pinned offsets), like the hand-made rig:
#   fret hand: Empty "<rig> fret pin" copies the guitar's bone_target_fret -> child "<rig> fret flip" (X 180) -> child
#     "<rig> fret hand" at a fixed offset; the hand bone IKs onto that (chain 3, tail, location + rotation).
#   strum hand: IK on the hand toward the guitar's bone_target_strum, location only, a soft pull (0.2).
#   pegs: IK on the fret hand toward bone_target_pegs, off by default.
#   twist bones follow the fore/upper arm (AutoTwist copy-rotation, like the hand-made rig).
#   Switches on the rig (0-1, drive the influences): ik_fret, ik_pegs. The strum pull is a fixed 0.2 influence.
FRET_HAND_OFFSET = (-5.113, -0.954, 0.0)          # right-handed (George's rig): under an X-180 flip
STRUM_PULL = 0.2
# left-handed (Paul's rig, younevergive.blend): no flip, his own offset + a small turn, full strum IK
LEFTY_FRET_OFFSET = (-4.592, 0.089, 0.083)
LEFTY_FRET_ROT = (-0.0192, 0.034, -0.106)
LEFTY_STRUM_PULL = 0.2   # like right-handers: a soft pull, so the pick strokes from the strum clips show


def _switch(arm, key, default, desc):
    if key not in arm:
        arm[key] = float(default)
    try:
        arm.id_properties_ui(key).update(min=0.0, max=1.0, description=desc)
    except Exception:
        pass


def _drive(con, arm, expr, names):
    try:
        con.driver_remove('influence')
    except Exception:
        pass
    d = con.driver_add('influence').driver
    d.type = 'SCRIPTED'
    for v in list(d.variables):
        d.variables.remove(v)
    for n in names:
        v = d.variables.new(); v.name = n; v.type = 'SINGLE_PROP'
        v.targets[0].id_type = 'OBJECT'; v.targets[0].id = arm
        v.targets[0].data_path = '["%s"]' % n
    d.expression = expr


def _empty(name, parent, coll, size=1.0):
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, None)
        coll.objects.link(o)
    o.empty_display_type = 'PLAIN_AXES'; o.empty_display_size = size
    o.parent = parent
    if parent is not None:
        o.parent_type = 'OBJECT'
    o.matrix_parent_inverse = Matrix()
    o.rotation_mode = 'XYZ'
    return o


def _cleanup_old(arm):
    """remove the earlier fret-point / pick-on-strings setup if a previous version made it"""
    for bn in [b.name for b in arm.pose.bones if b.name.endswith('-hand_fret.mesh') or b.name.endswith('-pick_ik.mesh')]:
        pb = arm.pose.bones[bn]
        for c in list(pb.constraints):
            if c.name in ('Fret IK', 'Strum IK', 'Pegs IK'):
                pb.constraints.remove(c)
    t = bpy.data.objects.get('%s_strum_target' % arm.name)
    if t is not None:
        bpy.data.objects.remove(t)
    if 'strum_lock' in arm:
        del arm['strum_lock']


def _ik(pb, name, target, sub, chain, rot):
    c = pb.constraints.get(name) or pb.constraints.new('IK')
    c.name = name; c.target = target; c.subtarget = sub
    c.chain_count = chain; c.use_tail = True; c.use_location = True; c.use_rotation = rot
    return c


def _autotwist(arm):
    for side in ('L', 'R'):
        for seg, src in (('fore', 'foreArm'), ('upper', 'upperArm')):
            s = find_bone(arm, 'bone_%s-%s' % (side, src))
            if not s:
                continue
            spec = {1: [((False, True, True), 1.0), ((True, False, False), 0.3)], 2: [((True, False, False), 0.6)]}
            for k, lst in spec.items():
                tb = find_bone(arm, 'bone_%s-%sTwist%d' % (side, seg, k))
                if not tb:
                    continue
                pb = arm.pose.bones[tb]
                for i, ((x, y, z), w) in enumerate(lst):
                    nm = 'AutoTwist_%d' % i
                    c = pb.constraints.get(nm) or pb.constraints.new('COPY_ROTATION')
                    c.name = nm; c.target = arm; c.subtarget = s
                    c.use_x, c.use_y, c.use_z = x, y, z
                    c.use_offset = False; c.mix_mode = 'REPLACE'
                    c.target_space = 'LOCAL'; c.owner_space = 'LOCAL'; c.influence = w


def key_play_curve(arm, act, pname, spans, hist, end, start_frame, scene_fps):
    """key arm[pname] per frame: instrument span (0.2 s blends) x (1 - song mocap on the arms)"""
    nframes = int(end * scene_fps) + 2
    vals = []
    for fi in range(nframes):
        t = fi / scene_fps
        v = span_mask(spans, t, 0.2) if spans is not None else 1.0
        if hist is not None:
            v *= 1.0 - hist.arms_weight(t)
        vals.append(round(v, 4))
    pts = [(start_frame + i, v) for i, v in enumerate(vals)
           if i == 0 or i == nframes - 1 or v != vals[i - 1] or v != vals[i + 1]]
    path = '["%s"]' % pname
    fc = None
    try:
        fc = act.fcurves.find(path)
    except Exception:
        pass
    if fc is None:
        fc = new_fcurve(act, arm, path, 0, 'Instrument IK')
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [v for p in pts for v in p])
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
    fc.update()


GAME_TIP_L = (4.967, 2.733, -1.07)   # bone_L-tip in bone_L-hand's space (char/rigging/gen/guitar_rh, Trans)
# the lefty rig (char/rigging/gen/guitar_lh) has its own bone_R-tip: elsewhere on the hand and turned (x<->y, z
# flipped) - not a mirror of the right-handed one. The chord clips' bone_R-tip_fret targets are made for it.
GAME_TIP_R = ((5.441, 1.911, 0.936), ((0.0, 1.0, 0.002), (1.0, 0.0, 0.016), (0.016, 0.002, -1.0)))


FRET_IK_CHAIN = 5          # finger point -> hand -> forearm -> upper arm -> clavicle. With 4 (no clavicle) the arm
#                            ran out of reach on necks a bit further out (Paul's Esquire in Good Morning: the hand
#                            stayed 3-8 in short, about where the bass neck had been) - the game's fret.ikhand stretches
CLAVICLE_IK_STIFF = 0.95   # the clavicle only gives what the arm can't: ~5 deg typical (0 stiffness: ~20 deg)


def _stiff_clavicle(arm, side):
    cb = find_bone(arm, 'bone_%s-clavicle' % side)
    if cb:
        pb = arm.pose.bones[cb]
        if pb.ik_stiffness_x == 0.0 and pb.ik_stiffness_y == 0.0 and pb.ik_stiffness_z == 0.0:
            pb.ik_stiffness_x = pb.ik_stiffness_y = pb.ik_stiffness_z = CLAVICLE_IK_STIFF


FRET_HAND_DROP = 0.0       # inches: the whole fret hand moved down across the strings (toward the floor), on the
                           # '<name> fret offset' empty's Y - move that empty to change it per player
FRET_HAND_TURN = 0.0       # degrees: turn of the fret hand about the fretboard's normal (+/- toward the body)


def setup_fret_tip(arm, guitar, side, chord_track, coll, sfx, start_frame, scene_fps, end, log):
    """The game's fret hand IK: a finger point on the hand (bone_<side>-tip, set like the game's rigging: oriented
    like the hand, at GAME_TIP_L from the wrist) is pinned, position and rotation, onto bone_<side>-tip_fret, which
    hangs off the guitar's bone_target_fret and is keyed by every chord clip (its own spot and hand angle for each
    shape). -> (tip bone name, target object)"""
    hand = find_bone(arm, 'bone_%s-hand' % side)
    if side == 'L':
        local = Matrix.Translation(Vector(GAME_TIP_L))
    else:
        pos, rows = GAME_TIP_R
        R3 = Matrix(rows).transposed().to_quaternion().to_matrix()     # rows are the tip's axes in the hand
        local = Matrix.Translation(Vector(pos)) @ R3.to_4x4()
    tipname = 'bone_%s-tip.mesh' % side
    want = arm.data.bones[hand].matrix_local @ local
    tb_ = arm.data.bones.get(tipname)
    if tb_ is None or tb_.parent is None or tb_.parent.name != hand or \
            (tb_.matrix_local.translation - want.translation).length > 0.01 or \
            (tb_.matrix_local.to_3x3().col[2] - want.to_3x3().col[2]).length > 0.01:
        view = bpy.context.view_layer
        prev = view.objects.active
        if bpy.context.object and bpy.context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        view.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        try:
            eb = arm.data.edit_bones
            t = eb.get(tipname) or eb.new(tipname)
            M = arm.data.edit_bones[hand].matrix @ local
            t.head = M.translation
            t.tail = M.translation + M.to_3x3() @ Vector((0, 0.05, 0))
            t.align_roll(M.to_3x3() @ Vector((0, 0, 1)))
            t.parent = eb[hand]; t.use_deform = False; t.use_connect = False
        finally:
            bpy.ops.object.mode_set(mode='OBJECT')
            view.objects.active = prev
    pb = arm.pose.bones[tipname]
    pb.lock_ik_x = pb.lock_ik_y = pb.lock_ik_z = True        # rigid on the hand: the arm does the reaching
    # the target: bone_<side>-tip_fret under the guitar's fret target, keyed from the chord clips
    tf = 'bone_%s-tip_fret' % side
    name = '%s fret tip%s' % (arm.name, sfx)
    emp = bpy.data.objects.get(name)
    if emp is None:
        emp = bpy.data.objects.new(name, None); coll.objects.link(emp)
        emp.empty_display_type = 'ARROWS'; emp.empty_display_size = 1.0
    tb = 'bone_target_fret.mesh'
    # an offset empty between the neck spot and the tip target: move it by hand to shift where his fret hand sits
    # on every chord (kept on re-import once moved)
    oname = '%s fret offset%s' % (arm.name, sfx)
    off = bpy.data.objects.get(oname)
    if off is None:
        off = bpy.data.objects.new(oname, None); coll.objects.link(off)
        off.empty_display_type = 'PLAIN_AXES'; off.empty_display_size = 0.6
    if off.get('tbrb_auto_drop') is None or abs(off.location.y - off.get('tbrb_auto_drop', 0.0)) < 1e-4:
        off.location = (0.0, FRET_HAND_DROP, 0.0)      # its local Y runs across the neck toward the thin strings
        off['tbrb_auto_drop'] = FRET_HAND_DROP
    off.parent = guitar; off.parent_type = 'BONE'; off.parent_bone = tb
    off.matrix_parent_inverse = Matrix.Translation((0.0, -guitar.data.bones[tb].length, 0.0))
    emp.parent = off; emp.parent_type = 'OBJECT'
    emp.matrix_parent_inverse = Matrix()
    emp.rotation_mode = 'QUATERNION'
    if emp.animation_data is None:
        emp.animation_data_create()
    eact = bpy.data.actions.new(name); eact.use_fake_user = True
    emp.animation_data.action = eact
    if hasattr(emp.animation_data, 'action_slot') and eact.slots:
        emp.animation_data.action_slot = eact.slots[0]
    nfr = int(end * scene_fps) + 2
    first = None
    for n in chord_track.notes:
        if tf in n[2].bones:
            first = n[2].frames[0][tf]; break
    if first is None:
        raise RuntimeError("the chord clips don't key %s" % tf)
    last = (first['pos'].copy(), first['quat'].copy())
    locs, quats = [], []
    for fi in range(nfr):
        p, w = chord_track.at(fi / scene_fps)
        ch = p.get(tf) if p else None
        if ch and 'pos' in ch and 'quat' in ch:
            last = (ch['pos'].copy(), ch['quat'].copy())
        locs.append(last[0]); quats.append(last[1])
    if FRET_HAND_TURN:
        # turn the hand about the fretboard's normal (bone_target_fret's local X), pivoting on his finger point, so
        # his fingers stand up across the neck and his palm hangs under it, like the game, instead of lying along it
        rq = Quaternion((1.0, 0.0, 0.0), math.radians(FRET_HAND_TURN))
        quats = [rq @ q for q in quats]
    for i in range(1, len(quats)):      # keep the quaternions on one side so they don't flip between keys
        if quats[i].dot(quats[i - 1]) < 0:
            quats[i] = -quats[i]

    def keyed(path, idx, vals):
        pts = [(start_frame + i, v) for i, v in enumerate(vals)
               if i == 0 or i == len(vals) - 1 or abs(v - vals[i - 1]) > 1e-5 or abs(v - vals[i + 1]) > 1e-5]
        fc = new_fcurve(eact, emp, path, idx, 'Fret tip')
        fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [x for q in pts for x in q])
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()
    for i in range(3):
        keyed('location', i, [v[i] for v in locs])
    for i in range(4):
        keyed('rotation_quaternion', i, [q[i] for q in quats])
    return tipname, emp


FRET_FINGER_FIX = False   # move each single-note fret shape so the playing finger lands on the string the game presses
STRING_BENDS = True       # key the guitar's bone_pos_stringNN / bone_bend_stringNN (strings pressed down, bends)
FRET_FIX_MAX = 3.0        # inches: the most one shape is moved
FRET_FINGERS = {'index': 'index03', 'middle': 'middlefinger03', 'ring': 'ringfinger03', 'pinky': 'pinky03'}
PRESS_Y = -0.119          # the chord clips key a pressed string's bend bone at y = -0.119 (down onto the fret)
FRET_STRING_SHIFT = 0     # single notes: the playing finger goes this many strings lower (toward the thin strings)
                          # than the game's string (lo: string 1 -> 3 / D, hi: 4 -> 6 / high E)
FRET_CHORD_STRING = 5     # chords: his fingertips (index / middle / ring, averaged) are centred over this string


def _pressed_strings(clip):
    fr = clip.frames[-1]
    out = []
    for i in range(1, 7):
        c = fr.get('bone_bend_string%02d' % i)
        if c and 'pos' in c and abs(c['pos'].y - PRESS_Y) < 0.02:
            out.append(i)
    return out


def _fret_target_pos(guitar, nfr, start_frame):
    """bone_target_fret's head (armature space) per frame, worked out from its keyed Fret_N copy-transforms
    (each mixes from what's above it toward its neck spot by its influence) - no frame stepping"""
    tb = guitar.data.bones['bone_target_fret.mesh']
    pb = guitar.pose.bones['bone_target_fret.mesh']
    act = guitar.animation_data.action if guitar.animation_data else None
    curves = {}
    if act is not None:
        for fc in _act_fcurves(act):
            if 'bone_target_fret' in fc.data_path and fc.data_path.endswith('.influence'):
                curves[fc.data_path.split('constraints["')[1].split('"]')[0]] = fc
    cons = []
    for c in pb.constraints:
        if c.type == 'COPY_TRANSFORMS' and c.subtarget in guitar.data.bones:
            cons.append((guitar.data.bones[c.subtarget].head_local.copy(), curves.get(c.name), c.influence))
    out = []
    for fi in range(nfr):
        p = tb.head_local.copy()
        for h, fc, inf in cons:
            w = fc.evaluate(start_frame + fi) if fc else inf
            if w > 1e-4:
                p = p.lerp(h, min(1.0, w))
        out.append(p)
    return out


def setup_string_bends(guitar, chord_track, start_frame, scene_fps, end, log):
    """The game's strings: bone_pos_stringNN rides along its string to the fret hand's spot (the guitar's
    bone_target_fret), and bone_bend_stringNN under it takes what the chord clip keys - pressed down onto the fret
    (y -0.119) at the finger's spot along the neck, pushed sideways on a bend (e_bend_up / g_bend_up)."""
    bones = guitar.data.bones
    if 'bone_bend_string01.mesh' not in bones or 'spot_nut01.mesh' not in bones:
        return
    nfr = int(end * scene_fps) + 2
    tpos = _fret_target_pos(guitar, nfr, start_frame)
    if guitar.animation_data is None:
        guitar.animation_data_create()
    act = guitar.animation_data.action
    if act is None:
        act = bpy.data.actions.new(guitar.name + ' strings'); act.use_fake_user = True
        guitar.animation_data.action = act
    for pbn in guitar.pose.bones:
        if 'string' in pbn.name:
            pbn.rotation_mode = 'QUATERNION'
    nbend = 0
    for i in range(1, 7):
        pos_n, bend_n = 'bone_pos_string%02d.mesh' % i, 'bone_bend_string%02d.mesh' % i
        if pos_n not in bones or bend_n not in bones:
            continue
        a = bones['spot_nut%02d.mesh' % i].head_local
        b = bones['spot_bridge%02d.mesh' % i].head_local if 'spot_bridge%02d.mesh' % i in bones else bones[pos_n].head_local
        d = (b - a); L = d.length; d = d / L if L > 1e-6 else Vector((0, 0, -1))
        pb_rest = bones[pos_n]
        R_inv = pb_rest.matrix_local.to_3x3().inverted()
        rl_bend = rest_local(bones[bend_n])
        ploc, bloc = [], []
        for fi in range(nfr):
            u = min(max((tpos[fi] - a).dot(d), 0.0), L)
            ploc.append(R_inv @ (a + d * u - pb_rest.head_local))
            p, w = chord_track.at(fi / scene_fps)
            src = i
            if p and FRET_STRING_SHIFT:
                pr = [k for k in range(1, 7) if (p.get('bone_bend_string%02d' % k) or {}).get('pos', Vector()).y < -0.05]
                if len(pr) == 1:          # a single note: the press moves down with his finger
                    src = pr[0] if i == min(6, pr[0] + FRET_STRING_SHIFT) else (0 if i == pr[0] else i)
            c = (p.get('bone_bend_string%02d' % src) if src else None) if p else None
            if c and 'pos' in c:
                v = (rl_bend.inverted() @ Matrix.Translation(c['pos'])).translation
            else:
                v = Vector()
            if v.x > 0.05:
                nbend += 1
            bloc.append(v)
        for bn, seq in ((pos_n, ploc), (bend_n, bloc)):
            path = 'pose.bones["%s"].location' % bn
            for fc in [f for f in _act_fcurves(act) if f.data_path == path]:
                try:
                    fc.keyframe_points.clear()
                except Exception:
                    pass
            for k in range(3):
                vals = [v[k] for v in seq]
                fc = None
                for f in _act_fcurves(act):
                    if f.data_path == path and f.array_index == k:
                        fc = f
                if fc is None:
                    fc = new_fcurve(act, guitar, path, k, 'Strings')
                pts = [(start_frame + j, x) for j, x in enumerate(vals)
                       if j == 0 or j == len(vals) - 1 or abs(x - vals[j - 1]) > 1e-4 or abs(x - vals[j + 1]) > 1e-4]
                fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [x for q in pts for x in q])
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
                fc.update()
    log("  strings: pressed / bent from the chord clips (bone_bend_stringNN), riding with the fret hand "
        "(bone_pos_stringNN); %d bent frames" % nbend)


FRET_STEADY = False       # frame-by-frame pass that keeps the fret hand down on the target strings through shape changes
FRET_STEADY_STEP = 1      # frames between measurements
FRET_STEADY_SMOOTH = 5    # frames: moving-average window for the across-the-neck pull
FRET_STEADY_MAX = 2.5     # inches: the most that pass moves the hand


def _note_targets(notes):
    """per chord-track note -> (single, string to aim at, finger key or None). Single notes aim FRET_STRING_SHIFT
    strings below the game's string; bends in a run of single notes (Get Back's riff) keep the string of the note
    before them; chords sit over FRET_CHORD_STRING."""
    out = []
    for k, (s_, e_, clip) in enumerate(notes):
        nm = clip.name.lower(); fk = nm.split('_')[0]
        ps = _pressed_strings(clip)
        if fk in FRET_FINGERS and len(ps) == 1:
            out.append((True, min(6, ps[0] + FRET_STRING_SHIFT), fk))
        elif 'bend' in nm and out and out[-1][0] and s_ - notes[k - 1][1] < 0.6:
            out.append((True, out[-1][1], None))
        else:
            out.append((False, FRET_CHORD_STRING, None))
    return out


def _steady_fret_hand(arm, guitar, side, chord_track, emp, start_frame, scene_fps, end, chord_fb, line, lat, log):
    scn = bpy.context.scene
    gb = guitar.data.bones
    notes = chord_track.notes
    starts = [n[0] for n in notes]
    targets = _note_targets(notes)
    ikc = None
    for pbn in arm.pose.bones:
        for c in pbn.constraints:
            if c.type == 'IK' and c.target is emp:
                ikc = c
    nfr = int(end * scene_fps) + 2
    cur = scn.frame_current
    Mg = guitar.matrix_world
    samples = {}
    for j in range(0, nfr, FRET_STEADY_STEP):
        t = j / scene_fps
        k = bisect.bisect_right(starts, t) - 1
        if k < 0:
            continue
        fbs = chord_fb                # the whole hand (index / middle / ring tips), not just the playing finger
        want = targets[k][1]
        fbs = [x for x in fbs if x]
        if not fbs:
            continue
        scn.frame_set(start_frame + j)
        if ikc is not None and ikc.influence < 0.5:
            samples[j] = 0.0
            continue
        Mi = Mg.inverted()
        T = Vector()
        for x in fbs:
            T += Mi @ (arm.matrix_world @ arm.pose.bones[x].tail)
        T /= len(fbs)
        a, d = line(want)
        P = a + d * (T - a).dot(d)
        samples[j] = (P - T).dot(lat)
    scn.frame_set(cur)
    if not samples:
        return
    keys = sorted(samples)
    full = []
    for j in range(nfr):
        i = bisect.bisect_left(keys, j)
        if i < len(keys) and keys[i] == j:
            full.append(samples[j])
        elif i == 0:
            full.append(samples[keys[0]])
        elif i >= len(keys):
            full.append(samples[keys[-1]])
        else:
            j0, j1 = keys[i - 1], keys[i]
            w = (j - j0) / float(j1 - j0)
            full.append(samples[j0] * (1 - w) + samples[j1] * w)
    h = FRET_STEADY_SMOOTH // 2
    sm = []
    for j in range(nfr):
        win = full[max(0, j - h):j + h + 1]
        v = sum(win) / len(win)
        sm.append(max(-FRET_STEADY_MAX, min(FRET_STEADY_MAX, v)))
    parent_w = emp.parent.matrix_world if emp.parent else Matrix()
    dirl = parent_w.to_3x3().inverted() @ (Mg.to_3x3() @ lat)
    act = emp.animation_data.action
    for k in range(3):
        fc = next((f for f in _act_fcurves(act) if f.data_path == 'location' and f.array_index == k), None)
        if fc is None:
            continue
        vals = [fc.evaluate(start_frame + j) + dirl[k] * sm[j] for j in range(nfr)]
        fc.keyframe_points.clear()
        pts = [(start_frame + j, x) for j, x in enumerate(vals)
               if j == 0 or j == len(vals) - 1 or abs(x - vals[j - 1]) > 1e-5 or abs(x - vals[j + 1]) > 1e-5]
        fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [x for q in pts for x in q])
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()
    big = sum(1 for v in sm if abs(v) > 0.3)
    log("  fret hand steady pass: %d of %d frames pulled back onto the target strings (more than 0.3in)" % (big, nfr))


def correct_fret_fingers(arm, guitar, side, chord_track, emp, start_frame, scene_fps, end, log):
    """The single-note shapes (index / middle / ring / pinky _lo / _hi / _2 / _3) say which string they press
    (their bone_bend_stringNN at y -0.119) and where along the neck (its z). Pinning his hand point to the clip's
    tip spot leaves the playing finger an inch or more toward the floor (on the thin strings, or off the neck). So
    for each such shape this measures the playing fingertip against that press spot and moves the tip target by
    the difference (one move per shape, blended like the shapes)."""
    scn = bpy.context.scene
    gb = guitar.data.bones
    if 'spot_nut01.mesh' not in gb:
        return
    cur = scn.frame_current
    notes = chord_track.notes
    fixes = {}
    Mg = guitar.matrix_world
    R3 = Mg.to_3x3()
    pos_b = guitar.pose.bones['bone_target_fret.mesh']

    def line(i):
        a = gb['spot_nut%02d.mesh' % i].head_local
        b = gb['spot_bridge%02d.mesh' % i].head_local
        return a, (b - a).normalized()
    a1, d1 = line(1)
    lat = gb['spot_nut06.mesh'].head_local - gb['spot_nut01.mesh'].head_local
    lat = (lat - d1 * lat.dot(d1)).normalized()          # armature space, toward the thin strings
    chord_fb = [find_bone(arm, 'bone_%s-%s' % (side, FRET_FINGERS[k])) for k in ('index', 'middle', 'ring')]
    chord_fb = [x for x in chord_fb if x]
    targets = _note_targets(notes)
    for ni, (s, e, clip) in enumerate(notes):
        nm = clip.name.lower()
        fk = nm.split('_')[0]
        ps = _pressed_strings(clip)
        single = fk in FRET_FINGERS and len(ps) == 1
        fb = find_bone(arm, 'bone_%s-%s' % (side, FRET_FINGERS[fk])) if single else None
        if single and not fb:
            continue
        if not single and not chord_fb:
            continue
        t = min(s + 0.25, (s + e) * 0.5)
        if t > end:
            continue
        scn.frame_set(start_frame + int(round(t * scene_fps)))
        Mi = Mg.inverted()
        parent_w = emp.parent.matrix_world if emp.parent else Matrix()
        if single:
            i = ps[0]
            j = min(6, i + FRET_STRING_SHIFT)
            a, d = line(j)
            u = (pos_b.head - a).dot(d)
            bend = Vector(clip.frames[-1]['bone_bend_string%02d' % i]['pos'])
            P = a + d * u + gb['bone_pos_string%02d.mesh' % j].matrix_local.to_3x3() @ bend
            T = Mi @ (arm.matrix_world @ arm.pose.bones[fb].tail)
            dv = P - T
        else:
            T = Vector()
            for x in chord_fb:
                T += Mi @ (arm.matrix_world @ arm.pose.bones[x].tail)
            T /= len(chord_fb)
            a, d = line(targets[ni][1])
            P = a + d * (T - a).dot(d)
            dv = lat * (P - T).dot(lat)                     # across the neck only: chords keep their fret / height
        dl = parent_w.to_3x3().inverted() @ (R3 @ dv)
        if dl.length > FRET_FIX_MAX:
            dl = dl * (FRET_FIX_MAX / dl.length)
        fixes[ni] = (nm, dl)
    scn.frame_set(cur)
    if not fixes:
        return
    med = {ni: v for ni, (nm, v) in fixes.items()}
    fade = getattr(chord_track, 'fade', 0.17)
    starts = [n[0] for n in notes]
    nfr = int(end * scene_fps) + 2

    def corr(t):
        k = bisect.bisect_right(starts, t) - 1
        if k < 0:
            return Vector()
        s, e, c = notes[k]
        v = med.get(k, Vector())
        win = smooth((t - s) / fade)
        if k > 0 and win < 1:
            ps_, pe_, pc_ = notes[k - 1]
            if pe_ + fade > s:
                return med.get(k - 1, Vector()).lerp(v, win)
        return v
    act = emp.animation_data.action
    for k in range(3):
        fc = next((f for f in _act_fcurves(act) if f.data_path == 'location' and f.array_index == k), None)
        if fc is None:
            continue
        vals = [fc.evaluate(start_frame + j) + corr(j / scene_fps)[k] for j in range(nfr)]
        fc.keyframe_points.clear()
        pts = [(start_frame + j, x) for j, x in enumerate(vals)
               if j == 0 or j == len(vals) - 1 or abs(x - vals[j - 1]) > 1e-5 or abs(x - vals[j + 1]) > 1e-5]
        fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [x for q in pts for x in q])
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()
    # second pass, frame by frame: the per-note moves can be caught mid-blend on quick changes (the hand flicks back
    # up to the top strings or off the neck for a few frames). Measure where the fingers sit across the neck on
    # every other frame, pull them onto the target string, smooth that, and add it.
    if FRET_STEADY:
        try:
            _steady_fret_hand(arm, guitar, side, chord_track, emp, start_frame, scene_fps, end, chord_fb, line, lat,
                              log)
        except Exception as e_:
            log("  fret hand steady pass skipped (%s)" % e_)
    ls = sorted(v.length for v in med.values())
    log("  fret fingers: %d shapes moved down the neck (single notes %d strings lower than the game's, chords over string %d) "
        "(median %.1fin, most %.1fin)" % (len(ls), FRET_STRING_SHIFT, FRET_CHORD_STRING, ls[len(ls) // 2], ls[-1]))


def setup_strum_pick(arm, guitar, side, strum_track, coll, sfx, start_frame, scene_fps, end):
    """The game's strum hand: the pick (bone_<side>-pick, on the hand) is pinned onto bone_<side>-pick_strum, which
    hangs off the guitar's bone_target_strum and is keyed by every strum / pick clip. -> (pick bone, target)"""
    hand = find_bone(arm, 'bone_%s-hand' % side)
    pk, ps = 'bone_%s-pick' % side, 'bone_%s-pick_strum' % side
    clip = next((n[1] for n in strum_track.hits if ps in n[1].bones), None) if hasattr(strum_track, 'hits') else None
    if clip is None:
        for n in getattr(strum_track, 'notes', []):
            if ps in n[-1].bones:
                clip = n[-1]; break
    if clip is None:
        raise RuntimeError("the strum clips don't key %s" % ps)
    # the point that goes onto the strum spot: his curled fingertips (index / middle tips, where a pick is held),
    # measured from his own strumming poses in hand space - not the rig's pick bone or the hand bone, which put his
    # palm on the strings and his fingers out over the neck
    tips_ = [find_bone(arm, 'bone_%s-%s' % (side, n)) for n in ('index03', 'middlefinger03', 'thumb03')]
    tips_ = [t for t in tips_ if t]
    acc_ = Vector(); n_ = 0
    if tips_:
        scn = bpy.context.scene; cur = scn.frame_current
        hits_ = [h[0] for h in getattr(strum_track, 'hits', [])]
        frames_ = [start_frame + int(t * scene_fps) for t in hits_[::max(1, len(hits_) // 24)]][:24] or [start_frame]
        hpb = arm.pose.bones[hand]
        for f in frames_:
            scn.frame_set(f)
            Hm = hpb.matrix.inverted()
            P = sum((arm.pose.bones[t].tail for t in tips_), Vector()) / len(tips_)
            acc_ += Hm @ P; n_ += 1
        scn.frame_set(cur)
    if n_:
        local = Matrix.Translation(acc_ / n_)
        pickname = 'bone_%s-strum_point.mesh' % side
    else:
        pickname = find_bone(arm, pk)
        local = None
        if not pickname:
            ch = clip.frames[0].get(pk, {})
            local = Matrix.Translation(Vector(ch.get('pos', (0, 0, 0))))
            pickname = pk + '.mesh'
    if local is not None:
        view = bpy.context.view_layer; prev = view.objects.active
        if bpy.context.object and bpy.context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        view.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        try:
            eb = arm.data.edit_bones
            t = eb.get(pickname) or eb.new(pickname)
            M = eb[hand].matrix @ local
            t.head = M.translation; t.tail = M.translation + M.to_3x3() @ Vector((0, 0.05, 0))
            t.align_roll(M.to_3x3() @ Vector((0, 0, 1)))
            t.parent = eb[hand]; t.use_deform = False; t.use_connect = False
        finally:
            bpy.ops.object.mode_set(mode='OBJECT'); view.objects.active = prev
    pb = arm.pose.bones[pickname]
    pb.lock_ik_x = pb.lock_ik_y = pb.lock_ik_z = True
    name = '%s strum pick%s' % (arm.name, sfx)
    emp = bpy.data.objects.get(name)
    if emp is None:
        emp = bpy.data.objects.new(name, None); coll.objects.link(emp)
        emp.empty_display_type = 'ARROWS'; emp.empty_display_size = 1.0
    tb = 'bone_target_strum.mesh'
    # an offset empty between the guitar's strum target and the keyed pick spot: move it to slide where his
    # fingertips strum (it starts with the strokes centred on bone_target_strum)
    oname = '%s strum offset%s' % (arm.name, sfx)
    off = bpy.data.objects.get(oname)
    if off is None:
        off = bpy.data.objects.new(oname, None); coll.objects.link(off)
        off.empty_display_type = 'SPHERE'; off.empty_display_size = 0.6
    off.parent = guitar; off.parent_type = 'BONE'; off.parent_bone = tb
    off.matrix_parent_inverse = Matrix.Translation((0.0, -guitar.data.bones[tb].length, 0.0))
    emp.parent = off; emp.parent_type = 'OBJECT'
    emp.matrix_parent_inverse = Matrix.Identity(4)
    emp.rotation_mode = 'QUATERNION'
    if emp.animation_data is None:
        emp.animation_data_create()
    eact = bpy.data.actions.new(name); eact.use_fake_user = True
    emp.animation_data.action = eact
    if hasattr(emp.animation_data, 'action_slot') and eact.slots:
        emp.animation_data.action_slot = eact.slots[0]
    first = clip.frames[0][ps]
    last = (first['pos'].copy(), first['quat'].copy())
    locs, quats = [], []
    for fi in range(int(end * scene_fps) + 2):
        p, w = strum_track.at(fi / scene_fps)
        ch = p.get(ps) if p else None
        if ch and 'pos' in ch and 'quat' in ch:
            last = (ch['pos'].copy(), ch['quat'].copy())
        locs.append(last[0]); quats.append(last[1])
    for i in range(1, len(quats)):
        if quats[i].dot(quats[i - 1]) < 0:
            quats[i] = -quats[i]
    prev_auto = off.get('tbrb_auto_loc')
    moved = prev_auto is not None and (Vector(off.location) - Vector(prev_auto)).length > 1e-4
    if not moved:      # untouched: centre the strokes on the target (an offset you moved by hand is kept)
        mean = sum(locs, Vector()) / max(1, len(locs))
        off.location = -mean * STRUM_CENTRE
        off['tbrb_auto_loc'] = list(off.location)
    for path, n, vals in [('location', 3, locs), ('rotation_quaternion', 4, quats)]:
        for idx in range(n):
            v = [x[idx] for x in vals]
            pts = [(start_frame + i, y) for i, y in enumerate(v)
                   if i == 0 or i == len(v) - 1 or abs(y - v[i - 1]) > 1e-5 or abs(y - v[i + 1]) > 1e-5]
            fc = new_fcurve(eact, emp, path, idx, 'Strum pick')
            fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [x for q in pts for x in q])
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()
    return pickname, emp


def setup_guitar_hands(arm, guitar, extra, log, offset=FRET_HAND_OFFSET, strum_pull=STRUM_PULL, twist=True,
                       lefty_offset=LEFTY_FRET_OFFSET, lefty_strum_pull=LEFTY_STRUM_PULL,
                       tag='', spans=None, act=None, start_frame=1, scene_fps=30.0, cleanup=True):
    if cleanup:
        _cleanup_old(arm)
    lefty = extra.get('fret_side') == 'R'
    fside = 'R' if lefty else 'L'
    sside = 'L' if lefty else 'R'
    _switch(arm, 'ik_fret', 1.0, "Fret hand pinned onto the guitar neck")
    if 'ik_strum' in arm:
        del arm['ik_strum']   # the strum pull is a fixed influence now
    _switch(arm, 'ik_pegs', 0.0, "Fret hand onto the tuning pegs")
    coll = arm.users_collection[0] if arm.users_collection else bpy.context.scene.collection
    sfx = (' ' + tag) if tag else ''
    pin = _empty('%s fret pin%s' % (arm.name, sfx), None, coll)
    for c in list(pin.constraints):
        pin.constraints.remove(c)
    ct = pin.constraints.new('COPY_TRANSFORMS'); ct.target = guitar; ct.subtarget = 'bone_target_fret.mesh'
    flip = _empty('%s fret flip%s' % (arm.name, sfx), pin, coll)
    flip.location = (0, 0, 0)
    flip.rotation_euler = (0, 0, 0) if lefty else (-math.pi, 0, 0)
    hand_t = _empty('%s fret hand%s' % (arm.name, sfx), flip, coll, 0.6)
    off = Vector(lefty_offset if lefty else offset)
    hand_t.location = off
    hand_t.rotation_euler = LEFTY_FRET_ROT if lefty else (0, 0, 0)
    acoustic = any(x in guitar.name for x in ('texan', 'j160', 'j200', 'martin', 'ramirez'))
    if lefty:
        strum_pull = lefty_strum_pull
    fh = find_bone(arm, 'bone_%s-hand' % fside)
    sh = find_bone(arm, 'bone_%s-hand' % sside)
    # every hand IK is driven by its switch x a keyed "play" curve on the rig: 1 while this instrument is in his hands
    # and no song mocap owns his arms, 0 otherwise (the mocap's own arms show through)
    pname = 'guitar_play' + (('_' + tag) if tag else '')
    _switch(arm, pname, 1.0, "Hand IK for %s: 0 while a song mocap moves his arms" % (tag or 'the guitar'))
    hist = extra.get('hist')
    end = extra.get('end') or 0.0
    have_curve = act is not None and (spans is not None or (hist is not None and hist.arms_weight is not None))
    if have_curve:
        key_play_curve(arm, act, pname, spans, hist, end, start_frame, scene_fps)
    names = [pname] if have_curve else []
    tip_ok = False
    if fh and extra.get('chord_track') is not None and act is not None:
        try:
            tipb, tgt = setup_fret_tip(arm, guitar, fside, extra['chord_track'], coll, sfx, start_frame, scene_fps,
                                       end, log)
            old = arm.pose.bones[fh].constraints.get('Fret IK' + sfx)
            if old is not None:
                arm.pose.bones[fh].constraints.remove(old)
            c = _ik(arm.pose.bones[tipb], 'Fret IK' + sfx, tgt, '', FRET_IK_CHAIN, True)
            _drive(c, arm, '*'.join(['ik_fret'] + names), ['ik_fret'] + names)
            _stiff_clavicle(arm, fside)
            tip_ok = True
            if FRET_FINGER_FIX:
                try:
                    correct_fret_fingers(arm, guitar, fside, extra['chord_track'], tgt, start_frame, scene_fps,
                                         end, log)
                except Exception as e:
                    log("  fret finger fix skipped (%s)" % e)
            if STRING_BENDS:
                try:
                    setup_string_bends(guitar, extra['chord_track'], start_frame, scene_fps, end, log)
                except Exception as e:
                    log("  string bends skipped (%s)" % e)
        except Exception as e:
            log("  fret tip IK failed (%s), using the hand offset instead" % e)
    if fh and not tip_ok:
        c = _ik(arm.pose.bones[fh], 'Fret IK' + sfx, hand_t, '', 3, True)
        _drive(c, arm, '*'.join(['ik_fret'] + names), ['ik_fret'] + names)
    if fh:
        if 'bone_target_pegs.mesh' in guitar.data.bones:
            c = _ik(arm.pose.bones[fh], 'Pegs IK' + sfx, guitar, 'bone_target_pegs.mesh', 3, False)
            _drive(c, arm, '*'.join(['ik_pegs'] + names), ['ik_pegs'] + names)
    pick_ok = False
    if sh and extra.get('strum_track') is not None and act is not None and \
            'bone_target_strum.mesh' in guitar.data.bones:
        # the game's way for every player: the pick (between thumb and index) is pinned to the spot the strum clips
        # key for it (bone_<side>-pick_strum under the guitar's strum target), not the hand bone dragged onto the
        # target (that put his palm on the strings and his fingers out over the neck)
        try:
            old = arm.pose.bones[sh].constraints.get('Strum IK' + sfx)
            if old is not None:
                arm.pose.bones[sh].constraints.remove(old)
            pkb, ptgt = setup_strum_pick(arm, guitar, sside, extra['strum_track'], coll, sfx, start_frame, scene_fps,
                                         end)
            c = _ik(arm.pose.bones[pkb], 'Strum IK' + sfx, ptgt, '', 4, False)
            _drive(c, arm, '*'.join(['1.0'] + names), names)
            pick_ok = True
            log("  hands: %s's pick pinned to the game's pick spot (bone_%s-pick_strum) on the strum target"
                % (sh, sside))
        except Exception as e:
            log("  strum pick pin failed (%s), using the soft pull" % e)
    if sh and not pick_ok and 'bone_target_strum.mesh' in guitar.data.bones:
        c = _ik(arm.pose.bones[sh], 'Strum IK' + sfx, guitar, 'bone_target_strum.mesh', 3, bool(lefty and acoustic))
        _drive(c, arm, '*'.join(['%.3f' % float(strum_pull)] + names), names)
    if twist:
        _autotwist(arm)
    if tip_ok:
        log("  hands: %s's finger point (bone_%s-tip) pinned to each chord's bone_%s-tip_fret spot on the neck, "
            "%s%s" % (fh, fside, fside, "pick pinned (above)" if pick_ok else "%s pulled to the strum spot (%.1f)" % (sh, strum_pull),
                      ", twist bones follow" if twist else ""))
    else:
        log("  hands: %s pinned to '%s' (offset %s), %s pulled to the strum spot (%.1f)%s"
            % (fh, hand_t.name, tuple(round(v, 3) for v in off), sh, strum_pull, ", twist bones follow" if twist else ""))



# ---------------------------------------------------------------- song audio
#   The songs exported from the .moggs as <song>.mp3 (D:\Music\mogg\ifeelfine.mp3 for songs/ifeelfine). Only the
#   exact name counts: stems (<song>_drums.mp3, _vocals ...) and other takes are left alone. The audio goes in the
#   Video Sequencer as a sound strip 6 frames after the start frame (frame 7 with the default start of 1: the offset
#   the exported audio needs to line up with the MIDI).
AUDIO_FOLDER = r"D:\Music\mogg"
AUDIO_FRAME = 7


def find_song_audio(folder, song, song_dir=None):
    if song_dir:                                    # next to the song's .mid counts too
        p = find_song_audio(song_dir, song)
        if p:
            return p
    if not folder or not os.path.isdir(folder):
        return None
    want = song.lower()
    for ext in ('.mp3', '.ogg', '.wav', '.flac'):
        for f in os.listdir(folder):
            if f.lower() == want + ext:
                return os.path.join(folder, f)
    return None


def add_song_audio(scene, song, folder, frame, log, song_dir=None):
    path = find_song_audio(folder, song, song_dir)
    if not path:
        log("  audio: no %s.mp3 next to the song's .mid or in %s, none added" % (song, folder)); return None
    se = scene.sequence_editor or scene.sequence_editor_create()
    strips = getattr(se, 'strips', None)
    if strips is None:
        strips = se.sequences           # Blender 4.x
    norm = os.path.normcase(os.path.abspath(path))
    for st in list(getattr(se, 'strips_all', None) or getattr(se, 'sequences_all', [])):
        if st.type == 'SOUND' and st.sound and os.path.normcase(os.path.abspath(bpy.path.abspath(st.sound.filepath))) == norm:
            if int(st.frame_start) != int(frame):
                st.frame_start = frame
            log("  audio: %s already in the sequencer (at frame %d)" % (os.path.basename(path), frame))
            return st
    used = {st.channel for st in strips}
    ch = next(c for c in range(1, 128) if c not in used)
    st = strips.new_sound(name=song, filepath=path, channel=ch, frame_start=int(frame))
    try:
        scene.sync_mode = 'AUDIO_SYNC'   # play back in time with the song (drops frames instead of drifting)
    except Exception:
        pass
    log("  audio: %s at frame %d (sequencer channel %d)" % (os.path.basename(path), frame, ch))
    return st


# ---------------------------------------------------------------- drumsticks
#   The game's own drum_L-stick / drum_R-stick meshes (char/rigging/gen/drum.milo_xbox), modelled in the space of
#   Ringo's bone_<side>-stick (the stick runs along Z, its tip where STICK_TIP says). Each mesh is parented to its stick
#   bone so it follows the stick clips and the stick IK exactly.
STICK_FBX = 'drumsticks.fbx'
STICK_MESH = {'L': 'drum_L-stick', 'R': 'drum_R-stick'}


def find_stick_fbx(game_root=None):
    here = os.path.dirname(os.path.abspath(__file__))
    for d in [here] + ([game_root, os.path.join(game_root, 'char', 'rigging', 'gen')] if game_root else []):
        p = os.path.join(d, STICK_FBX)
        if os.path.exists(p):
            return p
    return None


def has_drumsticks(arm):
    return any(o.type == 'MESH' and o.parent is arm and o.parent_type == 'BONE' and o.parent_bone.endswith('-stick.mesh')
               for o in bpy.data.objects)


def _pin_stick(arm, coll, o, side, stick, local):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    coll.objects.link(o)
    o.parent = arm
    o.parent_type = 'BONE'
    o.parent_bone = stick
    # bone parenting hangs a child off the bone's tail: undo that, so the mesh sits in the bone's own space
    o.matrix_parent_inverse = Matrix.Translation((0.0, -arm.data.bones[stick].length, 0.0))
    o.matrix_basis = local
    o.name = '%s_%s-stick' % (arm.name.split('_')[0], side)


def attach_drumsticks(arm, coll, log, game_root=None):
    """put the game's drumsticks in Ringo's hands: each pinned onto his bone_<side>-stick"""
    mi = milo_tool('mesh_importer')
    src = os.path.join(game_root or '', 'char', 'rigging', 'gen', 'drum.milo_xbox')
    if mi is not None and os.path.exists(src):
        got = []
        for n, ch, M, _, _ in (read_milo_set(src) or {}).get('meshes', ()):
            side = next((sd for sd, nm in STICK_MESH.items() if n == nm + '.mesh'), None)
            stick = find_bone(arm, 'bone_%s-stick' % side) if side else None
            if not stick:
                continue
            try:
                md = mi.parse_mesh_entry(ch, n)
                lx = md.get('local_xfm') or [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
                o = mi.build_mesh_object(bpy.context, md, None, 'drum.milo_xbox')
            except Exception as e:
                log("  drumsticks: %s not read (%s)" % (n, e)); continue
            _pin_stick(arm, coll, o, side, stick, _xfm_matrix([float(x) for x in lx])); got.append(o)
            mat = bpy.data.materials.get('TBRB drumstick') or bpy.data.materials.new('TBRB drumstick')
            mat.use_nodes = True; mat.diffuse_color = (0.72, 0.52, 0.30, 1.0)
            b = next((x for x in mat.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'), None)
            if b:
                b.inputs['Base Color'].default_value = (0.72, 0.52, 0.30, 1.0)      # (the game's have no texture: plain wood)
                b.inputs['Roughness'].default_value = 0.6
            o.data.materials.clear(); o.data.materials.append(mat)
        if got:
            log("  drumsticks: %s on %s" % (", ".join("%s -> %s" % (o.name, o.parent_bone) for o in got), arm.name))
            return got
    path = find_stick_fbx(game_root)
    if not path:
        log("  drumsticks: char/rigging/gen/drum.milo_xbox not found in the game folder, none added"); return []
    if not hasattr(bpy.ops.import_scene, 'fbx'):
        log("  drumsticks: the FBX importer add-on is off"); return []
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    done = []
    for o in new:
        side = next((sd for sd, nm in STICK_MESH.items() if o.name.startswith(nm)), None)
        stick = find_bone(arm, 'bone_%s-stick' % side) if side else None
        if o.type != 'MESH' or not stick:
            bpy.data.objects.remove(o); continue
        _pin_stick(arm, coll, o, side, stick, o.matrix_world.copy())  # the FBX's own scale, in the stick bone's space
        for m in o.data.materials:
            if m and m.node_tree:
                bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
                if bsdf and not bsdf.inputs['Base Color'].is_linked:
                    bsdf.inputs['Base Color'].default_value = (0.72, 0.52, 0.30, 1.0)   # no texture in the FBX: plain wood
        done.append(o)
    log("  drumsticks: %s on %s" % (", ".join("%s -> %s" % (o.name, o.parent_bone) for o in done) or "none", arm.name))
    return done


def find_kit(arm):
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and o is not arm and 'bone_drumbase.mesh' in o.data.bones:
            if bpy.context.scene in o.users_scene:
                return o
    return None


def attach_kit(arm, kit):
    """put the kit on the drummer's origin (the game builds both around the same spot) and parent it to him"""
    top = kit
    while top.parent is not None and top.parent is not arm:
        top = top.parent
    rel = top.matrix_world.inverted() @ kit.matrix_world
    new_world = arm.matrix_world @ rel.inverted()
    top.parent = arm
    top.parent_type = 'OBJECT'
    top.matrix_parent_inverse = arm.matrix_world.inverted()
    top.matrix_world = new_world



def _small_bone(arm, name, parent, point, along):
    """a 0.02-long helper bone under `parent` whose TAIL sits on `point` (armature space)"""
    if name in arm.data.bones and arm.data.bones[name].length <= 0.05:
        return name
    view = bpy.context.view_layer
    prev_active = view.objects.active; prev_mode = arm.mode
    view.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        eb = arm.data.edit_bones
        b = eb.get(name) or eb.new(name)
        b.head = point - along.normalized() * 0.02
        b.tail = point
        b.parent = eb[parent]
        b.use_deform = False
    finally:
        bpy.ops.object.mode_set(mode='POSE' if prev_mode == 'POSE' else 'OBJECT')
        view.objects.active = prev_active
    return name


MIC_LEAN = True
MIC_STANDOFF = 1.2        # inches: the mouth stops this far in front of the mic head (the game's target radius ~0.5)
MIC_REACH = 40.0          # inches: a mic further than this from his spot isn't his
MIC_LEAN_STIFF = {'bone_spine1.mesh': 0.8, 'bone_spine2.mesh': 0.6, 'bone_spine3.mesh': 0.4, 'bone_neck.mesh': 0.1}


def _mic_head(holder):
    """world point of the mic capsule (the mesh that isn't the stand) of a venue mic"""
    best = None
    for c in holder.children:
        if c.type != 'MESH' or 'stand' in c.name.lower() or c.name.lower().startswith('object'):
            continue
        ps = [c.matrix_world @ v.co for v in c.data.vertices]
        if ps:
            best = sum(ps, Vector()) / len(ps)
    return best


def pts_val(keys, f):
    """value of a (frame, value) key list at frame f, linear between keys"""
    prev = None
    for k in keys:
        if k[0] >= f:
            if prev is None or k[0] == prev[0]:
                return max(0.0, min(1.0, k[1]))
            t = (f - prev[0]) / (k[0] - prev[0])
            return max(0.0, min(1.0, prev[1] + (k[1] - prev[1]) * t))
        prev = k
    return max(0.0, min(1.0, keys[-1][1])) if keys else 0.0


def setup_mic_lean(arm, member, song_dir, song, start_frame, fps, end, log):
    """the game's mic.ikhead (CharIKHead: head bone_head_nod, spine from bone_spine1): while he sings he leans his
    mouth into his mic. Weight = the song's sing_<member> track (song.anim), target = the nearest venue mic."""
    mics = [o for o in bpy.context.scene.objects if o.get('tbrb_venue_mic')]
    if not mics:
        return
    B = arm.data.bones
    if 'bone_head_nod.mesh' not in B or 'bone_liptop_mid.mesh' not in B:
        log("  mic lean: no head_nod / lip bones on %s" % arm.name)
        return
    try:
        body = milo_unpack(open(song_file(song_dir, song, song + '.milo_xbox'), 'rb').read())
    except Exception:
        return
    keys = read_prop_keys(body, 'sing_' + member)
    if not keys or max(v for f, v in keys) <= 0.01:
        log("  mic lean: he doesn't sing in this song")
        return
    mouth_l = ((B['bone_liptop_mid.mesh'].head_local + B['bone_lowlip_mid.mesh'].head_local) / 2
               if 'bone_lowlip_mid.mesh' in B else B['bone_liptop_mid.mesh'].head_local)
    # every venue mic: its capsule in the holder's own space, and the holder per setup switch
    heads = []
    for h in mics:
        hp = _mic_head(h)
        if hp is None:
            continue
        loc = h.matrix_world.inverted() @ hp
        sw = list(h.get('tbrb_switches') or [])
        per = [(sw[k], _holder_matrix(sw[k + 1:k + 13])) for k in range(0, len(sw), 13)] or [(0.0, h.matrix_world.copy())]
        heads.append((h, loc, per))
    hs = list(arm.get('tbrb_homes') or [])
    if hs:
        segs = [(hs[k], Matrix.Translation(hs[k + 1:k + 4]) @ Matrix.Rotation(hs[k + 4], 4, 'Z'))
                for k in range(0, len(hs), 5)]
    else:
        segs = [(0.0, arm.matrix_world.copy())]

    def at(per, f):
        cur = per[0][1]
        for f0, M in per:
            if f0 <= f + 1e-6:
                cur = M
        return cur
    picks = []          # per setup segment: (frame, target point or None, mic name, distance)
    for f0, AM in segs:
        mw = AM @ mouth_l
        best = None
        for h, loc, per in heads:
            hp = at(per, f0) @ loc
            d = (Vector((hp.x, hp.y)) - Vector((AM.translation.x, AM.translation.y))).length
            if d <= MIC_REACH and abs(hp.z - mw.z) < 30.0 and (best is None or d < best[0]):
                toward = Vector((mw.x - hp.x, mw.y - hp.y, 0.0))
                toward = toward.normalized() if toward.length > 1e-4 else Vector((0, 0, 0))
                best = (d, h.name, hp + toward * MIC_STANDOFF)
        picks.append((f0, best[2] if best else None, best[1] if best else None, best[0] if best else 0.0))
    if not any(pk[1] for pk in picks):
        log("  mic lean: no mic near his spot")
        return
    first = next(pk for pk in picks if pk[1] is not None)
    tname = '%s mic target' % arm.name
    tgt = bpy.data.objects.get(tname)
    if tgt is None:
        tgt = bpy.data.objects.new(tname, None)
        (arm.users_collection[0] if arm.users_collection else bpy.context.scene.collection).objects.link(tgt)
        tgt.empty_display_type = 'SPHERE'; tgt.empty_display_size = 0.6
    tgt.parent = None
    if tgt.animation_data:
        tgt.animation_data_clear()
    tgt.location = first[1]
    if len(picks) > 1:
        for f0, pt, nm, d in picks:
            tgt.location = pt if pt is not None else first[1]
            tgt.keyframe_insert('location', frame=start_frame + f0, group='Mic')
        _set_constant(tgt)
    hp = first[1]
    mouth_w = segs[0][1] @ mouth_l
    d = first[3]
    holder = bpy.data.objects.get(first[2])
    fwd = (segs[0][1].inverted().to_3x3() @ (hp - mouth_w))
    helper = _small_bone(arm, 'bone_mouth_mic.mesh', 'bone_head_nod.mesh', mouth_l,
                         fwd if fwd.length > 1e-4 else Vector((0, 1, 0)))
    pb = arm.pose.bones[helper]
    c = pb.constraints.get('Mic lean') or pb.constraints.new('IK')
    c.name = 'Mic lean'; c.target = tgt; c.chain_count = 6; c.use_tail = True
    c.use_rotation = False; c.use_stretch = False
    for bn, st in MIC_LEAN_STIFF.items():
        if bn in arm.pose.bones:
            q = arm.pose.bones[bn]
            q.ik_stiffness_x = q.ik_stiffness_y = q.ik_stiffness_z = st
    # influence = the game's sing weight
    if arm.animation_data is None:
        arm.animation_data_create()
    act = arm.animation_data.action
    path = 'pose.bones["%s"].constraints["Mic lean"].influence' % helper
    fc = None
    for f_ in _act_fcurves(act):
        if f_.data_path == path:
            fc = f_
    if fc is None:
        fc = new_fcurve(act, arm, path, 0, 'Mic lean')
    fc.keyframe_points.clear()
    def has_mic(f):
        cur = picks[0][1]
        for f0, pt, nm, dd in picks:
            if f0 <= f + 1e-6:
                cur = pt
        return cur is not None
    pts = [(start_frame + f, max(0.0, min(1.0, v)) if has_mic(f) else 0.0) for f, v in keys if f <= end * fps + 1]
    for f0, pt, nm, dd in picks[1:]:          # a switch onto / off a mic cuts the lean in or out
        if f0 <= end * fps + 1:
            pts.append((start_frame + f0, 0.0 if pt is None else pts_val(keys, f0)))
    pts = sorted(dict(pts).items())
    if not pts:
        pts = [(start_frame, 0.0)]
    if pts[0][0] > start_frame:
        pts.insert(0, (start_frame, 0.0))
    fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [x for q in pts for x in q])
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
    fc.update()
    if len(picks) > 1:
        log("  mic lean: follows the setup switches: %s" % ', '.join(
            '%s @%.1fs' % (nm or 'no mic', f0 / 30.0) for f0, pt, nm, dd in picks))
    log("  mic lean: leans into %s while singing (the game's sing_%s track, %d keys, peak %.1f; mic %.0f in from "
        "his spot)" % (holder.name, member, len(keys), max(v for f, v in keys), d))


def _fk(arm, keys, bone_name, fi, cache):
    """armature-space matrix of a bone at baked frame fi (FK from the baked keys, constraints ignored)"""
    k = (bone_name, fi)
    if k in cache:
        return cache[k]
    b = arm.data.bones[bone_name]
    rl = rest_local(b)
    v = keys.get(bone_name)
    v = v[fi] if v else None
    basis = (Matrix.Translation(v[0]) @ v[1].to_matrix().to_4x4()) if v else Matrix()
    m = rl @ basis
    if b.parent:
        m = _fk(arm, keys, b.parent.name, fi, cache) @ m
    cache[k] = m
    return m


KIT_TARGETS = {'snare': 'bone_target_snare.mesh', 'hihat': 'bone_target_hihat.mesh', 'ride': 'bone_target_ride.mesh',
               'crash_l': 'bone_target_L-cymbal.mesh', 'crash_r': 'bone_target_R-cymbal.mesh',
               'tom_l': 'bone_target_L-tom.mesh', 'tom_r': 'bone_target_R-tom.mesh',
               'floortom': 'bone_target_floor_tom.mesh'}
STICK_TIP = {'R': (0.0, 0.0, 11.47), 'L': (0.0, 0.0, -11.39)}   # bone_<side>-tip in bone_<side>-stick (stick clips)


def _beats_between(tempo, t0, t1):
    """beats between two song times, through the tempo map [(sec, bpm)]"""
    if not tempo:
        return (t1 - t0) * 2.0
    out = 0.0
    for k, (ts, bpm) in enumerate(tempo):
        te = tempo[k + 1][0] if k + 1 < len(tempo) else 1e18
        lo, hi = max(t0, ts), min(t1, te)
        if hi > lo:
            out += (hi - lo) * bpm / 60.0
    return out


def _parser_events(notes, allowed):
    """the notes one game MidiParser sees, in order, with the space before / after each (seconds, to the nearest other
    time on that parser - 'compress' merges notes on the same time) and the previous / next note value"""
    ev = sorted((s, n) for s, e, n, v in notes if n in allowed)
    times = sorted({round(s, 4) for s, n in ev})
    out = []
    for i, (s, n) in enumerate(ev):
        k = bisect.bisect_left(times, round(s, 4))
        before = s - times[k - 1] if k > 0 else 1e9
        after = times[k + 1] - s if k + 1 < len(times) else 1e9
        prev = ev[i - 1] if i > 0 else None
        nxt = ev[i + 1] if i + 1 < len(ev) else None
        out.append((s, n, before, after, prev, nxt))
    return out


def game_hand_clips(notes, hand, tempo=None):
    """[(time, note, clip group)] for one hand, the way drums_right_hand / drums_left_hand pick them"""
    out = []
    fig8 = fig8_left = False

    def sp(b, a, x, y):
        return b >= x and a >= y

    def five(p, b, a):      # big / norm / tap / tap (room after) / hover
        if sp(b, a, BIG_SPACE, BIG_SPACE):
            return p + '_big'
        if sp(b, a, NORM_SPACE, NORM_SPACE):
            return p
        if sp(b, a, TAP_SPACE, TAP_SPACE) or a >= BIG_SPACE:
            return p + '_tap'
        return p + '_hover'
    for s, n, b, a, prev, nxt in _parser_events(notes, HAND_ALLOWED[hand]):
        pv = prev[1] if prev else None
        nv = nxt[1] if nxt else None
        delta = _beats_between(tempo, prev[0], s) if prev else 1e9
        g = None
        if n in CHOKE_NOTES:
            g = CHOKE_NOTES[n][2] + '_grab'
        elif hand == 'R':
            if n in (27, 42, 47, 49, 51):
                g = five(HAND_NOTES['R'][n], b, a)
            elif n == 31:
                if fig8:
                    if fig8_left:
                        if nv == 31:
                            fig8_left = False; g = 'fig8_l'
                        else:
                            fig8 = False; g = 'fig8_return'
                    else:
                        fig8_left = True
                        if nv == 31:
                            g = 'fig8_r'
                        else:
                            fig8 = False; g = 'fig8_return'
                elif a < BIG_SPACE and nv == 31:
                    fig8 = True; fig8_left = False; g = 'fig8_l'
                elif sp(b, a, NORM_SPACE, NORM_SPACE):
                    g = 'hihat'
                elif sp(b, a, TAP_SPACE, TAP_SPACE) or a >= BIG_SPACE:
                    g = 'hihat_tap'
                else:
                    g = 'hihat_hover'
            elif n in (36, 38):
                c = 'crash_l' if n == 36 else 'crash_r'
                other = 38 if n == 36 else 36
                if pv == other and delta <= 1 and sp(b, a, TAP_SPACE, TAP_SPACE):
                    g = c + '_side'
                elif pv == other and delta <= 1:
                    g = c + '_hover'
                elif sp(b, a, BIG_SPACE, BIG_SPACE):
                    g = c + '_big'
                elif sp(b, a, TAP_SPACE, TAP_SPACE) or a >= BIG_SPACE:
                    g = c + '_soft'
                else:
                    g = c + '_hover'
            elif n in (37, 39):
                c = 'crash_l' if n == 37 else 'crash_r'
                if sp(b, a, NORM_SPACE, NORM_SPACE):
                    g = c
                elif sp(b, a, TAP_SPACE, TAP_SPACE):
                    g = c + '_soft'
                elif a >= BIG_SPACE:
                    g = c if n == 37 else c + '_soft'
                else:
                    g = c + '_hover'
        else:
            if n in (26, 46, 48, 50):
                g = five(HAND_NOTES['L'][n], b, a)
            elif n == 30:
                if sp(b, a, NORM_SPACE, NORM_SPACE):
                    g = 'hihat'
                elif sp(b, a, TAP_SPACE, TAP_SPACE) or a >= BIG_SPACE:
                    g = 'hihat_tap'
                else:
                    g = 'hihat_hover'
            elif n == 34:
                if sp(b, a, BIG_SPACE, BIG_SPACE):
                    g = 'crash_l_big'
                elif sp(b, a, TAP_SPACE, TAP_SPACE) or a >= BIG_SPACE:
                    g = 'crash_l_soft'
                else:
                    g = 'crash_l_hover'
            elif n == 35:
                g = 'crash_l' if (sp(b, a, TAP_SPACE, TAP_SPACE) or a >= BIG_SPACE) else 'crash_l_hover'
        if g:
            out.append((s, n, g))
    return out


KIT_ALLOWED = {'snare': (26, 27), 'tom_l': (46, 47), 'tom_r': (48, 49), 'floortom': (50, 51),
               'crash_l': (34, 35, 36, 37, 38, 41), 'crash_r': (36, 38, 39, 40), 'ride': (42,), 'kick': (24,)}


def game_kit_clips(notes, tempo=None):
    """{piece: [(time, clip group)]}: the kit's own reactions (drums_snare / _left_tom / ... / _left_crash / ...).
    The hi-hat is done apart (its open / closed state, drums_hihat)."""
    out = {}
    for piece, allowed in KIT_ALLOWED.items():
        hs = []
        for s, n, b, a, prev, nxt in _parser_events(notes, allowed):
            pv = prev[1] if prev else None
            delta = _beats_between(tempo, prev[0], s) if prev else 1e9
            norm = b >= NORM_SPACE and a >= NORM_SPACE
            g = None
            if piece in ('snare', 'tom_l', 'tom_r', 'floortom'):
                g = 'hit_big' if (b >= BIG_SPACE and a >= BIG_SPACE) else ('hit_norm' if norm else 'hit_tap')
            elif piece == 'ride':
                g = 'hit_tap'
            elif piece == 'kick':
                g = 'kick'
            elif (piece, n) in (('crash_l', 41), ('crash_r', 40)):
                g = 'hit_grab'
            elif (piece, n) in (('crash_l', 36), ('crash_r', 38)):
                other = 38 if n == 36 else 36
                if pv == other and delta <= 1 and b >= TAP_SPACE and a >= TAP_SPACE:
                    g = 'hit_side'
                elif pv == other and delta <= 1:
                    g = 'hit_side_fast'
                else:
                    g = 'hit_big' if norm else 'hit_norm'
            elif (piece, n) == ('crash_l', 34):
                g = 'hit_big' if norm else 'hit_norm'
            elif (piece, n) in (('crash_l', 35), ('crash_l', 37)):
                g = 'hit_norm' if norm else 'hit_tap'
            elif (piece, n) == ('crash_r', 39):
                g = 'hit_big' if (b >= BIG_SPACE and a >= BIG_SPACE) else ('hit_norm' if norm else 'hit_tap')
            if g:
                hs.append((s, g))
        if hs:
            out[piece] = hs
    return out


def cymbal_grabs(notes, auto=False):
    """[(time, grabbing hand, cymbal)]: the chart's grab notes (40 / 41) only - the game never grabs on its own"""
    return sorted((s + CHOKE_DELAY, GRAB_NOTES[n][0], GRAB_NOTES[n][1]) for s, e, n, v in notes if n in GRAB_NOTES)


def choke_hits(notes):
    """[(time, hitting hand, cymbal)]: the hit part of each grab note (the right stick, in the game's clips)"""
    return [(s, CHOKE_NOTES[n][0], CHOKE_NOTES[n][2]) for s, e, n, v in notes if n in CHOKE_NOTES]


def stick_hits(notes, grabs=None):
    """(time, hand, piece) of every stick hit; cymbal grabs come in as '<cymbal>_grab' on the grabbing hand"""
    out = [(s, DRUM_NOTES[n][0], DRUM_NOTES[n][1]) for s, e, n, v in notes if n in DRUM_NOTES]
    out += choke_hits(notes)
    out += [(g, hand, cym + '_grab') for g, hand, cym in (grabs if grabs is not None else cymbal_grabs(notes))]
    return sorted(out)


def fit_kit_offset(arm, kit, keys, hits, start_frame, scene_fps, nframes):
    """where the kit has to sit, in the kit's axes: from Ringo's toe joints against the pedal toe spots (the
    steadiest contact); falls back to stick tips against the drum targets"""
    ds = [[], [], []]
    cache = {}
    for side, spot in PEDAL_SPOTS:
        ank, local = toe_point(arm, side)
        if not ank or spot not in kit.data.bones:
            continue
        for fi in range(0, nframes, max(1, int(scene_fps // 2))):
            p = _fk(arm, keys, ank, fi, cache) @ local
            d = p - kit.data.bones[spot].head_local
            for i in range(3):
                ds[i].append(d[i])
            if len(cache) > 4000:
                cache.clear()
    if ds[0]:
        return Vector([sorted(x)[len(x) // 2] for x in ds]), len(ds[0])
    cache = {}
    for s, hand, piece in hits:
        fi = int(round(s * scene_fps))
        stick = find_bone(arm, 'bone_%s-stick' % hand)
        tb = KIT_TARGETS.get(piece)
        if not stick or not tb or tb not in kit.data.bones or fi >= nframes:
            continue
        tip = _fk(arm, keys, stick, fi, cache) @ Vector(STICK_TIP[hand])
        d = tip - kit.data.bones[tb].head_local
        for i in range(3):
            ds[i].append(d[i])
        if len(cache) > 4000:
            cache.clear()
    if not ds[0]:
        return Vector(), 0
    med = Vector([sorted(x)[len(x) // 2] for x in ds])
    return med, len(ds[0])


def fit_kit_to_sticks(arm, kit, keys, hits, scene_fps, nframes, start, log=None):
    """move the kit (from `start`, the feet fit) until the stick clips' own hits land on the drum heads / cymbals:
    each hit's clip tip is projected onto its piece's surface (inside the rim) and the kit shifts by the median of
    what's left, until it settles. The feet stay on the pedals through the pedal IK."""
    surfaces = {}
    for _, _, piece in hits:
        if piece not in surfaces:
            try:
                surfaces[piece] = piece_surface(kit, piece)
            except Exception:
                surfaces[piece] = None
    cache = {}
    tips = []
    for t, hand, piece in hits:
        sf = surfaces.get(piece)
        stick = find_bone(arm, 'bone_%s-stick' % hand)
        fi = int(round(t * scene_fps))
        if sf is None or not stick or fi >= nframes:
            continue
        tips.append((_fk(arm, keys, stick, fi, cache) @ Vector(STICK_TIP[hand]), sf))
        if len(cache) > 6000:
            cache.clear()
    if len(tips) < 8:
        return start, 0, None
    off = start.copy()

    def corrections(off):
        out = []
        for p, (centre, n, rad) in tips:
            q0 = p - off
            q = q0 - n * (q0 - centre).dot(n)
            r = q - centre
            if r.length > rad * SURFACE_RIM:
                q = centre + r * (rad * SURFACE_RIM / r.length)
            out.append(q - q0)
        return out
    for _ in range(60):
        cs = corrections(off)
        med = Vector([sorted(c[i] for c in cs)[len(cs) // 2] for i in range(3)])
        off -= med * 0.8
        if med.length < 0.02:
            break
    cs = sorted(c.length for c in corrections(off))
    return off, len(tips), cs[len(cs) // 2]


STOOL_BONE = 'bone_stool.mesh'


def unsplit_stool(kit, log=None):
    """undo 1.20's separate stool bone: its vertices go back on bone_drumbase and the bone is removed, so the whole
    kit moves as one piece again"""
    if STOOL_BONE not in kit.data.bones:
        return
    n = 0
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        sg = o.vertex_groups.get(STOOL_BONE)
        if not sg:
            continue
        base = o.vertex_groups.get('bone_drumbase.mesh') or o.vertex_groups.new(name='bone_drumbase.mesh')
        for v in o.data.vertices:
            for q in v.groups:
                if q.group == sg.index:
                    base.add([v.index], q.weight, 'ADD'); n += 1
        o.vertex_groups.remove(sg)
    view = bpy.context.view_layer
    prev = view.objects.active
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    view.objects.active = kit
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        eb = kit.data.edit_bones.get(STOOL_BONE)
        if eb:
            kit.data.edit_bones.remove(eb)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
        view.objects.active = prev
    if log:
        log("  kit: stool back on the kit (%d vertices), it moves with the whole kit again" % n)


def rig_kit_meshes(kit, scene):
    """kit meshes weighted to kit bones but not hooked up: give them an Armature modifier and parent them to the kit"""
    kb = set(b.name for b in kit.data.bones)
    n = 0
    for o in scene.objects:
        if o.type != 'MESH' or not o.vertex_groups or not any(g.name in kb for g in o.vertex_groups):
            continue
        if any(m.type == 'ARMATURE' and m.object for m in o.modifiers):
            continue
        m = o.modifiers.new('Armature', 'ARMATURE'); m.object = kit
        o.parent = kit; o.parent_type = 'OBJECT'
        o.matrix_parent_inverse = Matrix(); o.matrix_basis = Matrix()
        n += 1
    return n


def place_kit(arm, kit, offset):
    """kit armature at the drummer's origin + offset (same axes), parented to him"""
    top = kit
    while top.parent is not None and top.parent is not arm:
        top = top.parent
    rel = top.matrix_world.inverted() @ kit.matrix_world
    top.parent = arm
    top.parent_type = 'OBJECT'
    top.matrix_parent_inverse = Matrix()
    top.matrix_basis = Matrix.Translation(offset) @ rel.inverted()


TOM_PIECES = ('tom_l', 'tom_r', 'floortom')
TOM_SHAKE = {'tom_l': 'bone_L-tom_shake.mesh', 'tom_r': 'bone_R-tom_shake.mesh', 'floortom': 'bone_floortom_shake.mesh'}


def drum_head_center(kit, shake, target):
    """(point, normal) of the drum head nearest the game's target, in the kit armature's space: the kit meshes'
    vertices weighted to the drum's shake bone, the drum axis from their spread (a drum is wider than it is deep, so
    the axis is the direction they spread least), the head at the end of the axis on the target's side.
    None if the drum can't be read (too few vertices, or as wide as it is deep)."""
    inv = kit.matrix_world.inverted()
    P = []
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        if not (o.parent is kit or any(m.type == 'ARMATURE' and m.object is kit for m in o.modifiers)):
            continue
        g = o.vertex_groups.get(shake)
        if not g:
            continue
        gi = g.index
        M = inv @ o.matrix_world
        P += [M @ v.co for v in o.data.vertices if any(x.group == gi and x.weight > 0.5 for x in v.groups)]
    if len(P) < 30:
        return None
    try:
        import numpy as np
    except ImportError:
        return None
    A = np.array([tuple(p) for p in P])
    c = A.mean(0)
    w, V = np.linalg.eigh(np.cov((A - c).T))
    if w[0] > 0.8 * w[1]:
        # as deep as it is wide (big floor toms): take the head as flat, at the target's height over the centre
        cc = Vector(tuple(c))
        return Vector((cc.x, cc.y, target.z)), Vector((0, 0, 1))
    ax = V[:, 0]
    if np.dot(np.array(tuple(target)) - c, ax) < 0:
        ax = -ax
    top = float(np.percentile((A - c) @ ax, 98))
    return Vector(tuple(c + ax * top)), Vector(tuple(ax))


def tom_hit_bone(kit, piece, tb, depth):
    """a helper bone on the kit where the stick should land on a tom: from the game's target (on the near rim)
    `depth` of the way to the head's centre. Returns the bone name, or tb when the head can't be found."""
    shake = TOM_SHAKE.get(piece)
    if not shake or shake not in kit.data.bones or depth <= 0:
        return tb
    T = kit.data.bones[tb].head_local.copy()
    r = drum_head_center(kit, shake, T)
    if r is None:
        return tb
    hc, nrm = r
    pt = T + (hc - T) * depth
    name = 'bone_hit_%s.mesh' % piece
    if name in kit.data.bones:   # rebuild it: the depth may have changed
        view = bpy.context.view_layer
        prev = view.objects.active; pm = kit.mode
        view.objects.active = kit
        bpy.ops.object.mode_set(mode='EDIT')
        try:
            eb = kit.data.edit_bones
            b = eb[name]; b.tail = pt; b.head = pt - nrm.normalized() * 0.02; b.parent = eb[tb]
        finally:
            bpy.ops.object.mode_set(mode='POSE' if pm == 'POSE' else 'OBJECT')
            view.objects.active = prev
        return name
    return _small_bone(kit, name, tb, pt, nrm)


PIECE_SURFACE = {   # the kit bone the piece's mesh is skinned to: its top surface is where a stick can land
    'snare': 'bone_snare_shake.mesh', 'tom_l': 'bone_L-tom_shake.mesh', 'tom_r': 'bone_R-tom_shake.mesh',
    'floortom': 'bone_floortom_shake.mesh', 'hihat': 'bone_hihat_rot.mesh', 'crash_l': 'bone_L-cymbal.mesh',
    'crash_r': 'bone_R-cymbal.mesh', 'ride': 'bone_ride.mesh'}
SURFACE_RIM = 0.8     # stay inside this much of the head / cymbal radius
LEAN_STIFFNESS = (('*-hand', 0.5), ('*-foreArm', 0.75), ('*-upperArm', 0.45), ('*-clavicle', 0.5),
                  ('spine3', 0.3), ('spine2', 0.3), ('spine1', 0.45))  # IK stiffness while reaching: the arm
#                       still does most of it, the spine bends / turns a bit (like the game's Come Together fills)
LEAN_FROM = 1.0       # inches short of a straight arm where his body starts to give (ragdoll pull)
LEAN_RAMP = 4.0       # ...and fully helping this much further
LEAN_EASE = 0.4       # seconds to ease into / out of a lean around such a hit
LEAN_HOLD = 0.45      # seconds: leans this close together merge, so he stays turned through a fill
MAX_CONTACT = 40.0    # inches (the hand always gets there; the body helps when it's far): the most a hit is pushed; a drum further from the clip than that gets a near hit
#                       with the arm still bent, never a straightened arm
DEBUG_CONTACT = {}
CONTACT_REST = 1.6    # seconds without a hit: the contact IK lets go until the next hit


def piece_surface(kit, piece):
    """(centre, normal, radius) of the surface the stick hits on a kit piece, in the kit armature's space, from the
    kit mesh's vertices skinned to that piece's bone (a cymbal: its top; a drum: the head on top of its axis)."""
    bone = PIECE_SURFACE.get(piece)
    tb = KIT_TARGETS.get(piece)
    if not bone or bone not in kit.data.bones:
        return None
    try:
        import numpy as np
    except ImportError:
        return None
    inv = kit.matrix_world.inverted()
    P = []
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or not (o.parent is kit or any(m.type == 'ARMATURE' and m.object is kit for m in o.modifiers)):
            continue
        g = o.vertex_groups.get(bone)
        if not g:
            continue
        gi = g.index
        M = inv @ o.matrix_world
        P += [tuple(M @ v.co) for v in o.data.vertices if any(x.group == gi and x.weight > 0.5 for x in v.groups)]
    if len(P) < 20:
        return None
    A = np.array(P); c = A.mean(0)
    w, V = np.linalg.eigh(np.cov((A - c).T))
    up = np.array([0.0, 0.0, 1.0])
    n = V[:, 0] if w[0] < 0.8 * w[1] else up          # as deep as it is wide (big floor tom): take the head as flat
    ref = (np.array(tuple(kit.data.bones[tb].head_local)) - c) if tb and tb in kit.data.bones else up
    if np.dot(n, ref) < 0 or (np.dot(n, up) < -0.2 and np.dot(ref, up) >= 0):
        n = -n
    d = (A - c) @ n
    top = float(np.percentile(d, 98))
    centre = c + n * top
    radial = (A - c) - np.outer(d, n)
    rad = float(np.percentile(np.linalg.norm(radial, axis=1), 90))
    return Vector(tuple(centre)), Vector(tuple(n)).normalized(), rad


def smooth_reach(reach, fps):
    """hold the lean through a fill: a moving max over LEAN_HOLD (bridges the gaps between far hits), then a moving
    average over ~0.3 s (no steps)"""
    if not reach:
        return reach
    fr = sorted(reach)
    vals = [reach[f] for f in fr]
    hold = max(1, int(LEAN_HOLD * fps * 0.5))
    mx = [max(vals[max(0, i - hold):i + hold + 1]) for i in range(len(vals))]
    avg = max(1, int(0.15 * fps))
    sm = []
    for i in range(len(mx)):
        win = mx[max(0, i - avg):i + avg + 1]
        sm.append(sum(win) / len(win))
    return dict(zip(fr, sm))


TIP_SUFFIX = {'snare': 'snare', 'hihat': 'hihat', 'ride': 'ride', 'crash_l': 'L-cymbal', 'crash_r': 'R-cymbal',
              'tom_l': 'L-tom', 'tom_r': 'R-tom', 'floortom': 'floor_tom'}
#   Every stick clip also keys bone_<hand>-tip_<piece>: where the stick tip is in the space of that piece's target bone
#   on the kit (bone_target_<piece>); at the clip's hit it sits on the target. The game puts the tip there on whatever
#   kit, so the hits land on the real drums and cymbals (grabs included).


GRAB_RUN_GAP = 2.0     # grabs this close together are one run: the clip plays through, offset eased grab to grab
GRAB_GAME_TIP = True   # the game's way (CharIKHand on the clips' bone_<hand>-tip_<piece> keys): the grabbing hand's
#                        stick tip follows the grab clip's own tip track on the cymbal's target bone, from the approach
#                        through the hold - his grip lands on this kit's cymbal wherever it sits (Girl's drum_shea left
#                        crash is 8 in higher than the clips were made for). False: the older edge-hold below
GRAB_HOLD = 1.0        # seconds after a grab note the contact stays on (the clip holds the edge ~0.15-0.95 s after it)
GRAB_SNAP_MAX = 10.0   # inches: the most a grab is shifted so his fingers meet the cymbal's rim at the clip's grip
GRAB_HAND_IK = True    # his hand is carried onto the cymbal's edge and held there through the grab (the grab clip
#                        still plays on his wrist and fingers; the stick tip is left alone). False: the clip as is

def setup_stick_contact(arm, kit, tipb, hand, hits, keys, act, start_frame, scene_fps, coll, surfaces, lean=True,
                        lean_from=LEAN_FROM, mocap=None, track=None):
    """The stick follows its hit clips exactly, and only gets pushed onto the piece it is hitting: at each hit the
    clip's own tip (FK from the baked keys) is projected onto that piece's surface (kept inside the rim), and the
    small difference eases from hit to hit. One empty per hand is keyed at  clip tip + that correction  and the tip
    IK holds onto it while he plays, so the arm keeps the clip's bend instead of being stretched to a fixed spot."""
    stick = find_bone(arm, 'bone_%s-stick' % hand)
    if not stick or not keys:
        return None, [], {}
    nf = len(next(iter(keys.values())))
    bpy.context.view_layer.update()
    to_arm = arm.matrix_world.inverted() @ kit.matrix_world
    rot = to_arm.to_3x3()
    tip_local = Vector(STICK_TIP[hand])
    cache = {}

    def fk_tip(fi):
        fi = max(0, min(nf - 1, fi))
        if len(cache) > 6000:
            cache.clear()
        return _fk(arm, keys, stick, fi, cache) @ tip_local
    surf = {}
    for _, piece in hits:
        if piece not in surf:
            sf = surfaces.get(piece)
            surf[piece] = None if sf is None else (to_arm @ sf[0], (rot @ sf[1]).normalized(), sf[2])
    tgtM = {}
    if track is not None:
        for piece, tb in KIT_TARGETS.items():
            if tb in kit.data.bones and piece in TIP_SUFFIX:
                tgtM[piece] = to_arm @ kit.data.bones[tb].matrix_local

    def game_tip(t):
        """the clips' own tip, placed on the kit through the targets they're keyed against (None: can't)"""
        if not tgtM:
            return None
        pose, w0 = track.at(t)
        if not pose or w0 <= 0:
            return None
        P = Vector(); W = 0.0
        for piece, w in track.pieces_at(t).items():
            base = piece[:-5] if piece.endswith('_grab') else piece
            v = pose.get('bone_%s-tip_%s' % (hand, TIP_SUFFIX.get(base, '')))
            if w <= 0 or base not in tgtM or not v or 'pos' not in v:
                continue
            P += (tgtM[base] @ Vector(v['pos'])) * w; W += w
        return P / W if W > 0 else None
    # cymbal grabs: the game's grab clip plays on his arm and his hand is held on the cymbal's edge (hand IK below);
    # the stick contact lets go around each grab (pulled onto the cymbal by the tips it looked like another hit)
    grabs = [(t, p) for t, p in hits if p.endswith('_grab')]
    if tgtM and GRAB_GAME_TIP:
        grab_t = {round(t, 4) for t, _ in grabs}    # grabs stay in as hits: game tips through the whole grab clip
        grabs = []
    else:
        grab_t = set()
        hits = [(t, p) for t, p in hits if not p.endswith('_grab')]
    times, offs, sizes = [], [], []
    for t, piece in sorted(hits):
        if tgtM:
            fi = int(round(t * scene_fps))
            if fi >= nf:
                break
            T = game_tip(t)
            if T is None:
                continue
            o = T - fk_tip(fi)
            times.append(t); offs.append(o); sizes.append(o.length)
            continue
        sf = surf.get(piece)
        if sf is None:
            continue
        fi = int(round(t * scene_fps))
        if fi >= nf:                                       # past the baked range (max seconds)
            break
        p = fk_tip(fi)
        centre, n, rad = sf
        q = p - n * (p - centre).dot(n)                   # onto the surface's plane
        r = q - centre
        lim = rad * SURFACE_RIM
        if r.length > lim:
            q = centre + r * (lim / r.length)              # inside the rim
        o = q - p
        if o.length > MAX_CONTACT:
            o = o * (MAX_CONTACT / o.length)
        times.append(t); offs.append(o); sizes.append(o.length)
        DEBUG_CONTACT.setdefault((hand, piece), []).append(tuple(round(v, 1) for v in (q - p)))
    if not times and not grabs:
        return None, [], {}
    name = '%s stick %s contact' % (arm.name, hand)
    emp = _empty(name, arm, coll, 1.0)
    emp.location = (0, 0, 0)
    if emp.animation_data is None:
        emp.animation_data_create()
    eact = bpy.data.actions.new(name); eact.use_fake_user = True
    emp.animation_data.action = eact
    if hasattr(emp.animation_data, 'action_slot') and eact.slots:
        emp.animation_data.action_slot = eact.slots[0]
    runs = []
    for i, t in enumerate(times):
        if runs and t - times[runs[-1][-1]] <= CONTACT_REST:
            runs[-1].append(i)
        else:
            runs.append([i])
    loc = {}; infl = {}; reach = {}
    far = [(t, min(1.0, (z - lean_from) / LEAN_RAMP)) for t, z in zip(times, sizes) if lean and z > lean_from]
    far_t = [t for t, _ in far]

    def reach_w(t):
        """0..1: how much the spine helps, only around hits that are far out of the clip's reach"""
        w = 0.0
        k = bisect.bisect_left(far_t, t - LEAN_EASE)
        while k < len(far) and far[k][0] <= t + LEAN_EASE:
            ft, amp = far[k]
            w = max(w, amp * smooth(1.0 - abs(t - ft) / LEAN_EASE))
            k += 1
        return w
    ramp = 6
    for run in runs:
        rt = [times[i] for i in run]; ro = [offs[i] for i in run]
        tail = GRAB_HOLD if round(rt[-1], 4) in grab_t else 0.35
        a = int(math.floor((rt[0] - 0.35) * scene_fps)) - ramp
        b = int(math.ceil((rt[-1] + tail) * scene_fps)) + ramp
        for fi in range(max(0, a), min(nf - 1, b) + 1):
            t = fi / scene_fps
            k = bisect.bisect_right(rt, t) - 1
            if k < 0:
                o = ro[0]
            elif k >= len(rt) - 1:
                o = ro[-1]
            else:
                o = ro[k].lerp(ro[k + 1], smooth((t - rt[k]) / max(rt[k + 1] - rt[k], 1e-4)))
            T = game_tip(t) if tgtM else None
            loc[start_frame + fi] = T if T is not None else fk_tip(fi) + o
            reach[start_frame + fi] = reach_w(t)
        fa = start_frame + (rt[0] - 0.35) * scene_fps
        fb = start_frame + (rt[-1] + tail) * scene_fps
        infl[fa - ramp] = 0.0; infl[fa] = 1.0; infl[fb] = 1.0; infl[fb + ramp] = 0.0
    reach = smooth_reach(reach, scene_fps)
    # cymbal grabs: his hand (not the stick tip) goes to the cymbal's edge nearest to where the grab clip has it,
    # through an IK on the hand; the stick contact lets go meanwhile
    handb = find_bone(arm, 'bone_%s-hand' % hand)
    gwin = []
    if grabs and handb:
        hlen = arm.data.bones[handb].length
        for t, piece in grabs:
            sf = surf.get(piece)
            fi = int(round(t * scene_fps))
            if sf is None or fi >= nf:
                continue
            hp = _fk(arm, keys, handb, max(0, fi), cache) @ Vector((0.0, hlen, 0.0))
            centre, n, rad = sf
            # the edge nearest his shoulder: the closest he can take it
            uab = find_bone(arm, 'bone_%s-upperArm' % hand)
            sh = _fk(arm, keys, uab, max(0, fi), cache).translation if uab else hp
            d = sh - centre
            radial = d - n * d.dot(n)
            if radial.length < 1e-3:
                radial = Vector((0.0, -1.0, 0.0))
            o = centre + radial.normalized() * rad * GRAB_RIM + n * 0.5 - hp
            if o.length > MAX_CONTACT:
                o = o * (MAX_CONTACT / o.length)
            E = hp + o                   # the spot on the cymbal's edge his hand takes and holds
            # when: the moment the grab clip's own hand comes closest to that spot (its grab pose), so the hold sits
            # on the clip's reach instead of on the note
            best = (1e9, t)
            for fj in range(max(0, fi - int(0.3 * scene_fps)), min(nf, fi + int(0.9 * scene_fps))):
                dj = (_fk(arm, keys, handb, fj, cache) @ Vector((0.0, hlen, 0.0)) - E).length
                if dj < best[0]:
                    best = (dj, fj / scene_fps)
            gwin.append((best[1], E))

    # each grab holds for GRAB_BEFORE / GRAB_AFTER, but never into its neighbours: a run of chokes (Girl: one every
    # 1.25 s) lets go in between instead of keeping the hand stuck on the cymbal the whole section
    gts = sorted(t for t, _ in gwin)
    gspan = {}
    for i, t in enumerate(gts):
        prv = t - gts[i - 1] if i > 0 else 1e9
        nxt = gts[i + 1] - t if i + 1 < len(gts) else 1e9
        bef = min(GRAB_BEFORE, prv * 0.15); aft = min(GRAB_AFTER, nxt * 0.3)
        rmp = min(GRAB_RAMP, prv * 0.22, nxt * 0.22)     # the hand eases on / off with the clip's reach
        gspan[t] = (bef, aft, max(rmp, 0.05))

    gt_sorted = sorted(t for t, _ in gwin)

    def gw(tt):
        # 1 through a run of grabs (they're closer than GRAB_RUN_GAP), eased in / out at its ends
        k = bisect.bisect_right(gt_sorted, tt) - 1
        if 0 <= k < len(gt_sorted) - 1 and gt_sorted[k + 1] - gt_sorted[k] <= GRAB_RUN_GAP:
            return 1.0
        w = 0.0
        for t, _ in gwin:
            bef, aft, rmp = GRAB_BEFORE, GRAB_AFTER, GRAB_RAMP
            a_ = t - bef; b_ = t + aft
            if a_ - rmp < tt < b_ + rmp:
                w = max(w, smooth((tt - (a_ - rmp)) / rmp) if tt < a_ else
                        (1.0 - smooth((tt - b_) / rmp) if tt > b_ else 1.0))
        return w
    if mocap is not None or gwin:   # song mocap / grabs: the stick IK lets go (dense keys so the fade follows them)
        mc = mocap or (lambda _t: 0.0)
        pts = sorted(infl.items()) or [(start_frame, 0.0)]
        dense = {}
        for f in range(int(start_frame), int(start_frame) + nf):
            tt = (f - start_frame) / scene_fps
            dense[f] = round(_interp(pts, f) * (1.0 - mc(tt)) * (1.0 - gw(tt)), 4)
        fr = sorted(dense)
        infl = {f: dense[f] for i, f in enumerate(fr)
                if i == 0 or i == len(fr) - 1 or dense[f] != dense[fr[i - 1]] or dense[f] != dense[fr[i + 1]]}
    frames = sorted(loc)
    for i in range(3):
        fc = new_fcurve(eact, emp, 'location', i, 'Contact')
        pts = [(f, loc[f][i]) for f in frames]
        fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [v for q in pts for v in q])
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()
    pb = arm.pose.bones[tipb]
    old = pb.constraints.get('Stick reach')       # 1.24's second IK (Blender's IK ignores a second one on a bone)
    if old is not None:
        pb.constraints.remove(old)
    # one IK per hand, from the stick tip up into his spine. The spine and shoulder are kept nearly locked (keyed
    # IK stiffness, see key_lean_stiffness), so normally only the arm corrects; around a hit that's far out of the
    # clip's reach they loosen and he leans in
    chain = 0; b = arm.data.bones[tipb]
    while b is not None:
        chain += 1
        if 'clavicle' in b.name:          # the shoulder helps the reach (stiff, so the arm still does most of it)
            break
        b = b.parent
    c = _ik(pb, 'Stick contact', emp, '', chain if b is not None else 5, False)
    for key, stiff in LEAN_STIFFNESS:
        if 'spine' in key or 'clavicle' in key:
            continue                                  # keyed per frame instead
        bn = find_bone(arm, 'bone_%s' % key.replace('*', hand))
        if bn:
            q = arm.pose.bones[bn]
            q.ik_stiffness_x = q.ik_stiffness_y = q.ik_stiffness_z = stiff
    pts = sorted(infl.items())
    fc = new_fcurve(act, arm, 'pose.bones["%s"].constraints["%s"].influence' % (tipb, c.name), 0, 'Stick pins')
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [v for q in pts for v in q]); fc.update()
    # the stick stays put in the hand: the arm and wrist do the (small) correcting
    sp = arm.pose.bones[stick]
    sp.ik_stiffness_x = sp.ik_stiffness_y = sp.ik_stiffness_z = 0.95
    if gwin and GRAB_HAND_IK:
        gname = '%s cymbal grab %s' % (arm.name, hand)
        gemp = _empty(gname, arm, coll, 1.0)
        gemp.location = (0, 0, 0)
        if gemp.animation_data is None:
            gemp.animation_data_create()
        gact = bpy.data.actions.new(gname); gact.use_fake_user = True
        gemp.animation_data.action = gact
        if hasattr(gemp.animation_data, 'action_slot') and gact.slots:
            gemp.animation_data.action_slot = gact.slots[0]
        gl = {}; gi = {}
        hlen = arm.data.bones[handb].length
        mc = mocap or (lambda _t: 0.0)
        # the grab clip is the motion; the cymbal is only a guide: his whole hand path is shifted by one offset that
        # puts the clip's own grab pose on the cymbal's edge. Through a run of grabs the offset eases from grab to grab
        # and the IK stays on, so the clip plays without a break; an isolated grab eases in and out around itself.
        fkh = lambda fj: _fk(arm, keys, handb, max(0, min(nf - 1, fj)), cache) @ Vector((0.0, hlen, 0.0))
        gs = sorted(gwin, key=lambda x: x[0])
        offs_ = [(t, E - fkh(int(round(t * scene_fps)))) for t, E in gs]
        runs_ = [[offs_[0]]] if offs_ else []
        for t, o in offs_[1:]:
            if t - runs_[-1][-1][0] <= GRAB_RUN_GAP:
                runs_[-1].append((t, o))
            else:
                runs_.append([(t, o)])
        for run in runs_:
            t0, t1 = run[0][0], run[-1][0]
            a_ = int(math.floor((t0 - GRAB_BEFORE - GRAB_RAMP) * scene_fps)) - 1
            b_ = int(math.ceil((t1 + GRAB_AFTER + GRAB_RAMP) * scene_fps)) + 1
            ts_ = [t for t, _ in run]
            for fi in range(max(0, a_), min(nf - 1, b_) + 1):
                tt = fi / scene_fps
                k = bisect.bisect_right(ts_, tt) - 1
                if k < 0:
                    o = run[0][1]
                elif k >= len(run) - 1:
                    o = run[-1][1]
                else:
                    o = run[k][1].lerp(run[k + 1][1], smooth((tt - ts_[k]) / max(ts_[k + 1] - ts_[k], 1e-3)))
                if tt < t0 - GRAB_BEFORE:
                    w = smooth((tt - (t0 - GRAB_BEFORE - GRAB_RAMP)) / GRAB_RAMP)
                elif tt > t1 + GRAB_AFTER:
                    w = 1.0 - smooth((tt - (t1 + GRAB_AFTER)) / GRAB_RAMP)
                else:
                    w = 1.0
                gl[start_frame + fi] = fkh(fi) + o
                gi[start_frame + fi] = round(max(gi.get(start_frame + fi, 0.0), w * (1.0 - mc(tt))), 4)
        fr = sorted(gl)
        for i in range(3):
            fc = new_fcurve(gact, gemp, 'location', i, 'Grab')
            fc.keyframe_points.add(len(fr))
            fc.keyframe_points.foreach_set('co', [v for f in fr for v in (f, gl[f][i])])
            fc.update()
        # chain: hand up to the clavicle (when the cymbal is out of the arm's reach his upper body bends toward it,
        # see body_lean)
        ch = 0; b = arm.data.bones[handb]
        while b is not None:
            ch += 1
            if 'clavicle' in b.name:
                break
            b = b.parent
        gc = _ik(arm.pose.bones[handb], 'Cymbal grab', gemp, '', ch, False)
        pts = [(start_frame, 0.0)] + [(f, gi[f]) for f in fr] + [(start_frame + nf - 1, 0.0)]
        pts = sorted(dict(pts).items())
        fc = new_fcurve(act, arm, 'pose.bones["%s"].constraints["%s"].influence' % (handb, gc.name), 0, 'Stick pins')
        fc.keyframe_points.clear()
        fc.keyframe_points.add(len(pts)); fc.keyframe_points.foreach_set('co', [v for q in pts for v in q]); fc.update()
    return emp, sizes, {'loc': loc, 'infl': sorted(infl.items()), 'stick': stick,
                        'grab': {f: (gl[f], gi[f]) for f in gl} if (gwin and GRAB_HAND_IK) else {},
                        'grab_w': ([(start_frame, 0.0)] + sorted(gi.items()) + [(start_frame + nf - 1, 0.0)])
                                   if (gwin and GRAB_HAND_IK) else [(start_frame, 0.0)]
                        if gwin else []}


CONTACT_CLAVICLE_STIFF = 0.7   # the shoulder gives a little when a hit is out wide (the ride / right cymbal)
LEAN_LOCK = 0.99   # spine / shoulder IK stiffness while he isn't reaching: the stick IK leaves his body alone


def key_lean_stiffness(arm, act, reaches):
    """key the spine's and shoulders' IK stiffness: locked (LEAN_LOCK) normally, loosened to LEAN_STIFFNESS's values
    only while a hand is reaching for a hit far out of the clip's reach"""
    free = dict(LEAN_STIFFNESS)
    frames = sorted(set(f for r in reaches.values() for f in r))
    if not frames:
        return
    targets = [('spine1', None), ('spine2', None), ('spine3', None), ('R-clavicle', 'R'), ('L-clavicle', 'L')]
    for name, hand in targets:
        bn = find_bone(arm, 'bone_%s' % name)
        if not bn:
            continue
        fval = free.get(name, free.get('*-clavicle', 0.3))
        pts = []
        for f in frames:
            if hand:
                w = reaches.get(hand, {}).get(f, 0.0)
            else:
                w = max(r.get(f, 0.0) for r in reaches.values())
            pts.append((f, LEAN_LOCK + (fval - LEAN_LOCK) * w))
        thin = [p for i, p in enumerate(pts) if i == 0 or i == len(pts) - 1 or
                abs(p[1] - pts[i - 1][1]) > 1e-4 or abs(p[1] - pts[i + 1][1]) > 1e-4]
        pb = arm.pose.bones[bn]
        for ax in ('x', 'y', 'z'):
            setattr(pb, 'ik_stiffness_' + ax, LEAN_LOCK)
            fc = new_fcurve(act, arm, 'pose.bones["%s"].ik_stiffness_%s' % (bn, ax), 0, 'Stick pins')
            fc.keyframe_points.clear()
            fc.keyframe_points.add(len(thin)); fc.keyframe_points.foreach_set('co', [v for q in thin for v in q])
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()


def clear_lean_stiffness(arm, act):
    """lean off: drop the keyed spine / shoulder stiffness from an earlier import"""
    for name in ('spine1', 'spine2', 'spine3', 'R-clavicle', 'L-clavicle'):
        bn = find_bone(arm, 'bone_%s' % name)
        if not bn:
            continue
        pb = arm.pose.bones[bn]
        for ax in ('x', 'y', 'z'):
            try:
                pb.keyframe_delete('ik_stiffness_' + ax)
            except Exception:
                pass
            setattr(pb, 'ik_stiffness_' + ax, 0.0)


LEAN_MAX = math.radians(16.0)    # forward bend cap
LEAN_TWIST = 0.25                # how much of the sideways reach becomes a turn (small: the hands only nudge it)
LEAN_TWIST_MAX = math.radians(6.0)    # the most his upper body turns / bends toward a far hit
LEAN_SPLIT = (('spine1', 0.3), ('spine2', 0.35), ('spine3', 0.35))
LEAN_GAIN = 0.8                  # ragdoll: the body only takes up part of what the arm can't
LEAN_SMOOTH = 0.4               # seconds: averaging window (applied twice) so the lean glides


def _interp(pts, x):
    if not pts:
        return 0.0
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    k = bisect.bisect_right([p[0] for p in pts], x) - 1
    (x0, y0), (x1, y1) = pts[k], pts[k + 1]
    return y0 + (y1 - y0) * (x - x0) / max(x1 - x0, 1e-6)


FACE_PIECES = {'hihat': 0.5, 'floortom': 0.5, 'tom_r': 0.3, 'crash_l_grab': 0.7, 'crash_r_grab': 0.7}   # how much his chest turns toward these when he hits them
FACE_MAX = math.radians(14.0)    # the most he turns toward a piece
FACE_EASE = 0.45                 # seconds: turns in / out around such a hit (held through runs on it)


def body_lean(arm, act, keys, reaches, start_frame, scene_fps, slack, log, hits=None, kit=None, surfaces=None,
              mocap=None):
    """the game's way: the stick IK always gets the tip onto the drum, and when the arm alone would have to go (nearly)
    straight for it, his upper body turns and bends a little toward it instead (like Come Together's tom fills). Per
    frame: how far the wrist would have to reach past a comfortable arm (full length minus `slack` inches), turned
    into the smallest spine rotation that brings the shoulder that much closer; held through fills, smoothed, capped
    at LEAN_MAX, split over spine1-3 and baked into the spine keys (so it's plain animation, no solver wobble)."""
    sp1 = find_bone(arm, 'bone_spine1')
    if not sp1:
        return
    nf = len(next(iter(keys.values())))
    cache = {}

    def fk(b, fi):
        if len(cache) > 20000:
            cache.clear()
        return _fk(arm, keys, b, fi, cache)
    Pt = [0.0] * nf; Tw = [0.0] * nf
    Gv = [Vector() for _ in range(nf)]     # cymbal grabs: bend toward the cymbal
    UP = Vector((0.0, 0.0, 1.0))
    # his forward: from the spine toward the snare (the middle of the kit), flat
    FWD = Vector((0.0, -1.0, 0.0))
    acc = Vector()          # the average stick target around him, flattened: where the kit is
    for rc in reaches.values():
        if rc and rc.get('loc'):
            for f, T in list(rc['loc'].items())[::15]:
                fi = f - start_frame
                if 0 <= fi < nf:
                    d0 = T - fk(sp1, fi).translation; d0.z = 0.0
                    acc += d0
    if acc.length > 1e-3:
        FWD = acc.normalized()
    LAT = UP.cross(FWD)          # bending about this moves his shoulders forward
    for hand, rc in reaches.items():
        if not rc or not (rc.get('loc') or rc.get('grab')):
            continue
        ua = find_bone(arm, 'bone_%s-upperArm' % hand); fa = find_bone(arm, 'bone_%s-foreArm' % hand)
        hd = find_bone(arm, 'bone_%s-hand' % hand)
        if not (ua and fa and hd):
            continue
        bones = arm.data.bones
        full = (bones[fa].head_local - bones[ua].head_local).length + (bones[hd].head_local - bones[fa].head_local).length
        comfort = max(full * 0.8, full - slack)    # the arm goes (nearly) straight before the body gives
        tip_local = Vector(STICK_TIP[hand])
        hlen = bones[hd].length
        todo = []
        for f, T in rc['loc'].items():
            fi = f - start_frame
            if fi < 0 or fi >= nf:
                continue
            inf = _interp(rc['infl'], f)
            if inf <= 0.0:
                continue
            Wr = fk(hd, fi).translation
            tip = fk(rc['stick'], fi) @ tip_local
            todo.append((fi, T - (tip - Wr), inf, False))   # where the wrist has to go (stick held as in the clip)
        for f, (G, inf) in rc.get('grab', {}).items():   # cymbal grabs: the hand on the cymbal's edge
            fi = f - start_frame
            if fi < 0 or fi >= nf or inf <= 0.0:
                continue
            M = fk(hd, fi)
            todo.append((fi, G - (M @ Vector((0.0, hlen, 0.0)) - M.translation), inf, True))
        for fi, wt, inf, grab in todo:
            S = fk(ua, fi).translation
            d = wt - S
            if grab:
                # bend toward the cymbal by what the arm can't reach (no ragdoll softening: he has to get there)
                e = (d.length - comfort) * inf
                if e > 0.0:
                    P = fk(sp1, fi).translation
                    h = max((S - P).dot(UP), 4.0)
                    vh = d.normalized() * e
                    vh = vh - UP * vh.dot(UP)
                    if vh.length > 1e-4:
                        ax = UP.cross(vh).normalized()
                        g_ = ax * min(GRAB_LEAN_MAX, vh.length / h)
                        if g_.length > Gv[fi].length:
                            Gv[fi] = g_
                continue
            e = (d.length - comfort) * inf * LEAN_GAIN
            if e <= 0.0:
                continue
            v = d.normalized() * e
            P = fk(sp1, fi).translation
            r = S - P
            h = max(r.dot(UP), 4.0)
            pitch = max(0.0, v.dot(FWD)) / h + max(0.0, -v.dot(UP)) / h * 0.5   # forward / down: bend over
            side = v - FWD * v.dot(FWD) - UP * v.dot(UP)
            rh = r - UP * r.dot(UP)
            twist = 0.0
            if rh.length > 1.0:
                twist = LEAN_TWIST * rh.cross(side).dot(UP) / rh.length_squared
            Pt[fi] = max(Pt[fi], pitch)
            Tw[fi] = Tw[fi] + twist
    # facing: his chest turns a bit toward the hi-hat, the floor tom and (less) the right tom while he plays them
    Fy = [0.0] * nf
    n_face = 0
    if hits and kit is not None and surfaces:
        to_arm = arm.matrix_world.inverted() @ kit.matrix_world
        ease = max(1, int(FACE_EASE * scene_fps))
        for t, hand, piece in hits:
            gain = FACE_PIECES.get(piece)
            sf = surfaces.get(piece)
            if not gain or not sf:
                continue
            fi0 = int(round(t * scene_fps))
            if fi0 < 0 or fi0 >= nf:
                continue
            if mocap is not None and mocap(t) > 0.5:
                continue
            P = fk(sp1, fi0).translation
            d = to_arm @ sf[0] - P; d.z = 0.0
            if d.length < 1e-3:
                continue
            d.normalize()
            ang = math.atan2(FWD.cross(d).dot(UP), FWD.dot(d))
            yaw = max(-FACE_MAX, min(FACE_MAX, ang * gain))
            n_face += 1
            for fi in range(max(0, fi0 - ease), min(nf, fi0 + ease + 1)):
                w = smooth(1.0 - abs(fi - fi0) / ease)
                v = yaw * w
                if abs(v) > abs(Fy[fi]):
                    Fy[fi] = v
    W = []
    for i in range(nf):
        p = min(LEAN_MAX, Pt[i]); t = max(-LEAN_TWIST_MAX, min(LEAN_TWIST_MAX, Tw[i]))
        W.append(LAT * p + UP * (t + Fy[i]) + Gv[i])
    if not any(w.length > 1e-5 for w in W):
        log("  lean: never needed (every hit is within his arm's reach)")
        return
    # hold through a fill: the biggest lean within LEAN_HOLD, then glide
    h = max(1, int(LEAN_HOLD * scene_fps * 0.5))
    held = []
    for i in range(nf):
        win = W[max(0, i - h):i + h + 1]
        held.append(max(win, key=lambda x: x.length_squared))
    a = max(1, int(LEAN_SMOOTH * scene_fps * 0.5))
    for _ in range(2):
        out = []
        for i in range(nf):
            win = held[max(0, i - a):i + a + 1]
            out.append(sum(win, Vector()) / len(win))
        held = out
    # bake into the spine keys
    spines = [(find_bone(arm, 'bone_' + n), frac) for n, frac in LEAN_SPLIT]
    spines = [(b, frac) for b, frac in spines if b and b in keys]
    orig = {b: [fk(b, fi).to_3x3() for fi in range(nf)] for b, _ in spines}
    peak = 0.0; used = 0
    for b, frac in spines:
        vals = keys[b]
        new = []
        for fi in range(nf):
            w = held[fi]
            ang = w.length
            if ang < 1e-5:
                new.append(vals[fi]); continue
            peak = max(peak, ang); used += 1 if b == spines[0][0] else 0
            R = Quaternion(w.normalized(), ang * frac).to_matrix()
            M3 = orig[b][fi]
            D = (M3.inverted() @ R @ M3).to_quaternion()
            q = vals[fi][1] @ D
            new.append((vals[fi][0], q))
        for i in range(1, nf):
            if new[i][1].dot(new[i - 1][1]) < 0:
                new[i] = (new[i][0], -new[i][1])
        keys[b] = new
        dp = 'pose.bones["%s"].rotation_quaternion' % b
        for c in range(4):
            fc = None
            if getattr(act, "fcurve_ensure_for_datablock", None) is None:
                fc = act.fcurves.find(dp, index=c)
            if fc is None:
                fc = new_fcurve(act, arm, dp, c, b)
            fc.keyframe_points.clear()
            fc.keyframe_points.add(nf)
            fc.keyframe_points.foreach_set('co', [x for fi in range(nf) for x in (start_frame + fi, new[fi][1][c])])
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()
    log("  lean: he bends forward (a little turn) for far hits on %d of %d frames (up to %.0f deg), baked into %s; "
        "the sticks stay pinned" % (used, nf, math.degrees(peak), ", ".join(b for b, _ in spines)))
    if n_face:
        log("  facing: turns toward the hi-hat / floor tom / right tom on %d hits (up to %.0f deg)"
            % (n_face, math.degrees(max(abs(x) for x in Fy))))


GRAB_GRIP_IN = 0.75     # inches: while he holds a cymbal, his middle finger's middle joint sits this far inside its rim
GRAB_GRIP_BELOW = 1.1   # ...and this far under it (the grab clips hold palm up: the edge rests across his fingers, the
#                         thumb at its top)
GRAB_GRIP_PASSES = 3    # measure the grip on the posed cymbal -> shift (and lean) -> measure again
GRAB_REACH_LEAN = True  # a held grab his straight arm can't reach: his upper body leans toward it by what's missing
GRAB_REACH_LEAN_MAX = math.radians(12.0)   # ...up to this
GRAB_REACH_MISS = 1.0        # inches: a hold leans only when his hand is this far short of it on average (the IK leaves
#                              a few tenths here and there - Girl reaches every grab without leaning)
GRAB_REACH_LEAN_HOLD = 0.3   # seconds: only grabs held at least this long lean (a quick choke - I Want You's, a hi-hat
#                              0.5 s later - would jerk his whole body for a tenth of a second; its hand just lands short)


def _lean_spine_at(arm, act, rot, start_frame):
    """add a small rig-space rotation (rotation vector per frame) to the spine's keyed quaternions at those frames,
    split over LEAN_SPLIT like body_lean (each bone's axes read from the pose at that frame)"""
    from mathutils import Quaternion
    spines = [(find_bone(arm, 'bone_' + n), frac) for n, frac in LEAN_SPLIT]
    spines = [(b, frac) for b, frac in spines if b]
    if not spines or not rot:
        return
    sc = bpy.context.scene
    M3 = {}
    for f in sorted(rot):
        sc.frame_set(f)
        M3[f] = {b: arm.pose.bones[b].matrix.to_3x3() for b, _ in spines}
    curves = {}
    for fc in _act_fcurves(act):
        for b, _ in spines:
            if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % b:
                curves.setdefault(b, {})[fc.array_index] = fc
    for b, frac in spines:
        cv = curves.get(b)
        if not cv or len(cv) != 4:
            continue
        kmap = [{int(round(kp.co[0])): kp for kp in cv[c].keyframe_points} for c in range(4)]
        for f, v in rot.items():
            ang = v.length
            if ang < 1e-6 or any(f not in kmap[c] for c in range(4)):
                continue
            R = Quaternion(v.normalized(), ang * frac).to_matrix()
            D = (M3[f][b].inverted() @ R @ M3[f][b]).to_quaternion()
            q = Quaternion([kmap[c][f].co[1] for c in range(4)]) @ D
            for c in range(4):
                kmap[c][f].co[1] = q[c]
        for c in range(4):
            cv[c].update()


def _cymbal_verts(kit, bone):
    """[(mesh object, vertex indices)] of the kit mesh skinned to a cymbal bone"""
    out = []
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or not (o.parent is kit or any(m.type == 'ARMATURE' and m.object is kit for m in o.modifiers)):
            continue
        g = o.vertex_groups.get(bone)
        if not g:
            continue
        gi = g.index
        idx = [v.index for v in o.data.vertices if any(x.group == gi and x.weight > 0.5 for x in v.groups)]
        if idx:
            out.append((o, idx))
    return out


def _cymbal_now(arm, verts, up):
    """a cymbal as it is posed at the current frame (evaluated kit mesh), in the rig's space:
    (centre, normal, rim radius, rim height along the normal from the centre)"""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    inv = arm.matrix_world.inverted()
    P = []
    for o, idx in verts:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        M = inv @ e.matrix_world
        P += [tuple(M @ me.vertices[i].co) for i in idx]
        e.to_mesh_clear()
    if len(P) < 20:
        return None
    A = np.array(P); c = A.mean(0)
    w, V = np.linalg.eigh(np.cov((A - c).T))
    n = V[:, 0]
    if np.dot(n, up) < 0:
        n = -n
    d = (A - c) @ n
    rad = np.linalg.norm((A - c) - np.outer(d, n), axis=1)
    R = float(rad.max())
    h = float(d[rad > R - 0.5].mean())
    return Vector(tuple(c)), Vector(tuple(n)), R, h


def _grip_goal(G, cym):
    """where his grip point should be on that cymbal: just inside and under the rim, on the side he's at"""
    c, n, R, h = cym
    d = G - c
    radial = d - n * d.dot(n)
    if radial.length < 1e-3:
        return None
    rd = radial.normalized()
    return c + rd * (R - GRAB_GRIP_IN) + n * (h - GRAB_GRIP_BELOW)


def refine_grab_grips(arm, kit, hits, start_frame, scene_fps, log, mocap=None, end=None):
    """Cymbal grabs, last of all (the kit's own hit / grab clips baked): his fingers onto the rim of the cymbal as it is
    really posed. The stick-tip IK already carries the grab clip onto this kit, but moving that target only turns his
    wrist (an 11 in stick: 3.6 in asked moved his fingers 0.9 in), so the hand gets its own IK here. Through each hold
    the hand target and the stick-tip target move by the same shift (the stick keeps the clip's angle), measured on the
    posed cymbal mesh and corrected once more, so his middle finger's middle joint sits GRAB_GRIP_IN inside and
    GRAB_GRIP_BELOW under the rim. Eases in as he reaches, out before that hand's next stroke."""
    import numpy as np
    sc = bpy.context.scene
    act = arm.animation_data.action if arm.animation_data else None
    if act is None:
        return
    f_cur = sc.frame_current
    up = (arm.matrix_world.inverted().to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
    up = np.array(tuple(up))
    coll = arm.users_collection[0] if arm.users_collection else sc.collection
    vcache = {}
    report = []
    for hand in ('R', 'L'):
        grabs = sorted((t, p) for t, h_, p in hits if h_ == hand and p.endswith('_grab'))
        handb = find_bone(arm, 'bone_%s-hand' % hand)
        gripb = find_bone(arm, 'bone_%s-middlefinger02' % hand)
        emp = bpy.data.objects.get('%s stick %s contact' % (arm.name, hand))
        if not grabs or not handb or not gripb or emp is None or not emp.animation_data or not emp.animation_data.action:
            continue
        efc = sorted((f for f in _act_fcurves(emp.animation_data.action) if f.data_path == 'location'),
                     key=lambda f: f.array_index)
        if len(efc) != 3:
            continue
        mine = sorted(t for t, h_, p in hits if h_ == hand)
        wins = []
        for t, piece in grabs:
            if (mocap is not None and mocap(t) > 0.5) or (end is not None and t > end - 0.75):
                continue
            bone = PIECE_SURFACE.get(piece[:-5])
            if not bone:
                continue
            if bone not in vcache:
                vcache[bone] = _cymbal_verts(kit, bone)
            if not vcache[bone]:
                continue
            k = bisect.bisect_right(mine, t + 1e-3)
            nxt = mine[k] if k < len(mine) else 1e9
            a0, a1 = t - 0.3, t - 0.05
            b0 = max(a1, min(t + 0.5, nxt - 0.45))
            b1 = max(b0 + 0.1, min(t + 0.7, nxt - 0.25))
            wins.append((t, bone, a0, a1, b0, b1))
        if not wins:
            continue

        def wgt(tt, a0, a1, b0, b1):
            if tt <= a0 or tt >= b1:
                return 0.0
            if tt < a1:
                return smooth((tt - a0) / (a1 - a0))
            if tt > b0:
                return 1.0 - smooth((tt - b0) / (b1 - b0))
            return 1.0
        W = {}          # frame -> (weight, grab time)
        for (t, bone, a0, a1, b0, b1) in wins:
            for fi in range(int(math.floor(a0 * scene_fps)), int(math.ceil(b1 * scene_fps)) + 1):
                w = wgt(fi / scene_fps, a0, a1, b0, b1)
                f = start_frame + fi
                if w > 0.0 and w > W.get(f, (0.0, None))[0]:
                    W[f] = (w, t)
        frames = sorted(W)
        base_tip = {f: Vector([fc.evaluate(f) for fc in efc]) for f in frames}
        base_tail = {}
        for f in frames:
            sc.frame_set(f)
            base_tail[f] = arm.pose.bones[handb].tail.copy()
        gname = '%s grab grip %s' % (arm.name, hand)
        gemp = _empty(gname, arm, coll, 1.0)
        gemp.location = (0, 0, 0)
        if gemp.animation_data is None:
            gemp.animation_data_create()
        gact = bpy.data.actions.new(gname); gact.use_fake_user = True
        gemp.animation_data.action = gact
        if hasattr(gemp.animation_data, 'action_slot') and gact.slots:
            gemp.animation_data.action_slot = gact.slots[0]
        hpb = arm.pose.bones[handb]
        for c in [c for c in hpb.constraints if c.name in ('Cymbal grab', 'Grab grip')]:
            hpb.constraints.remove(c)
        ch = 0; b = arm.data.bones[handb]
        while b is not None:
            ch += 1
            if 'clavicle' in b.name:
                break
            b = b.parent
        gc = _ik(hpb, 'Grab grip', gemp, '', ch, False)
        dp = 'pose.bones["%s"].constraints["%s"].influence' % (handb, gc.name)
        # per grab: its full-hold frames (the grip is held frame by frame there - once he has the cymbal his hand moves
        # with its rim) and the shift at each; the ease in / out uses the shift at the hold's first / last frame
        hold = {}
        for (t, bone, a0, a1, b0, b1) in wins:
            fa, fb = start_frame + int(math.ceil(a1 * scene_fps)), start_frame + int(math.floor(b0 * scene_fps))
            hold[t] = (fa, max(fa, fb), bone)
        S = {t: {f: Vector() for f in range(h[0], h[1] + 1)} for t, h in hold.items()}

        def shift(f):
            w, t = W[f]
            fa, fb, _ = hold[t]
            return S[t][min(fb, max(fa, f))] * w

        def write():
            for i in range(3):
                fc = new_fcurve(gact, gemp, 'location', i, 'Grip')
                fc.keyframe_points.clear()
                fc.keyframe_points.add(len(frames))
                fc.keyframe_points.foreach_set('co', [v for f in frames for v in (f, (base_tail[f] + shift(f))[i])])
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
                fc.update()
            for i, fc in enumerate(efc):
                for f in frames:
                    fc.keyframe_points.insert(f, (base_tip[f] + shift(f))[i], options={'FAST', 'REPLACE'})
                fc.update()
            pts = {start_frame - 1: 0.0}
            for k, f in enumerate(frames):
                if k == 0 or f - frames[k - 1] > 1:
                    pts.setdefault(f - 1, 0.0)
                pts[f] = W[f][0]
                if k == len(frames) - 1 or frames[k + 1] - f > 1:
                    pts.setdefault(f + 1, 0.0)
            pts = sorted(pts.items())
            fi_ = new_fcurve(act, arm, dp, 0, 'Stick pins')
            fi_.keyframe_points.clear()
            fi_.keyframe_points.add(len(pts)); fi_.keyframe_points.foreach_set('co', [v for q in pts for v in q])
            for kp in fi_.keyframe_points:
                kp.interpolation = 'LINEAR'
            fi_.update()

        uab = find_bone(arm, 'bone_%s-upperArm' % hand)
        fab = find_bone(arm, 'bone_%s-foreArm' % hand)
        pivb = find_bone(arm, 'bone_spine2') or find_bone(arm, 'bone_spine1')
        bl = arm.data.bones
        arm_len = ((bl[fab].head_local - bl[uab].head_local).length + (bl[handb].head_local - bl[fab].head_local).length) \
            if (uab and fab) else 0.0
        lean_tot = {}       # frame -> rotation vector already baked into the spine for this hand's grabs
        miss = {}

        def measure():
            """{grab: {frame: goal - grip}} over each full hold; fills `miss` with what his arm can't reach there"""
            out = {}
            miss.clear()
            for t, (fa, fb, bone) in hold.items():
                e = {}
                for f in range(fa, fb + 1):
                    sc.frame_set(f)
                    cym = _cymbal_now(arm, vcache[bone], up)
                    if cym is None:
                        continue
                    pbs = arm.pose.bones
                    G = pbs[gripb].head.copy()
                    goal = _grip_goal(G, cym)
                    if goal is not None:
                        e[f] = goal - G
                        if uab and pivb:     # what's still missing, and how straight his arm is there
                            ext = (pbs[handb].head - pbs[uab].head).length / max(arm_len, 1e-3)
                            miss[f] = (goal - G, pbs[uab].head.copy(), pbs[pivb].head.copy(), ext)
                out[t] = e
            return out

        def lean_for_reach():
            """bend toward what the straight arm can't reach (smoothed, eased with the grab weight, capped)"""
            if not GRAB_REACH_LEAN or not miss:
                return 0
            inc = {}
            long_holds = []
            for fa, fb, _ in hold.values():
                if (fb - fa) / scene_fps < GRAB_REACH_LEAN_HOLD:
                    continue
                ms = [miss[f] for f in range(fa, fb + 1) if f in miss]
                # out of reach: the grip is still well off AND his arm is (nearly) straight - otherwise the next shift
                # gets there by itself
                if ms and sum(x[0].length for x in ms) / len(ms) > GRAB_REACH_MISS \
                        and sum(x[3] for x in ms) / len(ms) > 0.97:
                    long_holds.append((fa, fb))
            for f, (m, S_, P_, ext_) in miss.items():
                if not any(fa <= f <= fb for fa, fb in long_holds):
                    continue
                r = S_ - P_
                if r.length < 1.0:
                    continue
                rn = r.normalized()
                mp = m - rn * m.dot(rn)
                if mp.length < 1e-3:
                    continue
                inc[f] = r.cross(mp).normalized() * (mp.length / r.length)
            if not inc:
                return 0
            hf = sorted(inc)
            sm = {}
            for f in hf:                      # smooth over +-3 frames
                nb = [inc[x] for x in range(f - 3, f + 4) if x in inc]
                sm[f] = sum(nb, Vector()) / len(nb)
            rot = {}
            for f in frames:                  # ramps: the nearest hold frame's lean, scaled by the grab weight
                w, t = W[f]
                fa, fb, _ = hold[t]
                if (fa, fb) not in long_holds:
                    continue
                src = min(fb, max(fa, f))
                if src not in sm:
                    near = [x for x in hf if fa <= x <= fb]
                    if not near:
                        continue
                    src = min(near, key=lambda x: abs(x - f))
                v = sm[src] * w
                tot = lean_tot.get(f, Vector()) + v
                if tot.length > GRAB_REACH_LEAN_MAX:
                    v = tot.normalized() * GRAB_REACH_LEAN_MAX - lean_tot.get(f, Vector())
                    tot = lean_tot.get(f, Vector()) + v
                if v.length > 1e-5:
                    rot[f] = v
                    lean_tot[f] = tot
            _lean_spine_at(arm, act, rot, start_frame)
            return len(rot)

        def avg_err(errs):
            v = [x.length for e in errs.values() for x in e.values()]
            return sum(v) / max(1, len(v))
        write()
        first = None
        for _ in range(GRAB_GRIP_PASSES):
            errs = measure()
            if first is None:
                first = avg_err(errs)
            for t, e in errs.items():
                fs = sorted(e)
                for k, f in enumerate(fs):      # a little smoothing (3 frames) so the hand doesn't buzz on the rim
                    nb = [e[x] for x in fs[max(0, k - 1):k + 2]]
                    s_ = S[t][f] + sum(nb, Vector()) / len(nb)
                    if s_.length > GRAB_SNAP_MAX:
                        s_ = s_ * (GRAB_SNAP_MAX / s_.length)
                    S[t][f] = s_
            lean_for_reach()
            write()
        left = avg_err(measure())
        peak = max((v.length for v in lean_tot.values()), default=0.0)
        report.append("%s hand %d grab%s: held on the rim (%.1f in off before, %.1f in after)%s"
                      % (hand, len(wins), "s" if len(wins) > 1 else "", first or 0.0, left,
                         (", leaning up to %.0f deg to reach" % math.degrees(peak)) if peak > 0.01 else ""))
    sc.frame_set(f_cur)
    if report:
        log("  cymbal grabs: " + "; ".join(report))


def setup_stick_pins(arm, kit, hits, act, start_frame, scene_fps, ramp, log, hold=0.6, hold_gap=0.6, keys=None,
                     lean=True, lean_from=LEAN_FROM, mocap=None, tracks=None):
    """sticks onto the kit: each hand's tip follows its own hit clips and is only nudged onto the surface of the
    drum / cymbal it hits (see setup_stick_contact)"""
    surfaces = {}
    for piece in {p for _, _, p in hits}:
        try:
            surfaces[piece] = piece_surface(kit, piece[:-5] if piece.endswith('_grab') else piece)
        except Exception:
            surfaces[piece] = None
    coll = arm.users_collection[0] if arm.users_collection else bpy.context.scene.collection
    report = []
    reaches = {}
    for hand in ('R', 'L'):
        stick = find_bone(arm, 'bone_%s-stick' % hand)
        if not stick:
            continue
        sb = arm.data.bones[stick]
        tip_pt = sb.matrix_local @ Vector(STICK_TIP[hand])
        tipb = _small_bone(arm, 'bone_%s-tip_ik.mesh' % hand, stick, tip_pt, tip_pt - sb.head_local)
        pb = arm.pose.bones[tipb]
        for c in [c for c in pb.constraints if c.name.startswith('Stick ')]:   # pins from older versions
            pb.constraints.remove(c)
        mine = [(s, piece) for s, h, piece in hits if h == hand]
        emp, sizes, reach = setup_stick_contact(arm, kit, tipb, hand, mine, keys, act, start_frame, scene_fps, coll,
                                                surfaces, lean, lean_from, mocap,
                                                track=(tracks or {}).get(hand))
        reaches[hand] = reach
        if emp is not None and sizes:
            sizes.sort()
            report.append("%s %d hits, correction median %.1f max %.1f in" % (hand, len(sizes), sizes[len(sizes) // 2], sizes[-1]))
    clear_lean_stiffness(arm, act)          # 1.23-1.30 keyed spine stiffness: the solver doesn't touch the spine now
    for hand in ('R', 'L'):
        cb = find_bone(arm, 'bone_%s-clavicle' % hand)
        if cb:
            q = arm.pose.bones[cb]
            q.ik_stiffness_x = q.ik_stiffness_y = q.ik_stiffness_z = CONTACT_CLAVICLE_STIFF
    if lean and keys:
        try:
            body_lean(arm, act, keys, reaches, start_frame, scene_fps, lean_from, log, hits=hits, kit=kit,
                      surfaces=surfaces, mocap=mocap)
        except Exception as e:
            log("  lean: skipped (%s)" % e)
    missing = sorted(p for p, sf in surfaces.items() if sf is None and p in PIECE_SURFACE)
    log("  stick contact: %s%s" % ("; ".join(report) or "none",
                                   ("  (no surface found for %s)" % ", ".join(missing)) if missing else ""))


def ensure_30fps(scene):
    """the game plays everything at 30 fps"""
    if scene.render.fps != 30 or scene.render.fps_base != 1.0:
        scene.render.fps = 30; scene.render.fps_base = 1.0
        return True
    return False


PEDAL_SPOTS = (('R', 'bone_R-toe_kick.mesh'), ('L', 'bone_L-toe_hihat.mesh'))


def toe_point(arm, side):
    """the toe joint in the ankle's space (bone tails from the importer are only display length)"""
    ank = find_bone(arm, 'bone_%s-ankle' % side)
    toe = find_bone(arm, 'bone_%s-toe' % side)
    if not ank or not toe:
        return None, None
    A = arm.data.bones[ank]; T = arm.data.bones[toe]
    return ank, A.matrix_local.inverted() @ T.head_local


SCENE_FACE = 1.0     # seconds to turn toward the others once a staged jam starts (and back before it ends)
SCENE_EASE = 0.5    # seconds to walk / turn into and out of a staged scene spot


def _shot_fit(member, ent):
    """fit a shot's staging (venue space) onto the band's spots: -> (map(x, y) -> band-space offset from his home,
    yaw0), or None"""
    mem = [m_ for m_ in ent if m_ in BAND_SPOTS and ent[m_][2]]
    if len(mem) < 2 or member not in mem:
        return None
    P = [Vector((ent[m_][1][0], ent[m_][1][1])) for m_ in mem]
    Q = [Vector(BAND_SPOTS[m_]) for m_ in mem]
    cp = sum(P, Vector((0, 0))) / len(P); cq = sum(Q, Vector((0, 0))) / len(Q)
    a = sum((p - cp).x * (q - cq).y - (p - cp).y * (q - cq).x for p, q in zip(P, Q))
    b = sum((p - cp).dot(q - cq) for p, q in zip(P, Q))
    yaw0 = math.atan2(a, b)
    R = Matrix.Rotation(yaw0, 2)
    qi = Vector(BAND_SPOTS[member])
    return (lambda x, y: cq + R @ (Vector((x, y)) - cp) - qi), yaw0


def hide_kit_while_staged(arm, roots, start_frame, fps, log, member='ringo'):
    """a staged clip where he has no instrument (Ringo walking off from his kit, a guitarist's walk where the game
    parks the guitar out of sight): hide the instrument (kit and sticks / guitar) while it plays"""
    spans = []
    for a_, b_ in sorted((r['s'], r['e']) for r in roots if r.get('empty') and member in (r.get('ent') or {})):
        if spans and a_ <= spans[-1][1] + 0.05:
            spans[-1] = (spans[-1][0], max(spans[-1][1], b_))
        else:
            spans.append((a_, b_))
    if not spans:
        return
    objs = []
    for o in bpy.context.scene.objects:
        mine = (o.parent is arm and ((o.type == 'ARMATURE' and o.name.lower().startswith('drum'))
                                     or 'stick' in o.name.lower())) or (
            o.get('tbrb_player') == arm.name and str(o.get('tbrb_instrument', '')).startswith(('guitar', 'bass', 'drum')))
        if mine and o not in objs:
            objs.append(o)
            objs += [c for c in o.children_recursive if c not in objs]
    scene = bpy.context.scene
    for o in objs:
        if o.type not in ('MESH', 'ARMATURE', 'EMPTY'):
            continue
        # keep whatever visibility it already has outside the spans (instrument switches)
        def was(f):
            fc_ = None
            act_ = o.animation_data.action if o.animation_data else None
            for fc in (act_.fcurves if act_ is not None and hasattr(act_, 'fcurves') else []):
                if fc.data_path == 'hide_render':
                    fc_ = fc
            return bool(round(fc_.evaluate(f))) if fc_ is not None else bool(o.hide_render)
        marks = []
        for a_, b_ in spans:
            fa_ = int(round(start_frame + a_ * fps)); fb_ = int(round(start_frame + b_ * fps)) + 1
            marks += [(fa_ - 1, was(fa_ - 1)), (fa_, True), (fb_, was(fb_))]
        base = was(scene.frame_current)
        for f, hid in marks:
            o.hide_viewport = hid; o.hide_render = hid
            o.keyframe_insert('hide_viewport', frame=f); o.keyframe_insert('hide_render', frame=f)
        o.hide_viewport = base; o.hide_render = base
        act = o.animation_data.action if o.animation_data else None
        for fc in (act.fcurves if act is not None and hasattr(act, 'fcurves') else []):
            if fc.data_path in ('hide_viewport', 'hide_render'):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
    log("  scene staging: %s hidden while he has put it down (%d stretch(es))"
        % ("kit and sticks" if member == 'ringo' else "instrument", len(spans)))


def key_scene_moves(arm, member, roots, start_frame, fps, end, log):
    """the game's staging: when a camera shot stages the band he pops onto the shot's spot and facing (fitted onto
    the band's spots), and from there the clip's own root motion (bone_facing, the game's character root) walks and
    turns him - so walk-ons and walk-offs go where the game sends them. When the shot is over he pops back home."""
    if 'tbrb_home' not in arm:
        arm['tbrb_home'] = list(arm.location) + [arm.rotation_euler.z]
    def home(f):
        h = _home_at(arm, f, start_frame) or tuple(arm['tbrb_home'])
        return h[0], h[1], h[3]
    pts = {}; steps = set()
    used = 0
    spans = []
    for r in roots:
        ent = r.get('ent') or {}
        fit = _shot_fit(member, r.get('fit') or ent)
        if fit is None or member not in ent:
            continue
        mp, yaw0 = fit
        yaw_x, pos_x, grp, off = ent[member]
        clip = r['clip']
        F0 = clip.at(0.0).get('bone_facing', {})
        fa = int(round(start_frame + r['s'] * fps)); fb = int(round(start_frame + r['e'] * fps))
        hx, hy, hr = home(fa)
        spans.append((fa, fb))
        if fa - 1 not in pts:
            pts[fa - 1] = home(fa - 1); steps.add(fa - 1)
        prev = None
        fb = max(fb, fa + 1)
        for f in range(fa, fb):
            F = clip.at((f - fa) / fps).get('bone_facing', {}) if 'pos' in F0 else {}
            if 'pos' in F:
                a = yaw_x - F0.get('rotz', 0.0)
                dx = F['pos'][0] - F0['pos'][0]; dy = F['pos'][1] - F0['pos'][1]
                wx = pos_x[0] + dx * math.cos(a) - dy * math.sin(a)
                wy = pos_x[1] + dx * math.sin(a) + dy * math.cos(a)
                wyaw = yaw_x + F.get('rotz', 0.0) - F0.get('rotz', 0.0)
            else:
                wx, wy, wyaw = pos_x[0], pos_x[1], yaw_x
            rot = hr + wyaw + yaw0
            if 'pos' in F:      # from the shot's spot, his own steps in the direction he really faces (the fit onto the
                #                 band's spots can be turned against his facing: then he'd slide backwards)
                d = mp(pos_x[0], pos_x[1])
                a = hr + yaw_x + yaw0 - F0.get('rotz', 0.0)
                d = Vector((d.x + dx * math.cos(a) - dy * math.sin(a), d.y + dx * math.sin(a) + dy * math.cos(a)))
            else:
                d = mp(wx, wy)
            if prev is not None:
                rot += round((prev - rot) / (2 * math.pi)) * 2 * math.pi
            else:
                rot += round((hr - rot) / (2 * math.pi)) * 2 * math.pi
            prev = rot
            pts[f] = (hx + d.x, hy + d.y, rot)
        steps.add(fb - 1)                # pop on the cut's own frame: to the next shot's staging, or home
        if fb not in pts:
            pts[fb] = home(fb)
        used += 1
    # the song's setup switches (band moves between mic layouts), where no shot is staging him
    switches = _switch_frames(arm, start_frame)
    for F in switches:
        if not any(a <= F <= b for a, b in spans):
            pts[F] = home(F); steps.add(F)
    if len(switches) > 1 and start_frame not in pts and not any(a <= start_frame <= b for a, b in spans):
        pts[start_frame] = home(start_frame); steps.add(start_frame)
    if not pts:
        return
    act = arm.animation_data.action if arm.animation_data else None
    if act is None:
        return
    # a later shot's frames win over an earlier shot's "home" key
    frames = sorted(pts)
    for i, (path, idx) in enumerate((('location', 0), ('location', 1), ('rotation_euler', 2))):
        fc = new_fcurve(act, arm, path, idx, 'Scene staging')
        fc.keyframe_points.clear()
        fc.keyframe_points.add(len(frames))
        fc.keyframe_points.foreach_set('co', [x for f in frames for x in (f, pts[f][i])])
        for kp, f in zip(fc.keyframe_points, frames):
            kp.interpolation = 'CONSTANT' if f in steps else 'LINEAR'
        fc.update()
    # his height too: each set / setup has its own floor (greenscreen 34.5, Abbey 0, a riser...). This action is the
    # clip's, made after the set switches were keyed, so without this he'd keep the first set's height all song
    hz = [(f, (_home_at(arm, f, start_frame) or tuple(arm['tbrb_home']))[2]) for f in frames]
    fc = new_fcurve(act, arm, 'location', 2, 'Scene staging')
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(hz))
    fc.keyframe_points.foreach_set('co', [x for q in hz for x in q])
    for kp in fc.keyframe_points:
        kp.interpolation = 'CONSTANT'
    fc.update()
    if used:
        log("  scene staging: %d shot(s); he pops onto each shot's spot and the clip's own root motion walks him"
            % used)
    if len(switches) > 1:
        log("  setup switches: he moves to his spot for each of the song's %d band setups" % len(switches))


def setup_pedal_feet(arm, kit, log, mocap=False):
    """Ringo's toe joints locked onto the kit's toe spots (bone_R-toe_kick on the kick pedal, bone_L-toe_hihat on the
    hi-hat pedal): a helper bone under each ankle with its tip on the toe joint, IK'd through ankle-knee-thigh"""
    _switch(arm, 'ik_feet', 1.0, "Ringo's feet locked on the kick and hi-hat pedals")
    done = []
    for side, spot in PEDAL_SPOTS:
        ank, local = toe_point(arm, side)
        if not ank or spot not in kit.data.bones:
            continue
        pb = arm.pose.bones[ank]
        for c in [c for c in pb.constraints if c.name == 'Pedal IK']:
            pb.constraints.remove(c)   # older version pinned the ankle tip
        A = arm.data.bones[ank]
        pt = A.matrix_local @ local
        helper = _small_bone(arm, 'bone_%s-toe_ik.mesh' % side, ank, pt, pt - A.head_local)
        c = _ik(arm.pose.bones[helper], 'Pedal IK', kit, spot, 4, False)
        if mocap:
            _drive(c, arm, 'ik_feet*mocap_free', ['ik_feet', 'mocap_free'])
        else:
            _drive(c, arm, 'ik_feet', ['ik_feet'])
        done.append(side)
    log("  feet: %s toe joints locked on the pedals" % ("+".join(done) or "none"))


# ---------------------------------------------------------------- see-through in Solid view
def _fades(sock, tree, deep=0):
    """does this socket end up as how see-through the surface is (a shader mix or a Principled's alpha), also inside groups"""
    for l in sock.links:
        n, to = l.to_node, l.to_socket
        if n.type == 'MIX_SHADER':
            if to == n.inputs[0]:
                return True
        elif n.type == 'BSDF_PRINCIPLED':
            if to.name == 'Alpha':
                return True
        elif n.type == 'GROUP' and n.node_tree and deep < 8:
            for g in n.node_tree.nodes:
                if g.type == 'GROUP_INPUT' and any(o.identifier == to.identifier and _fades(o, n.node_tree, deep + 1) for o in g.outputs):
                    return True
        elif deep < 8 and n.type in ('REROUTE', 'MATH', 'MAP_RANGE', 'CLAMP', 'VALTORGB'):
            if any(_fades(o, tree, deep + 1) for o in n.outputs):
                return True
    return False


def see_through_alpha(had=()):
    """Solid view cuts a picture out by its alpha only when that is 'Straight'. The Milo Toolset makes every picture 'Channel Packed', because
    most alphas are shine: straight, a shiny coat is full of holes. So: straight for what the game draws see-through (strings, hair, lashes,
    glass), packed for the rest. Rendered view stays the same. -> how many pictures"""
    use = {}
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        nt = m.node_tree; tex = [n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image]
        game = next((n for n in nt.nodes if n.type == 'GROUP' and 'Use Alpha' in n.inputs and 'Alpha Cut' in n.inputs), None)
        for n in tex:
            a = n.outputs['Alpha']
            if game:        # the toolset's own material says what the game does with it
                see = (game.inputs['Use Alpha'].default_value > .5 or game.inputs['Alpha Cut'].default_value > .5) and \
                    any(l.to_node == game and l.to_socket.name == 'Diffuse Alpha' for l in a.links)
            else:
                see = _fades(a, nt)
            use.setdefault(n.image, []).append((n, see))
        first = next((n for n in tex if n.name == 'Milo_Diffuse'), None)
        if first and nt.nodes.active is None:       # the one Solid view shows
            nt.nodes.active = first
    done = 0
    for im, us in use.items():
        if (im in had and not im.get('milo_texture')) or im.source not in ('FILE', 'GENERATED') or im.alpha_mode != 'CHANNEL_PACKED' or not im.size[0]:
            continue
        if not any(see for _, see in us):
            continue
        if not all(see for _, see in us):           # the same picture is see-through on one thing and shine on another: one each
            import numpy as np
            px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px)
            if px[3::4].min() > .98:
                continue
            two = bpy.data.images.new(im.name + ' see-through', im.size[0], im.size[1], alpha=True)
            two.colorspace_settings.name = im.colorspace_settings.name; two.pixels.foreach_set(px); two.pack()
            for n, see in us:
                if see:
                    n.image = two
            im = two
        im.alpha_mode = 'STRAIGHT'; done += 1
    return done


def with_see_through(cls):
    """an import that reads its materials and leaves its pictures right for Solid view"""
    run = cls.execute

    def execute(self, context):
        had = set(bpy.data.images)
        milo_tool('texture_importer')       # reads Paul's stripped Rickenbacker right (plain_mat): first, or his bass is already in without its picture
        out = run(self, context)
        if 'FINISHED' in out:
            try:
                see_through_alpha(had)
            except Exception as e:
                print('[TBRB] see-through pictures:', e)
        return out
    cls.execute = execute
    return cls


@with_see_through
class IMPORT_OT_tbrb_song(bpy.types.Operator, ImportHelper):
    """Bake one Beatle's whole performance of a song (body, song clips, hands, feet, chords) onto the selected game rig"""
    bl_idname = "import_anim.tbrb_song"
    bl_label = "Import TBRB Song Performance"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".mid"
    filter_glob: StringProperty(default="*.mid", options={'HIDDEN'})

    member: bpy.props.EnumProperty(
        name="Beatle", default='AUTO',
        items=[('AUTO', "From rig name", ""), ('john', "John", ""), ('paul', "Paul", ""),
               ('george', "George", ""), ('ringo', "Ringo", "")])
    era: bpy.props.EnumProperty(
        name="Era", default='AUTO',
        items=[('AUTO', "From venue", "Early for Cavern/Sullivan/Shea/Budokan, otherwise late (dream)"),
               ('early', "Early", ""), ('dream', "Late (dream)", "")])
    tempo: bpy.props.EnumProperty(
        name="Tempo", default='AUTO',
        items=[('AUTO', "From song.json", ""), ('slow', "Slow", ""), ('medium', "Medium", ""), ('fast', "Fast", "")])
    body: BoolProperty(name="Body (director track)", default=True)
    hist: BoolProperty(name="Song clips (hist)", default=True)
    hands: BoolProperty(name="Hands (sticks / strum / pick)", default=True)
    feet: BoolProperty(name="Feet (kick / hi-hat pedals)", default=True)
    chords: BoolProperty(name="Chord fingers", default=True)
    frets: BoolProperty(name="Fret hand (copy transforms + IK)", default=True,
                        description="Key Fret_1..Fret_17 copy-transforms on the attached guitar's bone_target_fret "
                                    "from notes 41-57, and IK the fret hand onto it")
    fret_max_gap: IntProperty(name="Fret slide gap (frames)", default=120, min=0, max=600,
                              description="Like MIDI.py's MAX_FRET_TRANSITION_GAP: the hand slides from one fret to the "
                                          "next across gaps up to this long; a longer gap lets go of the neck")
    guitar_hands: BoolProperty(name="Hand IK (pinned offsets)", default=True,
                               description="Pin the fret hand to an offset under the guitar's fret target, pull the "
                                           "strum hand toward the strum spot, add pegs IK, twist bones and the "
                                           "ik_fret / ik_strum / ik_pegs switches")
    fret_offset: bpy.props.FloatVectorProperty(name="Fret hand offset", default=FRET_HAND_OFFSET, size=3,
                                               description="Where the hand sits relative to the fret target")
    strum_pull: FloatProperty(name="Strum pull", default=STRUM_PULL, min=0.0, max=1.0,
                              description="Right-handed players: strum-hand IK influence toward the strum spot")
    lefty_fret_offset: bpy.props.FloatVectorProperty(name="Lefty fret offset", default=LEFTY_FRET_OFFSET, size=3,
                                                     description="Paul: where his fret hand sits on the fret target")
    lefty_strum_pull: FloatProperty(name="Lefty strum pull", default=LEFTY_STRUM_PULL, min=0.0, max=1.0)
    twist: BoolProperty(name="Twist bones follow", default=True)
    switch: BoolProperty(name="Instrument switches", default=True,
                         description="Follow the song's inst0 / inst1 / inst2 changes (body set, hands, frets, hand IK)")
    scenes: BoolProperty(name="Scene mocap", default=True,
                         description="Play the venue's staged mocap from the song's camera shots (like Birthday's trio "
                                     "jam) and move the Beatles to where the shot stages them")
    audio: BoolProperty(name="Song audio", default=True,
                        description="Put <song>.mp3 from the audio folder in the sequencer (skipped if there isn't one)")
    audio_folder: StringProperty(name="Audio folder", default=AUDIO_FOLDER, subtype='DIR_PATH',
                                 description="Folder with the songs exported from the .moggs, named like the song "
                                             "folders (ifeelfine.mp3)")
    audio_frame: IntProperty(name="Audio frame", default=AUDIO_FRAME,
                             description="Frame the audio starts on, with the start frame at 1 (moves with the start frame)")
    kit_fit: bpy.props.EnumProperty(name="Place kit by", default='GAME',
                          items=[('GAME', "Game layout", "Where the game puts it: at the drummer's origin, seat under "
                                                        "his hips"),
                                 ('STICKS', "Stick hits", "Where the stick clips' hits land on the drums and cymbals "
                                                         "(the feet are pulled onto the pedals by IK)"),
                                 ('FEET', "Feet", "Where his feet rest on the pedals (the sticks are pulled onto the "
                                                  "drums by IK)")])
    sticks: BoolProperty(name="Drumsticks (if missing)", default=True,
                         description="Ringo: if he has no stick meshes on bone_L-stick / bone_R-stick, add the ones from "
                                     "drumsticks.fbx (shipped with the add-on)")
    stick_pins: BoolProperty(name="Pin sticks to the kit", default=True,
                             description="Ringo: IK each stick tip onto the kit target it hits, on the hit")
    pin_ramp: FloatProperty(name="Stick pin ramp (frames)", default=5.0, min=0.5, max=15.0)
    pin_hold: FloatProperty(name="Stick IK hold", default=0.6, min=0.0, max=1.0,
                            description="Ringo: how much the stick stays pinned between close hits on the same drum")
    lean: BoolProperty(name="Lean for far hits", default=True,
                       description="Ringo: when a drum or cymbal is further out than his hit clip reaches, his body "
                                   "leans in through the IK (otherwise only his arm reaches)")
    lean_from: FloatProperty(name="Arm slack (in)", default=LEAN_FROM, min=1.0, max=20.0,
                             description="Ringo: inches short of a straight arm where his body starts turning / bending toward a far hit "
                                         "(bigger = leans more often)")
    hihat_travel: FloatProperty(name="Hi-hat travel", default=1.0, min=0.5, max=3.0,
                                description="Ringo: how far the hi-hat closes when his foot is down (1 = the game's "
                                            "pedal clip; more pushes the top cymbal further down)")
    relaxed: BoolProperty(name="Relaxed drumming", default=True,
                          description="Ringo: soft (tap) clips for normal hits, smoother blends between hits, stick IK held "
                                      "between close hits")
    groove: FloatProperty(name="Groove (body_add)", default=1.0, min=0.0, max=1.5,
                          description="Ringo: strength of the game's additive drum body clips (char/ringo/body_add)")
    game_tips: BoolProperty(name="Sticks: game's tip targets", default=True,
                            description="Ringo: place the stick tips the game's way - each clip's bone_<hand>-tip_<piece> "
                                        "keys, on the kit's bone_target_<piece> (off: nudge the clip's tip onto the drum)")
    kit: BoolProperty(name="Drum kit (attach + animate)", default=True,
                      description="Ringo: put the kit armature (bone_drumbase) on his origin, parent it to him, and "
                                  "bake each drum / cymbal / pedal hit onto it")
    lipsync: BoolProperty(name="Lipsync (visemes)", default=True,
                          description="Key the face from songs/<song>/gen/lipsync/<member>.lipsync using the "
                                      "VISEME_* actions in this file, and keep the viseme_* weights")
    chord_map: StringProperty(name="Extra chord notes", default=DEFAULT_CHORDS,
                              description="Optional overrides, 'MIDI note: clip' comma separated. The game's own fret "
                                          "mapping (string / chord notes + finger / quality flags) is always used")
    split_tracks: BoolProperty(name="Separate tracks (Body / Playing / Visemes)", default=False,
        description="Put the bake on 3 NLA tracks you can mute one by one: body, instrument playing (arms, hands, "
                    "fingers, pick / sticks) and the face")
    root_motion: BoolProperty(name="Root motion", default=True,
                              description="Let the hips travel the way the clips do, so the feet stay planted (off: hips "
                                          "held over the spot, feet can slide)")
    max_seconds: FloatProperty(name="Limit (s)", default=0.0, min=0.0,
                               description="Only bake this many seconds (0 = the whole song)")
    start_frame: IntProperty(name="Start frame", default=1)

    def execute(self, context):
        arm = context.active_object
        if not arm or arm.type != 'ARMATURE':
            self.report({'ERROR'}, "Select the game rig (an Armature) first")
            return {'CANCELLED'}
        member = guess_member(arm) if self.member == 'AUTO' else self.member
        if not member:
            self.report({'ERROR'}, "Can't tell which Beatle this rig is; pick one in the options")
            return {'CANCELLED'}
        lines = []

        def log(s):
            lines.append(s); print("[TBRB song]", s)
        if ensure_30fps(context.scene):
            log("scene set to 30 fps")
        opts = dict(era=None if self.era == 'AUTO' else self.era,
                    tempo=None if self.tempo == 'AUTO' else self.tempo,
                    body=self.body, hist=self.hist, hands=self.hands, feet=self.feet, chords=self.chords, kit=self.kit,
                    relaxed=self.relaxed, groove=self.groove, switch=self.switch,
                    chord_map=self.chord_map, max_seconds=self.max_seconds or None, hihat_travel=self.hihat_travel,
                    scenes=self.scenes)
        try:
            end, fn = plan_song(self.filepath, member, opts, log)
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        scene = context.scene
        fps = scene.render.fps / scene.render.fps_base
        wm = context.window_manager
        wm.progress_begin(0, 100)
        extra = opts.get('_extra', {})
        face = None
        if self.lipsync:
            face = FaceTrack(arm, extra.get('lipsync'), log)
            if not face.ok:
                face = None
        try:
            song = os.path.splitext(os.path.basename(self.filepath))[0]
            act = bake_song(arm, "%s_%s" % (song, member), end, fn, self.start_frame, fps, self.root_motion,
                            progress=lambda a, b: wm.progress_update(int(100 * a / max(b, 1))), face=face)
        finally:
            wm.progress_end()
        if hasattr(arm.animation_data, "action_slot") and act.slots:
            arm.animation_data.action_slot = act.slots[0]     # live before the hand set-up measures his fingers
        guitars = extra.get('guitars') or []
        multi = len(extra.get('segments') or []) > 1
        if self.frets and guitars:
            first = True
            for g in guitars:
                guitar = find_guitar(arm, g['inst'])
                if guitar is None:
                    log("  frets: no %s rig attached to %s (an armature with bone_target_fret.mesh, parented "
                        "or constrained to the rig)" % (g['inst'] or 'guitar', arm.name))
                    continue
                tag = g['inst'] if multi else ''
                setup_frets(arm, guitar, g['side'], g.get('offset'), g['frets'], self.start_frame, fps,
                            self.fret_max_gap, "%s_%s%s" % (song, member, ('_' + tag) if tag else ''), log)
                if self.guitar_hands:
                    ex = dict(extra); ex['fret_side'] = g['side']; ex['chord_track'] = g.get('chords'); ex['strum_track'] = g.get('strum')
                    try:
                        setup_guitar_hands(arm, guitar, ex, log, offset=tuple(self.fret_offset),
                                           strum_pull=self.strum_pull, twist=self.twist,
                                           lefty_offset=tuple(self.lefty_fret_offset),
                                           lefty_strum_pull=self.lefty_strum_pull,
                                           tag=tag, spans=g['spans'] if multi else None, act=act,
                                           start_frame=self.start_frame, scene_fps=fps, cleanup=first)
                    except Exception as e:
                        log("  hand IK failed: %s" % e)
                first = False
        if hasattr(arm.animation_data, "action_slot") and act.slots:
            arm.animation_data.action_slot = act.slots[0]
        if self.twist:
            _autotwist(arm)
        if member == 'ringo' and self.sticks and not has_drumsticks(arm):
            coll = arm.users_collection[0] if arm.users_collection else context.scene.collection
            try:
                attach_drumsticks(arm, coll, log, find_root(self.filepath))
            except Exception as e:
                log("  drumsticks failed: %s" % e)
            _activate(arm)
        if member == 'ringo' and self.kit:
            kit = find_kit(arm)
            if kit is None:
                log("  kit: no drum kit armature (one with bone_drumbase.mesh) in this scene")
            else:
                keys, nframes = bake_song.last
                notes_ = extra.get('notes', [])
                hits = stick_hits(notes_, cymbal_grabs(notes_))
                off, n = fit_kit_offset(arm, kit, keys, hits, self.start_frame, fps, nframes)
                place_kit(arm, kit, off)
                how = "his feet on the pedals"
                unsplit_stool(kit, log)
                if self.kit_fit == 'GAME':
                    # the game's own layout: the kit sits at the drummer's origin, which puts the seat right under
                    # his hips and the drums where its stick clips were made for
                    off = Vector(); how = "the game's layout (kit at his origin, seat under him)"
                    place_kit(arm, kit, off)
                elif self.kit_fit == 'STICKS':
                    bpy.context.view_layer.update()
                    off2, n2, res = fit_kit_to_sticks(arm, kit, keys, hits, fps, nframes, off)
                    if n2:
                        log("  kit: moved (%.1f, %.1f, %.1f) from the feet fit so the stick hits land on the kit "
                            "(left over: median %.1f in)" % ((off2 - off).x, (off2 - off).y, (off2 - off).z, res))
                        off, n = off2, n2
                        place_kit(arm, kit, off)
                        how = "the stick hits"
                nm = rig_kit_meshes(kit, context.scene)
                if nm:
                    log("  kit: hooked %d kit mesh(es) to %s (Armature modifier + parent)" % (nm, kit.name))
                log("  kit: %s parented to %s, placed at (%.1f, %.1f, %.1f) from %s (%d samples)"
                    % (kit.name, arm.name, off.x, off.y, off.z, how, n))
                hist_ = extra.get('hist')
                mocap = hist_ is not None and any(a_ for _, _, _, a_ in hist_.spans)
                if mocap:
                    arm['mocap_free'] = 1.0
                    key_play_curve(arm, act, 'mocap_free', None, hist_, end, self.start_frame, fps)
                    log("  song mocap: runs everything while it plays (stick / pedal IK and lean let go)")
                if self.feet:
                    setup_pedal_feet(arm, kit, log, mocap)
                if self.stick_pins:
                    setup_stick_pins(arm, kit, hits, act, self.start_frame, fps, self.pin_ramp, log,
                                     hold=self.pin_hold if self.relaxed else 0.0, keys=keys,
                                     lean=self.lean, lean_from=self.lean_from,
                                     mocap=hist_.arms_weight if mocap else None,
                                     tracks=extra.get('stick_tracks') if self.game_tips else None)
                kf = extra.get('kit_frame')
                if kf:
                    kact = bake_song(kit, "%s_kit" % act.name, end, kf, self.start_frame, fps, True)
                    if hasattr(kit.animation_data, "action_slot") and kact.slots:
                        kit.animation_data.action_slot = kact.slots[0]
                    log("  kit: drum / cymbal / pedal hits baked (%s)" % kact.name)
                if self.stick_pins and GRAB_GAME_TIP and any(p_.endswith('_grab') for _, _, p_ in hits):
                    try:      # last: the cymbals are posed now (their hit / grab clips are baked)
                        refine_grab_grips(arm, kit, hits, self.start_frame, fps, log,
                                          hist_.arms_weight if mocap else None, end)
                    except Exception as e:
                        log("  cymbal grabs: grip skipped (%s)" % e)
        roots_ = extra.get('venue_roots') if self.scenes else None
        if roots_ or len(arm.get('tbrb_homes') or []) > 5:
            try:
                key_scene_moves(arm, member, roots_ or [], self.start_frame, fps, end, log)
                if roots_:
                    hide_kit_while_staged(arm, roots_, self.start_frame, fps, log, member)
            except Exception as e:
                log("  scene moves failed: %s" % e)
        if self.audio:
            try:
                add_song_audio(scene, song, bpy.path.abspath(self.audio_folder),
                               self.start_frame + self.audio_frame - 1, log, os.path.dirname(os.path.abspath(self.filepath)))
            except Exception as e:
                log("  audio failed: %s" % e)
        if MIC_LEAN:
            try:
                setup_mic_lean(arm, member, os.path.dirname(os.path.abspath(self.filepath)),
                               os.path.splitext(os.path.basename(self.filepath))[0], self.start_frame, fps, end, log)
            except Exception as e:
                log("  mic lean failed: %s" % e)
        if self.split_tracks:
            try:
                split_nla_tracks(arm, act, log, "Drums" if member == 'ringo' else "Guitar")
            except Exception as e:
                log("  NLA split failed: %s" % e)
        scene.frame_start = self.start_frame
        scene.frame_end = self.start_frame + int(end * fps)
        self.report({'INFO'}, "Baked %s (%.0f s) onto %s" % (act.name, end, arm.name))
        return {'FINISHED'}

    def draw(self, context):
        lay = self.layout
        for p in ("member", "era", "tempo", "body", "hist", "hands", "feet", "chords", "chord_map", "frets",
                  "fret_max_gap", "guitar_hands", "fret_offset", "strum_pull", "lefty_fret_offset",
                  "lefty_strum_pull", "twist", "kit", "kit_fit", "sticks", "lean", "lean_from", "stick_pins", "pin_ramp", "pin_hold", "hihat_travel", "relaxed", "groove", "lipsync", "scenes",
                  "audio", "audio_folder", "audio_frame", "root_motion", "split_tracks", "max_seconds", "start_frame"):
            lay.prop(self, p)


# ================================================================== build the band for a song
#   Uses the milotoolset importers (import_scene.tbrb_skeleton / tbrb_meshes / tbrb_viseme_set) on the game folder:
#     char/<m>/gen/<m>_skeleton, char/<m>/gen/<m>_headhands_<short|long>, char/<m>/outfit/gen/<outfit>,
#     char/<m>/gen/viseme, char/instrument/gen/<instrument from song.json>
#   then wires the instrument (guitar: copy-transforms empty on bone_guitar -> offset empty (Z -90) -> guitar rig, like
#   the hand-made setup; drums: the song import places and pins the kit) and bakes the song onto each Beatle.
# ---- venue layout (world/<venue>/gen/<venue>.milo_xbox) ----
# The venue's P9WaypointConfiguration holds, for every band setup, a spot for each Beatle and each mic instance
# (WorldInstance). The setup comes from the song's song.anim "configuration" track (default kP9Paul, worldbase.dta).
# order = the BIT_kP9... flags in world/world_objects.dta (P9WaypointConfiguration), with the game's own notes:
VENUE_CONFIGS = ('kP9JohnPaul',        # george no mic, paul + john have mics
                 'kP9Paul',            # paul singing solo, george backup with john
                 'kP9GeorgeJohnPaul',  # trio at mic
                 'kP9George',          # george singing solo, john + paul backup
                 'kP9John',            # john singing solo, george + paul backup
                 'kP9Ringo', 'kP9KeyboardJohn', 'kP9KeyboardPaul', 'kP9KeyboardGeorge', 'kP9Sitar', 'kP9RingoSolo')
VENUE_DEFAULT_CONFIG = 'kP9Paul'


def venue_file(root, venue):
    p = os.path.join(root, 'world', venue, 'gen', venue + '.milo_xbox')
    return p if os.path.exists(p) else None


def _waypoint_run(body, o, n):
    """n (matrix, flag) entries at o, or None if they don't look like transforms"""
    out = []
    for k in range(n):
        q = o + k * 49
        if q + 49 > len(body):
            return None
        f = struct.unpack('>12f', body[q:q + 48])
        rows = [Vector(f[0:3]), Vector(f[3:6]), Vector(f[6:9])]
        ls = [r.length for r in rows]       # uniform scale is fine (the front mics are scaled 0.96)
        if not (0.1 < ls[0] < 10.0) or any(abs(x - ls[0]) > 0.02 * ls[0] for x in ls) or \
                any(abs(x) > 1e5 for x in f[9:12]):
            return None
        M = Matrix((rows[0], rows[1], rows[2])).transposed().to_4x4()   # milo rows are the axes
        M.translation = Vector(f[9:12])
        out.append((M, body[q + 48]))
    return out


def read_venue_layout(path):
    """{name: [(Matrix, flag) per configuration]} for every entry of the venue's P9WaypointConfiguration table: the
    Beatles, the mic WorldInstances (and mic_<member>.trans etc.). Read straight from the table (count, then
    [name][n x 49 bytes] entries), so it works when the venue's directory doesn't parse (budokan)."""
    body = milo_unpack(open(path, 'rb').read())
    pat = struct.pack('>I', 6) + b'george'
    i = body.find(pat)
    n = 0
    while i >= 0:
        n = struct.unpack('>I', body[i - 8:i - 4])[0] if i >= 8 else 0
        if 1 <= n <= 64 and _waypoint_run(body, i + 10, n):
            break
        i = body.find(pat, i + 1)
    if i < 0:
        return None, 0
    count = struct.unpack('>I', body[i - 4:i])[0]
    out = {}
    p = i
    for _ in range(count if 1 <= count <= 256 else 0):
        try:
            L = struct.unpack('>I', body[p:p + 4])[0]
        except struct.error:
            break
        if not 1 <= L <= 128:
            break
        nm = body[p + 4:p + 4 + L].decode('latin1'); p += 4 + L
        run = []
        for k in range(n):
            q = p + k * 49
            f = struct.unpack('>12f', body[q:q + 48])
            if not any(f):
                run.append(None)                 # not set for this setup
                continue
            r1 = _waypoint_run(body, q, 1)
            run.append(r1[0] if r1 else None)
        p += 49 * n
        out[nm] = run
    return out, n


def _cfg_xfm(layout, name, idx):
    """the entry's matrix for setup idx; an unset setup (all zeros, e.g. budokan's kP9Ringo) falls back to the
    first setup (kP9JohnPaul) that has one"""
    run = layout.get(name) or []
    for j in [idx] + list(range(len(run))):
        if j < len(run) and run[j] is not None:
            return run[j][0]
    return None


def _venue_mic_names(layout):
    """the mic stands among the table's entries (WorldInstances have no extension; .trans/.mesh are helpers)"""
    return [k for k in layout if k not in BAND and '.' not in k and (k.lower().startswith('mic') or
                                                                     'neumann' in k.lower())]


def _song_configs(song_dir, song):
    """the song's band setups over time: [(frame at 30 fps, config)], repeats dropped"""
    try:
        sm = song_file(song_dir, song, song + '.milo_xbox')
        keys = read_prop_keys(milo_unpack(open(sm, 'rb').read()), 'configuration')
    except Exception:
        keys = []
    out = []
    for f, v in sorted(keys, key=lambda x: x[0]):
        if v not in VENUE_CONFIGS:
            continue
        if not out or out[-1][1] != v:
            out.append((max(0.0, f), v))
    return out


def _home_at(arm, frame, start_frame=1):
    """his spot (x, y, z, rot z) at a scene frame, following the song's setup switches (arm['tbrb_homes'])"""
    hs = list(arm.get('tbrb_homes') or [])
    if not hs:
        h = arm.get('tbrb_home')
        return tuple(h) if h else None
    cur = hs[1:5]
    for k in range(0, len(hs), 5):
        if int(round(start_frame + hs[k])) <= frame + 1e-6:    # whole frames, like _switch_frames: a switch
            cur = hs[k + 1:k + 5]                               # at 341.06 lands on frame 342, not 343
    return tuple(cur)


def _switch_frames(arm, start_frame=1):
    hs = list(arm.get('tbrb_homes') or [])
    return [int(round(start_frame + hs[k])) for k in range(0, len(hs), 5)]


def _inst_base(body, name):
    """the shared directory a WorldInstance uses: <name>.inst, else the name without its 01/02 number"""
    if (name + '.inst').encode() in body:
        return name
    return name.rstrip('0123456789').rstrip('_')


def read_prop_keys(body, prop):
    """keys of one song.anim (PropAnim) track: [(frame at 30 fps, value)]; float and symbol tracks"""
    nb = prop.encode()
    i = body.find(struct.pack('>I', len(nb)) + nb)
    if i < 0:
        return []
    p = i + 4 + len(nb)
    try:
        interp, _x, ktype, cnt = struct.unpack('>4I', body[p:p + 16])
    except struct.error:
        return []
    p += 16
    if cnt > 100000:
        return []
    keys = []
    for _ in range(cnt):
        if ktype == 6:
            L = struct.unpack('>I', body[p:p + 4])[0]
            v = body[p + 4:p + 4 + L].decode('latin1'); p += 4 + L
            fr = struct.unpack('>f', body[p:p + 4])[0]; p += 4
        elif ktype == 0:
            v, fr = struct.unpack('>2f', body[p:p + 8]); p += 8
        else:
            break
        keys.append((fr, v))
    return keys


def _inline_dir(body, inst_name):
    """the (type, name) table and object chunks of a WorldInstance's shared directory stored in the venue"""
    nb = inst_name.encode()
    i = body.find(struct.pack('>I', len(nb)) + nb)
    if i < 0:
        return []
    p = i + 4 + len(nb)
    ents = []
    # skip to the first (type, name) pair
    for _ in range(64):
        try:
            L = struct.unpack('>I', body[p:p + 4])[0]
        except struct.error:
            return []
        if 2 <= L <= 32 and body[p + 4:p + 4 + L].isalpha():
            break
        p += 1
    while True:
        try:
            L = struct.unpack('>I', body[p:p + 4])[0]
            t = body[p + 4:p + 4 + L]
            if not (2 <= L <= 32 and t.isalpha()):
                break
            L2 = struct.unpack('>I', body[p + 4 + L:p + 8 + L])[0]
            nm = body[p + 8 + L:p + 8 + L + L2]
            if not (1 <= L2 <= 128 and all(32 <= c < 127 for c in nm)):
                break
        except struct.error:
            break
        ents.append((t.decode(), nm.decode()))
        p += 8 + L + L2
    m = body.find(b'\xad\xde\xad\xde', p)
    out = []
    for t, nm in ents:
        n2 = body.find(b'\xad\xde\xad\xde', m + 4)
        if m < 0 or n2 < 0:
            break
        out.append((t, nm, body[m + 4:n2]))
        m = n2
    return out


def build_venue_props(path, names, coll, log):
    """meshes (with their textures) of the named WorldInstances, from the venue's own shared directories:
    one object per instance base (mic_sullivan01 / 02 -> mic_sullivan.inst), returned as {base: [objects]}"""
    mi = milo_tool('mesh_importer')
    ti = milo_tool('texture_importer')
    if mi is None:
        log("venue props: milotoolset's mesh importer isn't loaded")
        return {}
    body = milo_unpack(open(path, 'rb').read())
    src = os.path.basename(path)
    built = {}
    for nm in names:
        base = _inst_base(body, nm)
        if base in built:
            continue
        objs = []
        texs, mats = {}, {}
        items = _inline_dir(body, base + '.inst')
        for t, n, ch in items:
            try:
                if t == 'Tex' and ti:
                    texs[n] = ti.parse_tex(ch, n)
                elif t == 'Mat' and ti:
                    mats[n] = ti.parse_mat(ch, n)
            except Exception as e:
                log("venue props: %s %s not read (%s)" % (t, n, e))
        for t, n, ch in items:
            if t != 'Mesh':
                continue
            try:
                md = mi.parse_mesh_entry(ch, n)
                o = mi.build_mesh_object(bpy.context, md, None, src)
            except Exception as e:
                log("venue props: mesh %s not read (%s)" % (n, e))
                continue
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
            lx = md.get('local_xfm') or [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
            o['tbrb_local_xfm'] = [float(x) for x in lx]      # its spot inside the instance (the mic up the stand)
            objs.append(o)
        if ti:
            for mn, slots in mats.items():
                try:
                    mat = mi.milo_material(mn, src)
                    imgs = {}
                    for role, key in (('diffuse', 'diffuse'), ('normal', 'normal'), ('specular', 'specular')):
                        tn = slots.get(key)
                        imgs[role] = ti.build_image(tn, texs[tn], role) if tn in texs else None
                    imgs.setdefault('emissive', None); imgs.setdefault('detail', None)
                    ti.build_material_tree(mat, slots, imgs)
                    ti.fill_material_settings(mat, slots, imgs)
                except Exception as e:
                    log("venue props: material %s untextured (%s)" % (mn, e))
        built[base] = objs
        log("venue props: %s from %s.inst (%d mesh%s)" % (base, base, len(objs), '' if len(objs) == 1 else 'es'))
    return built


# ---------------------------------------------------------------- dreamscape sets (abbey road, greenscreen scenes)
DREAM_SETS = True       # songs with dreamscape scenes: import their sets and show each where the song's scenetriggers
#                         switch to it (Help! love: russr greenscreen, silhouette, abbey road, performance space 04)


def milo_tree_entries(body):
    """[(type, name, chunk)] for every object of a milo, inline sub-directories included (a WorldDir holding
    RndDirs of geometry / lighting): each directory table expects its own data + one end marker per entry, nested
    ones are taken off a stack as their markers run out"""
    tabs = []
    for m in re.finditer(rb'\x00\x00\x00[\x03-\x20]([A-Za-z0-9]{0,28}Dir)', body):
        s = m.start() - 4
        if s < 0:
            continue
        try:
            rev = struct.unpack('>I', body[s:s + 4])[0]
            if not 10 <= rev <= 40:
                continue
            p = s + 4
            L = struct.unpack('>I', body[p:p + 4])[0]; p += 4 + L
            L = struct.unpack('>I', body[p:p + 4])[0]
            if L > 128 or not all(32 <= c < 127 for c in body[p + 4:p + 4 + L]):
                continue
            p += 4 + L + 8
            cnt = struct.unpack('>I', body[p:p + 4])[0]; p += 4
            if cnt > 20000:
                continue
            ents = []
            for _ in range(cnt):
                L = struct.unpack('>I', body[p:p + 4])[0]; t = body[p + 4:p + 4 + L]
                if not (2 <= L <= 32 and t.isalnum()):
                    raise ValueError
                p += 4 + L
                L = struct.unpack('>I', body[p:p + 4])[0]; n = body[p + 4:p + 4 + L]
                if not (1 <= L <= 200 and all(32 <= c < 127 for c in n)):
                    raise ValueError
                p += 4 + L
                ents.append((t.decode(), n.decode()))
            tabs.append((s, ents))
        except (ValueError, struct.error):
            pass
    marks = [m.start() for m in re.finditer(re.escape(b'\xad\xde\xad\xde'), body)]
    out, stack, ti, prev = [], [], 0, 0
    for mk in marks:
        while ti < len(tabs) and tabs[ti][0] < mk:
            stack.append([tabs[ti][1], -1]); ti += 1
        if stack:
            top = stack[-1]
            if top[1] >= 0:
                t, n = top[0][top[1]]
                out.append((t, n, body[prev:mk]))
            top[1] += 1
            if top[1] >= len(top[0]):
                stack.pop()
        prev = mk + 4
    return out


_SET_PATHS = {}


def find_set_milo(root, name):
    """world/dreamscape/**/<name>.milo_xbox (a tiny '...default' scene loads its numbered base: abbeyroad01)"""
    d = os.path.join(root, 'world', 'dreamscape')
    if d not in _SET_PATHS:
        idx = {}
        for dp, dn, fn in os.walk(d):
            for f in fn:
                if f.endswith('.milo_xbox'):
                    idx.setdefault(f[:-10].lower(), os.path.join(dp, f))
        _SET_PATHS[d] = idx
    idx = _SET_PATHS[d]
    n = name.lower()
    p = idx.get(n)
    if p and os.path.getsize(p) < 20000:
        mm = re.match(r'([a-z_]+?\d+)', n)
        if mm and mm.group(1) != n and mm.group(1) in idx:
            p = idx[mm.group(1)]
    return p


# ---- the set milo reader: walks a milo object by object (inline RndDirs, WorldInstances with their inline prop
#      directories, geometry-less copies), so nothing is guessed from end markers. Only the layouts The Beatles: Rock
#      Band uses. Earlier versions borrowed alliwantisyou3471 / neotame4's io_import_milo for this; it isn't needed any more.
class _SetMilo:
    END = b'\xad\xde\xad\xde'

    def __init__(self, body):
        self.b, self.o, self.spans = body, 0, {}

    def num(self, fmt='>I'):
        v = struct.unpack_from(fmt, self.b, self.o); self.o += struct.calcsize(fmt)
        return v[0] if len(v) == 1 else v

    def flag(self):
        self.o += 1
        return self.b[self.o - 1] != 0

    def text(self):
        n = self.num()
        if n > 1024 or self.o + n > len(self.b):
            raise ValueError('not a text at %d' % self.o)
        self.o += n
        return self.b[self.o - n:self.o].decode('latin1')

    def texts(self):
        n = self.num()
        if n > 20000:
            raise ValueError('not a list at %d' % self.o)
        return [self.text() for _ in range(n)]

    def to_end(self):
        """on past the object's end marker. What follows one is the next object's version number (or a directory's)"""
        k = self.o
        while True:
            k = self.b.find(self.END, k)
            if k < 0:
                raise ValueError('no end marker after %d' % self.o)
            nx = self.b[k + 4:k + 8]
            if len(nx) < 4 or (nx[0] == 0 and nx[2] == 0):
                break
            k += 1
        self.o = k + 4

    # script values: [value, ...] with nested lists
    def script(self):
        if not self.flag():
            return []
        return self.script_list()

    def script_list(self):
        n = self.num('>H'); self.num(); out = []
        for _ in range(n):
            t = self.num()
            out.append(self.num() if t == 0 else self.num('>f') if t == 1 else
                       self.script_list() if t in (16, 17, 19) else self.text())
        return out

    def notes(self):
        rev = self.num(); self.text(); self.script()
        if rev:
            self.text()

    def place(self, rev=None):
        if (self.num() if rev is None else rev) < 9:
            raise ValueError('old transform')
        a = self.num('>12f'); w = self.num('>12f'); self.num(); self.text(); self.flag()
        return types.SimpleNamespace(local_xfm=a, world_xfm=w, parent=self.text())

    def anim(self):
        if self.num() < 4:
            raise ValueError('old anim')
        self.num('>f')
        return self.num()

    def draw(self):
        rev = self.num(); show = self.flag(); self.num('>4f')
        order = self.num('>f') if rev > 2 else 0.0
        if rev > 3:
            self.num()
        return types.SimpleNamespace(showing=show, order=order)

    # directories
    def object_dir(self, d, kind, proxy):
        """the part every directory shares -> (inline?, file). d gets the entries of the directories written inside it"""
        rev = self.num()
        if not 22 <= rev <= 25:
            raise ValueError('directory version %d' % rev)
        self.num(); self.text()
        n = self.num(); self.o += 48 * n; self.num()
        inl = self.flag(); path = self.text()
        self.texts(); self.flag()
        for _ in self.texts():
            d.inner += self.directory().entries
        d.persist = self.flag() if kind == 'WorldInstance' else False
        if not (kind == 'WorldInstance' and proxy):
            self.text(); self.text(); self.script(); self.text()
        return inl, path

    def dir_head(self, d, kind, proxy=False):
        """a directory object from its version number on, up to its shared part; what follows is skipped"""
        if kind != 'ObjectDir':
            rev = self.num()
            if kind == 'WorldInstance':
                d.rev, d.file = rev, self.text(); self.num()
            elif kind == 'WorldDir':
                if rev & 0xFFFF <= 20:
                    self.num('>2f')
                self.text(); self.num(); self.num()
            elif kind in ('PanelDir', 'Character'):
                self.num()
        return self.object_dir(d, kind, proxy)

    def persistent(self, d):
        """what an instance keeps for itself: its spot in the set, and its own copies of some objects"""
        self.o += 13; self.anim(); self.draw(); t = self.place(); self.text(); self.text()
        if d.rev > 1:
            if d.rev > 2:
                self.num('>2I')
            own = [(self.text(), self.text()) for _ in range(self.num())]
            for _ in own:
                self.to_end()
        self.to_end()
        return types.SimpleNamespace(trans=t)

    def directory(self):
        rev = self.num()
        if not 20 <= rev <= 27:
            raise ValueError('milo version %d at %d' % (rev, self.o))
        d = types.SimpleNamespace(kind=self.text(), name=self.text(), inner=[], persist=False, rev=0, file='')
        self.num('>2I')
        ents = [types.SimpleNamespace(type=self.text(), name=self.text(), obj=None, dir=None) for _ in range(self.num())]
        if d.kind in ('ObjectDir', 'RndDir', 'EndingBonusDir', 'PanelDir', 'WorldDir', 'WorldInstance', 'Character', 'CharClipSet', 'SynthDir'):
            self.dir_head(d, d.kind)
        self.to_end()
        for e in ents:
            a = self.o
            self.entry(e, d)
            self.spans[id(e)] = (a, self.o)
        d.entries = ents + d.inner
        return d

    def entry(self, e, d):
        if e.type in ('ObjectDir', 'RndDir', 'EndingBonusDir', 'WorldInstance', 'Character', 'CharClipSet', 'SynthDir'):
            o = e.obj = types.SimpleNamespace(inner=d.inner, persist=False, rev=0, file='', file_path='')
            inl, path = self.dir_head(o, e.type, True)
            if e.type != 'WorldInstance':
                self.to_end()
                if inl and path:
                    e.dir = self.directory(); d.inner += e.dir.entries
                return
            o.file_path = o.file
            if not o.persist:
                e.dir = self.directory(); d.inner += e.dir.entries
                if e.dir.kind == 'WorldInstance':
                    if e.dir.persist:
                        e.dir.directory = types.SimpleNamespace(persistent_objects=self.persistent(o))
                    return
            o.persistent_objects = self.persistent(o)
            return
        a = self.o
        try:
            e.obj = self.simple(e.type)
            if self.b[self.o:self.o + 4] == self.END:
                self.o += 4; return
        except (ValueError, struct.error, IndexError):
            pass
        if e.type != 'Mesh':        # (a mesh is only read up to its geometry)
            self.o = a
        self.to_end()

    def simple(self, kind):
        N = types.SimpleNamespace
        if kind == 'Mesh':
            self.num(); self.notes(); t = self.place(); dr = self.draw(); self.text()
            return N(trans=t, draw=dr, geom_owner=self.text())
        if kind == 'Group':
            self.num(); self.notes(); self.anim(); t = self.place()
            o = types.SimpleNamespace(trans=t, draw=self.draw()); self.o = self.b.index(self.END, self.o)
            return o
        if kind == 'Trans':
            rev = self.num(); self.notes(); return self.place(rev)
        if kind == 'TransAnim':
            if self.num() < 6:
                raise ValueError
            self.notes(); o = N(anim=N(rate='fps' if self.anim() in (0, 2, 4) else 'beat'), object=self.text())
            o.rot_keys = [(self.num('>4f'), self.num('>f')) for _ in range(self.num())]
            o.pos_keys = [(self.num('>3f'), self.num('>f')) for _ in range(self.num())]
            self.text(); self.flag(); self.flag()
            o.scale_keys = [(self.num('>3f'), self.num('>f')) for _ in range(self.num())]
            self.o = self.b.index(self.END, self.o)
            return o
        if kind == 'PropAnim':
            rev = self.num(); self.notes(); self.anim(); o = N(prop_keys=[])
            for _ in range(self.num()):
                ty = self.num(); self.num(); tgt = self.text(); path = self.script(); ip = self.num(); self.text(); self.num()
                if rev >= 13:
                    self.flag()
                val = {0: lambda: self.num('>f'), 1: lambda: self.num('>4f'), 2: lambda: (self.text(), self.text())[1],
                       3: self.flag, 4: lambda: self.num('>4f'), 5: lambda: self.num('>3f'), 6: self.text}[ty]
                keys = [N(value=val(), pos=self.num('>f')) for _ in range(self.num())]
                o.prop_keys.append(N(
                    target=tgt, path=path, keys=keys,
                    type_1='kProp' + ('Float', 'Color', 'Object', 'Bool', 'Quat', 'Vector3', 'Symbol')[ty],
                    interpolation=('kStep', 'kLinear', 'kSpline', 'kSlerp', 'kHermite', 'kEaseIn', 'kEaseOut')[ip]))
            self.o = self.b.index(self.END, self.o)
            return o
        raise ValueError


def _xfm_matrix(f):
    M = Matrix((f[0:3], f[3:6], f[6:9])).transposed().to_4x4()
    M.translation = Vector(f[9:12])
    return M


def _parse_screen_mask(ch):
    """RndScreenMask (rev 2): drawable showing at byte 21, draw order right before the material name, then the
    colour (rgba), the screen rect (x, y, w, h, 0..1) and use_cam_rect -> dict, or None"""
    if not ch or len(ch) < 60:
        return None
    try:
        p = None
        for k in range(30, min(len(ch) - 4, 120)):
            L = struct.unpack('>I', ch[k:k + 4])[0]
            if 4 < L < 80 and ch[k + 4:k + 4 + L].endswith(b'.mat'):
                p = k; break
        if p is None and len(ch) >= 46 + 33:
            p = 42                                      # no material: the name is empty, at its usual spot
        if p is None:
            return None
        L = struct.unpack('>I', ch[p:p + 4])[0]
        mat = ch[p + 4:p + 4 + L].decode('latin1')
        q = p + 4 + L
        col = struct.unpack('>4f', ch[q:q + 16]); rect = struct.unpack('>4f', ch[q + 16:q + 32])
        return {'mat': mat, 'color': col, 'rect': rect, 'showing': bool(ch[21]),
                'order': struct.unpack('>f', ch[p - 4:p])[0], 'cam_rect': bool(ch[q + 32]) if q + 32 < len(ch) else False}
    except Exception:
        return None


def read_milo_set(path):
    """-> {'meshes': [(name, chunk, world Matrix, geom_owner, owner key)], 'texs': {name: chunk}, 'mats': {name: chunk},
    'insts': [(name, world Matrix, file_path, has_meshes)]} with every object in the milo's world space, or None"""
    try:
        walk = _SetMilo(milo_unpack(open(path, 'rb').read()))
        top = walk.directory()
    except (ValueError, struct.error, IndexError, OSError) as x:
        print("[TBRB] set reader: %s: %s" % (os.path.basename(path), x))
        return None
    spans = walk.spans
    ents = list(top.entries)
    owner = {}
    for e in ents:
        if e.type == 'WorldInstance' and e.dir is not None:
            for x in getattr(e.dir, 'entries', []):
                if x is not e:
                    owner.setdefault(id(x), e)

    def inst_local(e):
        o = e.obj
        for get in (lambda: e.dir.directory.persistent_objects.trans.world_xfm,
                    lambda: o.persistent_objects.trans.world_xfm,
                    lambda: o.rnd_dir.trans.world_xfm):
            try:
                f = get()
                if f and len(f) >= 12:
                    return _xfm_matrix(f)
            except Exception:
                continue
        return Matrix()

    memo = {}

    def world_of(e):     # the matrix of the WorldInstance chain an object sits in
        k = id(e)
        if k in memo:
            return memo[k]
        own = owner.get(k)
        M = (world_of(own) @ inst_local(own)) if own is not None else Matrix()
        memo[k] = M
        return M

    def chunk(e):
        sp = spans.get(id(e))
        if not sp:
            return None
        ch = walk.b[sp[0]:sp[1]]
        return ch[:-4] if ch.endswith(b'\xad\xde\xad\xde') else ch    # milotoolset's parsers take the object
        #                                                                      without its end marker
    out = {'meshes': [], 'texs': {}, 'mats': {}, 'insts': [], 'nodes': {}, 'anims': [], 'mesh_owner': {},
           'propanims': {}, 'triggers': {}, 'showing': {}, 'anim_names': set()}
    mi_ = milo_tool('mesh_importer')
    for e in ents:        # the transform tree: (local, world, parent) of every Mesh / Trans / Group ...
        try:
            W0 = world_of(e)
            if e.type in ('Mesh', 'Trans') or (e.type == 'Group' and e.obj is not None):
                tr = e.obj if e.type == 'Trans' else e.obj.trans
                lf, wf = getattr(tr, 'local_xfm', None), getattr(tr, 'world_xfm', None)
                par = (getattr(e.obj, 'trans_parent', '') if e.type == 'Mesh' else '') or getattr(tr, 'parent', '') or ''
                if lf and wf:
                    out['nodes'][e.name] = (_xfm_matrix(lf), W0 @ _xfm_matrix(wf), par)
            if e.type in ('Environ', 'Light', 'ParticleSys', 'Fur'):
                ch = chunk(e)
                if ch:
                    out.setdefault('fx', {})[(e.type, e.name)] = ch
            if e.type in ('Group', 'Light', 'Spotlight', 'Cam', 'Flare', 'ParticleSys') and mi_ is not None and e.name not in out['nodes']:
                ch = chunk(e)
                tr = mi_._find_trans(ch, len(ch)) if ch else None
                if tr:
                    out['nodes'][e.name] = (_xfm_matrix(tr[0]), W0 @ _xfm_matrix(tr[1]), tr[2] or '')
            elif e.type == 'TransAnim' and e.obj is not None and getattr(e.obj, 'object', ''):
                o = e.obj
                if 'fps' in str(getattr(o.anim, 'rate', 'k30_fps')):
                    out['anims'].append((o.object, list(o.rot_keys), list(o.pos_keys), list(o.scale_keys)))
            if e.type in ('PropAnim', 'TransAnim'):
                out['anim_names'].add(e.name)
            if e.type == 'PropAnim' and e.obj is not None:
                tracks = []
                for k in e.obj.prop_keys:
                    try:
                        path = ' '.join(str(c) for c in k.path)
                    except Exception:
                        continue
                    ty = str(k.type_1).split('.')[-1]
                    keys = []
                    for ev in k.keys:
                        v = getattr(ev, 'value', None)
                        if v is None and hasattr(ev, 'text_2'):
                            v = ev.text_2
                        keys.append((v, float(getattr(ev, 'pos', 0.0))))
                    tracks.append((k.target, path, ty, keys, str(k.interpolation).split('.')[-1]))
                out['propanims'][e.name] = tracks
            elif e.type == 'EventTrigger':
                ch = chunk(e)
                if ch:
                    out['triggers'][e.name] = ch
            elif e.type == 'ScreenMask':
                mk = _parse_screen_mask(chunk(e))
                if mk:
                    out.setdefault('masks', {})[e.name] = mk
                    out['showing'][e.name] = mk['showing']
            if e.type == 'Group':
                ch = chunk(e)
                if ch:
                    out.setdefault('group_chunks', {})[e.name] = ch
            if e.type in ('Mesh', 'Group') and e.obj is not None and hasattr(getattr(e.obj, 'draw', None), 'showing'):
                out['showing'][e.name] = bool(e.obj.draw.showing)
                out.setdefault('order', {})[e.name] = e.obj.draw.order
        except Exception:
            continue
    names_all = {e.name for e in ents}
    groups = {}
    for gname, ch in (out.get('group_chunks') or {}).items():      # RndGroup's object list: the names it holds
        mem, p = [], 0
        while p < len(ch) - 4:
            L = struct.unpack('>I', ch[p:p + 4])[0]
            if 3 <= L <= 96 and p + 4 + L <= len(ch):
                s_ = ch[p + 4:p + 4 + L]
                if all(32 <= c < 127 for c in s_) and s_.decode('latin1') in names_all and s_.decode('latin1') != gname:
                    mem.append(s_.decode('latin1')); p += 4 + L; continue
            p += 1
        groups[gname] = mem
    out['groups'] = groups; out['all_names'] = names_all
    for e in ents:
        try:
            if e.type == 'Mesh':
                tr = getattr(e.obj, 'trans', None)
                f = getattr(tr, 'world_xfm', None)
                M = world_of(e) @ (_xfm_matrix(f) if f and len(f) >= 12 else Matrix())
                out['meshes'].append((e.name, chunk(e), M, getattr(e.obj, 'geom_owner', '') or
                                      getattr(e.obj, 'alt_geom_owner', '') or '',
                                      id(owner.get(id(e))) if owner.get(id(e)) else 0))
                if owner.get(id(e)) is not None:
                    out.setdefault('mesh_owner', {})[e.name] = owner[id(e)].name
            elif e.type == 'Tex':
                out['texs'].setdefault(e.name, chunk(e))
            elif e.type == 'Mat':
                out['mats'].setdefault(e.name, chunk(e))
            elif e.type == 'WorldInstance':
                has = e.dir is not None and any(x.type == 'Mesh' for x in getattr(e.dir, 'entries', []))
                out['insts'].append((e.name, world_of(e) @ inst_local(e), getattr(e.obj, 'file_path', '') or '', has))
        except Exception:
            continue
    return out


SET_FX = {}             # set name -> its PropAnims, which anims each EventTrigger (.trig) starts, rest showing flags
SET_PROPANIMS = True    # play the sets' PropAnims (what shows / hides, objects moving, material fades / colours)
#                         when the song's scenetrigger fires their EventTrigger (russr_background -> background.trig)
SET_REST = {}           # set name -> {object / group / WorldInstance name: its world matrix as stored in the milo}
SET_PROPS_FOLLOW = True # the set's own props that its waypoint table moves per band setup (Abbey Road: the piano and
#                         bench, the sound screens, amps, mics, stools...) follow the setups, like the band
GREENSCREEN_FLOOR = True  # greenscreen scenes are a backdrop the game composites behind the band - there's no floor
#                           in them; add a plain floor under the band while one shows (so they don't hang in the air)
SET_ANIMS = True        # play the sets' TransAnims (russr's spinning rays / gears / stars, the girls, the tape reels),
#                         each looping over its own length; the PropAnims / event triggers that drive them in the game
#                         (and lights, colours, post-processing) aren't ported


def _anim_local(base, rk, pk, sk, f):
    """a TransAnim's local matrix at frame f: keyed channels interpolated (rotation slerped), the rest from base.
    Keys are (value, frame); quaternions come as (x, y, z, w)."""
    def at(keys, f, mix):
        if not keys:
            return None
        if f <= keys[0][1]:
            return keys[0][0]
        if f > keys[-1][1]:
            return keys[-1][0]
        lo, hi = 1, len(keys) - 1       # the first key at or after f (Come Together's props have thousands: one by one took 20 minutes)
        while lo < hi:
            k = (lo + hi) // 2
            if keys[k][1] < f:
                lo = k + 1
            else:
                hi = k
        (a, fa), (b, fb) = keys[lo - 1], keys[lo]
        return mix(a, b, 0.0 if fb <= fa else (f - fa) / (fb - fa))
    loc, rot, sca = base.decompose()
    quat = lambda v: v if isinstance(v, Quaternion) else Quaternion((v[3], v[0], v[1], v[2]))
    q = at(rk, f, lambda a, b, u: quat(a).slerp(quat(b), u))
    q = quat(q) if q is not None else None
    if q is not None:
        rot = q
    lin = lambda a, b, u: Vector(a[:3]).lerp(Vector(b[:3]), u)
    p = at(pk, f, lin)
    if p is not None:
        loc = Vector(p[:3])
    sc = at(sk, f, lin)
    if sc is not None:
        sca = Vector(sc[:3])
    return Matrix.LocRotScale(loc, rot, sca)


def animate_set(objs, nodes, anims, log, tag, start_frame=1):
    """key each set object moved by a TransAnim (on itself or on any parent up its transform tree) over one cycle,
    with a Cycles modifier so it keeps looping: world(t) = delta_outer(t) @ ... @ delta_inner(t) @ rest, where
    delta(t) = parent @ anim_local(t) @ world_rest^-1 of the animated node"""
    by_tgt = {}
    for tgt, rk, pk, sk in anims:
        if tgt in nodes and (rk or pk or sk):
            by_tgt[tgt] = (rk, pk, sk)
    if not by_tgt:
        return 0
    def chain(n):
        out, seen = [], set()
        while n and n not in seen:
            seen.add(n)
            if n in by_tgt:
                out.append(n)
            n = nodes.get(n, (None, None, ''))[2]
        return out[::-1]            # outermost first
    n_done = 0
    for o in objs:
        nm = o.get('tbrb_milo')
        if not nm:
            continue
        ch = chain(nm)
        if not ch:
            continue
        length = int(math.ceil(max(k[1] for t in ch for ks in by_tgt[t] for k in ks)))
        if length < 2:
            continue
        rest = o.matrix_world.copy()
        mats = []
        for f in range(length + 1):
            M = Matrix()
            for t in ch:
                L, W, _ = nodes[t]
                P = W @ L.inverted()
                M = M @ (P @ _anim_local(L, *by_tgt[t], f) @ W.inverted())
            mats.append(M @ rest)
        o.rotation_mode = 'QUATERNION'
        if o.animation_data is None:
            o.animation_data_create()
        act = bpy.data.actions.new('%s %s anim' % (tag, nm))
        o.animation_data.action = act
        if hasattr(o.animation_data, 'action_slot') and act.slots:
            o.animation_data.action_slot = act.slots[0]
        prevq = None
        cols = {('location', i): [] for i in range(3)}
        cols.update({('rotation_quaternion', i): [] for i in range(4)})
        cols.update({('scale', i): [] for i in range(3)})
        for M in mats:
            l, q, s_ = M.decompose()
            if prevq is not None and q.dot(prevq) < 0:
                q = -q
            prevq = q
            for i in range(3):
                cols[('location', i)].append(l[i]); cols[('scale', i)].append(s_[i])
            for i in range(4):
                cols[('rotation_quaternion', i)].append(q[i])
        for (path, i), vals in cols.items():
            fc = new_fcurve(act, o, path, i, 'Set anim')
            fc.keyframe_points.add(len(vals))
            fc.keyframe_points.foreach_set('co', [x for k, v in enumerate(vals) for x in (start_frame + k, v)])
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.modifiers.new('CYCLES')
            fc.update()
        n_done += 1
    return n_done


def _trigger_anims(ch, names):
    """an EventTrigger's anims: [(anim, start, end, type)]. Each entry is the anim's name then
    blend f32, delay f32, wait u8, enable u8, f32, start f32, end f32, f32, f32, u8, type symbol ('loop', 'range'...),
    rate f32 (checked on silhouette: aqua01 -> bg_color.anim 12..13, black01 -> 20..21, blue03 -> 10..11)"""
    out = []
    for an in names:
        nb = an.encode()
        i = ch.find(struct.pack('>I', len(nb)) + nb)
        if i < 0:
            continue
        q = i + 4 + len(nb)
        start = end = 0.0; ty = ''
        try:
            q2 = q + 4 + 4 + 2 + 4
            start, end = struct.unpack('>2f', ch[q2:q2 + 8])
            for q3 in range(q2 + 8, q2 + 8 + 24):      # the type symbol a few fields after the range
                L = struct.unpack('>I', ch[q3:q3 + 4])[0]
                if 2 <= L < 16 and ch[q3 + 4:q3 + 4 + L].isalpha():
                    ty = ch[q3 + 4:q3 + 4 + L].decode('latin1')
                    break
            if not (0.0 <= start <= 1e5 and 0.0 <= end <= 1e5):
                start = end = 0.0
        except (struct.error, UnicodeDecodeError):
            pass
        out.append((i, (an, float(start), float(end), ty)))
    return [x for _, x in sorted(out)]


def _trigger_shows(ch, known):
    """what an EventTrigger shows and hides: ([names], [(name, delay in seconds)]), after its anims and sounds"""
    o = 0

    def u32():
        nonlocal o
        v, = struct.unpack_from('>I', ch, o); o += 4
        return v

    def text():
        nonlocal o
        n = u32()
        if n > 200 or o + n > len(ch):
            raise ValueError
        o += n
        return ch[o - n:o].decode('latin1')
    try:
        rev = u32(); u32(); text()
        if ch[o] or not 10 <= rev <= 17:
            return [], []
        o += 1; text()
        for _ in range(u32()):
            text()
        for _ in range(u32()):          # anims: name, blend, delay, wait, enable, rate, start, end, period, type, scale
            text(); o += 26; text(); o += 4
        for _ in range(u32()):
            text()
        show = [text() for _ in range(u32())]
        hide = []
        for _ in range(u32()):
            n = text(); hide.append((n, struct.unpack_from('>f', ch, o)[0])); o += 4
        if all(n in known or not n for n in show + [h[0] for h in hide]):
            return [n for n in show if n], [h for h in hide if h[0]]
    except (ValueError, struct.error, IndexError):
        pass
    return [], []


def _track_at(keys, pos, ty):
    """a PropAnim track's value at pos: floats / colours / vectors linear, quaternions slerped, the rest stepped"""
    if not keys:
        return None
    if pos <= keys[0][1]:
        return keys[0][0]
    for (a, fa), (b, fb) in zip(keys, keys[1:]):
        if fa <= pos <= fb:
            u = 0.0 if fb <= fa else (pos - fa) / (fb - fa)
            if ty == 'kPropFloat':
                return a + (b - a) * u
            if ty in ('kPropColor', 'kPropVector3'):
                return tuple(x + (y - x) * u for x, y in zip(a, b))
            if ty == 'kPropQuat':
                qa = Quaternion((a[3], a[0], a[1], a[2])); qb = Quaternion((b[3], b[0], b[1], b[2]))
                q = qa.slerp(qb, u)
                return (q.x, q.y, q.z, q.w)
            return a
    return keys[-1][0]


def play_set_propanims(sets, director, set_keys, start_frame, log, max_end=None, switches=None):
    """the sets' PropAnims, started by the song's scenetriggers: '<set>_<name>' fires <name>.trig (and a set's
    ns_start.trig when it comes up), and each anim that trigger names plays from there (looping if the trigger says
    loop, else holding its last keys until the set goes away). Ported: Mesh / Group 'showing' (combined with the
    set's own visibility), Mesh position / rotation / scale, Mat alpha and colour. Lights, Environ (colour grading),
    ScreenMasks and material swaps aren't."""
    trig_seq = sorted(((f, n) for n, f in director.get('scenetrigger', []) if n), key=lambda x: x[0])
    owner = lambda t: next((k for k in set_keys if t.lower().startswith(k.lower())), None)
    seq = [(f, owner(n), n) for f, n in trig_seq if owner(n)]
    if not seq:
        return
    last_frame = int(seq[-1][0]) + 30 * 150
    done = set(); stats = {'show': 0, 'xfm': 0, 'mat': 0, 'anims': 0}
    for k, objs in sets.items():
        fx = SET_FX.get(k)
        if not fx or id(objs) in done:
            continue
        done.add(id(objs))
        names = {kk for kk, oo in sets.items() if oo is objs}
        # the set's on-screen spans (the same switches the set visibility was keyed with) and the trigger events
        # inside them
        spans = []
        if switches:
            for i, (f, kk) in enumerate(switches):
                if kk in names:
                    f1 = switches[i + 1][0] if i + 1 < len(switches) else last_frame
                    spans.append([f, f1, [(f, 'ns_start.trig')]])
            for f, kk, n in seq:
                if kk in names:
                    sp = next((x for x in spans if x[0] - 1e-6 <= f < x[1]), None)
                    if sp is not None:
                        short = n[len(kk):].lstrip('_')
                        sp[2].append((f, (short + '.trig') if short else None))
        else:
            cur = None
            for f, kk, n in seq:
                if kk in names:
                    if cur is None:
                        cur = [f, None, []]
                        spans.append(cur)
                        cur[2].append((f, 'ns_start.trig'))
                    short = n[len(kk):].lstrip('_')
                    cur[2].append((f, (short + '.trig') if short else None))
                elif cur is not None:
                    cur[1] = f; cur = None
            if cur is not None:
                cur[1] = last_frame
        if not spans:
            continue
        # anim plays: (start frame, end frame of the span, anim name, loop)
        plays = []
        for a0, a1, evs in spans:
            for f, tn in evs:
                if not tn or tn not in fx['triggers']:
                    continue
                for an, r0, r1, ty_ in fx['triggers'][tn]:
                    if an in fx['propanims']:
                        plays.append((f, a1, an, ty_ == 'loop', (r0, r1)))    # start == end: hold that frame
        node_ev = {}      # object / group name -> [(frame, shown)]
        for a0, a1, evs in spans:
            for f, tn in evs:
                sh_, hd_ = (fx.get('shows') or {}).get(tn) or ((), ())
                for n in sh_:
                    node_ev.setdefault(n, []).append((f, True))
                for n, wait in hd_:
                    node_ev.setdefault(n, []).append((f + 30.0 * max(0.0, min(wait, 60.0)), False))
        if not plays and not node_ev:
            continue
        stats['anims'] += len({p[2] for p in plays})
        by_milo = {}
        for o in objs:
            if o.name in bpy.data.objects:
                for c in (o.get('tbrb_chain') or [o.get('tbrb_milo')]):
                    if c:
                        by_milo.setdefault(c, []).append(o)
        mats_by = {}
        for o in objs:
            if o.name in bpy.data.objects and o.type == 'MESH':
                for sl in o.material_slots:
                    if sl.material is not None and o.get('milo_material'):
                        mats_by.setdefault(o['milo_material'], set()).add(sl.material)
        # sample every track over its plays
        xfm_ev = {}       # (object, channel) -> [(frame, value)]
        mat_ev = {}       # (material, channel) -> [(frame, value)]
        look_ev = {}      # material name -> {property: [(frame, value)]}, for the game look put on later

        def track_frames(keys, f0, f1, loop, rng, ty):
            """(scene frame at 30 fps, value) for one play of a track: its keys inside the trigger's range (or the
            whole anim), looped over the range while the set is up if the trigger loops it, else played once"""
            if not keys:
                return []
            r0, r1 = rng if rng else (min(p for _, p in keys), max(p for _, p in keys))
            if r1 >= r0:
                inner = [(p - r0, v) for v, p in keys if r0 < p < r1]
            else:                                   # a reversed range (textout: 3dtext.anim 33 -> 0)
                inner = sorted((r0 - p, v) for v, p in keys if r1 < p < r0)
            length = abs(r1 - r0)
            cyc = [(0.0, _track_at(keys, r0, ty))] + inner + ([(length, _track_at(keys, r1, ty))] if length > 0 else [])
            out = []
            if loop and all(v == cyc[0][1] for _, v in cyc):
                loop = False; cyc = cyc[:1]           # a one-value range (a colour preset): just set it
            if loop and length >= 1:
                t = f0; n = 0
                while t < f1 and n < 5000:
                    out += [(t + p, v) for p, v in cyc if t + p < f1]
                    t += length; n += 1
            else:
                out = [(f0 + p, v) for p, v in cyc if f0 + p < f1]
            return out
        for f0, f1, an, loop, rng in plays:
            for tgt, path, ty, keys, interp in fx['propanims'][an]:
                evs = track_frames(keys, f0, f1, loop, rng, ty)
                if not evs:
                    continue
                if path == 'showing' and ty == 'kPropBool':
                    node_ev.setdefault(tgt, []).extend((fr, bool(v)) for fr, v in evs)
                elif path == 'color' and tgt.endswith('.mask') and ty == 'kPropColor':
                    for o in by_milo.get(tgt, []):
                        if o.get('tbrb_milo') == tgt and o.active_material is not None:
                            mat_ev.setdefault((o.active_material, 'maskcolor'), []).extend(evs)
                elif path in ('position', 'rotation', 'scale') and tgt in fx['nodes']:
                    for o in by_milo.get(tgt, []):
                        if o.get('tbrb_milo') == tgt:
                            xfm_ev.setdefault((o, path), []).extend(evs)
                elif path in ('alpha', 'color') and ty in ('kPropFloat', 'kPropColor'):
                    for m in mats_by.get(tgt, ()):
                        mat_ev.setdefault((m, path), []).extend(evs)
                if tgt in mats_by and (path in ('alpha', 'color', 'diffuse_tex') or path.startswith('tex_xfm ')):
                    look_ev.setdefault(tgt, {}).setdefault(path, []).extend(
                        (round(start_frame + fr, 3), v if isinstance(v, (int, float, str)) or v is None else list(v)) for fr, v in evs)
        # visibility: set on-screen AND showing
        def on_screen(fr):
            return any(a0 <= fr < a1 for a0, a1, _ in spans)
        for o in objs:
            if o.name not in bpy.data.objects:
                continue
            links = list(o.get('tbrb_chain') or [o.get('tbrb_milo')])     # it shows while it and every group it's in do
            now = {c: fx['showing'].get(c, True) for c in links}
            ev = sorted(((fr, c, v) for c in links for fr, v in node_ev.get(c, ())), key=lambda x: x[0])
            if not ev and all(now.values()):
                continue
            o['tbrb_onscreen'] = json.dumps([[start_frame + int(round(f)), h] for f, h in sorted(
                [(a0, False) for a0, _, _ in spans] + [(a1, True) for _, a1, _ in spans if not any(abs(a1 - b0) < 1e-6 for b0, _, _ in spans)]
                + ([(0.0, True)] if all(a0 > 0 for a0, _, _ in spans) else []))])
            frames = sorted({0.0} | {a0 for a0, _, _ in spans} | {a1 for _, a1, _ in spans} | {x[0] for x in ev})
            ad = o.animation_data
            if ad and ad.action:
                for fc in list(_act_fcurves(ad.action)):
                    if fc.data_path in ('hide_viewport', 'hide_render'):
                        try:
                            ad.action.fcurves.remove(fc)
                        except Exception:
                            fc.keyframe_points.clear()
            i = 0; prev = None
            for fr in frames:
                while i < len(ev) and ev[i][0] <= fr + 1e-6:
                    now[ev[i][1]] = ev[i][2]; i += 1
                vis = on_screen(fr) and all(now.values())
                if vis == prev:
                    continue
                prev = vis
                o.hide_viewport = o.hide_render = not vis
                F = int(round(start_frame + fr))
                o.keyframe_insert('hide_viewport', frame=F); o.keyframe_insert('hide_render', frame=F)
            stats['show'] += 1
        # transforms (local to the object's parent in the milo, which doesn't move here)
        per_obj = {}
        for (o, ch), ev in xfm_ev.items():
            per_obj.setdefault(o, {})[ch] = sorted(ev, key=lambda x: x[0])
        for o, chans in per_obj.items():
            if o.animation_data and o.animation_data.action and any(
                    fc.data_path in ('location', 'rotation_quaternion') for fc in _act_fcurves(o.animation_data.action)):
                continue
            L, W, _ = fx['nodes'][o['tbrb_milo']]
            P = W @ L.inverted()
            frames = sorted({fr for ev in chans.values() for fr, _ in ev})
            rk = [(v, fr) for fr, v in chans.get('rotation', [])]
            pk = [(v, fr) for fr, v in chans.get('position', [])]
            sk = [(v, fr) for fr, v in chans.get('scale', [])]
            o.rotation_mode = 'QUATERNION'
            # (milo space: a composited scene's objects sit under its view empty)
            paths = (('location', 3), ('rotation_quaternion', 4), ('scale', 3))
            if len(frames) < 200:
                for fr in frames:
                    o.matrix_basis = P @ _anim_local(L, rk, pk, sk, fr)
                    for path, _ in paths:
                        o.keyframe_insert(path, frame=int(round(start_frame + fr)), group='PropAnim')
            else:       # key by key gets slower with every key: thousands go in at once
                rows = {}
                for fr in frames:
                    o.matrix_basis = P @ _anim_local(L, rk, pk, sk, fr)
                    rows[int(round(start_frame + fr))] = (*o.location, *o.rotation_quaternion, *o.scale)
                for path, _ in paths:       # (makes the action, its slot and the group)
                    o.keyframe_insert(path, frame=min(rows), group='PropAnim')
                act = o.animation_data.action; at = sorted(rows); col = 0
                for path, n in paths:
                    for i in range(n):
                        fc = next(c for c in _act_fcurves(act) if c.data_path == path and c.array_index == i); kp = fc.keyframe_points
                        kp.add(len(at) - len(kp)); kp.foreach_set('co', [x for F in at for x in (F, rows[F][col])]); col += 1
                        for k in kp:
                            k.interpolation = 'BEZIER'; k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
                        fc.update()
            stats['xfm'] += 1
        if look_ev:
            for o in objs:
                if o.name in bpy.data.objects and o.get('milo_material') in look_ev:
                    o['tbrb_matfx'] = json.dumps(look_ev[o['milo_material']])
        # materials: alpha (Principled alpha + viewport alpha), colour (viewport colour)
        for (m, ch), ev in mat_ev.items():
            ev0 = sorted(ev, key=lambda x: x[0]); ev = []
            for fr, v in ev0:
                if ev and ev[-1][1] == v:
                    continue
                ev.append((fr, v))
            bsdf = next((n for n in (m.node_tree.nodes if m.node_tree else []) if n.type == 'BSDF_PRINCIPLED'), None)
            nd = m.node_tree.nodes if m.node_tree else {}
            for fr, v in ev:
                F = int(round(start_frame + fr))
                if ch == 'maskcolor' and 'tbrb_maskcolor' in nd:          # a screen mask's own colour
                    if v is not None and len(v) >= 3:
                        sock = nd['tbrb_maskcolor'].outputs[0]
                        sock.default_value = (float(v[0]), float(v[1]), float(v[2]), 1.0)
                        sock.keyframe_insert('default_value', frame=F)
                        if len(v) >= 4:
                            a_ = nd['tbrb_maskalpha'].outputs[0]
                            a_.default_value = float(v[3]); a_.keyframe_insert('default_value', frame=F)
                    continue
                if 'tbrb_matcolor' in nd:                                   # a screen mask's material
                    if ch == 'alpha':
                        a_ = nd['tbrb_matalpha'].outputs[0]
                        a_.default_value = float(v); a_.keyframe_insert('default_value', frame=F)
                    elif ch == 'color' and v is not None and len(v) >= 3:
                        sock = nd['tbrb_matcolor'].outputs[0]
                        sock.default_value = (float(v[0]), float(v[1]), float(v[2]), 1.0)
                        sock.keyframe_insert('default_value', frame=F)
                    continue
                if ch == 'alpha':
                    a = float(v)
                    m.diffuse_color[3] = a
                    m.keyframe_insert('diffuse_color', index=3, frame=F)
                    if bsdf is not None and 'Alpha' in bsdf.inputs and not bsdf.inputs['Alpha'].is_linked:
                        bsdf.inputs['Alpha'].default_value = a
                        bsdf.inputs['Alpha'].keyframe_insert('default_value', frame=F)
                    if a < 0.999:
                        try:
                            m.blend_method = 'BLEND'
                        except Exception:
                            pass
                elif ch == 'color' and v is not None and len(v) >= 3:
                    for i in range(3):
                        m.diffuse_color[i] = float(v[i])
                        m.keyframe_insert('diffuse_color', index=i, frame=F)
            stats['mat'] += 1
    if stats['anims']:
        log("dreamscape sets: PropAnims: %d anim(s) fired by the scenetriggers; %d object(s) show / hide, %d move, "
            "%d material(s) fade / change colour (lights, colour grading and screen effects aren't ported)"
            % (stats['anims'], stats['show'], stats['xfm'], stats['mat']))


def _prop_milo(set_path, rel):
    """a WorldInstance's file ('../../shared/props/misc/3mm23_8track.milo', relative to the set's folder) -> the
    xbox milo (world/shared/props/misc/gen/3mm23_8track.milo_xbox)"""
    if not rel:
        return None
    base = os.path.dirname(os.path.dirname(set_path))       # .../<set>/gen/x.milo_xbox -> .../<set>
    q = os.path.normpath(os.path.join(base, rel.replace('/', os.sep)))
    g = os.path.join(os.path.dirname(q), 'gen', os.path.splitext(os.path.basename(q))[0] + '.milo_xbox')
    return g if os.path.exists(g) else None


def build_set_walk(path, coll, log, tag, depth=0, cache=None):
    """build_set with the set milo reader: meshes at their exact world transforms (inside their WorldInstance),
    geometry-less copies sharing their owner's mesh, and each external prop WorldInstance (mics, amps, the piano...)
    imported from world/shared and placed. -> objects, or None when the reader isn't there / can't read it"""
    mi = milo_tool('mesh_importer')
    ti = milo_tool('texture_importer')
    if mi is None:
        return None
    hx = read_milo_set(path)
    if hx is None or not (hx['meshes'] or hx['insts'] or (depth == 0 and hx.get('masks'))):
        return None
    cache = {} if cache is None else cache
    src = os.path.basename(path)
    objs, shared, bad = [], [], 0
    texs, mats = {}, {}
    if ti:
        for n, ch in hx['texs'].items():
            try:
                texs[n] = ti.parse_tex(ch, n)
            except Exception:
                pass
        for n, ch in hx['mats'].items():
            try:
                mats[n] = ti.parse_mat(ch, n)
            except Exception:
                pass
    by_name = {}
    for n, ch, M, gown, okey in hx['meshes']:
        md = None
        if ch:
            try:
                md = mi.parse_mesh_entry(ch, n)
            except Exception:
                md = None
        if md is None or not md.get('faces'):
            if (not gown or gown == n) and ch:
                g2 = _geomless_mesh(mi, ch, n)
                gown = g2[0] if g2 else gown
            if (not gown or gown == n):
                b_ = re.sub(r'\.\d+\.mesh$', '.mesh', n)          # altec_legs02.1.mesh -> altec_legs02.mesh
                gown = b_ if b_ != n else gown
            if gown and gown != n:
                shared.append((n, gown, M, okey))
            elif md is None:
                bad += 1
            continue
        # 'shadow' in the name is a character's shadow volume, unless it has a picture: the Cavern's painted shadow on the back wall
        if md.get('is_shadow') and not (mats.get(md.get('mat')) or {}).get('diffuse') or md.get('bone_names'):
            continue
        try:
            o = mi.build_mesh_object(bpy.context, md, None, src)
        except Exception:
            bad += 1; continue
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
        o.matrix_world = M
        o['tbrb_set'] = tag; o['tbrb_milo'] = n
        objs.append(o)
        by_name.setdefault((okey, n), o); by_name.setdefault((None, n), o)
    n_sh = 0
    for n, gown, M, okey in shared:
        so = by_name.get((okey, gown)) or by_name.get((None, gown))
        if so is None:
            bad += 1; continue
        o = bpy.data.objects.new(n, so.data); coll.objects.link(o)
        o.matrix_world = M
        o['tbrb_set'] = tag; o['milo_material'] = so.get('milo_material', ''); o['tbrb_milo'] = n
        objs.append(o); n_sh += 1
    if ti:
        used = {o.get('milo_material') for o in objs}
        for mn, slots in mats.items():
            if mn not in used:
                continue
            try:
                mat = mi.milo_material(mn, src)
                imgs = {}
                for role in ('diffuse', 'normal', 'specular'):
                    tn = slots.get(role)
                    imgs[role] = ti.build_image(tn, texs[tn], role) if tn in texs else None
                imgs.setdefault('emissive', None); imgs.setdefault('detail', None)
                ti.build_material_tree(mat, slots, imgs)
                ti.fill_material_settings(mat, slots, imgs)
            except Exception:
                pass
    if depth == 0:
        nodes_ = hx.get('nodes') or {}
        owners_ = hx.get('mesh_owner') or {}

        in_group = {}
        for g_, mem_ in (hx.get('groups') or {}).items():
            for m_ in mem_:
                in_group.setdefault(m_, []).append(g_)

        def chain_of(nm):
            out_, seen_ = [], set()
            n_ = nm
            while n_ and n_ not in seen_:
                seen_.add(n_); out_.append(n_)
                n_ = nodes_.get(n_, (None, None, ''))[2]
            if nm in owners_:
                out_.append(owners_[nm])
            todo = list(out_)
            while todo:                         # the groups holding it (and the groups holding those)
                x = todo.pop()
                for g_ in in_group.get(x, ()):
                    if g_ not in out_:
                        out_.append(g_); todo.append(g_)
            return out_
        for o in objs:
            if o.get('tbrb_milo'):
                o['tbrb_chain'] = chain_of(o['tbrb_milo'])
                n_, seen_ = o['tbrb_milo'], set()
                while n_ in nodes_ and n_ not in seen_:
                    seen_.add(n_); L_, W_, par_ = nodes_[n_]
                    if par_ == 'world.cam':         # a backdrop hung on the camera: where that camera stood when saved
                        o['tbrb_cam0'] = [x for row in (W_ @ L_.inverted()) for x in row]
                        break
                    n_ = par_
        rest_ = {k: v[1].copy() for k, v in nodes_.items()}
        for iname, IM, rel, has in hx['insts']:
            rest_.setdefault(iname, IM.copy())
        SET_REST[tag] = rest_
        trig_anims, trig_shows = {}, {}
        names_ = hx.get('anim_names') or set()
        known_ = hx.get('all_names') or set()
        for tn, ch in (hx.get('triggers') or {}).items():
            trig_anims[tn] = _trigger_anims(ch, names_)
            sh_, hd_ = _trigger_shows(ch, known_)
            if sh_ or hd_:
                trig_shows[tn] = (sh_, hd_)
        assets_ = {}
        for mk_ in (hx.get('masks') or {}).values():      # the screen masks' materials (built when they're placed)
            mn = mk_['mat']
            if mn in assets_ or not ti:
                continue
            slots = mats.get(mn) or {}
            img = None
            tn = slots.get('diffuse')
            if tn in texs:
                try:
                    img = ti.build_image(tn, texs[tn], 'diffuse')
                except Exception:
                    img = None
            assets_[mn] = (slots, img)
        SET_FX[tag] = {'propanims': hx.get('propanims') or {}, 'triggers': trig_anims, 'shows': trig_shows, 'nodes': nodes_,
                       'showing': hx.get('showing') or {}, 'masks': hx.get('masks') or {}, 'mask_assets': assets_}
    n_anim = 0
    if SET_ANIMS and depth == 0 and hx.get('anims'):
        try:
            n_anim = animate_set(objs, hx['nodes'], hx['anims'], log, tag)
        except Exception as e:
            log("dreamscape sets: %s: animations skipped (%s)" % (tag, e))
    n_props = 0
    if depth < 2:
        for iname, IM, rel, has in hx['insts']:
            if has:
                continue                    # its model was inline: built above, already in place
            pp = _prop_milo(path, rel)
            if not pp:
                if 'crowd' not in rel and not iname.startswith(('cop', 'male_cameraman')):     # people are made elsewhere
                    log("dreamscape sets: %s: %s is MISSING from the set: its file %s isn't there" % (tag, iname, rel))
                continue
            if pp not in cache:
                lib = bpy.data.collections.new("prop " + os.path.basename(pp)[:-10])
                got = build_set_walk(pp, lib, log, tag, depth + 1, cache) or []
                cache[pp] = [(o.data, o.matrix_world.copy(), o.get('milo_material', '')) for o in got if o.type == 'MESH']
                for o in got:
                    bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.collections.remove(lib)
            for data, LM, mname in cache[pp]:
                o = bpy.data.objects.new(iname, data); coll.objects.link(o)
                o.matrix_world = IM @ LM
                o['tbrb_set'] = tag; o['milo_material'] = mname
                o['tbrb_chain'] = [iname]
                objs.append(o)
            n_props += 1
    if depth == 0:
        log("dreamscape sets: %s: %d mesh%s%s%s%s" % (
            tag, len(objs), '' if len(objs) == 1 else 'es',
            (", %d prop instance(s) from world/shared" % n_props) if n_props else "",
            (", %d sharing another's geometry" % n_sh) if n_sh else "", (", %d not readable" % bad) if bad else "")
            + ((", %d animated (TransAnims, looping)" % n_anim) if n_anim else ""))
    return objs


def _geomless_mesh(mi, ch, name):
    """(geom_owner, world xfm) for a Mesh entry with no vertices of its own, or None"""
    if len(ch) < 100 or len(ch) > 4000 or struct.unpack('>I', ch[:4])[0] != 36:
        return None
    try:
        tr = mi._find_trans(ch, len(ch))
    except Exception:
        tr = None
    if not tr:
        return None
    owner = None
    for k in range(len(ch) - 8):
        L = struct.unpack('>I', ch[k:k + 4])[0]
        if 6 <= L <= 120 and k + 4 + L <= len(ch):
            st = ch[k + 4:k + 4 + L]
            if st.endswith(b'.mesh') and all(32 <= c < 127 for c in st) and st.decode() != name:
                owner = st.decode()
    return (owner, tr[1] or tr[0]) if owner else None


def build_set(path, coll, log, tag):
    """the meshes of a dreamscape set milo, placed by their world transforms, with materials + textures"""
    try:
        got = build_set_walk(path, coll, log, tag)
    except Exception as e:
        got = None
        log("dreamscape sets: set reader failed on %s (%s), using the simple one" % (tag, e))
    if got is not None:
        return got
    mi = milo_tool('mesh_importer')
    ti = milo_tool('texture_importer')
    if mi is None:
        log("dreamscape sets: milotoolset's mesh importer isn't loaded"); return []
    src = os.path.basename(path)
    ents = milo_tree_entries(milo_unpack(open(path, 'rb').read()))
    texs, mats, objs, bad = {}, {}, [], 0
    shared = []         # geometry-less copies (altec_legs02.1.mesh): their geom_owner's mesh at their own spot
    for t, n, ch in ents:
        try:
            if t == 'Tex' and ti:
                texs[n] = ti.parse_tex(ch, n)
            elif t == 'Mat' and ti:
                mats[n] = ti.parse_mat(ch, n)
        except Exception:
            pass
    for t, n, ch in ents:
        if t != 'Mesh':
            continue
        try:
            md = mi.parse_mesh_entry(ch, n)
        except Exception:
            own = _geomless_mesh(mi, ch, n)
            if own:
                shared.append((n, own))
            else:
                bad += 1
            continue
        if md.get('is_shadow') or not md.get('faces') or md.get('bone_names'):
            continue
        try:
            o = mi.build_mesh_object(bpy.context, md, None, src)
        except Exception:
            bad += 1; continue
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
        f = md.get('world_xfm') or md.get('local_xfm')
        if f and len(f) >= 12:
            M = Matrix((f[0:3], f[3:6], f[6:9])).transposed().to_4x4()
            M.translation = Vector(f[9:12])
            o.matrix_world = M
        o['tbrb_set'] = tag
        objs.append(o)
    by_name = {o.get('milo_name') or _base_name(o.name): o for o in objs}
    for o in objs:
        by_name.setdefault(_base_name(o.name), o)
    n_sh = 0
    for n, (owner, xfm) in shared:
        src_o = by_name.get(owner)
        if src_o is None:
            bad += 1; continue
        o = bpy.data.objects.new(n, src_o.data)
        coll.objects.link(o)
        M = Matrix((xfm[0:3], xfm[3:6], xfm[6:9])).transposed().to_4x4()
        M.translation = Vector(xfm[9:12])
        o.matrix_world = M
        o['tbrb_set'] = tag; o['milo_material'] = src_o.get('milo_material', '')
        objs.append(o); n_sh += 1
    if ti:
        used = {o.get('milo_material') for o in objs}
        for mn, slots in mats.items():
            if mn not in used:
                continue
            try:
                mat = mi.milo_material(mn, src)
                imgs = {}
                for role in ('diffuse', 'normal', 'specular'):
                    tn = slots.get(role)
                    imgs[role] = ti.build_image(tn, texs[tn], role) if tn in texs else None
                imgs.setdefault('emissive', None); imgs.setdefault('detail', None)
                ti.build_material_tree(mat, slots, imgs)
                ti.fill_material_settings(mat, slots, imgs)
            except Exception:
                pass
    log("dreamscape sets: %s: %d mesh%s%s%s" % (tag, len(objs), '' if len(objs) == 1 else 'es',
        (" (%d sharing another's geometry)" % n_sh) if n_sh else "", (" (%d not readable)" % bad) if bad else ""))
    return objs


def _set_layout(root, path):
    """(layout, n) of the band spots for a dreamscape set: its own P9WaypointConfiguration, or for a greenscreen
    scene (no table of its own) the greenscreen stage's (world/dreamscape/greenscreen/gen/greenscreen.milo_xbox)"""
    cands = [path]
    if os.sep + 'greenscreen' + os.sep in path.lower():
        cands.append(os.path.join(root, 'world', 'dreamscape', 'greenscreen', 'gen', 'greenscreen.milo_xbox'))
    for p in cands:
        try:
            layout, n = read_venue_layout(p)
        except Exception:
            continue
        if layout:
            return layout, n, os.path.basename(p)[:-10]
    return None


def restage_for_sets(built, seq, set_layouts, vinfo, cfgs, log, sets=None, parent_coll=None, start_frame=1):
    """move the band (and the venue's mic stands) to each dreamscape set's own spots while it's showing: their
    keyed homes / mic switches are rebuilt over every set switch and band-setup switch"""
    cfgs = cfgs or [(0.0, VENUE_DEFAULT_CONFIG)]
    times = sorted({float(f) for f, _ in cfgs} | {float(f) for f, _ in seq})
    vlay = (vinfo['layout'], max(len(v) for v in vinfo['layout'].values())) if vinfo and vinfo.get('layout') else None

    def at(lst, t, default):
        cur = default
        for f, v in lst:
            if f <= t + 1e-6:
                cur = v
        return cur

    def ix(c, n):
        return min(VENUE_CONFIGS.index(c) if c in VENUE_CONFIGS else VENUE_CONFIGS.index(VENUE_DEFAULT_CONFIG), n - 1)
    plan = []
    for t in times:
        c = at(cfgs, t, VENUE_DEFAULT_CONFIG)
        sname = at(seq, t, None)
        L = set_layouts.get(sname) if sname else None
        plan.append((t, c, L[:2] if L else vlay))
    moved = 0
    for m, arm in built:
        homes, last = [], arm.matrix_world.copy()
        for t, c, L in plan:
            M = _cfg_xfm(L[0], m, ix(c, L[1])) if L else None
            M = M if M is not None else last
            last = M
            homes += [t, M.translation.x, M.translation.y, M.translation.z, M.to_euler().z]
        arm.matrix_world = Matrix.Translation(homes[1:4]) @ Matrix.Rotation(homes[4], 4, 'Z')
        arm['tbrb_home'] = homes[1:5]
        arm['tbrb_homes'] = homes
        if len(homes) > 5:
            _key_homes(arm, 1)
        moved += 1
    mics = sorted((o for o in bpy.context.scene.objects if o.get('tbrb_venue_mic')), key=lambda o: o.name)
    away = Matrix.Translation((0.0, 0.0, -100000.0))
    for i, h in enumerate(mics):
        sw = []
        for t, c, L in plan:
            M = None
            if L:
                names = sorted(_venue_mic_names(L[0])) if L is not vlay else [h.name]
                if i < len(names) or L is vlay:
                    M = _cfg_xfm(L[0], names[i] if L is not vlay else h.name, ix(c, L[1]))
            M = M if M is not None else away
            sw += [t] + [x for col in M.transposed()[:3] for x in col[:3]] + list(M.translation)
        h['tbrb_switches'] = sw
        h.matrix_world = _holder_matrix(sw[1:13])
        if len(plan) > 1:
            _key_holder_switches(h, 1)
    used = sorted({L[2] for L in set_layouts.values() if L})
    log("dreamscape sets: band%s moved to the sets' own spots (%s) at %d switch(es)"
        % (" and mics" if mics else "", ", ".join(used) or "none", len(plan) - 1))
    if sets and SET_PROPS_FOLLOW:
        try:
            _restage_set_props(sets, set_layouts, cfgs, times, ix, at, start_frame, log)
        except Exception as e:
            log("dreamscape sets: set props not moved (%s)" % e)
    if sets and GREENSCREEN_FLOOR and parent_coll is not None:
        try:
            _greenscreen_floor(built, seq, set_layouts, parent_coll, start_frame, log)
        except Exception as e:
            log("dreamscape sets: greenscreen floor skipped (%s)" % e)


def _restage_set_props(sets, set_layouts, cfgs, times, ix, at, start_frame, log):
    """each set object whose own name, group / parent or WorldInstance is an entry of the set's waypoint table moves
    with that entry per band setup: world = table[setup] @ rest^-1 @ its rest world. The set's own mic stands that
    the venue mics stand in for (neumann ...) are dropped, so there's one mic per spot."""
    done = set(); n_obj = 0; n_drop = 0; ents = set()
    for k, objs in sets.items():
        L = set_layouts.get(k)
        if not L or id(objs) in done or L[2] == 'greenscreen':
            continue
        done.add(id(objs))
        layout, n = L[0], L[1]
        rest = SET_REST.get(k) or {}
        nven = sum(1 for o in bpy.context.scene.objects if o.get('tbrb_venue_mic'))
        micn = set(sorted(_venue_mic_names(layout))[:nven])     # the spots restage_for_sets puts a venue mic on
        for o in list(objs):
            if o.name not in bpy.data.objects:
                continue
            chain = list(o.get('tbrb_chain') or [])
            # the outermost entry wins: Abbey Road's drum screen has a row of its own and one for its group, and only
            # the group's puts it behind Ringo's kit in every setup (its own blocks the game's camera shots)
            E = next((c for c in reversed(chain) if c in layout and c not in BAND), None)
            if E is None:
                continue
            if E in micn:
                objs.remove(o); bpy.data.objects.remove(o, do_unlink=True); n_drop += 1
                continue
            R = rest.get(E)
            if R is None or (o.animation_data and o.animation_data.action and
                             any(fc.data_path in ('location', 'rotation_quaternion')
                                 for fc in _act_fcurves(o.animation_data.action))):
                continue
            O = o.matrix_world.copy()
            Ri = R.inverted()
            o.rotation_mode = 'QUATERNION'
            first = None
            for t in times:
                c = at(cfgs, t, VENUE_DEFAULT_CONFIG)
                M = _cfg_xfm(layout, E, ix(c, n))
                W = (M @ Ri @ O) if M is not None else O
                first = first or W
                o.matrix_world = W
                fr = int(round(start_frame + t))
                for path in ('location', 'rotation_quaternion', 'scale'):
                    o.keyframe_insert(path, frame=fr, group='Setup')
            if o.animation_data and o.animation_data.action:
                for fc in _act_fcurves(o.animation_data.action):
                    if fc.data_path in ('location', 'rotation_quaternion', 'scale'):
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'CONSTANT'
            o.matrix_world = first
            n_obj += 1; ents.add(E)
    if n_obj or n_drop:
        log("dreamscape sets: %d set prop object(s) follow the band setups (%d table entries: piano, screens, amps, "
            "mics ...)%s" % (n_obj, len(ents), (", %d duplicate mic object(s) dropped (the venue mics stand there)" % n_drop)
                             if n_drop else ""))


SCENE_COMPOSITE = True     # greenscreen scenes: put them behind the band the way the game composites them
SCENE_VIEW_BACK = 520.0    # the viewer stands this far in front of the band's front line...
SCENE_VIEW_EYE = 62.0      # ...at this height over their feet, looking at them (+Y)
SCENE_DEPTH_GAIN = 150.0   # how much room the scene's depth gets behind the band (log-compressed)
SCENE_NEAR_MIN = 20.0      # scene objects nearer their camera than this are treated as its nearest content


def _mask_material(name, mk, slots, img):
    """an emission material for a screen mask: mask colour x material colour x texture, blended the way the mat's
    blend mode says (srcAlpha / add / multiply), with named nodes the PropAnims key"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nd = nt.nodes; ln = nt.links
    for n_ in list(nd):
        nd.remove(n_)
    out = nd.new('ShaderNodeOutputMaterial'); out.location = (900, 0)
    mc = nd.new('ShaderNodeRGB'); mc.name = mc.label = 'tbrb_maskcolor'; mc.location = (-600, 200)
    mc.outputs[0].default_value = tuple(mk['color'][:3]) + (1.0,)
    ma = nd.new('ShaderNodeValue'); ma.name = ma.label = 'tbrb_maskalpha'; ma.location = (-600, -150)
    ma.outputs[0].default_value = mk['color'][3]
    mcol = tuple(slots.get('color') or (1.0, 1.0, 1.0, 1.0))
    tc = nd.new('ShaderNodeRGB'); tc.name = tc.label = 'tbrb_matcolor'; tc.location = (-600, 0)
    tc.outputs[0].default_value = mcol[:3] + (1.0,)
    ta = nd.new('ShaderNodeValue'); ta.name = ta.label = 'tbrb_matalpha'; ta.location = (-600, -250)
    ta.outputs[0].default_value = mcol[3] if len(mcol) > 3 else 1.0
    mul = nd.new('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'; mul.location = (-350, 100)
    ln.new(mc.outputs[0], mul.inputs[0]); ln.new(tc.outputs[0], mul.inputs[1])
    col = mul.outputs[0]
    am = nd.new('ShaderNodeMath'); am.operation = 'MULTIPLY'; am.location = (-350, -200)
    ln.new(ma.outputs[0], am.inputs[0]); ln.new(ta.outputs[0], am.inputs[1])
    alpha = am.outputs[0]
    if img is not None:
        tx = nd.new('ShaderNodeTexImage'); tx.image = img; tx.location = (-600, 450)
        mul2 = nd.new('ShaderNodeVectorMath'); mul2.operation = 'MULTIPLY'; mul2.location = (-150, 100)
        ln.new(col, mul2.inputs[0]); ln.new(tx.outputs['Color'], mul2.inputs[1]); col = mul2.outputs[0]
        am2 = nd.new('ShaderNodeMath'); am2.operation = 'MULTIPLY'; am2.location = (-150, -200)
        ln.new(alpha, am2.inputs[0]); ln.new(tx.outputs['Alpha'], am2.inputs[1]); alpha = am2.outputs[0]
    blend = int(slots.get('blend', 3) or 0)
    tr = nd.new('ShaderNodeBsdfTransparent'); tr.location = (300, 200)
    if blend in (2, 4):                                 # additive: emission scaled by alpha over a clear surface
        em = nd.new('ShaderNodeEmission'); em.location = (300, -50)
        ln.new(col, em.inputs['Color']); ln.new(alpha, em.inputs['Strength'])
        sh = nd.new('ShaderNodeAddShader'); sh.location = (600, 0)
        ln.new(tr.outputs[0], sh.inputs[0]); ln.new(em.outputs[0], sh.inputs[1])
    elif blend == 6:                                    # multiply: a tinted see-through surface
        mx = nd.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.location = (100, 200)
        ln.new(alpha, mx.inputs[0]); mx.inputs[6].default_value = (1, 1, 1, 1); ln.new(col, mx.inputs[7])
        ln.new(mx.outputs[2], tr.inputs['Color'])
        sh = tr
    elif blend in (0, 5):                               # dest / subtract: nothing we can show
        sh = tr
    else:                                               # src / srcAlpha / premultiplied
        em = nd.new('ShaderNodeEmission'); em.location = (300, -50)
        ln.new(col, em.inputs['Color'])
        sh = nd.new('ShaderNodeMixShader'); sh.location = (600, 0)
        if blend == 1:
            sh.inputs[0].default_value = 1.0
        else:
            ln.new(alpha, sh.inputs[0])
        ln.new(tr.outputs[0], sh.inputs[1]); ln.new(em.outputs[0], sh.inputs[2])
    ln.new(sh.outputs[0], out.inputs['Surface'])
    for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    m.use_backface_culling = False
    m.diffuse_color = tuple(mk['color'][:3]) + (max(0.05, mk['color'][3]),)
    return m


def _scene_camera(nodes):
    """where a greenscreen scene's camera stood when it was authored: the parent of everything hanging off a '.cam'
    (world.cam is the live camera, so screen-locked content sits under it), else the origin looking +Y"""
    for n, (L, W, par) in nodes.items():
        if par and par.lower().endswith('.cam'):
            if par in nodes:
                return nodes[par][1].copy()
            try:
                return W @ L.inverted()
            except Exception:
                continue
    return Matrix()


def _band_box(built, seq, gs):
    """(xs, ys, zs) of the band's keyed spots while a greenscreen scene shows"""
    zs, xs, ys = [], [], []
    on = [(f, k in gs) for f, k in seq]
    for m, arm in built:
        hs = list(arm.get('tbrb_homes') or [])
        for j in range(0, len(hs), 5):
            t = hs[j]
            cur = False
            for f, v in on:
                if f <= t + 1e-6:
                    cur = v
            if cur:
                zs.append(hs[j + 3]); xs.append(hs[j + 1]); ys.append(hs[j + 2])
    return xs, ys, zs


def _composite_scenes(sets, set_layouts, built, seq, start_frame, log, colls=None):
    """greenscreen scenes are drawn by the game from their own camera and composited behind the band. Here: each
    scene is moved so its camera is a viewer standing in front of the band, each object scaled about that camera by its
    own factor (so its picture from the viewer doesn't change) to sit behind the band, depth order kept, log-compressed;
    its screen masks (the full-screen colour / texture layers: white background, ray patterns...) become planes filling
    that view, stacked by draw order."""
    gs = [k for k, L in set_layouts.items() if L and L[2] == 'greenscreen']
    if not gs or not built:
        return
    xs, ys, zs = _band_box(built, seq, gs)
    if not zs:
        return
    cx = (min(xs) + max(xs)) / 2.0
    y_view = min(ys) - SCENE_VIEW_BACK
    V = Matrix.Translation((cx, y_view, min(zs) + SCENE_VIEW_EYE))
    d_band = max(ys) - y_view + 60.0                  # just past Ringo's kit
    done, n_sc, n_mask = set(), 0, 0
    for k in gs:
        objs = sets.get(k)
        if objs is None or id(objs) in done:
            continue
        done.add(id(objs))
        fx = SET_FX.get(k) or {}
        names = {kk for kk, oo in sets.items() if oo is objs}
        C = _scene_camera(fx.get('nodes') or {})
        Ci = C.inverted()
        depth = {}
        for o in objs:
            if o.name in bpy.data.objects and o.type == 'MESH':
                c_ = sum((Vector(c) for c in o.bound_box), Vector()) / 8.0
                depth[o.name] = (Ci @ (o.matrix_world @ c_)).y
        near = [d for d in depth.values() if d > SCENE_NEAR_MIN]
        dmin = min(near) if near else 0.0
        d0 = d_band + 200.0

        def remap(d):       # depth from the scene camera -> depth from the viewer: behind the band, order kept
            return d0 + SCENE_DEPTH_GAIN * math.log(max(d, dmin) / dmin) if dmin > 0 else d0
        coll = (colls or {}).get(k)         # the set's own collection (never look one up by name: other scenes
        if coll is None:                    # may hold a collection of the same name)
            coll = next((c for o in objs if o.name in bpy.data.objects for c in o.users_collection), None)
        if coll is None:
            continue
        # each object scaled about the scene camera by its own factor (its picture from there doesn't change), so
        # the whole scene fits between the band and a sane distance; objects share an empty per factor step
        empties = {}
        for o in objs:
            if o.name not in bpy.data.objects or o.parent is not None:
                continue
            d = depth.get(o.name, dmin)
            d = d if d > SCENE_NEAR_MIN else dmin
            ko = remap(d) / d if d > 0 else 1.0
            step = int(round(math.log(ko) / math.log(1.12))) if ko > 0 else 0
            E = empties.get(step)
            if E is None:
                E = bpy.data.objects.new("%s view x%.2f" % (k, 1.12 ** step), None)
                coll.objects.link(E)
                E.matrix_world = V @ Matrix.Scale(1.12 ** step, 4) @ Ci
                E.empty_display_size = 10.0; E['tbrb_set'] = k
                empties[step] = E
            o.parent = E
            o.matrix_parent_inverse = Matrix()
        n_sc += 1
        dmax_v = max([remap(d) for d in near] or [d0])
        # the screen masks, furthest (lowest draw order) first
        masks = sorted(((n_, m_) for n_, m_ in (fx.get('masks') or {}).items()
                        if not n_.lower().startswith('char')),        # charcolors.mask tints the band itself
                       key=lambda kv: kv[1]['order'])                 # (with the scene's Environs), not the backdrop
        far = max(d0 + 300.0, dmax_v + 250.0)
        near_d = d0 - 60.0
        neg = [m_ for m_ in masks if m_[1]['order'] < 0]
        for i, (mname, mk) in enumerate(masks):
            if mk['order'] < 0:
                d = far + 40.0 * (len(neg) - i)
            else:
                d = max(d_band + 60.0, near_d - 4.0 * (i - len(neg)))
            slots, img = (fx.get('mask_assets') or {}).get(mk['mat'], ({}, None))
            hw, hh = 1.5 * d, 0.95 * d
            rx, ry, rw, rh = mk['rect'] if mk['rect'][2] > 0 and mk['rect'][3] > 0 else (0.0, 0.0, 1.0, 1.0)
            x0 = -1.0 + 2.0 * rx; x1 = x0 + 2.0 * rw
            zt = 1.0 - 2.0 * ry; zb = zt - 2.0 * rh
            me = bpy.data.meshes.new(mname)
            me.from_pydata([(x0 * hw, 0, zb * hh), (x1 * hw, 0, zb * hh), (x1 * hw, 0, zt * hh), (x0 * hw, 0, zt * hh)],
                           [], [(0, 1, 2, 3)])
            uv = me.uv_layers.new(name='UVMap')
            for li, (u, v) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
                uv.data[li].uv = (u, v)
            me.materials.append(_mask_material("%s %s" % (k, mname), mk, slots, img))
            o = bpy.data.objects.new(mname, me)
            coll.objects.link(o)
            o.matrix_world = V @ Matrix.Translation((0, d, 0))
            o['tbrb_set'] = k; o['tbrb_milo'] = mname; o['milo_material'] = mk['mat']
            o['tbrb_chain'] = [mname]; o['tbrb_mask'] = mk['order']
            for fr, kk in seq:                          # shown with its scene, like the set's meshes
                o.hide_viewport = o.hide_render = (kk not in names) or not mk['showing']
                F = start_frame + int(round(fr))
                o.keyframe_insert('hide_viewport', frame=F); o.keyframe_insert('hide_render', frame=F)
            objs.append(o)
            n_mask += 1
    log("dreamscape sets: %d greenscreen scene(s) placed behind the band as seen from %.0f in front of them, "
        "%d screen mask(s) as backdrop layers" % (n_sc, SCENE_VIEW_BACK, n_mask))


def _greenscreen_floor(built, seq, set_layouts, parent_coll, start_frame, log):
    """a plain floor under the band, shown only while a greenscreen scene is up"""
    gs = [k for k, L in set_layouts.items() if L and L[2] == 'greenscreen']
    if not gs or not built:
        return
    # the band's height while a greenscreen scene shows: their keyed spots at those times
    zs, xs, ys = [], [], []
    on = [(f, k in gs) for f, k in seq]
    for m, arm in built:
        hs = list(arm.get('tbrb_homes') or [])
        for j in range(0, len(hs), 5):
            t = hs[j]
            cur = False
            for f, v in on:
                if f <= t + 1e-6:
                    cur = v
            if cur:
                xs.append(hs[j + 1]); ys.append(hs[j + 2])       # Ringo's spot counts for the riser's size...
                if m != 'ringo':
                    zs.append(hs[j + 3])                        # ...not its height (his kit's riser)
    if not zs:
        return
    z = min(zs)
    me = bpy.data.meshes.new('greenscreen floor')
    if SCENE_COMPOSITE:     # a riser under the band only, so the composited scene behind them stays in view
        x0, x1, y0, y1 = min(xs) - 90.0, max(xs) + 90.0, min(ys) - 70.0, max(ys) + 110.0
    else:
        S = 1500.0
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        x0, x1, y0, y1 = cx - S, cx + S, cy - S, cy + S
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    mat = bpy.data.materials.get('greenscreen floor') or bpy.data.materials.new('greenscreen floor')
    mat.diffuse_color = (0.55, 0.55, 0.55, 1.0)
    me.materials.append(mat)
    fl = bpy.data.objects.new('greenscreen floor', me)
    parent_coll.objects.link(fl)
    fl['tbrb_set'] = 'greenscreen floor'
    last = None
    for f, k in seq:
        v = k in gs
        if v == last:
            continue
        last = v
        fl.hide_viewport = fl.hide_render = not v
        fr = int(round(start_frame + f))
        fl.keyframe_insert('hide_viewport', frame=fr); fl.keyframe_insert('hide_render', frame=fr)
    log("dreamscape sets: a plain floor at z %.1f under the band while a greenscreen scene shows (the game has none: "
        "it composites the scene behind the band)" % z)


def build_dream_sets(root, prefs, director, parent_coll, start_frame, log, built=(), song_dir='', song='', vinfo=None):
    """import the song's dreamscape sets (MiniVenues + Scenes) and show one at a time by its scenetriggers"""
    names = [n for n in list(prefs.get('MiniVenues') or []) + list(prefs.get('Scenes') or []) if n]
    if not names:
        return {}
    coll = bpy.data.collections.new("dreamscape sets")
    parent_coll.children.link(coll)
    sets, by_path, coll_of, sub_of = {}, {}, {}, {}
    for n in names:
        p = find_set_milo(root, n)
        if not p:
            log("dreamscape sets: no milo for %s" % n); continue
        if p in by_path:
            sets[n] = by_path[p]; coll_of[n] = sub_of[p]; continue
        sub = bpy.data.collections.new(n)
        coll.children.link(sub)
        coll_of[n] = sub_of[p] = sub
        sets[n] = by_path[p] = build_set(p, sub, log, n)
    if not sets:
        return {}
    keys = sorted(sets, key=len, reverse=True)

    def owner(trig):
        t = (trig or '').lower()
        return next((k for k in keys if t.startswith(k.lower())), None)
    seq = []
    for nm, fr in sorted(((n, f) for n, f in director.get('scenetrigger', []) if n), key=lambda x: x[1]):
        k = owner(nm)
        if k and (not seq or seq[-1][1] != k):
            seq.append((fr, k))
    first = names[0] if names[0] in sets else keys[0]
    if not seq or seq[0][0] > 1.0:
        seq.insert(0, (0.0, first))
    groups = {}
    for k, objs in sets.items():
        groups.setdefault(id(objs), (objs, set()))[1].add(k)
    for objs, ks in groups.values():
        for fr, k in seq:
            hidden = k not in ks
            f_ = start_frame + int(round(fr))
            for o in objs:
                o.hide_viewport = o.hide_render = hidden
                o.keyframe_insert('hide_viewport', frame=f_); o.keyframe_insert('hide_render', frame=f_)
    log("dreamscape sets: %d set(s), %d switch(es): %s" % (len(groups), len(seq) - 1,
        ", ".join("%.0fs %s" % (fr / 30.0, k) for fr, k in seq[:10])))
    if built:
        lay_by_path = {p: _set_layout(root, p) for p in by_path}
        set_layouts = {k: lay_by_path[p] for k in sets for p, objs in by_path.items() if objs is sets[k]}
        try:
            restage_for_sets(built, seq, set_layouts, vinfo, _song_configs(song_dir, song) if song_dir else None, log,
                             sets=sets, parent_coll=coll, start_frame=start_frame)
        except Exception as e:
            log("dreamscape sets: band not moved to the sets (%s)" % e)
    if SCENE_COMPOSITE and built:
        try:
            _composite_scenes(sets, set_layouts, built, seq, start_frame, log, coll_of)
        except Exception as e:
            log("dreamscape sets: greenscreen scenes left where they are (%s)" % e)
    if SET_PROPANIMS:
        try:
            play_set_propanims(sets, director, keys, start_frame, log, switches=seq)
        except Exception as e:
            log("dreamscape sets: PropAnims skipped (%s)" % e)
    return sets


VENUE_SWITCHES = True     # follow the song's mid-song setup changes (configuration keys in song.anim)


def _set_constant(obj):
    ad = obj.animation_data
    act = ad.action if ad else None
    for fc in _act_fcurves(act) if act is not None else []:
        if fc.data_path in ('location', 'rotation_euler', 'scale'):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'


def _key_homes(arm, start_frame):
    """object keys for his spot at each setup switch (constant: the game cuts the camera on a setup change)"""
    if arm.animation_data is None:
        arm.animation_data_create()
    act = arm.animation_data.action
    if act is None:
        act = bpy.data.actions.new('%s staging' % arm.name)
        arm.animation_data.action = act
    hs = list(arm['tbrb_homes'])
    frames = [int(round(start_frame + hs[k])) for k in range(0, len(hs), 5)]
    vals = [hs[k + 1:k + 5] for k in range(0, len(hs), 5)]
    for i, (path, idx) in enumerate((('location', 0), ('location', 1), ('location', 2), ('rotation_euler', 2))):
        fc = new_fcurve(act, arm, path, idx, 'Scene staging')
        fc.keyframe_points.clear()
        fc.keyframe_points.add(len(frames))
        fc.keyframe_points.foreach_set('co', [x for f, v in zip(frames, vals) for x in (f, v[i])])
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
        fc.update()


def _holder_matrix(vals):
    rows = (vals[0:3], vals[3:6], vals[6:9])
    M = Matrix(rows).transposed().to_4x4()
    M.translation = Vector(vals[9:12])
    return M


def _key_holder_switches(holder, start_frame):
    sw = list(holder['tbrb_switches'])
    for k in range(0, len(sw), 13):
        holder.matrix_world = _holder_matrix(sw[k + 1:k + 13])
        fr = int(round(start_frame + sw[k]))
        holder.keyframe_insert('location', frame=fr, group='Setup')
        holder.keyframe_insert('rotation_euler', frame=fr, group='Setup')
        holder.keyframe_insert('scale', frame=fr, group='Setup')
    _set_constant(holder)


def place_band_in_venue(root, song_dir, song, prefs, built, coll, log, config=None):
    """each Beatle onto his spot for the song's band setup, and the venue's mic stands where the game puts them"""
    venue = (prefs.get('Venue') or '').strip()
    path = venue_file(root, venue) if venue else None
    if not path:
        log("venue layout: no venue file for '%s'" % venue)
        return None
    layout, n = read_venue_layout(path)
    if not layout:
        log("venue layout: %s has no waypoint configuration I can read" % venue)
        return None
    if config is None:
        cfgs = _song_configs(song_dir, song) or [(0.0, VENUE_DEFAULT_CONFIG)]
    else:
        cfgs = [(0.0, config)]
    if not VENUE_SWITCHES:
        cfgs = cfgs[:1]
    config = cfgs[0][1]
    def ix(c):
        return min(VENUE_CONFIGS.index(c) if c in VENUE_CONFIGS else VENUE_CONFIGS.index(VENUE_DEFAULT_CONFIG), n - 1)
    idx = ix(config)
    for m, arm in built:
        if m not in layout:
            continue
        homes = []
        for f, c in cfgs:
            M = _cfg_xfm(layout, m, ix(c))
            if M is None:
                continue
            homes += [float(f), M.translation.x, M.translation.y, M.translation.z, M.to_euler().z]
        if not homes:
            continue
        arm.matrix_world = _cfg_xfm(layout, m, idx)
        arm['tbrb_home'] = list(arm.location) + [arm.rotation_euler.z]
        arm['tbrb_homes'] = homes
        if len(homes) > 5:
            _key_homes(arm, 1)
    mics = _venue_mic_names(layout)
    venue_coll = bpy.data.collections.new("%s %s" % (venue, 'mics'))
    coll.children.link(venue_coll)
    meshes = build_venue_props(path, mics, venue_coll, log)
    vbody = milo_unpack(open(path, 'rb').read())
    placed = []
    for k in mics:
        base = _inst_base(vbody, k)
        src = meshes.get(base) or []
        if not src:
            continue
        holder = bpy.data.objects.new(k, None)
        holder.empty_display_type = 'PLAIN_AXES'; holder.empty_display_size = 4.0
        venue_coll.objects.link(holder)
        holder.matrix_world = _cfg_xfm(layout, k, idx)
        holder['tbrb_venue_mic'] = True
        sw = []
        for f, c in cfgs:
            M = _cfg_xfm(layout, k, ix(c))
            if M is not None:
                sw += [float(f)] + [x for col in M.transposed()[:3] for x in col[:3]] + list(M.translation)
        holder['tbrb_switches'] = sw
        if len(cfgs) > 1:
            _key_holder_switches(holder, 1)
        for o in src:
            lx = list(o.get('tbrb_local_xfm') or [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0])
            L = Matrix((lx[0:3], lx[3:6], lx[6:9])).transposed().to_4x4()   # milo rows are the axes
            L.translation = Vector(lx[9:12])
            if o.parent is None:
                o.parent = holder; o.matrix_parent_inverse = Matrix(); o.matrix_basis = L
                o['tbrb_mesh_base'] = base
            else:
                c = o.copy(); venue_coll.objects.link(c)
                c.parent = holder; c.matrix_parent_inverse = Matrix(); c.matrix_basis = L
        placed.append(k)
    log("venue layout: %s, setup %s (#%d of %d); band on their spots, mics: %s"
        % (venue, config, idx, n, ', '.join(placed) or 'none'))
    if len(cfgs) > 1:
        log("venue layout: %d setup switch(es), followed: %s" % (len(cfgs) - 1, ', '.join(
            '%s @%.1fs' % (c, f / 30.0) for f, c in cfgs[1:])))
    return {'venue': venue, 'config': config, 'index': idx, 'layout': layout, 'mics': placed}


BAND = ('john', 'paul', 'george', 'ringo')
LIVE_OUTFITS = {'cavern': ['cavern', 'cavern02'], 'sullivan': ['sullivan'], 'shea': ['shea'],
                'budokan': ['budokan01', 'budokan02'], 'rooftop': ['rooftop']}
BAND_SPOTS = {'john': (-40.0, 0.0), 'paul': (40.0, 0.0), 'george': (-80.0, 10.0), 'ringo': (0.0, 70.0)}  # inches, until venue layouts


def _new_objects(fn):
    before = set(bpy.data.objects)
    fn()
    return [o for o in bpy.data.objects if o not in before]


def _into(objs, coll):
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)


def _activate(o):
    view = bpy.context.view_layer
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    view.objects.active = o


# ---------------------------------------------------------------- song outfits: studio / dream swaps, custom DLC scripts
OUTFIT_SWAPS = True     # dreamscape songs: both the studio ("hist") and the dream outfit, switched at the song's
#                         dream_outfit events (Girl: studio Revolver with headphones -> dream Revolver at frame 176)


def _dta_tokens(t):
    out = []; i = 0; n = len(t)
    while i < n:
        c = t[i]
        if c in ' \t\r\n':
            i += 1
        elif c == ';':
            while i < n and t[i] != '\n':
                i += 1
        elif c in '({[':
            out.append(('open', c)); i += 1
        elif c in ')}]':
            out.append(('close', c)); i += 1
        elif c in '"\'':
            j = t.find(c, i + 1)
            j = n if j < 0 else j
            out.append(('atom', t[i + 1:j])); i = j + 1
        else:
            j = i
            while j < n and t[j] not in ' \t\r\n(){}[];':
                j += 1
            out.append(('atom', t[i:j])); i = j
    return out


def dta_parse(text):
    """a .dta file -> nested lists (atoms as strings; quotes dropped)"""
    root = []; stack = [root]
    for kind, v in _dta_tokens(text):
        if kind == 'open':
            nl = []; stack[-1].append(nl); stack.append(nl)
        elif kind == 'close':
            if len(stack) > 1:
                stack.pop()
        else:
            stack[-1].append(v)
    return root


def song_outfit_script(song_dir, song):
    """The Beatles part of a custom song's songs.dta 'context' script (help! love version): which outfit pieces each
    Beatle hides, shares between his studio / dream outfits, merges in from other outfits, and which textures it
    swaps. -> [ops]; the set changes (script_task) are left alone.
      ('hide', beatle, set, mesh)        ('share', beatle, set, mesh)   (that set's mesh shows in both outfits)
      ('merge', beatle, set, 'char/<b>/outfit/<o>.milo', {deleted names})
      ('mat', beatle, set, mat, prop, texture or value)"""
    path = os.path.join(song_dir, 'songs.dta')
    if not os.path.exists(path):
        return []
    try:
        tree = dta_parse(open(path, encoding='latin1').read())
    except Exception:
        return []
    ctx = None
    for e in tree:
        if isinstance(e, list) and e and e[0] == song:
            for c in e[1:]:
                if isinstance(c, list) and c and c[0] == 'context':
                    ctx = c[1:]
    if not ctx:
        return []
    env = {}; ops = []

    def ev(x):
        if isinstance(x, str):
            return env.get(x, x) if x.startswith('$') else x
        if not x:
            return None
        if x[0] == 'find_obj' and len(x) >= 3:
            b = ev(x[-1])
            return ('char', b) if b in MEMBERS else None
        if x[0] == 'load_objects' and len(x) >= 2:
            return ('load', ev(x[1]), set())
        if len(x) >= 3 and x[1] == 'find':
            base = ev(x[0]); nm = ev(x[2])
            if isinstance(base, tuple) and base[0] == 'char' and nm in ('dream', 'hist'):
                return ('set', base[1], nm)
            if isinstance(base, tuple) and base[0] == 'set':
                return ('obj', base[1], base[2], nm)
            if x[0] == '$world':
                return ('world', nm)
        return None

    def run(x):
        if not isinstance(x, list) or not x:
            return
        h = x[0]
        if h == 'script_task':
            return
        if h == 'set' and len(x) >= 3 and isinstance(x[1], str) and x[1].startswith('$'):
            env[x[1]] = ev(x[2]); return
        if h == 'with' and len(x) >= 3:
            tgt = ev(x[1])
            for c in x[2:]:
                if not isinstance(c, list) or len(c) < 2:
                    continue
                if isinstance(tgt, tuple) and tgt[0] == 'set':
                    if len(c) >= 3 and c[1] == 'set_showing' and str(c[2]).upper() == 'FALSE':
                        ops.append(('hide', tgt[1], tgt[2], c[0]))
                    elif c[1] == 'add_object' and len(c) >= 3:
                        o = ev(c[2])
                        if isinstance(o, tuple) and o[0] == 'obj':
                            ops.append(('share', o[1], o[2], o[3]))
                elif isinstance(tgt, tuple) and tgt[0] == 'load':
                    if c[0] == 'delete':
                        tgt[2].add(ev(c[1]))
                    elif len(c) >= 3 and c[1] == 'set_showing' and str(c[2]).upper() == 'FALSE':
                        tgt[2].add(c[0])
            return
        if h == 'merge_dirs' and len(x) >= 3:
            src, dst = ev(x[1]), ev(x[2])
            if isinstance(src, tuple) and src[0] == 'load' and isinstance(dst, tuple) and dst[0] == 'set':
                ops.append(('merge', dst[1], dst[2], src[1], set(src[2])))
            return
        if isinstance(h, list) and len(x) >= 4 and x[1] == 'set':
            o = ev(h)
            if isinstance(o, tuple) and o[0] == 'obj' and x[2] in ('diffuse_tex', 'normal_map', 'specular_map', 'alpha_cut'):
                v = ev(x[3])
                v = v[1] if isinstance(v, tuple) and v[0] == 'world' else v
                ops.append(('mat', o[1], o[2], o[3], x[2], v))
            return
        if h in ('if', 'unless') and len(x) >= 3:
            for c in x[2:]:
                run(c)
            return
        for c in x:
            if isinstance(c, list):
                run(c)
    for c in ctx:
        run(c)
    return ops


def outfit_sets(char, member, prefs, opts):
    """[(outfit, set)]: one outfit (set None), or the studio ('hist') and the dream outfit for a song that swaps"""
    if opts.get('outfit'):
        return [(opts['outfit'], None)]
    folder = os.path.join(char, member, 'outfit', 'gen')
    have = {os.path.splitext(f)[0] for f in os.listdir(folder)} if os.path.isdir(folder) else set()
    st, dr = prefs.get('StudioOutfit', ''), prefs.get('DreamscapeOutfit', '')
    swaps = [v for v, f in (opts.get('_director') or {}).get('dream_outfit', []) if v]
    if opts.get('outfit_swaps', OUTFIT_SWAPS) and st in have and dr in have and st != dr and \
            (swaps or prefs.get('Venue', '') == 'dreamscape'):
        return [(st, 'hist'), (dr, 'dream')]
    return [(pick_outfit(char, member, prefs), None)]


def _base_name(n):
    return re.sub(r'\.\d{3}$', '', n)


def apply_outfit_script(member, arm, coll, char, ops, song_dir, song, opts, log):
    """the custom song's outfit edits for this Beatle (song_outfit_script), on his imported outfit objects"""
    mine = [o for o in ops if o[1] == member]
    if not mine:
        return
    objs = lambda: [o for o in coll.objects if o.type == 'MESH' and o.get('tbrb_outfit_set')]
    n = {'hide': 0, 'share': 0, 'merge': 0, 'mat': 0}
    for op in mine:
        if op[0] == 'hide':
            for o in objs():
                if o['tbrb_outfit_set'] == op[2] and _base_name(o.name) == op[3]:
                    o['tbrb_outfit_set'] = 'off'; n['hide'] += 1
        elif op[0] == 'share':
            for o in objs():
                if o['tbrb_outfit_set'] == op[2] and _base_name(o.name) == op[3]:
                    o['tbrb_outfit_set'] = 'both'; n['share'] += 1
        elif op[0] == 'merge':
            rel = op[3].replace('\\', '/')
            parts = rel.split('/')
            p = os.path.join(char, *parts[1:-1], 'gen', os.path.splitext(parts[-1])[0] + '.milo_xbox') \
                if len(parts) >= 3 else None
            if not p or not os.path.exists(p):
                log("%s: custom outfit: can't find %s" % (member, rel)); continue
            _activate(arm)
            with _NoBindFix(PM_AS_STORED.get(member)):
                new = _new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(
                    filepath=p, import_file_bones=True, import_textures=opts.get('textures', True),
                    parent_to_armature=True))
            new = _drop_blend_meshes(new, log, member)
            kept = 0; live = []
            for o in new:
                if o.type == 'MESH' and _base_name(o.name) in op[4]:
                    bpy.data.objects.remove(o, do_unlink=True); continue
                if o.type == 'MESH':
                    o['tbrb_outfit_set'] = op[2]; kept += 1
                live.append(o)
            _into(live, coll)
            n['merge'] += kept
        elif op[0] == 'mat':
            prop, val = op[4], op[5]
            mats = {m for o in objs() if o['tbrb_outfit_set'] in (op[2], 'both') for m in o.data.materials
                    if m and _base_name(m.name) == op[3]}
            if not mats:
                continue
            if prop == 'alpha_cut':
                for m in mats:
                    try:
                        m.blend_method = 'CLIP'
                    except Exception:
                        pass
                n['mat'] += 1; continue
            role = {'diffuse_tex': ('Diffuse', 'diffuse'), 'normal_map': ('Normal', 'normal'),
                    'specular_map': ('Specular', 'specular')}[prop]
            tp = song_file(song_dir, song, 'extra', val)
            img = None
            if os.path.exists(tp):
                try:
                    ti = next(m_ for k_, m_ in sys.modules.items() if k_.endswith('texture_importer') and 'milo' in k_)
                    img = ti.build_image(val, ti.parse_tex(open(tp, 'rb').read(), val), role[1])
                except Exception as e:
                    log("%s: custom outfit: texture %s failed (%s)" % (member, val, e))
            if img is None:
                continue
            for m in mats:
                for nd in (m.node_tree.nodes if m.node_tree else []):
                    if nd.type == 'TEX_IMAGE' and nd.label == role[0]:
                        nd.image = img; n['mat'] += 1
    log("%s: custom outfit script: %d hidden, %d shared studio/dream, %d merged in, %d texture swap(s)"
        % (member, n['hide'], n['share'], n['merge'], n['mat']))


def key_outfit_swaps(arm, coll, director, venue, start_frame, log, member):
    """show the studio ('hist') or the dream outfit by the song's dream_outfit events (frames at 30 fps)"""
    objs = [o for o in coll.objects if o.type == 'MESH' and o.get('tbrb_outfit_set')]
    if not objs:
        return
    ev = sorted((f, v) for v, f in (director or {}).get('dream_outfit', []) if v in ('dream', 'hist'))
    if ev:
        init = ev[0][1] if ev[0][0] <= 1.0 else ('hist' if ev[0][1] == 'dream' else 'dream')
    else:
        init = 'dream' if venue == 'dreamscape' else 'hist'
    marks = [(0.0, init)] + [(f, v) for f, v in ev if f > 1.0]
    seq = []
    for f, v in marks:
        if not seq or seq[-1][1] != v:
            seq.append((f, v))
    for o in objs:
        tag = o['tbrb_outfit_set']
        if tag == 'off':
            o.hide_viewport = o.hide_render = True
            continue
        if tag == 'both':
            continue
        for f, v in seq:
            hidden = tag != v
            o.hide_viewport = hidden; o.hide_render = hidden
            fr = start_frame + int(round(f))
            o.keyframe_insert('hide_viewport', frame=fr); o.keyframe_insert('hide_render', frame=fr)
    log("%s: outfit swaps: starts %s, %d switch(es)%s" % (member, init, len(seq) - 1,
        (" at " + ", ".join("%.0fs %s" % (f / 30.0, v) for f, v in seq[1:9])) if len(seq) > 1 else ""))


def pick_outfit(char, member, prefs):
    folder = os.path.join(char, member, 'outfit', 'gen')
    have = {os.path.splitext(f)[0] for f in os.listdir(folder)} if os.path.isdir(folder) else set()
    venue = prefs.get('Venue', '')
    wants = list(LIVE_OUTFITS.get(venue, []))
    wants += [prefs.get('StudioOutfit', ''), prefs.get('DreamscapeOutfit', '')]
    for w in wants:
        if w and w in have:
            return w
    return sorted(have)[0] if have else None


def build_member(member, char, prefs, opts, scene_coll, log):
    era = 'early' if prefs.get('Venue', '') in EARLY_VENUES else 'dream'
    coll = bpy.data.collections.new(member.capitalize())
    scene_coll.children.link(coll)
    gen = os.path.join(char, member, 'gen')
    objs = _new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(
        filepath=os.path.join(gen, '%s_skeleton.milo_xbox' % member), import_collisions=False))
    arms = [o for o in objs if o.type == 'ARMATURE']
    if not arms:
        log("%s: skeleton import failed" % member); return None
    arm = arms[0]
    _into(objs, coll)
    want = 'short' if era == 'early' else 'long'
    parts = ['%s_headhands_%s' % (member, want)]
    if not os.path.exists(os.path.join(gen, parts[0] + '.milo_xbox')):
        other = '%s_headhands_%s' % (member, 'long' if want == 'short' else 'short')
        if os.path.exists(os.path.join(gen, other + '.milo_xbox')):
            log("%s: no %s in the game files, using %s" % (member, parts[0], other))
            parts = [other]
    sets = outfit_sets(char, member, prefs, opts)
    outfit = sets[0][0]
    paths = [(os.path.join(gen, parts[0] + '.milo_xbox'), None)]
    for o_, set_ in sets:
        if o_:
            paths.append((os.path.join(char, member, 'outfit', 'gen', o_ + '.milo_xbox'), set_))
    if len(sets) > 1:
        log("%s: outfits: studio %s, dream %s (swapped by the song)" % (member, sets[0][0], sets[1][0]))
    for p, set_ in paths:
        if not os.path.exists(p):
            log("%s: missing %s" % (member, p)); continue
        _activate(arm)
        with _NoBindFix(PM_AS_STORED.get(member)):
            objs = _new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(
                filepath=p, import_file_bones=True, import_textures=opts.get('textures', True), parent_to_armature=True))
        objs = _drop_blend_meshes(objs, log, member)
        try:
            _place_file_bone_meshes(arm, p, objs, member, log)
        except Exception as e:
            log("%s: file-bone placement skipped (%s)" % (member, e))
        if FUR and opts.get('textures', True):
            try:
                fur_outfit(p, objs, log)
            except Exception as e:
                log("%s: fur skipped (%s)" % (member, e))
        if set_:
            for o in objs:
                if o.type == 'MESH':
                    o['tbrb_outfit_set'] = set_
        _into(objs, coll)
    if len(sets) > 1 and opts.get('_outfit_ops'):
        try:
            apply_outfit_script(member, arm, coll, char, opts['_outfit_ops'], opts.get('_song_dir', ''),
                                opts.get('_song', ''), opts, log)
        except Exception as e:
            log("%s: custom outfit script failed (%s)" % (member, e))
    if member == 'ringo' and opts.get('sticks', True) and not has_drumsticks(arm):
        _activate(arm)
        attach_drumsticks(arm, coll, log, os.path.dirname(char))
    vis = os.path.join(gen, 'viseme.milo_xbox')
    if opts.get('visemes', True) and os.path.exists(vis):
        _activate(arm)
        try:
            import_visemes(arm, vis, log)
        except Exception as e:
            log("%s: viseme import failed (%s)" % (member, e))
    arm['tbrb_outfit'] = outfit or ''
    x, y = BAND_SPOTS.get(member, (0.0, 0.0))
    arm.location = (x, y, 0.0)
    log("%s: skeleton, %s, outfit %s%s" % (member, parts[0], outfit or 'none',
                                         ", visemes" if opts.get('visemes', True) else ""))
    return arm, coll


def _drop_blend_meshes(objs, log=None, who=''):
    """the characters' 'Blend_*' meshes (face blend-shape helpers: Blend_L_Eye.mesh, Blend_R_Mouth.mesh ...) are
    always deleted on import"""
    keep, gone = [], []
    for o in objs:
        if o is not None and o.type == 'MESH' and o.name.lower().startswith('blend_'):
            gone.append(o)
        else:
            keep.append(o)
    for o in gone:
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    if gone and log:
        log("%s: removed %d Blend_ meshes" % (who, len(gone)))
    return keep


def build_instrument(member, arm, coll, char, prefs, opts, log, inst=None):
    insts = prefs.get(member.capitalize() + 'Instruments') or []
    if inst is None:
        if not insts:
            return None
        inst = insts[0]
    path = os.path.join(char, 'instrument', 'gen', inst + '.milo_xbox')
    if not os.path.exists(path):
        log("%s: instrument %s isn't in char/instrument/gen" % (member, inst)); return None
    objs = _new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(filepath=path, import_collisions=False))
    rigs = [o for o in objs if o.type == 'ARMATURE']
    if not rigs:
        log("%s: %s has no rig" % (member, inst)); return None
    rig = rigs[0]
    rig['tbrb_instrument'] = inst
    rig['tbrb_player'] = arm.name
    _activate(rig)
    objs += _new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(
        filepath=path, import_textures=opts.get('textures', True), parent_to_armature=True))
    _into(objs, coll)
    group = list(objs)
    if inst.startswith('drum'):
        log("%s: kit %s (placed and pinned by the song import)" % (member, inst))
        return rig, group
    if inst.startswith(('guitar', 'bass')):
        holder = bpy.data.objects.new('%s guitar rig %s' % (member, inst), None)
        coll.objects.link(holder)
        ct = holder.constraints.new('COPY_TRANSFORMS'); ct.target = arm; ct.subtarget = 'bone_guitar.mesh'
        off = bpy.data.objects.new('%s guitar offset %s' % (member, inst), None)
        coll.objects.link(off)
        off.parent = holder; off.rotation_euler = (0.0, 0.0, -math.pi / 2)
        rig.parent = off; rig.matrix_parent_inverse = Matrix(); rig.matrix_basis = Matrix()
        group += [holder, off]
        log("%s: %s on bone_guitar (copy transforms -> offset Z -90)" % (member, inst))
    elif inst_kind(member, inst)[0] == 'keys':
        # the game's way, like the drums: the keyboard sits at the player's origin (bone_piano_base on his root), so
        # the keys clips' hands land on its keys - checked on Hello Goodbye: Paul's fingers on the Steinway's keys
        rig.parent = arm; rig.matrix_parent_inverse = Matrix(); rig.matrix_basis = Matrix()
        how = "at his origin, under his hands"
        if not keys_standing(inst):
            bench = _piano_bench(char, arm, coll, opts, log)
            if bench:
                group += bench
                how += ", on the piano bench"
        log("%s: %s %s" % (member, inst, how))
    else:
        rig.location = arm.location + Vector((0, 25.0, 0))
        log("%s: %s placed next to him" % (member, inst))
    return rig, group


def keys_standing(inst):
    """the Vox Continental is played standing (keys_<tempo> stand clips); its 'sit' version, the grands, the upright
    and the organ seated"""
    i = (inst or '').lower()
    return 'voxcontinental' in i and not i.endswith('sit')


PIANO_BENCH_DROP = 7.0   # inches from his pelvis down to the bench top (thighs + seat)


def _piano_bench(char, arm, coll, opts, log):
    """a bench under a seated keyboardist: the game's steinwaygrand_bench prop (world/shared/props/instruments/piano;
    char/shared/gen/piano_bench.milo only holds its textures). The game sets the keys clips on his origin with no
    bench of its own, so it's placed under his pelvis in the seated pose, its top PIANO_BENCH_DROP below it."""
    root = os.path.dirname(char)
    p = os.path.join(root, 'world', 'shared', 'props', 'instruments', 'piano', 'gen', 'steinwaygrand_bench.milo_xbox')
    if not os.path.exists(p):
        return []
    try:
        sub = bpy.data.collections.new('bench tmp')
        objs = build_set_walk(p, sub, lambda *_: None, 'piano bench', depth=1) or []
        if not objs:
            bpy.data.collections.remove(sub)
            return []
        pts = [o.matrix_world @ Vector(v) for o in objs for v in o.bound_box]
        lo = Vector([min(q[i] for q in pts) for i in range(3)]); hi = Vector([max(q[i] for q in pts) for i in range(3)])
        long_x = (hi.x - lo.x) >= (hi.y - lo.y)
        # his seated pelvis, in his own space (rest of the keys clips: ~27 in up, ~5 in back)
        pel = Vector((0.0, -4.5, 27.5))
        R = Matrix() if long_x else Matrix.Rotation(math.pi / 2, 4, 'Z')
        ctr = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z))
        place = Matrix.Translation((pel.x, pel.y, pel.z - PIANO_BENCH_DROP)) @ R @ Matrix.Translation(-ctr)
        for o in objs:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
            W = place @ o.matrix_world
            o.parent = arm; o.matrix_parent_inverse = Matrix(); o.matrix_basis = W
            o['tbrb_piano_bench'] = True
        bpy.data.collections.remove(sub)
        return objs
    except Exception as e:
        log("piano bench skipped (%s)" % e)
        return []


def key_instrument_visibility(groups, segs, start_frame, fps, log, member):
    """show only the instrument in his hands: hide_viewport / hide_render keys at each switch"""
    for inst, objs in groups.items():
        spans = [(a, b) for a, b, i in segs if i == inst]
        for o in objs:
            if o.type == 'ARMATURE':
                continue   # the rig carries the frets action; its meshes and holder carry the visibility
            pts = []
            on_prev = None
            marks = sorted({0.0} | {a for a, b in spans} | {b for a, b in spans})
            for t in marks:
                on = any(a <= t + 1e-3 < b for a, b in spans)
                if on != on_prev:
                    pts.append((start_frame + int(round(t * fps)), not on))
                    on_prev = on
            for f, hidden in pts:
                o.hide_viewport = hidden; o.hide_render = hidden
                o.keyframe_insert('hide_viewport', frame=f)
                o.keyframe_insert('hide_render', frame=f)
            for fc in (o.animation_data.action.fcurves if o.animation_data and o.animation_data.action
                       and hasattr(o.animation_data.action, 'fcurves') else []):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
    log("%s: instruments switch %d time(s): %s" % (member, len(segs) - 1,
                                                  ", ".join("%s @%.0fs" % (i, a) for a, b, i in segs)))


@with_see_through
class IMPORT_OT_tbrb_band(bpy.types.Operator, ImportHelper):
    """Build the band for a song from the game folder (skeletons, heads, outfits, visemes, instruments) and bake the song"""
    bl_idname = "import_anim.tbrb_band"
    bl_label = "Build TBRB Band for Song"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".mid"
    filter_glob: StringProperty(default="*.mid", options={'HIDDEN'})
    john: BoolProperty(name="John", default=True)
    paul: BoolProperty(name="Paul", default=True)
    george: BoolProperty(name="George", default=True)
    ringo: BoolProperty(name="Ringo", default=True)
    outfit: StringProperty(name="Outfit", default="",
                           description="Outfit name in char/<beatle>/outfit/gen (empty: from the song's venue / studio outfit)")
    textures: BoolProperty(name="Textures", default=True)
    outfit_swaps: BoolProperty(name="Outfit swaps (studio / dream)", default=True,
        description="Dreamscape songs: build both the studio and the dream outfit and switch them where the song does")
    dream_sets: BoolProperty(name="Dreamscape sets", default=True,
        description="Import the song's dreamscape sets (abbey road, greenscreen scenes) and switch them at its scenetriggers")
    custom_outfits: BoolProperty(name="Custom song outfit script", default=True,
        description="Custom songs (songs.dta 'context'): the outfit pieces it hides, shares, merges in and retextures")
    visemes: BoolProperty(name="Visemes (face)", default=True)
    split_tracks: BoolProperty(name="Separate tracks (Body / Playing / Visemes)", default=False,
        description="Bake each Beatle onto 3 NLA tracks you can mute one by one: body, instrument playing and face")
    instruments: BoolProperty(name="Instruments", default=True)
    venue_layout: BoolProperty(name="Venue layout + mics", default=True,
        description="Stand each Beatle on his spot for the song's band setup in its venue (the game's waypoint "
                    "configuration) and put the venue's mic stands where the game has them")
    drum_kit: bpy.props.EnumProperty(
        name="Ringo's kit", default='AUTO',
        description="Which drum kit Ringo plays (his hits are fitted to it). Auto: the song's own venue kit",
        items=[('AUTO', "Song's kit", "The kit the game uses for this song's venue")] +
              [(k, k[5:].capitalize(), "char/instrument/gen/%s" % k) for k in DRUM_KITS])
    bake: BoolProperty(name="Bake the song", default=True)
    max_seconds: FloatProperty(name="Limit (s)", default=0.0, min=0.0, description="0 = the whole song")
    scenes: BoolProperty(name="Scene mocap", default=True,
                         description="Play the venue's staged mocap from the song's camera shots (like Birthday's trio "
                                     "jam) and move the Beatles to where the shot stages them")
    camera_shots: BoolProperty(name="Camera shots", default=True,
                               description="The song's cuts as cameras bound to timeline markers, each a real shot of the "
                                           "game's of the right kind. Shots move and hide Beatles, like in the game")
    camera_seed: IntProperty(name="Shuffle", default=1, min=0, description="Another number picks other shots")
    post_effects: BoolProperty(name="Post effects", default=True,
                               description="The song's film looks, colour grades and flashes, in the compositor (Blender 5+)")
    audio: BoolProperty(name="Song audio", default=True,
                        description="Put <song>.mp3 in the sequencer: from next to the song's .mid, or the audio folder "
                                    "(skipped if there isn't one)")
    audio_folder: StringProperty(name="Audio folder", default=AUDIO_FOLDER, subtype='DIR_PATH',
                                 description="Where your <song>.mp3 files are")
    lean: BoolProperty(name="Ringo: lean for far hits", default=True,
                       description="When a drum or cymbal is further out than his hit clip reaches, his body leans in "
                                   "through the IK (otherwise only his arm reaches)")
    lean_from: FloatProperty(name="Arm slack (in)", default=LEAN_FROM, min=1.0, max=20.0,
                             description="Ringo: inches short of a straight arm where his body starts turning / bending toward a far hit "
                                         "(bigger = leans more often)")

    def execute(self, context):
        if milo_tool('mesh_importer') is None:
            self.report({'ERROR'}, "The Milo Toolset add-on is missing. In the 3D view press N, open the TBRB tab and click "
                                   "Get Milo Toolset")
            return {'CANCELLED'}
        root = find_root(self.filepath)
        if not root:
            self.report({'ERROR'}, "Can't find the game's 'char' folder above " + self.filepath)
            return {'CANCELLED'}
        char = os.path.join(root, 'char')
        song_dir = os.path.dirname(os.path.abspath(self.filepath))
        song = os.path.splitext(os.path.basename(self.filepath))[0]
        prefs = load_song_prefs(song_dir, song)
        lines = []

        def log(s):
            lines.append(s); print("[TBRB band]", s)
        if ensure_30fps(context.scene):
            log("scene set to 30 fps")
        band = bpy.data.collections.new("%s band" % song)
        context.scene.collection.children.link(band)
        opts = dict(outfit=self.outfit.strip(), textures=self.textures, visemes=self.visemes)
        built = []
        try:
            opts['_director'] = director_props(milo_unpack(open(song_file(song_dir, song, song + '.milo_xbox'), 'rb').read()))
        except Exception:
            opts['_director'] = {}
        opts['_outfit_ops'] = song_outfit_script(song_dir, song) if self.custom_outfits else []
        opts['_song_dir'], opts['_song'] = song_dir, song
        opts['outfit_swaps'] = self.outfit_swaps
        if opts['_outfit_ops']:
            log("custom outfit script in songs.dta: %d Beatle edit(s)" % len(opts['_outfit_ops']))
        for m in BAND:
            if not getattr(self, m):
                continue
            r = build_member(m, char, prefs, opts, band, log)
            if not r:
                continue
            arm, coll = r
            try:
                key_outfit_swaps(arm, coll, opts['_director'], prefs.get('Venue', ''), 1, log, m)
            except Exception as e:
                log("%s: outfit swaps failed (%s)" % (m, e))
            if self.instruments:
                insts = prefs.get(m.capitalize() + 'Instruments') or []
                if m == 'ringo' and self.drum_kit != 'AUTO':
                    insts = [self.drum_kit]
                    log("ringo: kit %s (picked)" % self.drum_kit)
                segs = [(0.0, 1e9, insts[0])] if insts else []
                if len(insts) > 1:
                    try:
                        sm = song_file(song_dir, song, song + '.milo_xbox')
                        dirs = song_directions(milo_unpack(open(sm, 'rb').read()), m)
                        segs = inst_segments(dirs['Body'], insts, 1e9)
                    except Exception:
                        pass
                used = []
                for a_, b_, i_ in segs:
                    if i_ not in used:
                        used.append(i_)
                groups = {}
                for i_ in used:
                    try:
                        r_ = build_instrument(m, arm, coll, char, prefs, opts, log, inst=i_)
                        if r_:
                            groups[i_] = r_[1]
                    except Exception as e:
                        log("%s: instrument %s failed (%s)" % (m, i_, e))
                if len(segs) > 1 and groups:
                    key_instrument_visibility(groups, segs, 1, 30.0, log, m)
            built.append((m, arm))
        vinfo = None
        if self.venue_layout and built:
            try:
                vinfo = place_band_in_venue(root, song_dir, song, prefs, built, band, log)
            except Exception as e:
                log("venue layout failed (%s)" % e)
        if self.dream_sets:
            try:
                build_dream_sets(root, prefs, opts.get('_director') or {}, band, 1, log, built, song_dir, song, vinfo)
            except Exception as e:
                log("dreamscape sets failed (%s)" % e)
        if self.bake:
            for m, arm in built:
                _activate(arm)
                try:
                    bpy.ops.import_anim.tbrb_song(filepath=self.filepath, member=m, max_seconds=self.max_seconds,
                                                  audio=self.audio, audio_folder=self.audio_folder, lean=self.lean, lean_from=self.lean_from,
                                                  scenes=self.scenes,
                                                  split_tracks=self.split_tracks)
                except Exception as e:
                    log("%s: bake failed (%s)" % (m, e))
            if self.camera_shots and built:
                try:
                    import_camera_shots(context, root, song_dir, song, self.camera_seed, log)
                except Exception as e:
                    log("camera shots failed (%s)" % e)
                try:
                    dress_sets(context, root, song_dir, song, log)
                except Exception as e:
                    log("lighting failed (%s)" % e)
                try:
                    seat_chairs(context, root, song_dir, song, log)
                except Exception as e:
                    log("chairs failed (%s)" % e)
                if self.post_effects:
                    try:
                        import_post_effects(context, root, song_dir, song, log)
                    except Exception as e:
                        log("post effects failed (%s)" % e)
        self.report({'INFO'}, "Built %d Beatle(s) for %s" % (len(built), song))
        return {'FINISHED'}

    def draw(self, context):
        lay = self.layout
        row = lay.row()
        for p in ("john", "paul", "george", "ringo"):
            row.prop(self, p)
        for p in ("outfit", "outfit_swaps", "custom_outfits", "dream_sets", "textures", "visemes", "instruments", "venue_layout", "bake", "split_tracks",
                  "max_seconds", "audio", "audio_folder", "scenes", "camera_shots", "camera_seed", "post_effects"):
            lay.prop(self, p)
        if self.ringo:
            box = lay.box()
            box.prop(self, "drum_kit")
        box = lay.box()
        box.prop(self, "lean")
        sub = box.row(); sub.enabled = self.lean
        sub.prop(self, "lean_from")


# ------------------------------------------------------------------ operator
# ---------------------------------------------------------------- the song's camera shots
# song.anim's 'shot' keys only name a category (J_NEAR, GJPR_FAR, dc_g_walkplay...). The set that's up holds many
# BandCamShots per category and the game picks one each time, out of those whose flags fit the song: the band setup
# (kP9JohnPaul...), and in dreamscapes the song's DreamscapeCamera (kP9DreamSlow / Fast / Psych). (world_objects.dta,
# band_macros.dta.) A shot also hides Beatles (hide_list) and teleports them (targets) while it's up.
CAM_DREAM = {'kP9DreamSlow': 65536, 'kP9DreamFast': 131072, 'kP9DreamPsych': 262144}
CAM_FACING = 61440
CAM_AWAY = -100000.0            # where a Beatle the shot hides goes (his instrument follows him)
CAM_SHAKE = True                # the shots' handheld sway
CAM_BLUR = 0.012                # focus blur: a far background's blur, as part of the picture's height (0 = off)
CAM_FILTER = 0.8                # how much of the last frame's aim is kept while following a moving target
CAM_COLL = 'TBRB camera shots'
_CAM_SIG = struct.pack('>4I', 27, 42, 2, 5) + b'proj9'
_CAM_CACHE = {}
_CAM_PATHS = {}


class _CamRd:
    def __init__(self, b):
        self.b = b; self.o = 0

    def u(self):
        v, = struct.unpack_from('>I', self.b, self.o); self.o += 4; return v

    def f(self, n=1):
        v = struct.unpack_from('>%df' % n, self.b, self.o); self.o += 4 * n
        return v if n > 1 else v[0]

    def y(self):
        v = self.b[self.o]; self.o += 1; return v

    def s(self):
        n = self.u()
        if n > 200:
            raise ValueError('string of %d at %d' % (n, self.o))
        v = self.b[self.o:self.o + n].decode('latin1'); self.o += n
        return v

    def names(self):
        n = self.u()
        if n > 400:
            raise ValueError('list of %d at %d' % (n, self.o))
        return [self.s() for _ in range(n)]

    def ref(self):
        self.u(); a = self.s(); return a, self.s()

    def node(self):
        n, = struct.unpack_from('>H', self.b, self.o); self.o += 6
        for _ in range(n):
            t = self.u()
            if t in (16, 17, 19):
                self.node()
            elif t in (2, 3, 4, 5, 7, 18, 32, 33, 34, 35):
                self.s()
            else:
                self.u()


def parse_cam_shot(c):
    """a BandCamShot (rev 27, CamShot rev 42)"""
    r = _CamRd(c)
    r.u(); r.u(); r.u(); r.s()
    if r.y():
        r.node()
    r.s()
    if r.u() != 4:
        raise ValueError('no Anim')
    r.f(); r.u()
    d = {'keys': []}
    for _ in range(r.u()):
        k = dict(dur=r.f(), blend=r.f(), ease=r.f(), fov=r.f(), xfm=r.f(12), offs=r.f(2), blur=r.f(4))
        n = r.u()
        if n > 20:
            raise ValueError('%d targets' % n)
        k['targets'] = [r.ref() for _ in range(n)]
        k['focus'] = r.ref(); k['parent'] = r.ref(); k['parent_rot'] = r.y(); k['shake'] = r.f(4)
        k['zoom'] = r.f(); r.y()
        d['keys'].append(k)
    d['loop'] = r.y(); r.u()
    d['near'], d['far'] = r.f(2); d['dof'] = r.y(); r.f(2)
    d['path'] = r.s(); r.u(); d['cat'] = r.s()
    r.names(); d['hide'] = r.names(); d['show'] = r.names()
    for _ in range(3):
        r.names()
    r.y(); d['flags'] = r.u(); r.s()
    for _ in range(r.u()):                      # crowds (the live venues): name, how it turns, its 3D members
        r.s(); r.u(); n = r.u(); r.o += 8 * n; r.u()
    d['band'] = {}
    for _ in range(r.u()):
        n = r.s(); tele = r.y(); x = r.f(12); grp = r.s(); r.o += 17; env = [r.s() for _ in range(5)][4]; r.o += 5; r.s(); r.s(); r.o += 20
        d['band'][n] = (bool(tele), x, grp)
        if env:
            d.setdefault('env', {})[n] = env
    if not d['keys'] or not d['cat']:
        raise ValueError('empty')
    return d


def _cam_path(body, name):
    """a shot's camera path (TransAnim): ([(quaternion, frame)], [(position, frame)]), or None"""
    if name in _CAM_PATHS.setdefault(id(body), {}):
        return _CAM_PATHS[id(body)][name]
    got = None
    try:
        for t, n, c in milo_tree_entries(body):
            if t != 'TransAnim':
                continue
            try:
                r = _CamRd(c); r.u(); r.u(); r.s()
                if r.y():
                    r.node()
                r.s(); r.u(); r.f(); r.u(); r.s()
                rot = [(r.f(4), r.f()) for _ in range(r.u())]
                pos = [(r.f(3), r.f()) for _ in range(r.u())]
            except Exception:
                continue
            _CAM_PATHS[id(body)][n] = (rot, pos)
        got = _CAM_PATHS[id(body)].get(name)
    except Exception:
        pass
    _CAM_PATHS[id(body)][name] = got
    return got


def cam_shots_of(path):
    """every BandCamShot of a set milo, in file order: [dict]"""
    if path in _CAM_CACHE:
        return _CAM_CACHE[path]
    body = milo_unpack(open(path, 'rb').read())
    names = {}
    try:
        for t, n, c in milo_tree_entries(body):
            if t == 'BandCamShot':
                if not c.startswith(_CAM_SIG):      # the entry list slipped (Abbey Road): the names can't be trusted
                    names = {}; break
                names[c] = n
    except Exception:
        names = {}
    out, bad, i = [], 0, body.find(_CAM_SIG)
    while i >= 0:
        e = body.find(b'\xad\xde\xad\xde', i)
        c = body[i:e if e > 0 else len(body)]
        try:
            d = parse_cam_shot(c)
            d['name'] = names.get(c) or '%s_%d' % (d['cat'].lower(), len(out))
            d['track'] = _cam_path(body, d['path']) if d['path'] else None
            out.append(d)
        except Exception:
            bad += 1
        i = body.find(_CAM_SIG, i + 16)
    _CAM_CACHE[path] = (out, bad)
    return out, bad


def _cam_pick(cut, pool, cfg, dream, rng, recent, last_face):
    """one shot of the cut's category, the way the game filters them; not one of the last few, and facing another
    way than the one before when there's a choice"""
    same = [d for d in pool if d['cat'].lower() == cut.lower()]
    if not same:
        return None, 0
    staged = [d for d in same if any(t[2] for t in d['band'].values())]
    if staged and cut.lower().startswith('dc_'):
        # the scene mocap was baked for the first one (parse_scene_shot); any that plays the same clips will do
        clips = lambda d: sorted((n, t[2]) for n, t in d['band'].items())
        c = [d for d in staged if clips(d) == clips(staged[0]) and not any(k['parent'][0] for k in d['keys'])
             and (not d['path'] or d['track'])] or staged[:1]
        return rng.choice([d for d in c if d['name'] not in recent[-2:]] or c), len(c)
    bit = 1 << VENUE_CONFIGS.index(cfg) if cfg in VENUE_CONFIGS else 0
    ok = [d for d in same if (not bit or d['flags'] & bit) and (not dream or d['flags'] & dream)] or \
         [d for d in same if not bit or d['flags'] & bit] or same
    ok = [d for d in ok if (not d['path'] or d['track']) and not any(k['parent'][0] for k in d['keys'])] or ok
    n = len(ok)
    c = [d for d in ok if d['name'] not in recent] or ok
    c = [d for d in c if d['flags'] & CAM_FACING != last_face] or c
    return rng.choice(c), n


def _cam_ease(t, e):
    if e <= 0.0:
        return t
    return 0.5 + 0.5 * math.atan(e * (2.0 * t - 1.0)) / math.atan(e) if e < 1e3 else t


def _cam_segment(d, t):
    """(key a, key b, blend 0..1) at t frames into the shot"""
    K = d['keys']
    total = sum(k['dur'] + (k['blend'] if i + 1 < len(K) else 0.0) for i, k in enumerate(K))
    if d['loop'] and total > 0:
        t = t % total
    for i, k in enumerate(K):
        if t < k['dur'] or i + 1 == len(K):
            return k, k, 0.0
        t -= k['dur']
        if t < k['blend']:
            return k, K[i + 1], _cam_ease(t / k['blend'], k['ease'])
        t -= k['blend']
    return K[-1], K[-1], 0.0


def _cam_bone(arms, ref):
    arm = arms.get(ref[0])
    if arm is None:
        return None
    if not ref[1]:
        return arm.matrix_world.copy()          # no part named: the character himself, his spot on the floor
    pb = arm.pose.bones.get(ref[1]) or arm.pose.bones.get('bone_pelvis.mesh')
    return arm.matrix_world @ pb.matrix if pb else arm.matrix_world.copy()


def _cam_key_xfm(k, arms, aspect, path=None):
    """a key's camera (X right, Y forward, Z up), aimed at its targets with them at its screen offset"""
    M = _xfm_matrix(k['xfm'])
    if path is not None:
        M = M @ path
    P = _cam_bone(arms, k['parent']) if k['parent'][0] else None
    if P is not None:
        M = (P if k['parent_rot'] else Matrix.Translation(P.translation)) @ M
    pts = [B.translation for B in (_cam_bone(arms, t) for t in k['targets']) if B is not None]
    if pts:
        eye = M.translation.copy()
        d = sum(pts, Vector()) / len(pts) - eye
        if d.length > 1.0:
            d.normalize()
            h = math.tan(k['fov'] / 2.0)
            v = Vector((k['offs'][0] * h * aspect, 1.0, k['offs'][1] * h))
            # turn (about world Z) and tilt so the target lands on the offset, without rolling the camera
            yaw = math.atan2(-d.x, d.y); pitch = math.asin(max(-1.0, min(1.0, d.z)))
            R = Matrix.Rotation(yaw + math.atan2(v.x, 1.0), 4, 'Z') @ \
                Matrix.Rotation(pitch - math.atan2(v.z, math.hypot(v.x, 1.0)), 4, 'X')
            M = Matrix.Translation(eye) @ R
    return M


_CAM_TO_BL = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # the game looks along +Y


def _fc_points(fc):
    return [[kp.co[0], kp.co[1], kp.interpolation] for kp in fc.keyframe_points]


def _fc_write(fc, pts):
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(pts))
    fc.keyframe_points.foreach_set('co', [x for p in pts for x in p[:2]])
    for kp, p in zip(fc.keyframe_points, pts):
        kp.interpolation = p[2]
    fc.update()


CAM_STAGE_CURVES = (('location', 0), ('location', 1), ('location', 2), ('rotation_euler', 2))


def _cam_stage_band(arm, member, plan, end):
    """his spot for every shot: where the shot teleports him, out of sight if it hides him, else where he was.
    What was there before is kept on the rig (tbrb_shot_base), so a reshuffle starts from the same place"""
    import json
    if arm.animation_data is None:
        arm.animation_data_create()
    act = arm.animation_data.action
    if act is None:
        act = bpy.data.actions.new('%s staging' % arm.name); arm.animation_data.action = act
    fcs = {}
    for fc in _act_fcurves(act):
        if (fc.data_path, fc.array_index) in CAM_STAGE_CURVES:
            fcs[(fc.data_path, fc.array_index)] = fc
    if 'tbrb_shot_base' in arm:
        base = json.loads(arm['tbrb_shot_base'])
    else:
        base = []
        for path, i in CAM_STAGE_CURVES:
            fc = fcs.get((path, i))
            base.append(_fc_points(fc) if fc is not None and len(fc.keyframe_points)
                        else [[1.0, getattr(arm, path)[i], 'CONSTANT']])
        arm['tbrb_shot_base'] = json.dumps(base)
    curves = []
    for (path, i), pts in zip(CAM_STAGE_CURVES, base):
        fc = fcs.get((path, i)) or new_fcurve(act, arm, path, i, 'Scene staging')
        _fc_write(fc, pts); curves.append(fc)
    out = [[] for _ in curves]
    n_hide = n_tele = 0
    for a, b, d in plan:
        put = walk = None
        if d is not None:
            tele, x, grp = d['band'].get(member, (False, None, ''))
            if member in d['hide']:
                put = (None, None, CAM_AWAY, None); n_hide += 1
            elif tele and not grp:
                put = (x[9], x[10], x[11], math.atan2(x[1], x[0])); n_tele += 1
            elif tele:                  # staged mocap (walking and playing): his own steps, from the shot's real spot
                walk = x; n_tele += 1   # (the song bake fits them around the band's usual spots)
        if walk:
            x0, y0, r0 = (curves[j].evaluate(a) for j in (0, 1, 3))
            yaw = math.atan2(walk[1], walk[0]); c_, s_ = math.cos(yaw - r0), math.sin(yaw - r0)
            out[2].append([a, walk[11], 'CONSTANT'])
            for f in range(a, b):
                dx, dy = curves[0].evaluate(f) - x0, curves[1].evaluate(f) - y0
                mode = 'LINEAR' if f < b - 1 else 'CONSTANT'
                out[0].append([f, walk[9] + c_ * dx - s_ * dy, mode])
                out[1].append([f, walk[10] + s_ * dx + c_ * dy, mode])
                out[3].append([f, yaw + curves[3].evaluate(f) - r0, mode])
            continue
        for ci, fc in enumerate(curves):
            v = put[ci] if put else None
            if v is not None:
                out[ci].append([a, v, 'CONSTANT']); continue
            mid = [p for p in base[ci] if a < p[0] < b]
            last = [p for p in base[ci] if p[0] <= a]
            out[ci].append([a, fc.evaluate(a), last[-1][2] if last and mid else 'CONSTANT'])
            out[ci] += mid
    for fc, pts in zip(curves, out):
        _fc_write(fc, pts)
    return n_hide, n_tele


def _cam_backdrop(scene, gs_sets):
    """the greenscreen scenes' objects, hung on one empty that will follow the shots' cameras (the game draws them
    from the scene's own camera, behind whatever the shot shows)"""
    rig = next((o for o in scene.objects if o.get('tbrb_backdrop')), None)
    tops = [o for o in scene.objects if o.parent is None and o.get('tbrb_set') in gs_sets and not o.get('tbrb_backdrop')]
    if rig is None:
        mask = next((o for o in tops if o.get('tbrb_mask') is not None), None)
        view = next((o for o in tops if o.type == 'EMPTY'), None)
        if mask is None and view is None:
            return None
        rig = bpy.data.objects.new('greenscreen follows the camera', None)
        rig['tbrb_backdrop'] = True
        V = Matrix.Identity(4)
        if mask is not None:        # its plane stands d in front of the viewer and is 0.95 d half as high
            hh = max(abs(v.co.z) for v in mask.data.vertices)
            V = mask.matrix_world @ Matrix.Translation((0.0, -hh / 0.95, 0.0))
        else:
            V.translation = view.matrix_world.translation
        rig['tbrb_view'] = [x for r in V for x in r]
        (mask or view).users_collection[0].objects.link(rig)
        rig.empty_display_size = 10.0
    vv = list(rig['tbrb_view'])
    Vi = Matrix((vv[0:4], vv[4:8], vv[8:12], vv[12:16])).inverted()
    for o in tops:
        o.parent = rig; o.matrix_parent_inverse = Vi
    return rig


def _cam_members(scene):
    out = {}
    for o in scene.objects:
        if o.type == 'ARMATURE' and 'tbrb_player' not in o and ('tbrb_home' in o or 'tbrb_outfit' in o):
            m = next((m for m in MEMBERS if o.name.lower().startswith(m)), None)
            if m:
                out.setdefault(m, o)
    return out


def import_camera_shots(context, root, song_dir, song, seed, log, start_frame=1):
    """the song's cuts as cameras bound to timeline markers, a real shot of the right kind picked for each"""
    import random
    scene = context.scene
    arms = _cam_members(scene)
    if not arms:
        log("camera shots: no Beatles from the band import in this scene"); return 0
    P = director_props(milo_unpack(open(song_file(song_dir, song, song + '.milo_xbox'), 'rb').read()))
    prefs = load_song_prefs(song_dir, song)
    cuts = sorted(((f, n) for n, f in P.get('shot', []) if n), key=lambda x: x[0])
    if not cuts:
        log("camera shots: %s has no shot keys" % song); return 0
    # which set is up, and its shots
    names = [n for n in list(prefs.get('MiniVenues') or []) + list(prefs.get('Scenes') or []) if n]
    venue = (prefs.get('Venue') or '').strip()
    stage, gs_sets = {}, set()
    for n in names:
        p = find_set_milo(root, n)
        if not p:
            continue
        if os.sep + 'greenscreen' + os.sep in p.lower():
            gs_sets.add(n)
            p = os.path.join(root, 'world', 'dreamscape', 'greenscreen', 'gen', 'greenscreen.milo_xbox')
        stage[n] = p
    seq = []
    for f, n in sorted((f, n) for n, f in P.get('scenetrigger', []) if n):
        k = next((k for k in sorted(stage, key=len, reverse=True) if n.lower().startswith(k.lower())), None)
        if k and (not seq or seq[-1][1] != k):
            seq.append((f, k))
    if stage and (not seq or seq[0][0] > 1.0):
        seq.insert(0, (0.0, names[0] if names[0] in stage else next(iter(stage))))
    if not stage:
        p = venue_file(root, venue)
        if not p:
            log("camera shots: no set file for %s" % venue); return 0
        stage[venue] = p; seq = [(0.0, venue)]

    def at(lst, f, default=None):
        cur = default
        for t, v in lst:
            if t <= f + 1.5:
                cur = v
        return cur
    # a set change between two cuts is a cut as well (the old set's shot can't go on)
    for f, k in seq[1:]:
        if not any(abs(f - c) < 3.0 for c, _ in cuts):
            cuts.append((f, at(cuts, f, cuts[0][1])))
            cuts.sort(key=lambda x: x[0])
    dream = CAM_DREAM.get(prefs.get('DreamscapeCamera') or '', 0) if venue == 'dreamscape' else 0
    cfgs = _song_configs(song_dir, song) or [(0.0, VENUE_DEFAULT_CONFIG)]
    pools = {}
    for k, p in stage.items():
        pools[k], bad = cam_shots_of(p)
        log("camera shots: %s: %d shots%s" % (os.path.basename(p)[:-10], len(pools[k]), ", %d unread" % bad if bad else ""))
    rng = random.Random(seed)
    plan, recent, face, missing, choice = [], [], None, [], []
    end = max(scene.frame_end, int(cuts[-1][0]) + start_frame + 1)
    cuts = [(int(round(start_frame + f)), f, n) for f, n in cuts]
    for i, (F, f, n) in enumerate(cuts):
        e = cuts[i + 1][0] if i + 1 < len(cuts) else end + 1
        k = at(seq, f, seq[0][1])
        d, nc = _cam_pick(n, pools[k], at(cfgs, f, cfgs[0][1]), dream, rng, recent[-6:], face)
        if d is None:
            missing.append(n)
        else:
            recent.append(d['name']); face = d['flags'] & CAM_FACING; choice.append(nc)
        plan.append((F, e, d, n, k))
    # clear a previous set of cameras (only ours)
    old = next((c for c in scene.collection.children_recursive if c.get('tbrb_cam_shots')), None)
    if old:
        for o in list(old.objects):
            data = o.data; bpy.data.objects.remove(o, do_unlink=True)
            if data and not data.users:
                bpy.data.cameras.remove(data)
    for mk in [m for m in scene.timeline_markers if m.name.startswith('cut ')]:
        scene.timeline_markers.remove(mk)
    coll = old or bpy.data.collections.new(CAM_COLL)
    if not old:
        coll['tbrb_cam_shots'] = 1; scene.collection.children.link(coll)
    scene['tbrb_cam_song'] = os.path.join(song_dir, song + '.mid'); scene['tbrb_cam_seed'] = seed
    nh = nt = 0
    for m, arm in arms.items():
        a, b = _cam_stage_band(arm, m, [(F, e, d) for F, e, d, n, k in plan], end)
        nh += a; nt += b
    rig = _cam_backdrop(scene, gs_sets) if gs_sets else None
    for o in scene.objects:                     # the stand-in floor: the game has none, and its cameras show that
        if o.get('tbrb_set') == 'greenscreen floor':
            if o.animation_data:
                o.animation_data.action = None
            o.hide_viewport = o.hide_render = True
    aspect = scene.render.resolution_x * scene.render.pixel_aspect_x / \
        max(1.0, scene.render.resolution_y * scene.render.pixel_aspect_y)
    was = scene.frame_current
    rig_keys = []
    for i, (F, e, d, n, k) in enumerate(plan):
        if d is None:
            continue
        cam = bpy.data.cameras.new('%02d %s' % (i + 1, n)); cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 24.0
        cam.clip_start = max(1.0, d['near'] * 0.5); cam.clip_end = 100000.0; cam.display_size = 8.0
        ob = bpy.data.objects.new(cam.name, cam); coll.objects.link(ob)
        ob.rotation_mode = 'QUATERNION'
        ob['tbrb_shot'] = d['name']; ob['tbrb_category'] = n; ob['tbrb_set_up'] = k; ob['tbrb_hides'] = ', '.join(d['hide'])
        ob['tbrb_env'] = ';'.join('%s=%s' % kv for kv in (d.get('env') or {}).items() if kv[0] in MEMBERS)
        live = any(kk['targets'] or kk['parent'][0] for kk in d['keys'])
        shaky = CAM_SHAKE and any(kk['shake'][0] > 0 and any(kk['shake'][2:]) for kk in d['keys'])
        still = len(d['keys']) == 1 and not live and not d.get('track') and not shaky
        frames = [F] if still else sorted(set(range(F, e, 2)) | {e - 1})
        rows, pq, pl = [], None, None
        for fr in frames:
            if live or fr == F:
                scene.frame_set(fr)
            A, B, t = _cam_segment(d, fr - F)
            path = None
            if d.get('track') and any(d['track']):
                rk, pk = d['track']
                tot = sum(kk['dur'] + kk['blend'] for kk in d['keys'][:-1]) + d['keys'][-1]['dur'] or float(e - F)
                last = max([x[1] for x in rk] + [x[1] for x in pk])
                path = _anim_local(Matrix(), rk, pk, [], min(1.0, (fr - F) / tot) * last)
            Ma = _cam_key_xfm(A, arms, aspect, path); fov = A['fov'] + A['zoom']
            loc, q = Ma.translation.copy(), Ma.to_quaternion()
            if t > 0.0:
                Mb = _cam_key_xfm(B, arms, aspect, path); qb = Mb.to_quaternion()
                if q.dot(qb) < 0:
                    qb.negate()
                loc = loc.lerp(Mb.translation, t); q = q.slerp(qb, t)
                fov += (B['fov'] + B['zoom'] - fov) * t
            if pq is not None:
                if pq.dot(q) < 0:
                    q.negate()
                if live:
                    q = q.slerp(pq, CAM_FILTER ** 2)
            pq = q.copy()
            freq, amp, sx, sy = A['shake']
            shq = q
            if CAM_SHAKE and freq > 0 and (sx or sy):       # handheld sway: up to max angle (degrees) each way
                from mathutils import noise
                tt = (fr - F) / 30.0 * freq
                ax_ = noise.noise(Vector((tt, i * 7.3, 0.0))) * amp / 0.3; ay_ = noise.noise(Vector((tt, i * 7.3, 50.0))) * amp / 0.3
                shq = q @ Euler((math.radians(sy * ax_), 0.0, math.radians(sx * ay_)), 'XYZ').to_quaternion()
            foc = None
            if d.get('dof') and A['focus'][0]:
                B_ = _cam_bone(arms, A['focus'])
                if B_ is not None and B_.translation.z > CAM_AWAY / 2:       # not on someone this shot hides
                    foc = max(5.0, (shq.inverted() @ (B_.translation - loc)).y)
            rows.append((fr, loc, shq @ _CAM_TO_BL.to_quaternion(), max(0.02, fov), shq, foc))
        act = bpy.data.actions.new('shot ' + cam.name); ob.animation_data_create().action = act
        for path, n_, get in (('location', 3, lambda r: r[1]), ('rotation_quaternion', 4, lambda r: r[2])):
            for ax in range(n_):
                _fc_write(new_fcurve(act, ob, path, ax, 'Camera'), [[r[0], get(r)[ax], 'LINEAR'] for r in rows])
        lact = bpy.data.actions.new('lens ' + cam.name); cam.animation_data_create().action = lact
        _fc_write(new_fcurve(lact, cam, 'lens', 0, 'Camera'),
                  [[r[0], 12.0 / math.tan(r[3] / 2.0), 'LINEAR'] for r in rows])
        fr_ = [r for r in rows if r[5]]
        if CAM_BLUR and fr_:
            k0 = d['keys'][0]; dist = fr_[len(fr_) // 2][5]; f_ = 0.012 / math.tan(fr_[0][3] / 2.0)
            spot = 0.024 * CAM_BLUR * max(0.0, min(1.0, k0['blur'][1])) * (1.0 - 0.7 * min(1.0, k0['blur'][0]))
            if spot > 1e-5:
                cam.dof.use_dof = True; cam.dof.aperture_fstop = max(0.0005, f_ * f_ / (dist * spot))
                _fc_write(new_fcurve(lact, cam, 'dof.focus_distance', 0, 'Camera'), [[r[0], r[5], 'LINEAR'] for r in fr_])
        mk = scene.timeline_markers.new('cut %02d %s' % (i + 1, n), frame=F); mk.camera = ob
        if i == 0 or scene.camera is None:
            scene.camera = ob
        if rig is not None and k in gs_sets:
            rig_keys += [(r[0], r[1], r[4], math.tan(r[3] / 2.0) / 0.3, r is rows[-1]) for r in rows]
    if rig is not None and rig_keys:
        rig.rotation_mode = 'QUATERNION'
        if rig.animation_data and rig.animation_data.action:
            bpy.data.actions.remove(rig.animation_data.action)
        act = bpy.data.actions.new('greenscreen follows the camera'); rig.animation_data_create().action = act
        far = 4.0                     # the backdrop well behind the band whatever the shot's distance; same picture
        for path, n_, get in (('location', 3, lambda r: r[1]), ('rotation_quaternion', 4, lambda r: r[2]),
                              ('scale', 3, lambda r: (far * r[3], far, far * r[3]))):
            for ax in range(n_):
                _fc_write(new_fcurve(act, rig, path, ax, 'Camera'),
                          [[r[0], get(r)[ax], 'CONSTANT' if r[4] else 'LINEAR'] for r in rig_keys])
    scene.frame_set(was)
    log("camera shots: %d cuts, seed %d; %d-%d shots to choose from per cut; Beatles hidden %d times, placed by the "
        "shot %d times%s" % (sum(1 for p in plan if p[2]), seed, min(choice or [0]), max(choice or [0]), nh, nt,
                             "; no shot for " + ', '.join(sorted(set(missing))) if missing else ''))
    return len(plan)


# ---------------------------------------------------------------- the game's look: set shading, lights, billboards
# The sets are shaded the way the game does it, worked out in the material (texture x material colour x baked vertex
# light, or ambient + the group's Environ lights) and shown as emission, so no Blender light touches them. The Beatles
# keep their real shader and get the lights of their own Environ (john.env ...), each linked to him alone; lights that
# hang on the game's camera follow the shots. Colours are display values in the game: x^2.2 = Blender's linear.
LOOK_COLL = 'TBRB lights'
BACKDROP_FAR = 14.0             # how many times further off the nearest backdrops that hang on the camera go
_g22 = lambda c: tuple(max(0.0, float(x)) ** 2.2 for x in c[:3])


def _lk_str(c, o):
    n, = struct.unpack_from('>I', c, o)
    if n > 160 or o + 4 + n > len(c):
        raise ValueError('string')
    return c[o + 4:o + 4 + n].decode('latin1'), o + 4 + n


def _lk_env(c):
    o = 17; n, = struct.unpack_from('>I', c, o); o += 4
    L = []
    for _ in range(n):
        a, o = _lk_str(c, o); L.append(a)
    f = struct.unpack_from('>10f', c, o)
    d = {'lights': L, 'ambient': f[0:3], 'fog': (f[4], f[5], f[6:9]) if c[o + 40] else None, 'adjust': None}
    m = re.search(rb'([ -~]{1,80}\.env)([\x00\x01])\x00{4}', c[o + 40:])   # whose ambient and fog it takes, then its own
    d['owner'] = m.group(1).decode() if m else ''                       # colour grading: a switch and the matrix
    if m and m.group(2) == b'\x01' and o + 40 + m.end() + 48 <= len(c):
        d['adjust'] = struct.unpack_from('>12f', c, o + 40 + m.end())
    return d


def _lk_light(c):
    lf, wf = struct.unpack_from('>12f', c, 21), struct.unpack_from('>12f', c, 69)
    o = 121; _, o = _lk_str(c, o); par, o = _lk_str(c, o + 1)
    col = struct.unpack_from('>3f', c, o); o += 16
    rng, ty, fall = struct.unpack_from('>fIf', c, o)
    return {'local': _xfm_matrix(lf), 'world': _xfm_matrix(wf), 'parent': par, 'color': col, 'range': rng,
            'type': ty, 'fall': fall}


def _lk_mat(c):
    """blend mode, colour, environ / prelit switches, alpha cut, UV tiling, texture"""
    b, = struct.unpack_from('>I', c, 17)
    col = struct.unpack_from('>4f', c, 21)
    d = {'blend': b, 'color': col, 'env': bool(c[37]), 'prelit': bool(c[38]), 'cut': bool(c[43]),
         'cut_at': struct.unpack_from('>I', c, 44)[0] / 255.0, 'gen': struct.unpack_from('>I', c, 49)[0],
         'repeat': struct.unpack_from('>I', c, 53)[0] == 1}
    d['uv'] = struct.unpack_from('>12f', c, 57)
    d['tex'], o = _lk_str(c, 105)
    _, o = _lk_str(c, o)            # next pass
    d['cull'] = bool(c[o + 1])      # (after the intensify switch) back faces are not drawn: nearly everything
    return d


def _lk_parts(c):
    """a ParticleSys: (world matrix, material, stored particles [(x, y, z, w, r, g, b, a, size)])"""
    W = _xfm_matrix(struct.unpack_from('>12f', c, 94))
    mat = next((m.group().decode() for m in re.finditer(rb'[\x20-\x7e]{2,80}\.mat', c)), '')
    for n in range((len(c) - 200) // 36, 0, -1):
        o = len(c) - 36 * n
        if struct.unpack_from('>I', c, o - 4)[0] == n:
            return W, mat, [struct.unpack_from('>9f', c, o + 36 * k) for k in range(n)]
    return W, mat, []


def _lk_image(mat):
    """the picture an imported material shows"""
    if mat is None or not mat.node_tree:
        return None
    for n in mat.node_tree.nodes:
        if n.type == 'GROUP' and 'Diffuse' in n.inputs and n.inputs['Diffuse'].is_linked:
            x = n.inputs['Diffuse'].links[0].from_node
            while x is not None and x.type != 'TEX_IMAGE':
                l = next((i.links[0] for i in x.inputs if i.is_linked), None); x = l.from_node if l else None
            if x is not None:
                return x.image
    im = [n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and not n.image.is_float]
    return next((i for i in im if not re.search(r'norm|spec', i.name, re.I)), im[0] if im else None)


def _lk_store_spot(o, node):
    """keep each point's place and normal in the set as the file has it (for a mesh hung on the camera)"""
    if node is None:
        return False
    if o.data.users > 1:
        o.data = o.data.copy()
    me, W = o.data, node[1]; N = W.to_3x3().inverted_safe().transposed()
    for nm, vals in (('tbrb_p0', [W @ v.co for v in me.vertices]), ('tbrb_n0', [(N @ v.normal).normalized() for v in me.vertices])):
        a = me.attributes.get(nm) or me.attributes.new(nm, 'FLOAT_VECTOR', 'POINT')
        a.data.foreach_set('vector', [x for v in vals for x in v])
    return True


def _lk_keys(nt, sock, axis, keys, mode='LINEAR'):
    """key one number of a node socket. Two keys on a frame are a jump: the first moves a hair earlier"""
    keys = sorted(((float(f), float(v)) for f, v in keys), key=lambda x: x[0]); out = []
    for k, (f, v) in enumerate(keys):
        if k + 1 < len(keys) and keys[k + 1][0] - f < 0.05:
            if out and out[-1][0] >= f - 0.05:
                continue
            f -= 0.05
        out.append([f, v, mode])
    if not out:
        return
    if axis is None:
        sock.default_value = out[0][1]
    else:
        sock.default_value[axis] = out[0][1]
    ad = nt.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new('Set material')
    _fc_write(new_fcurve(ad.action, nt, sock.path_from_id('default_value'), axis or 0, 'Material'), out)


def _lk_shader(name, d, img, env, lights, vcol=None, uv=None, fx=None, pictures=None, spot=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    m['tbrb_look'] = 1
    nt = m.node_tree; nd, ln = nt.nodes, nt.links
    for n in list(nd):
        nd.remove(n)

    def new(t, **k):
        n = nd.new(t)
        for a, v in k.items():
            setattr(n, a, v)
        return n

    def vm(op, a, b):
        n = new('ShaderNodeVectorMath', operation=op)
        for i, v in ((0, a), (1, b)):
            if v is None:
                continue
            if hasattr(v, 'links') or hasattr(v, 'is_output'):
                ln.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH') else n.outputs['Vector']

    def mth(op, a, b=None, clamp=False):
        n = new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in ((0, a), (1, b)):
            if v is None:
                continue
            if hasattr(v, 'is_output'):
                ln.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]
    col = None; alpha = d['color'][3]
    rgb = new('ShaderNodeRGB'); rgb.outputs[0].default_value = _g22(d['color']) + (1.0,)
    rgb.name = rgb.label = 'tbrb_matcolor'
    mal = new('ShaderNodeValue'); mal.outputs[0].default_value = alpha; mal.name = mal.label = 'tbrb_matalpha'
    col, alpha = rgb.outputs[0], mal.outputs[0]
    if img is not None:
        t = new('ShaderNodeTexImage', image=img, extension='REPEAT' if d['repeat'] else 'EXTEND')
        u = new('ShaderNodeUVMap')
        if uv:
            u.uv_map = uv
        x = d['uv']; vec = u.outputs[0]
        if d['gen'] == 1 and (abs(x[0] - 1) > 1e-3 or abs(x[4] - 1) > 1e-3 or any(abs(q) > 1e-3 for q in x[9:11])):
            mp = new('ShaderNodeMapping')               # V runs down in the game
            mp.inputs['Scale'].default_value = (x[0], x[4], 1.0)
            mp.inputs['Location'].default_value = (x[9], 1.0 - x[4] - x[10], 0.0)
            ln.new(vec, mp.inputs['Vector']); vec = mp.outputs[0]
        if any(k.startswith('tex_xfm ') for k in fx or {}):     # a moving texture: slides, turns about its middle
            for l in list(vec.links):
                ln.remove(l)
            mp = new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = (x[0] or 1.0, x[4] or 1.0, 1.0)
            mp.inputs['Location'].default_value = (x[9], -x[10], 0.0)
            ln.new(vm('SUBTRACT', u.outputs[0], (0.5, 0.5, 0.0)), mp.inputs['Vector'])
            vec = vm('ADD', mp.outputs[0], (0.5, 0.5, 0.0))
            for k, sock, ax, f_ in (('x', 'Location', 0, lambda v: v), ('y', 'Location', 1, lambda v: -v),
                                    ('yaw', 'Rotation', 2, lambda v: -math.radians(v)),
                                    ('x_scale', 'Scale', 0, lambda v: v), ('y_scale', 'Scale', 1, lambda v: v)):
                if fx.get('tex_xfm ' + k):
                    _lk_keys(nt, mp.inputs[sock], ax, [(f, f_(v)) for f, v in fx['tex_xfm ' + k]])
        ln.new(vec, t.inputs[0])
        tc, ta = t.outputs['Color'], t.outputs['Alpha']
        swaps = (fx or {}).get('diffuse_tex') or []
        for tn in dict.fromkeys(v for _, v in swaps):            # a texture that changes: each picture in its turn
            im = (pictures or {}).get(tn)
            if im is None or im is img:
                continue
            t2 = new('ShaderNodeTexImage', image=im, extension=t.extension); ln.new(vec, t2.inputs[0])
            use = new('ShaderNodeValue'); use.outputs[0].default_value = 0.0
            _lk_keys(nt, use.outputs[0], None, [(f, 1.0 if v == tn else 0.0) for f, v in swaps], 'CONSTANT')
            for w_ in (0, 1):
                mx = new('ShaderNodeMix', data_type='VECTOR' if not w_ else 'FLOAT')
                a_, b_ = (4, 5) if not w_ else (2, 3)
                ln.new(use.outputs[0], mx.inputs[0]); ln.new(ta if w_ else tc, mx.inputs[a_])
                ln.new(t2.outputs['Alpha' if w_ else 'Color'], mx.inputs[b_])
                if w_:
                    ta = mx.outputs[0]
                else:
                    tc = mx.outputs[1]
        col = vm('MULTIPLY', col, tc)
        alpha = mth('MULTIPLY', alpha, ta)
    if (fx or {}).get('color'):
        for ax in range(3):
            _lk_keys(nt, rgb.outputs[0], ax, [(f, max(0.0, v[ax]) ** 2.2) for f, v in fx['color'] if v])
    if (fx or {}).get('alpha'):
        _lk_keys(nt, mal.outputs[0], None, fx['alpha'])
    if vcol and (d['prelit'] or vcol == 'tbrb_color'):
        a = new('ShaderNodeAttribute', attribute_name=vcol)
        g = new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2
        ln.new(a.outputs['Color'], g.inputs[0])
        col = vm('MULTIPLY', col, g.outputs[0]); alpha = mth('MULTIPLY', alpha, a.outputs['Alpha'])
    if d['env'] and env:
        geo = new('ShaderNodeNewGeometry'); tot = tuple(env['ambient'])
        pos, nor = geo.outputs['Position'], geo.outputs['Normal']
        if spot:                    # moved here from where the file has it, and so from its lights: lit as if still there
            pos = new('ShaderNodeAttribute', attribute_name='tbrb_p0').outputs['Vector']
            nor = new('ShaderNodeAttribute', attribute_name='tbrb_n0').outputs['Vector']
        for L in lights:
            c = tuple(L['color'])
            if L['type'] == 1:
                w = mth('MAXIMUM', vm('DOT_PRODUCT', nor,
                                      tuple(-(L['world'].to_3x3() @ Vector((0, 1, 0))).normalized())), 0.0)
            elif L['type'] in (0, 2):
                to = vm('SUBTRACT', tuple(L['world'].translation), pos)
                nrm = new('ShaderNodeVectorMath', operation='NORMALIZE'); ln.new(to, nrm.inputs[0])
                w = mth('MAXIMUM', vm('DOT_PRODUCT', nor, nrm.outputs[0]), 0.0)
                span = max(1.0, L['range'] - L['fall'])
                w = mth('MULTIPLY', w, mth('DIVIDE', mth('SUBTRACT', L['range'], vm('LENGTH', to, None)), span, True))
            else:
                continue
            s = new('ShaderNodeVectorMath', operation='SCALE'); s.inputs[0].default_value = c
            ln.new(w, s.inputs['Scale']); tot = vm('ADD', tot, s.outputs[0])
        if isinstance(tot, tuple):
            tot = _g22(tot)
        else:
            g = new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2
            ln.new(tot, g.inputs[0]); tot = g.outputs[0]
        col = vm('MULTIPLY', col, tot)
        if env.get('adjust'):
            M_ = env['adjust']
            g = new('ShaderNodeGamma'); g.inputs[1].default_value = 1.0 / 2.2; ln.new(col, g.inputs[0])
            x3 = new('ShaderNodeCombineXYZ')
            for ch in range(3):
                ln.new(mth('ADD', vm('DOT_PRODUCT', g.outputs[0], (M_[ch], M_[3 + ch], M_[6 + ch])), M_[9 + ch], True), x3.inputs[ch])
            g = new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2; ln.new(x3.outputs[0], g.inputs[0]); col = g.outputs[0]
    em = new('ShaderNodeEmission'); ln.new(col, em.inputs['Color'])
    tr = new('ShaderNodeBsdfTransparent'); out = new('ShaderNodeOutputMaterial')
    b = d['blend']; clear = True
    if d['cut']:
        alpha = mth('MULTIPLY', alpha, mth('GREATER_THAN', alpha, d['cut_at']))
    if b == 6:                                           # multiply: what's behind x this colour
        ln.new(col, tr.inputs['Color']); sh = tr.outputs[0]
    elif b in (2, 4):                                    # add
        if b == 4:
            ln.new(alpha, em.inputs['Strength'])
        a = new('ShaderNodeAddShader'); ln.new(tr.outputs[0], a.inputs[0]); ln.new(em.outputs[0], a.inputs[1])
        sh = a.outputs[0]
    elif b == 0:
        sh = tr.outputs[0]
    elif b == 3 or d['cut']:
        x = new('ShaderNodeMixShader'); ln.new(alpha, x.inputs[0])
        ln.new(tr.outputs[0], x.inputs[1]); ln.new(em.outputs[0], x.inputs[2]); sh = x.outputs[0]
    else:
        sh = em.outputs[0]; clear = False
    ln.new(sh, out.inputs[0])
    for at_, v in (('surface_render_method', 'BLENDED' if clear and b in (2, 4, 6) else 'DITHERED'),
                   ('blend_method', 'BLEND' if clear and b in (2, 4, 6) else 'HASHED' if clear else 'OPAQUE')):
        try:
            setattr(m, at_, v)
        except Exception:
            pass
    m.use_backface_culling = d.get('cull', True)     # the file's own switch: off only for a few (butterfly wings)
    m.diffuse_color = tuple(d['color'][:3]) + (1.0,)
    return m


def _lk_board_group(mat):
    """geometry nodes: a square on every point, turned to the camera in use, as big as the point's size"""
    g = bpy.data.node_groups.new('TBRB billboards ' + mat.name, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, K = g.nodes, g.links
    i, o = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    q = N.new('GeometryNodeMeshGrid')
    for s, v in (('Size X', 1.0), ('Size Y', 1.0), ('Vertices X', 2), ('Vertices Y', 2)):
        q.inputs[s].default_value = v
    st = N.new('GeometryNodeStoreNamedAttribute'); st.data_type = 'FLOAT2'; st.domain = 'CORNER'
    st.inputs['Name'].default_value = 'UVMap'
    K.new(q.outputs['Mesh'], st.inputs['Geometry']); K.new(q.outputs['UV Map'], st.inputs['Value'])
    cam = N.new('GeometryNodeInputActiveCamera'); inf = N.new('GeometryNodeObjectInfo'); inf.transform_space = 'RELATIVE'
    K.new(cam.outputs[0], inf.inputs['Object'])
    sz = N.new('GeometryNodeInputNamedAttribute'); sz.data_type = 'FLOAT'; sz.inputs['Name'].default_value = 'tbrb_size'
    p = N.new('GeometryNodeInstanceOnPoints')
    m2p = N.new('GeometryNodeMeshToPoints')
    K.new(i.outputs[0], m2p.inputs[0]); K.new(m2p.outputs[0], p.inputs['Points'])
    K.new(st.outputs[0], p.inputs['Instance']); K.new(inf.outputs['Rotation'], p.inputs['Rotation'])
    K.new(sz.outputs[0], p.inputs['Scale'])
    r = N.new('GeometryNodeRealizeInstances'); sm = N.new('GeometryNodeSetMaterial')
    K.new(p.outputs[0], r.inputs[0]); K.new(r.outputs[0], sm.inputs[0]); sm.inputs['Material'].default_value = mat
    K.new(sm.outputs[0], o.inputs[0])
    return g


def _lk_boards(name, W, parts, mat, coll):
    me = bpy.data.meshes.new(name); me.from_pydata([W @ Vector(p[:3]) for p in parts], [], [])
    a = me.attributes.new('tbrb_size', 'FLOAT', 'POINT'); a.data.foreach_set('value', [p[8] for p in parts])
    a = me.attributes.new('tbrb_color', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', [x for p in parts for x in p[4:8]])
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    md = o.modifiers.new('Billboards', 'NODES'); md.node_group = _lk_board_group(mat)
    return o


def _lk_shown(objs):
    """[(frame, hidden)] of a set, from one of its objects"""
    best = []
    for o in objs:
        if o.get('tbrb_onscreen'):
            return [(float(f), bool(h)) for f, h in json.loads(o['tbrb_onscreen'])]
    for o in objs:
        act = o.animation_data.action if o.animation_data else None
        for fc in _act_fcurves(act) if act else []:
            if fc.data_path == 'hide_render' and len(fc.keyframe_points) > len(best):
                best = [(kp.co[0], kp.co[1] > 0.5) for kp in fc.keyframe_points]
    return best


def _lk_key_hide(o, keys):
    for f, h in keys:
        o.hide_render = o.hide_viewport = bool(h)
        o.keyframe_insert('hide_render', frame=f); o.keyframe_insert('hide_viewport', frame=f)


def _lk_read(root, name):
    p = find_set_milo(root, name)
    hx = read_milo_set(p) if p else None
    if hx is None:
        return None
    fx = hx.get('fx') or {}
    out = {'path': p, 'hx': hx, 'env': {}, 'lit': {}, 'mat': {}, 'part': {}, 'grp_env': {}}
    for (t, n), c in fx.items():
        try:
            if t == 'Environ':
                out['env'][n] = _lk_env(c)
            elif t == 'Light':
                out['lit'][n] = _lk_light(c)
            elif t == 'ParticleSys':
                out['part'][n] = _lk_parts(c)
        except Exception:
            pass
    graded = {t for tracks in (hx.get('propanims') or {}).values() for t, path, *_ in tracks
              if path in ('saturation', 'lightness', 'contrast', 'brightness', 'in_lo', 'in_hi', 'out_lo', 'out_hi')}
    was = {n: (e['ambient'], e['fog']) for n, e in out['env'].items()}
    for n, e in out['env'].items():
        if e['owner'] in was:
            e['ambient'], e['fog'] = was[e['owner']]
        if n in graded:             # the set recolours this one itself (Abbey Road's black and white...): what's saved is
            e['adjust'] = None      # just the last frame somebody looked at, and those anims start from no change
    for n, c in hx['mats'].items():
        try:
            out['mat'][n] = _lk_mat(c)
        except Exception:
            pass
    for g, c in (hx.get('group_chunks') or {}).items():
        e = next((e for e in out['env'] if struct.pack('>I', len(e)) + e.encode() in c), None)
        if e:
            out['grp_env'][g] = e
    return out


def dress_sets(context, root, song_dir, song, log):
    """shade the built song's sets like the game, add their grass / leaf billboards, and light the band"""
    scene = context.scene
    sets = {}
    for o in scene.objects:
        k = o.get('tbrb_set')
        if k and k != 'greenscreen floor':
            sets.setdefault(k, []).append(o)
    arms = _cam_members(scene)
    old = next((c for c in scene.collection.children_recursive if c.get('tbrb_lights')), None)
    if old:
        for o in list(old.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    lc = old or bpy.data.collections.new(LOOK_COLL)
    if not old:
        lc['tbrb_lights'] = 1; scene.collection.children.link(lc)
    rig = next((o for o in scene.objects if o.get('tbrb_camrig')), None)
    if rig is None:
        rig = bpy.data.objects.new('lights on the camera', None); rig['tbrb_camrig'] = True
        lc.objects.link(rig); rig.empty_display_size = 8.0
    cams = next((c for c in scene.collection.children_recursive if c.get('tbrb_cam_shots')), None)
    if cams:
        _lk_follow_cameras(scene, rig, cams)
    ti = milo_tool('texture_importer')
    ambient = []
    n_mat = n_board = n_pt = n_lit = n_turn = 0
    env_plan = _lk_env_plan(scene, cams)
    end = scene.frame_end
    for k, objs in sets.items():
        D = _lk_read(root, k)
        if D is None:
            log("look: no milo for %s" % k); continue
        shown = _lk_shown(objs) or [(1.0, False)]
        made = {}
        for o in objs:
            if o.type != 'MESH' or o.get('tbrb_mask') is not None or o.get('tbrb_board'):
                continue
            mn = o.get('milo_material') or ''
            src = o.material_slots[0].material if o.material_slots else None
            if src is not None and src.get('tbrb_look'):
                src = bpy.data.materials.get(src.get('tbrb_src', '')) or src
            d = D['mat'].get(mn)
            if d is None:
                continue
            chain = list(o.get('tbrb_chain') or [])
            en = next((D['grp_env'][c] for c in chain if c in D['grp_env']), None)
            env = D['env'].get(en)
            vc = o.data.color_attributes[0].name if len(o.data.color_attributes) else None
            uv = o.data.uv_layers[0].name if len(o.data.uv_layers) else None
            spot = bool(cams and o.get('tbrb_cam0'))
            if spot and d['env'] and not _lk_store_spot(o, (D['hx'].get('nodes') or {}).get(o.get('tbrb_milo'))):
                spot = False
            key = (mn, en if d['env'] else None, vc if d['prelit'] else None, spot)
            if key not in made:
                img = _lk_image(src) if d['tex'] else None
                mfx = json.loads(o['tbrb_matfx']) if o.get('tbrb_matfx') else None
                pics = {}
                for tn in {v for _, v in (mfx or {}).get('diffuse_tex', ()) if v}:
                    if ti and tn in D['hx']['texs']:
                        try:
                            pics[tn] = bpy.data.images.get(tn) or ti.build_image(tn, ti.parse_tex(D['hx']['texs'][tn], tn), 'diffuse')
                        except Exception:
                            pass
                made[key] = _lk_shader('%s | %s' % (mn, en or 'plain'), d, img, env,
                                       [D['lit'][l] for l in (env or {}).get('lights', []) if l in D['lit']], vc, uv, mfx, pics, spot)
                made[key]['tbrb_src'] = src.name if src else ''
                if src:
                    src.use_fake_user = True
                n_mat += 1
            if not o.material_slots:
                o.data.materials.append(made[key])
            else:
                for s in o.material_slots:
                    s.material = made[key]
        for o in [o for o in objs if o.get('tbrb_board')]:
            bpy.data.objects.remove(o, do_unlink=True)
        hung = [o for o in objs if o.name in bpy.data.objects and o.get('tbrb_cam0') and (o.parent is None or o.parent.get('tbrb_hung'))]
        if hung and cams:
            back = next((o for o in scene.objects if o.get('tbrb_hung')), None)
            if back is None:
                back = bpy.data.objects.new('backdrops on the camera', None); back['tbrb_hung'] = True
                objs[0].users_collection[0].objects.link(back); back.empty_display_size = 1.0
            back.parent = rig
            # the game paints them one over the other in a set order, all behind the band. Here that's done by distance:
            # moving one off and growing it to match leaves the picture as it is
            grp, order = D['hx'].get('groups') or {}, D['hx'].get('order') or {}
            home = {o: next((c for c in list(o.get('tbrb_chain') or [])[1:] if c in grp), None) for o in hung}
            layers = sorted({order.get(g, 0.0) for g in home.values()}, reverse=True)
            for o in hung:
                g = home[o]; k = min(2, layers.index(order.get(g, 0.0)))
                n = grp[g].index(o['tbrb_milo']) if g and o['tbrb_milo'] in grp[g] else 0
                far = BACKDROP_FAR * (1.0, 8.0, 30.0)[k] * 0.85 ** n
                c0 = list(o['tbrb_cam0'])
                o.parent = back
                o.matrix_parent_inverse = Matrix.Scale(far, 4) @ Matrix([c0[i:i + 4] for i in (0, 4, 8, 12)]).inverted()
        coll = objs[0].users_collection[0] if objs and objs[0].name in bpy.data.objects else lc
        for n, (W, mn, parts) in D['part'].items():
            d = D['mat'].get(mn)
            if not parts or d is None:
                continue
            img = None
            if ti and d['tex'] in D['hx']['texs']:
                try:
                    img = bpy.data.images.get(d['tex']) or \
                        ti.build_image(d['tex'], ti.parse_tex(D['hx']['texs'][d['tex']], d['tex']), 'diffuse')
                except Exception:
                    img = None
            en = next((e for g, e in D['grp_env'].items() if n in (D['hx'].get('groups') or {}).get(g, ())), None)
            env = D['env'].get(en)
            d = dict(d, env=False, cull=False)  # flat cards: the stored colours carry their light; they always face the camera
            m = _lk_shader('%s | cards' % mn, d, img, None, [], 'tbrb_color', 'UVMap')
            o = _lk_boards(n, W, parts, m, coll)
            o['tbrb_set'] = k; o['tbrb_board'] = 1
            _lk_key_hide(o, shown)
            n_board += 1; n_pt += len(parts)
        # the band's lights while this set is up
        amb = [D['env']['%s.env' % m]['ambient'] for m in arms if '%s.env' % m in D['env']]
        avg = [max(0.0, sum(x[i] for x in amb) / len(amb)) for i in range(3)] if amb else [0.3] * 3
        for mem, arm in arms.items():
            recv = arm.users_collection[0]
            for en in ['%s.env' % mem] + sorted({e for f, x in env_plan.get(mem, []) if x for e in [x]} - {'%s.env' % mem}):
                env = D['env'].get(en)
                if env is None:
                    continue
                on = _lk_and(shown, env_plan.get(mem, []), en, '%s.env' % mem)
                if not any(not h for f, h in on):
                    continue
                for ln_ in env['lights']:
                    L = D['lit'].get(ln_)
                    if L is None or max(L['color']) < 0.004:
                        continue
                    da = bpy.data.lights.new('%s %s %s' % (k, mem, ln_), 'SUN')
                    # the game adds ambient and light as display values, Blender as linear ones: this much light on top
                    # of the ambient gives the game's brightness on a surface facing it
                    q = [(a_ + c_) ** 2.2 - a_ ** 2.2 for a_, c_ in zip(avg, L['color'])]
                    top = max(q)
                    da.color = tuple(x / top for x in q); da.energy = math.pi * top; da.use_shadow = False
                    lo = bpy.data.objects.new(da.name, da); lc.objects.link(lo)
                    if L['parent'].lower().endswith('.cam') or (k in _lk_gs(root, sets) and L['type'] == 1):
                        lo.parent = rig; lo.matrix_parent_inverse = Matrix.Identity(4)
                        lo.matrix_basis = Matrix.LocRotScale(
                            L['local'].translation, L['local'].to_quaternion() @ _CAM_TO_BL.to_quaternion(), None)
                    elif L['type'] == 1:
                        lo.matrix_world = Matrix.LocRotScale(
                            L['world'].translation, L['world'].to_quaternion() @ _CAM_TO_BL.to_quaternion(), None)
                        # the studio turns every Beatle's lights to suit the song's mic setup; the angle saved with
                        # the light is only the last setup someone had open
                        turned = _lk_light_turns(root, song_dir, song, k, ln_)
                        lo.rotation_mode = 'QUATERNION'
                        for ff, M_ in turned:
                            lo.rotation_quaternion = M_.to_quaternion() @ _CAM_TO_BL.to_quaternion()
                            lo.keyframe_insert('rotation_quaternion', frame=ff); n_turn += 1
                        act_ = lo.animation_data.action if lo.animation_data else None
                        for fc in _act_fcurves(act_) if act_ else []:
                            for kp in fc.keyframe_points:
                                kp.interpolation = 'CONSTANT'
                    else:                       # a lamp: shines from its spot at him, wherever he stands
                        lo.location = _lk_light_spot(root, song_dir, song, k, ln_) or L['world'].translation
                        tc = lo.constraints.new('DAMPED_TRACK'); tc.target = arm
                        tc.subtarget = 'bone_neck.mesh' if 'bone_neck.mesh' in arm.pose.bones else ''
                        tc.track_axis = 'TRACK_NEGATIVE_Z'
                    try:
                        lo.light_linking.receiver_collection = recv
                    except Exception:
                        pass
                    _lk_key_hide(lo, on); n_lit += 1
        a = tuple(sum(x[i] for x in amb) / len(amb) for i in range(3)) if amb else (0.3, 0.3, 0.3)
        ambient += [(f, a) for f, h in shown if not h]
    w = scene.world or bpy.data.worlds.new('TBRB ambient'); scene.world = w; w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    bg = nt.nodes.new('ShaderNodeBackground'); bg.name = 'tbrb_ambient'; ow = nt.nodes.new('ShaderNodeOutputWorld')
    lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMixShader')
    bk = nt.nodes.new('ShaderNodeBackground'); bk.inputs[0].default_value = (0, 0, 0, 1)
    nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); nt.links.new(bg.outputs[0], mx.inputs[1])
    nt.links.new(bk.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], ow.inputs[0])
    for f, a in sorted(ambient):
        bg.inputs[0].default_value = _g22(a) + (1.0,); bg.inputs[0].keyframe_insert('default_value', frame=f)
    act = nt.animation_data.action if nt.animation_data else None
    for fc in _act_fcurves(act) if act else []:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
    scene.view_settings.view_transform = 'Standard'
    log("look: %d set materials shaded like the game, %d billboard systems (%d cards), %d lights on the band"
        % (n_mat, n_board, n_pt, n_lit))
    if n_turn:
        log("look: %d light angles set for the song's mic setups" % n_turn)
    return n_mat


def _lk_light_turns(root, song_dir, song, setname, light):
    """[(frame, Matrix)] a Beatle's light in each of the song's mic setups, from the set's waypoint table"""
    try:
        L = _set_layout(root, find_set_milo(root, setname))
        if not L or light not in L[0]:
            return []
        out = []
        for f, c in _song_configs(song_dir, song) or [(0.0, VENUE_DEFAULT_CONFIG)]:
            M = _cfg_xfm(L[0], light, min(VENUE_CONFIGS.index(c), L[1] - 1))
            if M is not None:
                out.append((1 + int(round(f)), M))
        return out
    except Exception:
        return []


def _lk_gs(root, sets):
    return {k for k in sets if os.sep + 'greenscreen' + os.sep in (find_set_milo(root, k) or '').lower()}


def _lk_light_spot(root, song_dir, song, setname, light):
    """a studio lamp's place for the song's mic setup (the set's waypoint table moves them)"""
    try:
        L = _set_layout(root, find_set_milo(root, setname))
        if not L or light not in L[0]:
            return None
        c = (_song_configs(song_dir, song) or [(0.0, VENUE_DEFAULT_CONFIG)])[0][1]
        M = _cfg_xfm(L[0], light, min(VENUE_CONFIGS.index(c), L[1] - 1))
        return M.translation.copy() if M is not None else None
    except Exception:
        return None


def _lk_env_plan(scene, cams):
    """{member: [(frame, Environ a shot swaps in, or '')]}"""
    out = {}
    if cams:
        for mk in sorted((m for m in scene.timeline_markers if m.camera and m.name.startswith('cut ')), key=lambda m: m.frame):
            ov = dict(x.split('=') for x in str(mk.camera.get('tbrb_env', '')).split(';') if '=' in x)
            for m in MEMBERS:
                out.setdefault(m, []).append((float(mk.frame), ov.get(m, '')))
    return out


def _lk_and(shown, plan, env, default):
    """[(frame, hidden)] for a light of `env`: hidden unless its set is up and the shot lights him with it"""
    fr = sorted({f for f, _ in shown} | {f for f, _ in plan} | {1.0})

    def at(l, f, d):
        for t, v in l:
            if t <= f + 1e-6:
                d = v
        return d
    out = []
    for f in fr:
        h = at(shown, f, shown[0][1]) or (at(plan, f, '') or default) != env
        if not out or out[-1][1] != h:
            out.append((f, h))
    return out


def _lk_follow_cameras(scene, rig, cams):
    """the empty the camera lights hang on: every shot's camera in turn (game axes)"""
    mk = sorted((m for m in scene.timeline_markers if m.camera and m.name.startswith('cut ')), key=lambda m: m.frame)
    if not mk:
        return
    rows = []
    back = _CAM_TO_BL.to_quaternion().inverted()
    for i, m in enumerate(mk):
        e = mk[i + 1].frame if i + 1 < len(mk) else scene.frame_end + 1
        act = m.camera.animation_data.action if m.camera.animation_data else None
        cu = {(f.data_path, f.array_index): f for f in (_act_fcurves(act) if act else [])}
        frames = sorted({int(kp.co[0]) for kp in cu[('location', 0)].keyframe_points if m.frame <= kp.co[0] < e} | {m.frame, e - 1})
        for f in frames:
            q = Quaternion([cu[('rotation_quaternion', j)].evaluate(f) for j in range(4)]) @ back
            rows.append((f, [cu[('location', j)].evaluate(f) for j in range(3)], q, f == e - 1))
    rig.rotation_mode = 'QUATERNION'
    act = bpy.data.actions.new('lights on the camera'); rig.animation_data_create().action = act
    for path, n, get in (('location', 3, lambda r: r[1]), ('rotation_quaternion', 4, lambda r: r[2])):
        for ax in range(n):
            _fc_write(new_fcurve(act, rig, path, ax, 'Camera'),
                      [[r[0], get(r)[ax], 'CONSTANT' if r[3] else 'LINEAR'] for r in rows])


POST_TREE = 'TBRB post effects'
ECHO_COPIES = 14        # copies in the video feedback; later ones are off the screen


class _PpRd:
    def __init__(self, c, o):
        self.c = c; self.o = o

    def f(self, n=1):
        v = struct.unpack_from('>%df' % n, self.c, self.o); self.o += 4 * n
        return v[0] if n == 1 else v

    def b(self):
        self.o += 1; return self.c[self.o - 1]

    def s(self):
        n, = struct.unpack_from('>I', self.c, self.o)
        if n > 128:
            raise ValueError('name')
        v = self.c[self.o + 4:self.o + 4 + n].decode('ascii'); self.o += 4 + n
        return v


def parse_postproc(c):
    """a PostProc (rev 30). `xfm` is the game's own finished colour matrix (hue, saturation, contrast and levels baked
    in): out = rgb x 3x3 + offset, on display values"""
    def go(o):
        r = _PpRd(c, o); d = {}
        d['bloom_color'] = r.f(4); d['bloom'] = r.f(); d['bloom_at'] = r.f(); d['lum_map'] = r.s(); r.o += 4
        d['xfm'] = r.f(12); d['hslcb'] = r.f(5); d['levels'] = r.f(16)
        d['flicker'] = r.f(4); d['noise_scale'] = r.f(3); d['noise'] = r.f(); d['noise_still'] = r.b(); d['noise_map'] = r.s()
        d['trail'] = r.f(2); d['fps'] = r.f(); d['poster'] = r.f(); d['poster_max'] = r.f()
        d['kaleido'] = r.f(4); d['kaleido_flip'] = r.b(); d['distort'] = r.f()
        d['echo'] = r.f(); d['echo_color'] = r.f(4); d['echo_mix'] = r.f(); d['echo_solid'] = r.b()
        d['smear'] = r.f(); d['smear_color'] = r.f(4)
        d['gradient_map'] = r.s(); d['gradient'] = r.f(4); d['refract_map'] = r.s(); d['refract'] = r.f(8)
        d['chroma'] = r.f(); d['vignette_color'] = r.f(4); d['vignette'] = r.f()
        if r.o != len(c):
            raise ValueError('length')
        return d
    for o in [17] + list(range(18, min(140, len(c)))):      # a few carry editor notes in front
        try:
            return go(o)
        except (ValueError, struct.error, UnicodeDecodeError):
            continue
    raise ValueError("PostProc")


_PP_CACHE = {}


def post_effects(root):
    """{name: PostProc} of world/shared/gen/camera.milo_xbox"""
    p = os.path.join(root, 'world', 'shared', 'gen', 'camera.milo_xbox')
    if p not in _PP_CACHE:
        out = {}; tex = {}
        if os.path.exists(p):
            for t, n, c in milo_tree_entries(milo_unpack(open(p, 'rb').read())):
                if t == 'PostProc':
                    try:
                        out[n] = parse_postproc(c)
                    except Exception:
                        pass
                elif t == 'Tex':
                    tex[n] = c
        _PP_CACHE[p] = (out, tex)
    return _PP_CACHE[p]


def song_post_keys(body):
    """[(frame, effect name)]: the song's postproc track. Between two keys the game blends one effect into the next;
    two keys on one frame are a cut"""
    i = body.find(b'postproc_interp')
    if i < 0:
        return []
    o = i + 15 + 4
    n, = struct.unpack_from('>I', body, o); o += 4
    out = []
    for _ in range(min(n, 5000)):
        nm = ''
        for _ in range(2):
            k, = struct.unpack_from('>I', body, o); o += 4
            if k > 128:
                return out
            nm = body[o:o + k].decode('latin1'); o += k
        f, = struct.unpack_from('>f', body, o); o += 4
        out.append((f, nm))
    return out


def _pp_values(d, strips=()):
    """what the compositor needs of one effect: {(node, socket index): value}"""
    M = d['xfm']; on = 1.0 if d['poster'] >= 0.5 else 0.0
    v = {}
    for ch, nm in enumerate(('red', 'green', 'blue')):
        for j in range(3):
            v['tbrb matrix ' + nm, 1, j] = M[3 * j + ch]
        v['tbrb offset', 1, ch] = M[9 + ch]
        v['tbrb bloom colour', 1, ch] = d['bloom_color'][ch] * max(0.0, d['bloom'])
        v['tbrb vignette colour', 1, ch] = d['vignette_color'][ch]
        v['tbrb echo colour', 1, ch] = d['echo_color'][ch]
    v['tbrb bloom curve', 1, None] = max(0.0, d['bloom_at'])
    v['tbrb grain', 1, None] = d['noise'] if d['noise_map'] else 0.0      # no texture, no grain (seen on 360 footage)
    # one-step posterizing shows on PS3 but not on Xbox 360 (side by side footage of Nowhere Man; the files are the same)
    v['tbrb posterize fine', 1, None] = 1.0 if d['poster'] > 1.0 else 0.0
    v['tbrb posterize steps', 1, None] = max(1.0, d['poster'])
    v['tbrb posterize back', 1, None] = max(1.0, d['poster'])
    v['tbrb posterize below', 0, None] = (d['poster_max'] if d['poster_max'] < 0.999 else 1.01) * on if d['poster_max'] > 0 else -1.0
    v['tbrb vignette', 1, None] = d['vignette']
    n, size, angle, far = d['kaleido']
    v['tbrb kaleido', 1, None] = 1.0 if n >= 1.0 else 0.0
    v['tbrb kaleido slices', 1, None] = max(1.0, n); v['tbrb kaleido angle', 1, None] = angle
    v['tbrb kaleido size', 1, None] = size; v['tbrb kaleido radius', 1, None] = far
    for t in strips:
        v['tbrb gradient ' + t, 1, None] = d['gradient'][0] if t == d['gradient_map'] else 0.0
    # video feedback, measured on Xbox 360 footage of Nowhere Man (speed 2, mix 0.2): every copy is the one before it
    # 1 / (1 - 5% x speed) times as big (1.111; 1.112 measured) and half the mix (10%) nearer to the colour
    v['tbrb echo', 1, None] = 1.0 if d['echo'] else 0.0
    v['tbrb echo step', 1, None] = 1.0 / max(0.4, 1.0 - 0.05 * d['echo'])
    v['tbrb echo mix', 1, None] = 0.5 * d['echo_mix']
    return v


def _pp_grain_image(ti, tex):
    """the game's grain: its noise texture tiled over the screen twice at two sizes, made once as a 1280 x 720 picture"""
    import numpy as np
    im = bpy.data.images.get('TBRB grain')
    if im is not None:
        return im
    W, H = 1280, 720
    a = None
    if ti is not None and 'noise_mono.tex' in tex:
        try:
            src = ti.build_image('tbrb noise', ti.parse_tex(tex['noise_mono.tex'], 'noise_mono.tex'), 'diffuse')
            w, h = src.size
            px = np.empty(w * h * 4, dtype=np.float32); src.pixels.foreach_get(px)
            a = px.reshape(h, w, 4)[..., 0].copy(); bpy.data.images.remove(src)
        except Exception:
            a = None
    if a is None:
        a = 0.5 + 0.1 * np.random.default_rng(1).standard_normal((512, 512)).astype(np.float32)
    h, w = a.shape

    def tiled(nx, ny):          # area average, as the texture's mip levels would give
        big = np.concatenate([a, a[:1]], 0); big = np.concatenate([big, big[:, :1]], 1)
        cs = np.zeros((h + 1, w + 1)); cs[1:, 1:] = np.cumsum(np.cumsum(a, 0, dtype=np.float64), 1)

        def axis(n, size, tiles):
            e = np.arange(n + 1) * tiles * size / n
            return e
        ex, ey = axis(W, w, nx), axis(H, h, ny)

        def integral(y, x):     # of the endless tiling
            qy, ry = np.divmod(y, h); qx, rx = np.divmod(x, w)
            iy, ix = np.minimum(ry.astype(int), h - 1), np.minimum(rx.astype(int), w - 1)
            fy, fx = ry - iy, rx - ix

            def at(yy, xx):
                return cs[np.ix_(yy, xx)]
            I = (at(iy, ix) * np.outer(1 - fy, 1 - fx) + at(iy + 1, ix) * np.outer(fy, 1 - fx)
                 + at(iy, ix + 1) * np.outer(1 - fy, fx) + at(iy + 1, ix + 1) * np.outer(fy, fx))
            edge_y = cs[iy, w] * (1 - fy) + cs[iy + 1, w] * fy
            edge_x = cs[h, ix] * (1 - fx) + cs[h, ix + 1] * fx
            return I + np.outer(edge_y, qx) + np.outer(qy, edge_x) + np.outer(qy, qx) * cs[h, w]
        I = integral(ey, ex)
        s_ = I[1:, 1:] - I[:-1, 1:] - I[1:, :-1] + I[:-1, :-1]
        return s_ / np.outer(np.diff(ey), np.diff(ex))
    g = tiled(12.0, 8.0) + tiled(12.0 / 1.359, 8.0 / 1.359)
    g = g - g.mean() + 0.5
    im = bpy.data.images.new('TBRB grain', W, H, float_buffer=True, is_data=True)
    out = np.ones((H, W, 4), dtype=np.float32); out[..., :3] = g[..., None]
    im.pixels.foreach_set(out.ravel()); im.update(); im.pack(); im.use_fake_user = True
    return im


def _pp_strip_image(ti, tex, name):
    """a gradient map texture, kept as display values"""
    im = bpy.data.images.get('TBRB ' + name)
    if im is None and ti is not None and name in tex:
        im = ti.build_image('TBRB ' + name, ti.parse_tex(tex[name], name), 'diffuse')
        im.name = 'TBRB ' + name; im.colorspace_settings.name = 'Non-Color'
        im.pack(); im.use_fake_user = True
    return im


def _pp_vignette_image():
    """0 in the middle, 1 in the corners"""
    import numpy as np
    im = bpy.data.images.get('TBRB vignette')
    if im is None:
        W, H = 320, 180
        x = (np.arange(W) + 0.5) / W * 2 - 1; y = (np.arange(H) + 0.5) / H * 2 - 1
        r = (x[None, :] ** 2 + y[:, None] ** 2) / 2.0
        out = np.ones((H, W, 4), dtype=np.float32); out[..., :3] = r[..., None]
        im = bpy.data.images.new('TBRB vignette', W, H, float_buffer=True, is_data=True)
        im.pixels.foreach_set(out.ravel()); im.update(); im.pack(); im.use_fake_user = True
    return im


def _pp_tree(scene, ti, tex, fx):
    """the compositor group: echo -> bloom -> grain -> posterize -> the game's colour matrix -> vignette, all on
    display values like the game's"""
    old = bpy.data.node_groups.get(POST_TREE)
    if old is not None and old.get('tbrb_post'):
        nt = old
        if nt.animation_data:
            nt.animation_data_clear()
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        nt.interface.clear()
    else:
        nt = bpy.data.node_groups.new(POST_TREE, 'CompositorNodeTree'); nt['tbrb_post'] = 1
    nt.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    ln = nt.links
    X = [0]

    def new(t, name=None, y=0, **k):
        n = nt.nodes.new(t); X[0] += 60; n.location = (X[0], y)
        if name:
            n.name = n.label = name
        for a, v in k.items():
            setattr(n, a, v)
        return n

    def put(sock, v):
        if hasattr(v, 'is_output'):
            ln.new(v, sock)
        elif v is not None:
            sock.default_value = v

    def vm(op, a, b=None, name=None, c=None):
        n = new('ShaderNodeVectorMath', name, operation=op)
        put(n.inputs[0], a)
        if op == 'SCALE':
            put(n.inputs[3], b)
        else:
            put(n.inputs[1], b)
        if c is not None:
            put(n.inputs[2], c)
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH') else n.outputs['Vector']

    def mt(op, a, b=None, name=None, clamp=False):
        if op == 'MULTIPLY_ADD_':
            return mt('ADD', mt('MULTIPLY', a, b[0]), b[1])
        n = new('ShaderNodeMath', name, operation=op, use_clamp=clamp)
        put(n.inputs[0], a); put(n.inputs[1], b)
        return n.outputs[0]

    def lerp(a, b, t):                          # a + (b - a) * t on vectors
        return vm('ADD', a, vm('SCALE', vm('SUBTRACT', b, a), t))

    def full(image, name, drive=False):
        n = new('CompositorNodeImage', name); n.image = image
        s_ = new('CompositorNodeScale'); ln.new(n.outputs['Image'], s_.inputs['Image'])
        s_.inputs['Type'].default_value = 'Render Size'; s_.inputs['Frame Type'].default_value = 'Stretch'
        o = s_.outputs[0]
        if drive:                               # another piece of it every frame (moved last, so it wraps around)
            t = new('CompositorNodeTranslate'); ln.new(o, t.inputs['Image'])
            for ax, k, size in (('X', 397, image.size[0]), ('Y', 271, image.size[1])):
                t.inputs['Extension ' + ax].default_value = 'Repeat'
                dr = t.inputs[ax].driver_add('default_value').driver
                dr.type = 'SCRIPTED'; dr.expression = '(frame * %d) %% %d' % (k, size)
            t.inputs['Interpolation'].default_value = 'Nearest'
            o = t.outputs[0]
        return o

    def dial(name, v):
        n = new('ShaderNodeValue', name, y=400); n.outputs[0].default_value = v
        return n.outputs[0]
    LUMA = (0.299, 0.587, 0.114)
    amount = dial('EFFECTS amount', 1.0); g_amt = dial('GRAIN amount', 0.5); b_amt = dial('BLOOM amount', 1.0)
    p_amt = dial('PS3 POSTERIZE', 0.0)     # 1 = the PS3's look
    rl = new('CompositorNodeRLayers'); rl.scene = scene
    cv = new('CompositorNodeConvertColorSpace')
    cv.from_color_space = 'Linear Rec.709'; cv.to_color_space = 'sRGB'
    ln.new(rl.outputs['Image'], cv.inputs[0])
    raw = vm('MINIMUM', vm('MAXIMUM', cv.outputs[0], (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0))
    c = raw
    if any(d['echo'] for d in fx):
        # video feedback ("hall of time"): the game draws the band over its own last frame, enlarged and tinted a little,
        # again and again, so a row of ever larger copies runs out from the middle behind them. A compositor has no last
        # frame, so all copies are made from this one: the band cut out by depth, from the farthest copy to the nearest
        dep = rl.outputs.get('Depth') or rl.outputs.get('Z')
        on = mt('MULTIPLY', 1.0, 0.0, 'tbrb echo'); step = mt('MULTIPLY', 1.0, 1.0, 'tbrb echo step')
        mix = mt('MULTIPLY', 1.0, 0.0, 'tbrb echo mix'); age = mt('MULTIPLY', 1.0, 90.0, 'tbrb echo age')
        tint = vm('ADD', (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'tbrb echo colour')
        front = mt('LESS_THAN', dep, 2000.0, 'tbrb echo depth')
        try:                                        # depth has hard edges
            aa = new('CompositorNodeAntiAliasing'); ln.new(front, aa.inputs[0]); front = vm('DOT_PRODUCT', aa.outputs[0], (1.0, 0.0, 0.0))
        except RuntimeError:
            pass
        cut = front                                 # the copies' edge a pixel further in: no rim of the white behind him
        try:
            er = new('CompositorNodeDilateErode'); ln.new(front, er.inputs['Mask' if 'Mask' in er.inputs else 0])
            er.inputs['Size'].default_value = -1; cut = er.outputs[0]
        except (RuntimeError, KeyError):
            pass
        keep = mt('SUBTRACT', 1.0, mix)
        # what is behind the last copy: the white backdrop, longer and longer under the tint
        e = lerp(vm('MAXIMUM', vm('SCALE', raw, 0.0), (0.93, 0.93, 0.93)), tint, mt('SUBTRACT', 1.0, mt('POWER', keep, age)))
        for k in range(ECHO_COPIES, 0, -1):
            size = mt('POWER', step, float(k)); pair = []
            for pic in (raw, cut):
                z = new('CompositorNodeScale'); put(z.inputs['Image'], pic); z.inputs['Type'].default_value = 'Relative'
                ln.new(size, z.inputs['X']); ln.new(size, z.inputs['Y']); pair.append(z.outputs[0])
            there = mt('GREATER_THAN', age, k - 0.5)                # the row grows by one copy a frame
            copy = lerp(vm('ADD', vm('SCALE', raw, 0.0), pair[0]), tint, mt('SUBTRACT', 1.0, mt('POWER', keep, float(k))))
            shape = vm('DOT_PRODUCT', vm('ADD', vm('SCALE', raw, 0.0), pair[1]), (1.0, 0.0, 0.0))
            e = lerp(e, copy, mt('MULTIPLY', shape, there))
        c = lerp(raw, lerp(e, raw, cut), on)
    # kaleidoscope: slices of the picture around the middle, every other one mirrored (2 = one mirror line)
    if any(d['kaleido'][0] >= 1.0 for d in fx):
        def xyz(v):
            n = new('ShaderNodeSeparateXYZ'); ln.new(v, n.inputs[0]); return n.outputs
        co_ = new('CompositorNodeImageCoordinates'); put(co_.inputs[0], c)
        inf = new('CompositorNodeImageInfo'); put(inf.inputs[0], c)
        px, dim = xyz(co_.outputs['Pixel']), xyz(inf.outputs['Dimensions'])
        asp = mt('DIVIDE', dim[0], dim[1])
        u = mt('MULTIPLY', mt('SUBTRACT', mt('DIVIDE', mt('ADD', px[0], 0.5), dim[0]), 0.5), asp)
        v_ = mt('SUBTRACT', mt('DIVIDE', mt('ADD', px[1], 0.5), dim[1]), 0.5)
        turn = mt('RADIANS', mt('MULTIPLY', 1.0, 0.0, 'tbrb kaleido angle'))
        part = mt('DIVIDE', 2.0 * math.pi, mt('MULTIPLY', 1.0, 2.0, 'tbrb kaleido slices'))
        far = mt('ADD', mt('MULTIPLY', mt('SQRT', mt('ADD', mt('MULTIPLY', u, u), mt('MULTIPLY', v_, v_))),
                           mt('MULTIPLY', 2.0, 0.5, 'tbrb kaleido size')), mt('MULTIPLY', 1.0, 0.0, 'tbrb kaleido radius'))
        ang = mt('ADD', mt('PINGPONG', mt('SUBTRACT', mt('ARCTAN2', u, v_), turn), part), turn)
        cu = mt('ADD', mt('DIVIDE', mt('MULTIPLY', far, mt('SINE', ang)), asp), 0.5)
        cv_ = mt('ADD', mt('MULTIPLY', far, mt('COSINE', ang)), 0.5)
        at = new('ShaderNodeCombineXYZ'); at.inputs[2].default_value = 1.0      # Map UV reads the third number as alpha
        for i_, w_ in enumerate((cu, cv_)):              # (kept off the picture's very edge, which reads as nothing)
            ln.new(mt('MINIMUM', mt('MAXIMUM', mt('PINGPONG', w_, 1.0), 0.002), 0.998), at.inputs[i_])
        mp = new('CompositorNodeMapUV'); put(mp.inputs['Image'], c); ln.new(at.outputs[0], mp.inputs['UV'])
        c = lerp(c, mp.outputs[0], mt('MULTIPLY', 1.0, 0.0, 'tbrb kaleido'))
    # bloom: the bright parts, blurred and added
    lum = vm('DOT_PRODUCT', c, LUMA)
    hot = vm('SCALE', c, mt('POWER', mt('MAXIMUM', lum, 0.0001), 4.0, 'tbrb bloom curve'))
    bl = new('CompositorNodeBlur'); ln.new(hot, bl.inputs['Image']); bl.inputs['Extend Bounds'].default_value = False
    for ax in (0, 1):
        dr = bl.inputs['Size'].driver_add('default_value', ax).driver; dr.type = 'SCRIPTED'
        for nm, path in (('h', 'render.resolution_y'), ('p', 'render.resolution_percentage')):
            va = dr.variables.new(); va.name = nm; va.targets[0].id_type = 'SCENE'; va.targets[0].id = scene
            va.targets[0].data_path = path
        dr.expression = 'h * p / 100 * 0.045'
    c = vm('ADD', c, vm('SCALE', vm('MULTIPLY', bl.outputs[0], (0.0, 0.0, 0.0), 'tbrb bloom colour'), b_amt))
    c = vm('MINIMUM', c, (1.0, 1.0, 1.0))
    # grain
    gr = full(_pp_grain_image(ti, tex), 'grain picture', True)
    c = vm('ADD', c, vm('SCALE', vm('SUBTRACT', gr, (0.5, 0.5, 0.5)), mt('MULTIPLY', g_amt, 0.0, 'tbrb grain')))
    # posterize: only where the picture is no brighter than the limit
    lum = vm('DOT_PRODUCT', c, LUMA)
    st = mt('MULTIPLY', 1.0, 1.0, 'tbrb posterize steps'); bk = mt('DIVIDE', 1.0, 1.0, 'tbrb posterize back')
    q = vm('SCALE', vm('FLOOR', vm('ADD', vm('SCALE', c, st), (0.5, 0.5, 0.5))), bk)
    n = nt.nodes.new('ShaderNodeMath'); n.name = n.label = 'tbrb posterize below'; n.operation = 'GREATER_THAN'
    n.inputs[0].default_value = -1.0; ln.new(lum, n.inputs[1])
    c = lerp(c, q, mt('MULTIPLY', n.outputs[0], mt('MAXIMUM', p_amt, 1.0, 'tbrb posterize fine')))
    # gradient maps: the picture's brightness looked up in a strip of colours. Before the colour matrix: Come Together's
    # "gradient_hueshift" only turns the hue, which would do nothing the other way round
    for k, (nm, row) in enumerate(sorted({(d['gradient_map'], round(d['gradient'][1], 3)) for d in fx if d['gradient_map'] and d['gradient'][0]})):
        im = _pp_strip_image(ti, tex, nm)
        if im is None:
            continue
        at = new('ShaderNodeCombineXYZ'); hw = 0.5 / im.size[0]; at.inputs[2].default_value = 1.0
        lu = mt('MINIMUM', mt('MAXIMUM', vm('DOT_PRODUCT', c, LUMA), 0.0), 1.0)
        ln.new(mt('MULTIPLY_ADD_', lu, (1.0 - 4 * hw, 2 * hw)), at.inputs[0])
        at.inputs[1].default_value = min(1.0 - 0.5 / im.size[1], max(0.5 / im.size[1], 1.0 - row))
        gi = new('CompositorNodeImage'); gi.image = im
        mp = new('CompositorNodeMapUV'); ln.new(gi.outputs['Image'], mp.inputs['Image']); ln.new(at.outputs[0], mp.inputs['UV'])
        c = lerp(c, mp.outputs[0], mt('MULTIPLY', 1.0, 0.0, 'tbrb gradient ' + nm))
    # the game's colour matrix
    rgb = []
    for nm, i in (('red', (1.0, 0.0, 0.0)), ('green', (0.0, 1.0, 0.0)), ('blue', (0.0, 0.0, 1.0))):
        rgb.append(vm('DOT_PRODUCT', c, i, 'tbrb matrix ' + nm))
    cb = new('ShaderNodeCombineXYZ')
    for i, v in enumerate(rgb):
        ln.new(v, cb.inputs[i])
    c = vm('ADD', cb.outputs[0], (0.0, 0.0, 0.0), 'tbrb offset')
    c = vm('MINIMUM', vm('MAXIMUM', c, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0))
    # vignette
    vg = vm('DOT_PRODUCT', full(_pp_vignette_image(), 'vignette picture'), (1.0, 0.0, 0.0))
    vc = nt.nodes.new('ShaderNodeVectorMath'); vc.name = vc.label = 'tbrb vignette colour'; vc.operation = 'ADD'
    vc.inputs[1].default_value = (0.0, 0.0, 0.0)
    c = lerp(c, vc.outputs[0], mt('MULTIPLY', vg, 0.0, 'tbrb vignette', True))
    c = lerp(raw, c, amount)
    sp = new('ShaderNodeSeparateXYZ'); ln.new(c, sp.inputs[0])
    co = new('CompositorNodeCombineColor')
    for i in range(3):
        ln.new(sp.outputs[i], co.inputs[i])
    back = new('CompositorNodeConvertColorSpace')
    back.from_color_space = 'sRGB'; back.to_color_space = 'Linear Rec.709'
    ln.new(co.outputs[0], back.inputs[0])
    go = new('NodeGroupOutput'); ln.new(back.outputs[0], go.inputs[0])
    return nt


def _pp_band_depth(scene, frames):
    """how far from the camera the band ends and the backdrop begins"""
    masks = [o for o in scene.objects if o.get('tbrb_mask') is not None]
    if not masks:
        return 2000.0
    was, best = scene.frame_current, None
    cams = sorted((m for m in scene.timeline_markers if m.camera), key=lambda m: m.frame)
    for f in frames:
        cam = ([m.camera for m in cams if m.frame <= f] or [scene.camera])[-1]
        if cam is None:
            continue
        scene.frame_set(f)
        inv = cam.matrix_world.inverted()
        for o in masks:
            z = -(inv @ o.matrix_world.translation).z
            if z > 1.0:
                best = z if best is None else min(best, z)
    scene.frame_set(was)
    return best * 0.85 if best else 2000.0


def import_post_effects(context, root, song_dir, song, log, keys=None, start=1):
    """the song's picture effects (film looks, colour grades, flashes) in the compositor, keyed like the game.
    keys: [(frame, effect)] if they come from somewhere else than a Beatles song"""
    scene = context.scene
    if not hasattr(scene, 'compositing_node_group'):
        log("post effects: this needs Blender 5 or newer"); return 0
    cur = scene.compositing_node_group
    if cur is not None and not cur.get('tbrb_post'):
        log("post effects: the scene already has its own compositor, left alone"); return 0
    sm = song_file(song_dir, song, song + '.milo_xbox')
    if keys is None:
        keys = song_post_keys(milo_unpack(open(sm, 'rb').read())) if os.path.exists(sm) else []
    fx, tex = post_effects(root)
    keys = sorted(((start + int(round(f)), i, n) for i, (f, n) in enumerate(keys) if n in fx))
    if not keys:
        log("post effects: %s has none" % song); return 0
    for vl in scene.view_layers:
        vl.use_pass_z = True            # the video feedback cuts the band out by depth
    nt = _pp_tree(scene, milo_tool('texture_importer'), tex, [fx[n] for n in {n for _, _, n in keys}])
    scene.compositing_node_group = nt
    scene.render.use_compositing = True
    strips = sorted({fx[n]['gradient_map'] for _, _, n in keys if fx[n]['gradient_map']})
    rows = {}
    for k, (f, _, n) in enumerate(keys):
        v = _pp_values(fx[n], strips)
        cut = k + 1 < len(keys) and keys[k + 1][0] == f         # replaced on this very frame
        first = k > 0 and keys[k - 1][0] == f
        for key, x in v.items():
            r = rows.setdefault(key, [])
            if cut and not first:
                if r and r[-1][0] < f - 1:
                    a = r[-1]; t = (f - 1 - a[0]) / (f - a[0])  # where the blend has got to one frame before the cut
                    r.append([f - 1, a[1] + (x - a[1]) * t, 'CONSTANT'])
                elif r:
                    r[-1][2] = 'CONSTANT'
            elif not cut:
                r.append([f, x, 'LINEAR'])
    # how many frames each stretch of video feedback has been running
    age, going = [], False
    for k, (f, _, n) in enumerate(keys):
        if k + 1 < len(keys) and keys[k + 1][0] == f:
            continue                                            # replaced on this very frame
        if fx[n]['echo'] and not going:
            if age and age[-1][0] >= f:
                age.pop()
            age += [[f, 0.0, 'LINEAR'], [f + 90, 90.0, 'CONSTANT']]
        going = bool(fx[n]['echo'])
    if age:
        clean = []
        for q in age:                                           # a stretch shorter than 90 frames ends where the next begins
            while clean and clean[-1][0] >= q[0]:
                clean.pop()
            clean.append(q)
        rows['tbrb echo age', 1, None] = clean
        nt.nodes['tbrb echo depth'].inputs[1].default_value = _pp_band_depth(scene, [q[0] for q in age if q[1] == 0.0])
    act = bpy.data.actions.new('TBRB post effects'); nt.animation_data_create().action = act
    twins = {}
    for (node, sock, ix), pts in rows.items():
        keep = [p for i, p in enumerate(pts) if i in (0, len(pts) - 1) or not (pts[i - 1][1] == p[1] == pts[i + 1][1])]
        for nm in twins.get(node, (node,)):
            if nm not in nt.nodes:
                continue                                        # a part this song doesn't use
            s_ = nt.nodes[nm].inputs[sock]
            if ix is None:
                s_.default_value = keep[0][1]
            else:
                s_.default_value[ix] = keep[0][1]
            if len({p[1] for p in keep}) > 1:
                fc = new_fcurve(act, nt, 'nodes["%s"].inputs[%d].default_value' % (nm, sock), ix or 0, 'Effects')
                _fc_write(fc, keep)
    for mk in [m for m in scene.timeline_markers if m.name.startswith('look ')]:
        scene.timeline_markers.remove(mk)
    for w in getattr(context.window_manager, 'windows', []) if context.window_manager else []:
        for ar in w.screen.areas:
            if ar.type == 'VIEW_3D':
                ar.spaces.active.shading.use_compositor = 'CAMERA'
    used = sorted({n for _, _, n in keys})
    lack = sorted({w for n in used for w, k in (('light trails', fx[n]['trail'][1]), ('smear', fx[n]['smear']),
                                                ('screen ripple', fx[n]['refract_map']), ('colour fringes', fx[n]['chroma'])) if k})
    log("post effects: %d keys, %d looks: %s%s" % (len(keys), len(used), ', '.join(n[:-3] for n in used),
                                                   ' (not done yet: %s)' % ', '.join(lack) if lack else ''))
    return len(keys)


class OBJECT_OT_tbrb_post(bpy.types.Operator):
    """The song's film looks, colour grades and flashes, in the compositor"""
    bl_idname = "object.tbrb_post"
    bl_label = "TBRB Post Effects"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get('tbrb_cam_song'))

    def execute(self, context):
        f = context.scene['tbrb_cam_song']; lines = []
        n = import_post_effects(context, find_root(f), os.path.dirname(f), os.path.splitext(os.path.basename(f))[0],
                                lambda s: (lines.append(s), print("[TBRB look]", s)))
        self.report({'INFO'} if n else {'WARNING'}, lines[-1] if lines else 'Nothing to do')
        return {'FINISHED'}


@with_see_through
class OBJECT_OT_tbrb_dress(bpy.types.Operator):
    """Shade the sets like the game, add grass and leaves, and light the band"""
    bl_idname = "object.tbrb_dress"
    bl_label = "TBRB Lighting, Materials and Billboards"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get('tbrb_cam_song'))

    def execute(self, context):
        f = context.scene['tbrb_cam_song']; lines = []
        dress_sets(context, find_root(f), os.path.dirname(f), os.path.splitext(os.path.basename(f))[0],
                   lambda s: (lines.append(s), print("[TBRB look]", s)))
        self.report({'INFO'}, lines[-1] if lines else 'Nothing to do')
        return {'FINISHED'}


class IMPORT_OT_tbrb_camera_shots(bpy.types.Operator, ImportHelper):
    """Add the game's camera shots to a band built with 'TBRB Band for a Song': pick the same song's .mid"""
    bl_idname = "import_anim.tbrb_camera_shots"
    bl_label = "Import TBRB Camera Shots"
    bl_options = {'REGISTER', 'UNDO'}
    filename_ext = ".mid"
    filter_glob: StringProperty(default="*.mid", options={'HIDDEN'})
    seed: IntProperty(name="Shuffle", default=1, min=0,
                      description="The game picks a different shot of the same kind every time: another number, another pick")

    def execute(self, context):
        root = find_root(self.filepath)
        if not root:
            self.report({'ERROR'}, "Can't find the game's 'char' folder above " + self.filepath)
            return {'CANCELLED'}
        lines = []

        def log(s):
            lines.append(s); print("[TBRB cameras]", s)
        n = import_camera_shots(context, root, os.path.dirname(os.path.abspath(self.filepath)),
                                os.path.splitext(os.path.basename(self.filepath))[0], self.seed, log)
        self.report({'INFO'} if n else {'ERROR'}, lines[-1] if lines else "No shots")
        return {'FINISHED'} if n else {'CANCELLED'}


class OBJECT_OT_tbrb_camera_shuffle(bpy.types.Operator):
    """Pick other shots of the same kinds for every cut, like playing the song again in the game"""
    bl_idname = "object.tbrb_camera_shuffle"
    bl_label = "Reshuffle TBRB Camera Shots"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get('tbrb_cam_song'))

    def execute(self, context):
        s = context.scene
        return bpy.ops.import_anim.tbrb_camera_shots(filepath=s['tbrb_cam_song'], seed=int(s.get('tbrb_cam_seed', 1)) + 1)


class IMPORT_OT_tbrb_clips(bpy.types.Operator, ImportHelper):
    """Import the game's character clips (CharClipSamples) as Actions onto the selected game rig"""
    bl_idname = "import_anim.tbrb_clips"
    bl_label = "Import TBRB Clips"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".milo_xbox"
    filter_glob: StringProperty(default="*.milo_xbox;*.milo_ps3;*.milo_wii;*", options={'HIDDEN'})

    clip_filter: StringProperty(
        name="Clips", default="*",
        description="Which clips to import: names or wildcards, comma separated (e.g. walk_walrus, *_bow*)")
    by_group: StringProperty(
        name="Or group", default="",
        description="Import the clips of these CharClipGroups instead (comma separated, wildcards ok)")
    root_motion: BoolProperty(
        name="Root motion", default=True,
        description="Keep the pelvis travelling across the floor (off: it stays over its rest spot)")
    fps: FloatProperty(name="FPS", default=30.0, min=1.0, max=120.0,
                       description="Samples per second taken from each clip (the game plays them at 30)")
    start_frame: IntProperty(name="Start frame", default=1)
    assign: BoolProperty(name="Put the first clip on the rig", default=True)
    nla: BoolProperty(name="Also add NLA strips", default=False,
                      description="One strip per clip on the rig, one after another")

    def execute(self, context):
        arm = context.active_object
        if not arm or arm.type != 'ARMATURE':
            self.report({'ERROR'}, "Select the game rig (an Armature) first")
            return {'CANCELLED'}
        data = open(self.filepath, 'rb').read()
        try:
            body = milo_unpack(data)
            ents, chunks = milo_entries(body)
        except Exception:
            # a single exported CharClipSamples file (scene_tool milo2dir output)
            ents, chunks = [('CharClipSamples', bpy.path.display_name_from_filepath(self.filepath))], [data]

        groups = {}
        clips = {}
        for (ty, name), ch in zip(ents, chunks):
            if ty == 'CharClipGroup':
                try:
                    groups[name] = group_clips(ch)
                except Exception:
                    pass
            elif ty == 'CharClipSamples':
                clips[name] = ch

        wanted = []
        if self.by_group.strip():
            pats = [p.strip() for p in self.by_group.split(',') if p.strip()]
            for g, members in groups.items():
                if any(fnmatch.fnmatch(g, p) for p in pats):
                    wanted += [m for m in members if m in clips and m not in wanted]
        else:
            pats = [p.strip() for p in self.clip_filter.split(',') if p.strip()] or ['*']
            wanted = [n for n in clips if any(fnmatch.fnmatch(n, p) for p in pats)]
        if not wanted:
            self.report({'WARNING'}, "No clips matched (%d clips, %d groups in the file)" % (len(clips), len(groups)))
            return {'CANCELLED'}

        if arm.animation_data is None:
            arm.animation_data_create()
        for pb in arm.pose.bones:
            pb.rotation_mode = 'QUATERNION'

        made = []
        fail = []
        prev_action = arm.animation_data.action
        scale = (context.scene.render.fps / context.scene.render.fps_base) / self.fps
        for name in wanted:
            try:
                secs, frames = sample_clip(clips[name], self.fps)
                act = build_action(arm, name, frames, self.root_motion, self.start_frame, scale)
                act["tbrb_seconds"] = secs
                made.append(act)
            except Exception as e:
                fail.append("%s (%s)" % (name, e))

        arm.animation_data.action = prev_action
        if made and self.assign:
            arm.animation_data.action = made[0]
            context.scene.frame_start = self.start_frame
            end = action_end(made[0], self.start_frame + 1)
            context.scene.frame_end = max(self.start_frame + 1, end)
            if hasattr(arm.animation_data, "action_slot") and made[0].slots:
                arm.animation_data.action_slot = made[0].slots[0]
        if made and self.nla:
            track = arm.animation_data.nla_tracks.new()
            track.name = bpy.path.display_name_from_filepath(self.filepath)
            f = self.start_frame
            for act in made:
                strip = track.strips.new(act.name, int(f), act)
                f = strip.frame_end + 1

        msg = "Imported %d clip(s) onto %s" % (len(made), arm.name)
        if fail:
            msg += "; %d failed (see console)" % len(fail)
            print("[TBRB clips] failed:", *fail, sep="\n  ")
        if groups:
            print("[TBRB clips] groups in %s:" % self.filepath)
            for g in sorted(groups):
                print("  %s: %s" % (g, ", ".join(groups[g])))
        self.report({'INFO'}, msg)
        return {'FINISHED'}

    def draw(self, context):
        lay = self.layout
        lay.prop(self, "clip_filter")
        lay.prop(self, "by_group")
        lay.prop(self, "root_motion")
        lay.prop(self, "fps")
        lay.prop(self, "start_frame")
        lay.prop(self, "assign")
        lay.prop(self, "nla")


# ---------------------------------------------------------------- bake for export

def _bake_rest_rel(bone):
    return bone.parent.matrix_local.inverted() @ bone.matrix_local if bone.parent else bone.matrix_local


def bake_rigs_for_export(context, rigs, ref, frame_start, frame_end, root_mode, log):
    """bake every rig's final pose (IK, constraints, drivers, object staging all resolved) into plain keys on a clean
    copy of it: deforming bones only, no constraints, one key per frame. Object movement goes into the root bones
    relative to `ref`'s home spot (root_mode KEEP), or is dropped (IN_PLACE: the copies stand where `ref` stands)."""
    scene = context.scene
    home = ref.get('tbrb_home')
    if home:
        M0 = Matrix.Translation((home[0], home[1], home[2])) @ Matrix.Rotation(home[3], 4, 'Z')
    else:
        scene.frame_set(frame_start)
        M0 = ref.matrix_world.copy()
    M0i = M0.inverted()
    nf = frame_end - frame_start + 1
    data = {}
    for rig in rigs:
        keep = []
        for b in rig.data.bones:
            if b.use_deform or any(c.use_deform for c in b.children_recursive) or \
                    ('stick' in b.name and '_ik' not in b.name) or b.parent is None and '_ik' not in b.name:
                keep.append(b.name)
        data[rig] = {'bones': keep, 'vals': {n: [] for n in keep}}
    wm = context.window_manager
    wm.progress_begin(0, nf)
    # meshes off while sampling: only the bones are needed (much faster)
    muted = []
    for o in scene.objects:
        if o.type == 'MESH':
            for m in o.modifiers:
                if m.show_viewport:
                    m.show_viewport = False; muted.append(m)
    rel_ref_home = {}
    for rig in rigs:
        # where the copy stands: in place, it keeps its offset from ref at the first frame (a kit / guitar next to him)
        scene.frame_set(frame_start)
        rel_ref_home[rig] = rig.matrix_world.copy() if rig is not ref else M0.copy()
    for i in range(nf):
        f = frame_start + i
        scene.frame_set(f)
        if i % 200 == 0:
            wm.progress_update(i)
        refrel = M0i @ ref.matrix_world          # how far ref has moved from home this frame
        for rig in rigs:
            d = data[rig]
            W = rig.matrix_world
            for n in d['bones']:
                pb = rig.pose.bones[n]; b = pb.bone
                if b.parent is None:
                    if root_mode == 'KEEP':
                        # the copy stands still at its home: object motion goes into the root
                        A = rel_ref_home[rig].inverted() @ W @ pb.matrix
                    else:
                        # in place: ref's own travel is taken out, everything else stays relative to him
                        A = rel_ref_home[rig].inverted() @ M0 @ refrel.inverted() @ M0i @ W @ pb.matrix
                    basis = b.matrix_local.inverted() @ A
                else:
                    basis = _bake_rest_rel(b).inverted() @ rig.pose.bones[b.parent.name].matrix.inverted() @ pb.matrix
                loc, rot, sca = basis.decompose()
                d['vals'][n].append((loc, rot, sca))
    wm.progress_end()
    for m in muted:
        m.show_viewport = True
    made = []
    for rig in rigs:
        d = data[rig]
        new = rig.copy(); new.data = rig.data.copy()
        new.name = rig.name + '_baked'; new.data.name = rig.data.name + '_baked'
        for k in list(new.keys()):
            if k.startswith('tbrb_') or k in ('guitar_play', 'mocap_free', 'ik_fret', 'ik_pegs', 'ik_feet'):
                try:
                    del new[k]
                except Exception:
                    pass
        coll = rig.users_collection[0] if rig.users_collection else scene.collection
        coll.objects.link(new)
        new.parent = None
        new.animation_data_clear()
        new.matrix_world = rel_ref_home[rig]
        for pb in new.pose.bones:
            for c in list(pb.constraints):
                pb.constraints.remove(c)
            pb.rotation_mode = 'QUATERNION'
        for c in list(new.constraints):
            new.constraints.remove(c)
        # drop the helper bones (IK tips, toe helpers...) that don't deform
        view = context.view_layer
        prev = view.objects.active
        for o in context.selected_objects:
            o.select_set(False)
        new.select_set(True); view.objects.active = new
        bpy.ops.object.mode_set(mode='EDIT')
        try:
            eb = new.data.edit_bones
            for e in list(eb):
                if e.name not in d['bones']:
                    eb.remove(e)
        finally:
            bpy.ops.object.mode_set(mode='OBJECT')
        act = bpy.data.actions.new(rig.name + '_baked'); act.use_fake_user = True
        new.animation_data_create(); new.animation_data.action = act
        if hasattr(new.animation_data, 'action_slot') and act.slots:
            new.animation_data.action_slot = act.slots[0]
        frames = [frame_start + i for i in range(nf)]
        for n, vals in d['vals'].items():
            # keep quaternions on one side
            q = [v[1] for v in vals]
            for i in range(1, len(q)):
                if q[i].dot(q[i - 1]) < 0:
                    q[i] = -q[i]
            chans = (('location', 3, [v[0] for v in vals]), ('rotation_quaternion', 4, q),
                     ('scale', 3, [v[2] for v in vals]))
            for path, size, series in chans:
                for c in range(size):
                    fc = new_fcurve(act, new, 'pose.bones["%s"].%s' % (n, path), c, n)
                    fc.keyframe_points.clear()
                    fc.keyframe_points.add(nf)
                    fc.keyframe_points.foreach_set('co', [x for f_, v in zip(frames, series) for x in (f_, v[c])])
                    fc.keyframe_points.foreach_set('interpolation', [1] * nf)    # LINEAR
                    fc.update()
        # the meshes: give the copy the rig's skinned meshes so it can be exported as a model too
        for ch in rig.children:
            if ch.type == 'MESH' and any(m.type == 'ARMATURE' and m.object is rig for m in ch.modifiers):
                mc = ch.copy()
                mc.name = ch.name.replace('.mesh', '') + '_baked'
                coll.objects.link(mc)
                mc.parent = new
                mc.matrix_parent_inverse = new.matrix_world.inverted() @ rig.matrix_world @ ch.matrix_parent_inverse
                mc.animation_data_clear()
                for m in mc.modifiers:
                    if m.type == 'ARMATURE' and m.object is rig:
                        m.object = new
                mc.hide_viewport = False; mc.hide_render = False
        new.hide_viewport = False; new.hide_render = False
        view.objects.active = prev
        made.append(new)
        log("  %s -> %s: %d bones, frames %d-%d" % (rig.name, new.name, len(d['bones']), frame_start, frame_end))
    return made


class OBJECT_OT_tbrb_bake_export(bpy.types.Operator):
    """Bake the selected TBRB rigs (the active one is the Beatle) to plain keys for export: IK, constraints, drivers
    and staging resolved, one key per frame on deforming bones, onto clean copies named <rig>_baked"""
    bl_idname = "object.tbrb_bake_export"
    bl_label = "Bake TBRB for Export"
    bl_options = {'REGISTER', 'UNDO'}

    root_mode: bpy.props.EnumProperty(
        name="Root motion",
        items=[('IN_PLACE', "In place", "He stays on his spot (staging / walks happen in place); instruments stay "
                                        "lined up with him"),
               ('KEEP', "Keep", "Staging and walk movement go into the root bones (relative to his home spot)")],
        default='IN_PLACE')
    use_scene_range: BoolProperty(name="Scene frame range", default=True)
    frame_start: bpy.props.IntProperty(name="Start", default=1)
    frame_end: bpy.props.IntProperty(name="End", default=250)

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == 'ARMATURE'

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        msgs = []

        def log(m):
            print("[TBRB bake] " + m); msgs.append(m)
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        ref = context.active_object
        rigs = [ref] + [o for o in context.selected_objects if o.type == 'ARMATURE' and o is not ref]
        sc = context.scene
        fs, fe = (sc.frame_start, sc.frame_end) if self.use_scene_range else (self.frame_start, self.frame_end)
        cur = sc.frame_current
        mods = [m for o in context.scene.objects if o.type == 'MESH' for m in o.modifiers if m.show_viewport]
        try:
            made = bake_rigs_for_export(context, rigs, ref, fs, fe, self.root_mode, log)
        finally:
            for m in mods:
                m.show_viewport = True
        sc.frame_set(cur)
        for o in context.selected_objects:
            o.select_set(False)
        for o in made:
            o.select_set(True)
        if made:
            context.view_layer.objects.active = made[0]
        self.report({'INFO'}, "Baked %d rig(s), frames %d-%d" % (len(made), fs, fe))
        return {'FINISHED'}


# ---------------------------------------------------------------- retarget to ValveBiped (GMod)

_I = (1.0, 0.0, 0.0, 0.0)
_X180 = (0.0, 1.0, 0.0, 0.0)
# ValveBiped bone -> (TBRB bone, rotation from the ValveBiped bone's axes to the TBRB bone's axes). Measured from both
# rigs (bones run down local X in both; rolls from each joint's bend plane / the knuckle line / shoulder line).
VB_MAP = {'Pelvis': ('pelvis', (0.5, -0.5, -0.5, -0.5)), 'Spine': ('spine1', _I), 'Spine1': ('spine2', _I),
          'Spine2': ('spine3', _I), 'Spine4': ('spine3', _I), 'Neck1': ('neck', _X180), 'Head1': ('head', _X180)}
for _s in 'LR':
    VB_MAP.update({_s + '_Clavicle': (_s + '-clavicle', (0.70711, 0.70711 if _s == 'L' else -0.70711, 0.0, 0.0)),
                   _s + '_UpperArm': (_s + '-upperArm', _I), _s + '_Forearm': (_s + '-foreArm', _I),
                   _s + '_Hand': (_s + '-hand', _X180), _s + '_Thigh': (_s + '-thigh', _X180),
                   _s + '_Calf': (_s + '-knee', _X180), _s + '_Foot': (_s + '-ankle', None),
                   _s + '_Toe0': (_s + '-toe', _X180)})
    for _i, _fn in enumerate(('thumb', 'index', 'middlefinger', 'ringfinger', 'pinky')):
        for _j, _suf in enumerate(('', '1', '2')):
            VB_MAP['%s_Finger%d%s' % (_s, _i, _suf)] = ('%s-%s0%d' % (_s, _fn, _j + 1),
                                                       _I if (_i == 0 and _j == 0) else _X180)
VB_PRE = 'ValveBiped.Bip01_'


def _two_bone(A, l1, l2, T, bend):
    """elbow / knee position for a chain from A of lengths l1, l2 reaching T, bending toward `bend`"""
    d = T - A
    dist = max(abs(l1 - l2) + 1e-3, min(l1 + l2 - 1e-3, d.length))
    u = d.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    b = bend - u * bend.dot(u)
    if b.length < 1e-6:
        b = u.orthogonal()
    return A + u * a + b.normalized() * h, A + u * dist


def _facing(lat):
    f = lat.cross(Vector((0, 0, 1)))
    f.z = 0.0
    return f.normalized() if f.length > 1e-6 else Vector((0, 1, 0))


def retarget_to_valvebiped(context, src, vb, frame_start, frame_end, lean=True, arm_ik=True, leg_ik=True, log=print,
                           face_ref=True):
    """Ringo (or any TBRB rig, ideally the _baked copy) onto a ValveBiped skeleton (an animation-only ValveBiped
    armature, e.g. an ActMod / m_anm .smd imported with Blender Source Tools): every ValveBiped bone takes the TBRB
    bone's world rotation (axis-corrected), keeps ValveBiped's own bone lengths, the pelvis sits where his does. Then:
    the spine is tilted so the hips-to-neck line leans like his (the torsos are built differently), and the arms /
    legs are solved (two-bone IK, his elbows / knees as the bend direction) so the wrists and ankles land exactly on
    his - the sticks hit the same drums and the feet stay on the pedals even though ValveBiped's limbs are longer."""
    scene = context.scene
    names = {b.name for b in src.data.bones}
    tb = lambda n: 'bone_%s.mesh' % n
    if any(b.head_local.length > 1e-3 for b in vb.data.bones):
        log("  note: %s has a real rest pose; this expects an animation-only ValveBiped rig (its pose is used)" % vb.name)
    cur = scene.frame_current
    # which way the reference animation faces (ActMod's face -Y in Blender) vs the TBRB rig (+Y): turn him to match
    turn = Matrix.Identity(4)
    if face_ref:
        try:
            pv = vb.pose.bones
            fr = _facing(pv[VB_PRE + 'L_Thigh'].head - pv[VB_PRE + 'R_Thigh'].head)
            fs_ = _facing(src.data.bones[tb('L-thigh')].head_local - src.data.bones[tb('R-thigh')].head_local)
            ang = math.atan2(fs_.x * fr.y - fs_.y * fr.x, fs_.dot(fr))
            q90 = round(ang / (math.pi / 2)) * (math.pi / 2)
            if abs(ang - q90) < math.radians(10):      # a reference's pose leans a little: snap to the quarter turn
                ang = q90
            if abs(ang) > math.radians(1):
                turn = Matrix.Rotation(ang, 4, 'Z')
                log("  turned %.0f deg to face like %s" % (math.degrees(ang), vb.name))
        except Exception:
            pass
    order = [b.name for b in vb.data.bones]
    parent = {b.name: (b.parent.name if b.parent else None) for b in vb.data.bones}
    # ValveBiped bone lengths: the local offsets of its pose (animation-only rigs keep them there)
    offs = {pb.name: pb.matrix_basis.translation.copy() for pb in vb.pose.bones}
    C = {}
    for k, (t, q) in VB_MAP.items():
        n = VB_PRE + k
        if n not in offs or tb(t) not in names:
            continue
        if q is None:     # foot: ValveBiped's foot aims at the toe, TBRB's ankle doesn't
            side = k[0]
            ab = src.data.bones[tb(t)]; toe = src.data.bones.get(tb(side + '-toe'))
            at = ab.matrix_local.to_3x3().inverted() @ (toe.head_local - ab.head_local) if toe else Vector((1, 0, 0))
            th = math.atan2(at.y, at.x)
            C[n] = (tb(t), Matrix.Rotation(th, 3, 'Z') @ Matrix.Rotation(math.pi, 3, 'X'))
        else:
            C[n] = (tb(t), Quaternion(q).to_matrix())
    new = vb.copy(); new.data = vb.data.copy()
    new.name = src.name.replace('_skeleton', '').replace('_baked', '') + '_valvebiped'
    new.data.name = new.name
    (src.users_collection[0] if src.users_collection else scene.collection).objects.link(new)
    new.animation_data_clear(); new.parent = None
    new.matrix_world = src.matrix_world.copy()
    for pb in new.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    nf = frame_end - frame_start + 1
    vals = {n: [] for n in order}
    spine_chain = [VB_PRE + n for n in ('Spine', 'Spine1', 'Spine2', 'Spine4')]
    P = lambda n: src.pose.bones[tb(n)]
    wm = context.window_manager
    wm.progress_begin(0, nf)
    muted = [m for o in scene.objects if o.type == 'MESH' for m in o.modifiers if m.show_viewport]
    for m in muted:
        m.show_viewport = False
    try:
        for i in range(nf):
            f = frame_start + i
            scene.frame_set(f)
            if i % 200 == 0:
                wm.progress_update(i)
            R = {}
            for n in order:
                if n in C:
                    R[n] = src.pose.bones[C[n][0]].matrix.to_3x3() @ C[n][1]
                else:
                    R[n] = R[parent[n]].copy() if parent[n] else Matrix.Identity(3)

            def place():
                W = {}
                for n in order:
                    par = parent[n]
                    if par is None:
                        pos = P('pelvis').head.copy()
                    else:
                        pos = W[par][0] + W[par][1] @ offs[n]
                    W[n] = (pos, R[n])
                return W
            W = place()
            if lean and VB_PRE + 'Neck1' in W and tb('neck') in names:
                want = P('neck').head - P('spine1').head
                have = W[VB_PRE + 'Neck1'][0] - W[VB_PRE + 'Spine'][0]
                Q = have.rotation_difference(want).to_matrix()
                for n in spine_chain:
                    if n in R:
                        R[n] = Q @ R[n]
                W = place()
            for side in 'LR':
                for (a, b, c), (ta, tb_, tc), on in ((('UpperArm', 'Forearm', 'Hand'), ('upperArm', 'foreArm', 'hand'), arm_ik),
                                                     (('Thigh', 'Calf', 'Foot'), ('thigh', 'knee', 'ankle'), leg_ik)):
                    if not on:
                        continue
                    na, nb, nc = (VB_PRE + side + '_' + x for x in (a, b, c))
                    if not all(x in W for x in (na, nb, nc)):
                        continue
                    A = W[na][0]
                    l1 = offs[nb].length; l2 = offs[nc].length
                    Ar = P(side + '-' + ta).head; Er = P(side + '-' + tb_).head; Tr = P(side + '-' + tc).head
                    mid = Ar + (Tr - Ar).normalized() * (Er - Ar).dot((Tr - Ar).normalized())
                    elbow, reach = _two_bone(A, l1, l2, Tr, Er - mid)
                    for n, tip in ((na, elbow), (nb, reach)):
                        base = W[n][0] if n == na else elbow
                        old = R[n].col[0]
                        R[n] = old.rotation_difference(tip - base).to_matrix() @ R[n]
                    W = place()
            for n in order:
                par = parent[n]
                M = Matrix.Translation(W[n][0]) @ W[n][1].to_4x4()
                L = (Matrix.Translation(W[par][0]) @ W[par][1].to_4x4()).inverted() @ M if par else turn @ M
                loc, rot, _ = L.decompose()
                vals[n].append((loc, rot))
    finally:
        for m in muted:
            m.show_viewport = True
        wm.progress_end()
        scene.frame_set(cur)
    src_act = src.animation_data.action.name if src.animation_data and src.animation_data.action else src.name
    act = bpy.data.actions.new(src_act.replace('_baked', '') + '_valvebiped'); act.use_fake_user = True
    new.animation_data_create(); new.animation_data.action = act
    if hasattr(new.animation_data, 'action_slot') and act.slots:
        new.animation_data.action_slot = act.slots[0]
    frames = [frame_start + i for i in range(nf)]
    for n, vs in vals.items():
        q = [v[1] for v in vs]
        for i in range(1, len(q)):
            if q[i].dot(q[i - 1]) < 0:
                q[i] = -q[i]
        for path, size, series in (('location', 3, [v[0] for v in vs]), ('rotation_quaternion', 4, q)):
            for c in range(size):
                fc = new_fcurve(act, new, 'pose.bones["%s"].%s' % (n, path), c, n)
                fc.keyframe_points.clear(); fc.keyframe_points.add(nf)
                fc.keyframe_points.foreach_set('co', [x for f_, v in zip(frames, series) for x in (f_, v[c])])
                fc.keyframe_points.foreach_set('interpolation', [1] * nf)
                fc.update()
    log("  %s -> %s (%d ValveBiped bones mapped, frames %d-%d%s%s%s)"
        % (src.name, new.name, len(C), frame_start, frame_end, ", spine lean matched" if lean else "",
           ", wrists on his" if arm_ik else "", ", ankles on his" if leg_ik else ""))
    return new


class OBJECT_OT_tbrb_retarget_vb(bpy.types.Operator):
    """Retarget the active TBRB rig (best: the _baked copy) onto the selected ValveBiped skeleton, for GMod / ActMod:
    makes <name>_valvebiped with one key per frame on every ValveBiped bone"""
    bl_idname = "object.tbrb_retarget_vb"
    bl_label = "Retarget TBRB to ValveBiped"
    bl_options = {'REGISTER', 'UNDO'}

    lean: BoolProperty(name="Match spine lean", default=True,
                       description="Tilt the ValveBiped spine so the hips-to-neck line leans like his")
    arm_ik: BoolProperty(name="Wrists on his", default=True,
                         description="Solve the arms so the wrists land exactly on his (sticks hit the same drums)")
    leg_ik: BoolProperty(name="Ankles on his", default=True,
                         description="Solve the legs so the ankles land on his (feet on the pedals)")
    use_scene_range: BoolProperty(name="Scene frame range", default=True)
    frame_start: IntProperty(name="Start", default=1)
    frame_end: IntProperty(name="End", default=250)
    face_ref: BoolProperty(name="Face like the reference", default=True,
                           description="Turn him to face the same way as the ValveBiped reference animation "
                                       "(ActMod animations face -Y in Blender)")

    @classmethod
    def poll(cls, context):
        a = context.active_object
        return a is not None and a.type == 'ARMATURE' and any(
            o.type == 'ARMATURE' and o is not a and any(b.name.startswith(VB_PRE) for b in o.data.bones)
            for o in context.selected_objects)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        src = context.active_object
        vb = [o for o in context.selected_objects if o is not src and o.type == 'ARMATURE'
              and any(b.name.startswith(VB_PRE) for b in o.data.bones)][0]
        sc = context.scene
        fs, fe = (sc.frame_start, sc.frame_end) if self.use_scene_range else (self.frame_start, self.frame_end)
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        new = retarget_to_valvebiped(context, src, vb, fs, fe, self.lean, self.arm_ik, self.leg_ik,
                                     log=lambda m: print("[TBRB retarget] " + m), face_ref=self.face_ref)
        for o in context.selected_objects:
            o.select_set(False)
        new.select_set(True); context.view_layer.objects.active = new
        self.report({'INFO'}, "Retargeted %s onto ValveBiped: %s" % (src.name, new.name))
        return {'FINISHED'}



# The two ValveBiped skeletons the GMod export retargets onto (from dedkiddd's lowcortisol ActMod templates):
# (bone, parent, (x, y, z, rx, ry, rz)) in $definebone terms. Positions = the bone offsets the retarget keeps.
VB_SKEL_M = [
    ('Pelvis', '', (-0.003356, -0.802961, 38.795834, 0, 0, 89.999982)),
    ('Spine', 'Pelvis', (0.000005, 3.345127, -2.981901, 4.94348, 89.999982, 89.999982)),
    ('Spine1', 'Spine', (4.01833, -0.000028, -0.000001, 0, -1.676073, 0)),
    ('Spine2', 'Spine1', (3.518574, 0.000026, -0.000001, 0, 5.748829, 0)),
    ('Spine4', 'Spine2', (8.942654, -0.00001, -0.000002, 0, 11.119965, 0)),
    ('Neck1', 'Spine4', (3.307293, 0.000006, 0, 0, 22.945872, 179.999841)),
    ('Head1', 'Neck1', (3.593708, 0.000019, 0.000002, -0.000057, 23.294975, 0)),
    ('R_Clavicle', 'Spine4', (2.033356, 1.000778, -1.937611, 73.712433, 168.620732, -95.595464)),
    ('R_UpperArm', 'R_Clavicle', (6.028151, -0.000023, -0.00001, -0.46123, -33.624161, 93.935052)),
    ('R_Forearm', 'R_UpperArm', (11.692554, 0.000026, 0.000011, -0.000068, -3.457973, -0.000288)),
    ('R_Hand', 'R_Forearm', (11.481697, -0.00007, -0.000004, 6.10761, 2.531212, -89.664114)),
    ('R_Finger4', 'R_Hand', (3.85968, -0.132584, 1.193095, -9.084873, -50.36462, 27.453153)),
    ('R_Finger41', 'R_Finger4', (1.312584, -0.00001, -0.000013, -0.68331, -25.192448, -0.000388)),
    ('R_Finger42', 'R_Finger41', (0.72937, -0.000001, -0.000004, -0.351684, -13.995459, -0.000393)),
    ('R_Finger3', 'R_Hand', (3.942293, 0.050308, 0.431029, -4.544184, -46.421005, 8.8809)),
    ('R_Finger31', 'R_Finger3', (1.539104, 0.000006, 0.000002, -0.33644, -14.194751, 0.000231)),
    ('R_Finger32', 'R_Finger31', (1.196323, -0.00001, -0.000008, -0.552616, -24.68215, -0.000632)),
    ('R_Finger2', 'R_Hand', (3.881351, 0.211346, -0.40204, -2.049641, -29.776176, -5.025698)),
    ('R_Finger21', 'R_Finger2', (1.719572, -0.000008, -0.00001, -0.434813, -20.995489, -0.000172)),
    ('R_Finger22', 'R_Finger21', (1.20919, -0.000004, -0.000011, -0.24253, -12.398132, -0.000114)),
    ('R_Finger1', 'R_Hand', (3.871258, 0.106606, -1.301848, 1.675618, -26.588359, -20.19573)),
    ('R_Finger11', 'R_Finger1', (1.719435, -0.000019, -0.000031, -0.443347, -20.795754, -0.000406)),
    ('R_Finger12', 'R_Finger11', (1.099667, 0, -0.00001, -0.281202, -13.997774, -0.000582)),
    ('R_Finger0', 'R_Hand', (0.838797, -0.311188, -1.31024, 38.061769, -41.540094, 71.507764)),
    ('R_Finger01', 'R_Finger0', (1.789795, -0.000006, 0.000004, 0.187737, 13.098493, -0.000394)),
    ('R_Finger02', 'R_Finger01', (1.207005, 0.000004, 0, 0.286797, 20.799111, -0.000345)),
    ('L_Clavicle', 'Spine4', (2.033348, 1.000772, 1.937661, -73.711784, 168.620377, 91.480255)),
    ('L_UpperArm', 'L_Clavicle', (6.028152, 0.000004, 0.000001, 2.738166, -33.527947, -90.505437)),
    ('L_Forearm', 'L_UpperArm', (11.692575, 0.000073, -0.000008, 0.000003, -3.458431, 0.000916)),
    ('L_Hand', 'L_Forearm', (11.481686, -0.000021, -0.000027, -6.107949, 2.532474, 90.136347)),
    ('L_Finger4', 'L_Hand', (3.859718, -0.142365, -1.191984, 8.720646, -50.41211, -27.452825)),
    ('L_Finger41', 'L_Finger4', (1.312557, -0.000002, 0.000009, 0.553111, -25.195564, 0.00062)),
    ('L_Finger42', 'L_Finger41', (0.729355, -0.000006, 0.00001, 0.285252, -13.99621, -0.000063)),
    ('L_Finger3', 'L_Hand', (3.942331, 0.046814, -0.43145, 4.201447, -46.44585, -8.881475)),
    ('L_Finger31', 'L_Finger3', (1.539101, 0.000023, -0.000007, 0.255588, -14.197775, 0.000054)),
    ('L_Finger32', 'L_Finger31', (1.196323, -0.000011, 0.000008, 0.421634, -24.683047, 0.000172)),
    ('L_Finger2', 'L_Hand', (3.881378, 0.214729, 0.400253, 1.812151, -29.790724, 5.025529)),
    ('L_Finger21', 'L_Finger2', (1.71958, 0.000015, -0.000015, 0.286199, -20.998624, -0.000167)),
    ('L_Finger22', 'L_Finger21', (1.209175, 0.000004, -0.000001, 0.161979, -12.397376, -0.000339)),
    ('L_Finger1', 'L_Hand', (3.871292, 0.117466, 1.300901, -1.890074, -26.576391, 20.195165)),
    ('L_Finger11', 'L_Finger1', (1.719437, 0.000008, -0.00001, 0.292571, -20.79816, -0.000268)),
    ('L_Finger12', 'L_Finger11', (1.099667, 0.000006, -0.000008, 0.18595, -13.999221, -0.000155)),
    ('L_Finger0', 'L_Hand', (0.838844, -0.300278, 1.312778, -38.3769, -41.260599, -71.677358)),
    ('L_Finger01', 'L_Finger0', (1.789782, -0.000001, 0.000004, -0.123449, 13.100236, 0.000966)),
    ('L_Finger02', 'L_Finger01', (1.207003, -0.000004, 0.000011, -0.189162, 20.798952, -0.000821)),
    ('R_Thigh', 'Pelvis', (-3.890452, 0.000004, 0.000007, 2.9705, -90.299295, -89.999982)),
    ('R_Calf', 'R_Thigh', (17.848146, 0.000145, -0.000008, 0.000057, 1.959057, 0)),
    ('R_Foot', 'R_Calf', (16.525234, 0.000056, -0.000002, 2.336464, -61.400764, 2.212133)),
    ('R_Toe0', 'R_Foot', (6.879447, -0.000022, 0, -0.168908, -33.482287, -4.660038)),
    ('L_Thigh', 'Pelvis', (3.890452, -0.000004, -0.000003, 2.96987, -89.700792, -89.999921)),
    ('L_Calf', 'L_Thigh', (17.848171, 0.000038, -0.000002, 0, 1.959803, -0.000057)),
    ('L_Foot', 'L_Calf', (16.525238, -0.000127, -0.000002, -2.336579, -61.400334, -1.599355)),
    ('L_Toe0', 'L_Foot', (6.879452, 0.000033, 0, -0.169136, -33.48182, -0.418259)),
]
VB_SKEL_F = [
    ('Pelvis', '', (-0.002155, -1.274027, 36.869995, 0, 0, 89.999982)),
    ('Spine', 'Pelvis', (0.000005, 4.118588, -1.692799, 4.94348, 89.999982, 89.999982)),
    ('Spine1', 'Spine', (3.838637, -0.000028, -0.000001, 0, -1.676073, 0)),
    ('Spine2', 'Spine1', (3.616233, 0.000026, -0.000001, 0, 5.748829, 0)),
    ('Spine4', 'Spine2', (7.540267, -0.000010, -0.000002, 0, 11.119965, 0)),
    ('Neck1', 'Spine4', (3.178383, 0.000006, 0.000000, 0, 22.945872, 179.999841)),
    ('Head1', 'Neck1', (2.972595, 0.000019, 0.000002, -0.000057, 23.294975, 0)),
    ('R_Clavicle', 'Spine4', (2.025543, 0.910932, -0.855547, 73.712433, 168.620732, -95.595464)),
    ('R_UpperArm', 'R_Clavicle', (4.985150, -0.000023, -0.000010, -0.46123, -33.624161, 93.935052)),
    ('R_Forearm', 'R_UpperArm', (11.126131, 0.000026, 0.000011, -0.000068, -3.457973, -0.000288)),
    ('R_Hand', 'R_Forearm', (11.212158, -0.000070, -0.000004, 6.10761, 2.531212, -89.664114)),
    ('R_Finger4', 'R_Hand', (3.551077, 0.211177, 1.486073, -9.084873, -50.36462, 27.453153)),
    ('R_Finger41', 'R_Finger4', (1.222737, -0.000010, -0.000013, -0.68331, -25.192448, -0.000388)),
    ('R_Finger42', 'R_Finger41', (0.682494, -0.000001, -0.000004, -0.351684, -13.995459, -0.000393)),
    ('R_Finger3', 'R_Hand', (3.700098, 0.272971, 0.724007, -4.544184, -46.421005, 8.8809)),
    ('R_Finger31', 'R_Finger3', (1.746142, 0.000006, 0.000002, -0.33644, -14.194751, 0.000231)),
    ('R_Finger32', 'R_Finger31', (0.961941, -0.000010, -0.000008, -0.552616, -24.68215, -0.000632)),
    ('R_Finger2', 'R_Hand', (3.771973, 0.152750, -0.073905, -2.049641, -29.776176, -5.025698)),
    ('R_Finger21', 'R_Finger2', (2.035988, -0.000008, -0.000010, -0.434813, -20.995489, -0.000172)),
    ('R_Finger22', 'R_Finger21', (1.068561, -0.000004, -0.000011, -0.24253, -12.398132, -0.000114)),
    ('R_Finger1', 'R_Hand', (3.785318, -0.022305, -0.797927, 1.675618, -26.588359, -20.19573)),
    ('R_Finger11', 'R_Finger1', (1.629588, -0.000019, -0.000031, -0.443347, -20.795754, -0.000406)),
    ('R_Finger12', 'R_Finger11', (0.959037, 0.000000, -0.000010, -0.281202, -13.997774, -0.000582)),
    ('R_Finger0', 'R_Hand', (1.256778, -0.311188, -1.251644, 38.061769, -41.540094, 71.507764)),
    ('R_Finger01', 'R_Finger0', (1.395252, -0.000006, 0.000004, 0.187737, 13.098493, -0.000394)),
    ('R_Finger02', 'R_Finger01', (1.101533, 0.000004, 0.000000, 0.286797, 20.799111, -0.000345)),
    ('L_Clavicle', 'Spine4', (2.025535, 0.910925, 0.855597, -73.711784, 168.620377, 91.480255)),
    ('L_UpperArm', 'L_Clavicle', (4.985151, 0.000004, 0.000001, 2.738166, -33.527947, -90.505437)),
    ('L_Forearm', 'L_UpperArm', (11.126152, 0.000073, -0.000008, 0.000003, -3.458431, 0.000916)),
    ('L_Hand', 'L_Forearm', (11.208240, 0.003885, 0.089820, -6.107949, 2.532474, 90.136347)),
    ('L_Finger4', 'L_Hand', (3.551115, 0.103737, -1.488868, 8.720646, -50.41211, -27.452825)),
    ('L_Finger41', 'L_Finger4', (1.222711, -0.000002, 0.000009, 0.553111, -25.195564, 0.00062)),
    ('L_Finger42', 'L_Finger41', (0.682478, -0.000006, 0.000010, 0.285252, -13.99621, -0.000063)),
    ('L_Finger3', 'L_Hand', (3.700136, 0.171818, -0.728334, 4.201447, -46.44585, -8.881475)),
    ('L_Finger31', 'L_Finger3', (1.746138, 0.000023, -0.000007, 0.255588, -14.197775, 0.000054)),
    ('L_Finger32', 'L_Finger31', (0.961941, -0.000011, 0.000008, 0.421634, -24.683047, 0.000172)),
    ('L_Finger2', 'L_Hand', (3.772000, 0.062381, 0.072118, 1.812151, -29.790724, 5.025529)),
    ('L_Finger21', 'L_Finger2', (2.035996, 0.000015, -0.000015, 0.286199, -20.998624, -0.000167)),
    ('L_Finger22', 'L_Finger21', (1.068546, 0.000004, -0.000001, 0.161979, -12.397376, -0.000339)),
    ('L_Finger1', 'L_Hand', (3.785352, -0.109103, 0.796979, -1.890074, -26.576391, 20.195165)),
    ('L_Finger11', 'L_Finger1', (1.629590, 0.000008, -0.000010, 0.292571, -20.79816, -0.000268)),
    ('L_Finger12', 'L_Finger11', (0.959037, 0.000006, -0.000008, 0.18595, -13.999221, -0.000155)),
    ('L_Finger0', 'L_Hand', (1.256826, -0.390124, 1.254182, -38.3769, -41.260599, -71.677358)),
    ('L_Finger01', 'L_Finger0', (1.395238, -0.000001, 0.000004, -0.123449, 13.100236, 0.000966)),
    ('L_Finger02', 'L_Finger01', (1.101531, -0.000004, 0.000011, -0.189162, 20.798952, -0.000821)),
    ('R_Thigh', 'Pelvis', (-3.980298, -0.089843, 0.000007, 2.9705, -90.299295, -89.999982)),
    ('R_Calf', 'R_Thigh', (15.941838, 0.000145, -0.000008, 0.000057, 1.959057, 0)),
    ('R_Foot', 'R_Calf', (17.708864, 0.000056, -0.000002, 2.336464, -61.400764, 2.212133)),
    ('R_Toe0', 'R_Foot', (6.207551, -0.000022, 0.000000, -0.168908, -33.482287, -4.660038)),
    ('L_Thigh', 'Pelvis', (3.984205, -0.085944, -0.089849, 2.96987, -89.700792, -89.999921)),
    ('L_Calf', 'L_Thigh', (15.941863, -0.089808, -0.000002, 0, 1.959803, -0.000057)),
    ('L_Foot', 'L_Calf', (17.708868, -0.000127, -0.000002, -2.336579, -61.400334, -1.599355)),
    ('L_Toe0', 'L_Foot', (6.207556, 0.000033, 0.000000, -0.169136, -33.48182, -0.418259)),
]


# ---------------------------------------------------------------- GMod / ActMod export (one button)
#   Everything ActMod needs for one emote, straight from the scene (no baking or retarget objects needed):
#     <export>/anims/<name>_m.smd/.qc, _f.smd/.qc   the TBRB rig retargeted onto the two built-in ValveBiped skeletons
#     <export>/drum/<kit>/<kit>_<name>.smd/.qc       the drum kit prop's animation + Ringo's sticks as two extra bones
#     <addon>/lua/...                                ActMod entry, wOS DynaBase include, kit sync, stick material
#   Source's compiler keeps at most 5000 frames a sequence: longer songs stay at 30 fps and are split into parts
#   (<seq>, <seq>_2, ...), each its own ActMod emote; part 1 hands over to part 2 by itself when it ends (tbrb_chain.lua),
#   with part 2's audio cut from the song where it picks up.
#   Facing: the rig is turned to face like ActMod's animations (-Y). The kit animation's root gets the same turn, so
#   in ActMod the kit prop sits on the player's origin with no extra angle.

GMOD_MAX_FRAMES = 5000
GMOD_KITS = {   # enum id: (folder under drum/, decompiled .qc / model stem, label)
    'ROOFTOP': ('rooftop', 'model', "Rooftop"),
    'SULLIVAN': ('Sullivan', 'Sullivan', "Ed Sullivan"),
    'PEPPER': ('pepperKit', 'pepperKit', "Sgt. Pepper"),
    'CAVERN': ('Cavern', 'CavernDrum', "Cavern"),
}
GMOD_DEFAULT_EXPORT = r"D:\Source_engine\GMODSTUFF\gmod_export"
GMOD_GUITARS = {   # the game's instrument -> its prop's folder under <export>/guitar/ (decompile or prepared source)
    'guitar_rh_gibson62j160': 'gibson_160',
    'guitar_rh_gibson_j160e_paint': 'gibson_160',
    'guitar_rh_gibson_j160e_stripped': 'gibson_160',
    'guitar_rh_gretsch57duo': 'gretch57duo',
    'guitar_rh_gretsch63tenn': 'gretch63',
    'bass_lh_hofner63_pick': 'hofner63_pick',
    'guitar_rh_ricken64_325': 'ricken64_325',
}
GMOD_GUITAR_SKIN = {   # instruments that are a skin of another prop
    'guitar_rh_gibson_j160e_paint': 1,
    'guitar_rh_gibson_j160e_stripped': 2,
}


def _find_decompile(folder):
    """(the prop's own decompiled .qc, its idle.smd) in a folder, or (None, None)"""
    qc = idle = None
    if not os.path.isdir(folder):
        return None, None
    for f in sorted(os.listdir(folder)):
        if f.lower().endswith('.qc'):
            try:
                with open(os.path.join(folder, f)) as fh:
                    if 'exported by tbrb_clip_importer' in fh.read(400):
                        continue
            except Exception:
                continue
            qc = qc or os.path.join(folder, f)
    if qc:   # the idle the QC itself uses
        with open(qc) as fh:
            m = re.search(r'\$sequence\s+"idle"\s+"([^"]+)"', fh.read(), re.I)
        if m:
            p = os.path.join(folder, m.group(1).replace('\\', os.sep).replace('/', os.sep))
            if os.path.exists(p):
                idle = p
    if not idle:
        for root, _, files in os.walk(folder):
            hit = [f for f in files if f.lower() == 'idle.smd']
            if hit:
                idle = os.path.join(root, hit[0]); break
    return qc, idle


def _guitar_of(rig):
    """the guitar / bass rig that follows this Beatle (the first one if he switches)"""
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and o.get('tbrb_player') == rig.name and \
                str(o.get('tbrb_instrument', '')).startswith(('guitar', 'bass')):
            return o
    return None


def _vb_skel(tag):
    rows = VB_SKEL_M if tag == 'M' else VB_SKEL_F
    return [(VB_PRE + n, (VB_PRE + p) if p else None, Vector(v[:3]), v[3:]) for n, p, v in rows]


def _vb_corrections(src, skel):
    """per ValveBiped bone: (TBRB bone, axis correction) - as in retarget_to_valvebiped"""
    names = {b.name for b in src.data.bones}
    tb = lambda n: 'bone_%s.mesh' % n
    have = {n for n, _, _, _ in skel}
    C = {}
    for k, (t, q) in VB_MAP.items():
        n = VB_PRE + k
        if n not in have or tb(t) not in names:
            continue
        if q is None:
            side = k[0]
            ab = src.data.bones[tb(t)]; toe = src.data.bones.get(tb(side + '-toe'))
            at = ab.matrix_local.to_3x3().inverted() @ (toe.head_local - ab.head_local) if toe else Vector((1, 0, 0))
            C[n] = (tb(t), Matrix.Rotation(math.atan2(at.y, at.x), 3, 'Z') @ Matrix.Rotation(math.pi, 3, 'X'))
        else:
            C[n] = (tb(t), Quaternion(q).to_matrix())
    return C


def _gmod_turn(src):
    """turn that makes the TBRB rig face -Y like ActMod's animations (snapped to quarter turns)"""
    tb = lambda n: 'bone_%s.mesh' % n
    fs_ = _facing(src.data.bones[tb('L-thigh')].head_local - src.data.bones[tb('R-thigh')].head_local)
    fr = Vector((0, -1, 0))
    ang = math.atan2(fs_.x * fr.y - fs_.y * fr.x, fs_.dot(fr))
    q90 = round(ang / (math.pi / 2)) * (math.pi / 2)
    if abs(ang - q90) < math.radians(10):
        ang = q90
    return Matrix.Rotation(ang, 4, 'Z')


def _vb_solve(M, skel, C, turn, lean=True, arm_ik=True, leg_ik=True):
    """one frame: M = {TBRB bone: pose matrix}. Returns [(loc, quat)] local per skel bone (same math as
    retarget_to_valvebiped: rotations from his bones, ValveBiped lengths, pelvis on his, spine lean, wrists/ankles
    on his)."""
    tb = lambda n: 'bone_%s.mesh' % n
    H = lambda n: M[tb(n)].translation
    order = [s[0] for s in skel]
    parent = {s[0]: s[1] for s in skel}
    offs = {s[0]: s[2] for s in skel}
    R = {}
    for n in order:
        if n in C:
            R[n] = M[C[n][0]].to_3x3() @ C[n][1]
        else:
            R[n] = R[parent[n]].copy() if parent[n] else Matrix.Identity(3)

    def place():
        W = {}
        for n in order:
            par = parent[n]
            W[n] = (H('pelvis').copy() if par is None else W[par][0] + W[par][1] @ offs[n], R[n])
        return W
    W = place()
    spine_chain = [VB_PRE + n for n in ('Spine', 'Spine1', 'Spine2', 'Spine4')]
    if lean and VB_PRE + 'Neck1' in W and tb('neck') in M:
        want = H('neck') - H('spine1')
        have = W[VB_PRE + 'Neck1'][0] - W[VB_PRE + 'Spine'][0]
        Q = have.rotation_difference(want).to_matrix()
        for n in spine_chain:
            if n in R:
                R[n] = Q @ R[n]
        W = place()
    for side in 'LR':
        for (a, b, c), (ta, tb_, tc), on in ((('UpperArm', 'Forearm', 'Hand'), ('upperArm', 'foreArm', 'hand'), arm_ik),
                                             (('Thigh', 'Calf', 'Foot'), ('thigh', 'knee', 'ankle'), leg_ik)):
            if not on:
                continue
            na, nb, nc = (VB_PRE + side + '_' + x for x in (a, b, c))
            if not all(x in W for x in (na, nb, nc)) or tb(side + '-' + tc) not in M:
                continue
            A = W[na][0]
            l1 = offs[nb].length; l2 = offs[nc].length
            Ar = H(side + '-' + ta); Er = H(side + '-' + tb_); Tr = H(side + '-' + tc)
            mid = Ar + (Tr - Ar).normalized() * (Er - Ar).dot((Tr - Ar).normalized())
            elbow, reach = _two_bone(A, l1, l2, Tr, Er - mid)
            for n, tip in ((na, elbow), (nb, reach)):
                base = W[n][0] if n == na else elbow
                R[n] = R[n].col[0].rotation_difference(tip - base).to_matrix() @ R[n]
            W = place()
    out = []
    for n in order:
        par = parent[n]
        Mw = Matrix.Translation(W[n][0]) @ W[n][1].to_4x4()
        L = (Matrix.Translation(W[par][0]) @ W[par][1].to_4x4()).inverted() @ Mw if par else turn @ Mw
        loc, rot, _ = L.decompose()
        out.append((loc, rot))
    return out


def _smd_write(path, nodes, frames, triangles=None):
    """nodes: [(name, parent index)]; frames: [[Matrix 4x4 local per node]]"""
    with open(path, 'w', newline='\n') as fh:
        w = fh.write
        w("version 1\nnodes\n")
        for i, (n, p) in enumerate(nodes):
            w('  %d "%s" %d\n' % (i, n, p))
        w("end\nskeleton\n")
        for t, fr in enumerate(frames):
            w("  time %d\n" % t)
            for i, m in enumerate(fr):
                tr = m.translation; e = m.to_3x3().normalized().to_euler('XYZ')
                w("    %d %.6f %.6f %.6f %.6f %.6f %.6f\n" % (i, tr.x, tr.y, tr.z, e.x, e.y, e.z))
        w("end\n")
        if triangles:
            w("triangles\n")
            for mat, verts in triangles:
                w(mat + "\n")
                for (bi, p, nrm, uv) in verts:
                    w("  %d %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.6f 1 %d 1.0\n"
                      % (bi, p.x, p.y, p.z, nrm.x, nrm.y, nrm.z, uv[0], uv[1], bi))
            w("end\n")


def _smd_read_skeleton(path):
    """nodes [(name, parent)] and the first frame's local matrices {name: Matrix}"""
    nodes, vals, mode = [], {}, None
    with open(path) as fh:
        for line in fh:
            s = line.strip()
            if s in ('nodes', 'skeleton'):
                mode = s; continue
            if s == 'end':
                if mode == 'skeleton':
                    break
                mode = None; continue
            if mode == 'nodes':
                m = re.match(r'(\d+)\s+"([^"]*)"\s+(-?\d+)', s)
                if m:
                    nodes.append((m.group(2), int(m.group(3))))
            elif mode == 'skeleton' and s and not s.startswith('time'):
                p = s.split()
                if len(p) >= 7 and int(p[0]) < len(nodes) and nodes[int(p[0])][0] not in vals:
                    v = [float(x) for x in p[1:7]]
                    vals[nodes[int(p[0])][0]] = Matrix.Translation(v[:3]) @ Euler(v[3:], 'XYZ').to_matrix().to_4x4()
    return nodes, vals


_VB_QC_HEAD = '''// TBRB %(label)s - retargeted to ValveBiped (%(gender)s, lowcortisol template), exported by tbrb_clip_importer
$modelname "player/tbrb/%(model)s.mdl"

$surfaceprop "default"

$contents "solid"

$illumposition -1.076 -6.876 42.641

$mostlyopaque

$cdmaterials "models\\player\\ani_am4\\add_fortnite\\anim_m_03\\"

$cbox 0 0 0 0 0 0

$bbox -12.099 -31.693 0 25.851 29.54 85.282

'''


def _vb_qc(path, skel, label, gender, model, seqs, fps):
    lines = [_VB_QC_HEAD % dict(label=label, gender=gender, model=model)]
    for n, p, off, rot in skel:
        lines.append('$definebone "%s" "%s" %s 0 0 0 0 0 0\n' % (n, p or '', ' '.join(
            '%s' % (('%.6f' % x).rstrip('0').rstrip('.') if isinstance(x, float) else x) for x in (off.x, off.y, off.z, *rot))))
    lines.append('\n')
    for n, _, _, _ in skel:
        lines.append('$bonemerge "%s"\n' % n)
    for seq, smd, nframes in seqs:
        lines.append('\n// %d frames @ %d fps\n$sequence "%s" {\n\t"%s"\n\tfadein 0.2\n\tfadeout 0.2\n\tfps %d\n}\n'
                     % (nframes, fps, seq, smd, fps))
    with open(path, 'w', newline='\n') as fh:
        fh.write(''.join(lines))


def _vtf_solid(rgb):
    """4x4 single-colour VTF 7.2 (BGR888, no mips)"""
    hdr = struct.pack("<4sII I HH I HH 4x 3f 4x f I B I BB H", b"VTF\0", 7, 2, 80, 4, 4, 0x300, 1, 0,
                      rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1.0, 3, 1, 0xFFFFFFFF, 0, 0, 1)
    return hdr.ljust(80, b"\0") + bytes([rgb[2], rgb[1], rgb[0]]) * 16


def _srgb8(c):
    c = max(0.0, min(1.0, c))
    return round(255 * ((1.055 * c ** (1 / 2.4) - 0.055) if c > 0.0031308 else 12.92 * c))


def _stick_objects(arm):
    st = {}
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.parent is arm and o.parent_type == 'BONE' and o.parent_bone.endswith('-stick.mesh'):
            st[o.parent_bone.split('-')[0][-1]] = o
    return st


def _stick_colour(o):
    for m in o.data.materials:
        if not m:
            continue
        if m.node_tree:
            bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf and not bsdf.inputs['Base Color'].is_linked:
                return [_srgb8(c) for c in bsdf.inputs['Base Color'].default_value[:3]]
        return [_srgb8(c) for c in m.diffuse_color[:3]]
    return [200, 160, 110]


def _guess_names(rig):
    member = rig.name.split('_')[0].lower()
    act = rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else ''
    if not act and rig.animation_data:      # baked onto separate NLA tracks (Body / Guitar / Visemes)
        for t in rig.animation_data.nla_tracks:
            for st in t.strips:
                if st.action:
                    act = re.sub(r'_(body|guitar|drums|playing|visemes)$', '', st.action.name.split('.')[0])
                    break
            if act:
                break
    song = act.lower().replace('_' + member, '').replace(member + '_', '').split('.')[0] or 'song'
    song = re.sub(r'[^a-z0-9_]', '', song)
    return member, song


def _audio_start(scene):
    se = scene.sequence_editor
    if not se:
        return None
    strips = list(getattr(se, 'strips_all', None) or getattr(se, 'sequences_all', []))
    snd = [s for s in strips if s.type == 'SOUND' and not s.mute]
    if not snd:
        return None
    s = min(snd, key=lambda s: s.frame_start)
    return s.frame_start, os.path.basename(bpy.path.abspath(s.sound.filepath)) if s.sound else None


_KIT_SYNC_LUA = '''-- TBRB: keeps animated props (drum kits, guitars) in step with the player's ActMod emote. ActMod draws its
-- "Models" as client-side models and never animates them; any prop that has a sequence with the same name as the
-- emote's animation is put on that sequence at the player's point in it, every frame. (written by tbrb_clip_importer)
-- tbrb_sync_debug 1 in the console prints what it finds.
if SERVER then return end
local dbg = CreateClientConVar("tbrb_sync_debug", "0", false, false)

local function sync(pl)
    if not IsValid(pl) then return end
    local pseq = pl:GetSequenceName(pl:GetSequence()) or ""
    local adir = pl:GetNWString("A_ActMod.Dir", "")
    local cyc = pl:GetCycle()
    for i = 1, 4 do
        local m = pl["AAct_mdl" .. i]
        if IsValid(m) then
            if m.tbrb_seq ~= pseq then
                local s = m:LookupSequence(pseq)
                if (not s or s <= 0) and adir ~= "" then s = m:LookupSequence(adir) end
                m.tbrb_seqid = (s and s > 0) and s or false
                m.tbrb_seq = pseq
                if dbg:GetBool() then
                    print("[TBRB sync]", pl, m:GetModel(), "player seq", pseq, "ActMod", adir, "-> prop seq", s)
                end
            end
            local sk = TBRB_SKIN and TBRB_SKIN[m:GetModel()]
            if sk and m:GetSkin() ~= sk then m:SetSkin(sk) end
            if m.tbrb_seqid then
                if m:GetSequence() ~= m.tbrb_seqid then m:SetSequence(m.tbrb_seqid) end
                m:SetPlaybackRate(0)
                m:SetCycle(cyc)
                m:InvalidateBoneCache()      -- else the bones stay as first set up (the rest pose)
            end
        end
    end
end

hook.Add("PrePlayerDraw", "TBRB_KitSync", sync)
hook.Add("Think", "TBRB_KitSync", function()
    for _, pl in ipairs(player.GetAll()) do
        if pl.AAct_mdl1 or pl.AAct_mdl2 or pl.AAct_mdl3 or pl.AAct_mdl4 then sync(pl) end
    end
end)
'''


def _lua_q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


_CHAIN_LUA = '''-- TBRB: long songs are split into parts (Source keeps 5000 frames a sequence). When a player's part N
-- finishes, start part N+1 for them. TBRB_CHAIN[<sequence>] = <next emote ID> comes from each song's autorun file.
-- (written by tbrb_clip_importer)
TBRB_CHAIN = TBRB_CHAIN or {}
local nextt = 0
hook.Add("Think", "TBRB_Chain", function()
    if nextt > CurTime() then return end
    nextt = CurTime() + 0.05
    if not (A_AM and A_AM.ActMod and A_AM.ActMod.AAStart) then return end
    for _, pl in ipairs(player.GetAll()) do
        local acting = pl.A_ActMod_GetIsAct and pl:A_ActMod_GetIsAct()
        local seqname = pl:GetSequenceName(pl:GetSequence())
        local nxt = acting and TBRB_CHAIN[seqname]
        if nxt then
            local left = (1 - pl:GetCycle()) * pl:SequenceDuration()
            pl.tbrb_chain = { nxt = nxt, seq = seqname, t = CurTime(), left = left }
            if left <= 0.1 and pl.tbrb_started ~= seqname then
                pl.tbrb_started = seqname
                A_AM.ActMod:AAStart(pl, nxt)
            end
        else
            local c = pl.tbrb_chain
            -- ActMod ended part N a moment before we caught its last frames: start the next part now
            if c and not acting and c.left < 0.6 and CurTime() - c.t < 0.5 and pl.tbrb_started ~= c.seq then
                pl.tbrb_started = c.seq
                A_AM.ActMod:AAStart(pl, c.nxt)
            end
            if seqname ~= (c and c.seq) then pl.tbrb_chain = nil end
            if pl.tbrb_started and seqname ~= pl.tbrb_started and acting then pl.tbrb_started = nil end
        end
    end
end)
'''


def _mixdown(context, scene, f0, f1, path, log):
    """the scene's audio from frame f0 to f1 as an mp3 (Blender's own mixdown)"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    keep = (scene.frame_start, scene.frame_end, scene.frame_preview_start, scene.frame_preview_end,
            scene.use_preview_range)
    try:
        scene.use_preview_range = False
        scene.frame_start, scene.frame_end = int(f0), int(f1)
        with context.temp_override(scene=scene):
            bpy.ops.sound.mixdown(filepath=path, check_existing=False, relative_path=False, container='MP3',
                                  codec='MP3', bitrate=192)
        return os.path.exists(path)
    except Exception as e:
        log("  audio cut for %s failed (%s): make it yourself from frame %d" % (os.path.basename(path), e, f0))
        return False
    finally:
        scene.frame_start, scene.frame_end = keep[0], keep[1]
        scene.frame_preview_start, scene.frame_preview_end, scene.use_preview_range = keep[2], keep[3], keep[4]


def gmod_export(context, s, log):
    """the whole export; s = scene.tbrb_gmod settings. Returns a list of files written."""
    scene = context.scene
    rig = s.rig
    if rig is None or rig.type != 'ARMATURE' or 'bone_pelvis.mesh' not in rig.data.bones:
        raise RuntimeError("pick the TBRB character rig (e.g. ringo_skeleton)")
    member, song = _guess_names(rig)
    name = (s.name or '%s_%s' % (member, song)).strip()
    seq = 'tbrb_' + name
    out_dir = bpy.path.abspath(s.export_dir) or GMOD_DEFAULT_EXPORT
    anim_dir = os.path.join(out_dir, 'anims')
    os.makedirs(anim_dir, exist_ok=True)
    written = []
    # ---- frames: every frame at the scene's rate; over Source's 5000-frame cap -> parts
    if s.use_scene_range:
        fs, fe = scene.frame_start, scene.frame_end
    else:
        fs, fe = s.frame_start, s.frame_end
    nf = fe - fs + 1
    src_fps = scene.render.fps / scene.render.fps_base
    fps, n, step = int(round(src_fps)), nf, 1.0
    parts = [(a, min(a + GMOD_MAX_FRAMES, n)) for a in range(0, n, GMOD_MAX_FRAMES)]
    suffix = lambda k: '' if k == 0 else '_%d' % (k + 1)
    if len(parts) > 1:
        log("  %d frames is over Source's %d-frame cap: %d parts (%s)"
            % (nf, GMOD_MAX_FRAMES, len(parts), ", ".join("%d" % (b - a) for a, b in parts)))
    # ---- what to sample
    genders = [g for g, on in (('M', s.male), ('F', s.female)) if on]
    skels = {g: _vb_skel(g) for g in genders}
    Cs = {g: _vb_corrections(rig, skels[g]) for g in genders}
    need = set()
    for g in genders:
        need |= {c[0] for c in Cs[g].values()}
    need |= {'bone_%s.mesh' % b for b in ('pelvis', 'spine1', 'neck')}
    for side in 'LR':
        need |= {'bone_%s-%s.mesh' % (side, b) for b in ('upperArm', 'foreArm', 'hand', 'thigh', 'knee', 'ankle')}
    need &= {b.name for b in rig.data.bones}
    turn = _gmod_turn(rig)
    kit = s.kit_rig if s.kit != 'NONE' else None
    kit_info = None
    if kit is not None:
        folder, stem, label = GMOD_KITS[s.kit]
        kdir = os.path.join(out_dir, 'drum', folder)
        idle = None
        if os.path.isdir(kdir):
            for root, _, files in os.walk(kdir):
                if 'idle.smd' in files and root.endswith('_anims'):
                    idle = os.path.join(root, 'idle.smd'); break
        qc_src = os.path.join(kdir, stem + '.qc')
        if not idle or not os.path.exists(qc_src):
            raise RuntimeError("kit %s: need the Crowbar decompile in %s (%s.qc + %s_anims/idle.smd)"
                               % (label, kdir, stem, stem))
        knodes, krest = _smd_read_skeleton(idle)
        kbones = [(nm, p) for nm, p in knodes]
        sticks = _stick_objects(rig) if s.sticks else {}
        kit_info = dict(dir=kdir, stem=stem, label=label, nodes=kbones, rest=krest, qc=qc_src, sticks=sticks)
        missing = [nm for nm, _ in kbones[1:] if nm not in kit.data.bones]
        if missing:
            log("  kit: %d prop bones aren't on %s, they stay still: %s" % (len(missing), kit.name, ", ".join(missing)))
        if not os.path.exists(os.path.join(kdir, 'Collection.smd')):
            log("  WARNING: %s has no Collection.smd (the kit mesh) - re-decompile %s.mdl there before compiling"
                % (kdir, stem))
    guitar = s.guitar_rig if s.guitar else None
    g_info = None
    g_skin = 0
    if guitar is not None:
        inst = str(guitar.get('tbrb_instrument', guitar.name))
        gfold = (s.guitar_prop or GMOD_GUITARS.get(inst, '')).strip()
        if not gfold:
            raise RuntimeError("guitar %s: set its prop folder (under %s\\guitar)" % (inst, out_dir))
        gdir = os.path.join(out_dir, 'guitar', gfold)
        gqc, gidle = _find_decompile(gdir)
        if not gqc or not gidle:
            raise RuntimeError("guitar %s: need the Crowbar decompile of the prop in %s (its .qc + idle.smd)"
                               % (gfold, gdir))
        gnodes, grest = _smd_read_skeleton(gidle)
        # root bones of the mesh SMDs the QC uses that the decompiled idle doesn't have (e.g. a re-exported mesh on a
        # single "root" bone): they get animated too (as the guitar itself)
        with open(gqc) as fh:
            qtxt = fh.read()
        have = {nm for nm, _ in gnodes}
        refs = re.findall(r'studio\s+"([^"]+)"', qtxt) + re.findall(r'\$(?:body|model)\s+"[^"]*"\s+"([^"]+)"', qtxt)
        for ref in refs:
            rp = os.path.join(gdir, ref.replace('\\', os.sep))
            if not os.path.exists(rp):
                continue
            rnodes, _ = _smd_read_skeleton(rp)
            for nm, p in rnodes:
                if p < 0 and nm not in have:
                    gnodes.append((nm, -1)); have.add(nm)
        g_rest = {}
        for nm, _ in gnodes:
            b = guitar.data.bones.get(nm)
            if b:
                g_rest[nm] = _bake_rest_rel(b)
        if not g_rest and not any(p < 0 for _, p in gnodes):
            raise RuntimeError("guitar prop %s has no root bone" % gfold)
        g_skin = s.guitar_skin if s.guitar_skin >= 0 else GMOD_GUITAR_SKIN.get(inst, 0)
        g_info = dict(dir=gdir, folder=gfold, nodes=gnodes, rest=grest, qc=gqc, brest=g_rest, inst=inst)
    # ---- sample (one pass through the scene; sub-frames when the rate drops)
    cur = scene.frame_current
    muted = [m for o in scene.objects if o.type == 'MESH' for m in o.modifiers if m.show_viewport]
    for m in muted:
        m.show_viewport = False
    samples, ksamples, gsamples = [], [], []
    wm = context.window_manager
    wm.progress_begin(0, n)
    try:
        scene.frame_set(fs)
        home = rig.matrix_world.copy()
        if kit is not None:
            K_home = home.inverted() @ kit.matrix_world          # where the kit stands from his origin
            kroot = turn @ K_home
            Kpb = kit.pose.bones
            kb_rest = {}
            for nm, _ in kit_info['nodes'][1:]:
                b = kit.data.bones.get(nm)
                if b:
                    kb_rest[nm] = _bake_rest_rel(b)
        for i in range(n):
            bf = fs + i * step
            fi = int(math.floor(bf + 1e-6))
            scene.frame_set(fi, subframe=max(0.0, bf - fi))
            if i % 100 == 0:
                wm.progress_update(i)
            samples.append({nm: rig.pose.bones[nm].matrix.copy() for nm in need})
            if kit is not None:
                fr = [kroot]
                for nm, p in kit_info['nodes'][1:]:
                    rest = kit_info['rest'].get(nm, Matrix.Identity(4))
                    pb = Kpb.get(nm)
                    if pb is None or nm not in kb_rest:
                        fr.append(rest); continue
                    loc = pb.matrix if pb.parent is None else pb.parent.matrix.inverted() @ pb.matrix
                    fr.append(rest @ (kb_rest[nm].inverted() @ loc))   # the prop's own layout + the game's motion
                st = {}
                Rw = rig.matrix_world.inverted()
                for side, o in kit_info['sticks'].items():
                    Sm = K_home.inverted() @ Rw @ o.matrix_world         # in the kit's space, moving with him
                    loc, rot, sca = Sm.decompose()
                    st[side] = (Matrix.Translation(loc) @ rot.to_matrix().to_4x4(), Sm)
                ksamples.append((fr, st))
            if g_info is not None:
                # the guitar where it hangs on him (his own space, so it stays with him when he's staged), turned
                # like the ValveBiped animation
                Gm = turn @ rig.matrix_world.inverted() @ guitar.matrix_world
                fr = []
                for nm, p in g_info['nodes']:
                    rest = g_info['rest'].get(nm, Matrix.Identity(4))
                    pb = guitar.pose.bones.get(nm)
                    if (pb is None or nm not in g_info['brest']) and p < 0:
                        # a root the rig doesn't have (studiomdl's "Implicit": the unweighted body mesh hangs on
                        # it): the guitar object itself
                        fr.append(Gm.copy()); continue
                    if pb is None or nm not in g_info['brest']:
                        fr.append(rest); continue
                    if pb.parent is None or p < 0:
                        fr.append(Gm @ pb.matrix)
                    else:
                        loc = pb.parent.matrix.inverted() @ pb.matrix
                        fr.append(rest @ (g_info['brest'][nm].inverted() @ loc))
                gsamples.append(fr)
    finally:
        for m in muted:
            m.show_viewport = True
        wm.progress_end()
        scene.frame_set(cur)
    # ---- ValveBiped animations + QCs
    label = "%s - %s" % (member.capitalize(), song.replace('_', ' ').title())
    for g in genders:
        skel = skels[g]
        idx = {sk[0]: i for i, sk in enumerate(skel)}
        nodes = [(sk[0], idx[sk[1]] if sk[1] else -1) for sk in skel]
        frames = []
        for M in samples:
            sol = _vb_solve(M, skel, Cs[g], turn, s.lean, True, True)
            frames.append([Matrix.Translation(l) @ q.to_matrix().to_4x4() for l, q in sol])
        tag = 'm' if g == 'M' else 'f'
        seqs = []
        for k, (a, b) in enumerate(parts):
            smd = '%s_%s%s.smd' % (name, tag, suffix(k))
            _smd_write(os.path.join(anim_dir, smd), nodes, frames[a:b])
            written.append(os.path.join(anim_dir, smd))
            seqs.append((seq + suffix(k), smd, b - a))
        _vb_qc(os.path.join(anim_dir, '%s_%s.qc' % (name, tag)), skel, label, 'male' if g == 'M' else 'female',
               '%s_%s' % (name, tag), seqs, fps)
        written.append(os.path.join(anim_dir, '%s_%s.qc' % (name, tag)))
        log("  %s ValveBiped: %s (%d frames @ %d fps)" % ('male' if g == 'M' else 'female',
                                                         ", ".join(q[1] for q in seqs), n, fps))
    # ---- kit animation + sticks + QC
    kit_model = None
    if kit is not None:
        kd = kit_info['dir']; stem = kit_info['stem']
        kname = os.path.basename(kd.rstrip('\\/')).lower()          # rooftop, sullivan, pepperkit, cavern
        nodes = list(kit_info['nodes'])
        sides = sorted(kit_info['sticks'])
        for side in sides:
            nodes.append(('stick_' + side, 0))
        # the sticks hang off the root, whose space is the kit's: their kit-space matrices are their locals
        frames = [fr + [st[side][0] for side in sides] for fr, st in ksamples]
        kseqs = []
        for k, (a, b) in enumerate(parts):
            anim_smd = '%s_%s%s.smd' % (kname, name, suffix(k))
            _smd_write(os.path.join(kd, anim_smd), nodes, frames[a:b])
            written.append(os.path.join(kd, anim_smd))
            kseqs.append((seq + suffix(k), anim_smd))
        if sides:
            tris = []
            snodes = [(nodes[0][0], -1)] + [('stick_' + sd, 0) for sd in sides]
            rest_frame = [Matrix.Identity(4)]
            for j, side in enumerate(sides):
                o = kit_info['sticks'][side]
                Rm, Sm = ksamples[0][1][side]
                rest_frame.append(Rm)
                me = o.data
                me.calc_loop_triangles()
                nm3 = Sm.to_3x3().inverted().transposed()
                uvl = me.uv_layers.active.data if me.uv_layers.active else None
                for lt in me.loop_triangles:
                    vs = []
                    for li in lt.loops:
                        p = Sm @ me.vertices[me.loops[li].vertex_index].co
                        nrm = (nm3 @ me.loops[li].normal).normalized()
                        uv = tuple(uvl[li].uv) if uvl else (0.0, 0.0)
                        vs.append((1 + j, p, nrm, uv))
                    tris.append(('tbrb_drumstick', vs))
            _smd_write(os.path.join(kd, 'sticks_%s.smd' % name), snodes, [rest_frame], tris)
            written.append(os.path.join(kd, 'sticks_%s.smd' % name))
        with open(kit_info['qc']) as fh:
            qc = fh.read()
        kit_model = 'tbrb/%s_%s' % (kname, name)
        qc = re.sub(r'\$modelname\s+"[^"]*"', '$modelname "%s.mdl"' % kit_model, qc, count=1)
        qc = qc.replace('// Created by Crowbar', '// %s kit + %s - exported by tbrb_clip_importer, from Crowbar'
                        % (kit_info['label'], label), 1)
        if sides:
            qc = re.sub(r'(\$bodygroup\s+"[^"]*"\s*\{[^}]*\})', r'\1\n\n$bodygroup "sticks"\n{\n\tstudio "sticks_%s.smd"\n}'
                        % name, qc, count=1)
            qc = re.sub(r'(\$cdmaterials\s+"[^"]*"\n)', lambda m: m.group(1) + '$cdmaterials "models\\tbrb\\"\n',
                        qc, count=1)
        seq_block = ''.join('$sequence "%s" {\n\t"%s"\n\tfadein 0.2\n\tfadeout 0.2\n\tfps %d\n}\n\n'
                            % (q, f, fps) for q, f in kseqs)
        if '$collisionmodel' in qc:
            qc = qc.replace('$collisionmodel', seq_block + '$collisionmodel', 1)
        else:
            qc += '\n' + seq_block
        kqc = os.path.join(kd, '%s_%s.qc' % (kname, name))
        with open(kqc, 'w', newline='\n') as fh:
            fh.write(qc)
        written.append(kqc)
        log("  kit: %s (%d bones%s) -> models/%s.mdl" % (", ".join(f for _, f in kseqs), len(nodes),
                                                          ", sticks" if sides else "", kit_model))
    # ---- guitar prop animation + QC
    guitar_model = None
    if g_info is not None:
        gd = g_info['dir']; gname = g_info['folder'].lower()
        gseqs = []
        for k, (a, b) in enumerate(parts):
            smd = '%s_%s%s.smd' % (gname, name, suffix(k))
            _smd_write(os.path.join(gd, smd), list(g_info['nodes']), gsamples[a:b])
            written.append(os.path.join(gd, smd))
            gseqs.append((seq + suffix(k), smd))
        with open(g_info['qc']) as fh:
            qc = fh.read()
        guitar_model = 'tbrb/%s_%s' % (gname, name)
        qc = re.sub(r'(?m)^\s*\$staticprop\b.*$', '', qc)                       # it has to animate
        qc = re.sub(r'(?m)^(\s*\$origin\s+\S+\s+\S+\s+\S+)\s+\S+', r'\1', qc)       # no extra yaw
        qc = re.sub(r'\$modelname\s+"[^"]*"', '$modelname "%s.mdl"' % guitar_model, qc, count=1)
        qc = qc.replace('// Created by Crowbar', '// %s (%s) + %s - exported by tbrb_clip_importer, from Crowbar'
                        % (g_info['folder'], g_info['inst'], label), 1)
        seq_block = ''.join('$sequence "%s" {\n\t"%s"\n\tfadein 0.2\n\tfadeout 0.2\n\tfps %d\n}\n\n'
                            % (q, f, fps) for q, f in gseqs)
        if '$collisionmodel' in qc:
            qc = qc.replace('$collisionmodel', seq_block + '$collisionmodel', 1)
        else:
            qc += '\n' + seq_block
        gqc = os.path.join(gd, '%s_%s.qc' % (gname, name))
        with open(gqc, 'w', newline='\n') as fh:
            fh.write(qc)
        written.append(gqc)
        log("  guitar: %s (%s, %d bones) -> models/%s.mdl" % (", ".join(f for _, f in gseqs), g_info['inst'],
                                                            len(g_info['nodes']), guitar_model))
    # ---- ActMod / GMod addon files
    addon = bpy.path.abspath(s.addon_dir).strip() if s.addon_dir else ''
    if addon:
        def put(rel, text, binary=False, overwrite=True):
            p = os.path.join(addon, *rel.split('/'))
            if os.path.exists(p) and not overwrite:
                log("  kept your %s (overwrite is off)" % rel); return
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb' if binary else 'w', **({} if binary else {'newline': '\n'})) as fh:
                fh.write(text)
            written.append(p)
        emote = (s.emote_id or name.replace('_', '')).strip()
        fem = 'f' if s.female else 'm'
        ids = [emote + ('' if k == 0 else str(k + 1)) for k in range(len(parts))]
        chain = ''.join('TBRB_CHAIN[%s] = %s\n' % (_lua_q(seq + suffix(k)), _lua_q(ids[k + 1]))
                        for k in range(len(parts) - 1))
        put('lua/autorun/tbrb_%s.lua' % name,
            '-- TBRB %s: load the animations into wOS DynaBase (written by tbrb_clip_importer)\n'
            'hook.Add("PreLoadAnimations", "DynaBase.tbrb_%s", function(gender)\n'
            '    if gender == WOS_DYNABASE.FEMALE then\n        IncludeModel("models/player/tbrb/%s_%s.mdl")\n'
            '    else\n        IncludeModel("models/player/tbrb/%s_%s.mdl")\n    end\nend)\n'
            % (label, name, name, fem, name, 'm' if s.male else 'f')
            + ('\n-- part N hands over to part N+1 when it ends (tbrb_chain.lua)\nTBRB_CHAIN = TBRB_CHAIN or {}\n' + chain
               if chain else '')
            + ('\n-- the guitar prop\'s skin (tbrb_kit_sync.lua)\nTBRB_SKIN = TBRB_SKIN or {}\nTBRB_SKIN["models/%s.mdl"] = %d\n'
               % (guitar_model, g_skin) if guitar_model and g_skin else ''))
        put('lua/autorun/client/tbrb_kit_sync.lua', _KIT_SYNC_LUA)
        if chain:
            put('lua/autorun/server/tbrb_chain.lua', _CHAIN_LUA)
        snd = s.sound.strip()
        delay = 0.0
        au = _audio_start(scene)
        if au:
            delay = max(0.0, (au[0] - fs) / src_fps)
            if not snd and au[1]:
                snd = au[1]
        # later parts: their own cut of the song (ActMod stops an emote's sound when the next emote starts)
        part_snd = [snd]
        for k, (a, b) in enumerate(parts[1:], 1):
            ps = ''
            if snd and au:
                base = os.path.splitext(snd)[0]
                ps = '%s_%d.mp3' % (base, k + 1)
                if _mixdown(context, scene, fs + a, fs + b - 1, os.path.join(addon, 'sound', ps), log):
                    written.append(os.path.join(addon, 'sound', ps))
                else:
                    ps = ''
            part_snd.append(ps)
        props = [p for p in (kit_model, guitar_model) if p]
        models = ''
        if props:
            models = ('        ,Models = {\n' + ''.join(
                '            [%d] = {\n                Model = "models/%s.mdl"\n'
                '                ,Vector = {0, 0, 0}   -- {forward, right, up} nudge\n            }%s\n'
                % (i + 1, p, ',' if i + 1 < len(props) else '') for i, p in enumerate(props)) + '        }\n')
        menu = s.display_name or "%s - %s" % (song.replace('_', ' ').title(), member.capitalize())
        entries = []
        for k in range(len(parts)):
            sd = part_snd[k]
            sounds = ('        ,Sounds = {\n            Start = { Sound = %s ,Delay = %.2f }\n        }\n'
                      % (_lua_q(sd), delay if k == 0 else 0.0) if sd else '')
            entries.append(
                '    [%s] = {\n        Config = {\n            Anim = %s\n            ,Name = %s\n'
                '            ,CList = {\n                Title = %s\n                ,Icon = "background/cloud_blur02.png"\n'
                '                ,Background = "background/studio02.png"\n                ,BColor = Color(10, 10, 10, 120)\n'
                '            }\n            ,class = 5\n            ,isNew = true\n        }\n'
                '        ,About = { Author = %s ,S64 = %s ,Version = "1" }\n'
                '        ,Camera = { Follow = false ,Transition = 1.5 }\n%s%s'
                '        ,Coop = { Sync = true ,MaxDist = 400 }\n    }'
                % (_lua_q(ids[k]), _lua_q(seq + suffix(k)), _lua_q(menu if k == 0 else '%s (part %d)' % (menu, k + 1)),
                   _lua_q(s.category), _lua_q(s.author), _lua_q(s.steam64), sounds, models))
        put('lua/actmod/am_animc/%s.lua' % emote, 'return{\n' + ',\n'.join(entries) + '\n}\n',
            overwrite=s.overwrite_lua)
        if kit_info and kit_info['sticks']:
            col = _stick_colour(next(iter(kit_info['sticks'].values())))
            put('materials/models/tbrb/tbrb_drumstick.vmt',
                '"VertexLitGeneric"\n{\n\t"$basetexture" "models/tbrb/tbrb_drumstick"\n}\n')
            put('materials/models/tbrb/tbrb_drumstick.vtf', _vtf_solid(col), binary=True)
        log("  ActMod: emote%s %s (icons: materials/actmod/cumact/<ID>.png), sound %s, delay %.2f s"
            % ('s' if len(ids) > 1 else '', ", ".join(ids), " / ".join(x or 'none' for x in part_snd), delay))
    return written


class TBRBGmodSettings(bpy.types.PropertyGroup):
    rig: bpy.props.PointerProperty(name="Character", type=bpy.types.Object,
                                   poll=lambda self, o: o.type == 'ARMATURE' and 'bone_pelvis.mesh' in o.data.bones,
                                   description="The TBRB rig to export (the live one: IK, mocap and staging are "
                                               "evaluated while sampling)")
    name: StringProperty(name="Name", default="",
                         description="File / sequence name, e.g. ringo_something (empty: <member>_<song> from the "
                                     "rig's action)")
    display_name: StringProperty(name="Menu name", default="", description="Name in ActMod's menu (empty: Song - Member)")
    emote_id: StringProperty(name="Emote ID", default="",
                             description="ActMod ID (and icon name: materials/actmod/cumact/<ID>.png). Empty: the name "
                                         "without underscores")
    male: BoolProperty(name="Male", default=True)
    female: BoolProperty(name="Female", default=True)
    lean: BoolProperty(name="Match spine lean", default=True)
    kit: bpy.props.EnumProperty(name="Drum kit prop",
                                items=[('NONE', "None", "No kit")] +
                                      [(k, v[2], "%s (%s.mdl)" % (v[2], v[1])) for k, v in GMOD_KITS.items()],
                                default='NONE')
    kit_rig: bpy.props.PointerProperty(name="Kit rig", type=bpy.types.Object,
                                       poll=lambda self, o: o.type == 'ARMATURE' and 'bone_drumbase.mesh' in o.data.bones)
    sticks: BoolProperty(name="Sticks", default=True, description="Put his sticks in the kit model (animated bones)")
    guitar: BoolProperty(name="Guitar / bass prop", default=False,
                         description="Animate his guitar prop (decompiled in <export>/guitar/<folder>) to follow him")
    guitar_rig: bpy.props.PointerProperty(name="Guitar rig", type=bpy.types.Object,
                                          poll=lambda self, o: o.type == 'ARMATURE' and 'bone_guitar.mesh' in o.data.bones)
    guitar_skin: bpy.props.IntProperty(name="Skin", default=-1, min=-1, max=31,
        description="Prop skin to use (-1: from the instrument, e.g. the painted / stripped J160E)")
    guitar_prop: StringProperty(name="Prop folder", default="",
                                description="Folder under <export>/guitar with the prop's Crowbar decompile "
                                            "(empty: from the instrument, e.g. guitar_rh_gibson62j160 -> gibson_160)")
    use_scene_range: BoolProperty(name="Scene frame range", default=True)
    frame_start: IntProperty(name="Start", default=1)
    frame_end: IntProperty(name="End", default=250)
    export_dir: StringProperty(name="Export folder", subtype='DIR_PATH', default=GMOD_DEFAULT_EXPORT,
                               description="anims/ and drum/<kit>/ (with the Crowbar decompiles) go here")
    addon_dir: StringProperty(name="GMod addon", subtype='DIR_PATH', default="",
                              description="Your addon folder (garrysmod/addons/<name>): the Lua and the stick material "
                                          "are written there. Empty: skip")
    sound: StringProperty(name="Sound", default="", description="Sound file in the addon's sound/ (empty: the song in "
                                                                "the sequencer)")
    category: StringProperty(name="Category", default="The Beatles Rock Band Animations")
    author: StringProperty(name="Author", default="Dedkiddd")
    steam64: StringProperty(name="Steam64", default="")
    overwrite_lua: BoolProperty(name="Overwrite emote Lua", default=False,
                                description="Replace an existing lua/actmod/am_animc/<ID>.lua (off: keep your edits)")


class OBJECT_OT_tbrb_gmod_export(bpy.types.Operator):
    """Export the TBRB animation for GMod / ActMod: ValveBiped SMDs + QCs (male / female), the drum kit prop's
    animation with his sticks, and the ActMod Lua - ready to compile with Crowbar"""
    bl_idname = "object.tbrb_gmod_export"
    bl_label = "Export to GMod"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        s = context.scene.tbrb_gmod
        return s.rig is not None and (s.male or s.female)

    def execute(self, context):
        msgs = []

        def log(m):
            print("[TBRB gmod] " + m); msgs.append(m)
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        try:
            files = gmod_export(context, context.scene.tbrb_gmod, log)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self.report({'INFO'}, "GMod export: %d files written (see the console for details)" % len(files))
        return {'FINISHED'}


class OBJECT_OT_tbrb_gmod_pick(bpy.types.Operator):
    """Fill the character / kit from the active object and the scene"""
    bl_idname = "object.tbrb_gmod_pick"
    bl_label = "Use Active Rig"

    def execute(self, context):
        s = context.scene.tbrb_gmod
        a = context.active_object
        if a and a.type == 'ARMATURE' and 'bone_pelvis.mesh' in a.data.bones:
            s.rig = a
        if s.rig:
            g = _guitar_of(s.rig)
            if g:
                s.guitar_rig = g; s.guitar = True
                s.guitar_prop = GMOD_GUITARS.get(str(g.get('tbrb_instrument', '')), s.guitar_prop)
                if find_kit(s.rig) is None:
                    s.kit = 'NONE'
            k = find_kit(s.rig)
            if k:
                s.kit_rig = k
                inst = str(k.get('tbrb_instrument', k.name)).lower()
                match = next((e for e, v in GMOD_KITS.items() if v[0].lower().replace('kit', '') in inst), None)
                if match:
                    s.kit = match
                elif s.kit == 'NONE':
                    s.kit = 'ROOFTOP'
        return {'FINISHED'}


class VIEW3D_PT_tbrb_gmod(bpy.types.Panel):
    bl_label = "GMod Export (ActMod)"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "TBRB"

    def draw(self, context):
        s = context.scene.tbrb_gmod
        L = self.layout
        r = L.row(align=True)
        r.prop(s, 'rig')
        r.operator(OBJECT_OT_tbrb_gmod_pick.bl_idname, text="", icon='EYEDROPPER')
        L.prop(s, 'name')
        r = L.row(align=True)
        r.prop(s, 'male', toggle=True); r.prop(s, 'female', toggle=True)
        L.prop(s, 'lean')
        b = L.box()
        b.prop(s, 'kit')
        if s.kit != 'NONE':
            b.prop(s, 'kit_rig')
            b.prop(s, 'sticks')
        b = L.box()
        b.prop(s, 'guitar')
        if s.guitar:
            b.prop(s, 'guitar_rig')
            b.prop(s, 'guitar_prop')
            b.prop(s, 'guitar_skin')
        b = L.box()
        b.prop(s, 'use_scene_range')
        if not s.use_scene_range:
            r = b.row(align=True); r.prop(s, 'frame_start'); r.prop(s, 'frame_end')
        sc = context.scene
        fs, fe = (sc.frame_start, sc.frame_end) if s.use_scene_range else (s.frame_start, s.frame_end)
        nf = fe - fs + 1
        if nf > GMOD_MAX_FRAMES:
            np_ = -(-nf // GMOD_MAX_FRAMES)
            b.label(text="%d frames: %d parts of up to 5000 (chained)" % (nf, np_), icon='INFO')
        L.prop(s, 'export_dir')
        b = L.box()
        b.label(text="ActMod")
        b.prop(s, 'addon_dir')
        b.prop(s, 'display_name'); b.prop(s, 'emote_id'); b.prop(s, 'sound')
        b.prop(s, 'category'); b.prop(s, 'author'); b.prop(s, 'overwrite_lua')
        L.operator(OBJECT_OT_tbrb_gmod_export.bl_idname, icon='EXPORT')


# ---------------------------------------------------------------- GMod playermodel (ValveBiped) from a band-imported Beatle
# The game's skeleton, weights, meshes and textures, re-rigged onto ValveBiped bone names / axes (the same bone map and
# axis corrections the ActMod retarget uses), so GMod's player animations drive it. Other bones (face, twist, hair,
# outfit) are kept under their mapped parents. Physics: one box per main bone + joint limits (a ragdoll).
PM_PHYS = ['Pelvis', 'Spine2', 'Head1', 'L_UpperArm', 'L_Forearm', 'L_Hand', 'R_UpperArm', 'R_Forearm',
           'R_Hand', 'L_Thigh', 'L_Calf', 'L_Foot', 'R_Thigh', 'R_Calf', 'R_Foot']
PM_JOINTS = {   # $jointconstrain x / y / z limits (degrees), close to the stock HL2 humans; no axis fully locked
    'Spine2': ((-25, 25), (-20, 25), (-35, 35)),
    'Head1': ((-40, 40), (-30, 45), (-45, 45)),
    'UpperArm': ((-50, 50), (-70, 60), (-90, 40)), 'Forearm': ((-10, 10), (-8, 8), (-120, 5)),
    'Hand': ((-40, 40), (-15, 15), (-60, 60)), 'Thigh': ((-20, 20), (-15, 15), (-100, 25)),
    'Calf': ((-6, 6), (-6, 6), (-5, 120)), 'Foot': ((-15, 15), (-10, 10), (-30, 30))}
PM_TWIST = {'L-upperTwist1': 'L_UpperArm', 'L-upperTwist2': 'L_UpperArm', 'R-upperTwist1': 'R_UpperArm',
            'R-upperTwist2': 'R_UpperArm', 'L-foreTwist1': 'L_Forearm', 'L-foreTwist2': 'L_Forearm',
            'R-foreTwist1': 'R_Forearm', 'R-foreTwist2': 'R_Forearm'}   # the game hangs these off the parent joint
PM_NECK_GAP = 3.3     # inches from ValveBiped's Spine4 to Neck1 (stock); Spine4 sits that far below his neck
PM_MASS = 85.0
PM_ERA = ['cavern', 'sullivan', 'shea', 'budokan', 'revolver', 'straw', 'sgtpepper', 'love', 'walrus', 'yellow',
          'sixtyeight', 'sixtynine', 'silhouette', 'rooftop']     # outfit order, Cavern to the Rooftop
PM_HAIR = re.compile(r'hair|sideburn|moustache|mustache|beard')


def _pm_outfit_key(of):
    base = re.sub(r'(_alt|_hdp|\d+)', '', of)
    era = next((i for i, e in enumerate(PM_ERA) if base.startswith(e)), len(PM_ERA))
    num = int(re.search(r'\d+', of).group()) if re.search(r'\d+', of) else 0
    return (era, num, '_alt' in of, '_hdp' in of, of)


PM_USER_PROPORTIONS = True    # the QC uses the user's own reference.smd / proportions.smd (made in an old Blender)
PM_MAX_MATS = 62          # studiomdl: 64 materials per model at most
PM_ADDON = r"D:\Steam\steamapps\common\GarrysMod\garrysmod\addons\tbrb_beatles_playermodels"
PM_GAME = r"D:\Steam\steamapps\common\GarrysMod\garrysmod"
PM_INCLUDES = ("m_anm.mdl", "m_shd.mdl", "m_pst.mdl", "m_ss.mdl")


def _pm_name(s):
    s = re.sub(r'\.(mat|tex|mesh)$', '', s.lower())
    return re.sub(r'[^a-z0-9_]+', '_', s).strip('_') or 'mat'


def _pm_skeleton(arm, used):
    """[(out name, parent index, armature-space rest matrix)], {TBRB bone: out index}"""
    B = arm.data.bones
    C = _vb_corrections(arm, _vb_skel('M'))
    vb_parent = {VB_PRE + n: (VB_PRE + p if p else None) for n, p, _ in VB_SKEL_M}
    t2v = {}
    for v, (t, _) in C.items():
        if v == VB_PRE + 'Spine4':
            continue                          # spine3 is Spine2; Spine4 is placed up the chest (below)
        t2v.setdefault(t, v)
    keep = set(used) | set(t2v)
    for b in list(B):
        if b.name in used:
            p = b.parent
            while p is not None:
                keep.add(p.name); p = p.parent
    out, idx = [], {}

    def add(name, parent, M):
        out.append((name, parent, M)); return len(out) - 1
    # ValveBiped chain first, in VB order
    for n, p, _ in VB_SKEL_M:
        v = VB_PRE + n
        if v == VB_PRE + 'Spine4' and v in C and 'bone_neck.mesh' in B:
            t = C[v][0]
            a, b = B[t].head_local, B['bone_neck.mesh'].head_local
            d = (b - a).length
            pos = a + (b - a).normalized() * max(d * 0.35, d - PM_NECK_GAP)
            M = Matrix.Translation(pos) @ (B[t].matrix_local.to_3x3() @ C[v][1]).to_4x4()
        elif v in C:
            t = C[v][0]
            M = Matrix.Translation(B[t].head_local) @ (B[t].matrix_local.to_3x3() @ C[v][1]).to_4x4()
        else:
            continue
        par = vb_parent[v]
        while par is not None and par not in idx:
            par = vb_parent.get(par)
        idx[v] = add(v, idx[par] if par else -1, M)
    for t, v in t2v.items():
        if v in idx:
            idx[t] = idx[v]
    # every other kept bone, parents first
    def walk(b):
        if b.name in keep and b.name not in idx:
            p = b.parent
            while p is not None and p.name not in idx:
                p = p.parent
            pi = idx[p.name] if p is not None else idx.get(VB_PRE + 'Pelvis', -1)
            tw = PM_TWIST.get(b.name[5:-5] if b.name.startswith('bone_') else b.name)
            if tw and VB_PRE + tw in idx:
                pi = idx[VB_PRE + tw]
            nm = b.name[:-5] if b.name.endswith('.mesh') else b.name
            idx[b.name] = add(nm, pi, b.matrix_local.copy())
        for c in b.children:
            walk(c)
    for b in B:
        if b.parent is None:
            walk(b)
    return out, idx


def _pm_meshes(arm):
    obs = []
    for o in arm.children_recursive:
        if o.type != 'MESH' or o.hide_render or o.hide_get():
            continue
        n = o.name.lower()
        if re.search(r'_lod0[1-9]|shadow|^blend_', n):
            continue
        obs.append(o)
    return obs


def _pm_tris(arm, obs, idx, turn):
    """[(material, [(bone, pos, normal, uv, [(bone, w)])])] in the exporter's space (rest pose)"""
    Ai = arm.matrix_world.inverted()
    dg = bpy.context.evaluated_depsgraph_get()
    tris = []
    for o in obs:
        me = o.data
        M = turn @ Ai @ o.matrix_world
        N = M.to_3x3().inverted().transposed()
        groups = {g.index: g.name for g in o.vertex_groups}
        rigid = o.parent_bone if o.parent_type == 'BONE' and o.parent_bone in idx else None
        me.calc_loop_triangles()
        uv = me.uv_layers.active.data if me.uv_layers.active else None
        try:
            cn = [Vector(c.vector) for c in me.corner_normals]
        except AttributeError:
            cn = None
        vw = []
        for v in me.vertices:
            ws = [(idx[groups[g.group]], g.weight) for g in v.groups
                  if g.weight > 1e-4 and g.group in groups and groups[g.group] in idx]
            if not ws:
                ws = [(idx[rigid], 1.0)] if rigid else [(idx.get(o.parent_bone) or 0, 1.0)]
            acc = {}
            for b_, w in ws:
                acc[b_] = acc.get(b_, 0.0) + w
            ws = sorted(acc.items(), key=lambda x: -x[1])[:3]
            s = sum(w for _, w in ws) or 1.0
            vw.append([(b_, w / s) for b_, w in ws])
        for t in me.loop_triangles:
            mat = o.material_slots[t.material_index].material if t.material_index < len(o.material_slots) else None
            mn = _pm_name(mat.name if mat else o.name)
            vs = []
            for li, vi in zip(t.loops, t.vertices):
                p = M @ me.vertices[vi].co
                nr = (N @ (cn[li] if cn else me.vertices[vi].normal)).normalized()
                u = tuple(uv[li].uv) if uv else (0.0, 0.0)
                vs.append((vw[vi][0][0], p, nr, u, vw[vi]))
            tris.append((mn, mat, vs))
    return tris


def _pm_split_chest(bones, tris, band=2.5):
    """spine3's skin goes to Spine2 below the new Spine4 joint and to Spine4 above it (blended over `band`)"""
    names = [b[0] for b in bones]
    if VB_PRE + 'Spine2' not in names or VB_PRE + 'Spine4' not in names or VB_PRE + 'Neck1' not in names:
        return
    i2, i4 = names.index(VB_PRE + 'Spine2'), names.index(VB_PRE + 'Spine4')
    p4 = bones[i4][2].translation
    ax = (bones[names.index(VB_PRE + 'Neck1')][2].translation - bones[i2][2].translation).normalized()
    for _, _, vs in tris:
        for k, (b_, p, nr, u, ws) in enumerate(vs):
            if not any(b == i2 for b, _ in ws):
                continue
            t = max(0.0, min(1.0, ((p - p4).dot(ax) + band) / (2 * band)))
            acc = {}
            for b, w in ws:
                if b == i2:
                    acc[i2] = acc.get(i2, 0.0) + w * (1 - t); acc[i4] = acc.get(i4, 0.0) + w * t
                else:
                    acc[b] = acc.get(b, 0.0) + w
            nw = sorted(((b, w) for b, w in acc.items() if w > 1e-4), key=lambda x: -x[1])[:3]
            sm = sum(w for _, w in nw) or 1.0
            nw = [(b, w / sm) for b, w in nw]
            vs[k] = (nw[0][0], p, nr, u, nw)


def _pm_skel_smd(path, bones, locs=None, ref=None):
    """skeleton-only SMD (one frame); locs: {bone index: local translation} overrides"""
    with open(path, 'w', newline='\n') as fh:
        w = fh.write
        w("version 1\nnodes\n")
        for i, (n, p, _) in enumerate(bones):
            w('  %d "%s" %d\n' % (i, n, p))
        w("end\nskeleton\n  time 0\n")
        for i, (n, p, M) in enumerate(bones):
            L = M if p < 0 else bones[p][2].inverted() @ M
            if ref and i in ref:
                L = ref[i]
            tr = (locs or {}).get(i, L.translation); e = L.to_3x3().normalized().to_euler('XYZ')
            w("    %d %.6f %.6f %.6f %.6f %.6f %.6f\n" % (i, tr[0], tr[1], tr[2], e.x, e.y, e.z))
        w("end\n")


def _pm_stock_locs(bones):
    """the stock ValveBiped (male) local offsets for our ValveBiped bones - the proportion trick's reference: GMod's
    animations carry stock bone lengths, and the trick adds (ours - stock) back so he keeps his own"""
    stock = {VB_PRE + n: Vector(v[:3]) for n, _, v in VB_SKEL_M}
    return {i: stock[n] for i, (n, p, _) in enumerate(bones) if n in stock and p >= 0}


def _pm_smd(path, bones, tris, mats_only=False):
    with open(path, 'w', newline='\n') as fh:
        w = fh.write
        w("version 1\nnodes\n")
        for i, (n, p, _) in enumerate(bones):
            w('  %d "%s" %d\n' % (i, n, p))
        w("end\nskeleton\n  time 0\n")
        for i, (n, p, M) in enumerate(bones):
            L = M if p < 0 else bones[p][2].inverted() @ M
            tr = L.translation; e = L.to_3x3().normalized().to_euler('XYZ')
            w("    %d %.6f %.6f %.6f %.6f %.6f %.6f\n" % (i, tr.x, tr.y, tr.z, e.x, e.y, e.z))
        w("end\ntriangles\n")
        for mn, _, vs in tris:
            w(mn + "\n")
            for b_, p, nr, u, ws in vs:
                w("  %d %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.6f %d %s\n" % (
                    b_, p.x, p.y, p.z, nr.x, nr.y, nr.z, u[0], u[1], len(ws),
                    ' '.join('%d %.6f' % x for x in ws)))
        w("end\n")


def _pm_phys(bones, tris):
    """one oriented box per physics bone, from the vertices that bone (or a non-physics child) mostly carries"""
    names = [b[0] for b in bones]
    phys = {names.index(VB_PRE + n): n for n in PM_PHYS if VB_PRE + n in names}
    owner = {}
    for i, (n, p, _) in enumerate(bones):
        j = i
        while j >= 0 and j not in phys:
            j = bones[j][1]
        owner[i] = j
    pts = {i: [] for i in phys}
    for _, _, vs in tris:
        for b_, p, nr, u, ws in vs:
            o = owner.get(ws[0][0], -1)
            if o in pts and ws[0][1] > 0.6:
                pts[o].append(p)
    boxes = []
    for i, n in phys.items():
        P = pts[i]
        if len(P) < 8:
            continue
        Mi = bones[i][2].inverted()
        L = [Mi @ p for p in P]
        lo = Vector([min(v[k] for v in L) for k in range(3)]); hi = Vector([max(v[k] for v in L) for k in range(3)])
        kids = [j for j, b in enumerate(bones) if b[1] == i and b[0].startswith(VB_PRE)]
        short = n.split('_', 1)[-1]
        if short in ('UpperArm', 'Forearm', 'Thigh', 'Calf') and kids:
            Lb = max((bones[j][2].translation - bones[i][2].translation).length for j in kids)
            lo.x = max(lo.x, 0.08 * Lb); hi.x = min(hi.x, 0.92 * Lb)
        elif short == 'Pelvis':
            hi = Vector((min(hi.x, hi.x), hi.y, hi.z))
        c = (lo + hi) / 2; h = (hi - lo) / 2 * (0.8 if short in ('Pelvis', 'Spine2') else 0.85)
        h = Vector([max(x, 0.8) for x in h])
        corners = [bones[i][2] @ (c + Vector((sx * h.x, sy * h.y, sz * h.z)))
                   for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        vs_all = []
        for f in faces:
            for tri in ((f[0], f[1], f[2]), (f[0], f[2], f[3])):
                a, b, cc = (corners[k] for k in tri)
                nr = (b - a).cross(cc - a).normalized()
                vs_all.append(('phys', None, [(i, corners[k], nr, (0.0, 0.0), [(i, 1.0)]) for k in tri]))
        boxes += vs_all
    used = sorted({vs[0][0] for _, _, vs in boxes})
    return boxes, [names[i] for i in used]


def _pm_images(mat):
    out = {}
    if not mat or not mat.node_tree:
        return out
    for nd in mat.node_tree.nodes:
        if nd.type != 'TEX_IMAGE' or nd.image is None:
            continue
        nm = nd.image.name.lower()
        role = 'normal' if 'norm' in nm else 'spec' if 'spec' in nm else 'diffuse'
        if role == 'diffuse':
            for l in nd.outputs[0].links:
                if 'Normal' in l.to_node.bl_idname or l.to_socket.name == 'Normal':
                    role = 'normal'
        out.setdefault(role, nd.image)
    return out


def _vtf_image(img, normal=False):
    """uncompressed BGRA8888 VTF 7.2 with mipmaps (top-down), from a Blender image"""
    import numpy as np
    w, h = img.size
    if w == 0 or h == 0:
        return None
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    a = px.reshape(h, w, 4)[::-1]
    if not normal and img.colorspace_settings.name != 'Non-Color' and not img.is_float:
        pass                                   # pixels are already the file's stored (sRGB) values
    P2 = lambda n: 1 << max(0, (n - 1).bit_length())
    W, H = min(P2(w), 2048), min(P2(h), 2048)
    if (W, H) != (w, h):
        ys = (np.arange(H) * h // H); xs = (np.arange(W) * w // W)
        a = a[ys][:, xs]
    has_alpha = bool((a[..., 3] < 0.99).any())
    levels = [a]
    while levels[-1].shape[0] > 1 or levels[-1].shape[1] > 1:
        m = levels[-1]
        hh, ww = max(1, m.shape[0] // 2), max(1, m.shape[1] // 2)
        m = m[:hh * 2 if m.shape[0] > 1 else 1, :ww * 2 if m.shape[1] > 1 else 1]
        m = m.reshape(hh, m.shape[0] // hh, ww, m.shape[1] // ww, 4).mean(axis=(1, 3))
        levels.append(m)
    flags = 0x4 | 0x8                          # trilinear, anisotropic
    if normal:
        flags |= 0x80
    if has_alpha:
        flags |= 0x2000
    hdr = struct.pack("<4sII I HH I HH 4x 3f 4x f I B I BB H", b"VTF\0", 7, 2, 80, W, H, flags, 1, 0,
                      0.5, 0.5, 0.5, 1.0, 12, len(levels), 0xFFFFFFFF, 0, 0, 1).ljust(80, b"\0")
    body = []
    for m in reversed(levels):
        q = (np.clip(m, 0, 1) * 255 + 0.5).astype(np.uint8)
        body.append(q[..., [2, 1, 0, 3]].tobytes())
    return hdr + b''.join(body), has_alpha


PM_EYE_CUBE = 'models/fyk/beatlesrockband/beatles/shared/eye_cubetex'
PM_EYE_CUBE_SRC = os.path.join(PM_GAME, 'addons', 'the_beatles_rockband_prop_pack', 'materials', 'models', 'fyk',
                               'beatlesrockband', 'shared', 'eye_cubetex.vtf')


def _pm_eye_cubemap(mat_dir):
    """the prop pack's eye cubemap, copied into this addon (models/fyk/beatlesrockband/beatles/shared)"""
    import shutil
    dst = os.path.join(os.path.dirname(mat_dir), 'shared', 'eye_cubetex.vtf')
    if not os.path.exists(dst) and os.path.exists(PM_EYE_CUBE_SRC):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(PM_EYE_CUBE_SRC, dst)
    return os.path.exists(dst)


PM_MAT_RECORD = None       # when a dict: VMT name -> the Blender material it was written from (for VMT patches)


def _lin2srgb(c):
    c = max(0.0, float(c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _pm_colour_lines(mat, imgs):
    """VMT lines for what the game material gives without a texture: its colour ($color2, the game's sRGB value as
    {r g b}), specular colour and power (phong tint / boost / exponent), a see-through colour (lenses: $translucent +
    $alpha) and an always-on rim (Ringo's rings). Only for materials with no diffuse texture - a textured material's
    look is its texture."""
    if 'diffuse' in imgs or not mat or not mat.node_tree:
        return []
    g = next((n for n in mat.node_tree.nodes if n.type == 'GROUP' and n.node_tree and 'Milo' in n.node_tree.name), None)

    def inp(name, default=None):
        if g is None or name not in g.inputs:
            return default
        v = g.inputs[name].default_value
        try:
            return tuple(v)
        except TypeError:
            return v
    col = inp('Material Color')
    if col is None:
        col = tuple(mat.diffuse_color)
    a = inp('Material Alpha', col[3] if len(col) > 3 else 1.0)
    out = ['\t"$color2" "{%d %d %d}"\n' % tuple(int(round(min(1.0, _lin2srgb(c)) * 255)) for c in col[:3])]
    spec = inp('Specular Color'); pw = inp('Specular Power')
    if spec is not None and max(spec[:3]) > 0.004:
        boost = max(spec[:3])
        tint = [c / boost for c in spec[:3]]
        out.append('\t"$phong" "1"\n\t"$phongboost" "%.3g"\n\t"$phongexponent" "%.3g"\n\t"$phongtint" "[%.3f %.3f %.3f]"\n'
                   '\t"$phongfresnelranges" "[0.5 0.75 1]"\n' % (min(boost * 2.0, 6.0), max(1.0, float(pw or 10)),
                                                                tint[0], tint[1], tint[2]))
        if 'normal' not in imgs:
            out.append('\t"$bumpmap" "dev/bump_normal"\n')         # VertexLitGeneric phong needs a bump map
    if a is not None and a < 0.99:
        out.append('\t"$translucent" "1"\n\t"$alpha" "%.3g"\n' % max(0.05, a))
    if (inp('Rim Always Show', 0.0) or 0.0) > 0.5:
        rp = inp('Rim Power', 4.0) or 4.0
        if not any('"$phong"' in x for x in out):       # Source's rim light only works with phong on
            out.append('\t"$phong" "1"\n\t"$phongboost" "0.2"\n\t"$phongexponent" "10"\n')
            if 'normal' not in imgs:
                out.append('\t"$bumpmap" "dev/bump_normal"\n')
        out.append('\t"$rimlight" "1"\n\t"$rimlightexponent" "%.3g"\n\t"$rimlightboost" "1"\n' % rp)
    return out


def _pm_materials(tris, mat_dir, cd, log):
    os.makedirs(mat_dir, exist_ok=True)
    done = {}
    locked = []
    vtfs, kc = {}, {}          # texture content -> VTF already written (shared normal / spec maps, the same boots ...)
    for mn, mat, _ in tris:
        if mn in done or mn == 'phys':
            continue
        imgs = _pm_images(mat)
        lines = ['"VertexLitGeneric"\n{\n']
        alpha = False
        KEYS = {'diffuse': '$basetexture', 'normal': '$bumpmap', 'spec': '$phongexponenttexture'}
        for role, suf in (('diffuse', ''), ('normal', '_n'), ('spec', '_s')):
            img = imgs.get(role)
            if img is None:
                continue
            key = (role, _pm_img_key(img, kc))
            if key in vtfs:
                tex, al = vtfs[key]
                lines.append('\t"%s" "%s/%s"\n' % (KEYS[role], cd, tex))
                if role == 'diffuse':
                    alpha = al
                continue
            try:
                r = _vtf_image(img, role == 'normal')
            except Exception as e:
                log("  texture %s failed (%s)" % (img.name, e)); r = None
            if not r:
                continue
            data, al = r
            try:
                with open(os.path.join(mat_dir, mn + suf + '.vtf'), 'wb') as fh:
                    fh.write(data)
            except PermissionError:
                locked.append(mn + suf + '.vtf')     # GMod has it open: keep the one already there
            vtfs[key] = (mn + suf, al)
            lines.append('\t"%s" "%s/%s%s"\n' % (KEYS[role], cd, mn, suf))
            if role == 'diffuse':
                alpha = al
        eye = 'eye' in mn and 'brow' not in mn and 'lash' not in mn
        cl = [] if eye else _pm_colour_lines(mat, imgs)
        if PM_MAT_RECORD is not None:
            PM_MAT_RECORD[mn] = cl
        if cl:
            if any('$phong"' in x for x in cl):            # the game's own specular instead of the generic phong
                lines += cl
                cl = None
        if eye:
            lines.append('\t"$bumpmap" "dev/bump_normal"\n\t"$phong" "1"\n\t"$phongboost" "4"\n\t"$phongexponent" "60"\n'
                         '\t"$phongfresnelranges" "[1 1 1]"\n')
            if _pm_eye_cubemap(mat_dir):      # game reflect.mat: eye_cubetex added at full strength
                lines.append('\t"$envmap" "%s"\n\t"$envmaptint" "[1 1 1]"\n\t"$envmaplightscale" "1"\n' % PM_EYE_CUBE)
        elif cl is None:
            pass                                                   # phong from the game's specular (above)
        elif 'normal' in imgs or 'spec' in imgs:
            lines.append('\t"$phong" "1"\n\t"$phongboost" "0.4"\n\t"$phongfresnelranges" "[0.2 0.6 1]"\n')
            if 'spec' not in imgs:
                lines.append('\t"$phongexponent" "18"\n')       # no game spec map to drive it
        if cl:
            lines += cl
        lines.append('\t"$ambientocclusion" "1"\n\t"$nocull" "1"\n}\n')   # alpha is left to the user
        try:
            with open(os.path.join(mat_dir, mn + '.vmt'), 'w', newline='\n') as fh:
                fh.write(''.join(lines))
        except PermissionError:
            locked.append(mn + '.vmt')
        done[mn] = bool(imgs)
    if locked:
        log("  %d texture file(s) in use by GMod were kept as they are (close GMod to rewrite them)" % len(locked))
    untex = [k for k, v in done.items() if not v]
    log("  materials: %d (%d without a texture: %s)" % (len(done), len(untex), ', '.join(untex[:8]) or '-'))
    return list(done)


def export_playermodel(context, arm, member, outfit, src_root, addon_dir, log):
    """write modelsrc (ref / phys SMD + QC), the materials and the player_manager Lua; returns the QC path"""
    name = '%s_%s' % (member, _pm_name(outfit or 'default'))
    rel = 'player/fyk/beatlesrockband/beatles/%s' % name
    cd = 'models/fyk/beatlesrockband/beatles/%s' % member
    src = os.path.join(src_root, *rel.split('/'))
    os.makedirs(src, exist_ok=True)
    pos = arm.data.pose_position
    arm.data.pose_position = 'REST'
    context.view_layer.update()
    try:
        obs = _pm_meshes(arm)
        used = set()
        for o in obs:
            used |= {g.name for g in o.vertex_groups if g.name in arm.data.bones}
            if o.parent_type == 'BONE' and o.parent_bone:
                used.add(o.parent_bone)
        bones, idx = _pm_skeleton(arm, used)
        turn = _gmod_turn(arm)
        bones = [(n, p, turn @ M) for n, p, M in bones]
        tris = _pm_tris(arm, obs, idx, turn)
        _pm_split_chest(bones, tris)
    finally:
        arm.data.pose_position = pos
        context.view_layer.update()
    _pm_smd(os.path.join(src, name + '_ref.smd'), bones, tris)
    _pm_skel_smd(os.path.join(src, name + '_stock.smd'), bones, _pm_stock_locs(bones))
    _pm_skel_smd(os.path.join(src, name + '_proportions.smd'), bones)
    boxes, pbones = _pm_phys(bones, tris)
    _pm_smd(os.path.join(src, name + '_phys.smd'), bones, boxes)
    mats = _pm_materials(tris, os.path.join(addon_dir, 'materials', *cd.split('/')), cd, log)
    qc = _pm_write_qc(name, rel, cd, '$model "body" "%s_ref.smd"\n\n' % name, bones, pbones, src, addon_dir,
                      'TBRB %s (%s)' % (member.capitalize(), outfit), '%s (%s)' % (member.capitalize(), outfit))
    log("  %s: %d bones, %d triangles, %d physics parts, %d materials -> %s"
        % (name, len(bones), len(tris), len(pbones), len(mats), qc))
    return qc, rel


def _pm_write_qc(name, rel, cd, body, bones, pbones, src, addon_dir, label, desc, shared=None):
    names = [b[0] for b in bones]
    sh = shared or name
    q = ['// %s - from the game files, exported by tbrb_clip_importer\n' % desc,
         '$modelname "%s.mdl"\n' % rel, '$cdmaterials "%s/"\n' % cd, '$cdmaterials "%s/"\n' % PM_SHARED_CD, '$surfaceprop "flesh"\n',
         '$contents "solid"\n', '$eyeposition 0 -3 66\n', '$illumposition 0 0 36\n\n', body]
    q += ['$includemodel "%s"\n' % m for m in PM_INCLUDES]
    ref_f, prop_f = ('anims/reference_male.smd', 'anims/proportions.smd') if PM_USER_PROPORTIONS else \
        ('%s_stock.smd' % sh, '%s_proportions.smd' % sh)
    q.append('\n$ikchain "rhand" "ValveBiped.Bip01_R_Hand" knee 0.707 0.707 0\n'
             '$ikchain "lhand" "ValveBiped.Bip01_L_Hand" knee 0.707 0.707 0\n'
             '$ikchain "rfoot" "ValveBiped.Bip01_R_Foot" knee 0.707 -0.707 0\n'
             '$ikchain "lfoot" "ValveBiped.Bip01_L_Foot" knee 0.707 -0.707 0\n'
             '$ikautoplaylock "rfoot" 0.5 0.1\n$ikautoplaylock "lfoot" 0.5 0.1\n')
    q.append('\n// proportion trick: %s = the stock ValveBiped skeleton, %s = his (made by hand)\n' % (ref_f, prop_f))
    q.append('$sequence "reference" "%s" fps 1\n' % ref_f)
    q.append('$animation "a_proportions" "%s" {\n\tfps 30\n\tsubtract "reference" 0\n}\n'
             '$sequence "proportions" {\n\t"a_proportions"\n\tpredelta\n\tautoplay\n}\n' % prop_f)
    q.append('$sequence "ragdoll" {\n\t"%s"\n\tactivity "ACT_DIERAGDOLL" 1\n\tfadein 0.2\n\tfadeout 0.2\n\tfps 30\n}\n\n'
             % prop_f)
    for nm, bone, off in (('eyes', 'Head1', '0 0 0'), ('chest', 'Spine4', '0 0 0'),
                          ('anim_attachment_RH', 'R_Hand', '3 -1.5 0 rotate -90 -90 0'),
                          ('anim_attachment_LH', 'L_Hand', '3 -1.5 0 rotate -90 -90 0'),
                          ('anim_attachment_head', 'Head1', '0 0 0')):
        if VB_PRE + bone in names:
            q.append('$attachment "%s" "%s%s" %s\n' % (nm, VB_PRE, bone, off))
    q.append('\n$collisionjoints "%s_phys.smd"\n{\n\t$mass %.1f\n\t$inertia 10\n\t$damping 0.01\n\t$rotdamping 1.5\n'
             '\t$rootbone "%sPelvis"\n\t$noselfcollisions\n' % (sh, PM_MASS, VB_PRE))
    for b in pbones:
        if b.endswith('_Hand') or b.endswith('_Foot'):
            q.append('\t$jointmassbias "%s" 2\n' % b)
    for b in pbones:
        short = b[len(VB_PRE):]
        lim = PM_JOINTS.get(short) or PM_JOINTS.get(short[2:])
        if not lim or short == 'Pelvis':
            continue
        for ax, (lo, hi) in zip('xyz', lim):
            q.append('\t$jointconstrain "%s" %s limit %d %d 0\n' % (b, ax, lo, hi))
    q.append('}\n')
    qc = os.path.join(src, name + '.qc')
    with open(qc, 'w', newline='\n') as fh:
        fh.write(''.join(q))
    # player_manager registration
    lua_dir = os.path.join(addon_dir, 'lua', 'autorun')
    os.makedirs(lua_dir, exist_ok=True)
    with open(os.path.join(lua_dir, 'tbrb_pm_%s.lua' % name), 'w', newline='\n') as fh:
        fh.write('player_manager.AddValidModel("%s", "models/%s.mdl")\nlist.Set("PlayerOptionsModel", "%s", '
                 '"models/%s.mdl")\n' % (label, rel, label, rel))
    return qc


PM_AS_STORED = {'paul': ('eyebrow',)}   # meshes the importer's bind correction tears up (Paul's left brow): keep as stored


class _NoBindFix:
    """temporarily skip milotoolset's bind correction for meshes whose name has one of `keys`"""
    def __init__(self, keys):
        self.keys = tuple(keys or ())
        self.mi = milo_tool('mesh_importer')

    def __enter__(self):
        if self.keys and self.mi is not None and hasattr(self.mi, 'apply_bind_corrections'):
            orig = self.orig = self.mi.apply_bind_corrections
            keys = self.keys

            def patched(meshes, *a, **k):
                return orig([m for m in meshes if not any(x in str(m.get('name', '')).lower() for x in keys)], *a, **k)
            self.mi.apply_bind_corrections = patched
        return self

    def __exit__(self, *exc):
        if getattr(self, 'orig', None) is not None:
            self.mi.apply_bind_corrections = self.orig
        return False


FILE_BONE_MAX = 40.0       # further than this isn't believable, so that piece stays as it's stored
FILE_BONE_ROOT = 'bone_head.mesh'
_FB_CACHE = {}


def _fb_milo(path):
    if path not in _FB_CACHE:
        if len(_FB_CACHE) > 24:
            _FB_CACHE.clear()
        _FB_CACHE[path] = read_milo_set(path)
    return _FB_CACHE[path]


def _member_files(path, member=None):
    """(who, his skeleton file) for a file somewhere in char/<member>/, or (None, None)"""
    parts = os.path.normpath(path).split(os.sep)
    low = [x.lower() for x in parts]
    if 'char' not in low:
        return None, None
    i = len(low) - 1 - low[::-1].index('char')
    if member is None:
        member = parts[i + 1] if i + 1 < len(parts) else None
    p = os.path.join(os.sep.join(parts[:i + 1]), member or '', 'gen', '%s_skeleton.milo_xbox' % member)
    return (member, p) if member and os.path.exists(p) else (None, None)


def game_rest(path, member=None):
    """{bone: where the game has it at rest} with the bones an outfit file brings itself, sizes included. John's, Paul's
    and Ringo's heads are 97, 96 and 94 % of the size they were modelled at (bone_headscale), and a hairstyle or a set of
    teeth can have a size of its own in its bone table."""
    member, skp = _member_files(path, member)
    sk = _fb_milo(skp) if skp else None
    if not sk:
        return {}
    own = dict((_fb_milo(path) or {}).get('nodes') or {})
    nodes = dict(own); nodes.update(sk['nodes'])
    W = {}

    def at(b, depth=0):
        if b not in W:
            L, _, par = nodes[b][:3]
            W[b] = at(par, depth + 1) @ L if par in nodes and par != b and depth < 60 else nodes[b][1].copy()
        return W[b]
    for b in nodes:
        try:
            at(b)
        except (KeyError, TypeError, IndexError):
            pass
    return W


def head_size(path, member=None):
    """how big the game draws his head, 1 = as it was modelled"""
    M = game_rest(path, member).get('bone_head.mesh')
    return M.to_3x3().determinant() ** (1 / 3) if M else 1.0


def _place_file_bone_meshes(arm, path, objs, member=None, log=None):
    """Puts every piece where the game has it: each point goes through its bones' table entries and then through the bones
    themselves, sizes included. milotoolset leaves the sizes out, so heads came in 3 to 6 % too big and Ringo's teeth stuck out. Eyes are only moved: the game turns them itself."""
    if arm is None or arm.type != 'ARMATURE':
        return []
    mi, W = milo_tool('mesh_importer'), game_rest(path, member)
    hx = _fb_milo(path)
    if mi is None or not W or not hx:
        return []
    chunks = {n: ch for n, ch, *_ in hx['meshes']}
    done, skipped = [], []
    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        n = re.sub(r'\.\d{3}$', '', o.name)
        if not chunks.get(n):
            continue
        try:
            md = mi.parse_mesh_entry(chunks[n], n)
        except Exception:
            continue
        vs, names = md.get('verts') or [], md.get('bone_names') or []
        if len(vs) != len(o.data.vertices) or any(b not in W for b in names):
            continue
        if not names:                                           # hangs off one bone, stored in that bone's own space
            if md.get('trans_parent') not in W or not md.get('local_xfm'):
                continue
            B = [W[md['trans_parent']] @ _xfm_matrix(md['local_xfm'])]
            to = [B[0] @ Vector(v['co']) for v in vs]
        else:
            B = [W[b] @ _xfm_matrix(m) for b, m in zip(names, md['bone_mats'])]
            to = []
            for v in vs:
                c, p, t = Vector(v['co']), Vector(), 0.0
                for w, i in zip(v['weights'], v['bones']):
                    if w > 0 and i < len(B):
                        p += w * (B[i] @ c); t += w
                to.append(p / t if t > 0 else B[0] @ c)
        toobj = o.matrix_world.inverted() @ arm.matrix_world
        now = [v.co.copy() for v in o.data.vertices]
        if re.search(r'(^|[_-])eye(_|\.|$)', n):
            back = toobj.inverted()
            size = B[0].to_3x3().determinant() ** (1 / 3)
            mid = sum((back @ v for v in now), Vector()) / len(now)
            goal = sum(to, Vector()) / len(to)
            r = lambda pts, m: sum((p - m).length for p in pts) / len(pts)
            size = r(to, goal) / max(r([back @ v for v in now], mid), 1e-6)
            to = [goal + (back @ v - mid) * size for v in now]
        to = [toobj @ p for p in to]
        far = max((a - b).length for a, b in zip(to, now))
        if far < 0.002:
            continue
        if far > FILE_BONE_MAX:
            skipped.append((n, far)); continue
        o.data.vertices.foreach_set('co', [x for p in to for x in p])
        o.data.update()
        done.append((n, far))
    _place_file_bones(arm, W, (_fb_milo(_member_files(path, member)[1]) or {}).get('nodes') or {})
    big = [x for x in done if x[1] > 0.05]
    if big and log:
        log("  %s: %d mesh(es) put where the game has them (%s)" % (
            os.path.basename(path), len(big), ", ".join("%s %.1fin" % x for x in sorted(big, key=lambda x: -x[1])[:4])))
    if skipped and log:
        log("  %s: left as stored (would move more than %gin): %s" % (
            os.path.basename(path), FILE_BONE_MAX, ", ".join("%s %.0fin" % x for x in skipped)))
    return done


def _place_file_bones(arm, W, skeleton):
    """the bones an outfit brings itself (hair), moved to where the hair turns in the game"""
    off = {b.name: W[b.name].to_translation() - b.head_local for b in arm.data.bones if b.name in W and b.name not in skeleton}
    off = {b: d for b, d in off.items() if 0.002 < d.length < FILE_BONE_MAX}
    if not off:
        return
    _activate(arm)
    bpy.ops.object.mode_set(mode='EDIT')
    for b, d in off.items():
        e = arm.data.edit_bones[b]
        joined, e.use_connect = e.use_connect, False
        e.head += d; e.tail += d
    bpy.ops.object.mode_set(mode='OBJECT')


FUR = True                  # the walrus costumes' fur: the game draws the suit again in layers, each a bit further out


def _fur_group():
    """geometry nodes: the mesh again, Layers times, pushed out along its normals (tbrb_fur = 0..1 from skin to tip)"""
    g = bpy.data.node_groups.get('TBRB fur')
    if g is not None:
        return g
    g = bpy.data.node_groups.new('TBRB fur', 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for n, t, v in (('Layers', 'NodeSocketInt', 8), ('Thickness', 'NodeSocketFloat', 0.5), ('Material', 'NodeSocketMaterial', None)):
        q = g.interface.new_socket(n, in_out='INPUT', socket_type=t)
        if v is not None:
            q.default_value = v
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, K = g.nodes, g.links
    i, o = N.new('NodeGroupInput'), N.new('NodeGroupOutput')

    def store(geo, name, val, kind, dom):
        n = N.new('GeometryNodeStoreNamedAttribute'); n.data_type = kind; n.domain = dom
        n.inputs['Name'].default_value = name; K.new(geo, n.inputs['Geometry']); K.new(val, n.inputs['Value'])
        return n.outputs[0]

    def read(name, kind):
        n = N.new('GeometryNodeInputNamedAttribute'); n.data_type = kind; n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def m(op, a, b):
        n = N.new('ShaderNodeMath'); n.operation = op
        for x, v in ((0, a), (1, b)):
            if hasattr(v, 'is_output'):
                K.new(v, n.inputs[x])
            else:
                n.inputs[x].default_value = v
        return n.outputs[0]
    skin = store(i.outputs['Geometry'], 'tbrb_fn', N.new('GeometryNodeInputNormal').outputs[0], 'FLOAT_VECTOR', 'POINT')
    ln = N.new('GeometryNodeMeshLine'); K.new(i.outputs['Layers'], ln.inputs['Count'])
    for v in ln.inputs:
        if v.name in ('Offset', 'Start Location') and v.type == 'VECTOR':
            v.default_value = (0.0, 0.0, 0.0)
    pts = N.new('GeometryNodeInstanceOnPoints'); K.new(ln.outputs[0], pts.inputs['Points']); K.new(skin, pts.inputs['Instance'])
    k = m('DIVIDE', m('ADD', N.new('GeometryNodeInputIndex').outputs[0], 1.0), i.outputs['Layers'])
    real = N.new('GeometryNodeRealizeInstances'); K.new(store(pts.outputs[0], 'tbrb_fur', k, 'FLOAT', 'INSTANCE'), real.inputs[0])
    sc = N.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'
    K.new(read('tbrb_fn', 'FLOAT_VECTOR'), sc.inputs[0]); K.new(m('MULTIPLY', read('tbrb_fur', 'FLOAT'), i.outputs['Thickness']), sc.inputs['Scale'])
    sp = N.new('GeometryNodeSetPosition'); K.new(real.outputs[0], sp.inputs['Geometry']); K.new(sc.outputs[0], sp.inputs['Offset'])
    sm = N.new('GeometryNodeSetMaterial'); K.new(sp.outputs[0], sm.inputs['Geometry']); K.new(i.outputs['Material'], sm.inputs['Material'])
    jn = N.new('GeometryNodeJoinGeometry'); K.new(sm.outputs[0], jn.inputs[0]); K.new(i.outputs['Geometry'], jn.inputs[0])
    K.new(jn.outputs[0], o.inputs[0])
    return g


def fur_outfit(path, objs, log=None):
    """an outfit's furry parts: the shine off the skin, and the fur layers, cut to strands by the texture's alpha"""
    hx = _fb_milo(path) or {}
    furs = {n: struct.unpack_from('>i2f', c, 17) for (t, n), c in (hx.get('fx') or {}).items() if t == 'Fur' and len(c) > 40}
    if not furs:
        return 0
    made, n = {}, 0
    for mn, c in hx['mats'].items():
        f = next((f for f in furs if struct.pack('>I', len(f)) + f.encode() in c), None)
        if f is None or not (1 <= furs[f][0] <= 32 and 0.0 < furs[f][1] < 12.0):
            continue
        for o in objs:
            src = o.material_slots[0].material if o is not None and o.type == 'MESH' and o.material_slots else None
            if src is None or (o.get('milo_material') or src.name.split('.mat')[0] + '.mat') != mn or not src.node_tree:
                continue
            img = _lk_image(src)
            if img is None:
                continue
            for nd in src.node_tree.nodes:
                for q in ('Specular Color', 'Specular 2 Color'):
                    if nd.type == 'GROUP' and q in nd.inputs and not nd.inputs[q].is_linked:
                        nd.inputs[q].default_value = tuple(0.1 * x for x in nd.inputs[q].default_value[:3]) + (1.0,)
            if src.name not in made:
                m = made[src.name] = src.copy(); m.name = src.name + ' fur'
                nt = m.node_tree; nw, ln = nt.nodes.new, nt.links
                out = next((x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL' and x.is_active_output), None)
                if out is None or not out.inputs[0].is_linked:
                    continue
                was = out.inputs[0].links[0].from_socket
                t = nw('ShaderNodeTexImage'); t.image = img
                a = nw('ShaderNodeAttribute'); a.attribute_name = 'tbrb_fur'
                # a strand is there up to the height its alpha says, with a soft edge
                h = nw('ShaderNodeMath'); h.operation = 'SUBTRACT'; ln.new(t.outputs['Alpha'], h.inputs[0]); ln.new(a.outputs['Fac'], h.inputs[1])
                e = nw('ShaderNodeMath'); e.operation = 'MULTIPLY_ADD'; e.use_clamp = True
                ln.new(h.outputs[0], e.inputs[0]); e.inputs[1].default_value = 3.0; e.inputs[2].default_value = 0.35
                x = nw('ShaderNodeMixShader'); ln.new(e.outputs[0], x.inputs[0])
                ln.new(nw('ShaderNodeBsdfTransparent').outputs[0], x.inputs[1]); ln.new(was, x.inputs[2]); ln.new(x.outputs[0], out.inputs[0])
                for at_, v in (('surface_render_method', 'DITHERED'), ('blend_method', 'HASHED')):
                    try:
                        setattr(m, at_, v)
                    except Exception:
                        pass
            md = o.modifiers.new('Fur', 'NODES'); md.node_group = g = _fur_group()
            for it in g.interface.items_tree:
                v = {'Layers': furs[f][0], 'Thickness': furs[f][1], 'Material': made[src.name]}.get(it.name)
                if v is not None and it.in_out == 'INPUT':
                    try:
                        md[it.identifier] = v
                    except TypeError:                       # Blender 5.2 and newer
                        getattr(md.properties.inputs, it.identifier).value = v
            n += 1
    if n and log:
        log("  %s: fur on %d mesh(es)" % (os.path.basename(path), n))
    return n


def _pm_import(arm, path, coll, member=None, log=None):
    _activate(arm)
    with _NoBindFix(PM_AS_STORED.get(member)):
        objs = _new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(filepath=path, import_textures=True, import_file_bones=True,
                                                                 parent_to_armature=True))
    objs = _drop_blend_meshes(objs)
    try:
        _place_file_bone_meshes(arm, path, objs, member, log)
    except Exception as e:
        if log:
            log("  %s: file-bone placement skipped (%s)" % (os.path.basename(path), e))
    _into(objs, coll)
    return [o for o in objs if o is not None and o.type == 'MESH']


def _pm_stock_world():
    """the stock ValveBiped male skeleton: {bone: world 3x3}, {bone: local Matrix} ($definebone order: pos, then
    rotation in degrees as y z x)"""
    loc, world = {}, {}
    for n, p, v in VB_SKEL_M:
        R = Euler((math.radians(v[5]), math.radians(v[3]), math.radians(v[4])), 'XYZ').to_matrix().to_4x4()
        L = Matrix.Translation(v[:3]) @ R
        loc[VB_PRE + n] = L
        world[VB_PRE + n] = (world[VB_PRE + p] @ L) if p else L
    return loc, world


def _pm_stock_orient(bones, log=None):
    """the guide's proportion trick needs the stock bone ROTATIONS with his own joint POSITIONS: every ValveBiped bone
    gets the stock world orientation (so GMod's animations bend him exactly like a stock model); the rest keep theirs"""
    _, W = _pm_stock_world()
    out, worst = [], 0.0
    for n, p, M in bones:
        if n in W:
            R = W[n].to_3x3()
            worst = max(worst, math.degrees(M.to_3x3().to_quaternion().rotation_difference(R.to_quaternion()).angle))
            M = Matrix.Translation(M.translation) @ R.to_4x4()
        out.append((n, p, M))
    if log:
        log("  skeleton: ValveBiped bones set to the stock orientations (largest change %.0f deg)" % worst)
    return out


def _pm_stock_ref(bones):
    """the 'reference' frame: the untouched stock skeleton for ValveBiped bones (pos + rot), his own for the rest"""
    L, _ = _pm_stock_world()
    return {i: L[n] for i, (n, p, _) in enumerate(bones) if n in L and p >= 0}


PM_CATS = [   # bodygroup, pattern on the mesh name (first match wins; anything else is the outfit)
    ('facial hair', r'sideburn|stache|beard|facehair|goatee'),
    ('hair', r'hair'),
    ('glasses', r'glass|lens'),
    ('headphones', r'headphone'),
    ('accessory', r'accessory|mask|objring|objwatch|objgold'),
]


def _pm_cat(o):
    n = o.name.lower()
    for cat, pat in PM_CATS:
        if re.search(pat, n):
            return cat
    return None


def _pm_sig(obs):
    return tuple(sorted(re.sub(r'_lod\d+.*|\.mesh.*|\.\d+$', '', o.name.lower()) for o in obs))


def _pm_img_key(img, cache):
    import hashlib, numpy as np
    k = cache.get(img.name)
    if k is None:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        k = '%dx%d_%s' % (w, h, hashlib.md5((px * 255).astype(np.uint8).tobytes()).hexdigest()[:16])
        cache[img.name] = k
    return k


def _pm_canon(tris_lists):
    """materials that use the very same textures become one material (the Beatle boots, the Sgt. Pepper pants ...):
    {material name: canonical name}"""
    cache, by_key, canon = {}, {}, {}
    for tris in tris_lists:
        for mn, mat, _ in tris:
            if mn in canon:
                continue
            imgs = _pm_images(mat)
            if not imgs:
                canon[mn] = mn; continue
            key = tuple(sorted((r, _pm_img_key(i, cache)) for r, i in imgs.items())) + \
                (bool(re.search(r'hair|lash|brow|sideburn|moustache', mn)), 'eye' in mn)
            canon[mn] = by_key.setdefault(key, mn)
    return canon


def export_playermodel_bodygroups(context, member, char, outfits, src_root, addon_dir, log):
    """playermodels for one Beatle: bodygroups head / hands (short, long) / outfit / hair / facial hair / glasses /
    headphones / accessory (blank first where it can be off). Every model carries all of his hair, facial hair and
    accessories; the outfits are split into the early (Cavern-Revolver) and late (Strawberry-Rooftop) sets, and again in
    order where a set is over studiomdl's 64 materials. Same-texture materials are merged."""
    gen = os.path.join(char, member, 'gen')
    outfits = sorted(outfits, key=_pm_outfit_key)
    coll = bpy.data.collections.new('pm_' + member)
    context.scene.collection.children.link(coll)
    try:
        objs = _new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(
            filepath=os.path.join(gen, '%s_skeleton.milo_xbox' % member), import_collisions=False))
        arm = next(o for o in objs if o.type == 'ARMATURE')
        _into(objs, coll)
        keep = lambda o: not re.search(r'_lod0[1-9]|shadow|^blend_', o.name.lower())
        parts = {}                       # bodygroup -> [(option name, [objects], signature)]

        def add(bg, opt, obs):
            obs = [o for o in obs if keep(o)]
            if not obs:
                return
            sig = _pm_sig(obs)
            if any(x[2] == sig for x in parts.get(bg, [])):
                return                   # the same piece in another outfit: one option
            parts.setdefault(bg, []).append((opt, obs, sig))
        for hh in ('short', 'long'):
            pth = os.path.join(gen, '%s_headhands_%s.milo_xbox' % (member, hh))
            if not os.path.exists(pth):
                continue
            obs = _pm_import(arm, pth, coll, member)
            hands = [o for o in obs if 'hand' in o.name.lower()]
            add('hands', hh, hands)
            brows = [o for o in obs if 'eyebrow' in o.name.lower()] if member in PM_AS_STORED else []
            if brows:
                add('eyebrows', hh, brows)
            if 'head' not in parts:
                add('head', 'head', [o for o in obs if o not in hands and o not in brows])
        for of in outfits:
            pth = os.path.join(char, member, 'outfit', 'gen', of + '.milo_xbox')
            try:
                obs = _pm_import(arm, pth, coll, member, log)
            except Exception as e:
                log("  outfit %s failed (%s)" % (of, e)); continue
            cats = {}
            for o in obs:
                cats.setdefault(_pm_cat(o), []).append(o)
            add('outfit', of, cats.pop(None, []))
            for c, os_ in cats.items():
                add(c, of, os_)
        name = member
        cd = 'models/fyk/beatlesrockband/beatles/%s' % member
        src = os.path.join(src_root, 'player', 'fyk', 'beatlesrockband', 'beatles', name)
        os.makedirs(src, exist_ok=True)
        arm.data.pose_position = 'REST'
        context.view_layer.update()
        used = set()
        for opts in parts.values():
            for _, obs, _ in opts:
                for o in obs:
                    used |= {g.name for g in o.vertex_groups if g.name in arm.data.bones}
                    if o.parent_type == 'BONE' and o.parent_bone:
                        used.add(o.parent_bone)
        bones, idx = _pm_skeleton(arm, used)
        turn = _gmod_turn(arm)
        bones = _pm_stock_orient([(n, p, turn @ M) for n, p, M in bones], log)
        tris = {}
        for bg, opts in parts.items():
            for opt, obs, _ in opts:
                t = _pm_tris(arm, obs, idx, turn)
                _pm_split_chest(bones, t)
                tris[(bg, opt)] = t
        canon = _pm_canon(list(tris.values()))
        for k, t in tris.items():
            tris[k] = [(canon.get(mn, mn), mat, vs) for mn, mat, vs in t]
        files, mset = {}, {}
        for (bg, opt), t in tris.items():
            fn = '%s_%s.smd' % (re.sub(r'\W+', '_', bg), _pm_name(opt))
            _pm_smd(os.path.join(src, fn), bones, t)
            files[(bg, opt)] = fn
            mset[(bg, opt)] = {x[0] for x in t}
        if not PM_USER_PROPORTIONS:
            _pm_skel_smd(os.path.join(src, name + '_stock.smd'), bones, ref=_pm_stock_ref(bones))
            _pm_skel_smd(os.path.join(src, name + '_proportions.smd'), bones)
        first = (tris.get(('head', 'head'), []) + (tris[('outfit', parts['outfit'][0][0])] if parts.get('outfit') else []))
        boxes, pbones = _pm_phys(bones, first)
        _pm_smd(os.path.join(src, name + '_phys.smd'), bones, boxes)
        mats = _pm_materials([x for t in tris.values() for x in t],
                             os.path.join(addon_dir, 'materials', *cd.split('/')), cd, log)
        shared_bgs = [bg for bg in ('head', 'eyebrows', 'hands', 'hair', 'facial hair', 'glasses', 'headphones', 'accessory')
                      if bg in parts]
        base = set()
        for bg in shared_bgs:
            for opt, _, _ in parts[bg]:
                base |= mset[(bg, opt)]
        outs = parts.get('outfit', [])
        late_from = PM_ERA.index('straw')
        sets = [('early', '1962-66', [x for x in outs if _pm_outfit_key(x[0])[0] < late_from]),
                ('late', '1967-70', [x for x in outs if _pm_outfit_key(x[0])[0] >= late_from])]
        packs = []
        for tag, years, xs in sets:
            if not xs:
                continue
            pl, cur, curm = [], [], set(base)
            for x in xs:
                m_ = mset[('outfit', x[0])]
                if cur and len(curm | m_) > PM_MAX_MATS:
                    pl.append(cur); cur, curm = [], set(base)
                cur.append(x); curm |= m_
            pl.append(cur)
            for k, pk in enumerate(pl):
                packs.append((tag if len(pl) == 1 else '%s_%d' % (tag, k + 1),
                              years if len(pl) == 1 else '%s, part %d' % (years, k + 1), pk))
        log("  shared on every model: %s (%d materials)" % (', '.join('%s %d' % (bg, len(parts[bg])) for bg in shared_bgs),
                                                            len(base)))
        results = []
        for suf, lab, pk in packs:
            nm = '%s_%s' % (name, suf)
            rel_k = 'player/fyk/beatlesrockband/beatles/%s' % nm
            lines = []

            def bg_block(bg, opts, blank_first):
                body = ''.join('\tstudio "%s"\n' % files[(bg, o)] for o in opts)
                return '$bodygroup "%s"\n{\n%s%s%s}\n' % (bg.replace(' ', '_'), '\tblank\n' if blank_first else '',
                                                          body, '' if blank_first else '\tblank\n')
            if 'head' in parts:
                lines.append(bg_block('head', [o for o, _, _ in parts['head']], False))
            if 'eyebrows' in parts:               # always on (not a bodygroup)
                lines.append('$model "eyebrows" "%s"\n' % files[('eyebrows', parts['eyebrows'][0][0])])
            if 'hands' in parts:
                lines.append(bg_block('hands', [o for o, _, _ in parts['hands']], False))
            lines.append(bg_block('outfit', [o for o, _, _ in pk], True))
            for bg in ('hair', 'facial hair', 'glasses', 'headphones', 'accessory'):
                if bg in parts:
                    lines.append(bg_block(bg, [o for o, _, _ in parts[bg]], True))
            nmat = len(base.union(*[mset[('outfit', o)] for o, _, _ in pk]))
            qc = _pm_write_qc(nm, rel_k, cd, '\n'.join(lines) + '\n', bones, pbones, src, addon_dir,
                              'TBRB %s (%s)' % (member.capitalize(), lab),
                              '%s (%d outfits)' % (member.capitalize(), len(pk)), shared=name)
            log("  %s: %d outfits, %d materials (%s)" % (nm, len(pk), nmat, ', '.join(o for o, _, _ in pk)))
            results.append((qc, rel_k))
        log("  %s: %d bones, %d outfits in %d model(s), %d materials in all (%d merged away)"
            % (name, len(bones), len(outs), len(packs), len(mats), len(canon) - len(set(canon.values()))))
        return results
    finally:
        for o in list(coll.all_objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(coll)


def compile_playermodel(qc, rel, addon_dir, log):
    import subprocess, shutil
    exe = os.path.join(os.path.dirname(PM_GAME), 'bin', 'studiomdl.exe')
    r = subprocess.run([exe, '-game', PM_GAME, '-nop4', '-verbose', qc], capture_output=True, text=True,
                       cwd=os.path.dirname(qc))
    txt = (r.stdout or '') + (r.stderr or '')
    errs = [l for l in txt.splitlines() if 'ERROR' in l.upper() or 'WARNING' in l.upper()]
    stem = os.path.join(PM_GAME, 'models', *rel.split('/'))
    dst = os.path.join(addon_dir, 'models', *rel.split('/'))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    moved = []
    for ext in ('.mdl', '.vvd', '.phy', '.dx80.vtx', '.dx90.vtx', '.sw.vtx', '.vtx'):
        if os.path.exists(stem + ext):
            try:
                shutil.move(stem + ext, dst + ext); moved.append(ext)
            except PermissionError:
                log("  %s%s is in use by GMod - close GMod and run again to replace it" % (os.path.basename(dst), ext))
    log("  studiomdl: %s (%s)%s" % ('ok' if '.mdl' in moved else 'FAILED', ', '.join(moved) or 'nothing built',
                                     ''.join('\n    ' + e for e in errs[:12])))
    return '.mdl' in moved, txt


class OBJECT_OT_tbrb_playermodel(bpy.types.Operator):
    """Export the selected band-imported Beatle (skeleton + head/hands + outfit) as a GMod playermodel: ValveBiped
    bones, the game's weights and textures, a ragdoll; compiled with studiomdl into its own addon"""
    bl_idname = "object.tbrb_playermodel"
    bl_label = "Export TBRB Playermodel (GMod)"
    bl_options = {'REGISTER'}
    outfit: StringProperty(name="Outfit name", default="", description="Empty: from the rig's outfit meshes")
    compile: BoolProperty(name="Compile", default=True)
    src_root: StringProperty(name="modelsrc", subtype='DIR_PATH', default=os.path.join(PM_GAME, 'modelsrc'))
    addon_dir: StringProperty(name="Addon", subtype='DIR_PATH', default=PM_ADDON)

    def execute(self, context):
        arm = context.object
        if arm and arm.type != 'ARMATURE' and arm.parent and arm.parent.type == 'ARMATURE':
            arm = arm.parent
        if arm is None or arm.type != 'ARMATURE' or 'bone_pelvis.mesh' not in arm.data.bones:
            self.report({'ERROR'}, "select a Beatle's skeleton"); return {'CANCELLED'}
        member = next((m for m in BAND if arm.name.lower().startswith(m)), 'beatle')
        outfit = self.outfit or arm.get('tbrb_outfit') or 'default'
        logs = []
        log = lambda s: (logs.append(s), print("[TBRB playermodel] " + s))
        qc, rel = export_playermodel(context, arm, member, outfit, bpy.path.abspath(self.src_root),
                                     bpy.path.abspath(self.addon_dir), log)
        if self.compile:
            ok, _ = compile_playermodel(qc, rel, bpy.path.abspath(self.addon_dir), log)
            if not ok:
                self.report({'WARNING'}, "studiomdl failed - see the console"); return {'FINISHED'}
        self.report({'INFO'}, "Playermodel: models/%s.mdl" % rel)
        return {'FINISHED'}


class OBJECT_OT_tbrb_playermodel_all(bpy.types.Operator):
    """Build and export every outfit the game has for one Beatle as GMod playermodels (one model per outfit)"""
    bl_idname = "object.tbrb_playermodel_all"
    bl_label = "Export All TBRB Outfits as Playermodels"
    bl_options = {'REGISTER'}
    member: bpy.props.EnumProperty(name="Beatle", items=[(m, m.capitalize(), "") for m in BAND])
    root: StringProperty(name="Game files", subtype='DIR_PATH', default=r"D:\milos\TBRB\xbox_milo")
    only: StringProperty(name="Only outfits", default="", description="Comma list (empty: all)")
    compile: BoolProperty(name="Compile", default=True)
    addon_dir: StringProperty(name="Addon", subtype='DIR_PATH', default=PM_ADDON)
    bodygroups: BoolProperty(name="One model, outfits as bodygroups", default=True)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        char = os.path.join(bpy.path.abspath(self.root), 'char')
        folder = os.path.join(char, self.member, 'outfit', 'gen')
        outfits = sorted({os.path.splitext(f)[0] for f in os.listdir(folder) if f.endswith('.milo_xbox')}) \
            if os.path.isdir(folder) else []
        if self.only.strip():
            want = {x.strip() for x in self.only.split(',')}
            outfits = [o for o in outfits if o in want]
        log = lambda s: print("[TBRB playermodel] " + s)
        if self.bodygroups:
            res = export_playermodel_bodygroups(context, self.member, char, outfits,
                                                os.path.join(PM_GAME, 'modelsrc'), bpy.path.abspath(self.addon_dir), log)
            done = [compile_playermodel(qc, rel, bpy.path.abspath(self.addon_dir), log)[0] if self.compile else True
                    for qc, rel in res]
            self.report({'INFO'} if all(done) else {'WARNING'}, "%s: %d of %d model(s) compiled, %d outfits"
                        % (self.member, sum(done), len(done), len(outfits)))
            return {'FINISHED'}
        ok, bad = [], []
        for of in outfits:
            coll = bpy.data.collections.new('pm_' + of)
            context.scene.collection.children.link(coll)
            try:
                r = build_member(self.member, char, {'Venue': 'sullivan'}, {'outfit': of, 'visemes': False,
                                                                            'sticks': False}, coll, log)
                if not r:
                    bad.append(of); continue
                arm = r[0]
                qc, rel = export_playermodel(context, arm, self.member, of, os.path.join(PM_GAME, 'modelsrc'),
                                             bpy.path.abspath(self.addon_dir), log)
                done = compile_playermodel(qc, rel, bpy.path.abspath(self.addon_dir), log)[0] if self.compile else True
                (ok if done else bad).append(of)
            except Exception as e:
                log("%s failed: %s" % (of, e)); bad.append(of)
            finally:
                for o in list(coll.all_objects):
                    bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.collections.remove(coll)
        self.report({'INFO'} if not bad else {'WARNING'},
                    "%s: %d outfit(s) exported%s" % (self.member, len(ok), (", failed: " + ", ".join(bad)) if bad else ""))
        return {'FINISHED'}



# ---------------------------------------------------------------- user rigs (proportion trick done by hand)
PM_NPC_INC = {'npc': ['humans/male_shared.mdl', 'humans/male_ss.mdl', 'humans/male_gestures.mdl',
                      'humans/male_postures.mdl'],
              'npc_hostile': ['combine_soldier_anims.mdl', 'humans/male_shared.mdl']}


def _smd_parts(p):
    t = open(p).read()
    a = t.index('\nnodes') + 1
    b = re.search(r'^end\s*$', t[a:], re.M).start() + a
    c = t.index('\nskeleton', b) + 1
    d = re.search(r'^end\s*$', t[c:], re.M).end() + c
    return t, t[a:b + 3], t[c:d]


def _smd_nodes(block):
    out = []
    for l in block.splitlines()[1:-1]:
        m = re.match(r'\s*(\d+)\s+"([^"]+)"\s+(-?\d+)', l)
        if m:
            out.append((int(m.group(1)), m.group(2), int(m.group(3))))
    return out


def _smd_pose(block):
    out = {}
    for l in block.splitlines():
        v = l.split()
        if len(v) == 7 and v[0].isdigit():
            out[int(v[0])] = v[1:]
    return out


def pm_adopt_user_rig(folder, log):
    """every SMD in a Beatle's folder takes the skeleton of the user's head_head.smd (vertices kept, bone numbers
    remapped by name). Bones the user's rig lacks (an outfit's hair bones) are appended to it under the same parent,
    at the rest pose they have in the exported file, and head_head.smd is rewritten with them."""
    hp = os.path.join(folder, 'head_head.smd')
    ht, hnodes, hskel = _smd_parts(hp)
    nodes = _smd_nodes(hnodes); pose = _smd_pose(hskel)
    idx = {n: i for i, n, _ in nodes}
    files = [f for f in os.listdir(folder) if f.endswith('.smd') and f != 'head_head.smd']
    added = []
    for f in files:                                   # pass 1: bones to add (parents first, however the file orders them)
        _, nb, sb = _smd_parts(os.path.join(folder, f))
        fn = _smd_nodes(nb); fp = _smd_pose(sb); fname = {i: n for i, n, _ in fn}
        grew = True
        while grew:
            grew = False
            for i, n, par in fn:
                if n in idx:
                    continue
                pn = fname.get(par)
                if pn is not None and pn not in idx:
                    continue
                j = len(nodes)
                nodes.append((j, n, idx[pn] if pn is not None else -1)); idx[n] = j
                pose[j] = fp[i]; added.append(n); grew = True
    nb_new = 'nodes\n' + ''.join('  %d "%s" %d\n' % x for x in nodes) + 'end'
    sb_new = 'skeleton\n  time 0\n' + ''.join('    %d %s\n' % (j, ' '.join(pose[j])) for j, _, _ in nodes) + 'end'
    if added:
        tri = ht[ht.index('triangles'):] if 'triangles' in ht else ''
        open(hp, 'w', newline='\n').write('version 1\n' + nb_new + '\n' + sb_new + '\n' + tri)
    n_done = 0
    for f in files:                                   # pass 2: remap
        p = os.path.join(folder, f)
        t, nb, sb = _smd_parts(p)
        if nb.strip() == nb_new.strip() and sb.strip() == sb_new.strip():
            continue
        remap = {i: idx[n] for i, n, _ in _smd_nodes(nb)}
        out = []
        for l in (t[t.index('triangles'):].splitlines() if 'triangles' in t else []):
            v = l.split()
            if len(v) >= 10 and v[0].lstrip('-').isdigit():
                v[0] = str(remap[int(v[0])])
                for k in range(int(v[9])):
                    v[10 + 2 * k] = str(remap[int(v[10 + 2 * k])])
                out.append('  ' + ' '.join(v))
            else:
                out.append(l)
        open(p, 'w', newline='\n').write('version 1\n' + nb_new + '\n' + sb_new + '\n' +
                                         ('\n'.join(out) + '\n' if out else ''))
        n_done += 1
    log("  rig: %d SMD(s) put on your head_head.smd rig%s" % (
        n_done, (", %d bone(s) added to it (%s)" % (len(added), ', '.join(added[:6]) + ('...' if len(added) > 6 else '')))
        if added else ''))
    return added


PM_NPC_INCLUDES = ('humans/male_shared.mdl', 'humans/male_ss.mdl', 'humans/male_gestures.mdl',
                   'humans/male_postures.mdl')       # in the playermodel itself, so the same .mdl works as an NPC
PM_SCALE = 1.12     # the models (meshes, ragdoll, proportions), TBRB's own proportions kept. 1.12 = they stand as tall as
#                     the old pack does above the floor (George 85.7 vs 85.5, Ringo 78.5 vs 78.8). For ActMod emotes
#                     tbrb_emote_fit.lua resizes the whole body to the stock skeleton's height, without stretching.
PM_JIGGLE = re.compile(r'hair', re.I)
PM_JIGGLE_SET = dict(stiffness=60, damping=6, angle=35, tip_mass=0)


def _pm_jiggle_block(folder):
    """$jigglebone for every hair bone of the rig (head_head.smd): its length from its first child (else 3)"""
    t, nb, sb = _smd_parts(os.path.join(folder, 'head_head.smd'))
    nodes = _smd_nodes(nb); pose = _smd_pose(sb)
    kids = {}
    for i, n, par in nodes:
        kids.setdefault(par, []).append(i)
    out = ['// hair physics (jigglebones), written by tbrb_clip_importer\n']
    n_ = 0
    for i, n, par in nodes:
        if not PM_JIGGLE.search(n) or 'sleeve' in n.lower():
            continue
        ln = 3.0
        if kids.get(i):
            v = [float(x) for x in pose[kids[i][0]][:3]]
            ln = max(0.5, (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** 0.5)
        k = PM_JIGGLE_SET
        out.append('$jigglebone "%s"\n{\n\tis_flexible\n\t{\n\t\tyaw_stiffness %d\n\t\tyaw_damping %d\n'
                   '\t\tpitch_stiffness %d\n\t\tpitch_damping %d\n\t\ttip_mass %d\n\t\tlength %.2f\n'
                   '\t\tangle_constraint %d\n\t}\n}\n' % (n, k['stiffness'], k['damping'], k['stiffness'],
                                                         k['damping'], k['tip_mass'], ln, k['angle']))
        n_ += 1
    return ''.join(out), n_


PM_JAW_CLOSE = 5.0     # degrees about bone_jaw's local Z (+ closes)


def pm_eyes_game_cubemap(addon_dir=PM_ADDON):
    """existing eye VMTs: the game's eye cubemap, darkened by the model's lighting ($envmaplightscale)"""
    root = os.path.join(addon_dir, 'materials'); n = 0
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.endswith('.vmt'):
                fp = os.path.join(dp, f); t = open(fp).read()
                if '"env_cubemap"' in t or ('eye_cubetex' in t and '$envmaplightscale' not in t):
                    t = re.sub(r'"\$envmap"\s+"[^"]*"', '"$envmap" "%s"' % PM_EYE_CUBE, t)
                    if '$envmaplightscale' not in t:
                        t = t.replace('"$envmapfresnel" "1"\n', '"$envmapfresnel" "1"\n\t"$envmaplightscale" "1"\n')
                    open(fp, 'w', newline='\n').write(t); n += 1
    return n


PM_NECK_SMOOTH = 10     # smoothing passes over the head/neck weight split below the mouth (0 = off)


def pm_smooth_neck(folder, log, iters=None, src='head_head.smd', dst='head_head_tbrb.smd'):
    """head_head_tbrb.smd: the user's head with the Neck1 <-> head (Head1 + its children) split smoothed over the throat
    and under the chin, so a pitched head bends the neck instead of creasing at the jaw. Only vertices below the jaw
    pivot that are weighted to nothing but Neck1/the head group change; positions, normals, UVs stay."""
    import mathutils, shutil
    iters = PM_NECK_SMOOTH if iters is None else iters
    t = open(os.path.join(folder, src)).read()
    _, nb, sb = _smd_parts(os.path.join(folder, src))
    nodes = _smd_nodes(nb); pose = _smd_pose(sb)
    idx = {n: i for i, n, _ in nodes}; par = {i: p for i, _, p in nodes}
    neck = idx.get('ValveBiped.Bip01_Neck1'); head = idx.get('ValveBiped.Bip01_Head1')
    if neck is None or head is None or not iters:
        shutil.copy2(os.path.join(folder, src), os.path.join(folder, dst)); return 0
    hg = set()
    for i, _, _ in nodes:
        j = i
        while j >= 0:
            if j == head:
                hg.add(i); break
            j = par[j]
    W = {}
    for i, n, p in nodes:
        v = [float(x) for x in pose[i]]
        M = mathutils.Matrix.Translation(v[:3]) @ mathutils.Euler(v[3:], 'XYZ').to_matrix().to_4x4()
        W[i] = (W[p] @ M) if p >= 0 else M
    zcut = W[idx['bone_jaw']].translation.z if 'bone_jaw' in idx else W[head].translation.z
    k0 = t.index('triangles')
    lines = t[k0:].splitlines()
    wts, adj, rows = {}, {}, []
    k = 1
    while k + 3 <= len(lines) and lines[k].strip() != 'end':
        ks = []
        for r in range(k + 1, k + 4):
            f = lines[r].split()
            key = tuple(round(float(x), 4) for x in f[1:4])
            w = {}
            for q in range(int(f[9]) if len(f) > 9 else 0):
                b = int(f[10 + 2 * q]); w[b] = w.get(b, 0) + float(f[11 + 2 * q])
            if not w:
                w = {int(f[0]): 1.0}
            wts[key] = w; ks.append(key); rows.append((r, key))
        for a in ks:
            adj.setdefault(a, set()).update(x for x in ks if x != a)
        k += 4
    def share(w):
        s_ = sum(w.values()); return w.get(neck, 0) / s_ if s_ else 0
    move = {key for key, w in wts.items() if key[2] < zcut and set(w) <= hg | {neck}}
    T = {key: share(w) for key, w in wts.items()}
    for _ in range(iters):
        T2 = dict(T)
        for key in move:
            nbs = adj.get(key, ())
            T2[key] = (T[key] + sum(T[x] for x in nbs)) / (1 + len(nbs))
        T = T2
    new = {}
    for key in move:
        w = wts[key]; S = sum(w.values()); tv = T[key]
        H = {b: x for b, x in w.items() if b in hg}; hs = sum(H.values())
        nw = {neck: tv * S} if tv > 1e-4 else {}
        if hs > 0:
            for b, x in H.items():
                nw[b] = nw.get(b, 0) + x * (1 - tv) * S / hs
        elif 1 - tv > 1e-4:
            nw[head] = (1 - tv) * S
        top = sorted(nw.items(), key=lambda x: -x[1])[:3]; ts = sum(x for _, x in top) or 1
        new[key] = [(b, x / ts) for b, x in top if x / ts > 1e-4]
    changed = 0
    for r, key in rows:
        if key in new and abs(T[key] - share(wts[key])) > 1e-3:
            f = lines[r].split()
            lines[r] = ' '.join(f[:9] + [str(len(new[key]))] + ['%d %.6f' % bw for bw in new[key]])
            changed += 1
    open(os.path.join(folder, dst), 'w', newline='\n').write(t[:k0] + '\n'.join(lines) + '\n')
    log("  neck: smoothed the head/neck weight split on %d vertex row(s) below the jaw" % changed)
    return changed


def pm_scale_vta(folder, scale=None):
    """head.vta/eyebrows.vta are written at SMD size; $scale scales the mesh but not the VTA, so write *_s.vta copies
    at the model's scale for the QC (without that only a handful of vertices match and the flexes do nothing)"""
    scale = PM_SCALE if scale is None else scale; done = []
    for f in os.listdir(folder):
        if f.endswith('.vta') and not f.endswith('_s.vta') and not f.endswith('_unscaled.vta'):
            out, inva = [], False
            for l in open(os.path.join(folder, f)).read().splitlines(True):
                s_ = l.split()
                if l.startswith('vertexanimation'):
                    inva = True
                if inva and len(s_) == 7 and s_[0].isdigit():
                    l = '    %s %.6f %.6f %.6f %s %s %s\n' % (s_[0], *(float(x) * scale for x in s_[1:4]), *s_[4:])
                out.append(l)
            open(os.path.join(folder, f[:-4] + '_s.vta'), 'w', newline='\n').write(''.join(out)); done.append(f)
    return done


def pm_build_proportions(folder, log):
    """anims/proportions_tbrb.smd: the user's proportions.smd with every bone the stock reference doesn't have (face,
    hair, twist ...) set to the head_head.smd rest - so only the ValveBiped bones carry a proportion delta. The user's
    file is left alone."""
    an = os.path.join(folder, 'anims')
    _, pn, ps = _smd_parts(os.path.join(an, 'proportions.smd'))
    _, rn, rs = _smd_parts(os.path.join(an, 'reference_male.smd'))
    _, hn, hs = _smd_parts(os.path.join(folder, 'head_head.smd'))
    ref = {n for _, n, _ in _smd_nodes(rn)}
    rp_ = _smd_pose(rs)
    rpose = {n: rp_[i] for i, n, _ in _smd_nodes(rn) if i in rp_}
    hnodes = _smd_nodes(hn); hp = _smd_pose(hs)
    hrest = {n: hp[i] for i, n, _ in hnodes}
    pnodes = _smd_nodes(pn); pp = _smd_pose(ps)
    fixed = face = 0
    for i, n, _ in pnodes:
        if n not in ref and n in hrest and pp.get(i) != hrest[n]:
            pp[i] = hrest[n]; fixed += 1
        elif n in ref and not n.startswith('ValveBiped.') and n in rpose and i in pp:
            # face / twist bones your reference_male has too: no delta on them either. The reference loads at
            # $scale 1.0 and this file at PM_SCALE, so it gets the reference's pose / PM_SCALE (at 1.12 every face
            # bone was pushed 12% of its offset from the head: jaw down, mouths open, moustaches in front of the lips)
            r = [float(x) for x in rpose[n]]
            v = ['%.6f' % (x / PM_SCALE) for x in r[:3]] + ['%.6f' % x for x in r[3:]]
            if v != pp[i]:
                pp[i] = v; face += 1
    # the game's bind has the jaw slightly open (its face anims always drive it) - close it in the always-on delta
    ji = next((i for i, n, _ in pnodes if n == 'bone_jaw'), None)
    if ji is not None and PM_JAW_CLOSE:
        import mathutils
        v = [float(x) for x in pp[ji]]
        R = mathutils.Euler(v[3:], 'XYZ').to_matrix() @ mathutils.Matrix.Rotation(math.radians(PM_JAW_CLOSE), 3, 'Z')
        pp[ji] = ['%.6f' % x for x in v[:3]] + ['%.6f' % x for x in R.to_euler('XYZ')]
        log("  proportions: jaw closed %g deg (bind pose has it open)" % PM_JAW_CLOSE)
    out = 'version 1\n' + 'nodes\n' + ''.join('  %d "%s" %d\n' % x for x in pnodes) + 'end\nskeleton\n  time 0\n' + \
        ''.join('    %d %s\n' % (i, ' '.join(pp[i])) for i, _, _ in pnodes if i in pp) + 'end\n'
    open(os.path.join(an, 'proportions_tbrb.smd'), 'w', newline='\n').write(out)
    if fixed or face:
        log("  proportions: %d non-ValveBiped bone(s) matched to head_head.smd, %d to reference_male.smd (no "
            "proportion delta on them)" % (fixed, face))
    return fixed


def pm_build_user(member, log, addon_dir=PM_ADDON):
    """compile a Beatle's playermodels from his folder (user rig + anims/): hair jigglebones, the HL2 citizen
    animations included (the same .mdl is the NPC), and the NPC spawn list"""
    folder = os.path.join(PM_GAME, 'modelsrc', 'player', 'fyk', 'beatlesrockband', 'beatles', member)
    if not os.path.isdir(os.path.join(folder, 'anims')):
        log("  %s: no anims/ folder (reference_male.smd + proportions.smd) yet" % member)
        return []
    pm_adopt_user_rig(folder, log)
    pm_build_proportions(folder, log)
    pm_smooth_neck(folder, log)
    pm_scale_vta(folder)
    jig, nj = _pm_jiggle_block(folder)
    for f in os.listdir(folder):                      # the separate NPC QCs are gone
        if re.search(r'_npc(_hostile)?\.qc$', f):
            os.remove(os.path.join(folder, f))
    built = []
    for qc in sorted(f for f in os.listdir(folder) if re.fullmatch(member + r'_(early|late)(_\d)?\.qc', f)):
        p = os.path.join(folder, qc)
        q = open(p).read()
        q = re.sub(r'// hair physics \(jigglebones\).*?(?=\n\$(?!jigglebone)|\n//(?! hair)|\Z)', '', q, flags=re.S)
        q = re.sub(r'\$jigglebone "[^"]+"\n\{.*?\n\}\n', '', q, flags=re.S)
        for m in PM_NPC_INCLUDES:
            if '"%s"' % m not in q:
                q = q.replace('$includemodel "m_ss.mdl"\n', '$includemodel "m_ss.mdl"\n$includemodel "%s"\n' % m, 1) \
                    if '$includemodel "m_ss.mdl"\n' in q else q.replace('$ikchain', '$includemodel "%s"\n$ikchain' % m, 1)
        q = q.replace('$collisionjoints', jig + '\n$collisionjoints', 1)
        q = q.replace('"anims/proportions.smd"', '"anims/proportions_tbrb.smd"')
        q = q.replace('$model "head" "head_head.smd"', '$model "head" "head_head_tbrb.smd"')
        q = re.sub(r'flexfile "(\w+?)(?<!_s)\.vta"', r'flexfile "\1_s.vta"', q)
        q = re.sub(r'\$scale [\d.]+\n', '', q)
        if abs(PM_SCALE - 1.0) > 1e-4:
            first = min([i for i in (q.find('$model '), q.find('$bodygroup')) if i >= 0])   # before EVERY mesh
            q = q[:first] + '$scale %g\n' % PM_SCALE + q[first:]
            q = re.sub(r'(\$sequence "reference" [^\n]+\n)', r'$scale 1.0\n\1$scale %g\n' % PM_SCALE, q, count=1)
        open(p, 'w', newline='\n').write(q)
        ok = compile_playermodel(p, 'player/fyk/beatlesrockband/beatles/' + qc[:-3], addon_dir, log)[0]
        built.append((qc[:-3], ok))
    log("  %s: %d hair jigglebones, NPC animations built into the playermodels, scale %g" % (member, nj, PM_SCALE))
    pm_write_npc_lua(addon_dir)
    pm_write_emote_fit(addon_dir, log)
    return built


_EMOTE_FIT_LUA = r'''-- TBRB Beatles playermodels: ActMod emotes are made for the stock HL2 skeleton. While one plays on a Beatle, his
-- whole body is resized evenly so his head bone stands as high as the stock skeleton's and his hips sit where the
-- emote puts them. His arms are shorter than the stock ones, so his elbows and knees then bend a little more or less
-- until his hands and feet are exactly where the emote wants them (on the drums, the strings, the pedals). No bone is
-- ever stretched. He eases back to normal when it ends.
-- tbrb_emote_size (default 1): makes him bigger or smaller in emotes, e.g. 1.05 or 0.95. 0 = leave him alone.
-- tbrb_emote_reach (default 1): 0 = leave the hands and feet where the resize puts them.
-- (generated by tbrb_clip_importer: the numbers must match the scale the models were built at, %(scale)s)
if SERVER then return end
local cv = CreateClientConVar("tbrb_emote_size", "1", true, false,
    "TBRB Beatles: body size while an ActMod emote plays (1 = fits the emotes, 0 = off)", 0, 2)
local reach = CreateClientConVar("tbrb_emote_reach", "1", true, false,
    "TBRB Beatles: hands and feet go exactly where the emote wants them (0 = off)", 0, 1)
local EASE = 0.35
local B = "ValveBiped.Bip01_"
-- size = emote size / normal size, hips = from his own hip position to the stock one (forward, left, up),
-- ankle = how much higher his ankle sits than the stock one (thicker shoes)
local FIT = {
%(rows)s
}
-- the stock skeleton: bone, parent, offset in the parent's frame (parents first)
local STOCK = {
%(stock)s
}
local LIMBS = {
    { "L_UpperArm", "L_Forearm", "L_Hand" }, { "R_UpperArm", "R_Forearm", "R_Hand" },
    { "L_Thigh", "L_Calf", "L_Foot", true }, { "R_Thigh", "R_Calf", "R_Foot", true },
}

local function member(ent)
    local m = ent:GetModel()
    if not m then return end
    local who = string.match(string.lower(m), "beatlesrockband/beatles/(%%a+)_")
    return who and FIT[who]
end

-- which part of which limb every bone hangs on (once per model)
local PARTS = {}
local function parts(ent, n)
    local mdl = ent:GetModel()
    local c = PARTS[mdl]
    if c and c.n == n then return c end
    c = { n = n, limb = {}, part = {}, id = {} }
    local own = {}
    for l, L in ipairs(LIMBS) do
        for k = 1, 3 do
            local b = ent:LookupBone(B .. L[k])
            if b then own[b] = { l, k } end
        end
    end
    for _, s in ipairs(STOCK) do c.id[s[1]] = ent:LookupBone(B .. s[1]) end
    for b = 0, n - 1 do
        local p, guard = b, 0
        while p and p >= 0 and guard < 64 do
            if own[p] then c.limb[b], c.part[b] = own[p][1], own[p][2] break end
            p, guard = ent:GetBoneParent(p), guard + 1
        end
    end
    PARTS[mdl] = c
    return c
end

-- the turn that takes direction a to direction b, as a function on vectors
local function turn(a, b)
    a, b = a:GetNormalized(), b:GetNormalized()
    local ax, c = a:Cross(b), a:Dot(b)
    local s = ax:Length()
    if s < 1e-5 then return function(v) return v end end
    ax = ax * (1 / s)
    return function(v) return v * c + ax:Cross(v) * s + ax * (ax:Dot(v) * (1 - c)) end
end

local function build(ent, count)
    local f = ent.tbrb_emf or 0
    if f <= 0.001 then return end
    local fit = member(ent)
    if not fit then return end
    local root = ent:LookupBone(B .. "Pelvis")
    local rm = root and ent:GetBoneMatrix(root)
    if not rm then return end
    local n = count or ent:GetBoneCount()
    local size = Lerp(f, 1, fit.size * (ent.tbrb_emsize or 1))
    local ang = ent.GetRenderAngles and ent:GetRenderAngles() or ent:GetAngles()
    local hips = fit.hips * 1
    hips:Rotate(Angle(0, ang.y, 0))
    local from = rm:GetTranslation()
    local to = from + hips * f
    local M, P = {}, {}
    for b = 0, n - 1 do
        local m = ent:GetBoneMatrix(b)
        if m then
            M[b] = m
            P[b] = to + (m:GetTranslation() - from) * size
        end
    end

    local c = parts(ent, n)
    local move = {}
    if f > 0 and reach:GetFloat() > 0 then
        -- where the stock skeleton's joints are in this very pose
        local T = { Pelvis = from + hips }
        for _, s in ipairs(STOCK) do
            local pid = s[2] == "Pelvis" and root or c.id[s[2]]
            local pm = pid and M[pid]
            if pm and T[s[2]] then
                T[s[1]] = T[s[2]] + pm:GetForward():GetNormalized() * s[3] - pm:GetRight():GetNormalized() * s[4]
                    + pm:GetUp():GetNormalized() * s[5]
            end
        end
        for l, L in ipairs(LIMBS) do
            local a, b, e = P[c.id[L[1]] or -1], P[c.id[L[2]] or -1], P[c.id[L[3]] or -1]
            local goal, hint = T[L[3]], T[L[2]]
            if a and b and e and goal and hint then
                if L[4] then goal = goal + Vector(0, 0, fit.ankle) end
                goal = e + (goal - e) * f
                local la, lb = (b - a):Length(), (e - b):Length()
                local d = goal - a
                local len = math.max(math.min(d:Length(), (la + lb) * 0.999), math.abs(la - lb) + 0.01)
                local dir = d:GetNormalized()
                -- the elbow / knee keeps pointing where the emote points it
                local side = b + (hint - b) * f - a
                side = side - dir * side:Dot(dir)
                if side:Length() < 0.05 then side = (b - a) - dir * (b - a):Dot(dir) end
                if side:Length() > 0.001 then
                    side = side:GetNormalized()
                    local x = (la * la - lb * lb + len * len) / (2 * len)
                    local b2 = a + dir * x + side * math.sqrt(math.max(la * la - x * x, 0))
                    local e2 = a + dir * len
                    move[l] = { a, b, e, b2, e2, turn(b - a, b2 - a), turn(e - b, e2 - b2) }
                end
            end
        end
    end

    for b = 0, n - 1 do
        local m = M[b]
        if m then
            local fw, rt, up, p = m:GetForward(), m:GetRight(), m:GetUp(), P[b]
            local k, mv = c.part[b], c.limb[b] and move[c.limb[b]]
            if mv then
                if k == 3 then              -- hand / foot: keeps its angle, so the grip stays the emote's
                    p = p + mv[5] - mv[3]
                else
                    local t = mv[5 + k]
                    fw, rt, up = t(fw), t(rt), t(up)
                    if k == 1 then p = mv[1] + t(p - mv[1]) else p = mv[4] + t(p - mv[2]) end
                end
            end
            m:SetForward(fw * size)
            m:SetRight(rt * size)
            m:SetUp(up * size)
            m:SetTranslation(p)
            ent:SetBoneMatrix(b, m)
        end
    end
end

hook.Add("Think", "TBRB_EmoteFit", function()
    local want, dt = cv:GetFloat(), FrameTime()
    for _, pl in ipairs(player.GetAll()) do
        if member(pl) then
            if pl.tbrb_emcb and pl.tbrb_emfn ~= build then      -- the file was reloaded: swap in the new version
                pl:RemoveCallback("BuildBonePositions", pl.tbrb_emcb)
                pl.tbrb_emcb = nil
            end
            if not pl.tbrb_emcb then
                pl.tbrb_emcb, pl.tbrb_emfn = pl:AddCallback("BuildBonePositions", build), build
            end
            local acting = want > 0 and pl.A_ActMod_GetIsAct and pl:A_ActMod_GetIsAct()
            if want > 0 then pl.tbrb_emsize = want end
            pl.tbrb_emf = math.Approach(pl.tbrb_emf or 0, acting and 1 or 0, dt / EASE)
        elseif pl.tbrb_emf then
            pl.tbrb_emf = 0
        end
    end
end)
'''


def pm_emote_fit(member):
    """(emote size / PM_SCALE, hip offset in the model's frame, ankle lift, stock joints) for a Beatle, or None. Emote size: his head bone as high
    as the stock skeleton's. The compiled animations face +X (SMD: -Y), so SMD (x, y, z) -> model (-y, x, z)."""
    an = os.path.join(PM_GAME, 'modelsrc', 'player', 'fyk', 'beatlesrockband', 'beatles', member, 'anims')
    pp, rp = os.path.join(an, 'proportions_tbrb.smd'), os.path.join(an, 'reference_male.smd')
    if not (os.path.isfile(pp) and os.path.isfile(rp)):
        return None
    import mathutils

    def world(path):
        _, n, sk = _smd_parts(path)
        pose = _smd_pose(sk); W = {}; out = {}
        for i, name, par in _smd_nodes(n):
            if i not in pose:
                continue
            v = [float(x) for x in pose[i]]
            m = mathutils.Matrix.Translation(v[:3]) @ mathutils.Euler(v[3:], 'XYZ').to_matrix().to_4x4()
            W[i] = W[par] @ m if par in W else m
            out[name] = W[i].translation.copy()
        return out
    his, stock = world(pp), world(rp)
    hd, pv = 'ValveBiped.Bip01_Head1', 'ValveBiped.Bip01_Pelvis'
    if not (hd in his and hd in stock and pv in his and pv in stock):
        return None
    d = stock[pv] - his[pv] * PM_SCALE
    size = stock[hd].z / his[hd].z
    ft = 'ValveBiped.Bip01_L_Foot'
    # the stock skeleton from the hips to the hands and feet: (bone, parent, offset in the parent's frame)
    _, n, sk = _smd_parts(rp)
    pose = _smd_pose(sk); nodes = _smd_nodes(n); nm = {i: a for i, a, _ in nodes}
    want = set(); par = {a: nm.get(q) for _, a, q in nodes}
    for sd in 'LR':
        for e in ('Hand', 'Foot'):
            b = 'ValveBiped.Bip01_%s_%s' % (sd, e)
            while b and b != pv:
                want.add(b); b = par.get(b)
    bones = [(a[17:], nm[q][17:]) + tuple(float(x) for x in pose[i][:3]) for i, a, q in nodes if a in want]
    return size / PM_SCALE, (-d.y, d.x, d.z), his[ft].z * size - stock[ft].z, bones


def pm_write_emote_fit(addon_dir=PM_ADDON, log=print):
    """lua/autorun/client/tbrb_emote_fit.lua: resizes the Beatles evenly while an ActMod emote plays"""
    rows = []; stock = []
    for m in ('john', 'paul', 'george', 'ringo'):
        r = pm_emote_fit(m)
        if r:
            rows.append('    %s = { size = %.4f, hips = Vector(%.3f, %.3f, %.3f), ankle = %.3f },'
                        % ((m, r[0]) + tuple(r[1]) + (r[2],)))
            stock = stock or ['    { "%s", "%s", %.4f, %.4f, %.4f },' % b for b in r[3]]
    if not rows:
        return None
    d = os.path.join(addon_dir, 'lua', 'autorun', 'client')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'tbrb_emote_fit.lua')
    open(p, 'w', newline='\n').write(_EMOTE_FIT_LUA % dict(scale='%g' % PM_SCALE, rows='\n'.join(rows),
                                                            stock='\n'.join(stock)))
    log("  ActMod emote size: %s (models at %g, %d Beatles)" % (p, PM_SCALE, len(rows)))
    return p


def pm_write_npc_lua(addon_dir=PM_ADDON):
    """friendly (citizen) and hostile (Combine) NPC entries for every playermodel - the same .mdl"""
    d = os.path.join(addon_dir, 'models', 'player', 'fyk', 'beatlesrockband', 'beatles')
    if not os.path.isdir(d):
        return
    L = ['-- The Beatles Rock Band NPCs (generated by tbrb_clip_importer) - they use the playermodels\n'
         'local cat = "The Beatles Rock Band"\n']
    for f in sorted(os.listdir(d)):
        m = re.match(r'(john|paul|george|ringo)_(early|late)(?:_(\d))?\.mdl$', f)
        if not m:
            continue
        who, era, part = m.groups()
        name = '%s (%s%s)' % (who.capitalize(), '1962-66' if era == 'early' else '1967-70', ', part %s' % part if part else '')
        path = 'models/player/fyk/beatlesrockband/beatles/' + f
        L.append('list.Set("NPC", "tbrb_%s", { Name = "%s", Class = "npc_citizen", Model = "%s", Category = cat, '
                 'KeyValues = { citizentype = 4, SquadName = "tbrb_friends" } })\n' % (f[:-4], name, path))
        L.append('list.Set("NPC", "tbrb_%s_hostile", { Name = "%s - Hostile", Class = "npc_combine_s", Model = "%s", '
                 'Category = cat, Squadname = "tbrb", Numgrenades = "0", Weapons = { "weapon_smg1" } })\n'
                 % (f[:-4], name, path))
    os.makedirs(os.path.join(addon_dir, 'lua', 'autorun'), exist_ok=True)
    open(os.path.join(addon_dir, 'lua', 'autorun', 'tbrb_npcs.lua'), 'w', newline='\n').write(''.join(L))


def pm_strip_from_user_head(folder, mats, bone_pat, log):
    """drop triangles of `mats` whose vertices all hang mainly on bones matching `bone_pat` from the user's
    head_head.smd (a backup is kept as head_head_backup.smd)"""
    import shutil
    hp = os.path.join(folder, 'head_head.smd')
    bk = os.path.join(folder, 'head_head_backup.smd')
    if not os.path.exists(bk):
        shutil.copy2(hp, bk)
    t, nb, sb = _smd_parts(hp)
    names = {i: n for i, n, _ in _smd_nodes(nb)}
    head, tri = t[:t.index('triangles')], t[t.index('triangles'):].splitlines()
    out, drop, k = [tri[0]], 0, 1
    while k + 3 < len(tri) + 1 and tri[k].strip() != 'end':
        mat, vs = tri[k].strip(), tri[k + 1:k + 4]
        if mat in mats and all(re.search(bone_pat, names.get(int(v.split()[0]), '')) for v in vs):
            drop += 1
        else:
            out += [tri[k]] + vs
        k += 4
    out += tri[k:]
    open(hp, 'w', newline='\n').write(head + '\n'.join(out) + '\n')
    log("  head: %d old eyebrow triangle(s) removed from your head_head.smd (backup: head_head_backup.smd)" % drop)
    return drop


def pm_refresh_keep_rig(context, member, log, addon_dir=PM_ADDON):
    """re-export a Beatle into a scratch folder and copy everything over EXCEPT the user's head_head.smd and anims/,
    then rebuild on the user's rig"""
    import shutil
    folder = os.path.join(PM_GAME, 'modelsrc', 'player', 'fyk', 'beatlesrockband', 'beatles', member)
    tmp = os.path.join(GMOD_DEFAULT_EXPORT, '_pm_tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    char = os.path.join(r"D:\milos\TBRB\xbox_milo", 'char')
    of = os.path.join(char, member, 'outfit', 'gen')
    outfits = sorted({os.path.splitext(f)[0] for f in os.listdir(of) if f.endswith('.milo_xbox')})
    export_playermodel_bodygroups(context, member, char, outfits, tmp, addon_dir, log)
    src = os.path.join(tmp, 'player', 'fyk', 'beatlesrockband', 'beatles', member)
    for f in os.listdir(folder):                      # old generated SMDs / QCs go (yours stay)
        if f != 'head_head.smd' and f != 'anims' and (f.endswith('.smd') or f.endswith('.qc')):
            os.remove(os.path.join(folder, f))
    for f in os.listdir(src):
        if f != 'head_head.smd':
            shutil.copy2(os.path.join(src, f), os.path.join(folder, f))
    hh_new = os.path.join(src, 'head_head.smd')       # bones new exports need that your head_head lacks come from here
    shutil.copy2(hh_new, os.path.join(folder, '_exported_head.smd'))
    shutil.rmtree(tmp, ignore_errors=True)
    brow_files = [f for f in os.listdir(folder) if f.startswith('eyebrows_') and f.endswith('.smd')]
    if brow_files and not os.path.exists(os.path.join(folder, 'head_head_backup.smd')):
        bt = open(os.path.join(folder, brow_files[0])).read()
        mats = {l.strip() for l in bt[bt.index('triangles'):].splitlines()[1::4] if l.strip() and l.strip() != 'end'}
        pm_strip_from_user_head(folder, mats, r'brow|forehead|head$', log)
    built = pm_build_user(member, log, addon_dir)
    os.remove(os.path.join(folder, '_exported_head.smd')) if os.path.exists(os.path.join(folder, '_exported_head.smd')) else None
    return built


# ---------------------------------------------------------------- face flexes from the game's visemes
PM_FLEX_ALIAS = {'jaw_drop': 'jaw_open', 'left_part': 'l_lolip_dn', 'right_part': 'r_lolip_dn',
                 'left_mouth_drop': 'l_lolip_dn', 'right_mouth_drop': 'r_lolip_dn'}   # GMod's talking mouth


def pm_add_flexes(context, member, log):
    """bake every game viseme (char/<m>/gen/viseme.milo) into vertex flexes on the user's head_head.smd (and
    eyebrows SMD), matched by vertex position; head becomes a $model with flexfile + flex controllers"""
    import mathutils
    from mathutils import kdtree
    gen = os.path.join(r"D:\milos\TBRB\xbox_milo", 'char', member, 'gen')
    folder = os.path.join(PM_GAME, 'modelsrc', 'player', 'fyk', 'beatlesrockband', 'beatles', member)
    sc = bpy.data.scenes.new('pm_flex'); prev = context.window.scene; context.window.scene = sc
    acts0 = set(bpy.data.actions)
    try:
        objs = _new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(
            filepath=os.path.join(gen, '%s_skeleton.milo_xbox' % member), import_collisions=False))
        arm = next(o for o in objs if o.type == 'ARMATURE')
        hh = next(os.path.join(gen, '%s_headhands_%s.milo_xbox' % (member, k)) for k in ('short', 'long')
                  if os.path.exists(os.path.join(gen, '%s_headhands_%s.milo_xbox' % (member, k))))
        _activate(arm)
        with _NoBindFix(PM_AS_STORED.get(member)):
            _new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(filepath=hh, import_textures=False,
                                                                 import_file_bones=True, parent_to_armature=True))
        _activate(arm)
        bpy.ops.import_scene.tbrb_viseme_set(filepath=os.path.join(gen, 'viseme.milo_xbox'))
        acts = [a for a in bpy.data.actions if a not in acts0 and 'head_rot' not in a.name and list(_act_fcurves(a))]
        obs = [o for o in sc.objects if o.type == 'MESH' and 'hand' not in o.name.lower()]
        turn = _gmod_turn(arm); Ai = arm.matrix_world.inverted()
        if arm.animation_data is None:
            arm.animation_data_create()

        def sample():
            dg = context.evaluated_depsgraph_get(); out = {}
            for o in obs:
                e = o.evaluated_get(dg); M = turn @ Ai @ e.matrix_world
                out[o.name] = [M @ v.co for v in e.data.vertices]
            return out

        def clear():
            arm.animation_data.action = None
            for pb in arm.pose.bones:
                pb.matrix_basis = Matrix()
            context.view_layer.update()
        clear(); rest = sample()
        D = {}
        for a in acts:
            clear()
            arm.animation_data.action = a
            if hasattr(arm.animation_data, 'action_slot') and a.slots:
                arm.animation_data.action_slot = a.slots[0]
            sc.frame_set(int(a.frame_range[0]))
            smp = sample(); d = {}
            for on, vs in smp.items():
                for i, (p_, r) in enumerate(zip(vs, rest[on])):
                    if (p_ - r).length > 1e-3:
                        d[(on, i)] = p_ - r
            D[a.name.replace('VISEME_', '')] = d
        clear()
    finally:
        for o in list(sc.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        context.window.scene = prev
        bpy.data.scenes.remove(sc)
        for a in [a for a in bpy.data.actions if a not in acts0]:
            bpy.data.actions.remove(a)
    keys, pts = [], []
    for on, vs in rest.items():
        for i, p_ in enumerate(vs):
            keys.append((on, i)); pts.append(p_)
    kd = kdtree.KDTree(len(pts))
    for i, p_ in enumerate(pts):
        kd.insert(p_, i)
    kd.balance()
    F = sorted(D)

    def write_vta(smd, vta):
        t = open(os.path.join(folder, smd)).read()
        tri = t[t.index('triangles'):].splitlines()
        verts, seen, k = [], {}, 1
        while k + 3 <= len(tri) and tri[k].strip() != 'end':
            for v in tri[k + 1:k + 4]:
                f = v.split(); p_ = tuple(float(x) for x in f[1:4]); n = tuple(float(x) for x in f[4:7])
                key = (tuple(round(x, 4) for x in p_), tuple(round(x, 3) for x in n))
                if key not in seen:
                    seen[key] = len(verts); verts.append((p_, n))
            k += 4
        match, miss = [], 0
        for p_, n in verts:
            co, i, dist = kd.find(Vector(p_))
            ok = dist is not None and dist < 0.02
            match.append(keys[i] if ok else None); miss += not ok
        L = ['version 1\nnodes\n  0 "ValveBiped.Bip01_Pelvis" -1\nend\nskeleton\n']
        L += ['  time %d\n    0 0 0 0 0 0 0\n' % fi for fi in range(len(F) + 1)]
        L.append('end\nvertexanimation\n  time 0\n')
        L += ['    %d %.6f %.6f %.6f %.6f %.6f %.6f\n' % ((vi,) + p_ + n) for vi, (p_, n) in enumerate(verts)]
        for fi, fl in enumerate(F, 1):
            L.append('  time %d\n' % fi)
            for vi, (p_, n) in enumerate(verts):
                m = match[vi]
                if m and m in D[fl]:
                    q = D[fl][m]
                    L.append('    %d %.6f %.6f %.6f %.6f %.6f %.6f\n' % (vi, p_[0] + q.x, p_[1] + q.y, p_[2] + q.z, *n))
        L.append('end\n')
        open(os.path.join(folder, vta), 'w', newline='\n').write(''.join(L))
        return len(verts), miss

    def flexfile(vta):
        s_ = '\tflexfile "%s" {\n\t\tdefaultflex frame 0\n' % vta
        s_ += ''.join('\t\tflex "%s" frame %d\n' % (n, i) for i, n in enumerate(F, 1))
        s_ += ''.join('\t\tflex "%s" frame %d\n' % (a, F.index(b) + 1) for a, b in PM_FLEX_ALIAS.items() if b in F)
        return s_ + '\t}\n'
    hv = write_vta('head_head.smd', 'head.vta')
    ctrl = '\tflexcontroller face range 0 1 %s\n' % ' '.join('"%s"' % n for n in F)
    al = [a for a, b in PM_FLEX_ALIAS.items() if b in F]
    ctrl += '\tflexcontroller mouth range 0 1 %s\n' % ' '.join('"%s"' % a for a in al)
    rules = ''.join('\t%%%s = %s\n' % (n, n) for n in F + al)
    head_block = '$model "head" "head_head.smd" {\n' + flexfile('head.vta') + ctrl + rules + '}\n'
    brow = [f for f in os.listdir(folder) if f.startswith('eyebrows_') and f.endswith('.smd')]
    bv = write_vta(brow[0], 'eyebrows.vta') if brow else None
    for qc in [f for f in os.listdir(folder) if re.fullmatch(member + r'_(early|late)(_\d)?\.qc', f)]:
        pq = os.path.join(folder, qc); q = open(pq).read()
        q = re.sub(r'\$model "head" "head_head(_tbrb)?.smd" \{.*?\n\}\n', '', q, flags=re.S)
        q = re.sub(r'\$bodygroup "head"\n\{\n\tstudio "head_head.smd"\n\tblank\n\}\n', '', q)
        q = q.replace('$bodygroup', head_block + '\n$bodygroup', 1)
        if brow:
            q = re.sub(r'\$model "eyebrows" "%s"( \{.*?\n\})?\n' % re.escape(brow[0]),
                       '$model "eyebrows" "%s" {\n%s}\n' % (brow[0], flexfile('eyebrows.vta')), q, flags=re.S)
        open(pq, 'w', newline='\n').write(q)
    log("  flexes: %d visemes on the head (%d verts, %d unmatched)%s" % (
        len(F), hv[0], hv[1], (', eyebrows %d verts, %d unmatched' % bv) if bv else ''))
    return F


PM_SHARED_CD = 'models/fyk/beatlesrockband/beatles/shared'


def pm_share_materials(log, addon_dir=PM_ADDON):
    """textures that are byte-identical across the Beatles' folders go to beatles/shared once (the VMTs are pointed
    there); VMTs with the same name and the same contents in several folders move there too"""
    import hashlib
    base = os.path.join(addon_dir, 'materials', *PM_SHARED_CD.split('/'))
    root = os.path.dirname(base)
    os.makedirs(base, exist_ok=True)
    folders = [m for m in BAND if os.path.isdir(os.path.join(root, m))]
    by_hash = {}
    for m in folders:
        for f in os.listdir(os.path.join(root, m)):
            if f.endswith('.vtf'):
                h = hashlib.md5(open(os.path.join(root, m, f), 'rb').read()).hexdigest()
                by_hash.setdefault(h, []).append((m, f))
    moved = {}                                         # (member, old stem) -> shared stem
    for h, lst in by_hash.items():
        if len({m for m, _ in lst}) < 2:
            continue
        m0, f0 = lst[0]
        stem = f0[:-4]
        while os.path.exists(os.path.join(base, stem + '.vtf')) and \
                hashlib.md5(open(os.path.join(base, stem + '.vtf'), 'rb').read()).hexdigest() != h:
            stem += '_x'
        if not os.path.exists(os.path.join(base, stem + '.vtf')):
            os.replace(os.path.join(root, m0, f0), os.path.join(base, stem + '.vtf'))
        for m, f in lst:
            pth = os.path.join(root, m, f)
            if os.path.exists(pth):
                os.remove(pth)
            moved[(m, f[:-4])] = stem
    for m in folders:                                  # repoint the VMTs
        cd = 'models/fyk/beatlesrockband/beatles/%s/' % m
        for f in os.listdir(os.path.join(root, m)):
            if not f.endswith('.vmt'):
                continue
            pth = os.path.join(root, m, f); t = open(pth).read()
            t2 = re.sub(r'"%s([^"]+)"' % re.escape(cd), lambda mm: '"%s/%s"' % (PM_SHARED_CD, moved[(m, mm.group(1))])
                        if (m, mm.group(1)) in moved else mm.group(0), t)
            if t2 != t:
                open(pth, 'w', newline='\n').write(t2)
    vm = {}
    for m in folders:
        for f in os.listdir(os.path.join(root, m)):
            if f.endswith('.vmt'):
                vm.setdefault(f, []).append((m, open(os.path.join(root, m, f)).read()))
    nv = 0
    for f, lst in vm.items():
        if len(lst) > 1 and len({t for _, t in lst}) == 1 and 'beatles/%s/' % lst[0][0] not in lst[0][1]:
            open(os.path.join(base, f), 'w', newline='\n').write(lst[0][1])
            for m, _ in lst:
                os.remove(os.path.join(root, m, f))
            nv += 1
    log("  shared: %d texture(s) and %d VMT(s) moved to %s" % (len({v for v in moved.values()}), nv, PM_SHARED_CD))
    pm_apply_detail(log, addon_dir)
    return moved


def pm_rewrite_materials(context, member, log, addon_dir=PM_ADDON):
    """rewrite one Beatle's materials (VMT + VTF) only: a scratch export whose SMDs are thrown away"""
    import shutil
    root = os.path.join(addon_dir, 'materials', 'models', 'fyk', 'beatlesrockband', 'beatles', member)
    for f in (os.listdir(root) if os.path.isdir(root) else []):
        if f.endswith('.vmt') or f.endswith('.vtf'):
            try:
                os.remove(os.path.join(root, f))
            except PermissionError:
                pass
    tmp = os.path.join(GMOD_DEFAULT_EXPORT, '_pm_tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    char = os.path.join(r"D:\milos\TBRB\xbox_milo", 'char')
    of = os.path.join(char, member, 'outfit', 'gen')
    outfits = sorted({os.path.splitext(f)[0] for f in os.listdir(of) if f.endswith('.milo_xbox')})
    export_playermodel_bodygroups(context, member, char, outfits, tmp, addon_dir, log)
    shutil.rmtree(tmp, ignore_errors=True)


def pm_qc_add_shared(member):
    folder = os.path.join(PM_GAME, 'modelsrc', 'player', 'fyk', 'beatlesrockband', 'beatles', member)
    for f in os.listdir(folder):
        if f.endswith('.qc'):
            pth = os.path.join(folder, f); q = open(pth).read()
            if PM_SHARED_CD not in q:
                q = re.sub(r'(\$cdmaterials "[^"]+"\n)', r'\1$cdmaterials "%s/"\n' % PM_SHARED_CD, q, count=1)
                open(pth, 'w', newline='\n').write(q)


# ---------------------------------------------------------------- patch an existing build from a scratch export
def _smd_positions(path):
    """vertex positions of an SMD's triangles block, in order"""
    out = []
    L = open(path, encoding='latin1').read().split('\n')
    try:
        i = L.index('triangles')
    except ValueError:
        return out
    k = 0
    for line in L[i + 1:]:
        t = line.strip()
        if t == 'end':
            break
        if k % 4:
            v = t.split()
            if len(v) >= 4:
                out.append((float(v[1]), float(v[2]), float(v[3])))
        k += 1
    return out


def _smd_split(path):
    """(text before 'triangles', [(material, vertex line, vertex line, vertex line)])"""
    t = open(path, encoding='latin1').read()
    L = t.split('\n')
    try:
        i = L.index('triangles')
    except ValueError:
        return t, []
    tris, k = [], i + 1
    while k + 3 < len(L) and L[k].strip() != 'end':
        tris.append((L[k].strip(), L[k + 1], L[k + 2], L[k + 3]))
        k += 4
    return '\n'.join(L[:i]) + '\n', tris


def _vmt_patch(path, cl):
    """put the colour / specular / alpha / rim lines into an existing VMT (keeps everything else in it)"""
    t = open(path).read()
    if '$basetexture' in t:
        return False
    drop = r'color2|translucent|alpha|rimlight\w*|phongtint'
    if any('"$phong"' in x for x in cl):
        drop += r'|phong|phongboost|phongexponent|phongfresnelranges'
    t2 = re.sub(r'\t"\$(%s)"[^\n]*\n' % drop, '', t)
    if any('dev/bump_normal' in x for x in cl):
        t2 = re.sub(r'\t"\$bumpmap" "dev/bump_normal"\n', '', t2)
        if '"$bumpmap"' in t2:                  # it has a real one
            cl = [x for x in cl if 'dev/bump_normal' not in x]
    add = ''.join(cl)
    if '\t"$ambientocclusion"' in t2:
        t2 = t2.replace('\t"$ambientocclusion"', add + '\t"$ambientocclusion"', 1)
    else:
        t2 = t2[:t2.rindex('}')] + add + '}\n'
    if t2 != t:
        open(path, 'w', newline='\n').write(t2)
        return True
    return False


def pm_patch_from_export(context, member, log, addon_dir=PM_ADDON, smds=True, vmts=True, build=True):
    """Re-export a Beatle into a scratch folder and patch his current build from it, without touching anything
    you've edited: (1) SMDs whose vertices moved (hair / cords on the outfit's own bones, now placed at rest) replace
    the ones in his folder (your head_head.smd, anims/ and everything else stay), (2) VMTs with no diffuse texture get
    the game material's colour / specular / see-through / rim lines added (the rest of each VMT stays as it is), then
    (3) his models are rebuilt on your rig."""
    import shutil
    global PM_MAT_RECORD
    folder = os.path.join(PM_GAME, 'modelsrc', 'player', 'fyk', 'beatlesrockband', 'beatles', member)
    tmp = os.path.join(GMOD_DEFAULT_EXPORT, '_pm_patch')
    shutil.rmtree(tmp, ignore_errors=True)
    char = os.path.join(r"D:\milos\TBRB\xbox_milo", 'char')
    of = os.path.join(char, member, 'outfit', 'gen')
    outfits = sorted({os.path.splitext(f)[0] for f in os.listdir(of) if f.endswith('.milo_xbox')})
    PM_MAT_RECORD = {}
    try:
        export_playermodel_bodygroups(context, member, char, outfits, tmp, os.path.join(tmp, '_addon'), log)
        rec = dict(PM_MAT_RECORD)
    finally:
        PM_MAT_RECORD = None
    src = os.path.join(tmp, 'player', 'fyk', 'beatlesrockband', 'beatles', member)
    swapped, mats = [], {}            # mats: your material name -> {scratch export's name for it: triangles}
    for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:
        if not f.endswith('.smd') or not os.path.exists(os.path.join(folder, f)):
            continue
        new_h, new_t = _smd_split(os.path.join(src, f))
        old_h, old_t = _smd_split(os.path.join(folder, f))
        if not new_t or len(new_t) != len(old_t):
            continue
        for (om, *_), (nm_, *_) in zip(old_t, new_t):
            mats.setdefault(om, {}).setdefault(nm_, 0)
            mats[om][nm_] += 1
        if not smds or f.startswith('head_head') or f.startswith('eyebrows'):
            continue
        d = 0.0
        for (_, *ov), (_, *nv) in zip(old_t, new_t):
            for a, b in zip(ov, nv):
                pa, pb = a.split()[1:4], b.split()[1:4]
                d = max(d, max(abs(float(x) - float(y)) for x, y in zip(pa, pb)))
        if d > 0.05:              # the scratch export's vertices with YOUR material names (export names drift)
            body = ''.join('%s\n%s\n%s\n%s\n' % (om, nv[0], nv[1], nv[2]) for (om, *_), (_, *nv) in zip(old_t, new_t))
            open(os.path.join(folder, f), 'w', newline='\n').write(new_h + 'triangles\n' + body + 'end\n')
            swapped.append((f, d))
    patched = []
    if vmts:
        mroot = os.path.join(addon_dir, 'materials', 'models', 'fyk', 'beatlesrockband', 'beatles')
        for om, cnt in mats.items():
            nm_ = max(cnt, key=cnt.get)
            cl = rec.get(nm_)
            if not cl:
                continue
            for d in (member, 'shared'):
                pth = os.path.join(mroot, d, om + '.vmt')
                if os.path.exists(pth):
                    try:
                        if _vmt_patch(pth, cl):
                            patched.append(om)
                    except PermissionError:
                        log("  %s.vmt is in use (close GMod)" % om)
    shutil.rmtree(tmp, ignore_errors=True)
    log("  %s: %d SMD(s) replaced (%s); %d VMT(s) given their game colour (%s)" % (
        member, len(swapped), ", ".join("%s %.1fin" % x for x in swapped) or '-', len(patched),
        ", ".join(patched[:10]) or '-'))
    built = pm_build_user(member, log, addon_dir) if build and (swapped or patched) else []
    return swapped, patched, built


# ---------------------------------------------------------------- skin / hair detail (the old pack's look)
PM_SKIN_RE = re.compile(r'(^|_)(head\d*|hands?|face|skin|neck|nails)($|_)')
PM_HAIR_RE = re.compile(r'hair|sideburn|stache|beard|facehair')
PM_DETAIL_SRC = {   # prop pack file -> name in beatles/shared
    os.path.join('models', 'fyk', 'beatlesrockband', 'shared', 'skin_detail_normals.vtf'): 'skin_detail_normals',
    os.path.join('models', 'fyk', 'phongwarp_hair.vtf'): 'phongwarp_hair',
    os.path.join('models', 'fyk', 'pyro_lightwarp.vtf'): 'pyro_lightwarp'}


def pm_apply_detail(log, addon_dir=PM_ADDON):
    """skin VMTs get the skin detail normals ($detail, scale 9); hair VMTs get the hair phong warp + light warp
    (no alpha - that's the user's). Textures copied from the prop pack into beatles/shared."""
    import shutil
    shared = os.path.join(addon_dir, 'materials', *PM_SHARED_CD.split('/'))
    os.makedirs(shared, exist_ok=True)
    pack = os.path.join(PM_GAME, 'addons', 'the_beatles_rockband_prop_pack', 'materials')
    for rel, nm in PM_DETAIL_SRC.items():
        if os.path.exists(os.path.join(pack, rel)) and not os.path.exists(os.path.join(shared, nm + '.vtf')):
            shutil.copy2(os.path.join(pack, rel), os.path.join(shared, nm + '.vtf'))
    sk = hr = 0
    root = os.path.dirname(shared)
    for d in [os.path.join(root, m) for m in BAND] + [shared]:
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if not f.endswith('.vmt'):
                continue
            n = f[:-4].lower()
            if re.search(r'eye|teeth|tongue|lash|lens|glass', n) and not PM_HAIR_RE.search(n):
                continue
            pth = os.path.join(d, f); t = open(pth).read()
            t = re.sub(r'\t"\$(detail\w*|phongwarptexture|lightwarptexture|phongtint|nodecal|rimlight\w*)"[^\n]*\n',
                       '', t)
            if PM_HAIR_RE.search(n):
                t = re.sub(r'\t"\$(phongexponent|phongexponenttexture|phongboost|phongfresnelranges)"[^\n]*\n', '', t)
                t = t.replace('\t"$ambientocclusion"',
                              '\t"$phongexponent" ".75"\n\t"$phongboost" ".55"\n\t"$phongfresnelranges" "[1 1 1]"\n'
                              '\t"$phongtint" "[1.35 1 0.75]"\n'
                              '\t"$phongwarptexture" "%s/phongwarp_hair"\n\t"$lightwarptexture" "%s/pyro_lightwarp"\n'
                              '\t"$nodecal" "1"\n\t"$ambientocclusion"' % (PM_SHARED_CD, PM_SHARED_CD), 1)
                if '"$phong"' not in t:
                    t = t.replace('\t"$phongexponent"', '\t"$phong" "1"\n\t"$phongexponent"', 1)
                hr += 1
            elif PM_SKIN_RE.search(n):
                t = t.replace('\t"$ambientocclusion"',
                              '\t"$detail" "%s/skin_detail_normals"\n\t"$detailscale" "9"\n'
                              '\t"$detailblendfactor" "1"\n\t"$detailblendmode" "0"\n\t"$ambientocclusion"'
                              % PM_SHARED_CD, 1)
                sk += 1
            else:
                continue
            open(pth, 'w', newline='\n').write(t)
    log("  detail: skin detail on %d VMT(s), hair warp on %d VMT(s)" % (sk, hr))
    return sk, hr

def menu_bake(self, context):
    self.layout.operator(OBJECT_OT_tbrb_camera_shuffle.bl_idname, text="Reshuffle TBRB Camera Shots")
    self.layout.operator(OBJECT_OT_tbrb_dress.bl_idname, text="TBRB Lighting, Materials and Billboards")
    self.layout.operator(OBJECT_OT_tbrb_post.bl_idname, text="TBRB Post Effects")
    self.layout.operator(OBJECT_OT_tbrb_bake_export.bl_idname, text="Bake TBRB for Export")
    self.layout.operator(OBJECT_OT_tbrb_retarget_vb.bl_idname, text="Retarget TBRB to ValveBiped")
    self.layout.operator(OBJECT_OT_tbrb_playermodel.bl_idname, text="Export TBRB Playermodel (GMod)")
    self.layout.operator(OBJECT_OT_tbrb_playermodel_all.bl_idname, text="Export All TBRB Outfits as Playermodels")


# ---------------------------------------------------------------- setup: Milo Toolset
# The band, instruments and textures are read by jimmyeatwaffles' Milo Toolset. It isn't ours to hand out, so it's
# fetched from his own page: the version this add-on was tested with.
TOOLSET_PAGE = "https://github.com/Jimmyeatswaffles/milotoolset"
TOOLSET_ZIP = TOOLSET_PAGE + "/archive/b1d86077bb9e7d2de7547b617e369b41ed6a206d.zip"
TOOLSET_DIR = 'milotoolset-main'


def toolset_state():
    """'on', the module name of an installed one that is switched off, or None"""
    if milo_tool('mesh_importer') is not None:
        return 'on'
    try:
        import addon_utils
        for m in addon_utils.modules(refresh=False):
            if (getattr(m, 'bl_info', None) or {}).get('name') == 'Milo Toolset':
                return m.__name__
    except Exception:
        pass
    return None


def install_toolset(path):
    """unpack a Milo Toolset zip into Blender's add-ons folder and switch it on"""
    import zipfile, addon_utils
    with zipfile.ZipFile(path) as z:
        top = next((n[:-len('__init__.py')] for n in sorted(z.namelist(), key=len) if n.endswith('__init__.py')
                    and b'"Milo Toolset"' in z.read(n)[:4000]), None)
        if top is None:
            raise RuntimeError("that zip isn't Milo Toolset")
        home = os.path.join(bpy.utils.user_resource('SCRIPTS', path='addons', create=True), TOOLSET_DIR)
        for n in z.namelist():
            rel = n[len(top):]
            if not n.startswith(top) or not rel or n.endswith('/') or '__pycache__' in rel:
                continue
            to = os.path.normpath(os.path.join(home, *rel.split('/')))
            if not to.startswith(home + os.sep):
                raise RuntimeError("odd path in the zip: " + n)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with open(to, 'wb') as f:
                f.write(z.read(n))
    addon_utils.modules(refresh=True)
    bpy.ops.preferences.addon_enable(module=TOOLSET_DIR)
    if milo_tool('mesh_importer') is None:
        raise RuntimeError("it was unpacked but didn't switch on (it needs Blender 5.2 or newer)")


class TBRB_OT_get_toolset(bpy.types.Operator):
    bl_idname = "wm.tbrb_get_toolset"
    bl_label = "Get Milo Toolset"
    bl_description = "Download jimmyeatwaffles' Milo Toolset add-on from his GitHub page and switch it on"

    def invoke(self, context, event):
        try:
            return context.window_manager.invoke_confirm(
                self, event, title="Get Milo Toolset?", confirm_text="Download",
                message="Downloads jimmyeatwaffles' add-on from github.com/Jimmyeatswaffles/milotoolset and switches it on")
        except TypeError:
            return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        st = toolset_state()
        if st == 'on':
            self.report({'INFO'}, "Milo Toolset is already on"); return {'FINISHED'}
        try:
            if st:
                bpy.ops.preferences.addon_enable(module=st)
                self.report({'INFO'}, "Milo Toolset switched on"); return {'FINISHED'}
            if not getattr(bpy.app, 'online_access', True):
                self.report({'ERROR'}, "Blender's online access is off (Edit > Preferences > System > Network). Turn it on, "
                                       "or download the zip yourself and use 'From a zip'")
                return {'CANCELLED'}
            import tempfile, urllib.request
            with urllib.request.urlopen(TOOLSET_ZIP, timeout=60) as r:
                data = r.read(100 * 1024 * 1024)
            fd, tmp = tempfile.mkstemp(suffix='.zip')
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(data)
                install_toolset(tmp)
            finally:
                os.remove(tmp)
        except Exception as e:
            self.report({'ERROR'}, "Milo Toolset: %s" % e); return {'CANCELLED'}
        self.report({'INFO'}, "Milo Toolset is ready")
        return {'FINISHED'}


class TBRB_OT_toolset_zip(bpy.types.Operator, ImportHelper):
    bl_idname = "wm.tbrb_toolset_zip"
    bl_label = "Install Milo Toolset from a zip"
    bl_description = "Use a Milo Toolset zip you downloaded yourself"
    filename_ext = ".zip"
    filter_glob: StringProperty(default="*.zip", options={'HIDDEN'})

    def execute(self, context):
        try:
            install_toolset(self.filepath)
        except Exception as e:
            self.report({'ERROR'}, "Milo Toolset: %s" % e); return {'CANCELLED'}
        self.report({'INFO'}, "Milo Toolset is ready")
        return {'FINISHED'}


def draw_setup(L):
    if toolset_state() == 'on':
        L.label(text="Milo Toolset is on: ready to import", icon='CHECKMARK')
        L.operator(IMPORT_OT_tbrb_band.bl_idname, text="Import a song's band (.mid)", icon='IMPORT')
        L.operator("import_anim.gdrb_song", text="Green Day song (.mid)", icon='IMPORT')
        return
    L.label(text="One thing missing: Milo Toolset", icon='ERROR')
    L.operator(TBRB_OT_get_toolset.bl_idname, icon='IMPORT')
    r = L.row(align=True)
    r.operator(TBRB_OT_toolset_zip.bl_idname, text="From a zip")
    r.operator('wm.url_open', text="Its page", icon='URL').url = TOOLSET_PAGE


class VIEW3D_PT_tbrb_start(bpy.types.Panel):
    bl_label = "Beatles Rock Band"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "TBRB"
    bl_order = -1

    def draw(self, context):
        draw_setup(self.layout)


class TBRBPreferences(bpy.types.AddonPreferences):
    bl_idname = __name__

    def draw(self, context):
        draw_setup(self.layout)


def menu_func(self, context):
    self.layout.operator(IMPORT_OT_tbrb_clips.bl_idname, text="TBRB Character Clips (.milo_xbox)")
    self.layout.operator(IMPORT_OT_tbrb_song.bl_idname, text="TBRB Song Performance (.mid)")
    self.layout.operator(IMPORT_OT_tbrb_band.bl_idname, text="TBRB Band for a Song (.mid)")
    self.layout.operator(IMPORT_OT_tbrb_camera_shots.bl_idname, text="TBRB Camera Shots for a built song (.mid)")
    self.layout.operator("import_anim.gdrb_song", text="Green Day: Rock Band Song (.mid)")


def register():
    from . import greenday
    bpy.utils.register_class(greenday.IMPORT_OT_gdrb_song)
    for c in _SETUP_CLASSES:
        bpy.utils.register_class(c)
    bpy.utils.register_class(IMPORT_OT_tbrb_clips)
    bpy.utils.register_class(IMPORT_OT_tbrb_song)
    bpy.utils.register_class(IMPORT_OT_tbrb_band)
    bpy.utils.register_class(IMPORT_OT_tbrb_camera_shots)
    bpy.utils.register_class(OBJECT_OT_tbrb_camera_shuffle)
    bpy.utils.register_class(OBJECT_OT_tbrb_dress)
    bpy.utils.register_class(OBJECT_OT_tbrb_post)
    bpy.utils.register_class(OBJECT_OT_tbrb_bake_export)
    bpy.utils.register_class(OBJECT_OT_tbrb_retarget_vb)
    bpy.utils.register_class(TBRBGmodSettings)
    bpy.types.Scene.tbrb_gmod = bpy.props.PointerProperty(type=TBRBGmodSettings)
    bpy.utils.register_class(OBJECT_OT_tbrb_gmod_export)
    bpy.utils.register_class(OBJECT_OT_tbrb_gmod_pick)
    bpy.utils.register_class(VIEW3D_PT_tbrb_gmod)
    bpy.utils.register_class(OBJECT_OT_tbrb_playermodel)
    bpy.utils.register_class(OBJECT_OT_tbrb_playermodel_all)
    bpy.types.TOPBAR_MT_file_import.append(menu_func)
    bpy.types.VIEW3D_MT_object.append(menu_bake)


_SETUP_CLASSES = (TBRB_OT_get_toolset, TBRB_OT_toolset_zip, VIEW3D_PT_tbrb_start, TBRBPreferences)


def unregister():
    from . import greenday
    bpy.utils.unregister_class(greenday.IMPORT_OT_gdrb_song)
    for c in reversed(_SETUP_CLASSES):
        bpy.utils.unregister_class(c)
    bpy.types.TOPBAR_MT_file_import.remove(menu_func)
    bpy.types.VIEW3D_MT_object.remove(menu_bake)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_playermodel_all)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_playermodel)
    bpy.utils.unregister_class(VIEW3D_PT_tbrb_gmod)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_gmod_pick)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_gmod_export)
    del bpy.types.Scene.tbrb_gmod
    bpy.utils.unregister_class(TBRBGmodSettings)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_retarget_vb)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_bake_export)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_post)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_dress)
    bpy.utils.unregister_class(OBJECT_OT_tbrb_camera_shuffle)
    bpy.utils.unregister_class(IMPORT_OT_tbrb_camera_shots)
    bpy.utils.unregister_class(IMPORT_OT_tbrb_band)
    bpy.utils.unregister_class(IMPORT_OT_tbrb_song)
    bpy.utils.unregister_class(IMPORT_OT_tbrb_clips)


if __name__ == "__main__":
    register()
