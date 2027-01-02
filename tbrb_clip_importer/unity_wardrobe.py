"""One Beatle with his whole wardrobe, for Unity / VRChat: every outfit, hairstyle, moustache, pair of glasses, hat and
instrument you ask for, on one rig, like the Garry's Mod bodygroup models.

It runs in a Blender of its own, in the background, so the Blender you have open isn't touched. TBRB > Beatle Maker in
Unity starts it and reads the log. By hand:

    blender -b --python-expr "import tbrb_clip_importer.unity_wardrobe as w; w.run_job(r'job.json')"

job.json: {"root": <folder with char>, "ps3_root": "", "out_dir": <folder in Assets>, "member": "john",
           "outfits": ["sullivan", ...], "instruments": ["guitar_rh_ricken_325bigsby", ...], "props": ["mic_sullivan", ...],
           "wii_root": "", "dlc_root": <folder with custom songs and their songs.dta>, "dlc": ["yourmothershould", ...], "log": <file>}
Instruments can be swapped: anyone can have a drum_*, and a guitar for the other hand works with _mirrored after its name.

    <out_dir>/<member>/avatar.fbx     Body (head, facial hair, shape keys), Hands_*, Outfit_*, and a mesh per hairstyle etc.
    <out_dir>/<member>/<instrument>.fbx, poses.fbx, refs.fbx, Textures/, manifest.json
"""
import json
import math
import os
import re
import struct
import time
import traceback

import bpy
from mathutils import Matrix, Vector

from . import unity_avatar as ua
from . import unity_beard, unity_dlc
from . import wii

CATS = [   # first match wins, anything else is the outfit itself
    ('Jewellery', r'^obj(ring|watch|gold)|_ring|watch|necklace|chain'),
    ('Hats & Masks', r'accessory|mask|hat\b|_hat|cap\b'),
    ('Facial Hair', r'sideburn|stache|beard|facehair|goatee'),
    ('Hair', r'hair'),
    ('Glasses', r'glass|lens'),
    ('Headphones', r'headphone'),
]
SKIP = re.compile(r'placeholder|_lod0[1-9]|lod[1-9]|shadow|^blend_', re.I)
NOT_WORN = ('silhouette',)                                    # the black cut-outs of Cavern 2
VARIANT = re.compile(r'_(alt|hdp)$|_alt_hdp$')
LABELS = {'cavern': 'Cavern', 'sullivan': 'Ed Sullivan', 'shea': 'Shea Stadium', 'budokan': 'Budokan', 'revolver': 'Revolver',
          'straw': 'Strawberry Fields', 'sgtpepper': 'Sgt. Pepper', 'love': 'All You Need Is Love', 'walrus': 'Walrus',
          'yellow': 'Yellow Submarine', 'sixtyeight': '1968', 'sixtynine': '1969', 'rooftop': 'Rooftop'}
ERAS = [('cv', 'Cavern'), ('cav', 'Cavern'), ('sul', 'Ed Sullivan'), ('shea', 'Shea Stadium'), ('bud', 'Budokan'), ('rev', 'Revolver'),
        ('str', 'Strawberry Fields'), ('sgt', 'Sgt. Pepper'), ('pep', 'Sgt. Pepper'), ('love', 'Love'), ('lv', 'Love'),
        ('wal', 'Walrus'), ('yel', 'Yellow Submarine'), ('sixtyeight', '1968'), ('68', '1968'), ('sixtynine', '1969'), ('roof', 'Rooftop')]
KINDS = [('sideburn', 'Sideburns'), ('stache', 'Moustache'), ('beard', 'Beard'), ('facehair', 'Beard'), ('goatee', 'Goatee'), ('mask', 'Mask')]


def outfit_label(o):
    base = VARIANT.sub('', o)
    n = re.search(r'\d+$', base)
    key = re.sub(r'\d+$', '', base)
    s = LABELS.get(key, key.capitalize()) + (' %d' % int(n.group()) if n else '')
    return s + (' (other)' if '_alt' in o else ' (studio)' if '_hdp' in o else '')


def _name(o):
    return re.sub(r'\.mesh.*$|\.\d{3}$', '', o.name)


def _cat(n):
    n = n.lower()
    return next((c for c, p in CATS if re.search(p, n)), None)


def _era(n):
    n = '_' + re.sub(r'^[jpgr]_', '', n.lower())
    return next((v for k, v in ERAS if '_' + k in n), '')


class _Library:
    """materials by what they are, so the same trousers in five outfits are one material"""
    def __init__(self):
        self.by, self.names, self.entries = {}, {}, []

    def add(self, e):
        """gives entry e its material file name -> (file name, whether it's new)"""
        key = json.dumps({k: v for k, v in e.items() if k not in ('name', 'file')}, sort_keys=True)
        if key in self.by:
            e['file'] = self.by[key]; return e['file'], False
        first = f = e.get('file') or e['name']; n = 1
        while f.lower() in self.names:
            n += 1; f = '%s_%d' % (first, n)
        self.by[key] = f; self.names[f.lower()] = key; e['file'] = f
        return f, True


FUR = ('layers', 'thickness', 'curvature', 'shellOut', 'falloff', 'stretch', 'slide', 'gravity', 'fluidity')


def _fur(path):
    """{material: its Fur object's settings} for the furry parts of an outfit. Lengths are in inches"""
    c = ua._core()
    hx = c._fb_milo(path) or {}
    out = {}
    for (t, n), ch in (hx.get('fx') or {}).items():
        if t != 'Fur' or len(ch) < 85:
            continue
        v = struct.unpack_from('>i16f', ch, 17)
        if 2 <= v[0] <= 32 and 0.0 < v[1] < 12.0:
            f = dict(zip(FUR, v[:9]), roots=list(v[9:13]), ends=list(v[13:17]))
            out.update({mn: f for mn, m in hx['mats'].items() if struct.pack('>I', len(n)) + n.encode() in m})
    return out


def _grow_fur(o, slots):
    """the game draws a furry mesh once per layer, and its shader pushes each one out and lets it sag. The layers are real
    here, all in the same place: the second UV set says which one a face belongs to (x: 0 = innermost .. 1 = outermost,
    y: its number / how many), and TBRB/Character does the pushing. They're in order, inside to outside, so they blend
    over each other. slots: {material slot: settings}"""
    import bmesh
    import numpy as np
    o.data.uv_layers.new(name='fur', do_init=False)
    grown = [o]
    for k in range(1, max(f['layers'] for f in slots.values())):
        me = o.data.copy()
        d = o.copy(); d.data = me
        for c in o.users_collection:
            c.objects.link(d)
        uv = np.zeros(len(me.loops) * 2, 'f')
        for p in me.polygons:
            f = slots.get(p.material_index)
            if f:
                for i in p.loop_indices:
                    uv[2 * i], uv[2 * i + 1] = k / (f['layers'] - 1), k / f['layers']
        me.uv_layers['fur'].data.foreach_set('uv', uv)
        b = bmesh.new(); b.from_mesh(me)
        bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index not in slots or k >= slots[f.material_index]['layers']], context='FACES')
        b.to_mesh(me); b.free()
        grown.append(d)
    ua._join(grown, o.name)


def with_variants(outfits, there):
    """the outfits asked for, each with its alternates: that's where the hats, glasses and headphones are"""
    c = ua._core()
    want = {VARIANT.sub('', o) for o in outfits}
    return sorted((o for o in there if VARIANT.sub('', o) in want and not o.startswith(NOT_WORN)), key=c._pm_outfit_key)


def export_wardrobe(context, char, ps3_char, member, outfits, folder, tx, lib, log, beard=None, songs=None):
    import numpy as np
    c = ua._core()
    sc = context.scene
    raw = bpy.data.collections.new('_raw'); sc.collection.children.link(raw)
    new = bpy.data.collections.new('_new'); sc.collection.children.link(new)
    gen = os.path.join(char, member, 'gen')
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_skeleton(
        filepath=os.path.join(gen, member + '_skeleton.milo_xbox'), import_collisions=False))
    arm = next(o for o in objs if o.type == 'ARMATURE')
    c._into(objs, raw)
    ps = lambda p: os.path.splitext(p.replace(char, ps3_char))[0] + '.milo_ps3' if ps3_char else ''
    mats, mat_list, look = {}, [], {'': ''}                   # look: material -> its picture, enough to tell two pieces apart

    named = {b.name for b in arm.data.bones}

    def known(e):
        """entry e as a library material"""
        f, fresh = lib.add(e)
        if fresh or f not in mats:
            mats[f] = bpy.data.materials.new('lib:' + f)
            mat_list.append(dict(e, name=f)); look['lib:' + f] = e['diffuse'] or f
        return mats[f]

    def bring(path, want=None, paint=None):
        """a game file's meshes, with library materials. want: only these meshes, paint(mesh, material name, entry) -> entry"""
        obs = [o for o in c._pm_import(arm, path, raw, member, None) if not SKIP.search(_name(o))]
        if want is not None:
            for o in [o for o in obs if re.sub(r'\.\d{3}$', '', _name(o)) not in want]:
                obs.remove(o); bpy.data.objects.remove(o)
        # nearly every hairstyle has a bone_hair_left01 of its own, each somewhere else on his head
        for b in arm.data.bones:
            if b.name not in named:
                b.name = '%s_%s.mesh' % (ua._short(b.name), os.path.basename(path).split('.')[0]); named.add(b.name)
        game = lambda m: m.name.split('.mat')[0] + '.mat'
        used = {game(m) for o in obs for m in o.data.materials if m}
        to, fur, plain = {}, _fur(path), {}
        for e in ua.material_entries(path, ps(path), tx, used):
            was = e['name'] + '.mat'
            if was in fur:
                e.update(fur=fur[was])
            plain[was] = dict(e)
            to[was] = known(e)
        for o in obs:
            slots = {i: fur[game(m)] for i, m in enumerate(o.data.materials) if m and game(m) in fur}
            if slots:
                _grow_fur(o, slots)
            for i, m in enumerate(o.data.materials):
                if m and game(m) in to:
                    new = paint(re.sub(r'\.\d{3}$', '', _name(o)), game(m), plain[game(m)]) if paint else None
                    o.data.materials[i] = known(new) if new else to[game(m)]
        return obs

    pieces, order = {}, {}                                    # signature -> piece name; category -> [names]
    worn = {}                                                 # piece name -> object(s)

    def piece(cat, os_):
        """the piece these meshes are, one for each of its materials: an old one if another outfit has the very same"""
        n = re.sub(r'\.\d+$', '', _name(os_[0]))
        sig = (cat, n.lower())
        if sig not in pieces:
            stem = re.sub(r'\W+', '_', '%s_%s' % (cat.split(' ')[0], re.sub(r'^[jpgr]_', '', n)))
            stem = re.sub(r'_lod00', '', stem); nm, k = stem, 1
            while nm in worn:
                k += 1; nm = '%s_%d' % (stem, k)
            pieces[sig] = nm; worn[nm] = list(os_)
            return nm, True
        return pieces[sig], False

    # head and hands: the early years' set and the later one
    body, hands = [], {}
    for hh in ('short', 'long'):
        p = os.path.join(gen, '%s_headhands_%s.milo_xbox' % (member, hh))
        if not os.path.exists(p):
            continue
        obs = bring(p)
        hands[hh] = [o for o in obs if 'hand' in o.name.lower() or 'nail' in o.name.lower()]
        if not body:
            body = [o for o in obs if o not in hands[hh]]
    base = {re.sub(r'\.\d+$', '', _name(o)).lower() for o in body}
    hand_names = {re.sub(r'\.\d+$', '', _name(o)).lower() for v in hands.values() for o in v}
    late = c.PM_ERA.index('straw')

    also = {}                                             # outfit: others that are the very same clothes
    cats = {k: [] for k in ['Outfit', 'Hair', 'Facial Hair', 'Glasses', 'Hats & Masks', 'Headphones', 'Jewellery']}   # options: (name, label, pieces)
    suits = []                                                # (outfit, signature, objects, {category: option index})
    label = lambda o: called[o][0] if o in called else outfit_label(o)
    called = {}                                               # a custom song's outfit -> (its name, the game outfits it's made of)

    def put_on(of, obs, t0):
        obs = [o for o in obs if re.sub(r'\.\d+$', '', _name(o)).lower() not in base | hand_names]
        mine = {}
        for o in obs:
            mine.setdefault(_cat(_name(o)) or 'Outfit', []).append(o)
        auto = {}
        for cat, os_ in mine.items():
            if cat == 'Outfit':
                continue
            same = {}
            for o in os_:
                same.setdefault(re.sub(r'\.\d+$', '', _name(o)).lower(), []).append(o)
            names = [piece(cat, v)[0] for v in same.values()]
            key = sorted(names)
            opt = next((i for i, x in enumerate(cats[cat]) if sorted(x['pieces']) == key), None)
            if opt is None:
                txt = ' '.join(re.sub(r'\.\d+$', '', _name(o)).lower() for o in os_)
                kinds = [v for k, v in KINDS if k in txt] if cat in ('Facial Hair', 'Hats & Masks') else []
                era = next((e for e in (_era(_name(o)) for o in os_) if e), '') or label(VARIANT.sub('', of))
                lab = (' + '.join(dict.fromkeys(kinds)) + ' (%s)' % era) if kinds else era
                n, k = lab, 1
                while any(x['label'] == n for x in cats[cat]):
                    k += 1; n = '%s %d' % (lab, k)
                cats[cat].append({'name': of, 'label': n, 'pieces': names, 'of': []}); opt = len(cats[cat]) - 1
            own = VARIANT.sub('', of)
            if own not in cats[cat][opt]['of']:
                cats[cat][opt]['of'].append(own)              # the outfits it's worn with, in any version
            auto[cat] = opt
        clothes = mine.get('Outfit', [])
        sig = tuple(sorted((re.sub(r'\.\d+$', '', _name(o)).lower(), len(o.data.vertices), tuple(look[m.name if m else ''] for m in o.data.materials)) for o in clothes))
        plain = next((s for s in suits if s[0] == VARIANT.sub('', of) != of), None)
        studio = plain and ('_hdp' in of or [x[0] for x in plain[1]] == [x[0] for x in sig])     # the same suit, with headphones or so
        if clothes and not studio:
            twin = next((s for s in suits if s[1] == sig), None)
            if twin is None:
                suits.append((of, sig, clothes, auto))
            elif VARIANT.sub('', of) == of:
                also.setdefault(twin[0], []).append(of)           # Ringo's third Pepper suit is his second one
        gone = [o for o in obs if not any(o in s[2] for s in suits) and not any(o in v for v in worn.values())]
        for o in gone:
            bpy.data.objects.remove(o)
        log("  %s: %s (%.0f s)" % (label(of), 'new clothes' if suits and suits[-1][0] == of else 'same clothes, extras only', time.time() - t0))
    for of in outfits:
        t = time.time()
        put_on(of, bring(os.path.join(char, member, 'outfit', 'gen', of + '.milo_xbox')), t)
    if beard:                                                 # in its place already: what comes after may bring moustaches of its own
        cats['Facial Hair'].append({'name': 'big_beard', 'label': unity_beard.LABEL, 'pieces': [unity_beard.HIDE], 'of': []})
    for song in (songs.wanted if songs else ()):
        try:
            dressed = songs.worn(song, member)
        except Exception:
            log("  %s didn't work: %s" % (song, traceback.format_exc())); continue
        if not dressed:
            log("  %s: nothing of his own in it" % songs.titles.get(song, song))
        for of, lab, files, changes in dressed:
            t = time.time(); called[of] = (lab, sorted(files))
            got = []
            for f in sorted(files):
                got += bring(os.path.join(char, member, 'outfit', 'gen', f + '.milo_xbox'), files[f],
                             lambda mesh, mat, e, f=f: unity_dlc.paint(e, changes[(f, mesh)][mat], song, songs, tx, char) if changes.get((f, mesh), {}).get(mat) else None)
            put_on(of, got, t)
    longs = [k for k in ('short', 'long') if hands.get(k)]
    if len(longs) > 1:
        cats['Hands'] = [{'name': k, 'label': k.capitalize(), 'pieces': ['Hands_' + k]} for k in longs]
    for of, _, clothes, auto in suits:
        hh = 'short' if max(c._pm_outfit_key(x)[0] for x in (called[of][1] if of in called else [of])) < late else 'long'
        if len(longs) > 1:
            auto = dict(auto, Hands=longs.index(hh))
        cats['Outfit'].append({'name': of, 'also': also.get(of, []), 'label': label(of), 'pieces': ['Outfit_' + of] + ['Hands_' + k for k in longs if len(longs) == 1],
                               'auto': [{'category': k, 'option': v} for k, v in auto.items()]})

    # the face at rest and in every shape, with whatever sits on it
    a0 = set(bpy.data.actions)
    c._activate(arm)
    c.import_visemes(arm, os.path.join(gen, 'viseme.milo_xbox'), log)
    poses, neutral = c.viseme_poses(arm)
    if arm.animation_data:
        arm.animation_data.action = None
    moves = set()
    for o in body + [o for v in list(hands.values()) + list(worn.values()) + [s[2] for s in suits] for o in v]:
        ids = {g.group for v in o.data.vertices for g in v.groups if g.weight > 0.01}
        for g in o.vertex_groups:
            b = arm.data.bones.get(g.name) if g.index in ids else None
            moves.update(x.name for x in [b] + b.parent_recursive) if b else None
    keep = {b: n for b, n in ua.kept_bones(arm).items() if n in ua.BONES.values() or b in moves}
    vmap = {b.name: keep[ua._final_bone(b, keep)] for b in arm.data.bones}
    allhands = [o for v in hands.values() for o in v]
    suit_obs = [o for s in suits for o in s[2]]
    onface = [o for n, v in worn.items() if n.split('_')[0] in ('Hair', 'Facial', 'Glasses', 'Hats') for o in v]
    other = [o for v in worn.values() for o in v if o not in onface]
    ua._pose(arm, c, poses, neutral, {})
    rest = ua._coords(body + allhands + suit_obs + onface + other, context)
    for o in suit_obs + allhands + other:
        o.hide_viewport = True
    shapes = ua.face_shapes(arm, poses, neutral, body + onface, context)
    ua._pose(arm, c, poses, neutral, {})
    for o in suit_obs + allhands + other:
        o.hide_viewport = False
    context.view_layer.update()
    ao, turn = ua.clean_rig(arm, keep, new)

    # VRChat moves the mouth on one mesh only, so a moustache has to be part of Body. A shape key folds it away instead
    # of a toggle: every point goes to one spot inside his head
    far = {n: max(float(np.linalg.norm(cc[o.name] - rest[o.name], axis=1).max()) for _, cc in shapes for o in v)
           for n, v in worn.items() if v[0] in onface}
    moving = {n for n, d in far.items() if d > (0.02 if n.startswith('Facial') else 0.12)}         # inches
    log("  moved by the face: " + ', '.join('%s %.2f in%s' % (n, d, '' if n in moving else ' (left as it is)') for n, d in sorted(far.items()) if d > 0.02))
    inside = ao.data.bones['Head'].head_local + Vector((0, 0.01, 0.07))
    out, B = [], [ua._new_mesh(o, rest, shapes, turn, vmap, ao, new) for o in body]
    for n in sorted(worn):
        v = worn[n]
        if n in moving:
            for o in v:
                m = ua._new_mesh(o, rest, shapes, turn, vmap, ao, new)
                sk = m.shape_key_add(name='hide_' + n)
                sk.data.foreach_set('co', np.tile(np.array(inside, 'f'), len(m.data.vertices)))
                sk.value = 0
                B.append(m)
        else:
            out.append(ua._join([ua._new_mesh(o, rest, None, turn, vmap, ao, new) for o in v], n))
    if beard:
        try:                                                  # his own moustaches and sideburns say what colour it is
            by = {m: e for e in mat_list for m in ['lib:' + e['name']]}
            own = {}
            for n in sorted(worn):
                for o in worn[n] if n.startswith('Facial') else ():
                    uv = o.data.uv_layers[0].data
                    for q in o.data.polygons:
                        own.setdefault(o.data.materials[q.material_index].name, []).extend(tuple(uv[i].uv) for i in q.loop_indices)
            locks = {m.name for n in worn if n.startswith('Hair') for o in worn[n] for m in o.data.materials if m}
            e = unity_beard.recolour(beard, member, [(by[m], np.array(u)) for m, u in own.items() if m in by], [by[m] for m in sorted(locks) if m in by], folder, tx, log)
            f, _ = lib.add(e)
            mats[f] = bpy.data.materials.new('lib:' + f); mat_list.append(dict(e, name=f))
            eyes = [ao.data.bones[s + 'Eye'].head_local for s in ('Left', 'Right')]
            B.append(unity_beard.grow(beard, unity_beard.skin_of(body), rest, shapes, eyes, turn, ao, new, B[0].data.uv_layers[0].name, mats[f], inside, log))
            moving.add(unity_beard.HIDE)
        except Exception:                                     # he's still worth having without it
            log("  the big beard didn't work: " + traceback.format_exc())
            i = next(i for i, x in enumerate(cats['Facial Hair']) if x['name'] == 'big_beard')
            cats['Facial Hair'].pop(i)
            for x in cats['Outfit']:
                for a in x['auto']:
                    a['option'] -= a['category'] == 'Facial Hair' and a['option'] > i
    for of, _, clothes, _a in suits:
        out.append(ua._join([ua._new_mesh(o, rest, None, turn, vmap, ao, new) for o in clothes], 'Outfit_' + of))
    for hh, v in hands.items():
        if v:
            out.append(ua._join([ua._new_mesh(o, rest, None, turn, vmap, ao, new) for o in v], 'Hands_' + hh))
    Body = ua._join(B, 'Body')
    for o in bpy.data.materials:                              # the names Unity will see
        if not o.name.startswith('lib:'):
            o.name = 'x:' + o.name
    for f, m in mats.items():
        m.name = f
    for cat in cats.values():
        for x in cat:
            x['pieces'] = ['hide_' + p if p in moving else p for p in x['pieces']]
    ua._fbx(os.path.join(folder, 'avatar.fbx'), [ao, Body] + out)
    eyes = [ao.data.bones[s + 'Eye'].head_local for s in ('Left', 'Right')]
    tris = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
    seen = {m.name for o in [Body] + out for m in o.data.materials if m}
    info = {'mesh': 'avatar.fbx', 'materials': [e for e in mat_list if e['name'] in seen], 'eyes': [list(e) for e in eyes],
            'shapes': [k.name for k in Body.data.shape_keys.key_blocks][1:], 'triangles': tris(Body) + sum(map(tris, out)), 'bones': len(ao.data.bones)}
    log("  %d outfits, %s" % (len(suits), ', '.join('%d %s' % (len(v), k.lower()) for k, v in cats.items() if k != 'Outfit' and v)))
    log("  %d meshes, %d triangles in all, %d materials, %d bones" % (len(out) + 1, info['triangles'], len(info['materials']), info['bones']))
    for a in [a for a in bpy.data.actions if a not in a0]:
        bpy.data.actions.remove(a)
    return info, [{'name': k, 'options': v} for k, v in cats.items() if v]


PROPS = [   # (id, label, kind, game file): things to stand in the world
    ('mic_cavern', 'Cavern Mic', 'Mics', 'world/shared/mics/gen/mic_cavern_club'),
    ('mic_sullivan', 'Ed Sullivan Mic', 'Mics', 'world/shared/mics/gen/mic_sullivan'),
    ('mic_shea', 'Shea Stadium Mic', 'Mics', 'world/shared/mics/gen/mic_shea'),
    ('mic_budokan', 'Budokan Mic', 'Mics', 'world/shared/mics/gen/mic_budokan'),
    ('mic_rooftop', 'Rooftop Mic', 'Mics', 'world/shared/mics/gen/mic_rooftop'),
    ('mic_neumann_u47', 'Neumann U47', 'Mics', 'world/shared/mics/gen/neumann_u47_stand02_up'),
    ('mic_neumann_u47_boom', 'Neumann U47 Hanging', 'Mics', 'world/shared/mics/gen/neumann_u47_stand03_down'),
    ('mic_akg_c12', 'AKG C12', 'Mics', 'world/shared/mics/gen/akg_c_12_stand03_down'),
    ('mic_akg_d19', 'AKG D19', 'Mics', 'world/shared/mics/gen/akg_d_19_c_stand01_down'),
    ('amp_ac100_guitar', 'Vox AC100', 'Amps', 'char/prop/amps/gen/ac100_guitar'),
    ('amp_ac100_bass', 'Vox AC100 Bass', 'Amps', 'char/prop/amps/gen/ac100_bass'),
    ('amp_ac50_supertwin', 'Vox AC50 Super Twin', 'Amps', 'char/prop/amps/gen/ac50_supertwin'),
    ('amp_vox_7120', 'Vox 7120', 'Amps', 'char/prop/amps/gen/vox_7120'),
    ('amp_fender_bassman', 'Fender Bassman', 'Amps', 'char/prop/amps/gen/fender_bassman'),
    ('amp_fender_twin', 'Fender Twin Reverb', 'Amps', 'char/prop/amps/gen/fender_twin_reverb'),
    ('amp_ac30_black', 'Vox AC30', 'Amps', 'world/shared/amps/gen/ac_30_black'),
    ('amp_ac30_blonde', 'Vox AC30 Blonde', 'Amps', 'world/shared/amps/gen/ac_30_blonde'),
    ('amp_super_beatle', 'Vox Super Beatle', 'Amps', 'world/shared/amps/gen/super_beatle'),
    ('mic_drum_overhead', 'Drum Overhead', 'Drum Mics', 'world/shared/mics/gen/drum_overhead_stand03_down'),
    ('mic_neumann_km54', 'Neumann KM54', 'Drum Mics', 'world/shared/mics/gen/neumann_km54'),
    ('mic_neumann_km56', 'Neumann KM56', 'Drum Mics', 'world/shared/mics/gen/neumann_km56'),
    ('mic_akg_d19_c', 'AKG D19 C', 'Drum Mics', 'world/shared/mics/gen/akg_d_19_c'),
    ('desk_emi_redd', 'EMI REDD Desk', 'Desks', 'char/prop/mixer/gen/emi_redd_mixer'),
    ('desk_emi_tg', 'EMI TG Desk', 'Desks', 'char/prop/mixer/gen/emi_tg_mixer'),
]


def export_prop(context, root, ps3_root, pid, folder, tx, log):
    """a mic, amp or desk as one plain mesh standing on the floor, its middle over the origin"""
    c = ua._core()
    _, label, kind, rel = next(p for p in PROPS if p[0] == pid)
    path = os.path.join(root, *rel.split('/')) + '.milo_xbox'
    coll = bpy.data.collections.new('_prop'); context.scene.collection.children.link(coll)
    objs = c._new_objects(lambda: bpy.ops.import_scene.tbrb_meshes(filepath=path, import_textures=False, parent_to_armature=False))
    c._into(objs, coll)
    ms = [o for o in objs if o.type == 'MESH' and not SKIP.search(_name(o)) and len(o.data.polygons)]
    context.view_layer.update()
    turn = Matrix.Scale(ua.INCH, 4) @ Matrix.Rotation(math.pi, 4, 'Z')
    used, undo = ua._material_names(ms)
    out = []
    for o in ms:
        me = o.data.copy(); me.transform(turn @ o.matrix_world)
        n = bpy.data.objects.new(pid, me); n.vertex_groups.clear(); coll.objects.link(n); out.append(n)
    P = ua._join(out, pid)
    co = [v.co for v in P.data.vertices]
    lo, hi = Vector([min(v[i] for v in co) for i in range(3)]), Vector([max(v[i] for v in co) for i in range(3)])
    foot = [v for v in co if v.z < lo.z + 0.05]               # the stand's foot, not the boom hanging off it
    mx, my = ((min(v[i] for v in foot) + max(v[i] for v in foot)) / 2 for i in (0, 1))
    P.data.transform(Matrix.Translation((-mx, -my, -lo.z)))
    if pid == 'mic_neumann_km54':                             # the file's pole ends half a metre under its boom: the game never shows that far
        for v in P.data.vertices:
            if 0.5 < v.co.z < 0.9:
                v.co.z += 0.455
    if kind.endswith('Mics'):                                        # its head leans towards the singer
        co = [v.co for v in P.data.vertices]
        top = [v for v in co if v.z > (hi.z - lo.z) * 0.96]
        head = Vector((sum(v.x for v in top), sum(v.y for v in top), 0)) / len(top)
        if head.length > 0.02:
            P.data.transform(Matrix.Rotation(-math.pi / 2 - math.atan2(head.y, head.x), 4, 'Z'))
    elif pid != 'amp_ac30_black':                             # the game stands amps and desks the other way round, but not this one
        P.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
    reach = max([-v.co.y for v in P.data.vertices if v.co.z > 0.6] + [0.0])                 # how far it comes towards him
    ua._fbx(os.path.join(folder, pid + '.fbx'), [P])
    ps3 = os.path.join(ps3_root, *rel.split('/')) + '.milo_ps3' if ps3_root else ''
    info = {'mesh': pid + '.fbx', 'materials': ua.material_entries(path, ps3, tx, used), 'triangles': sum(len(p.vertices) - 2 for p in P.data.polygons)}
    size = hi - lo
    log("  %s: %d triangles, %.2f x %.2f x %.2f m" % (label, info['triangles'], size.x, size.y, size.z))
    return {'name': pid, 'label': label, 'kind': kind, 'part': info, 'size': list(size), 'reach': reach}


def _wipe():
    for k in ('objects', 'collections', 'meshes', 'armatures', 'materials', 'images', 'actions'):
        d = getattr(bpy.data, k)
        for x in list(d):
            d.remove(x)


def export_member(context, root, ps3_root, member, outfits, instruments, props, out_dir, log, wii_root='', dlc_root='', dlc=()):
    from . import unity_loops, unity_play
    char = os.path.join(root, 'char')
    ps3 = os.path.join(ps3_root, 'char') if ps3_root and os.path.isdir(os.path.join(ps3_root, 'char')) else ''
    folder = os.path.join(out_dir, member)
    os.makedirs(folder, exist_ok=True)
    mf = os.path.join(folder, 'manifest.json')
    try:
        old = set(json.load(open(mf)).get('files') or ())
    except (OSError, ValueError):
        old = set()
    there = [os.path.splitext(f)[0] for f in os.listdir(os.path.join(char, member, 'outfit', 'gen')) if f.endswith('.milo_xbox')]
    tx, lib = ua.Textures(os.path.join(folder, 'Textures'), log), _Library()
    _wipe()
    man = {'format': 2, 'name': member, 'member': member, 'hasPS3': bool(ps3), 'songs': list(dlc) if dlc_root else []}
    songs = None
    if dlc and dlc_root:
        try:
            songs = unity_dlc.Songs(dlc_root, char, ua._core(), log); songs.wanted = list(dlc)
        except OSError as e:
            log("  no custom songs: %s" % e)
    beard = None
    if member != 'paul':                                      # he has it already
        try:
            beard = unity_beard.borrow(context, char, ps3, tx, log)
        except Exception:
            log("  couldn't read Paul's beard: " + traceback.format_exc())
        _wipe()
    man['avatar'], man['wardrobe'] = export_wardrobe(context, char, ps3, member, with_variants(outfits, there), folder, tx, lib, log, beard, songs)
    man['instruments'] = []
    for i in instruments:
        _wipe()
        part = ua.export_instrument(context, char, i, folder, tx, ps3, log, member, wii_root)
        for e in part['materials']:
            lib.add(e)
        man['instruments'].append({'name': i, 'kind': i.split('_')[0], 'part': part})
    if instruments:
        _wipe()
        guitars = [x['part'] for x in man['instruments'] if x['kind'] != 'drum']
        man['play'] = unity_play.export_play(context, char, member, folder, len(guitars) < len(instruments), guitars, log)
    _wipe()
    try:
        kits = [(i['name'], os.path.join(wii_root, *wii.PREMIER_FILE.split('/')) if i['name'] == wii.PREMIER else
                 os.path.join(char, 'instrument', 'gen', i['name'] + '.milo_xbox'), i['part']['play']['pads'])
                for i in man['instruments'] if i['kind'] == 'drum' and i['part'].get('play')]
        guitar = next((ua.game_file(i) for i in instruments if not i.startswith('drum') and not i.endswith(ua.MIRROR)), None)
        man['loops'] = unity_loops.export_loops(context, char, member, folder, kits, guitar, log, wii_root)
    except Exception:                                         # he's still worth having without them
        log("  loops didn't work: " + traceback.format_exc()); man['loops'] = []
    man['props'] = []
    for i in props:
        _wipe()
        try:
            pr = export_prop(context, root, ps3_root if ps3 else '', i, folder, tx, log)
        except Exception as e:                                # one odd prop shouldn't cost the whole avatar
            log("  %s didn't work: %s" % (i, e)); continue
        for e in pr['part']['materials']:
            lib.add(e)
        man['props'].append(pr)
    files = ['avatar.fbx'] + [i + '.fbx' for i in instruments] + [p['name'] + '.fbx' for p in man['props']] + (['poses.fbx', 'refs.fbx'] if instruments else []) + (['loops.fbx'] if man['loops'] else [])
    for d, _, fs in os.walk(os.path.join(folder, 'Textures')):
        rel = os.path.relpath(d, folder).replace(os.sep, '/')
        files += [rel + '/' + f for f in fs if (rel + '/' + f)[9:] in tx.files | set(tx.done.values()) or f.endswith('.bytes')]
    man['files'] = sorted(files)
    for f in old - set(files):                                # what an earlier export left that this one doesn't use
        for x in (f, f + '.meta'):
            x = os.path.join(folder, *x.split('/'))
            if os.path.isfile(x):
                os.remove(x)
    with open(mf, 'w') as f:
        json.dump(man, f, indent=1)
    return folder, man


def run_job(path):
    """what the background Blender runs"""
    job = json.load(open(path, encoding='utf-8-sig'))
    f = open(job['log'], 'w', encoding='utf8')

    def log(s):
        print('[TBRB]', s); f.write(s + '\n'); f.flush()
    try:
        log("%s: %d outfits, %d instruments" % (job['member'].capitalize(), len(job['outfits']), len(job['instruments'])))
        t = time.time()
        folder, man = export_member(bpy.context, job['root'], job.get('ps3_root') or '', job['member'], job['outfits'],
                                    job['instruments'], job.get('props') or [], job['out_dir'], log, job.get('wii_root') or '',
                                    job.get('dlc_root') or '', job.get('dlc') or ())
        log("DONE in %.0f s" % (time.time() - t))
    except Exception:
        log("FAILED\n" + traceback.format_exc())
    f.close()
