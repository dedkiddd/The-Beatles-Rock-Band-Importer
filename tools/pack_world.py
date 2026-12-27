"""Makes one .unitypackage of a venue: the world scripts and what export_world wrote for it, for Assets/TBRB Worlds.

  python tools/pack_world.py <export folder, named after the venue> <to.unitypackage> [the game's own TBRBPanel.png]

The package holds game files, so it never goes in the repo.
"""
import glob
import gzip
import hashlib
import io
import os
import sys
import tarfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = ('Air.cginc Core.cginc Beam.shader Flare.shader Green.shader GreenSky.shader Look.shader People.shader Set.shader Sky.shader '
         'Button.cs Green.cs Move.cs Room.cs Show.cs Way.cs WorldBuilder.cs Panel.png PanelGreen.png PanelGreen2.png PanelRoom.png').split()
# without this Unity takes a picture for a cube map
PICTURE = 'TextureImporter:\n  serializedVersion: 12\n  mipmaps:\n    enableMipMap: 1\n    sRGBTexture: 1\n  maxTextureSize: 2048\n  textureType: 0\n  textureShape: 1\n'


def main(world, to, panel=None):
    files = {'TBRB' + n: os.path.join(HERE, 'unity', 'TBRB' + n) for n in NAMES}
    for p in glob.glob(os.path.join(HERE, 'unity', 'Editor', 'TBRB*.cs')):
        if 'Walrus' not in p:
            files['Editor/' + os.path.basename(p)] = p
    if panel:
        files['TBRBPanel.png'] = panel
    world = os.path.abspath(world); venue = os.path.basename(world)
    for d, _, ns in os.walk(world):
        for n in ns:
            files[venue + '/' + os.path.relpath(os.path.join(d, n), world).replace(os.sep, '/')] = os.path.join(d, n)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w', format=tarfile.USTAR_FORMAT) as tar:      # Unity silently ignores Python's usual kind
        for n, p in sorted(files.items()):
            guid = hashlib.md5(('TBRB Worlds/' + n).encode()).hexdigest(); data = open(p, 'rb').read()      # the same every time, so a newer package updates the old files
            for part, b in (('asset', data), ('asset.meta', ('fileFormatVersion: 2\nguid: %s\n%s' % (guid, PICTURE if n.endswith('.png') else '')).encode()), ('pathname', ('Assets/TBRB Worlds/' + n).encode())):
                t = tarfile.TarInfo(guid + '/' + part); t.size = len(b); t.mode = 0o644; tar.addfile(t, io.BytesIO(b))
    with open(to, 'wb') as f, gzip.GzipFile(filename='archtemp.tar', mode='wb', fileobj=f, mtime=0) as z:
        z.write(raw.getvalue())
    print('%d files -> %s (%.1f MB)' % (len(files), to, os.path.getsize(to) / 1e6))


if __name__ == '__main__':
    main(*sys.argv[1:4])
