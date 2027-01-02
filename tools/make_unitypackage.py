"""Packs the Beatle Maker (scripts and shader, nothing from the game) into a .unitypackage, and the Blender add-on it needs into a .zip.

    python tools/make_unitypackage.py            writes both into downloads/

A .unitypackage is a .tar.gz with one folder per file, named after the file's GUID. The GUIDs here never change, so importing a newer
package updates the old files wherever they were moved to, and avatars that are already built keep their scripts and shader.
"""
import gzip
import io
import os
import re
import tarfile
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = """MonoImporter:
  externalObjects: {}
  serializedVersion: 2
  defaultReferences: []
  executionOrder: 0
  icon: {instanceID: 0}
  userData: 
  assetBundleName: 
  assetBundleVariant: 
"""
SHADER = """ShaderImporter:
  externalObjects: {}
  defaultTextures: []
  nonModifiableTextures: []
  userData: 
  assetBundleName: 
  assetBundleVariant: 
"""
INCLUDE = """ShaderIncludeImporter:
  externalObjects: {}
  userData: 
  assetBundleName: 
  assetBundleVariant: 
"""
KIND = {'.cs': SCRIPT, '.shader': SHADER, '.cginc': INCLUDE}
MAKER = {
    'TBRBAvatarBuilder.cs': ('ba636ee127115db48b8e98f21570e22a', 'TBRB Avatars'),
    'TBRBBeatle.cs': ('6d8e0612b409044459272fc9516d567c', 'TBRB Avatars'),
    'TBRBBeatleMaker.cs': ('90e08b292aeb3a143891319771d0054f', 'TBRB Avatars'),
    'TBRBLoops.cs': ('917fbf1d02c43db438c21d4feb3f8e10', 'TBRB Avatars'),
    'TBRBPictures.cs': ('33655bec009a41541b2b05f26299674e', 'TBRB Avatars'),
    'TBRBStudio.cs': ('37582e60477f49ebada757b201910587', 'TBRB Avatars'),
    'TBRBPlayBuilder.cs': ('fc04ed4f9f905074ca46a6cd778e62d4', 'TBRB Avatars'),
    'TBRBQuest.cs': ('0ef7bda72af37b14e9e0b36f8dc18627', 'TBRB Avatars'),
    'TBRBTrim.cs': ('0715ca7f4c247d6498eeb989e860ef8b', 'TBRB Avatars'),
    'TBRBSmallMoves.cs': ('7130fc9bd201c1a49ad11dea7045d5b0', 'TBRB Avatars'),
    'TBRBCharacter.shader': ('27c7cc06c9d9bc34182aaeb1d9e19c6c', 'TBRB Avatars/Shader'),
    'TBRBBake.shader': ('20ca2dee816ea4a45b6785b2aa21eb0d', 'TBRB Avatars/Shader'),
    'TBRBCore.cginc': ('9ff668b53d43f544688123bf334a3536', 'TBRB Avatars/Shader'),
}


def pack(files, to):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w', format=tarfile.USTAR_FORMAT) as tar:
        def add(name, data):
            t = tarfile.TarInfo(name); t.size = len(data); t.mode = 0o644; tar.addfile(t, io.BytesIO(data))
        for name, (guid, folder) in sorted(files.items()):
            with open(os.path.join(HERE, 'unity', name), 'rb') as f:
                data = f.read()
            add(guid + '/asset', data)
            add(guid + '/asset.meta', ('fileFormatVersion: 2\nguid: %s\n%s' % (guid, KIND[os.path.splitext(name)[1]])).encode())
            add(guid + '/pathname', ('Assets/%s/%s' % (folder, name)).encode())
    os.makedirs(os.path.dirname(to), exist_ok=True)
    with open(to, 'wb') as f, gzip.GzipFile(filename='archtemp.tar', mode='wb', fileobj=f, mtime=0) as z:
        z.write(raw.getvalue())
    print('%d files -> %s (%d KB)' % (len(files), to, os.path.getsize(to) // 1024))


if __name__ == '__main__':
    pack(MAKER, os.path.join(HERE, 'downloads', 'TBRB_Beatle_Maker.unitypackage'))
    addon = os.path.join(HERE, 'tbrb_clip_importer'); to = os.path.join(HERE, 'downloads', 'tbrb_clip_importer.zip')
    with zipfile.ZipFile(to, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(addon)):
            if n.endswith('.py'):
                with open(os.path.join(addon, n), 'rb') as f:
                    z.writestr(zipfile.ZipInfo('tbrb_clip_importer/' + n, (2026, 1, 1, 0, 0, 0)), f.read(), zipfile.ZIP_DEFLATED)
    with open(os.path.join(addon, '__init__.py'), encoding='utf-8') as f:
        print('add-on', '.'.join(re.search(r'"version": \((\d+), (\d+), (\d+)', f.read()).groups()), '->', to)
