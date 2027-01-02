// The avatar half of TBRB > Beatle Maker: textures, materials, the humanoid rig and the VRChat descriptor (15 visemes,
// eye look, blinking). TBRBPlayBuilder.cs adds the instruments, TBRBBeatleMaker.cs is the window and the wardrobe.
// "Console Look" on a material swaps its normal maps between Xbox 360 and PS3.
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

public static partial class TBRBAvatarBuilder
{
    [Serializable] class FurSet { public int layers; public float thickness, curvature, shellOut, falloff, stretch, slide, gravity; public float[] roots, ends; }
    [Serializable] class Mat
    {
        public string name, file, diffuse, normal, specular, detail, normalPS3, detailPS3, eye, cube;
        public int variation, cubeSize, cubeMips;
        public float[] color, specRGB, spec2RGB, rimRGB;
        public float detailTiling, detailStrength, deNormal, specPower, rimPower, alphaThreshold;
        public bool rimAlways, cull, transparent, zWrite, alphaCut;
        public FurSet fur;
    }
    [Serializable] class Part { public string mesh; public Mat[] materials; public string[] shapes; public int triangles; public bool rigged; public KitPlay play; }
    [Serializable] class Pick { public string category; public int option; }
    [Serializable] class Option { public string name, label; public string[] pieces, of, also; public Pick[] auto; }
    [Serializable] class Category { public string name; public Option[] options; }
    [Serializable] class Inst { public string name, label, kind; public Part part; public float[] size; public float reach; }
    [Serializable] class Manifest
    {
        public int format; public string name, member; public bool hasPS3;
        public Part avatar; public Category[] wardrobe; public Inst[] instruments, props; public Play play; public LoopInfo[] loops; public string[] files, songs;
    }

    static readonly string[] Visemes = { "sil", "pp", "ff", "th", "dd", "kk", "ch", "ss", "nn", "rr", "aa", "e", "ih", "oh", "ou" };
    const string StageParam = "TBRB/StageLights";
    static readonly StringBuilder log = new StringBuilder();
    static void Log(string s) { log.AppendLine(s); }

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
        string last = Directory.Exists(Path.GetFullPath(dir + "/Play")) ? Directory.GetFiles(Path.GetFullPath(dir + "/Play"), "*_base.prefab").FirstOrDefault() : null;
        foreach (var i in part.materials)
        {
            string path = dir + "/Materials/" + (string.IsNullOrEmpty(i.file) ? i.name : i.file) + ".mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            string stamp = JsonUtility.ToJson(i);
            bool p = ps3 && (i.normal == "" || i.normalPS3 != "") && (i.detail == "" || i.detailPS3 != "");
            // a material that's already there is yours to change: it's only set again when the export has new values for it
            var kept = m == null ? null : AssetImporter.GetAtPath(path);
            bool yours = kept != null && kept.userData == "" && last != null && File.GetLastWriteTime(Path.GetFullPath(path)) > File.GetLastWriteTime(last).AddSeconds(2);
            if (kept != null && (yours || kept.userData == stamp))
            {
                if (m.GetFloat("_Console") > .5f != p) SetConsole(m, p);
                if (kept.userData == "") { kept.userData = stamp; AssetDatabase.WriteImportSettingsIfDirty(path); }
                d[i.name] = m;
                continue;
            }
            if (m == null) { m = new Material(sh); AssetDatabase.CreateAsset(m, path); }
            m.shader = sh;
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
            bool fur = i.fur != null && i.fur.layers > 1;
            m.SetFloat("_Fur", fur ? 1 : 0);
            if (fur)
            {
                m.SetVector("_FurShape", new Vector4(i.fur.thickness, i.fur.curvature, i.fur.shellOut, i.fur.falloff));
                m.SetVector("_FurMotion", new Vector4(i.fur.stretch, i.fur.slide, i.fur.gravity, i.fur.layers));
                m.SetColor("_FurRoots", Col(i.fur.roots)); m.SetColor("_FurEnds", Col(i.fur.ends));
                m.SetFloat("_AlphaCut", 0);
            }
            m.SetFloat("_SrcBlend", i.transparent || fur ? 5 : 1);
            m.SetFloat("_DstBlend", i.transparent || fur ? 10 : 0);
            m.SetFloat("_ZWrite", i.transparent && !i.zWrite && !fur ? 0 : 1);
            m.renderQueue = fur ? 2460 : !i.transparent ? -1 : i.zWrite ? 2900 : 3000;                    // solid parts of a see-through material hide what's behind
            EditorUtility.SetDirty(m);
            AssetImporter.GetAtPath(path).userData = stamp; AssetDatabase.WriteImportSettingsIfDirty(path);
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
        mi.meshOptimizationFlags = MeshOptimizationFlags.VertexOrder;      // faces stay in order: fur is drawn inside to outside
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
    // like: a model that stands the way this one should (a file of clips has him in the first clip's pose)
    static bool MakeHuman(ModelImporter mi, string fbx, GameObject like = null)
    {
        var known = new HashSet<string>(mi.humanDescription.skeleton.Select(b => b.name.Replace("(Clone)", "")));
        var bones = AssetDatabase.LoadAssetAtPath<GameObject>(fbx).GetComponentsInChildren<Transform>().Skip(1);
        if (!like && mi.animationType == ModelImporterAnimationType.Human && bones.All(t => known.Contains(t.name))) return false;
        mi.animationType = ModelImporterAnimationType.Generic;
        mi.SaveAndReimport();
        var src = AssetDatabase.LoadAssetAtPath<GameObject>(fbx);
        var tmp = UnityEngine.Object.Instantiate(src);
        tmp.name = src.name;
        tmp.hideFlags = HideFlags.HideAndDontSave;
        if (like)
        {
            var at = like.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
            foreach (var t in tmp.GetComponentsInChildren<Transform>(true)) if (t != tmp.transform && at.ContainsKey(t.name)) t.SetPositionAndRotation(at[t.name].position, at[t.name].rotation);
        }
        HumanDescription hd;
        try { hd = Describe(tmp); }
        finally { UnityEngine.Object.DestroyImmediate(tmp); }
        mi.animationType = ModelImporterAnimationType.Human;
        mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        mi.humanDescription = hd;
        return true;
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

    static T Fresh<T>(string path) where T : ScriptableObject
    {
        AssetDatabase.DeleteAsset(path);
        var a = ScriptableObject.CreateInstance<T>();
        AssetDatabase.CreateAsset(a, path);
        return a;
    }

    static void Setup(GameObject go)
    {
        var body = go.GetComponentsInChildren<SkinnedMeshRenderer>().First(r => r.name == "Body");
        var by = new Dictionary<string, Transform>();
        foreach (var t in go.GetComponentsInChildren<Transform>()) by[t.name] = t;
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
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

        d.customizeAnimationLayers = true;
        d.baseAnimationLayers = new[]
        {
            Layer(VRCAvatarDescriptor.AnimLayerType.Base, null), Layer(VRCAvatarDescriptor.AnimLayerType.Additive, null),
            Layer(VRCAvatarDescriptor.AnimLayerType.Gesture, null), Layer(VRCAvatarDescriptor.AnimLayerType.Action, null),
            Layer(VRCAvatarDescriptor.AnimLayerType.FX, null)
        };
        d.specialAnimationLayers = new[]
        {
            Layer(VRCAvatarDescriptor.AnimLayerType.Sitting, null), Layer(VRCAvatarDescriptor.AnimLayerType.TPose, null),
            Layer(VRCAvatarDescriptor.AnimLayerType.IKPose, null)
        };
        Log("VRChat descriptor set up");
#else
        Log("No VRChat avatar SDK in this project: made the model only");
#endif
    }

#if VRC_SDK_VRCSDK3
    static VRCAvatarDescriptor.CustomAnimLayer Layer(VRCAvatarDescriptor.AnimLayerType t, RuntimeAnimatorController c)
    {
        return new VRCAvatarDescriptor.CustomAnimLayer { type = t, animatorController = c, isDefault = c == null, isEnabled = true };
    }
#endif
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
