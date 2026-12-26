// "Take pictures" in the Beatle Maker: contact sheets of everything a Beatle has, into TBRB Renders/<beatle>. No scene needed,
// yours isn't touched.
#if UNITY_EDITOR && VRC_SDK_VRCSDK3
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static partial class TBRBAvatarBuilder
{
    public static void TakePictures(string who)
    {
        string dir = Home + "/" + who, to = Path.GetDirectoryName(Home).Replace('\\', '/') + "/TBRB Renders/" + who;
        Directory.CreateDirectory(Path.GetFullPath(to));
        try { EditorUtility.DisplayProgressBar("Taking pictures of " + Nice(who), "Outfits, hair, faces, instruments, playing, props", .5f); Pictures(dir, Path.GetFullPath(to), who); }
        finally { EditorUtility.ClearProgressBar(); }
        AssetDatabase.Refresh();
        EditorGUIUtility.PingObject(AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(to));
    }

    static Texture2D Snap(Camera cam, int w, int h, Vector3 pos, Vector3 look, float fov)
    {
        var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 };
        cam.transform.position = pos; cam.transform.LookAt(look); cam.fieldOfView = fov; cam.targetTexture = rt; cam.Render();
        var old = RenderTexture.active; RenderTexture.active = rt;
        var t = new Texture2D(w, h, TextureFormat.RGB24, false);
        t.ReadPixels(new Rect(0, 0, w, h), 0, 0); t.Apply();
        RenderTexture.active = old; cam.targetTexture = null; rt.Release(); UnityEngine.Object.DestroyImmediate(rt);
        return t;
    }

    // Unity skins once per editor frame, so several poses in one go need freezing into plain meshes first
    static Texture2D Posed(GameObject go, Camera cam, int w, int h, Vector3 pos, Vector3 look, float fov)
    {
        var junk = new List<UnityEngine.Object>();
        var skins = go.GetComponentsInChildren<SkinnedMeshRenderer>();
        foreach (var r in skins)
        {
            var me = new Mesh(); r.BakeMesh(me, true);
            var c = new GameObject("frozen");
            SceneManager.MoveGameObjectToScene(c, go.scene);
            c.transform.SetPositionAndRotation(r.transform.position, r.transform.rotation);
            c.transform.localScale = r.transform.lossyScale;
            c.AddComponent<MeshFilter>().sharedMesh = me;
            c.AddComponent<MeshRenderer>().sharedMaterials = r.sharedMaterials;
            r.enabled = false;
            junk.Add(c); junk.Add(me);
        }
        try { return Snap(cam, w, h, pos, look, fov); }
        finally
        {
            foreach (var r in skins) r.enabled = true;
            foreach (var j in junk) UnityEngine.Object.DestroyImmediate(j);
        }
    }


    static void Apply(GameObject go, AnimationClip c)
    {
        foreach (var bd in AnimationUtility.GetCurveBindings(c))
        {
            float v = AnimationUtility.GetEditorCurve(c, bd).Evaluate(0); var t = go.transform.Find(bd.path);
            if (!t) { Log("clip " + c.name + ": no " + bd.path); continue; }
            if (bd.propertyName == "m_IsActive") t.gameObject.SetActive(v > .5f);
            else if (bd.propertyName.StartsWith("blendShape.")) { var s = t.GetComponent<SkinnedMeshRenderer>(); int i = s.sharedMesh.GetBlendShapeIndex(bd.propertyName.Substring(11)); if (i < 0) Log("no shape " + bd.propertyName); else s.SetBlendShapeWeight(i, v); }
            else { object o; float x; if (!AnimationUtility.GetFloatValue(go, bd, out x)) Log("clip " + c.name + " can't animate " + bd.path + " " + bd.propertyName); }
        }
    }

    static void Apply(GameObject go, AnimationClip c, float at)
    {
        foreach (var b in AnimationUtility.GetCurveBindings(c)) if (b.type == typeof(Transform))
        {
            var t = go.transform.Find(b.path); if (!t) continue; float v = AnimationUtility.GetEditorCurve(c, b).Evaluate(at);
            var p = t.localPosition; var q = t.localRotation;
            switch (b.propertyName) { case "m_LocalPosition.x": p.x = v; break; case "m_LocalPosition.y": p.y = v; break; case "m_LocalPosition.z": p.z = v; break; case "m_LocalRotation.x": q.x = v; break; case "m_LocalRotation.y": q.y = v; break; case "m_LocalRotation.z": q.z = v; break; case "m_LocalRotation.w": q.w = v; break; }
            t.localPosition = p; t.localRotation = q;
        }
    }

    static void Pictures(string dir, string work, string who)
    {
        var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
        foreach (var i in man.instruments) i.label = InstName(i.name);
        var clips = AssetDatabase.LoadAllAssetsAtPath(dir + "/Play/FX.controller").OfType<AnimationClip>().GroupBy(c => c.name).ToDictionary(g => g.Key, g => g.First());
        Log(clips.Count + " clips");
        var scene = EditorSceneManager.NewPreviewScene();
        try
        {
            var go = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/" + Nice(who) + ".prefab")); SceneManager.MoveGameObjectToScene(go, scene);
            foreach (var m in go.GetComponentsInChildren<Renderer>(true)) if (m.sharedMaterials.Any(x => x == null || x.shader.name != "TBRB/Character")) Log("material problem on " + m.name + ": " + string.Join(", ", m.sharedMaterials.Select(x => x ? x.name + "/" + x.shader.name : "none")));
            var cgo = new GameObject("cam"); SceneManager.MoveGameObjectToScene(cgo, scene); var cam = cgo.AddComponent<Camera>();
            cam.scene = scene; cam.enabled = false; cam.clearFlags = CameraClearFlags.SolidColor; cam.allowHDR = false; cam.backgroundColor = new Color(.32f, .35f, .4f); cam.nearClipPlane = .03f; cam.farClipPlane = 50; cam.renderingPath = RenderingPath.Forward;
            var lgo = new GameObject("sun"); SceneManager.MoveGameObjectToScene(lgo, scene); var sun = lgo.AddComponent<Light>(); sun.type = LightType.Directional; lgo.transform.rotation = Quaternion.Euler(35, 205, 0);
            Action<string, int, int, int, List<Func<Texture2D>>> sheet = (name, W, H, cols, shots) =>
            {
                if (shots.Count == 0) return; int rows = (shots.Count + cols - 1) / cols; var s = new Texture2D(W * cols, H * rows, TextureFormat.RGB24, false);
                for (int i = 0; i < shots.Count; i++) { var t = shots[i](); s.SetPixels(W * (i % cols), H * (rows - 1 - i / cols), W, H, t.GetPixels()); UnityEngine.Object.DestroyImmediate(t); }
                s.Apply(); File.WriteAllBytes(work + "/" + who + "_" + name + ".png", s.EncodeToPNG()); UnityEngine.Object.DestroyImmediate(s);
            };
            var suits = man.wardrobe[0].options; var others = man.wardrobe.Skip(1).ToArray();
            Action<Option> wear = o => { Apply(go, clips["Wear " + o.label]); foreach (var c in others) { var a = o.auto.FirstOrDefault(x => x.category == c.name); Apply(go, clips[c.name + " " + (a == null ? "none" : c.options[a.option].label)]); } };
            sheet("outfits", 220, 460, 8, suits.Select(o => (Func<Texture2D>)(() => { wear(o); return Posed(go, cam, 220, 460, new Vector3(-.9f, 1.15f, 4.2f), new Vector3(0, .93f, 0), 26); })).ToList());
            var eye = go.GetComponentsInChildren<Transform>().First(t => t.name == "LeftEye").position; eye.x = 0;
            var suit = suits.FirstOrDefault(s => s.name == "sullivan") ?? suits[0];
            wear(suit);
            var fz = suits.Where(o => o.name.StartsWith("walrus01") || o.name == "rooftop" || o.name == "yellow01").ToArray();
            sheet("fur", 700, 900, 4, fz.Select(o => (Func<Texture2D>)(() => { wear(o); return Posed(go, cam, 700, 900, new Vector3(-.5f, 1.25f, 2.3f), new Vector3(0, 1.18f, 0), 34); })).ToList());
            sheet("heads", 260, 300, 7, suits.Select(o => (Func<Texture2D>)(() => { wear(o); return Posed(go, cam, 260, 300, eye + new Vector3(-.4f, .03f, .85f), eye + new Vector3(0, -.01f, -.04f), 25); })).ToList());
            var ex = new List<Func<Texture2D>>();
            foreach (var c in others.Where(c => c.name != "Jewellery")) foreach (var o in c.options) { var cc = c; var oo = o; ex.Add(() => { wear(suit); Apply(go, clips[cc.name + " " + oo.label]); if (cc.name != "Hair" && cc.name != "Hats & Masks") Apply(go, clips["Hair " + others.First(x => x.name == "Hair").options.Last().label]); return Posed(go, cam, 260, 300, eye + new Vector3(-.4f, .03f, .85f), eye + new Vector3(0, -.01f, -.04f), 25); }); }
            sheet("extras", 260, 300, 7, ex);
            Log("extras in order: " + string.Join(" | ", others.Where(c => c.name != "Jewellery").SelectMany(c => c.options.Select(o => c.name + ": " + o.label))));
            wear(suit);
            sheet("faces", 260, 300, 7, Looks.Select(l => (Func<Texture2D>)(() => { var body = go.GetComponentsInChildren<SkinnedMeshRenderer>().First(s => s.name == "Body"); for (int i = 0; i < body.sharedMesh.blendShapeCount; i++) if (body.sharedMesh.GetBlendShapeName(i).StartsWith("tbrb_")) body.SetBlendShapeWeight(i, 0); Apply(go, clips["Face " + l.name]); return Posed(go, cam, 260, 300, eye + new Vector3(-.2f, .02f, .85f), eye + new Vector3(0, -.03f, -.03f), 19); })).ToList());
            { var body = go.GetComponentsInChildren<SkinnedMeshRenderer>().First(s => s.name == "Body"); for (int i = 0; i < body.sharedMesh.blendShapeCount; i++) if (body.sharedMesh.GetBlendShapeName(i).StartsWith("tbrb_")) body.SetBlendShapeWeight(i, 0); }
            var gs = man.instruments.Where(i => i.kind != "drum").ToArray(); var gp = new List<Func<Texture2D>>();
            foreach (var g in gs) { var gg = g; gp.Add(() => { Apply(go, clips[gg.label]); return Posed(go, cam, 380, 380, new Vector3(-.2f, 1.2f, 2.6f), new Vector3(0, 1.12f, 0), 28); }); gp.Add(() => { Apply(go, clips[gg.label]); return Posed(go, cam, 380, 380, new Vector3(1.6f, 2.1f, .9f), new Vector3(0, 1.12f, .1f), 28); }); }
            if (gs.Length > 0)
            {
                Transform bone = go.GetComponentsInChildren<Transform>(true).First(t => t.name == "Guitar");
                var q = bone.localRotation;
                gp.Add(() => { bone.rotation = Quaternion.AngleAxis(35, Vector3.forward) * bone.rotation; return Posed(go, cam, 380, 380, new Vector3(-.2f, 1.2f, 2.6f), new Vector3(0, 1.12f, 0), 28); });
                sheet("guitars", 380, 380, 6, gp);
                bone.localRotation = q; Apply(go, clips["No guitar"]);
            }
            var kits = man.instruments.Where(i => i.kind == "drum").ToArray(); var kp = new List<Func<Texture2D>>();
            foreach (var k in kits)
            {
                var kk = k;
                Action pose = () =>
                {
                    Apply(go, clips["Kit " + kk.label]); Apply(go, clips["Feet on " + kk.label]);
                    var kb = go.transform.Find("Drums/Height/Kit " + kk.label).GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
                    var b = go.transform.Find("Armature").GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
                    b["Hips"].position = kb["Pin_Hips"].position;
                    foreach (var side in new[] { "Left", "Right" }) { b[side + "UpperLeg"].SetPositionAndRotation(kb["Pin_" + side + "UpperLeg"].position, kb["Pin_" + side + "UpperLeg"].rotation); foreach (var part in new[] { "LowerLeg", "Foot", "Toes" }) b[side + part].rotation = kb["Pin_" + side + part].rotation; }
                };
                kp.Add(() => { pose(); return Posed(go, cam, 460, 380, new Vector3(-1.4f, 1.4f, 2.7f), new Vector3(0, .7f, .35f), 36); });
                kp.Add(() => { pose(); return Posed(go, cam, 460, 380, new Vector3(2.2f, 1.1f, -.6f), new Vector3(0, .6f, .35f), 34); });
            }
            sheet("kits", 460, 380, 4, kp);
            var pk = kits.FirstOrDefault(k => k.name == "drum_wii_premier");
            if (pk != null)
            {
                Apply(go, clips["Kit " + pk.label]); go.transform.Find("Armature").localScale = Vector3.one * .001f;
                Func<Vector3, Vector3, float, Func<Texture2D>> v = (e, a, f) => () => Posed(go, cam, 960, 800, e, a, f);
                cam.backgroundColor = new Color(.3f, .3f, .3f);
                sheet("premier", 960, 800, 2, new List<Func<Texture2D>> { v(new Vector3(-1.2f, 1.1f, 3.4f), new Vector3(.1f, .6f, .45f), 32), v(new Vector3(.9f, 1.5f, -1.7f), new Vector3(0, .6f, .45f), 36), v(new Vector3(-.1f, .95f, 1.9f), new Vector3(.2f, .62f, .7f), 30), v(new Vector3(.0f, .75f, -.75f), new Vector3(0, .1f, .15f), 32) });
                cam.backgroundColor = new Color(.32f, .35f, .4f); go.transform.Find("Armature").localScale = Vector3.one;
            }
            // the playing loops, with the instrument out
            var lp = new List<Func<Texture2D>>();
            foreach (var l in man.loops ?? new LoopInfo[0])
            {
                var clip = Find(dir + "/loops.fbx", l.take); if (clip == null) continue;
                foreach (var part in new[] { .02f, .3f, .55f, .8f })
                {
                    var ll = l; float at = part * l.seconds;
                    lp.Add(() =>
                    {
                        Apply(go, clips[ll.kind == "guitar" && gs.Length > 0 ? gs[0].label : gs.Length > 0 ? "No guitar" : "Kit off"]); if (kits.Length > 0) Apply(go, clips[ll.kind == "drum" ? "Kit " + (kits.FirstOrDefault(k => ll.kits != null && ll.kits.Contains(k.name)) ?? kits[0]).label : "Kit off"]);
                        clip.SampleAnimation(go, at); if (ll.kind == "drum") Apply(go, clips[ll.take + " kit"], at);
                        return ll.kind == "drum" ? Posed(go, cam, 460, 480, new Vector3(-1.5f, 1.6f, 2.6f), new Vector3(0, .75f, .3f), 36) : Posed(go, cam, 460, 480, new Vector3(-.5f, 1.2f, 3f), new Vector3(0, .95f, 0), 38);
                    });
                }
            }
            sheet("playing", 460, 480, 8, lp);
            if (lp.Count > 0 || kits.Length > 0) { UnityEngine.Object.DestroyImmediate(go); go = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/" + Nice(who) + ".prefab")); SceneManager.MoveGameObjectToScene(go, scene); }
            var pr = go.transform.Find("Props");
            if (pr) sheet("props", 330, 380, 6, pr.Cast<Transform>().Select(t => (Func<Texture2D>)(() => { bool mic = t.name.Contains("Mic") || t.name.Contains("U47") || t.name.Contains("AKG"); foreach (Transform x in pr) x.GetChild(0).gameObject.SetActive(x == t); foreach (var q in go.GetComponentsInChildren<SkinnedMeshRenderer>(true)) q.gameObject.layer = 0; go.transform.Find("Armature").localScale = Vector3.one * (mic ? 1 : .001f); return mic ? Posed(go, cam, 330, 380, new Vector3(4, 1.1f, .4f), new Vector3(0, .95f, .4f), 30) : Posed(go, cam, 330, 380, new Vector3(0, 1.6f, 4f), new Vector3(0, .7f, 0), 32); })).ToList());
            Log("Pictures done");
        }
        finally { EditorSceneManager.ClosePreviewScene(scene); }
    }
}
#endif
