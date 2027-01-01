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
    'TBRBArms.cs': ('7f22e98ff19a4ea4c863fbc32b661807', 'TBRB Avatars'),
    'TBRBAvatarBuilder.cs': ('ba636ee127115db48b8e98f21570e22a', 'TBRB Avatars'),
    'TBRBBeatle.cs': ('6d8e0612b409044459272fc9516d567c', 'TBRB Avatars'),
    'TBRBBeatleMaker.cs': ('90e08b292aeb3a143891319771d0054f', 'TBRB Avatars'),
    'TBRBLoops.cs': ('917fbf1d02c43db438c21d4feb3f8e10', 'TBRB Avatars'),
    'TBRBLowPoly.cs': ('3e9a5d1c7b264f08a6d2c85f1e07b943', 'TBRB Avatars'),
    'TBRBOutfit.cs': ('ccf5bae59be33eb4abcceebe03e85486', 'TBRB Avatars'),
    'TBRBPick.cs': ('13ba4bb524630a146a93cd9f50e1fcd8', 'TBRB Avatars'),
    'TBRBPictures.cs': ('33655bec009a41541b2b05f26299674e', 'TBRB Avatars'),
    'TBRBPlayBuilder.cs': ('fc04ed4f9f905074ca46a6cd778e62d4', 'TBRB Avatars'),
    'TBRBQuest.cs': ('ed9707266efd7bc4e8ecdf5c1c106901', 'TBRB Avatars'),
    'TBRBTrim.cs': ('0715ca7f4c247d6498eeb989e860ef8b', 'TBRB Avatars'),
    'TBRBTufts.cs': ('b7c40e2d915f4a6e8d3b06f1a29ce574', 'TBRB Avatars'),
    'TBRBCharacter.shader': ('27c7cc06c9d9bc34182aaeb1d9e19c6c', 'TBRB Avatars/Shader'),
    'TBRBCore.cginc': ('9ff668b53d43f544688123bf334a3536', 'TBRB Avatars/Shader'),
    'TBRBQuestBake.cginc': ('04f23da2c83f6e8409ae332332efaee1', 'TBRB Avatars/Shader'),
    'TBRBQuestBake.shader': ('29c19568acef3314787eb82355bf3025', 'TBRB Avatars/Shader'),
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
