"""What the Unity / VRChat export is made of: textures and material values, the avatar's rig and face shapes, and the
instruments. unity_wardrobe.py puts them together, unity_play.py adds what playing needs.

The visemes were measured from the 44 on-disc songs: which face shapes the game's lip sync uses while each sound is sung.
"""
import math
import os
import struct
import sys
import zlib

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import wii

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


def normal_map(ti, t):
    """an Xbox normal map (two channels, the down one first) as an ordinary one, green up. The toolset's own decode_normal moves
    maps with a tilted background back to flat since 2027. The game doesn't, and its PS3 copies have the same tilt"""
    import numpy as np
    raw = np.asarray(ti.decode_rgba(t), np.float32)
    x, y = raw[..., 1] / 127.5 - 1, 1 - raw[..., 0] / 127.5
    out = np.full(raw.shape, 255, np.float32)
    for i, v in enumerate((x, y, np.sqrt(np.clip(1 - x * x - y * y, 0, 1)))):
        out[..., i] = (v + 1) * 127.5
    return out


class Textures:
    """collects materials' textures from a milo (and the milos it shares with) and writes them once"""
    def __init__(self, folder, log):
        self.folder, self.log, self.done, self.files, self.songs = folder, log, {}, set(), {}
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

    def write(self, texs, name, normal=False, ps3=''):
        """-> file name (relative to Textures) or ''. ps3: the Xbox map's file name, when this is its PS3 version"""
        import numpy as np
        if not name:
            return ''
        name, t = self._pixels(texs, name)
        if t is None:
            return ''
        key = (bool(ps3), _stem(name), zlib.crc32(t['data']))
        if ps3:
            rel = 'PS3/' + ps3
            if rel in self.files:
                return rel
        else:
            if key in self.done:
                return self.done[key]
            rel, n = _stem(name) + '.png', 1                             # two outfits can use one name for two pictures
            while rel.lower() in self.files:
                n += 1
                rel = '%s_%d.png' % (_stem(name), n)
        if ps3:
            t = dict(t, data=bytes(self.ti._byteswap16(t['data'])))       # the decoder expects Xbox byte order
            px = np.array(self.ti.decode_rgba(t))
            if normal:
                px[..., 1] = 255 - px[..., 1]                             # green up, like the Xbox maps we write
            os.makedirs(os.path.join(self.folder, 'PS3'), exist_ok=True)
        elif normal and t['encoding'] == self.ti.ENC_ATI2:
            px = np.array(normal_map(self.ti, t))
        else:
            px = np.array(self.ti.decode_rgba(t))
        if px.dtype.kind == 'f':
            px = np.clip(px * (255 if px.max() <= 1.001 else 1), 0, 255)
        write_png(os.path.join(self.folder, *rel.split('/')), px)
        self.done[key] = rel
        self.files.add(rel if ps3 else rel.lower())
        return rel

    def song(self, path, name, normal, song):
        """a picture from a custom song's milo, of either console"""
        import numpy as np
        if not path:
            return ''
        if path not in self.songs:
            self.songs[path] = self.ti.read_milo_materials(path)[0]
        t = self.songs[path].get(name)
        if not t or not t.get('data'):
            self.log("  %s has no picture %s" % (song, name)); return ''
        rel = 'dlc_%s_%s.png' % (song, _stem(name))
        if rel in self.files:
            return rel
        ps3 = path.endswith('_ps3')
        if ps3:
            t = dict(t, data=bytes(self.ti._byteswap16(t['data'])))       # the decoder expects Xbox byte order
        if normal and not ps3 and t['encoding'] == self.ti.ENC_ATI2:
            px = np.array(normal_map(self.ti, t))
        else:
            px = np.array(self.ti.decode_rgba(t))
            if normal and ps3:
                px[..., 1] = 255 - px[..., 1]                             # green up, like the Xbox maps we write
        if px.dtype.kind == 'f':
            px = np.clip(px * (255 if px.max() <= 1.001 else 1), 0, 255)
        write_png(os.path.join(self.folder, rel), px)
        self.files.add(rel)
        return rel

    def cube(self, path):
        """the kit's CubeTex: six DXT1 faces, written untouched for Unity (Cubemap.SetPixelData)"""
        ti = self.ti
        body = ti.read_milo_container_body(open(path, 'rb').read())
        ents = ti._read_dir_entries(body)[3]
        for (ty, name), (a, b) in zip(ents, ti._entry_spans(body, len(ents))):
            if ty != 'CubeTex':
                continue
            got = self.cube_faces(body[a:b], _stem(name) + '_' + os.path.basename(path).split('.')[0] + '.bytes')
            if got:
                return got
        return None

    def cube_faces(self, d, fn):
        ti, faces, p = self.ti, [], 0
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
        nrm, det = tx.write(texs, s.get('normal'), True), tx.write(texs, s.get('detail_normal'), True)
        e = {'name': _stem(n), 'variation': int(s.get('shader_variation') or 0),
             'color': [float(x) for x in s['color']],
             'diffuse': tx.write(texs, s.get('diffuse')), 'normal': nrm, 'specular': spec, 'detail': det,
             'normalPS3': tx.write(p3, s.get('normal'), True, nrm) if p3 and nrm else '',
             'detailPS3': tx.write(p3, s.get('detail_normal'), True, det) if p3 and det else '',
             'detailTiling': float(s.get('detail_tiling') or 1), 'detailStrength': float(s.get('detail_strength') or 0),
             'deNormal': float(s.get('de_normal') or 0),
             'specRGB': [float(x) for x in s.get('specular_rgb') or (0, 0, 0)], 'specPower': float(s.get('specular_power') or 0),
             'spec2RGB': [float(x) for x in s.get('specular2_rgb') or (0, 0, 0)],
             'rimRGB': [float(x) for x in s.get('rim_rgb') or (0, 0, 0)], 'rimPower': float(s.get('rim_power') or 0),
             'rimAlways': bool(s.get('rim_always_show')), 'cull': bool(s.get('cull')),
             'transparent': int(s.get('blend') or 1) == 3, 'zWrite': int(s.get('z_mode', 1)) in (1, 3), 'alphaCut': bool(s.get('alpha_cut')),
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


def _pose(arm, c, poses, neutral, weights):
    """the game's face: its neutral pose, with the weighted shapes added on top"""
    neutral = neutral or {'loc': {}, 'quat': {}, 'euler': {}}
    loc, quat, euler = c.blend_visemes([(w, poses[n]) for n, w in weights.items() if n in poses])
    for pb in arm.pose.bones:
        b = pb.name
        pb.matrix_basis = Matrix()
        if BONES.get(_short(b)) in ('Head', 'Neck'):                 # one of Ringo's shapes turns his whole head
            continue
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


def kept_bones(arm):
    """{game bone: avatar bone} for the bones an avatar needs"""
    keep = {}
    for b in arm.data.bones:
        s = _short(b.name)
        if s in BONES:
            keep[b.name] = BONES[s]
        elif any(w in s.lower() for w in KEEP_WORDS) and not s.startswith('spot'):
            keep[b.name] = s.replace('bone_', '')
    return keep


def face_shapes(arm, poses, neutral, obs, context):
    """[(shape key, {object: coords})]: the 15 visemes, Blink, and every face shape of the game's by itself"""
    c = _core()
    out = []
    straight_tongue(poses, neutral)
    for k in ('sil', 'PP', 'FF', 'TH', 'DD', 'kk', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'ih', 'oh', 'ou'):
        _pose(arm, c, poses, neutral, VISEMES[k]); out.append(('vrc.v_' + k.lower(), _coords(obs, context)))
    _pose(arm, c, poses, neutral, {'l_lids': 1.0, 'r_lids': 1.0}); out.append(('Blink', _coords(obs, context)))
    for n in sorted(poses):
        if not n.startswith('head_rot') and any(poses[n].values()):
            _pose(arm, c, poses, neutral, {n: 1.0}); co = _coords(obs, context)
            if n == 'tongue_out':
                _stick_out(arm, c, poses, neutral, obs, context, co)
            out.append(('tbrb_' + n, co))
    return out


def straight_tongue(poses, neutral):
    """Ringo's resting face has his tongue a quarter inch to the left, and only a wide open mouth brings it back"""
    for e in [neutral or {}] + [v for k, v in poses.items() if k not in ('tongue_left', 'tongue_right')]:
        for b, v in e.get('loc', {}).items():
            if 'bone_tongue1' in b:
                v[2] = 0.0


def _stick_out(arm, c, poses, neutral, obs, context, co):
    """The game's tongue_out never leaves the mouth. For the "Tongue Out" face it's drawn out until the tip is over the lip."""
    import numpy as np
    tongue = [o.name for o in obs if 'tongue' in o.name]
    if not tongue:
        return
    _pose(arm, c, poses, neutral, {k: v for k, v in (('tongue_out', 1.0), ('jaw_open', 0.4), ('l_smile_open', 0.4), ('r_smile_open', 0.4)) if k in poses})
    now = _coords(obs, context)
    t = np.concatenate([now[n] for n in tongue])
    lo, hi, mid = t[:, 1].min(), t[:, 1].max(), (t[:, 2].min() + t[:, 2].max()) / 2      # the face looks along +y, in inches
    lips = np.concatenate([v for n, v in now.items() if 'head' in n])
    lips = lips[(np.abs(lips[:, 0]) < 0.5) & (np.abs(lips[:, 2] - mid) < 0.9)]
    if not len(lips) or hi - lo < 0.1:
        return
    lip = lips[lips[:, 2] < mid][:, 1].max() if (lips[:, 2] < mid).any() else lips[:, 1].max()
    need = lip + 0.55 - hi
    if need <= 0:
        return
    for n in tongue:
        s = np.clip((now[n][:, 1] - lo) / (hi - lo), 0, 1)
        push = need * s ** 1.3
        co[n][:, 1] += push
        co[n][:, 2] -= 0.55 * np.maximum(now[n][:, 1] + push - lip, 0)                       # and hangs down over it


def clean_rig(arm, keep, coll):
    """the avatar's rig: same joints and bone directions as the game, metres, facing Unity's forward"""
    c = _core()
    turn = Matrix.Scale(INCH, 4) @ Matrix.Rotation(math.pi, 4, 'Z')
    ad = bpy.data.armatures.new('Armature'); ao = bpy.data.objects.new('Armature', ad); coll.objects.link(ao)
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
    return ao, turn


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


MIRROR = '_mirrored'           # a left-handed guitar for a right-handed player, or the other way round
SHEA_J160 = 'guitar_rh_gibson62j160_shea'
SAME_MODEL = {SHEA_J160: 'guitar_rh_gibson62j160'}           # guitars the game has no file for: another one's model with its own picture


def game_file(inst):
    """the name of the game's file an instrument comes from"""
    base = inst[:-len(MIRROR)] if inst.endswith(MIRROR) else inst
    return SAME_MODEL.get(base, base)


def _shea_sunburst(char, path):
    """The J-160E on Shea's stage has an older finish: brown at the edge instead of nearly black. The game only kept it at 128 pixels, but
    with the big one's layout. So: its colours on the wood of the stripped J-160E, everything else from the big one -> pixels"""
    import numpy as np
    c = _core(); ti = c.milo_tool('texture_importer')
    px = lambda t: np.array(ti.decode_rgba(t)).astype('f')[..., :3]
    unit = lambda a: a / 255.0 if a.max() > 1.001 else a
    big = unit(px(ti.read_milo_materials(path)[0]['gibson62j160_diff.tex']))
    wood = unit(px(ti.read_milo_materials(os.path.join(char, 'instrument', 'gen', 'guitar_rh_gibson_j160e_stripped.milo_xbox'))[0]['guitar_rh_gibson_j160e_stripped_diff.tex']))
    texs = (c.read_milo_set(os.path.join(os.path.dirname(char), 'world', 'shea', 'gen', 'shea.milo_xbox')) or {}).get('texs') or {}
    small = unit(px(ti.parse_tex(texs['gibson62j160_diff.tex'], 'gibson62j160_diff.tex')))
    n, k = small.shape[0], big.shape[0] // small.shape[0]
    mean = lambda a: a.reshape(n, k, n, k, -1).mean((1, 3))
    y, x = np.mgrid[0:n * k, 0:n * k] * 512 // (n * k)
    top = (x < 220) & (y > 92) & (y < 440) & (wood.mean(2) > .24) & (wood[..., 0] > wood[..., 2] * 1.45)      # the wooden top, by its colour
    on = mean(top[..., None].astype('f'))[..., 0] > .97
    ratio = np.where(on[..., None], (small + .01) / (mean(wood) + .01), 0); w = on.astype('f')
    for _ in range(12):                                       # carry the colours past the edge, so it doesn't fray
        r2, w2 = ratio.copy(), w.copy()
        for d, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            r2 += np.roll(ratio, d, ax); w2 += np.roll(w, d, ax)
        hole = (w == 0) & (w2 > 0); ratio[hole] = r2[hole] / w2[hole][:, None]; w[hole] = 1
    at = np.clip((np.arange(n * k) + .5) / k - .5, 0, n - 1); lo = np.floor(at).astype(int); hi = np.minimum(lo + 1, n - 1); f = (at - lo).astype('f')
    row = ratio[lo] * (1 - f)[:, None, None] + ratio[hi] * f[:, None, None]
    up = row[:, lo] * (1 - f)[None, :, None] + row[:, hi] * f[None, :, None]
    return np.clip(np.where(top[..., None], wood * up, big), 0, 1)


def _own_picture(char, inst, path, folder, tx, entries, log):
    """gives a guitar out of SAME_MODEL its picture. One you made yourself wins: put it in a folder `own`, next to the export's"""
    import shutil
    import numpy as np
    fn = 'gibson62j160_shea_diff.png'; to = os.path.join(tx.folder, fn); own = os.path.join(os.path.dirname(os.path.dirname(folder)), 'own', fn)
    if os.path.isfile(own):
        shutil.copyfile(own, to)
    else:
        rgb = _shea_sunburst(char, path)
        write_png(to, (np.dstack([rgb, np.ones(rgb.shape[:2], 'f')]) * 255 + .5).astype('u1'))
    tx.files.add(fn)
    for e in entries:
        if e['diffuse'].lower() == 'gibson62j160_diff.png':
            e['diffuse'], e['file'] = fn, 'gibson62j160_shea'         # the name has to stay what the model calls it
    log("  %s: %s" % (inst, 'your own picture' if os.path.isfile(own) else "Shea's colours on the HD wood"))


def export_instrument(context, char, inst, folder, tx, ps3_char, log, member='ringo', wii_root=''):
    c = _core()
    sc = context.scene
    coll = bpy.data.collections.new('_tbrb_inst'); sc.collection.children.link(coll)
    base, flip = (inst[:-len(MIRROR)], True) if inst.endswith(MIRROR) else (inst, False)
    base = game_file(base)
    path = os.path.join(char, 'instrument', 'gen', base + '.milo_xbox')
    premier = inst == wii.PREMIER
    if premier:
        wii.enable()
        path = os.path.join(wii_root, *wii.PREMIER_FILE.split('/'))
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(filepath=path, import_collisions=False))
    arm = next(o for o in objs if o.type == 'ARMATURE')
    c._activate(arm)
    objs += c._new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(filepath=path, import_textures=False,
                                                                    parent_to_armature=True))
    c._into(objs, coll)
    ms = [o for o in objs if o.type == 'MESH' and 'shadow' not in o.name.lower()]
    if premier:
        wii.lend_bones(ms)
    turn = Matrix.Scale(INCH, 4) @ Matrix.Rotation(math.pi, 4, 'Z')
    if flip:
        turn = Matrix.Scale(-1, 4, Vector((1, 0, 0))) @ turn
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
            if premier:
                old = bpy.data.materials.get('premier_metal')
                if old:
                    old.name = 'premier_metal_hold'
                n = wii.premier_metal(out[0], os.path.join(tx.folder, wii.METAL_MAP))
                used.add('premier_metal.mat')
                log("  baked normals for %d faces of the kit's metal" % n)
            from . import unity_play
            play = unity_play.kit_play(context, char, arm, ao, out[0], coll, log, member)
            bones = {'play': play} if play else {}
            _fbx(os.path.join(folder, inst + '.fbx'), [ao] + out, anim=bool(play))
        else:
            out = []
            for o in ms:
                me = o.data.copy(); me.transform(turn @ o.matrix_world)
                if flip:
                    me.flip_normals()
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
    ps3 = os.path.join(ps3_char, 'instrument', 'gen', base + '.milo_ps3') if ps3_char else ''
    mats = wii.premier_materials(char, path, tx, used) if premier else material_entries(path, ps3, tx, used)
    if inst.startswith(SHEA_J160):
        _own_picture(char, inst, path, folder, tx, mats, log)
    info = {'mesh': inst + '.fbx', 'rigged': True, **bones, 'materials': mats,
            'triangles': sum(len(p.vertices) - 2 for o in out for p in o.data.polygons)}
    log("  %s: %d triangles, %d materials" % (inst, info['triangles'], len(used)))
    return info
