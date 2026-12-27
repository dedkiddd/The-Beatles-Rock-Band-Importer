// TBRB > Quest Materials: makes a copy of an avatar that wears VRChat's own Quest shaders with the game's lighting baked in.
// VRChat doesn't allow custom shaders on Quest avatars, or a cube map of your own in the ones it has. So TBRBQuestBake.shader
// draws the game's lights, highlights and cube maps into small matcaps, shared by all outfits, and Toon Standard shows those.
// The avatar you pick, its materials and its PC textures aren't changed.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;

public class TBRBQuest : EditorWindow
{
    public enum Look { GameLight, WorldLight }
    public enum Lights { White, Stage }

    const string Toon = "VRChat/Mobile/Toon Standard", See = "VRChat/Mobile/Particles/Multiply", Home = "Assets/TBRB Quest";
    // TBRB/Character's stage lights. White keeps their brightness and drops the colour.
    static readonly Vector4 KeyDir = new Vector4(.4147f, .2566f, .8730f, 0), FillDir = new Vector4(-.7179f, .2903f, .6328f, 0);
    static readonly Vector4 KeyCol = new Vector4(.8157f, .7255f, .6235f, 1), FillCol = new Vector4(.4588f, .2863f, .6706f, 1);
    static readonly string[] Kinds = { "Clothes", "Skin", "Hair" };

    GameObject avatar; Look look; Lights lights; float ambient = .2f, shine = 1; bool shrink = true; int size = 1024;
    string report = ""; Vector2 scroll;

    [MenuItem("TBRB/Quest Materials")]
    static void Open() { var w = GetWindow<TBRBQuest>("Quest Materials"); w.minSize = new Vector2(400, 420); w.avatar = Selection.activeGameObject; }

    void OnGUI()
    {
        EditorGUILayout.HelpBox("Makes a Quest copy of an avatar with the game's look, using only shaders VRChat allows there. The one you pick isn't changed.", MessageType.Info);
        avatar = (GameObject)EditorGUILayout.ObjectField("Avatar", avatar, typeof(GameObject), true);
        look = (Look)EditorGUILayout.EnumPopup(new GUIContent("Look", "Game Light: the game's lights are baked in and stay in front of him. World Light: the world's light, with the game's falloff and highlights."), look);
        if (look == Look.GameLight)
        {
            lights = (Lights)EditorGUILayout.EnumPopup(new GUIContent("Lights", "White, or the game's yellow and purple stage lights"), lights);
            ambient = EditorGUILayout.Slider(new GUIContent("Shadow Brightness", "0 is the game's stage"), ambient, 0, .6f);
        }
        shine = EditorGUILayout.Slider("Shine", shine, 0, 1);
        shrink = EditorGUILayout.Toggle(new GUIContent("Shrink Android Textures", "Sets an Android size on textures that don't have one yet. PC stays as it is."), shrink);
        if (shrink) size = EditorGUILayout.IntPopup("Largest Texture", size, new[] { "512", "1024", "2048" }, new[] { 512, 1024, 2048 });
        using (new EditorGUI.DisabledScope(avatar == null))
            if (GUILayout.Button("Make the Quest copy", GUILayout.Height(32)))
            {
                try { report = Make(avatar, look, lights, ambient, shine, shrink ? size : 0); }
                catch (Exception e) { Debug.LogException(e); report = "It stopped: " + e.Message; }
                finally { EditorUtility.ClearProgressBar(); }
            }
        scroll = EditorGUILayout.BeginScrollView(scroll);
        if (report != "") EditorGUILayout.HelpBox(report, MessageType.None);
        EditorGUILayout.EndScrollView();
    }

    // ---------------------------------------------------------------- what a material is, in the game's terms
    class Info
    {
        public Material src; public int kind; public bool see, cut, fur, two;
        public Texture main, bump, eye, cube;
        public Color tint = Color.white; public Vector3 spec, spec2, rim; public float power, rimPower = 4, rimAlways, eyeAmount, cubeAmount, bumpScale = 1; public Vector3 albedo = new Vector3(.5f, .5f, .5f);
        public Vector4 cubeAmbient = new Vector4(.357f, .357f, .357f, 1);
        public bool Mirror { get { return eye != null && eyeAmount > 0 || cube != null && cubeAmount > 0; } }
    }

    static Vector3 V(Color c) { return new Vector3(c.r, c.g, c.b); }
    static float Lum(Vector3 c) { return c.x * .2126f + c.y * .7152f + c.z * .0722f; }
    static Texture Get(Material m, string p) { return m.HasProperty(p) ? m.GetTexture(p) : null; }

    static Info Look_(Material m)
    {
        var i = new Info { src = m, main = Get(m, "_MainTex"), bump = Get(m, "_BumpMap") };
        if (m.HasProperty("_Color")) i.tint = m.GetColor("_Color");
        if (m.shader.name == "TBRB/Character")
        {
            if (m.GetFloat("_Console") > .5f)               // the PS3 normal maps aren't Unity normal maps, so take the Xbox ones
            {
                var x = new Material(m); i.bump = TBRBAvatarBuilder.SetConsole(x, false) ? x.GetTexture("_BumpMap") : null; DestroyImmediate(x);
            }
            i.kind = Mathf.Clamp(Mathf.RoundToInt(m.GetFloat("_Variation")), 0, 2);
            Color map = Average(m.GetTexture("_SpecMap"));
            i.spec = Vector3.Scale(V(m.GetColor("_SpecRGB")), V(map)); i.spec2 = Vector3.Scale(V(m.GetColor("_Spec2RGB")), V(map));
            i.power = m.GetFloat("_SpecPower") * map.a;
            i.rim = V(m.GetColor("_RimRGB")); i.rimPower = m.GetFloat("_RimPower"); i.rimAlways = m.GetFloat("_RimAlways");
            i.eye = m.GetTexture("_EyeTex"); i.eyeAmount = m.GetFloat("_EyeReflect");
            i.cube = m.GetTexture("_Cube"); i.cubeAmount = m.GetFloat("_CubeAmount"); i.cubeAmbient = m.GetColor("_CubeAmbient");
            i.bumpScale = 1 - m.GetFloat("_DeNormal");
            i.fur = m.GetFloat("_Fur") > .5f; i.cut = m.GetFloat("_AlphaCut") > .5f; i.two = m.GetFloat("_Cull") < .5f;
            if (!i.fur && m.GetFloat("_DstBlend") > .5f)
            {
                // blended, but with a solid middle (hair): Quest can only show that solid. The rest are lenses and lashes
                i.see = m.GetFloat("_ZWrite") < .5f || i.kind != 2 && Average(i.main).a * i.tint.a < .6f; i.cut |= !i.see;
            }
        }
        else                                                // some other shader: go by the name
        {
            string n = m.name.ToLowerInvariant();
            i.kind = Regex.IsMatch(n, "hair|beard|moustache|mustache|brow") ? 2 : Regex.IsMatch(n, "skin|face|head|hand") ? 1 : 0;
            i.see = m.renderQueue >= 2900; i.cut = !i.see && m.renderQueue >= 2450;
        }
        i.albedo = Vector3.Scale(V(Average(i.main)), V(i.tint));
        return i;
    }

    // ---------------------------------------------------------------- pictures
    static Color Average(Texture t)                         // in display values
    {
        if (t == null) return Color.white;
        var rt = RenderTexture.GetTemporary(8, 8, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        Graphics.Blit(t, rt);
        var small = Read(rt); var p = small.GetPixels32(); DestroyImmediate(small); RenderTexture.ReleaseTemporary(rt);
        float r = 0, g = 0, b = 0, a = 0; foreach (var c in p) { r += c.r; g += c.g; b += c.b; a += c.a; }
        float k = 1f / (255 * p.Length); return new Color(r * k, g * k, b * k, a * k);
    }

    static Texture2D Read(RenderTexture rt)
    {
        var old = RenderTexture.active; RenderTexture.active = rt;
        var t = new Texture2D(rt.width, rt.height, TextureFormat.RGBA32, false); t.hideFlags = HideFlags.HideAndDontSave;
        t.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0); t.Apply(); RenderTexture.active = old;
        return t;
    }

    static float Gain(Material bake)                        // how far the shading goes above white
    {
        bake.SetFloat("_Gain", 4); var rt = RenderTexture.GetTemporary(64, 64, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        Graphics.Blit(null, rt, bake); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
        float top = 0; foreach (var c in t.GetPixels32()) top = Mathf.Max(top, Mathf.Max(c.r, Mathf.Max(c.g, c.b)) / 255f * 4);
        DestroyImmediate(t); top = Mathf.Clamp(top, 1, 4); bake.SetFloat("_Gain", top); return top;
    }

    static Texture2D Draw(Material bake, string path, int w, int h, Texture src)
    {
        var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        bake.SetTexture("_MainTex", src);
        Graphics.Blit(src, rt, bake);
        var t = Read(rt); File.WriteAllBytes(Path.GetFullPath(path), t.EncodeToPNG());
        DestroyImmediate(t); RenderTexture.ReleaseTemporary(rt);
        AssetDatabase.ImportAsset(path);
        var imp = (TextureImporter)AssetImporter.GetAtPath(path);
        imp.wrapMode = src == null ? TextureWrapMode.Clamp : TextureWrapMode.Repeat; imp.sRGBTexture = true; imp.streamingMipmaps = true;
        imp.mipmapEnabled = h > 4; imp.alphaSource = TextureImporterAlphaSource.None;
        Android(imp, 256, TextureImporterFormat.ASTC_6x6); imp.SaveAndReimport();
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    static void Android(TextureImporter imp, int max, TextureImporterFormat f)
    {
        var s = imp.GetPlatformTextureSettings("Android");
        s.name = "Android"; s.overridden = true; s.maxTextureSize = max; s.format = f; imp.SetPlatformTextureSettings(s);
    }

    static void Shrink(Texture t, int max)
    {
        var imp = t == null ? null : AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(t)) as TextureImporter;
        if (imp == null || imp.GetPlatformTextureSettings("Android").overridden) return;
        Android(imp, max, TextureImporterFormat.ASTC_6x6); imp.SaveAndReimport();
    }

    static string Folder(string path)
    {
        string at = "Assets";
        foreach (var p in path.Split('/').Skip(1)) { if (!AssetDatabase.IsValidFolder(at + "/" + p)) AssetDatabase.CreateFolder(at, p); at += "/" + p; }
        return at;
    }

    static string Clean(string s) { return Regex.Replace(s, "[^\\w \\-]", "_").Trim(); }
    static string Hash(string path) { using (var md = MD5.Create()) return BitConverter.ToString(md.ComputeHash(File.ReadAllBytes(Path.GetFullPath(path)))); }
    static string Id(UnityEngine.Object o) { return o == null ? "" : AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(o)); }

    static void Set(Material bake, int mode, Info i, Lights l, float amb, float shine)
    {
        bool stage = l == Lights.Stage;
        Func<Vector4, Vector4> col = c => stage ? c : Vector4.one * Lum(c);
        bake.SetFloat("_Mode", mode); bake.SetFloat("_Variation", i.kind); bake.SetFloat("_Ambient", amb);
        bake.SetVector("_KeyDir", KeyDir); bake.SetVector("_FillDir", FillDir); bake.SetVector("_KeyCol", col(KeyCol)); bake.SetVector("_FillCol", col(FillCol));
        bake.SetVector("_Spec", i.spec * shine); bake.SetVector("_Spec2", i.spec2 * shine); bake.SetFloat("_Power", i.power);
        bake.SetVector("_Rim", i.rim); bake.SetFloat("_RimPower", i.rimPower); bake.SetFloat("_RimAlways", i.rimAlways);
        // skin and hair have one colour, so their highlights can keep the light's. Clothes come in all colours: only the brightness counts
        float grey = Mathf.Clamp(Lum(i.albedo), .2f, 1); Func<float, float> one = c => i.kind == 0 ? grey : Mathf.Clamp(c, .1f, 1);
        bake.SetVector("_Albedo", new Vector4(one(i.albedo.x), one(i.albedo.y), one(i.albedo.z), 1)); bake.SetVector("_CubeAmbient", i.cubeAmbient * shine);
        bake.SetTexture("_Cube", i.cube); bake.SetFloat("_CubeAmount", i.cube == null ? 0 : i.cubeAmount);
        bake.SetTexture("_EyeTex", i.eye); bake.SetFloat("_EyeAmount", i.eye == null ? 0 : i.eyeAmount);
    }

    // One picture for every material of a kind, so all outfits share it: the average of their numbers
    static Info Shared(IEnumerable<Info> all)
    {
        var a = all.ToArray(); float k = 1f / a.Length; var s = new Info { kind = a[0].kind, rimPower = 0, albedo = new Vector3() };
        foreach (var i in a)
        {
            s.spec += i.spec * k; s.spec2 += i.spec2 * k; s.rim += i.rim * k; s.power += i.power * k; s.rimPower += i.rimPower * k; s.albedo += i.albedo * k;
        }
        s.rimAlways = a.Count(i => i.rimAlways > .5f) * 2 > a.Length ? 1 : 0;
        return s;
    }

    // ---------------------------------------------------------------- the copy
    public static string Make(GameObject avatar, Look look, Lights lights, float ambient, float shine, int max)
    {
        Shader toon = Shader.Find(Toon), see = Shader.Find(See), bakeShader = Shader.Find("Hidden/TBRB/QuestBake");
        if (toon == null || see == null) throw new Exception("This project's VRChat SDK has no " + Toon + ". Update the SDK to 3.8.1 or newer in the Creator Companion.");
        if (bakeShader == null) throw new Exception("TBRBQuestBake.shader isn't in the project");
        if (PlayerSettings.colorSpace != ColorSpace.Linear) throw new Exception("The project has to be in Linear colour space (Project Settings > Player), like every VRChat project");

        string dir = Folder(Home + "/" + Clean(avatar.name)), pics = Folder(dir + "/Matcaps");
        var log = new StringBuilder(); var bake = new Material(bakeShader);
        var mats = avatar.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials).Where(m => m != null && !m.shader.name.StartsWith("VRChat/Mobile/")).Distinct().ToArray();
        if (mats.Length == 0) throw new Exception("There's nothing to change on " + avatar.name);
        var infos = mats.Select(Look_).ToArray();

        bool game = look == Look.GameLight;
        var solid = infos.Where(i => !i.see).ToArray();
        var shade = new Dictionary<int, Texture2D>(); var gloss = new Dictionary<int, Texture2D>(); var top = new Dictionary<int, float>();
        var gain = new Dictionary<int, float>(); var ramp = new Dictionary<int, Texture2D>(); var mirror = new Dictionary<string, Texture2D>();
        foreach (var g in solid.GroupBy(i => i.kind))
        {
            var plain = g.Where(i => !i.Mirror).ToArray();
            if (plain.Length > 0 && game)
            {
                Set(bake, 0, Shared(plain), lights, ambient, shine); gain[g.Key] = Gain(bake); shade[g.Key] = Draw(bake, pics + "/" + Kinds[g.Key] + ".png", 256, 256, null);
            }
            if (plain.Length > 0 && !game)
            {
                // the shiniest one is at full strength, the others turn it down
                var s = Shared(plain); var best = plain.OrderByDescending(i => Lum(i.spec + i.spec2)).First(); s.spec = best.spec; s.spec2 = best.spec2; top[g.Key] = Lum(best.spec + best.spec2);
                Set(bake, 1, s, Lights.White, 0, shine); gloss[g.Key] = Draw(bake, pics + "/" + Kinds[g.Key] + " shine.png", 256, 256, null);
            }
            if (!game || g.Any(i => i.Mirror))
            {
                int r = Mathf.Min(g.Key, 1);                // skin and hair fall off the same way
                if (!ramp.ContainsKey(r)) { Set(bake, 2, new Info { kind = r }, lights, 0, 0); ramp[r] = Draw(bake, pics + "/" + (r == 0 ? "Clothes" : "Skin and hair") + " ramp.png", 128, 4, null); }
            }
        }

        var made = new Dictionary<Material, Material>(); var used = new HashSet<string>(StringComparer.OrdinalIgnoreCase); var kept = new List<string>(); var fresh = new List<string>();
        for (int n = 0; n < infos.Length; n++)
        {
            var i = infos[n]; EditorUtility.DisplayProgressBar("Quest materials", i.src.name, (float)n / infos.Length);
            string name = Clean(i.src.name); for (int k = 2; !used.Add(name); k++) name = Clean(i.src.name) + " " + k;
            string path = dir + "/" + name + ".mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            string was = m == null ? "" : AssetImporter.GetAtPath(path).userData;
            if (m != null && was != Hash(path)) { made[i.src] = m; kept.Add(name); continue; }       // changed by hand since: it's yours
            if (m == null) { m = new Material(toon); AssetDatabase.CreateAsset(m, path); }
            fresh.Add(path); made[i.src] = m; m.shaderKeywords = new string[0];

            if (i.see)
            {
                m.shader = see; m.renderQueue = -1;
                bake.SetVector("_Tint", i.tint); bake.SetFloat("_Mode", 3);
                m.SetTexture("_MainTex", Draw(bake, pics + "/" + name + " see-through.png", 256, 256, i.main == null ? Texture2D.whiteTexture : i.main));
                Tiling(i.src, m, "_MainTex");
                continue;
            }
            m.shader = toon; m.renderQueue = -1;
            m.SetInt("_Culling", i.two ? 0 : 2); // above white on purpose: the shading matcap is stored that much darker
            float up = game && !i.Mirror ? gain[i.kind] : 1; m.SetColor("_Color", new Color(i.tint.r * up, i.tint.g * up, i.tint.b * up, 1)); m.SetTexture("_MainTex", i.main); Tiling(i.src, m, "_MainTex");
            m.SetTexture("_BumpMap", i.bump); m.SetFloat("_BumpScale", i.bumpScale); Key(m, "USE_NORMAL_MAPS", i.bump != null && i.bumpScale > 0);
            if (i.bump != null) Tiling(i.src, m, "_MainTex", "_BumpMap");
            m.SetFloat("_ShadowAlbedo", 0); m.SetFloat("_ShadowBoost", 0); m.SetFloat("_MinBrightness", .02f); m.SetFloat("_LimitBrightness", 1);

            Texture2D cap; float strength = 1;
            if (i.Mirror)
            {
                string id = string.Join("|", new[] { i.kind.ToString(), Id(i.cube), Id(i.eye), i.spec.ToString("0.00"), i.power.ToString("0"), i.cubeAmount.ToString("0.00"), i.eyeAmount.ToString("0.00"), i.cubeAmbient.ToString("0.00") });
                if (!mirror.TryGetValue(id, out cap)) { Set(bake, 1, i, Lights.White, 0, shine); mirror[id] = cap = Draw(bake, pics + "/Reflection " + (mirror.Count + 1) + ".png", 256, 256, null); }
            }
            else if (game) cap = shade[i.kind];
            else { cap = gloss[i.kind]; strength = top[i.kind] < .001f ? 0 : Mathf.Pow(Mathf.Clamp01(Lum(i.spec + i.spec2) / top[i.kind]), 2.2f); }
            bool multiply = game && !i.Mirror;
            m.SetTexture("_Matcap", cap); m.SetInt("_MatcapType", multiply ? 1 : 0); m.SetFloat("_MatcapStrength", strength); Key(m, "USE_MATCAP", strength > .001f);
            m.SetTexture("_Ramp", multiply ? null : ramp[Mathf.Min(i.kind, 1)]);        // no ramp = flat: the light is already in the matcap
            if (max > 0) { Shrink(i.main, max); Shrink(i.bump, Mathf.Max(256, max / 2)); }
        }
        foreach (var p in fresh) EditorUtility.SetDirty(AssetDatabase.LoadAssetAtPath<Material>(p));
        AssetDatabase.SaveAssets();
        foreach (var p in fresh) { var imp = AssetImporter.GetAtPath(p); imp.userData = Hash(p); AssetDatabase.WriteImportSettingsIfDirty(p); }
        DestroyImmediate(bake);

        var go = Instantiate(avatar); go.name = GameObjectUtility.GetUniqueNameForSibling(null, avatar.name + " (Quest)");
        go.transform.position = avatar.transform.position + Vector3.right * 1.2f; go.SetActive(true);
        foreach (var r in go.GetComponentsInChildren<Renderer>(true)) r.sharedMaterials = r.sharedMaterials.Select(x => x != null && made.ContainsKey(x) ? made[x] : x).ToArray();
        Undo.RegisterCreatedObjectUndo(go, "Quest copy"); Selection.activeGameObject = go;

        log.AppendLine(go.name + " is in the scene: " + made.Count + " materials, " + (shade.Count + gloss.Count + mirror.Count) + " matcaps between them.");
        if (kept.Count > 0) log.AppendLine("\nLeft alone, because you changed them: " + string.Join(", ", kept));
        Note(log, infos, i => i.cut, "Cut-outs don't exist on Quest, so these show solid. Check the edges of hair and lace");
        Note(log, infos, i => i.fur, "Fur can't work on Quest. Take these off");
        Note(log, infos, i => i.see, "See-through ones only darken what's behind them. That suits lenses and lashes, but not white or glowing things");
        var swaps = EditorUtility.CollectDependencies(new UnityEngine.Object[] { go }).OfType<AnimationClip>().Where(c => AnimationUtility.GetObjectReferenceCurveBindings(c).Any(b => AnimationUtility.GetObjectReferenceCurve(c, b).Any(k => k.value is Material))).Select(c => c.name).Distinct().ToArray();
        if (swaps.Length > 0) log.AppendLine("\nThese animations put the PC materials back on: " + string.Join(", ", swaps));
        Debug.Log("[TBRB] " + log); return log.ToString();
    }

    static void Tiling(Material a, Material b, string from, string to = null)
    {
        if (!a.HasProperty(from)) return;
        b.SetTextureScale(to ?? from, a.GetTextureScale(from)); b.SetTextureOffset(to ?? from, a.GetTextureOffset(from));
    }
    static void Key(Material m, string k, bool on) { if (on) m.EnableKeyword(k); else m.DisableKeyword(k); }
    static void Note(StringBuilder log, Info[] all, Func<Info, bool> which, string text)
    {
        var n = all.Where(which).Select(i => i.src.name).ToArray(); if (n.Length > 0) log.AppendLine("\n" + text + ": " + string.Join(", ", n));
    }
}
#endif
