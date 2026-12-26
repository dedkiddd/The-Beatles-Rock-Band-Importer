"""Unity / VRChat export: one Beatle (rig, outfit, the 15 VRChat visemes, blink) and an instrument, read from the game
files, plus a manifest.json with every material value so the Unity side can rebuild the materials by itself.

    <folder>/<name>/avatar.fbx            Body (head, hands, shape keys) + Outfit (clothes, hair), humanoid bone names, metres
    <folder>/<name>/<instrument>.fbx      guitars: one bone, mid-body up through the neck; drums: with the kit's own bones
    <folder>/<name>/Textures/*.png        the game's textures; PS3/ holds the PS3 normal maps
    <folder>/<name>/manifest.json

The visemes were measured from the 44 on-disc songs: which face shapes the game's lip sync uses while each sound is sung.
"""
import json
import math
import os
import struct
import sys
import zlib

import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from mathutils import Matrix, Quaternion, Vector

INCH = 0.0254

# face shape weights per VRChat viseme (docs/unity-avatars.md says how they were measured)
VISEMES = {
    'sil': {},
    'PP': {'lr_frown': 0.17, 'lr_smile_closed': 0.11, 'lr_lolip_up': 0.46, 'lr_uplip_up': 0.1, 'm_lips_close': 0.71},
    'FF': {'jaw_open': 0.06, 'lr_mouth_pucker': 0.21, 'lr_open_pucker': 0.09, 'lr_lip_pull': 0.23, 'lr_smile_closed': 0.22, 'lr_lolip_roll': 0.73, 'lr_lolip_up': 0.8, 'lr_uplip_up': 0.39, 'tongue_roll': 0.05},
    'TH': {'jaw_open': 0.21, 'lr_mouth_pucker': 0.26, 'lr_smile_closed': 0.23, 'lr_lolip_roll': 0.08, 'lr_lolip_up': 0.34, 'lr_uplip_up': 0.28, 'tongue_dn': 0.14, 'tongue_roll': 0.44, 'tongue_up': 0.2},
    'DD': {'jaw_open': 0.12, 'lr_mouth_pucker': 0.18, 'lr_open_pucker': 0.06, 'lr_smile_closed': 0.2, 'lr_smile_open': 0.08, 'lr_uplip_up': 0.24, 'lr_lolip_dn': 0.26, 'tongue_dn': 0.13, 'tongue_roll': 0.1, 'tongue_up': 0.38},
    'kk': {'jaw_open': 0.12, 'lr_mouth_pucker': 0.33, 'lr_smile_closed': 0.2, 'lr_smile_open': 0.05, 'lr_uplip_up': 0.31, 'lr_lolip_dn': 0.22, 'tongue_dn': 0.04},
    'CH': {'jaw_open': 0.06, 'lr_mouth_pucker': 0.4, 'lr_open_pucker': 0.06, 'lr_smile_closed': 0.21, 'lr_smile_open': 0.04, 'lr_uplip_up': 0.28, 'lr_lolip_dn': 0.36, 'tongue_dn': 0.04},
    'SS': {'jaw_open': 0.1, 'lr_mouth_pucker': 0.12, 'lr_smile_closed': 0.29, 'lr_smile_open': 0.1, 'lr_uplip_up': 0.36, 'lr_lolip_dn': 0.35, 'tongue_dn': 0.11, 'tongue_up': 0.06},
    'nn': {'jaw_open': 0.26, 'lr_mouth_pucker': 0.23, 'lr_open_pucker': 0.17, 'lr_smile_closed': 0.22, 'lr_smile_open': 0.07, 'lr_lolip_up': 0.17, 'lr_uplip_up': 0.22, 'lr_lolip_dn': 0.07, 'tongue_roll': 0.85, 'tongue_up': 0.17},
    'RR': {'jaw_open': 0.09, 'lr_mouth_pucker': 0.58, 'lr_open_pucker': 0.68, 'lr_smile_closed': 0.15, 'lr_lolip_up': 0.07, 'lr_uplip_up': 0.23, 'lr_lolip_dn': 0.1, 'tongue_dn': 0.09, 'tongue_roll': 0.44},
    'aa': {'jaw_open': 0.58, 'lr_mouth_pucker': 0.1, 'lr_open_pucker': 0.06, 'lr_smile_closed': 0.07, 'lr_uplip_up': 0.24, 'lr_lolip_dn': 0.09, 'tongue_roll': 0.42},
    'E': {'jaw_open': 0.54, 'lr_lip_pull': 0.06, 'lr_smile_closed': 0.16, 'lr_smile_open': 0.42, 'lr_uplip_up': 0.13, 'lr_lolip_dn': 0.1},
    'ih': {'jaw_open': 0.29, 'lr_lip_pull': 0.09, 'lr_smile_closed': 0.45, 'lr_smile_open': 0.09, 'lr_lolip_roll': 0.1, 'lr_lolip_up': 0.07, 'lr_uplip_up': 0.29, 'lr_lolip_dn': 0.22},
    'oh': {'jaw_open': 0.44, 'lr_mouth_pucker': 0.34, 'lr_open_pucker': 0.7, 'lr_smile_closed': 0.04, 'lr_lolip_up': 0.3, 'lr_uplip_up': 0.1},
    'ou': {'jaw_open': 0.29, 'lr_frown': 0.05, 'lr_mouth_pucker': 0.51, 'lr_open_pucker': 0.66, 'lr_smile_closed': 0.07, 'lr_lolip_up': 0.44, 'lr_uplip_up': 0.07},
}
# 'lr_x' stands for l_x and r_x together
VISEMES = {k: {n: w for a, w in v.items() for n in (('l' + a[2:], 'r' + a[2:]) if a.startswith('lr_') else (a,))}
           for k, v in VISEMES.items()}

SIDES = (('L', 'Left'), ('R', 'Right'))
FINGERS = (('thumb', 'Thumb'), ('index', 'Index'), ('middlefinger', 'Middle'), ('ringfinger', 'Ring'), ('pinky', 'Little'))


def _bone_map():
    """game bone -> Unity humanoid name"""
    m = {'bone_pelvis': 'Hips', 'bone_spine1': 'Spine', 'bone_spine2': 'Chest', 'bone_spine3': 'UpperChest',
         'bone_neck': 'Neck', 'bone_head_nod': 'Head'}
    for s, side in SIDES:
        for a, b in (('clavicle', 'Shoulder'), ('upperArm', 'UpperArm'), ('foreArm', 'LowerArm'), ('hand', 'Hand'),
                     ('thigh', 'UpperLeg'), ('knee', 'LowerLeg'), ('ankle', 'Foot'), ('toe', 'Toes'), ('eye', 'Eye'),
                     ('upperTwist1', 'UpperArmTwist1'), ('upperTwist2', 'UpperArmTwist2'),
                     ('foreTwist1', 'LowerArmTwist1'), ('foreTwist2', 'LowerArmTwist2'),
                     ('lid', 'EyelidUpper'), ('eyelid-low', 'EyelidLower')):
            m['bone_%s-%s' % (s, a)] = side + b
        for a, b in FINGERS:
            for i, part in enumerate(('Proximal', 'Intermediate', 'Distal'), 1):
                m['bone_%s-%s%02d' % (s, a, i)] = side + b + part
    return m


BONES = _bone_map()
# the game hangs these off the bone above; on an avatar they have to follow the limb itself
REPARENT = {side + a: side + b for _, side in SIDES for a, b in
            (('UpperArmTwist1', 'UpperArm'), ('UpperArmTwist2', 'UpperArmTwist1'),
             ('LowerArmTwist1', 'LowerArm'), ('LowerArmTwist2', 'LowerArmTwist1'))}
KEEP_WORDS = ('hair', 'sleeve', 'coat', 'scarf', 'tie', 'cape', 'skirt', 'tassel')     # physics bones stay


def _core():
    return sys.modules[__package__]


def _short(bone):
    return bone[:-5] if bone.endswith('.mesh') else bone


# ------------------------------------------------------------------ textures
def write_png(path, rgba):
    import numpy as np
    a = np.asarray(rgba).astype('uint8')
    h, w = a.shape[:2]
    raw = np.concatenate([np.zeros((h, 1), 'uint8'), a.reshape(h, w * 4)], 1).tobytes()

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def _stem(tex):
    return os.path.splitext(tex)[0] if tex else ''


class Textures:
    """collects materials' textures from a milo (and the milos it shares with) and writes them once"""
    def __init__(self, folder, log):
        self.folder, self.log, self.done = folder, log, {}
        self.ti = _core().milo_tool('texture_importer')
        os.makedirs(folder, exist_ok=True)

    def read(self, path):
        texs, mats, _ = self.ti.read_milo_materials(path)
        want = {s[k] for s in mats.values() for k in ('diffuse', 'normal', 'specular', 'detail_normal') if s.get(k)}
        miss = {n for n in want if n not in texs}
        if miss:
            texs.update(self.ti._shared_textures(path, miss, []))
        return texs, mats

    def _pixels(self, texs, name):
        t = texs.get(name)
        if t and t.get('render_target'):        # the head's wrinkle blend: use the map it starts from
            name = t.get('blend_base') or ''
            t = texs.get(name)
        return (name, t) if t and t.get('data') else (name, None)

    def write(self, texs, name, normal=False, ps3=False):
        """-> file name (relative to Textures) or ''"""
        import numpy as np
        if not name:
            return ''
        name, t = self._pixels(texs, name)
        if t is None:
            return ''
        rel = ('PS3/' if ps3 else '') + _stem(name) + '.png'
        if rel in self.done:
            return rel
        if ps3:
            t = dict(t, data=bytes(self.ti._byteswap16(t['data'])))       # the decoder expects Xbox byte order
            px = np.array(self.ti.decode_rgba(t))
            if normal:
                px[..., 1] = 255 - px[..., 1]                             # green up, like the Xbox maps we write
            os.makedirs(os.path.join(self.folder, 'PS3'), exist_ok=True)
        elif normal and t['encoding'] == self.ti.ENC_ATI2:
            px = np.array(self.ti.decode_normal(t, True))
        else:
            px = np.array(self.ti.decode_rgba(t))
        if px.dtype.kind == 'f':
            px = np.clip(px * (255 if px.max() <= 1.001 else 1), 0, 255)
        write_png(os.path.join(self.folder, *rel.split('/')), px)
        self.done[rel] = True
        return rel

    def cube(self, path):
        """the kit's CubeTex: six DXT1 faces, written untouched for Unity (Cubemap.SetPixelData)"""
        ti = self.ti
        body = ti.read_milo_container_body(open(path, 'rb').read())
        ents = ti._read_dir_entries(body)[3]
        for (ty, name), (a, b) in zip(ents, ti._entry_spans(body, len(ents))):
            if ty != 'CubeTex':
                continue
            d, faces, p = body[a:b], [], 0
            while True:
                p = d.find(b'\x01\x04\x00\x00\x00\x08', p)
                if p < 0 or p + 32 > len(d):
                    break
                mips, w, h = d[p + 6], struct.unpack('>H', d[p + 7:p + 9])[0], struct.unpack('>H', d[p + 9:p + 11])[0]
                size = sum(max(1, (w >> k) // 4) * max(1, (h >> k) // 4) * 8 for k in range(mips + 1))
                if w != h or not w or w & (w - 1) or p + 32 + size > len(d):
                    p += 1
                    continue
                faces.append(d[p + 32:p + 32 + size]); dim = (w, mips + 1); p += 32 + size
            if len(faces) == 6:
                fn = _stem(name) + '_' + os.path.basename(path).split('.')[0] + '.bytes'
                open(os.path.join(self.folder, fn), 'wb').write(bytes(ti._byteswap16(b''.join(faces))))
                return {'file': fn, 'size': dim[0], 'mips': dim[1]}
        return None


def material_entries(path, ps3_path, tx, used):
    """[manifest entry] for the materials in `used`"""
    texs, mats = tx.read(path)
    p3 = tx.read(ps3_path)[0] if ps3_path and os.path.exists(ps3_path) else None
    cube = None
    if any(mats[n].get('environ_map') for n in used if n in mats):
        cube = tx.cube(path)
    out = []
    for n in sorted(used):
        s = mats.get(n)
        if s is None:
            tx.log("  no material %s in %s" % (n, os.path.basename(path))); continue
        nxt = mats.get(s.get('next_pass') or '')
        spec = tx.write(texs, s.get('specular'))
        e = {'name': _stem(n), 'variation': int(s.get('shader_variation') or 0),
             'color': [float(x) for x in s['color']],
             'diffuse': tx.write(texs, s.get('diffuse')), 'normal': tx.write(texs, s.get('normal'), True),
             'specular': spec, 'detail': tx.write(texs, s.get('detail_normal'), True),
             'normalPS3': tx.write(p3, s.get('normal'), True, True) if p3 else '',
             'detailPS3': tx.write(p3, s.get('detail_normal'), True, True) if p3 else '',
             'detailTiling': float(s.get('detail_tiling') or 1), 'detailStrength': float(s.get('detail_strength') or 0),
             'deNormal': float(s.get('de_normal') or 0),
             'specRGB': [float(x) for x in s.get('specular_rgb') or (0, 0, 0)], 'specPower': float(s.get('specular_power') or 0),
             'spec2RGB': [float(x) for x in s.get('specular2_rgb') or (0, 0, 0)],
             'rimRGB': [float(x) for x in s.get('rim_rgb') or (0, 0, 0)], 'rimPower': float(s.get('rim_power') or 0),
             'rimAlways': bool(s.get('rim_always_show')), 'cull': bool(s.get('cull')),
             'transparent': int(s.get('blend') or 1) == 3, 'alphaCut': bool(s.get('alpha_cut')),
             'alphaThreshold': float(s.get('alpha_threshold') or 0) / 255.0,
             'eye': tx.write(texs, nxt.get('diffuse')) if nxt and nxt.get('tex_gen') == 5 else '',
             'cube': cube['file'] if cube and s.get('environ_map') else '',
             'cubeSize': cube['size'] if cube else 0, 'cubeMips': cube['mips'] if cube else 0}
        out.append(e)
    return out


# ------------------------------------------------------------------ the Beatle
def _final_bone(bone, keep):
    b = bone
    while b is not None and b.name not in keep:
        b = b.parent
    return b.name if b is not None else 'bone_pelvis.mesh'


def _coords(obs, context):
    import numpy as np
    dg = context.evaluated_depsgraph_get()
    out = {}
    for o in obs:
        e = o.evaluated_get(dg)
        co = np.empty(len(e.data.vertices) * 3, 'f')
        e.data.vertices.foreach_get('co', co)
        M = np.array(e.matrix_world)
        out[o.name] = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    return out


def _fitting_neutral(neutral, log):
    """the game's resting face, where it fits (see fitting_neutral in __init__.py)"""
    if not neutral:
        return None
    if not _core().fitting_neutral(neutral):
        return None
    lids = [math.degrees(Quaternion(q).angle) for b, q in neutral['quat'].items() if 'lid' in b]
    log("  resting face from the game's Base clip (eyelids turned %.0f degrees)" % max(lids, default=0))
    return neutral


def _pose(arm, c, poses, neutral, weights):
    """the game's face: its neutral pose, with the weighted shapes added on top"""
    neutral = neutral or {'loc': {}, 'quat': {}, 'euler': {}}
    loc, quat, euler = c.blend_visemes([(w, poses[n]) for n, w in weights.items() if n in poses])
    for pb in arm.pose.bones:
        b = pb.name
        pb.matrix_basis = Matrix()
        if not any(b in x for x in (loc, quat, euler, neutral['loc'], neutral['quat'], neutral['euler'])):
            continue
        q = Quaternion(neutral['quat'].get(b, (1, 0, 0, 0))) @ quat.get(b, Quaternion())
        z = neutral['euler'].get(b, 0.0) + euler.get(b, 0.0)
        pb.matrix_basis = Matrix.LocRotScale(Vector(neutral['loc'].get(b, (0, 0, 0))) + Vector(loc.get(b, (0, 0, 0))),
                                             q @ Quaternion((0, 0, 1), z), None)
    bpy.context.view_layer.update()


def _new_mesh(o, co, shapes, turn, vmap, arm_new, coll):
    """a clean copy of o in metres, weights merged onto the kept bones, shape keys from {name: coords}"""
    import numpy as np
    T = np.array(turn)
    me = o.data.copy()
    if me.shape_keys:
        tmp = bpy.data.objects.new('_t', me); tmp.shape_key_clear(); bpy.data.objects.remove(tmp)
    me.transform(turn @ o.matrix_world)
    n = bpy.data.objects.new(o.name.replace('.mesh', ''), me)
    coll.objects.link(n)
    names = {g.index: g.name for g in o.vertex_groups}
    W = [{} for _ in me.vertices]
    for v in o.data.vertices:
        for g in v.groups:
            b = vmap.get(names.get(g.group))
            if b and g.weight > 0:
                W[v.index][b] = W[v.index].get(b, 0.0) + g.weight
    if not any(W):                                                   # rigid meshes hang off one bone
        b = vmap.get(o.parent_bone) if o.parent_type == 'BONE' else None
        W = [{b or 'Head': 1.0} for _ in me.vertices]
    n.vertex_groups.clear()
    groups = {}
    for i, w in enumerate(W):
        w = sorted(w.items(), key=lambda x: -x[1])[:4] or [('Hips', 1.0)]
        t = sum(x for _, x in w) or 1.0
        for b, x in w:
            g = groups.get(b) or groups.setdefault(b, n.vertex_groups.new(name=b))
            g.add([i], x / t, 'REPLACE')
    if co is not None:                                               # the neutral face, not the bind pose
        base = co[o.name] @ T[:3, :3].T + T[:3, 3]
        me.vertices.foreach_set('co', base.astype('f').ravel())
        me.update()
    if shapes:
        n.shape_key_add(name='Basis')
        for k, cc in shapes:
            d = cc[o.name] @ T[:3, :3].T + T[:3, 3] - base
            d[np.abs(d).max(1) < 1e-6] = 0
            sk = n.shape_key_add(name=k)
            sk.data.foreach_set('co', (base + d).astype('f').ravel())
            sk.value = 0
    mod = n.modifiers.new('Armature', 'ARMATURE'); mod.object = arm_new
    n.parent = arm_new
    return n


def _join(obs, name):
    for x in bpy.context.selected_objects:
        x.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name; o.data.name = name
    return o


def _fbx(path, obs, anim=False):
    import contextlib, io
    for x in bpy.context.selected_objects:
        x.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    with contextlib.redirect_stdout(io.StringIO()):
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH'},
                                 apply_scale_options='FBX_SCALE_ALL', bake_space_transform=False, mesh_smooth_type='OFF',
                                 add_leaf_bones=False, bake_anim=anim, bake_anim_use_nla_strips=True,
                                 bake_anim_use_all_actions=False, bake_anim_use_all_bones=False, bake_anim_force_startend_keying=True,
                                 bake_anim_simplify_factor=0.0, path_mode='STRIP', use_armature_deform_only=False)


def _material_names(obs):
    """Blender names -> the game's, with the .001s off. Returns {game name} and an undo list"""
    used, undo = set(), []
    for o in obs:
        for m in o.data.materials:
            if m and m not in [u[0] for u in undo]:
                g = m.name.split('.mat')[0]
                used.add(g + '.mat')
                old = bpy.data.materials.get(g)
                if old and old is not m:
                    undo.append((old, old.name)); old.name = g + '_hold'
                undo.append((m, m.name)); m.name = g
    return used, undo


def export_beatle(context, char, member, outfit, folder, tx, ps3_char, log):
    c = _core()
    sc = context.scene
    raw = bpy.data.collections.new('_tbrb_raw'); sc.collection.children.link(raw)
    new = bpy.data.collections.new('_tbrb_new'); sc.collection.children.link(new)
    gen = os.path.join(char, member, 'gen')
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(
        filepath=os.path.join(gen, member + '_skeleton.milo_xbox'), import_collisions=False))
    arm = next(o for o in objs if o.type == 'ARMATURE')
    c._into(objs, raw)
    era = c.PM_ERA.index(next((e for e in c.PM_ERA if outfit.startswith(e)), 'rooftop'))
    first = 'short' if era < c.PM_ERA.index('straw') else 'long'
    head = next(p for p in (os.path.join(gen, '%s_headhands_%s.milo_xbox' % (member, k))
                            for k in (first, 'long' if first == 'short' else 'short')) if os.path.exists(p))
    wear = os.path.join(char, member, 'outfit', 'gen', outfit + '.milo_xbox')
    body = c._pm_import(arm, head, raw, member, log)
    clothes = c._pm_import(arm, wear, raw, member, log)
    a0 = set(bpy.data.actions)
    c._activate(arm)
    bpy.ops.import_scene.tbrb_viseme_set(filepath=os.path.join(gen, 'viseme.milo_xbox'), neutral_from_base=True)
    poses, neutral = c.viseme_poses(arm)
    neutral = _fitting_neutral(neutral, log)
    if arm.animation_data:
        arm.animation_data.action = None

    # which bones stay
    keep = {}
    for b in arm.data.bones:
        s = _short(b.name)
        if s in BONES:
            keep[b.name] = BONES[s]
        elif any(w in s.lower() for w in KEEP_WORDS) and not s.startswith('spot'):
            keep[b.name] = s.replace('bone_', '')
    vmap = {b.name: keep[_final_bone(b, keep)] for b in arm.data.bones}

    # the face, sampled at rest and in every shape
    face = [o for o in body if 'hand' not in o.name.lower()]
    _pose(arm, c, poses, neutral, {})
    rest = _coords(body + clothes, context)
    shapes = []
    for k in ('sil', 'PP', 'FF', 'TH', 'DD', 'kk', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'ih', 'oh', 'ou'):
        _pose(arm, c, poses, neutral, VISEMES[k]); shapes.append(('vrc.v_' + k.lower(), _coords(face + clothes, context)))
    _pose(arm, c, poses, neutral, {'l_lids': 1.0, 'r_lids': 1.0}); shapes.append(('Blink', _coords(face + clothes, context)))
    for n in sorted(poses):
        if not n.startswith('head_rot') and any(poses[n].values()):
            _pose(arm, c, poses, neutral, {n: 1.0}); shapes.append(('tbrb_' + n, _coords(face + clothes, context)))

    _pose(arm, c, poses, neutral, {})

    # the clean rig: same joints and bone directions as the game, metres, facing Unity's forward
    turn = Matrix.Scale(INCH, 4) @ Matrix.Rotation(math.pi, 4, 'Z')
    ad = bpy.data.armatures.new('Armature'); ao = bpy.data.objects.new('Armature', ad); new.objects.link(ao)
    c._activate(ao)
    bpy.ops.object.mode_set(mode='EDIT')
    R = Matrix.Rotation(math.pi, 4, 'Z')
    for b in arm.data.bones:
        if b.name not in keep:
            continue
        e = ad.edit_bones.new(keep[b.name])
        M = R @ arm.matrix_world @ (arm.pose.bones[b.name].matrix if 'lid' in b.name else b.matrix_local)
        e.head = M.to_translation() * INCH
        e.tail = e.head + (M.to_3x3().normalized() @ Vector((0, 1, 0))) * 0.02
        e.align_roll(M.to_3x3().normalized() @ Vector((0, 0, 1)))
    for b in arm.data.bones:
        if b.name in keep:
            n = keep[b.name]
            p = REPARENT.get(n) or (keep[_final_bone(b.parent, keep)] if b.parent and _short(b.name) != 'bone_pelvis' else None)
            if p and p != n:
                ad.edit_bones[n].parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')

    # VRChat only moves the mouth on one mesh, so a beard or moustache has to be part of Body
    import numpy as np
    moving = [o for o in clothes if max(float(np.abs(cc[o.name] - rest[o.name]).max()) for _, cc in shapes) > 0.02]
    if moving:
        log("  on the face mesh, so they follow the mouth: " + ', '.join(_short(o.name) for o in moving))

    used, undo = _material_names(body + clothes)
    try:
        B = [_new_mesh(o, rest, shapes if o in face or o in moving else None, turn, vmap, ao, new) for o in body + moving]
        O = [_new_mesh(o, rest, None, turn, vmap, ao, new) for o in clothes if o not in moving]
        B, O = _join(B, 'Body'), _join(O, 'Outfit')
        _fbx(os.path.join(folder, 'avatar.fbx'), [ao, B, O])
    finally:
        for m, n in reversed(undo):
            m.name = n
    names = {_stem(n) for n in used}
    ps = lambda p: os.path.splitext(p.replace(char, ps3_char))[0] + '.milo_ps3' if ps3_char else ''
    hm = {m.name.split('.mat')[0] + '.mat' for o in body for m in o.data.materials if m}
    om = {m.name.split('.mat')[0] + '.mat' for o in clothes for m in o.data.materials if m}
    mats = material_entries(head, ps(head), tx, hm) + material_entries(wear, ps(wear), tx, om - hm)
    eyes = [ao.data.bones[s + 'Eye'].head_local for s in ('Left', 'Right')]
    info = {'mesh': 'avatar.fbx', 'materials': mats, 'eyes': [list(e) for e in eyes], 'shapes': [k for k, _ in shapes],
            'triangles': sum(len(p.vertices) - 2 for o in (B, O) for p in o.data.polygons), 'bones': len(ad.bones)}
    log("  %s %s: %d triangles, %d bones, %d shapes, %d materials" % (
        member, outfit, info['triangles'], info['bones'], len(shapes), len(names)))
    for a in [a for a in bpy.data.actions if a not in a0]:
        bpy.data.actions.remove(a)
    return info


# ------------------------------------------------------------------ the instrument
def _guitar_line(meshes):
    """(middle of the body, top of the neck) in metres, neck up. The line runs through the fretboard, for a PhysBone:
    grab anywhere along the neck and the guitar pivots on its body"""
    import numpy as np

    def cut(z):
        """middle of the wood where the guitar is sliced at height z"""
        p = []
        for o in meshes:
            if o.name.startswith('Strings'):
                continue
            v = np.empty(len(o.data.vertices) * 3, 'f'); o.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
            e = np.empty(len(o.data.edges) * 2, 'i'); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
            a, b = v[e[:, 0]], v[e[:, 1]]
            on = (a[:, 2] - z) * (b[:, 2] - z) < 0
            a, b = a[on], b[on]
            p.append(a + (b - a) * ((z - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None])
        p = np.concatenate(p)
        return (p.min(0) + p.max(0)) / 2 if len(p) else None
    strings = [o for o in meshes if o.name.startswith('Strings')] or meshes
    top = max(v.co.z for o in strings for v in o.data.vertices)
    head = cut(0.0)                                                  # the game's own origin is mid-body
    low, high = cut(top * 0.6), cut(top * 0.85)
    head = Vector((0.0, float(head[1]), 0.0)) if head is not None else Vector()
    if low is None or high is None:
        return head, Vector((0.0, head.y, top))
    tail = high + (high - low) * ((top - high[2]) / (high[2] - low[2]))
    return head, Vector([float(x) for x in tail])


def export_instrument(context, char, inst, folder, tx, ps3_char, log):
    c = _core()
    sc = context.scene
    coll = bpy.data.collections.new('_tbrb_inst'); sc.collection.children.link(coll)
    path = os.path.join(char, 'instrument', 'gen', inst + '.milo_xbox')
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(filepath=path, import_collisions=False))
    arm = next(o for o in objs if o.type == 'ARMATURE')
    c._activate(arm)
    objs += c._new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(filepath=path, import_textures=False,
                                                                    parent_to_armature=True))
    c._into(objs, coll)
    ms = [o for o in objs if o.type == 'MESH' and 'shadow' not in o.name.lower()]
    turn = Matrix.Scale(INCH, 4) @ Matrix.Rotation(math.pi, 4, 'Z')
    used, undo = _material_names(ms)
    rigged = inst.startswith('drum')
    bones = {}
    try:
        if rigged:
            ad = arm.data.copy(); ao = bpy.data.objects.new('Armature', ad); coll.objects.link(ao)
            ad.transform(turn @ arm.matrix_world)
            vmap = {b.name: _short(b.name) for b in arm.data.bones}
            for b in ad.bones:
                b.name = _short(b.name)
            out = [_join([_new_mesh(o, None, None, turn, vmap, ao, coll) for o in ms], 'Kit')]
            from . import unity_play
            play = unity_play.kit_play(context, char, arm, ao, out[0], coll, log)
            bones = {'play': play} if play else {}
            _fbx(os.path.join(folder, inst + '.fbx'), [ao] + out, anim=bool(play))
        else:
            out = []
            for o in ms:
                me = o.data.copy(); me.transform(turn @ o.matrix_world)
                n = bpy.data.objects.new('Strings' if 'string' in o.name else 'Guitar', me)
                n.vertex_groups.clear(); coll.objects.link(n); out.append(n)
            head, tail = _guitar_line(out)
            ad = bpy.data.armatures.new('Armature'); ao = bpy.data.objects.new('Armature', ad); coll.objects.link(ao)
            c._activate(ao)
            bpy.ops.object.mode_set(mode='EDIT')
            a = ad.edit_bones.new('Guitar'); a.head, a.tail = head, tail
            b = ad.edit_bones.new('Guitar_End'); b.head, b.tail = tail, tail + (tail - head).normalized() * 0.03
            b.parent = a
            bpy.ops.object.mode_set(mode='OBJECT')
            for n in out:
                n.vertex_groups.new(name='Guitar').add(range(len(n.data.vertices)), 1.0, 'REPLACE')
                n.modifiers.new('Armature', 'ARMATURE').object = ao
                n.parent = ao
            out = [_join(out, 'Guitar_Mesh')]
            _fbx(os.path.join(folder, inst + '.fbx'), [ao] + out)
            bones = {'guitarBone': [list(head), list(tail)]}
    finally:
        for m, n in reversed(undo):
            m.name = n
    ps3 = os.path.join(ps3_char, 'instrument', 'gen', inst + '.milo_ps3') if ps3_char else ''
    info = {'mesh': inst + '.fbx', 'rigged': True, **bones, 'materials': material_entries(path, ps3, tx, used),
            'triangles': sum(len(p.vertices) - 2 for o in out for p in o.data.polygons)}
    log("  %s: %d triangles, %d materials" % (inst, info['triangles'], len(used)))
    return info


def export_avatar(context, root, member, outfit, instrument, out_dir, ps3_root='', log=print):
    """everything for one Beatle. The open scene isn't touched: the work happens in a scratch scene"""
    char = os.path.join(root, 'char')
    ps3 = os.path.join(ps3_root, 'char') if ps3_root and os.path.isdir(os.path.join(ps3_root, 'char')) else ''
    name = '%s_%s' % (member, outfit)
    folder = os.path.join(out_dir, name)
    os.makedirs(folder, exist_ok=True)
    tx = Textures(os.path.join(folder, 'Textures'), log)
    prev = context.window.scene
    sc = bpy.data.scenes.new('_tbrb_unity')
    before = {k: set(getattr(bpy.data, k)) for k in ('objects', 'meshes', 'armatures', 'materials', 'images', 'collections', 'actions')}
    context.window.scene = sc
    try:
        man = {'format': 1, 'name': name, 'member': member, 'outfit': outfit, 'instrument': instrument or '',
               'hasPS3': bool(ps3), 'avatar': export_beatle(context, char, member, outfit, folder, tx, ps3, log)}
        if instrument:
            man['prop'] = export_instrument(context, char, instrument, folder, tx, ps3, log)
            from . import unity_play
            man['play'] = unity_play.export_play(context, char, member, instrument, folder, man['prop'], log)
        with open(os.path.join(folder, 'manifest.json'), 'w') as f:
            json.dump(man, f, indent=1)
    finally:
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        context.window.scene = prev
        bpy.data.scenes.remove(sc)
        for k in ('objects', 'collections', 'meshes', 'armatures', 'materials', 'images', 'actions'):
            for x in [x for x in getattr(bpy.data, k) if x not in before[k]]:
                getattr(bpy.data, k).remove(x)
    return folder, man


# ------------------------------------------------------------------ in Blender's interface
FOLDERS = ('root', 'ps3_root', 'out_dir')


def _memory():
    return os.path.join(bpy.utils.user_resource('CONFIG', create=True), 'tbrb_unity_export.json')


def load_folders():
    """the folders used last time"""
    try:
        with open(_memory(), encoding='utf8') as f:
            d = json.load(f)
        return {k: d[k] for k in FOLDERS if isinstance(d.get(k), str) and os.path.isdir(d[k])}
    except (OSError, ValueError):
        return {}


def save_folders(d):
    try:
        with open(_memory(), 'w', encoding='utf8') as f:
            json.dump(d, f, indent=1)
    except OSError:
        pass


_items = {}


def _listing(key, folder, test, extra=()):
    try:
        v = list(extra) + [(n, n, '') for n in sorted(os.path.splitext(f)[0] for f in os.listdir(folder)
                                                      if f.endswith('.milo_xbox')) if test(n)]
    except OSError:
        v = list(extra)
    _items[key] = v or [('', 'none found', '')]
    return _items[key]                      # Blender needs these strings kept alive


def _outfits(self, context):
    return _listing('o', os.path.join(bpy.path.abspath(self.root), 'char', self.member, 'outfit', 'gen'), lambda n: True)


def _instruments(self, context):
    return _listing('i', os.path.join(bpy.path.abspath(self.root), 'char', 'instrument', 'gen'),
                    lambda n: n.startswith(('guitar', 'bass', 'drum')), [('NONE', 'No instrument', '')])


class EXPORT_OT_tbrb_unity(bpy.types.Operator):
    """Export one Beatle with an outfit, VRChat visemes and an instrument, ready for the TBRB Unity scripts"""
    bl_idname = "export_scene.tbrb_unity"
    bl_label = "Export TBRB Avatar (Unity / VRChat)"
    bl_options = {'REGISTER'}
    root: StringProperty(name="Xbox game files", subtype='DIR_PATH', description="The folder that holds char")
    ps3_root: StringProperty(name="PS3 game files", subtype='DIR_PATH',
                             description="Optional: adds the PS3 normal maps, so Unity can switch to the PS3 look")
    member: EnumProperty(name="Beatle", items=[(m, m.capitalize(), "") for m in ('john', 'paul', 'george', 'ringo')])
    outfit: EnumProperty(name="Outfit", items=_outfits)
    instrument: EnumProperty(name="Instrument", items=_instruments)
    out_dir: StringProperty(name="Export to", subtype='DIR_PATH', description="A folder inside your Unity project's Assets")

    def invoke(self, context, event):
        for k, v in load_folders().items():
            if not getattr(self, k):
                setattr(self, k, v)
        return context.window_manager.invoke_props_dialog(self, width=460)

    def execute(self, context):
        if not self.outfit:
            self.report({'ERROR'}, "No outfits found: the Xbox folder should be the one that holds char"); return {'CANCELLED'}
        if not os.path.isdir(bpy.path.abspath(self.out_dir)):
            self.report({'ERROR'}, "Pick a folder to export to"); return {'CANCELLED'}
        save_folders({k: getattr(self, k) for k in FOLDERS})
        folder, man = export_avatar(context, bpy.path.abspath(self.root), self.member, self.outfit,
                                    '' if self.instrument in ('', 'NONE') else self.instrument,
                                    bpy.path.abspath(self.out_dir), bpy.path.abspath(self.ps3_root),
                                    lambda s: print("[TBRB Unity]" + s))
        self.report({'INFO'}, "Exported %s to %s" % (man['name'], folder))
        return {'FINISHED'}


class VIEW3D_PT_tbrb_unity(bpy.types.Panel):
    bl_label = "Unity / VRChat export"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "TBRB"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        self.layout.operator(EXPORT_OT_tbrb_unity.bl_idname, text="Export a Beatle", icon='EXPORT')


def register():
    bpy.utils.register_class(EXPORT_OT_tbrb_unity)
    bpy.utils.register_class(VIEW3D_PT_tbrb_unity)


def unregister():
    bpy.utils.unregister_class(VIEW3D_PT_tbrb_unity)
    bpy.utils.unregister_class(EXPORT_OT_tbrb_unity)
