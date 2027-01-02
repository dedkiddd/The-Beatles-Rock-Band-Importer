"""What a Unity / VRChat Beatle needs to *play* his instrument, read from the game's own clips:

    drums     the kit's reaction to every hit, both pedals, and "pin" legs: the drummer's own legs, seated with his feet
              on the pedals, as extra bones in the kit. On the avatar his real legs are constrained to them.
    poses.fbx finger shapes as clips on his skeleton: the chords, the pick hand, the stick grip
    refs.fbx  where things sit on him: the guitar on his chest, the sticks in his hands
"""
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import unity_avatar as ua

INCH = ua.INCH
FPS = 30
TURN = Matrix.Rotation(math.pi, 4, 'Z')

# clip in the kit's file for each part: (file, clip, frames to skip so the hit starts at once)
KIT_HITS = {'Snare': ('snare', 'hit_norm'), 'LeftTom': ('tom_left', 'hit_norm'), 'RightTom': ('tom_right', 'hit_norm'),
            'FloorTom': ('floortom', 'hit_big'), 'LeftCrash': ('cymbal_left', 'big'), 'RightCrash': ('cymbal_right', 'big'),
            'Ride': ('ride', 'norm'), 'HiHatClosed': ('hihat', 'hit_closed'), 'HiHatOpen': ('hihat', 'hit_open')}
PIN = [('%s-%s' % (s, a), 'Pin_' + side + b) for s, side in ua.SIDES
       for a, b in (('thigh', 'UpperLeg'), ('knee', 'LowerLeg'), ('ankle', 'Foot'), ('toe', 'Toes'))]
# where a stick can land: kit target bone, and the piece in KIT_HITS it plays
PADS = {'Snare': 'snare', 'LeftTom': 'tom_l', 'RightTom': 'tom_r', 'FloorTom': 'floortom', 'LeftCrash': 'crash_l',
        'RightCrash': 'crash_r', 'Ride': 'ride', 'HiHat': 'hihat'}
CHORDS = [('Major', [('A', 'a_chord'), ('C', 'c_chord'), ('D', 'd_chord'), ('E', 'e_chord'), ('G', 'g_chord')]),
          ('Minor', [('Am', 'am_chord'), ('Dm', 'dm_chord'), ('Em', 'em_chord')]),
          ('7th and sus4', [('A7', 'a7_chord'), ('C7', 'c7_chord'), ('D7', 'd7_chord'), ('E7', 'e7_chord'),
                            ('G7', 'g7_chord'), ('Asus4', 'asus4_chord'), ('Dsus4', 'dsus4_chord')]),
          ('Barre', [('E shape', 'e_major_bar'), ('Em shape', 'e_minor_bar'), ('E7 shape', 'e_7_bar'),
                     ('A shape', 'a_major_bar'), ('Am shape', 'a_minor_bar'), ('A7 shape', 'a_7_bar')]),
          ('Single notes', [('Index', 'index_2'), ('Middle', 'middle_2'), ('Ring', 'ring_2'), ('Pinky', 'pinky_2'),
                            ('Fingers up', 'all_up'), ('Flat', 'all_flat')])]


KICK_OUT = 3.0                                               # how much further than in the game a kick drum jumps


def _further(a, b, k):
    """k times the turn from a to b"""
    axis, angle = (a.inverted() @ b).to_axis_angle()
    angle = (angle + math.pi) % (2 * math.pi) - math.pi
    return a @ Quaternion(axis, angle * k)


def _pose(arm, ch, keep=False):
    """one frame of a game clip on the game rig (same maths as the importer's build_action, without the keys)"""
    c = ua._core()
    if not keep:
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix()
    for b, v in ch.items():
        bn = c.find_bone(arm, b)
        if not bn:
            continue
        rl = c.rest_local(arm.data.bones[bn])
        R, t = rl.to_3x3(), rl.translation.copy()
        if 'quat' in v:
            R = v['quat'].to_matrix()
        for k, ax in (('rotz', 'Z'), ('roty', 'Y'), ('rotx', 'X')):
            if k in v:
                R = Matrix.Rotation(v[k], 3, ax)
        if 'pos' in v:
            t = v['pos'].copy()
        arm.pose.bones[bn].matrix_basis = rl.inverted() @ Matrix.Translation(t) @ R.to_4x4()


def _update():
    bpy.context.view_layer.update()


def _out(M):
    """game space (inches) -> the export's space (metres, facing Unity's forward), rotation and place only"""
    M = TURN @ M
    return Matrix.LocRotScale(M.to_translation() * INCH, M.to_quaternion(), None)


def _bone(ad, name, M, parent=None, length=0.03):
    e = ad.edit_bones.new(name)
    q = M.to_quaternion()
    e.head = M.to_translation()
    e.tail = e.head + q @ Vector((0, length, 0))
    e.align_roll(q @ Vector((0, 0, 1)))
    if parent:
        e.parent = ad.edit_bones[parent]
    return e


def _skeleton(char, member, coll):
    c = ua._core()
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(
        filepath=os.path.join(char, member, 'gen', member + '_skeleton.milo_xbox'), import_collisions=False))
    c._into(objs, coll)
    return next(o for o in objs if o.type == 'ARMATURE')


def _strip(ob, name, keys):
    """keys: [{bone: (loc, quat)}] per frame, as a take called `name`"""
    act = bpy.data.actions.new(name)
    ad = ob.animation_data or ob.animation_data_create()
    ad.action = act
    for fi, fr in enumerate(keys):
        for b, (loc, q) in fr.items():
            pb = ob.pose.bones[b]
            pb.rotation_mode = 'QUATERNION'
            pb.location, pb.rotation_quaternion = loc, q
            pb.keyframe_insert('location', frame=fi)
            pb.keyframe_insert('rotation_quaternion', frame=fi)
    ad.action = None
    tr = ad.nla_tracks.new()
    tr.name = name
    st = tr.strips.new(name, 0, act)
    st.name = name
    tr.mute = False
    for pb in ob.pose.bones:
        pb.matrix_basis = Matrix()
    return act


def _basis(ob, bone, M, parent_pose=None):
    """the pose basis that puts `bone` of ob at armature-space M"""
    b = ob.data.bones[bone]
    if b.parent is None:
        rest = b.matrix_local
        m = rest.inverted() @ M
    else:
        pr = parent_pose if parent_pose is not None else b.parent.matrix_local
        m = (pr @ b.parent.matrix_local.inverted() @ b.matrix_local).inverted() @ M
    return m.to_translation(), m.to_quaternion()


# ------------------------------------------------------------------ drums
def _seated(context, char, arm, kit, coll, log, member='ringo'):
    """his own rig (Ringo's, unless someone else has a go), sitting at the kit the way Ringo does. Returns a function (right, left) -> {pin bone: matrix}, with right / left the
    pedal clips' frames"""
    c = ua._core()
    ringo = _skeleton(char, member, coll)
    body = c.Bank(os.path.join(char, 'ringo', 'body', 'gen', 'drum_early_medium.milo_xbox'))
    sit = body.get('idle_play_112') or body.get(body.names()[0])
    base = {b: v for b, v in sit.at(0.0).items() if b != 'bone_facing'}
    ringo.matrix_world = Matrix()

    def solve(side, goal):
        """the game's foot IK: thigh and knee bend until the toe joint is on the pedal's toe spot"""
        P = ringo.pose.bones
        th, kn, an, to = (P[c.find_bone(ringo, 'bone_%s-%s' % (side, x))] for x in ('thigh', 'knee', 'ankle', 'toe'))
        for _ in range(12):
            for joint in (kn, th):
                _update()
                o, tip = joint.matrix.to_translation(), to.matrix.to_translation()
                a, b = tip - o, goal - o
                if a.length < 1e-6 or b.length < 1e-6:
                    continue
                foot = an.matrix.to_quaternion()
                if joint is kn:                          # the knee opens or closes to the right leg length
                    hip = th.matrix.to_translation()
                    L1, L2, d = (o - hip).length, a.length, (goal - hip).length
                    d = max(abs(L1 - L2) + 1e-3, min(L1 + L2 - 1e-3, d))
                    want = math.acos(max(-1, min(1, (L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2))))
                    u = (hip - o).normalized()
                    now = u.angle(a)
                    axis = u.cross(a)
                    q = Quaternion(axis.normalized(), want - now) if axis.length > 1e-6 else Quaternion()
                else:
                    q = a.rotation_difference(b)
                m = joint.matrix.copy()
                joint.matrix = Matrix.LocRotScale(o, q @ m.to_quaternion(), None)
                _update()
                m = an.matrix.copy()                     # the foot keeps the angle its clip gave it
                an.matrix = Matrix.LocRotScale(m.to_translation(), foot, None)
        _update()
        return (to.matrix.to_translation() - goal).length

    err = []

    def legs(right, left):
        _pose(ringo, dict(base, **{b: v for f in (right, left) for b, v in f.items()
                                   if c.find_bone(ringo, b)}))
        _pose(arm, dict(right, **left))
        _update()
        for side, spot in (('R', 'bone_R-toe_kick'), ('L', 'bone_L-toe_hihat')):
            sb = c.find_bone(arm, spot)
            if sb:
                err.append(solve(side, (arm.matrix_world @ arm.pose.bones[sb].matrix).to_translation()))
        out = {}
        for b, n in PIN:
            out[n] = _out(ringo.pose.bones[c.find_bone(ringo, 'bone_' + b)].matrix)
        out['Pin_Hips'] = _out(ringo.pose.bones[c.find_bone(ringo, 'bone_pelvis')].matrix)
        return out
    return legs, err


def _discs(me, ix):
    """the points of the separate pieces made of vertices `ix`, one array each"""
    import numpy as np
    at, par = {}, {}

    def top(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for v in ix:
        at[v] = tuple(round(x, 4) for x in me.vertices[v].co); par.setdefault(at[v], at[v])
    for p in me.polygons:
        vs = [at[v] for v in p.vertices if v in at]
        if len(vs) == len(p.vertices):
            for w in vs[1:]:
                par[top(w)] = top(vs[0])
    out = {}
    for v in ix:
        out.setdefault(top(at[v]), []).append(me.vertices[v].co[:])
    return [np.array(x) for x in out.values()]


def kit_play(context, char, arm, ao, mesh, coll, log, member='ringo'):
    """adds the pin legs to the exported kit rig `ao` and a take per hit / pedal. arm: the kit as the game has it"""
    import numpy as np
    c = ua._core()
    D = os.path.join(char, 'rigging', 'drum', 'gen')
    if not os.path.isdir(D):
        log("  drums: no char/rigging/drum/gen, so no hit animations"); return None
    bank = lambda f: c.Bank(os.path.join(D, f + '.milo_xbox'))
    legs, err = _seated(context, char, arm, ao, coll, log, member)
    kick, hat = bank('pedal_right').get('kick_01'), bank('pedal_left')
    down, up = hat.get('hihat_down').frames[-1], hat.get('hihat_open').frames[-1]
    rest = kick.frames[-1]
    P0 = legs(rest, up)

    c._activate(ao)
    bpy.ops.object.mode_set(mode='EDIT')
    root = ao.data.edit_bones[0]
    while root.parent:
        root = root.parent
    _bone(ao.data, 'Pin_Hips', P0['Pin_Hips'], root.name)
    for b, n in PIN:
        par = {'LowerLeg': 'UpperLeg', 'Foot': 'LowerLeg', 'Toes': 'Foot'}
        k = next((k for k in par if n.endswith(k) and not n.endswith('UpperLeg')), None)
        _bone(ao.data, n, P0[n], n[:-len(k)] + par[k] if k else 'Pin_Hips')
    bpy.ops.object.mode_set(mode='OBJECT')

    def kit_keys(ch):
        """the kit bones a clip frame moves, on the exported rig: same turn, metres"""
        out = {}
        for b, v in ch.items():
            bn = c.find_bone(arm, b)
            if not bn or ua._short(bn) not in ao.pose.bones:
                continue
            rl = c.rest_local(arm.data.bones[bn])
            R, t = rl.to_3x3(), rl.translation.copy()
            if 'quat' in v:
                R = v['quat'].to_matrix()
            for k, ax in (('rotz', 'Z'), ('roty', 'Y'), ('rotx', 'X')):
                if k in v:
                    R = Matrix.Rotation(v[k], 3, ax)
            if 'pos' in v:
                t = v['pos'].copy()
            m = rl.inverted() @ Matrix.Translation(t) @ R.to_4x4()
            out[ua._short(bn)] = (m.to_translation() * INCH, m.to_quaternion())
        return out

    def pin_keys(P, names):
        out = {}
        for b, n in PIN:
            if any(s in n for s in names):
                p = ao.data.bones[n].parent.name
                out[n] = _basis(ao, n, P[n], P[p])
        return out
    takes = []
    for name, (f, clip) in KIT_HITS.items():
        k = bank(f).get(clip)
        if k is None:
            log("  drums: no %s in %s" % (clip, f)); continue
        need = {'Ride': 'bone_ride', 'RightTom': 'bone_R-tom_shake'}.get(name)
        if need and not any(g.name == need and any(x.group == g.index and x.weight > 0.3 for v in mesh.data.vertices for x in v.groups)
                            for g in mesh.vertex_groups):
            continue                                                     # this kit doesn't have one
        i0 = int(round(k.impact * k.fps))
        keys = [kit_keys(fr) for fr in k.frames[i0:]]
        if keys and keys[0]:
            keys.append({b: (Vector(), Quaternion()) for b in keys[0]} if name == 'FloorTom' else keys[-1])
            _strip(ao, 'Hit_' + name, keys); takes.append('Hit_' + name)
    shake = bank('kick').get('kick')
    i0 = int(round(kick.impact * kick.fps))
    KK = []
    still = kit_keys(shake.frames[-1])
    for i in range(max(len(kick.frames), i0 + len(shake.frames))):
        fr = kick.frames[min(i, len(kick.frames) - 1)]
        d = kit_keys(fr)
        for b, (l, q) in kit_keys(shake.frames[max(0, min(i - i0, len(shake.frames) - 1))]).items():
            l0, q0 = still.get(b, (l, q))                                # the game's own kick, KICK_OUT times as far: easier to see
            d[b] = (l0 + (l - l0) * KICK_OUT, _further(q0, q, KICK_OUT))
        d.update(pin_keys(legs(fr, up), ('Right',)))
        KK.append(d)
    rest_kick = dict(kit_keys(rest)); rest_kick.update(kit_keys(shake.frames[-1])); rest_kick.update(pin_keys(P0, ('Right',)))
    _strip(ao, 'Kick', KK + [rest_kick]); _strip(ao, 'KickRest', [rest_kick, rest_kick])
    PD = legs(rest, down)
    for n, ch, P in (('HiHatDown', down, PD), ('HiHatUp', up, P0)):
        d = kit_keys(ch); d.update(pin_keys(P, ('Left',)))
        _strip(ao, n, [d, d])
    takes += ['Kick', 'KickRest', 'HiHatDown', 'HiHatUp']

    # where the sticks land: middle, tilt and radius of each head and cymbal, from the kit's own mesh
    me = mesh.data
    names = {g.index: g.name for g in mesh.vertex_groups}
    owner = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else '' for v in me.vertices]
    skin = [m.name if m else '' for m in me.materials]
    pads = []
    for pad, piece in PADS.items():
        tb = ua._short(c.KIT_TARGETS[piece])
        cym = piece in ('crash_l', 'crash_r', 'ride', 'hihat')
        key = {'crash_l': 'L-cymbal', 'crash_r': 'R-cymbal', 'ride': 'bone_ride', 'hihat': 'hihat_rot', 'snare': 'snare_shake',
               'tom_l': 'L-tom', 'tom_r': 'R-tom', 'floortom': 'floortom'}[piece]
        ix = {v for p in me.polygons if ('cymbal' if cym else 'drumhead') in skin[p.material_index].lower()
              for v in p.vertices if key in owner[v] and not owner[v].endswith('_stand')}
        if len(ix) < 6 or tb not in ao.data.bones:
            continue                                                     # this kit doesn't have one
        T = ao.data.bones[tb].matrix_local.to_translation()
        S = np.array([me.vertices[v].co for v in ix])
        if cym:
            n = np.array([0.0, 0.0, 1.0])
            for _ in range(6):                                           # the top face only, along its own tilt
                h = S @ n
                top = S[h > h.max() - 0.08]
                mid = (top.min(0) + top.max(0)) / 2
                n = np.linalg.svd(top - top.mean(0))[2][2]
                n = n if n[2] > 0 else -n
        else:
            # a drum has two heads: the one by the game's own target is the one he hits
            top = min((D for D in _discs(me, ix) if np.ptp(D, 0).max() > 0.2), key=lambda D: np.linalg.norm((D.min(0) + D.max(0)) / 2 - np.array(T)))
            mid = (top.min(0) + top.max(0)) / 2
            n = np.linalg.svd(top - top.mean(0))[2][2]
            n = n if n[2] > 0 else -n
            under = float((np.array(T) - mid) @ n)
            if under > 0.07:                                             # only the bottom one was drawn: a towel lies on the top
                top = top + n * under; mid = mid + n * under
        d = top - mid
        r = float(np.sqrt((d ** 2).sum(1) - (d @ n) ** 2).max())
        mid = mid + n * float(np.median(d @ n))
        pads.append({'name': pad, 'middle': [float(x) for x in mid], 'normal': [float(x) for x in n],
                     'target': list(T), 'radius': r, 'cymbal': cym})
    moved = {}
    for a in [t.strips[0].action for t in ao.animation_data.nla_tracks]:
        moved[a.name.split('.')[0]] = sorted({fc.data_path.split('"')[1] for fc in c._act_fcurves(a)})
    log("  drums: %d takes, %d pads, feet within %.1f mm of the pedals" % (len(takes), len(pads), max(err) * 25.4))
    return {'takes': [{'name': t, 'bones': moved.get(t, [])} for t in takes], 'pads': pads, 'hips': list(P0['Pin_Hips'].to_translation()),
            'kickAt': i0 / FPS}                                          # the kick clip swings this long before it lands


# ------------------------------------------------------------------ hands
def _human_rig(arm, coll):
    """an empty rig with the avatar's bone names, for clips Unity reads as humanoid"""
    c = ua._core()
    keep = {b.name: ua.BONES[ua._short(b.name)] for b in arm.data.bones
            if ua._short(b.name) in ua.BONES and 'Eye' not in ua.BONES[ua._short(b.name)]
            and 'Twist' not in ua.BONES[ua._short(b.name)]}
    ad = bpy.data.armatures.new('Armature'); ao = bpy.data.objects.new('Armature', ad); coll.objects.link(ao)
    c._activate(ao)
    bpy.ops.object.mode_set(mode='EDIT')
    for b in arm.data.bones:
        if b.name in keep:
            n = keep[b.name]
            p = keep.get(ua._final_bone(b.parent, keep)) if b.parent and n != 'Hips' else None
            _bone(ad, n, _out(b.matrix_local), p, 0.02)
    bpy.ops.object.mode_set(mode='OBJECT')
    return ao, keep


def export_play(context, char, member, folder, drums, guitars, log):
    """what his hands do. drums: whether he gets a kit. guitars: the exported guitars' parts, placed as Guitar, Guitar_1 ..."""
    c = ua._core()
    sc = context.scene
    coll = bpy.data.collections.new('_tbrb_play'); sc.collection.children.link(coll)
    arm = _skeleton(char, member, coll)
    ao, keep = _human_rig(arm, coll)
    info = {'poses': 'poses.fbx', 'refs': 'refs.fbx', 'chords': [], 'lefty': member == 'paul'}
    held = []
    order = [b.name for b in arm.data.bones if b.name in keep]

    def take(name, ch, side):
        """the fingers of one hand, everything else at rest"""
        _pose(arm, {b: v for b, v in ch.items() if b.startswith('bone_%s-' % side)
                    and any(f in b for f, _ in ua.FINGERS)})
        _update()
        world, d = {}, {}
        for bn in order:
            n = keep[bn]
            M = _out(arm.pose.bones[bn].matrix)
            p = ao.data.bones[n].parent
            d[n] = _basis(ao, n, M, world[p.name] if p else None)
            world[n] = M
        _strip(ao, name, [d, d])

    def owner(bone, who):
        """his rig, or `who`'s if his doesn't have that bone: only Ringo's holds sticks, and only the others' a guitar"""
        return arm if c.find_bone(arm, bone) else _skeleton(char, who, coll)

    refs = {}                                             # name: (parent, matrix)
    mesh = None
    if drums:
        D = os.path.join(char, 'rigging', 'drum', 'gen')
        sticks = {}
        for side, file in (('R', 'right'), ('L', 'left')):
            k = c.Bank(os.path.join(D, 'stick_%s_medium.milo_xbox' % file)).get('ready')
            take('Sticks' + dict(ua.SIDES)[side], k.frames[0], side)
            who = owner('bone_%s-stick' % side, 'ringo')
            _pose(who, k.frames[0]); _update()
            hand = who.pose.bones[c.find_bone(who, 'bone_%s-hand' % side)].matrix
            st = who.pose.bones[c.find_bone(who, 'bone_%s-stick' % side)].matrix
            rest_hand = arm.data.bones[c.find_bone(arm, 'bone_%s-hand' % side)].matrix_local
            refs[dict(ua.SIDES)[side] + 'Hand'] = (None, _out(rest_hand))
            at = rest_hand @ hand.inverted() @ st; word = dict(ua.SIDES)[side]
            refs[word + 'Stick'] = (word + 'Hand', _out(at) @ _grip(side))
            refs[word + 'StickGame'] = (word + 'Hand', _out(at))      # the game's own place, for while it plays for him
            sticks[side] = at
        mesh = _stick_meshes(char, sticks, coll)
        info['stickColor'] = [0.84, 0.77, 0.54, 1.0]          # drum_R-stick.mat (no picture, no shine) under the game's warm lamps
    if guitars:
        lefty = member == 'paul'
        fret, pick = ('R', 'L') if lefty else ('L', 'R')
        g = c.Bank(os.path.join(char, 'rigging', 'gen', 'guitar_%s.milo_xbox' % ('lh' if lefty else 'rh')))
        n = 0
        for group, items in CHORDS:
            got = []
            for label, clip in items:
                k = g.get(clip)
                if k is None:
                    continue
                n += 1
                take('Chord_%02d' % n, k.frames[len(k.frames) // 2], fret)
                got.append({'label': label, 'take': 'Chord_%02d' % n, 'value': n})
            if got:
                info['chords'].append({'group': group, 'items': got})
        s = c.Bank(os.path.join(char, 'guitar', 'gen', 'strum_%s.milo_xbox' % ('left' if lefty else 'right')))
        k = s.get('pick_down_slow') or s.get(s.names()[0])
        take('PickHand', k.at(k.impact), pick)
        # The game's pick. Its own bone is no help: in the guitar's rig and in John's skeleton it's 3.4 cm beside the thumb, on the side away
        # from the fingers (the game never shows it that close). So: pinched between thumb and finger as they are in that shape, its point to the strings
        thumb = c.find_bone(arm, 'bone_%s-thumb03' % pick)
        if thumb:
            rest = arm.data.bones[thumb].matrix_local
            at = Matrix.Translation(PICK_AT) @ Quaternion(PICK_TURN).to_matrix().to_4x4()
            if pick == 'L':
                flip = Matrix.Scale(-1, 4, (0, 0, 1)); at = flip @ at @ flip
            refs['Thumb'] = (None, _out(rest)); refs['Pick'] = ('Thumb', _out(rest @ at))
            o = _pick_mesh(char, member, rest @ at, coll)
            if o is not None:
                held.append(o); info['pickColor'] = [0.05, 0.045, 0.04, 1.0]
        # the guitar as he wears it in the game, relative to his chest
        body = os.path.join(char, member, 'body', 'gen', 'guitar_early_medium.milo_xbox')
        body = c.Bank(body if os.path.exists(body) else body.replace(os.sep + 'ringo' + os.sep, os.sep + 'john' + os.sep))      # Ringo wears it like John
        idle = body.get(next((x for x in body.names() if 'idle' in x), body.names()[0]))
        who = owner('bone_guitar', 'john')
        _pose(who, {b: v for b, v in idle.at(0.0).items() if b != 'bone_facing'}); _update()
        cb = c.find_bone(arm, 'bone_spine2')
        chest, rest_chest = who.pose.bones[c.find_bone(who, 'bone_spine2')].matrix, arm.data.bones[cb].matrix_local
        gb = who.pose.bones[c.find_bone(who, 'bone_guitar')].matrix
        W = rest_chest @ chest.inverted() @ gb @ Matrix.Rotation(-math.pi / 2, 4, 'Z')
        # each exported guitar's own bone, moved with the guitar: _out(W) works on game space, the bone is in export space
        toG = Matrix.Scale(1 / INCH, 4) @ TURN.inverted()
        refs['Chest'] = (None, _out(rest_chest))
        for i, pr in enumerate(guitars):
            head, tail = (Vector(p) for p in pr['guitarBone'])
            bone = bpy.data.armatures.new('_g'); go = bpy.data.objects.new('_g', bone); coll.objects.link(go)
            c._activate(go); bpy.ops.object.mode_set(mode='EDIT')
            e = bone.edit_bones.new('Guitar'); e.head, e.tail = head, tail
            bpy.ops.object.mode_set(mode='OBJECT')
            B = bone.bones['Guitar'].matrix_local                    # with the roll the guitar's FBX has
            game = Matrix.LocRotScale(toG @ head, (TURN.inverted() @ B).to_quaternion(), None)
            refs['Guitar_%d' % i if i else 'Guitar'] = ('Chest', _out(W @ game))
        info['idle'] = idle.name
    ua._fbx(os.path.join(folder, 'poses.fbx'), [ao], anim=True)

    ad = bpy.data.armatures.new('Refs'); ro = bpy.data.objects.new('Refs', ad); coll.objects.link(ro)
    c._activate(ro)
    bpy.ops.object.mode_set(mode='EDIT')
    for n, (p, M) in refs.items():
        _bone(ad, n, M, p)
    bpy.ops.object.mode_set(mode='OBJECT')
    obs = [ro]
    for o in (mesh or []) + held:
        o.parent = ro
        o.modifiers.new('Armature', 'ARMATURE').object = ro
        obs.append(o)
    ua._fbx(os.path.join(folder, 'refs.fbx'), obs)
    info['takes'] = [t.name for t in ao.animation_data.nla_tracks]
    log("  playing: %d hand shapes%s" % (len(info['takes']), (", sticks" if mesh else "") + (", guitar placed from " + info['idle'] if guitars else "")))
    return info


# in the last thumb bone of a right hand, inches: x goes to its tip, -y away from the palm, -z to the fingers. Fitted into the gap between the
# skin of thumb and finger in that shape. The game's pick is 36 mm long, a real one 30
PICK_AT, PICK_TURN, PICK_SIZE = (0.961, 0.429, -0.015), (0.1465, -0.6990, -0.5372, -0.4487), 0.85
# The game's sticks are 20 to 25 mm thick (real ones 14) and go through his fingers. Thinner, and moved to where his closed hand has room:
# millimetres sideways and degrees of tilt, round a spot 55 mm down the handle
STICK_THICK = 0.7
STICK_GRIP = {'R': (16.0, 10.3, 0.0, 7.2), 'L': (1.8, 1.6, 0.0, 0.0)}


def _grip(side):
    x, y, a, b = STICK_GRIP[side]; hold = Matrix.Translation((0, 0, -0.055))
    return Matrix.Translation((x / 1000, y / 1000, 0)) @ hold @ Matrix.Rotation(math.radians(a), 4, 'X') @ Matrix.Rotation(math.radians(b), 4, 'Y') @ hold.inverted()


def _pick_mesh(char, member, at, coll):
    """the game's guitar pick, weighted to a bone of its own"""
    c = ua._core(); mi = c.milo_tool('mesh_importer')
    for who in (member, 'john', 'george', 'paul'):
        p = os.path.join(char, who, 'gen', who + '.milo_xbox')
        ch = next((x[1] for x in (c.read_milo_set(p) or {}).get('meshes', ()) if x[0] == 'guitar_pick.mesh'), None) if os.path.exists(p) else None
        if ch is None:
            continue
        o = mi.build_mesh_object(bpy.context, mi.parse_mesh_entry(ch, 'guitar_pick.mesh'), None, who + '.milo_xbox')
        me = o.data.copy(); me.transform(Matrix.Scale(INCH, 4) @ TURN @ at @ Matrix.Scale(PICK_SIZE, 4))
        s = bpy.data.objects.new('GuitarPick', me); s.vertex_groups.clear(); coll.objects.link(s)
        s.vertex_groups.new(name='Pick').add(range(len(me.vertices)), 1.0, 'REPLACE')
        me.materials.clear(); me.materials.append(bpy.data.materials.get('guitar_pick') or bpy.data.materials.new('guitar_pick'))
        return s
    return None


def _stick_meshes(char, at, coll):
    """the game's drumstick meshes, each weighted to its stick bone"""
    c = ua._core()
    mi = c.milo_tool('mesh_importer')
    src = os.path.join(char, 'rigging', 'gen', 'drum.milo_xbox')
    out = []
    for n, ch, M, _, _ in (c.read_milo_set(src) or {}).get('meshes', ()):
        side = next((s for s, nm in c.STICK_MESH.items() if n == nm + '.mesh'), None)
        if not side:
            continue
        md = mi.parse_mesh_entry(ch, n)
        o = mi.build_mesh_object(bpy.context, md, None, 'drum.milo_xbox')
        lx = c._xfm_matrix([float(x) for x in md.get('local_xfm') or [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]])
        word = dict(ua.SIDES)[side]
        me = o.data.copy()
        was = _out(at[side]); thin = Matrix.Diagonal((STICK_THICK, STICK_THICK, 1, 1))
        me.transform(was @ _grip(side) @ thin @ was.inverted() @ Matrix.Scale(INCH, 4) @ TURN @ at[side] @ lx)
        s = bpy.data.objects.new('Stick' + word, me)
        s.vertex_groups.clear(); coll.objects.link(s)
        s.vertex_groups.new(name=word + 'Stick').add(range(len(me.vertices)), 1.0, 'REPLACE')
        me.materials.clear()
        m = bpy.data.materials.get('drumstick') or bpy.data.materials.new('drumstick')
        me.materials.append(m)
        out.append(s)
    return out
