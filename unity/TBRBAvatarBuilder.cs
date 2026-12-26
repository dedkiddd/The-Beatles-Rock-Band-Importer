// Turns a folder made by the Blender add-on ("Export TBRB Avatar (Unity / VRChat)") into an avatar and an instrument.
// Select the folder in the Project window, then:
//   TBRB > Build Selected Avatar (Xbox look)   the priority look
//   TBRB > Build Selected Avatar (PS3 look)    PS3 normal maps and softness
// (or flip "Console Look" on a material: it swaps the normal maps for you)
// Building again resets the materials to the game's values. An avatar prefab that already exists is left alone,
// so anything you added to it (PhysBones, toggles) stays: delete the prefab to have it made from scratch.
// It makes the materials, a humanoid rig, a VRChat descriptor with the 15 visemes, eye look and blinking, and a
// "Stage Lights" slider in the avatar's menu. It only writes inside that folder.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
#if VRC_SDK_VRCSDK3
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
#endif

[InitializeOnLoad]
public static partial class TBRBAvatarBuilder
{
    [Serializable] class Mat
    {
        public string name, diffuse, normal, specular, detail, normalPS3, detailPS3, eye, cube;
        public int variation, cubeSize, cubeMips;
        public float[] color, specRGB, spec2RGB, rimRGB;
        public float detailTiling, detailStrength, deNormal, specPower, rimPower, alphaThreshold;
        public bool rimAlways, cull, transparent, alphaCut;
    }
    [Serializable] class Part { public string mesh; public Mat[] materials; public string[] shapes; public int triangles; public bool rigged; public KitPlay play; }
    [Serializable] class Manifest { public string name, member, outfit, instrument; public bool hasPS3; public Part avatar, prop; public Play play; }

    static readonly string[] Visemes = { "sil", "pp", "ff", "th", "dd", "kk", "ch", "ss", "nn", "rr", "aa", "e", "ih", "oh", "ou" };
    const string StageParam = "TBRB/StageLights";
    static readonly StringBuilder log = new StringBuilder();
    static void Log(string s) { log.AppendLine(s); }

    // ---------------------------------------------------------------- menu
    [MenuItem("TBRB/Build Selected Avatar (Xbox look)")] static void BuildXbox() { BuildSelected(false); }
    [MenuItem("TBRB/Build Selected Avatar (PS3 look)")] static void BuildPS3() { BuildSelected(true); }

    static void BuildSelected(bool ps3)
    {
        var dir = Selection.activeObject ? AssetDatabase.GetAssetPath(Selection.activeObject) : "";
        if (dir != "" && !AssetDatabase.IsValidFolder(dir)) dir = Path.GetDirectoryName(dir).Replace('\\', '/');
        if (dir == "" || !File.Exists(Path.GetFullPath(dir + "/manifest.json")))
        {
            EditorUtility.DisplayDialog("TBRB", "Select the avatar's folder first (the one with manifest.json in it).", "OK");
            return;
        }
        log.Length = 0;
        try { EditorGUIUtility.PingObject(Build(dir, ps3)); Debug.Log("[TBRB] " + log); }
        catch (Exception e) { Debug.LogException(e); }
    }

    // ---------------------------------------------------------------- textures and materials
    static Texture2D Tex(string dir, string rel, int kind)      // kind: 0 colour, 1 Xbox normal map, 2 PS3 normal map
    {
        if (string.IsNullOrEmpty(rel)) return null;
        string path = dir + "/Textures/" + rel;
        var imp = AssetImporter.GetAtPath(path) as TextureImporter;
        if (imp == null) { Log("MISSING texture " + path); return null; }
        var type = kind == 1 ? TextureImporterType.NormalMap : TextureImporterType.Default;
        var alpha = kind == 2 ? TextureImporterAlphaSource.None : TextureImporterAlphaSource.FromInput;
        if (imp.textureType != type || imp.sRGBTexture != (kind == 0) || !imp.streamingMipmaps || imp.alphaSource != alpha)
        {
            imp.textureType = type; imp.sRGBTexture = kind == 0; imp.alphaSource = alpha;
            imp.alphaIsTransparency = false; imp.streamingMipmaps = true;
            imp.textureCompression = kind == 2 ? TextureImporterCompression.Compressed : TextureImporterCompression.CompressedHQ;
            imp.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    static Cubemap Cube(string dir, Mat m)
    {
        if (string.IsNullOrEmpty(m.cube)) return null;
        string path = dir + "/Textures/" + Path.GetFileNameWithoutExtension(m.cube) + ".asset";
        var c = AssetDatabase.LoadAssetAtPath<Cubemap>(path);
        if (c != null) return c;
        byte[] raw = File.ReadAllBytes(Path.GetFullPath(dir + "/Textures/" + m.cube));
        c = new Cubemap(m.cubeSize, TextureFormat.DXT1, m.cubeMips);
        int o = 0;
        for (int f = 0; f < 6; f++)
            for (int k = 0; k < m.cubeMips; k++)
            {
                int b = Mathf.Max(1, (m.cubeSize >> k) / 4);
                c.SetPixelData(raw, k, (CubemapFace)f, o);
                o += b * b * 8;
            }
        c.filterMode = FilterMode.Trilinear;
        c.Apply(false, false);
        AssetDatabase.CreateAsset(c, path);
        return c;
    }

    static Color Col(float[] c) { return new Color(c[0], c[1], c[2], c.Length > 3 ? c[3] : 1); }

    static Dictionary<string, Material> Materials(string dir, Part part, bool ps3)
    {
        var sh = Shader.Find("TBRB/Character");
        if (sh == null) throw new Exception("The TBRB/Character shader isn't in the project");
        if (!AssetDatabase.IsValidFolder(dir + "/Materials")) AssetDatabase.CreateFolder(dir, "Materials");
        var d = new Dictionary<string, Material>();
        foreach (var i in part.materials)
        {
            string path = dir + "/Materials/" + i.name + ".mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m == null) { m = new Material(sh); AssetDatabase.CreateAsset(m, path); }
            m.shader = sh;
            bool p = ps3 && (i.normal == "" || i.normalPS3 != "") && (i.detail == "" || i.detailPS3 != "");
            m.SetFloat("_Console", p ? 1 : 0);
            m.SetFloat("_Variation", i.variation);
            m.SetColor("_Color", Col(i.color));
            m.SetTexture("_MainTex", Tex(dir, i.diffuse, 0));
            m.SetTexture("_BumpMap", p ? Tex(dir, i.normalPS3, 2) : Tex(dir, i.normal, 1));
            m.SetTexture("_DetailMap", i.detailStrength == 0 ? null : p ? Tex(dir, i.detailPS3, 2) : Tex(dir, i.detail, 1));
            m.SetFloat("_DetailTiling", i.detailTiling);
            m.SetFloat("_DetailStrength", i.detail == "" ? 0 : i.detailStrength);
            m.SetFloat("_DeNormal", i.deNormal);
            m.SetTexture("_SpecMap", Tex(dir, i.specular, 0));
            m.SetColor("_SpecRGB", Col(i.specRGB));
            m.SetFloat("_SpecPower", i.specPower);
            m.SetColor("_Spec2RGB", Col(i.spec2RGB));
            m.SetColor("_RimRGB", Col(i.rimRGB));
            m.SetFloat("_RimPower", i.rimPower);
            m.SetFloat("_RimAlways", i.rimAlways ? 1 : 0);
            m.SetTexture("_EyeTex", Tex(dir, i.eye, 0));
            m.SetFloat("_EyeReflect", i.eye == "" ? 0 : 1);
            m.SetTexture("_Cube", Cube(dir, i));
            m.SetFloat("_CubeAmount", i.cube == "" ? 0 : 1);
            m.SetFloat("_Cull", i.cull ? 2 : 0);
            m.SetFloat("_AlphaCut", i.alphaCut ? 1 : 0);
            m.SetFloat("_Cutoff", i.alphaThreshold);
            m.SetFloat("_SrcBlend", i.transparent ? 5 : 1);
            m.SetFloat("_DstBlend", i.transparent ? 10 : 0);
            m.SetFloat("_ZWrite", i.transparent ? 0 : 1);
            m.renderQueue = i.transparent ? 3000 : -1;
            EditorUtility.SetDirty(m);
            d[i.name] = m;
        }
        return d;
    }

    static void Remap(ModelImporter mi, Dictionary<string, Material> mats)
    {
        foreach (var kv in mats) mi.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), kv.Key), kv.Value);
        mi.importTangents = ModelImporterTangents.CalculateMikk;
        mi.importBlendShapeNormals = ModelImporterNormals.None;
        mi.importAnimation = false;
        mi.isReadable = true;
    }

    // ---------------------------------------------------------------- humanoid rig
    static string HumanName(string bone)
    {
        foreach (var side in new[] { "Left", "Right" })
            foreach (var f in new[] { "Thumb", "Index", "Middle", "Ring", "Little" })
                foreach (var p in new[] { "Proximal", "Intermediate", "Distal" })
                    if (bone == side + f + p) return side + " " + f + " " + p;
        return bone;
    }

    static void Aim(Transform t, Transform child, Vector3 dir)
    {
        if (t && child) t.rotation = Quaternion.FromToRotation(child.position - t.position, dir) * t.rotation;
    }

    // The mesh keeps the game's own arms-down pose. Unity only needs to be told what a T-pose would be.
    static HumanDescription Describe(GameObject go)
    {
        var all = go.GetComponentsInChildren<Transform>();
        var by = new Dictionary<string, Transform>();
        foreach (var t in all) by[t.name] = t;
        Func<string, Transform> B = n => { Transform t; return by.TryGetValue(n, out t) ? t : null; };
        foreach (var side in new[] { "Left", "Right" })
        {
            var outward = side == "Left" ? Vector3.left : Vector3.right;
            Aim(B(side + "UpperArm"), B(side + "LowerArm"), outward);
            Aim(B(side + "LowerArm"), B(side + "Hand"), outward);
            Aim(B(side + "Hand"), B(side + "MiddleProximal"), outward);
            foreach (var f in new[] { "Index", "Middle", "Ring", "Little" })
            {
                Aim(B(side + f + "Proximal"), B(side + f + "Intermediate"), outward);
                Aim(B(side + f + "Intermediate"), B(side + f + "Distal"), outward);
            }
            var foot = B(side + "Foot"); var keep = foot.rotation;
            Aim(B(side + "UpperLeg"), B(side + "LowerLeg"), Vector3.down);
            Aim(B(side + "LowerLeg"), foot, Vector3.down);
            foot.rotation = keep;
        }
        var human = new List<HumanBone>();
        var known = new HashSet<string>(HumanTrait.BoneName);
        foreach (var t in all)
        {
            string h = HumanName(t.name);
            if (!known.Contains(h)) continue;
            var hb = new HumanBone { boneName = t.name, humanName = h };
            hb.limit.useDefaultValues = true;
            human.Add(hb);
        }
        return new HumanDescription
        {
            human = human.ToArray(),
            skeleton = all.Select(t => new SkeletonBone { name = t.name, position = t.localPosition, rotation = t.localRotation, scale = t.localScale }).ToArray(),
            upperArmTwist = .5f, lowerArmTwist = .5f, upperLegTwist = .5f, lowerLegTwist = .5f,
            armStretch = .05f, legStretch = .05f, feetSpacing = 0, hasTranslationDoF = false
        };
    }

    // Also run again when an export brings bones the saved rig doesn't know yet
    static bool MakeHuman(ModelImporter mi, string fbx)
    {
        var known = new HashSet<string>(mi.humanDescription.skeleton.Select(b => b.name.Replace("(Clone)", "")));
        var bones = AssetDatabase.LoadAssetAtPath<GameObject>(fbx).GetComponentsInChildren<Transform>().Skip(1);
        if (mi.animationType == ModelImporterAnimationType.Human && bones.All(t => known.Contains(t.name))) return false;
        mi.animationType = ModelImporterAnimationType.Generic;
        mi.SaveAndReimport();
        var src = AssetDatabase.LoadAssetAtPath<GameObject>(fbx);
        var tmp = UnityEngine.Object.Instantiate(src);
        tmp.name = src.name;
        tmp.hideFlags = HideFlags.HideAndDontSave;
        HumanDescription hd;
        try { hd = Describe(tmp); }
        finally { UnityEngine.Object.DestroyImmediate(tmp); }
        mi.animationType = ModelImporterAnimationType.Human;
        mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        mi.humanDescription = hd;
        return true;
    }

    // ---------------------------------------------------------------- build
    static GameObject Build(string dir, bool ps3)
    {
        var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
        if (ps3 && !man.hasPS3) Log("No PS3 textures in this export: building the Xbox look");
        ps3 &= man.hasPS3;

        string fbx = dir + "/" + man.avatar.mesh;
        var mi = (ModelImporter)AssetImporter.GetAtPath(fbx);
        Remap(mi, Materials(dir, man.avatar, ps3));
        MakeHuman(mi, fbx);
        mi.SaveAndReimport();
        var rig = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<Avatar>().FirstOrDefault();
        Log("Humanoid rig: " + (rig ? "valid " + rig.isValid + ", human " + rig.isHuman : "MISSING"));

        if (man.prop != null && !string.IsNullOrEmpty(man.prop.mesh))
        {
            string pf = dir + "/" + man.prop.mesh;
            var pi = (ModelImporter)AssetImporter.GetAtPath(pf);
            Remap(pi, Materials(dir, man.prop, ps3));
            pi.animationType = ModelImporterAnimationType.Generic;      // "None" would drop the weights
            if (HasTakes(man)) KitTakes(pi);
            pi.SaveAndReimport();
            SavePrefab(pf, dir + "/" + man.instrument + ".prefab", null);
        }
        AssetDatabase.SaveAssets();
        return SavePrefab(fbx, dir + "/" + man.name + ".prefab", go => Setup(go, dir, man));
    }

    // ---------------------------------------------------------------- Xbox <-> PS3 on a finished material
    // The PS3 maps sit in Textures/PS3 under the same names. False if this material has none.
    public static bool SetConsole(Material m, bool ps3)
    {
        var swap = new Dictionary<string, Texture>();
        foreach (var slot in new[] { "_BumpMap", "_DetailMap" })
        {
            var t = m.GetTexture(slot);
            if (t == null) continue;
            string path = AssetDatabase.GetAssetPath(t), folder = Path.GetDirectoryName(path).Replace('\\', '/');
            bool isPS3 = folder.EndsWith("/PS3");
            if (isPS3 == ps3) continue;
            string rel = (ps3 ? "PS3/" : "") + Path.GetFileName(path);
            string home = isPS3 ? Path.GetDirectoryName(folder).Replace('\\', '/') : folder;
            if (!home.EndsWith("/Textures") || AssetImporter.GetAtPath(home + "/" + rel) == null) return false;
            swap[slot] = Tex(home.Substring(0, home.Length - "/Textures".Length), rel, ps3 ? 2 : 1);
        }
        foreach (var kv in swap) m.SetTexture(kv.Key, kv.Value);
        m.SetFloat("_Console", ps3 ? 1 : 0);
        return true;
    }

    static GameObject SavePrefab(string model, string path, Action<GameObject> setup)
    {
        var old = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if (old != null) { Log("Kept the prefab that was already there: " + path); return old; }
        var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(model));
        try
        {
            go.name = Path.GetFileNameWithoutExtension(path);
            if (setup != null) setup(go);
            return PrefabUtility.SaveAsPrefabAsset(go, path);
        }
        finally { UnityEngine.Object.DestroyImmediate(go); }
    }

    static T Fresh<T>(string path) where T : ScriptableObject
    {
        AssetDatabase.DeleteAsset(path);
        var a = ScriptableObject.CreateInstance<T>();
        AssetDatabase.CreateAsset(a, path);
        return a;
    }

    static AnimatorController StageController(GameObject go, string dir, string file = "/VRChat/FX.controller")
    {
        string path = dir + file;
        AssetDatabase.DeleteAsset(path);
        var ac = AnimatorController.CreateAnimatorControllerAtPath(path);
        ac.AddParameter(StageParam, AnimatorControllerParameterType.Float);
        var clips = new AnimationClip[2];
        for (int v = 0; v < 2; v++)
        {
            clips[v] = new AnimationClip { name = v == 0 ? "World lights" : "Stage lights" };
            foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>())
                clips[v].SetCurve(AnimationUtility.CalculateTransformPath(r.transform, go.transform), typeof(SkinnedMeshRenderer),
                    "material._Stage", AnimationCurve.Constant(0, 1 / 60f, v));
            AssetDatabase.AddObjectToAsset(clips[v], ac);
        }
        var tree = new BlendTree { name = "Stage lights", blendParameter = StageParam, blendType = BlendTreeType.Simple1D, useAutomaticThresholds = false };
        AssetDatabase.AddObjectToAsset(tree, ac);
        tree.AddChild(clips[0], 0);
        tree.AddChild(clips[1], 1);
        var layers = ac.layers;
        layers[0].name = "Stage lights";
        layers[0].defaultWeight = 1;
        ac.layers = layers;
        var st = ac.layers[0].stateMachine.AddState("Stage lights");
        st.motion = tree;
        st.writeDefaultValues = true;
        EditorUtility.SetDirty(ac);
        return ac;
    }

    static void Setup(GameObject go, string dir, Manifest man)
    {
        var body = go.GetComponentsInChildren<SkinnedMeshRenderer>().First(r => r.name == "Body");
        var by = new Dictionary<string, Transform>();
        foreach (var t in go.GetComponentsInChildren<Transform>()) by[t.name] = t;
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>())
        {
            r.rootBone = by["Hips"];
            r.localBounds = new Bounds(by["Hips"].InverseTransformPoint(go.transform.position + Vector3.up * .95f), Vector3.one * 2.4f);
            r.probeAnchor = by["Chest"];
        }
        Vector3 view = go.transform.InverseTransformPoint((by["LeftEye"].position + by["RightEye"].position) / 2) + new Vector3(0, 0, .03f);
        Log("Eyes at " + view.ToString("0.000"));
        var missing = Visemes.Where(v => body.sharedMesh.GetBlendShapeIndex("vrc.v_" + v) < 0).ToArray();
        Log(missing.Length == 0 ? "All 15 visemes found" : "MISSING visemes: " + string.Join(", ", missing));
#if VRC_SDK_VRCSDK3
        if (!AssetDatabase.IsValidFolder(dir + "/VRChat")) AssetDatabase.CreateFolder(dir, "VRChat");
        var d = go.GetComponent<VRCAvatarDescriptor>();
        if (!d) d = go.AddComponent<VRCAvatarDescriptor>();
        d.ViewPosition = view;
        d.lipSync = VRC.SDKBase.VRC_AvatarDescriptor.LipSyncStyle.VisemeBlendShape;
        d.VisemeSkinnedMesh = body;
        d.VisemeBlendShapes = Visemes.Select(v => "vrc.v_" + v).ToArray();

        d.enableEyeLook = true;
        Func<Transform, float, float, Quaternion> look = (e, up, right) =>
            Quaternion.Inverse(e.parent.rotation) * (go.transform.rotation * Quaternion.Euler(-up, right, 0) * Quaternion.Inverse(go.transform.rotation) * e.rotation);
        Func<float, float, VRCAvatarDescriptor.CustomEyeLookSettings.EyeRotations> eyes = (up, right) =>
            new VRCAvatarDescriptor.CustomEyeLookSettings.EyeRotations { linked = false, left = look(by["LeftEye"], up, right), right = look(by["RightEye"], up, right) };
        var s = d.customEyeLookSettings;
        s.leftEye = by["LeftEye"]; s.rightEye = by["RightEye"];
        s.eyesLookingStraight = eyes(0, 0); s.eyesLookingUp = eyes(12, 0); s.eyesLookingDown = eyes(-12, 0);
        s.eyesLookingLeft = eyes(0, -16); s.eyesLookingRight = eyes(0, 16);
        s.eyelidType = VRCAvatarDescriptor.EyelidType.Blendshapes;
        s.eyelidsSkinnedMesh = body;
        s.eyelidsBlendshapes = new[] { body.sharedMesh.GetBlendShapeIndex("Blink"), -1, -1 };
        d.customEyeLookSettings = s;

        var fx = StageController(go, dir);
        d.customizeAnimationLayers = true;
        d.baseAnimationLayers = new[]
        {
            Layer(VRCAvatarDescriptor.AnimLayerType.Base, null), Layer(VRCAvatarDescriptor.AnimLayerType.Additive, null),
            Layer(VRCAvatarDescriptor.AnimLayerType.Gesture, null), Layer(VRCAvatarDescriptor.AnimLayerType.Action, null),
            Layer(VRCAvatarDescriptor.AnimLayerType.FX, fx)
        };
        d.specialAnimationLayers = new[]
        {
            Layer(VRCAvatarDescriptor.AnimLayerType.Sitting, null), Layer(VRCAvatarDescriptor.AnimLayerType.TPose, null),
            Layer(VRCAvatarDescriptor.AnimLayerType.IKPose, null)
        };
        var ps = Fresh<VRCExpressionParameters>(dir + "/VRChat/Parameters.asset");
        ps.parameters = new[] { new VRCExpressionParameters.Parameter { name = StageParam, valueType = VRCExpressionParameters.ValueType.Float, defaultValue = 0, saved = true, networkSynced = true } };
        EditorUtility.SetDirty(ps);
        var menu = Fresh<VRCExpressionsMenu>(dir + "/VRChat/Menu.asset");
        menu.controls.Add(new VRCExpressionsMenu.Control
        {
            name = "Stage Lights", type = VRCExpressionsMenu.Control.ControlType.RadialPuppet,
            subParameters = new[] { new VRCExpressionsMenu.Control.Parameter { name = StageParam } }
        });
        EditorUtility.SetDirty(menu);
        d.customExpressions = true;
        d.expressionParameters = ps;
        d.expressionsMenu = menu;
        Log("VRChat descriptor set up");
#else
        Log("No VRChat avatar SDK in this project: made the model only");
#endif
        AssetDatabase.SaveAssets();
    }

#if VRC_SDK_VRCSDK3
    static VRCAvatarDescriptor.CustomAnimLayer Layer(VRCAvatarDescriptor.AnimLayerType t, RuntimeAnimatorController c)
    {
        return new VRCAvatarDescriptor.CustomAnimLayer { type = t, animatorController = c, isDefault = c == null, isEnabled = true };
    }
#endif

    // ---------------------------------------------------------------- test pictures
    // If "<folder>/Preview~/run.txt" exists under Assets/beatles/TBRB Avatars, that avatar is built once in both looks
    // and pictures are saved next to it. Nothing in the open scene is touched.
    const string Home = "Assets/beatles/TBRB Avatars";
    static TBRBAvatarBuilder() { EditorApplication.delayCall += RunIfAsked; }

    [MenuItem("TBRB/Run Avatar Picture Tests")]
    static void RunIfAsked()
    {
        string home = Path.GetFullPath(Home);
        if (!Directory.Exists(home)) return;
        foreach (var f in Directory.GetDirectories(home))
        {
            string flag = Path.Combine(f, "Preview~/run.txt"), play = Path.Combine(f, "Preview~/play.txt");
            if (!File.Exists(flag) && !File.Exists(play)) continue;
            if (EditorApplication.isCompiling || EditorApplication.isUpdating) { EditorApplication.delayCall += RunIfAsked; return; }
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (File.Exists(flag)) { File.Delete(flag); Test(Home + "/" + Path.GetFileName(f)); }
#if VRC_SDK_VRCSDK3
            if (File.Exists(play)) { File.Delete(play); TestPlay(Home + "/" + Path.GetFileName(f)); }
#endif
        }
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

    static void Save(string dir, string name, Texture2D t)
    {
        File.WriteAllBytes(Path.GetFullPath(dir + "/Preview~/" + name), t.EncodeToPNG());
        UnityEngine.Object.DestroyImmediate(t);
    }

    static void Test(string dir)
    {
        log.Length = 0;
        Scene scene = default(Scene); bool open = false;
        try
        {
            var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/" + man.name + ".prefab");
            if (prefab == null) prefab = Build(dir, false);
            var bodyImp = (ModelImporter)AssetImporter.GetAtPath(dir + "/" + man.avatar.mesh);
            if (MakeHuman(bodyImp, dir + "/" + man.avatar.mesh)) { bodyImp.SaveAndReimport(); Log("Rig updated for new bones"); }
            var rigNow = AssetDatabase.LoadAllAssetsAtPath(dir + "/" + man.avatar.mesh).OfType<Avatar>().FirstOrDefault();
            Log("Humanoid rig: " + (rigNow ? "valid " + rigNow.isValid + ", human " + rigNow.isHuman : "MISSING"));
            var propImp = man.prop == null ? null : AssetImporter.GetAtPath(dir + "/" + man.prop.mesh) as ModelImporter;
            if (propImp != null && propImp.animationType != ModelImporterAnimationType.Generic)
            {
                propImp.animationType = ModelImporterAnimationType.Generic;
                propImp.SaveAndReimport();
            }
            foreach (var ps3 in new[] { true, false })
            {
                string look = ps3 ? "ps3" : "xbox";
                scene = EditorSceneManager.NewPreviewScene(); open = true;
                var go = UnityEngine.Object.Instantiate(prefab);
                SceneManager.MoveGameObjectToScene(go, scene);
                foreach (var r in go.GetComponentsInChildren<Renderer>())        // copies: your materials aren't touched
                    r.sharedMaterials = r.sharedMaterials.Select(m => { var c = new Material(m); if (!SetConsole(c, ps3)) Log("no " + look + " maps for " + m.name); return c; }).ToArray();
                var cgo = new GameObject("cam"); SceneManager.MoveGameObjectToScene(cgo, scene);
                var cam = cgo.AddComponent<Camera>();
                cam.scene = scene; cam.enabled = false; cam.clearFlags = CameraClearFlags.SolidColor; cam.allowHDR = false;
                cam.backgroundColor = new Color(.18f, .2f, .25f); cam.nearClipPlane = .03f; cam.farClipPlane = 50; cam.renderingPath = RenderingPath.Forward;
                var lgo = new GameObject("sun"); SceneManager.MoveGameObjectToScene(lgo, scene);
                var sun = lgo.AddComponent<Light>(); sun.type = LightType.Directional; lgo.transform.rotation = Quaternion.Euler(35, 205, 0);
                var body = go.GetComponentsInChildren<SkinnedMeshRenderer>().First(r => r.name == "Body");
                var eye = go.GetComponentsInChildren<Transform>().First(t => t.name == "LeftEye").position; eye.x = 0;
                Save(dir, "head_" + look + ".png", Snap(cam, 700, 800, eye + new Vector3(-.23f, .02f, .94f), eye + new Vector3(0, -.02f, -.03f), 22));
                Save(dir, "suit_" + look + ".png", Snap(cam, 700, 800, new Vector3(-.12f, 1.38f, .75f), new Vector3(0, 1.33f, 0), 24));
                if (!ps3)
                {
                    foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>()) Log(r.name + ": " + r.sharedMesh.vertexCount + " vertices, " + r.sharedMaterials.Length + " materials, " + r.sharedMesh.blendShapeCount + " shapes");
                    int W = 300, H = 300;
                    var sheet = new Texture2D(W * 5, H * 4, TextureFormat.RGB24, false);
                    var mouth = eye + new Vector3(0, -.075f, .02f);
                    var names = Visemes.Select(v => "vrc.v_" + v).Concat(new[] { "Blink", "tbrb_l_smile_open", "tbrb_tongue_out", "tbrb_m_brow_up", "tbrb_jaw_open" }).ToArray();
                    for (int k = 0; k < names.Length; k++)
                    {
                        int bi = body.sharedMesh.GetBlendShapeIndex(names[k]);
                        if (bi < 0) { Log("no shape " + names[k]); continue; }
                        var dv = new Vector3[body.sharedMesh.vertexCount];
                        body.sharedMesh.GetBlendShapeFrameVertices(bi, 0, dv, null, null);
                        Log("  " + names[k] + ": moves " + dv.Count(x => x.magnitude > 1e-5f) + " vertices, most " + (dv.Max(x => x.magnitude) * 1000).ToString("0.0") + " (mm in mesh units)");
                        body.SetBlendShapeWeight(bi, 100);
                        var t = Posed(go, cam, W, H, mouth + new Vector3(-.13f, .02f, .55f), mouth + new Vector3(0, k < 15 ? 0 : .03f, 0), k < 15 ? 15 : 22);
                        sheet.SetPixels(W * (k % 5), H * (3 - k / 5), W, H, t.GetPixels());
                        UnityEngine.Object.DestroyImmediate(t);
                        body.SetBlendShapeWeight(bi, 0);
                    }
                    sheet.Apply(); Save(dir, "visemes.png", sheet);

                    // eyes: at rest, blinking, and with the lid bones turned by hand
                    var eyes = new Texture2D(1500, 300, TextureFormat.RGB24, false);
                    var lids = go.GetComponentsInChildren<Transform>().Where(t => t.name.EndsWith("EyelidUpper")).ToArray();
                    int blink = body.sharedMesh.GetBlendShapeIndex("Blink");
                    Log("Upper lid bones: " + lids.Length);
                    for (int k = 0; k < 5; k++)
                    {
                        body.SetBlendShapeWeight(blink, k == 1 ? 50 : k == 2 ? 100 : 0);
                        var was = lids.Select(l => l.localRotation).ToArray();
                        if (k > 2) foreach (var l in lids) l.rotation = Quaternion.AngleAxis(k == 3 ? -15 : 15, Vector3.right) * l.rotation;
                        var t = Posed(go, cam, 300, 300, eye + new Vector3(-.06f, .01f, .55f), eye, 16);
                        eyes.SetPixels(300 * k, 0, 300, 300, t.GetPixels()); UnityEngine.Object.DestroyImmediate(t);
                        for (int q = 0; q < lids.Length; q++) lids[q].localRotation = was[q];
                    }
                    body.SetBlendShapeWeight(blink, 0);
                    eyes.Apply(); Save(dir, "eyes.png", eyes);

                    // move the humanoid rig through its muscles: T-pose, then arms down with bent elbows and a turned head
                    var an = go.GetComponent<Animator>();
                    var h = new HumanPoseHandler(an.avatar, go.transform);
                    var pose = new HumanPose(); h.GetHumanPose(ref pose);
                    Action<string, float> mus = (n, v) => { int q = Array.IndexOf(HumanTrait.MuscleName, n); if (q >= 0) pose.muscles[q] = v; else Log("no muscle " + n); };
                    for (int q = 0; q < pose.muscles.Length; q++) pose.muscles[q] = 0;
                    foreach (var sd in new[] { "Left", "Right" }) { mus(sd + " Arm Down-Up", .4f); mus(sd + " Forearm Stretch", 1); mus(sd + " Lower Leg Stretch", 1); mus(sd + " Upper Leg Front-Back", .6f); }
                    h.SetHumanPose(ref pose);
                    Save(dir, "tpose.png", Posed(go, cam, 900, 900, new Vector3(0, 1.0f, 4.6f), new Vector3(0, .95f, 0), 25));
                    foreach (var sd in new[] { "Left", "Right" }) { mus(sd + " Arm Down-Up", -.35f); mus(sd + " Forearm Stretch", -.1f); mus(sd + " Arm Front-Back", .25f); mus(sd + " Index 1 Stretched", -.8f); mus(sd + " Middle 1 Stretched", -.8f); mus(sd + " Ring 1 Stretched", -.8f); mus(sd + " Little 1 Stretched", -.8f); }
                    mus("Head Turn Left-Right", .5f); mus("Left Lower Leg Stretch", .3f); mus("Left Upper Leg Front-Back", .1f);
                    h.SetHumanPose(ref pose);
                    Save(dir, "pose.png", Posed(go, cam, 900, 900, new Vector3(-1.4f, 1.2f, 4.3f), new Vector3(0, .95f, 0), 25));
                }
                var pp = AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/" + man.instrument + ".prefab");
                if (pp != null && !ps3)
                {
                    go.SetActive(false);
                    var pr = UnityEngine.Object.Instantiate(pp); SceneManager.MoveGameObjectToScene(pr, scene);
                    var rs = pr.GetComponentsInChildren<Renderer>();
                    var bb = rs[0].bounds; foreach (var r in rs) bb.Encapsulate(r.bounds);
                    Log("Instrument " + man.instrument + ": size " + bb.size.ToString("0.000") + ", centre " + bb.center.ToString("0.000"));
                    var gb = pr.GetComponentsInChildren<Transform>().FirstOrDefault(t => t.name == "Guitar");
                    if (gb)
                    {
                        // draw the grab bone, then swing it to check the whole guitar follows
                        var end = gb.Find("Guitar_End");
                        Log("  bone Guitar at " + gb.position.ToString("0.000") + ", end at " + end.position.ToString("0.000"));
                        var rod = GameObject.CreatePrimitive(PrimitiveType.Cylinder); SceneManager.MoveGameObjectToScene(rod, scene);
                        rod.transform.position = (gb.position + end.position) / 2; rod.transform.up = end.position - gb.position;
                        rod.transform.localScale = new Vector3(.008f, (end.position - gb.position).magnitude / 2, .008f);
                        rod.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("Unlit/Color")) { color = Color.green };
                        rod.transform.SetParent(gb, true);
                        Save(dir, "guitar_side.png", Posed(pr, cam, 500, 900, bb.center + Vector3.right * 2.2f, bb.center, 28));
                        var q = gb.rotation; gb.rotation = Quaternion.AngleAxis(50, Vector3.forward) * q;
                        Save(dir, "guitar_swung.png", Posed(pr, cam, 900, 900, bb.center + Vector3.forward * 2.4f, bb.center, 34));
                        gb.rotation = q; UnityEngine.Object.DestroyImmediate(rod);
                    }
                    Save(dir, "instrument.png", Snap(cam, 900, 900, bb.center + new Vector3(-.5f, .45f, 2).normalized * bb.extents.magnitude * 3.4f, bb.center, 34));
                }
                EditorSceneManager.ClosePreviewScene(scene); open = false;
            }
            var sh = Shader.Find("TBRB/Character");
            Log("Shader has error: " + ShaderUtil.ShaderHasError(sh));
            foreach (var m in ShaderUtil.GetShaderMessages(sh)) Log("  " + m.severity + " line " + m.line + " " + m.message);
            Log("Done.");
        }
        catch (Exception e) { Log("ERROR " + e); Debug.LogException(e); }
        finally
        {
            if (open) EditorSceneManager.ClosePreviewScene(scene);
            File.WriteAllText(Path.GetFullPath(dir + "/Preview~/unity_report.txt"), DateTime.Now + "\n" + log);
        }
    }
}

// The "Console Look" dropdown on TBRB/Character materials
public class TBRBConsoleDrawer : MaterialPropertyDrawer
{
    static string warn = "";
    public override float GetPropertyHeight(MaterialProperty prop, string label, MaterialEditor editor)
    {
        return EditorGUIUtility.singleLineHeight * (warn == "" ? 1 : 3);
    }
    public override void OnGUI(Rect r, MaterialProperty prop, GUIContent label, MaterialEditor editor)
    {
        float h = EditorGUIUtility.singleLineHeight;
        EditorGUI.showMixedValue = prop.hasMixedValue;
        EditorGUI.BeginChangeCheck();
        int v = EditorGUI.Popup(new Rect(r.x, r.y, r.width, h), label.text, prop.floatValue > .5f ? 1 : 0, new[] { "Xbox 360", "PS3" });
        bool changed = EditorGUI.EndChangeCheck();
        EditorGUI.showMixedValue = false;
        if (changed)
        {
            Undo.RecordObjects(prop.targets, "Console Look");
            var bad = prop.targets.OfType<Material>().Where(m => !TBRBAvatarBuilder.SetConsole(m, v == 1)).Select(m => m.name).ToArray();
            foreach (var t in prop.targets) EditorUtility.SetDirty(t);
            warn = bad.Length == 0 ? "" : "No " + (v == 1 ? "PS3" : "Xbox") + " normal maps for: " + string.Join(", ", bad);
        }
        if (warn != "") EditorGUI.HelpBox(new Rect(r.x, r.y + h, r.width, h * 2), warn, MessageType.Info);
    }
}
#endif
