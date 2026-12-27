"""Reads I Am the Walrus from your own copy of the game and packs it, with its scripts and shaders, into a .unitypackage.

    python tools/pack_walrus.py <folder holding milotoolset> <game folder> <where to>.unitypackage

Needs Python with bpy, numpy and Pillow, and Milo Toolset. The game folder holds world/ and songs/ (or songss/songs/),
and ui/ if the board should have the game's letters and its loading screen's hills.
The package has the game's pictures in it, so keep it to yourself: it doesn't belong in this repo.
"""
import gzip
import hashlib
import importlib
import io
import os
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = ['TBRBWalrus.cs', 'TBRBWalrusButton.cs', 'TBRBWalrus.cginc', 'TBRBWalrusFilm.shader', 'TBRBWalrusSky.shader', 'TBRBWalrusWall.shader', 'TBRBWalrusLook.shader', 'TBRBWalrusBoard.shader', 'TBRBPanelWalrus.png', 'Editor/TBRBWalrusBuilder.cs']


# without this Unity takes a picture for a cube map
PICTURE = 'TextureImporter:\n  serializedVersion: 12\n  mipmaps:\n    enableMipMap: 1\n    sRGBTexture: 1\n  maxTextureSize: 2048\n  textureType: 0\n  textureShape: 1\n'


def main(tools, root, to):
    sys.path[:0] = [tools, HERE]; name = next(n for n in os.listdir(tools) if n.lower().startswith('milotoolset')); importlib.import_module(name)
    for m in ('mesh_importer', 'texture_importer'):
        importlib.import_module(name + '.' + m)
    from tbrb_clip_importer.unity_walrus import export_walrus
    out = tempfile.mkdtemp(); export_walrus(root, out); files = {n: os.path.join(HERE, 'unity', n) for n in SCRIPTS}
    ui, tree = os.path.join(root, 'ui'), os.path.join(root, 'ui', 'loading', 'gen', 'loading_abbey_tip02_keep.milo_xbox')
    if os.path.exists(os.path.join(ui, 'gen', 'BureauGrotWide-Black(Bld54).png')) and os.path.exists(tree):
        import numpy as np
        from PIL import Image
        from tbrb_clip_importer import unity_avatar as ua
        sys.path.insert(0, os.path.join(HERE, 'tools')); from make_walrus_panel import draw
        c = ua._core(); ti = c.milo_tool('texture_importer'); pieces = {}
        for n, ch in c.read_milo_set(tree)['texs'].items():
            a = np.asarray(ti.decode_rgba(ti.parse_tex(ch, n))); pieces[n.split('_')[-1][:-4]] = Image.fromarray((a * 255 if a.max() <= 1.01 else a).astype('uint8'), 'RGBA')
        draw(ui, pieces).save(os.path.join(out, 'TBRBPanelWalrus.png')); print('the board has the game\'s letters')
    for d, _, ns in os.walk(out):
        for n in ns:
            files[os.path.relpath(os.path.join(d, n), out).replace(os.sep, '/')] = os.path.join(d, n)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w', format=tarfile.USTAR_FORMAT) as tar:
        for n, p in sorted(files.items()):
            # the same names every time, so a newer package updates the old files
            guid = hashlib.md5(('TBRB Walrus/' + n).encode()).hexdigest(); data = open(p, 'rb').read()
            for part, b in (('asset', data), ('asset.meta', ('fileFormatVersion: 2\nguid: %s\n%s' % (guid, PICTURE if n.endswith('.png') else '')).encode()), ('pathname', ('Assets/TBRB Walrus/' + n).encode())):
                t = tarfile.TarInfo(guid + '/' + part); t.size = len(b); t.mode = 0o644; tar.addfile(t, io.BytesIO(b))
    with open(to, 'wb') as f, gzip.GzipFile(filename='archtemp.tar', mode='wb', fileobj=f, mtime=0) as z:
        z.write(raw.getvalue())
    print('%d files -> %s (%.1f MB)' % (len(files), to, os.path.getsize(to) / 1e6))


if __name__ == '__main__':
    main(*sys.argv[1:4])
