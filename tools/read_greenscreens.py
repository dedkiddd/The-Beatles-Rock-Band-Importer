"""Lists what a green screen scene holds, in camera space: the camera at 0, looking along +Y, Z up, inches.

    python tools/read_greenscreens.py <folder holding milotoolset> <scene .milo_xbox> [more scenes]

Needs Python with bpy, and Milo Toolset. Reads your own copy of the game's files and writes nothing.
"""
import os
import struct
import sys

import numpy as np

# where the embedded Trans's matrices start in each kind of entry
STARTS = {'Mesh': 21, 'Light': 21, 'Cam': 21, 'Group': 33, 'Trans': 17, 'Spotlight': 46, 'ParticleSys': 46}


def read_trans(kind, data):
    first = STARTS[kind]
    for at in [first] + list(range(8, 80)):
        try:
            if struct.unpack_from('>I', data, at - 4)[0] != 9 and not (kind == 'Trans' and at == 17):
                continue
            f = struct.unpack_from('>24f', data, at)
            if not all(abs(v) < 1e7 for v in f) or max(abs(v) for v in f[:9]) < 1e-6:
                continue
            constraint, n = struct.unpack_from('>II', data, at + 96)
            if constraint > 9 or n > 64:
                continue
            p = at + 104 + n + 1
            size, = struct.unpack_from('>I', data, p)
            if size > 64:
                continue
            return {'kind': kind, 'local': np.array(f[:12]).reshape(4, 3), 'constraint': constraint,
                    'parent': data[p + 4:p + 4 + size].decode()}
        except (struct.error, UnicodeDecodeError):
            continue
    return None


def read_tree(milo, top):
    tree = {}
    for e in top.entries:
        if e.type in STARTS and id(e) in milo.spans:
            a, b = milo.spans[id(e)]
            t = read_trans(e.type, milo.b[a:b])
            if t:
                tree[e.name] = t
    return tree


def in_camera(tree, name, depth=0):
    """(4x4 matrix for row vectors, the name it finally hangs on)"""
    t = tree[name]
    m = np.c_[t['local'], [0, 0, 0, 1]]
    if t['parent'] in tree and t['parent'] != name and depth < 20:
        above, root = in_camera(tree, t['parent'], depth + 1)
        return m @ above, root
    return m, t['parent']


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), sys.argv[1]]
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import milotoolset
    import milotoolset.mesh_importer
    milotoolset.register()
    from tbrb_clip_importer import unity_avatar
    core = unity_avatar._core()
    for path in sys.argv[2:]:
        with open(path, 'rb') as f:
            milo = core._SetMilo(core.milo_unpack(f.read()))
        tree = read_tree(milo, milo.directory())
        print(os.path.basename(path))
        for name, t in tree.items():
            if t['kind'] in ('Mesh', 'ParticleSys'):
                m, root = in_camera(tree, name)
                print('  %-12s %-32s at %s, hangs on %s' % (t['kind'], name, [round(float(v), 1) for v in m[3, :3]], root))


if __name__ == '__main__':
    main()
