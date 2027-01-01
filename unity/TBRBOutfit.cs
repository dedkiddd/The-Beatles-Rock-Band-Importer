// "Add My Outfits": clothes the game doesn't have, made in Blender on his own skeleton, in his Clothes menu like the others.
// Each is a folder in TBRB Avatars/Outfits/<beatle>/ with outfit.fbx, its pictures and outfit.json, which says what it's called, which of his own
// materials each new one is like, and whose arms and hair it goes with. Nothing is made again, so what you've changed on him and his upload ID stay.
// It goes into his PC prefabs. For Quest, make the Quest version again after it
#if UNITY_EDITOR && VRC_SDK_VRCSDK3
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;

public static partial class TBRBAvatarBuilder
{
    [Serializable] class OwnMat { public string name = "", like = "", main = "", bump = "", spec = ""; }
    [Serializable] class OwnFit { public string label = "", mesh = "", arms = "", hair = ""; public OwnMat[] materials = new OwnMat[0]; }

    static Texture2D OwnPicture(string path, bool bump)
    {
        var i = AssetImporter.GetAtPath(path) as TextureImporter; if (!i) throw new Exception(path + " isn't there"); var t = bump ? TextureImporterType.NormalMap : TextureImporterType.Default;
        if (i.textureType != t || !i.streamingMipmaps) { i.textureType = t; i.sRGBTexture = !bump; i.streamingMipmaps = true; i.maxTextureSize = 2048; i.SaveAndReimport(); } return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    static string OwnOutfit(GameObject go, string dir)
    {
        var fit = JsonUtility.FromJson<OwnFit>(File.ReadAllText(Path.GetFullPath(dir + "/outfit.json"))); var d = go.GetComponent<VRCAvatarDescriptor>(); var fx = Fx(go); if (!d || !fx || !Suits(fx).Any() || !d.expressionsMenu) return "no TBRB clothes on him";
        if (!AssetDatabase.GetAssetPath(fx).StartsWith(Home + "/")) return "his FX controller isn't one the Beatle Maker made"; var all = go.GetComponentsInChildren<SkinnedMeshRenderer>(true); var old = all.FirstOrDefault(r => r.name == fit.mesh); var others = all.Where(r => r.name.StartsWith("Outfit_") && r.name != fit.mesh && r.sharedMesh).ToArray();
        string fbx = dir + "/outfit.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(fbx); if (!mi.isReadable || mi.materialImportMode != ModelImporterMaterialImportMode.None || mi.importAnimation || mi.animationType != ModelImporterAnimationType.Generic) { mi.isReadable = true; mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.Generic; mi.importTangents = ModelImporterTangents.CalculateMikk; mi.SaveAndReimport(); }
        var from = AssetDatabase.LoadAssetAtPath<GameObject>(fbx).GetComponentsInChildren<SkinnedMeshRenderer>(true).First(r => r.name == fit.mesh); var bones = new Dictionary<string, Transform>(); foreach (var t in go.GetComponentsInChildren<Transform>(true)) if (!bones.ContainsKey(t.name)) bones[t.name] = t;

        if (!others.Any(r => r.name == fit.arms) || !others.Any(r => r.name == fit.hair)) return "he hasn't got " + fit.arms + " or " + fit.hair;

        // his own clothes say how each bone holds them
        var hold = new Dictionary<string, Matrix4x4>(); foreach (var r in others.Concat(all.Where(r => r.sharedMesh && !r.name.StartsWith("Outfit_") && r != old))) { var b = r.bones; var p = r.sharedMesh.bindposes; for (int i = 0; i < Mathf.Min(b.Length, p.Length); i++) if (b[i] && !hold.ContainsKey(b[i].name)) hold[b[i].name] = p[i]; }
        var names = from.bones.Select(b => b.name).ToArray(); var none = names.Where(n => !bones.ContainsKey(n)).ToArray(); if (none.Length > 0) return "he has no " + string.Join(", ", none); var mesh = UnityEngine.Object.Instantiate(from.sharedMesh); mesh.name = fit.mesh; var bind = mesh.bindposes; float off = 0; int lost = 0;
        for (int i = 0; i < names.Length; i++) { Matrix4x4 m; if (!hold.TryGetValue(names[i], out m)) { lost++; continue; } for (int k = 0; k < 16; k++) off = Mathf.Max(off, Mathf.Abs(bind[i][k] - m[k])); bind[i] = m; }
        mesh.bindposes = bind; string at = Folder_(dir + "/Made") + "/" + fit.mesh + ".asset"; var kept = AssetDatabase.LoadAssetAtPath<Mesh>(at); if (kept) { EditorUtility.CopySerialized(mesh, kept); kept.name = fit.mesh; mesh = kept; } else AssetDatabase.CreateAsset(mesh, at);

        // its materials are copies of his own, with the new pictures
        var his = all.SelectMany(r => r.sharedMaterials).Where(m => m).GroupBy(m => m.name).ToDictionary(g => g.Key, g => g.First()); var mats = new List<Material>();
        foreach (var x in fit.materials)
        {
            string p = dir + "/Made/" + x.name + ".mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(p); if (!m) { Material like; if (!his.TryGetValue(x.like, out like)) return "he has no material called " + x.like; m = new Material(like) { name = x.name }; AssetDatabase.CreateAsset(m, p); }
            if (x.main != "") m.SetTexture("_MainTex", OwnPicture(dir + "/" + x.main, false)); if (x.bump != "") m.SetTexture("_BumpMap", OwnPicture(dir + "/" + x.bump, true)); if (x.spec != "") m.SetTexture("_SpecMap", OwnPicture(dir + "/" + x.spec, false)); EditorUtility.SetDirty(m); mats.Add(m);
        }
        if (mats.Count != mesh.subMeshCount) return "the model has " + mesh.subMeshCount + " materials and outfit.json " + mats.Count; var pattern = others.FirstOrDefault(r => r.name == fit.arms) ?? others.First(); string place = AnimationUtility.CalculateTransformPath(pattern.transform.parent, go.transform);
        var s = old; if (!s) { var o = new GameObject(fit.mesh); o.layer = pattern.gameObject.layer; o.transform.SetParent(pattern.transform.parent, false); o.transform.localPosition = pattern.transform.localPosition; o.transform.localRotation = pattern.transform.localRotation; o.transform.localScale = pattern.transform.localScale; s = o.AddComponent<SkinnedMeshRenderer>(); EditorUtility.CopySerialized(pattern, s); s.gameObject.SetActive(false); }
        s.sharedMesh = mesh; s.bones = names.Select(n => bones[n]).ToArray(); s.rootBone = pattern.rootBone; s.localBounds = pattern.localBounds; s.sharedMaterials = mats.ToArray(); string path = (place == "" ? "" : place + "/") + fit.mesh;

        // the switch: a number of its own. Every other outfit takes this one off
        var suits = Suits(fx).ToArray(); var mine = suits.FirstOrDefault(x => x.Value.name == fit.label); int number = mine.Value ? mine.Key : suits.Max(x => x.Key) + 1; string what = P + "Outfit"; Func<string, int> ofs = n => { foreach (var x in suits) if (x.Value.motion is AnimationClip && Suit((AnimationClip)x.Value.motion) == n) return x.Key; return -1; };
        if (!mine.Value)
        {
            int like = ofs(fit.arms), hair = ofs(fit.hair); var model = (AnimationClip)suits.First(x => x.Key == like).Value.motion; var c = UnityEngine.Object.Instantiate(model); c.name = "Wear " + fit.label;
            foreach (var x in suits.Select(x => x.Value.motion as AnimationClip).Where(x => x).Distinct()) { AnimationUtility.SetEditorCurve(x, EditorCurveBinding.FloatCurve(path, typeof(GameObject), "m_IsActive"), AnimationCurve.Constant(0, 1 / 60f, 0)); EditorUtility.SetDirty(x); }
            foreach (var b in AnimationUtility.GetCurveBindings(c).Where(b => b.propertyName == "m_IsActive" && b.path.Split('/').Last().StartsWith("Outfit_")).ToArray()) AnimationUtility.SetEditorCurve(c, b, AnimationCurve.Constant(0, 1 / 60f, 0));
            AnimationUtility.SetEditorCurve(c, EditorCurveBinding.FloatCurve(path, typeof(GameObject), "m_IsActive"), AnimationCurve.Constant(0, 1 / 60f, 1)); AssetDatabase.AddObjectToAsset(c, fx);
            foreach (var l in fx.layers)
            {
                var sm = l.stateMachine; if (l.name == "Clothes") { Any(sm, State(sm, fit.label, c), 0, false).Eq(what, number); EditorUtility.SetDirty(sm); continue; } int copy = l.name == "Arms" ? like : hair;
                foreach (var t in sm.anyStateTransitions.Where(t => t.conditions.Any(x => x.parameter == what && x.mode == AnimatorConditionMode.Equals && (int)x.threshold == copy)).ToArray()) { var n = Any(sm, t.destinationState, t.duration, t.canTransitionToSelf); foreach (var x in t.conditions) n.AddCondition(x.mode, x.parameter == what ? number : x.threshold, x.parameter); EditorUtility.SetDirty(sm); }
            }
            EditorUtility.SetDirty(fx);
        }
        var menu = MenuNamed(d.expressionsMenu, "Clothes") ?? d.expressionsMenu; bool has = false; var last = menu; for (var m = menu; m; ) { last = m; has |= m.controls.Any(x => x.parameter != null && x.parameter.name == what && x.value == number); m = m.controls.Where(x => x.name == "More" && x.subMenu).Select(x => x.subMenu).FirstOrDefault(); }
        if (!has) PutIn(last, new VRCExpressionsMenu.Control { name = fit.label, type = VRCExpressionsMenu.Control.ControlType.Toggle, value = number, parameter = new VRCExpressionsMenu.Control.Parameter { name = what } }, 99);
        // the same corners as on the clothes they came from: if this isn't next to nothing, it would sit in the wrong place
        float far = -1; var v = mesh.vertices; var near = pattern.sharedMesh.isReadable ? pattern.sharedMesh.vertices : new Vector3[0]; if (near.Length > 0) { var mineLow = v.OrderBy(p => p.z).Take(40).ToArray(); far = mineLow.Max(p => near.Min(q => (q - p).sqrMagnitude)); far = Mathf.Sqrt(far) * 1000; }
        return fit.label + " is in his Clothes menu, number " + number + ". " + mesh.triangles.Length / 3 + " triangles, " + mats.Count + " materials; bones differ by " + off.ToString("0.0000") + (lost > 0 ? ", " + lost + " not in his other clothes" : "") + "; its shoes are " + far.ToString("0.00") + " mm from his own";
    }

    [MenuItem("TBRB/Add My Outfits")]
    public static void AddMyOutfits()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; string root = Path.GetFullPath(Home + "/Outfits"); int n = 0; if (Directory.Exists(root)) foreach (var who in Directory.GetDirectories(root)) foreach (var x in Directory.GetDirectories(who)) if (File.Exists(x + "/outfit.json"))
        {
            string beatle = Path.GetFileName(who), dir = Home + "/Outfits/" + beatle + "/" + Path.GetFileName(x), versions = Home + "/" + beatle + "/Versions"; if (!AssetDatabase.IsValidFolder(versions)) continue;
            foreach (var p in AssetDatabase.FindAssets("t:Prefab", new[] { versions }).Select(AssetDatabase.GUIDToAssetPath).Distinct())
            {
                var go = PrefabUtility.LoadPrefabContents(p); try { string said = OwnOutfit(go, dir); if (said.Contains("Clothes menu")) { PrefabUtility.SaveAsPrefabAsset(go, p); n++; } Debug.Log("[TBRB] " + go.name + ": " + said); } catch (Exception e) { Debug.LogException(e); } finally { PrefabUtility.UnloadPrefabContents(go); }
            }
        }
        AssetDatabase.SaveAssets(); if (n == 0) Debug.LogWarning("[TBRB] There's nothing in " + Home + "/Outfits for a Beatle in this project");
    }
}
#endif
