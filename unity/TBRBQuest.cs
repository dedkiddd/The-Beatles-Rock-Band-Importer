// TBRB > Quest Version: a second avatar for Quest and phones, made from the one you pick. That one isn't changed.
//   Triangles  fewer on the clothes, hair and instruments. The face keeps all of his (TBRBLowPoly.cs)
//   Textures   everything on one sheet, so all the outfits and guitars share a handful of materials
//   Version    Bright: VRChat's Toon Standard with soft shadows. Matcap: the game's lights, highlights and reflections baked into
//              matcaps by TBRBQuestBake.shader. Each is an avatar of its own, with nothing of the other on it
//   Limits     PhysBones over VRChat's Quest limit are taken off here, because VRChat would take off all of them
// VRChat doesn't allow custom shaders on Quest avatars, or a cube map of your own in the ones it has. That's why the matcaps.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
#if VRC_SDK_VRCSDK3
using VRC.SDK3.Avatars.ScriptableObjects;
#endif

public class TBRBQuest : EditorWindow
{
    public enum Look { Bright, Matcap, Shine, Era, PC }
    public enum Lights { White, Stage }
    public class Options { public Look look = Look.Bright; public Lights lights = Lights.White; public float shadow = .2f, shine = 1, cloth = .1f, clothes = .6f, rest = .75f; public int sheet = 4096; public string era = ""; }

    const string Toon = "VRChat/Mobile/Toon Standard", See = "VRChat/Mobile/Particles/Multiply";
    // TBRB/Character's stage lights. White keeps their brightness and drops the colour.
    static readonly Vector4 KeyDir = new Vector4(.4147f, .2566f, .8730f, 0), FillDir = new Vector4(-.7179f, .2903f, .6328f, 0);
    static readonly Vector4 KeyCol = new Vector4(.8157f, .7255f, .6235f, 1), FillCol = new Vector4(.4588f, .2863f, .6706f, 1);
    const float Room = 4;                                   // how much brighter than its texture an Era Light one can get
    const float Soft = .2f;                                 // lighter shadows on cloth: a hard step from light to dark looks like satin too
    static readonly string[] Kinds = { "Clothes", "Skin", "Hair" };

    GameObject avatar, quest; readonly Options o = new Options(); string report = ""; Vector2 scroll;

    [MenuItem("TBRB/Quest Version")]
    static void Open() { var w = GetWindow<TBRBQuest>("Quest Version"); w.minSize = new Vector2(400, 460); if (Selection.activeGameObject) w.avatar = Selection.activeGameObject.transform.root.gameObject; }

    // the same without the window: the one you've selected, or the first Beatle in the scene, with the usual settings
    [MenuItem("TBRB/Quick Quest Version/Bright")] static void QuickBright() { Quick(Look.Bright); }
    [MenuItem("TBRB/Quick Quest Version/Matcap")] static void QuickMatcap() { Quick(Look.Matcap); }
    [MenuItem("TBRB/Quick Quest Version/Game Shine")] static void QuickShine() { Quick(Look.Shine); }
    [MenuItem("TBRB/Quick Quest Version/Era Light")] static void QuickEra() { Quick(Look.Era); }
    [MenuItem("TBRB/Quick Quest Version/PC Colors, White Light")] static void QuickPC() { Quick(Look.PC); }
    static void Quick(Look look)
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return;
        var pick = new[] { Selection.activeGameObject }.Concat(UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects()).Where(g => g && g.scene.IsValid()).Select(g => g.transform.root.gameObject)
            .FirstOrDefault(g => g.GetComponentsInChildren<Renderer>(true).Any(r => r.sharedMaterials.Any(m => m && m.shader.name == "TBRB/Character")));
        if (!pick) { Debug.LogWarning("[TBRB] There's no Beatle in this scene to make a Quest version of"); return; }
        try { string said; Make(pick, new Options { look = look, clothes = .6f }, out said); }
        catch (Exception e) { Debug.LogException(e); }
        finally { EditorUtility.ClearProgressBar(); }
    }

    // the PC one and this one side by side, whole and close up
    static void Picture(GameObject pc, GameObject go, string path)
    {
        const int W = 480, H = 760; var all = new Texture2D(W * 4, H, TextureFormat.RGB24, false); var eye = new GameObject("Picture") { hideFlags = HideFlags.HideAndDontSave }; var c = eye.AddComponent<Camera>(); bool was = pc.activeSelf; pc.SetActive(true);
        c.orthographic = true; c.clearFlags = CameraClearFlags.SolidColor; c.backgroundColor = new Color(.35f, .37f, .4f); c.nearClipPlane = .01f; c.farClipPlane = 1.9f; var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 };
        for (int k = 0; k < 4; k++)
        {
            var who = k / 2 == 0 ? pc : go;
            var t = who.transform; if (k == 0) t.Rotate(0, 180, 0); if (k == 2) pc.transform.Rotate(0, 180, 0); bool near = k % 2 == 1; c.orthographicSize = near ? .3f : .98f; eye.transform.position = t.position + t.forward * 1.2f + Vector3.up * (near ? 1.55f : .92f); eye.transform.rotation = Quaternion.LookRotation(-t.forward);
            c.targetTexture = rt; c.Render(); var old = RenderTexture.active; RenderTexture.active = rt; all.ReadPixels(new Rect(0, 0, W, H), k * W, 0); RenderTexture.active = old;
        }
        c.targetTexture = null; DestroyImmediate(eye); rt.Release(); DestroyImmediate(rt); pc.SetActive(was); all.Apply(); File.WriteAllBytes(Path.GetFullPath(path), all.EncodeToPNG()); DestroyImmediate(all); AssetDatabase.ImportAsset(path);
    }

    void OnGUI()
    {
        EditorGUILayout.HelpBox("Makes a second, lighter one for Quest. The one you pick isn't changed.", MessageType.Info);
        avatar = (GameObject)EditorGUILayout.ObjectField("PC avatar", avatar, typeof(GameObject), true);
        o.look = (Look)GUILayout.Toolbar((int)o.look, new[] { "Bright", "Matcap", "Game Shine", "Era Light", "PC Colors" }, GUILayout.Height(26));
        EditorGUILayout.LabelField(o.look == Look.PC ? "The PC one's own colours and shine in a soft white light. No coloured lamps, and no light and dark side from the world's sun." : o.look == Look.Bright ? "VRChat's Toon Standard: bright and simple, in the world's light." : o.look == Look.Shine ? "Closest to the PC one: the world lights him, and the game's own shine maps say where he shines. Needs the scene's sun." : o.look == Look.Era ? "The lamps the game puts on him, painted on: warm from one side, cool from the other. The same whichever way the sun is." : "Closer to the game: its lights and shine are baked into matcaps.", EditorStyles.wordWrappedMiniLabel);
        if (o.look == Look.Matcap)
        {
            o.lights = (Lights)EditorGUILayout.EnumPopup(new GUIContent("Lights", "White, or the game's yellow and purple stage lights"), o.lights);
            o.shadow = EditorGUILayout.Slider(new GUIContent("Shadows", "0 is as dark as the game's stage"), o.shadow, 0, .6f);
        }
        if (o.look == Look.Era)
        {
            var names = new[] { "By his outfits" }.Concat(EraNames).ToArray(); int at = EditorGUILayout.Popup(new GUIContent("Light of", "By his outfits: each in the light of where he wore it. Or one place for all of them. Eras.png beside the finished one shows him in each"), Mathf.Max(0, Array.IndexOf(names, o.era)), names); o.era = at == 0 ? "" : names[at];
        }
        if (o.look == Look.Matcap) o.cloth = EditorGUILayout.Slider(new GUIContent("Shine on cloth", "Satin, leather, guitars and headphones keep theirs"), o.cloth, 0, 1);
        o.shine = EditorGUILayout.Slider(new GUIContent("Shine", "On the Bright one that's only eyes and metal"), o.shine, 0, 1);
        EditorGUILayout.Space();
        o.clothes = EditorGUILayout.Slider(new GUIContent("Clothes keep", "How many of their triangles. .6 is hard to tell apart, .35 is where it starts to show"), o.clothes, .2f, 1);
        o.rest = EditorGUILayout.Slider(new GUIContent("Hair and things keep", "Hair, hands, glasses, guitars, mics. The face always keeps all of his"), o.rest, .2f, 1);
        o.sheet = EditorGUILayout.IntPopup("Texture sheet", o.sheet, new[] { "2048, smaller upload", "4096, sharpest" }, new[] { 2048, 4096 });
        EditorGUILayout.Space();
        using (new EditorGUI.DisabledScope(avatar == null || EditorApplication.isPlayingOrWillChangePlaymode))
            if (GUILayout.Button("Make the " + o.look + " version", GUILayout.Height(32)))
            {
                try { quest = Make(avatar, o, out report); }
                catch (Exception e) { Debug.LogException(e); report = "It stopped: " + e.Message; }
                finally { EditorUtility.ClearProgressBar(); }
            }
#if VRC_SDK_VRCSDK3
        quest = (GameObject)EditorGUILayout.ObjectField("Quest avatar", quest, typeof(GameObject), true);
        string id = TBRBAvatarBuilder.UploadId(avatar), has = TBRBAvatarBuilder.UploadId(quest);
        using (new EditorGUI.DisabledScope(quest == null || id == "" || id == has))
            if (GUILayout.Button(new GUIContent(quest != null && id != "" && id == has ? "They share one upload ID" : "Give it the PC one's upload ID", "Upload the PC one first. With the same ID they're one avatar in VRChat, and everybody sees the right one"))) TBRBAvatarBuilder.ShareId(id, quest);
#endif
        scroll = EditorGUILayout.BeginScrollView(scroll);
        if (report != "") EditorGUILayout.HelpBox(report, MessageType.None);
        EditorGUILayout.EndScrollView();
    }

    // Era Light: the lamps the game itself puts on John in each place, strongest first: colour, then where it comes from as you look at him (x to your left, y up, z towards you).
    // Read from the venues' files. The numbers in front are how the game grades that place's picture, measured on faces in recorded gameplay (Rooftop, Field, Hillside, Good Morning and Walrus are guesses beside those). In the dreamscapes they hang on the game's camera, so the same side of him is always lit whichever way he turns, and a matcap does just that
    class Place { public string name; public Vector3 print, around; public Vector3[] lamps; public Place(string n, Vector3 p, Vector3 a, params Vector3[] l) { name = n; print = p; around = a; lamps = l; } }
    static readonly Place[] Eras =
    {
        new Place("Studio Two", new Vector3(1.28f, 1.48f, 1.64f), new Vector3(.18f, .21f, .27f), new Vector3(.85f, .75f, .59f), new Vector3(-.71f, .28f, .64f), new Vector3(.38f, .46f, .58f), new Vector3(.19f, .68f, .71f)),
        new Place("Cavern", new Vector3(.83f, .93f, .88f), new Vector3(.06f, .07f, .09f), new Vector3(1.40f, 1.27f, 1.02f), new Vector3(-.81f, .35f, .47f), new Vector3(.84f, .89f, .85f), new Vector3(.67f, .26f, .69f)),
        new Place("Ed Sullivan", new Vector3(1.01f, 1.04f, .93f), new Vector3(.11f, .09f, .05f), new Vector3(1.10f, .96f, .67f), new Vector3(.41f, .26f, .87f), new Vector3(.42f, .39f, .57f), new Vector3(-.72f, .29f, .63f)),
        new Place("Shea", new Vector3(.92f, .90f, .96f), new Vector3(.11f, .05f, .05f), new Vector3(.86f, .64f, .58f), new Vector3(.24f, .42f, .87f), new Vector3(.76f, .65f, .58f), new Vector3(.44f, .45f, .78f), new Vector3(.20f, .76f, .76f), new Vector3(-.60f, .36f, .72f)),
        new Place("Budokan", new Vector3(1.10f, 1.06f, 1.12f), new Vector3(.07f, .18f, .37f), new Vector3(.66f, .68f, .95f), new Vector3(.19f, .68f, .71f), new Vector3(.81f, .71f, .56f), new Vector3(-.71f, .28f, .64f)),
        new Place("Rooftop", new Vector3(1.20f, 1.30f, 1.45f), new Vector3(.18f, .21f, .27f), new Vector3(.85f, .75f, .59f), new Vector3(.19f, .68f, .70f), new Vector3(.38f, .46f, .58f), new Vector3(-.72f, .29f, .63f)),
        new Place("Sgt. Pepper", new Vector3(1.28f, 1.30f, 1.50f), new Vector3(.40f, .40f, .40f), new Vector3(.78f, .64f, .20f), new Vector3(.60f, .48f, .64f), new Vector3(.17f, .31f, .32f), new Vector3(-.58f, -.05f, .82f)),
        new Place("Field", new Vector3(1.01f, 1.04f, 1.10f), new Vector3(.35f, .22f, .07f), new Vector3(1.17f, 1.05f, .56f), new Vector3(.54f, .24f, .81f), new Vector3(.47f, .64f, .71f), new Vector3(-.55f, .47f, .69f)),
        new Place("Hillside", new Vector3(1.01f, 1.04f, 1.10f), new Vector3(.35f, .22f, .07f), new Vector3(1.00f, .89f, .47f), new Vector3(.83f, .24f, -.50f), new Vector3(.47f, .64f, .71f), new Vector3(-.25f, .43f, .87f)),
        new Place("Good Morning", new Vector3(1.20f, 1.24f, 1.38f), new Vector3(.27f, .27f, .27f), new Vector3(.35f, .70f, .91f), new Vector3(-.65f, .39f, .65f), new Vector3(.78f, .64f, .20f), new Vector3(.43f, .44f, .79f), new Vector3(.06f, .20f, .23f), new Vector3(-.70f, .12f, -.70f)),
        new Place("Walrus", new Vector3(1.01f, 1.04f, 1.15f), new Vector3(.27f, .27f, .27f), new Vector3(.89f, .89f, .89f), new Vector3(-.95f, .15f, -.29f), new Vector3(.78f, .64f, .20f), new Vector3(.47f, .22f, .85f), new Vector3(.17f, .31f, .32f), new Vector3(-.73f, .22f, .64f)),
    };
    // no lighting to speak of: his textures as they are, with a dim white lamp in front of him so he keeps his shape and his shine
    static readonly Place White = new Place("White", Vector3.zero, Vector3.one * .55f, Vector3.one * .75f, new Vector3(.15f, .42f, .9f));
    public static string[] EraNames { get { return Eras.Select(e => e.name).ToArray(); } }

    // each outfit in the light of where he wore it. What isn't from a place of its own gets the studio's, where the game lets him wear all of them
    static Place Where(string outfit, string always)
    {
        if (always == White.name) return White; var e = Eras.FirstOrDefault(x => x.name == always); if (e != null) return e; string n = outfit.ToLowerInvariant();
        foreach (var k in new[] { "cavern", "sullivan", "shea", "budokan", "rooftop", "pepper", "walrus" }) if (n.Contains(k)) return Eras.First(x => x.name.ToLowerInvariant().Contains(k));
        return Eras[0];
    }

    // his face, hands, hair and guitars go with whatever he has on: the same material once for every place, and the outfit's own switch swaps them
    static readonly Dictionary<string, Material> Lit = new Dictionary<string, Material>(); static readonly Dictionary<Material, string> SortOf = new Dictionary<Material, string>(); static GameObject dressed; static string always = "";
    static Material For(Material m, Place e) { string k; Material v; return m && SortOf.TryGetValue(m, out k) && Lit.TryGetValue(k + "|" + e.name, out v) ? v : m; }
    static void Dress(GameObject go, Place e) { foreach (var r in go.GetComponentsInChildren<Renderer>(true)) if (!r.name.StartsWith("Outfit_")) r.sharedMaterials = r.sharedMaterials.Select(m => For(m, e)).ToArray(); }
    static int Switches(GameObject go, string dir)
    {
        int n = 0;
#if VRC_SDK_VRCSDK3
        var d = go.GetComponent<VRC.SDK3.Avatars.Components.VRCAvatarDescriptor>(); if (!d || d.baseAnimationLayers == null) return 0;
        foreach (var fx in d.baseAnimationLayers.Select(l => l.animatorController).Where(c => c && AssetDatabase.GetAssetPath(c).StartsWith(dir + "/")).Distinct())
            foreach (var clip in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GetAssetPath(fx)).OfType<AnimationClip>())
            {
                // the ones that put an outfit on
                string on = null; foreach (var b in AnimationUtility.GetCurveBindings(clip)) if (b.propertyName == "m_IsActive" && b.path.StartsWith("Outfit_") && AnimationUtility.GetEditorCurve(clip, b).Evaluate(0) > .5f) on = b.path;
                if (on == null) continue; var e = Where(on, always); float end = Mathf.Max(clip.length, 1 / 60f); n++;
                foreach (var r in go.GetComponentsInChildren<Renderer>(true).Where(r => !r.name.StartsWith("Outfit_")))
                {
                    var ms = r.sharedMaterials; for (int k = 0; k < ms.Length; k++)
                    {
                        if (!ms[k] || !SortOf.ContainsKey(ms[k]) || !Lit.ContainsKey(SortOf[ms[k]] + "|" + e.name)) continue; var m = For(ms[k], e);
                        AnimationUtility.SetObjectReferenceCurve(clip, EditorCurveBinding.PPtrCurve(AnimationUtility.CalculateTransformPath(r.transform, go.transform), r.GetType(), "m_Materials.Array.data[" + k + "]"), new[] { new ObjectReferenceKeyframe { time = 0, value = m }, new ObjectReferenceKeyframe { time = end, value = m } });
                    }
                }
                EditorUtility.SetDirty(clip);
            }
#endif
        return n;
    }

    const float Deeper = 1.3f;
    static void Lamps(Material bake, Place e)
    {
        string[] names = { "Key", "Fill", "Third" }; bake.SetFloat("_Ambient", 0); bake.SetVector("_AmbCol", e.around); bake.SetVector("_Print", new Vector4(e.print.x, e.print.y, e.print.z, e.print == Vector3.zero ? 0 : Deeper));
        for (int k = 0; k < 3; k++) { bool has = k * 2 < e.lamps.Length; bake.SetVector("_" + names[k] + "Col", has ? e.lamps[k * 2] : Vector3.zero); bake.SetVector("_" + names[k] + "Dir", has ? e.lamps[k * 2 + 1] : Vector3.forward); }
    }

    // about how light something without shine is in it
    static Vector4 Plainly(Place e)
    {
        var c = e.around; for (int k = 0; k < e.lamps.Length; k += 2) c += e.lamps[k] * .4f; if (e.print != Vector3.zero) { c = Vector3.Scale(c, e.print); c = new Vector3(Mathf.Pow(c.x, Deeper), Mathf.Pow(c.y, Deeper), Mathf.Pow(c.z, Deeper)); }
        return new Vector4(Mathf.Min(1, c.x), Mathf.Min(1, c.y), Mathf.Min(1, c.z), 1);
    }

    // What a place's light makes of one piece, on grey cloth as bright as it is: the lamps keep their colours, and every colour on the piece takes them the same way
    static void Cap(Material bake, Info i, Place e, float shine)
    {
        var s = i.spec; var s2 = i.spec2; if (i.kind == 0) { i.spec = Vector3.one * Lum(s); i.spec2 = Vector3.one * Lum(s2); }
        Set(bake, 0, i, Lights.White, 0, shine); i.spec = s; i.spec2 = s2; Lamps(bake, e); bake.SetVector("_Albedo", Vector4.one * Mathf.Clamp(Mathf.Max(Lum(i.albedo), Mathf.Max(i.albedo.x, Mathf.Max(i.albedo.y, i.albedo.z)) / 2), .12f, 1)); Strongest(bake);
    }

    // The bright line along the edge of some suits. In a matcap it's thinner than a pixel, but Quest's shader can draw one
    static void Edge(Material m, Info i, Place e)
    {
        var all = Vector3.zero; for (int k = 0; k < e.lamps.Length; k += 2) all += e.lamps[k]; Func<Vector3, Vector3> print = c => { if (e.print == Vector3.zero) return c; c = Vector3.Scale(c, e.print); return new Vector3(Mathf.Pow(c.x, Deeper), Mathf.Pow(c.y, Deeper), Mathf.Pow(c.z, Deeper)); };
        var under = Vector3.Scale(i.albedo, e.around + all * .3f); var over = under + Vector3.Scale(Vector3.Scale(i.rim, i.rim) * .7f, all); under = print(under); over = print(over);
        Func<float, float, float> add = (a, b) => Mathf.LinearToGammaSpace(Mathf.Clamp01(Mathf.GammaToLinearSpace(Mathf.Min(1, b)) - Mathf.GammaToLinearSpace(Mathf.Min(1, a))) * .8f);
        Func<float, float> at = f => 1 - Mathf.Sqrt(1 - Mathf.Pow(f, 1 / Mathf.Max(i.rimPower, .5f))); float mid = at(.5f);
        Key(m, "USE_RIMLIGHT", true); m.SetColor("_RimColor", new Color(add(under.x, over.x), add(under.y, over.y), add(under.z, over.z))); m.SetFloat("_RimIntensity", 1); m.SetFloat("_RimAlbedoTint", 0); m.SetFloat("_RimEnvironmental", 1); m.SetFloat("_RimRange", 1 - mid); m.SetFloat("_RimSharpness", mid - at(.05f));
    }

    // him in every place's light, a row each, to choose from. Only the pictures: nothing on him changes
    static void Sheet_(GameObject go, Material bake, Dictionary<string, Info> of, Dictionary<string, float> gains, float shine, string path)
    {
        var rows = new List<Texture2D>(); var faces = new List<Texture2D>(); var junk = new List<UnityEngine.Object>();
        foreach (var e in Eras)
        {
            var now = new Dictionary<string, Material>(); var who = Instantiate(go); who.hideFlags = HideFlags.HideAndDontSave;
            foreach (var r in who.GetComponentsInChildren<Renderer>(true)) r.sharedMaterials = r.sharedMaterials.Select(m =>
            {
                Info i; if (!m || !of.TryGetValue(m.name, out i)) return m; Material n; if (now.TryGetValue(m.name, out n)) return n;
                n = new Material(m); Cap(bake, i, e, shine); var rt = RenderTexture.GetTemporary(256, 256, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(null, rt, bake); var t = Read(rt); RenderTexture.ReleaseTemporary(rt); t.wrapMode = TextureWrapMode.Clamp;
                n.SetTexture("_Matcap", t); float v = Mathf.LinearToGammaSpace(Room * bake.GetFloat("_Gain") / gains[m.name]); n.SetColor("_Color", new Color(v, v, v)); junk.Add(n); junk.Add(t); return now[m.name] = n;
            }).ToArray();
            rows.Add(Outfits(who, false)); faces.Add(Outfits(who, false, null, null, true)); DestroyImmediate(who);
        }
        Rows(path + ".png", rows.ToArray()); Rows(path + ", face.png", faces.ToArray()); foreach (var j in junk) DestroyImmediate(j);
    }

    // ---------------------------------------------------------------- what a material is, in the game's terms
    class Info
    {
        public Material src; public int kind; public Texture gloss, cap; public Info shiny; public Vector3 glossTint, gloss2Tint; public float powerMax; public float glossTop; public string sort; public bool see, cut, fur, furry, two, plain, edge, add, feather; public float push, up = 1; public float[] line; public bool across; public Info Copy() { return (Info)MemberwiseClone(); }
        public Texture main, bump, eye, cube;
        public Color tint = Color.white; public Vector3 spec, spec2, rim; public float power, rimPower = 4, rimAlways, eyeAmount, cubeAmount, bumpScale = 1; public Vector3 albedo = new Vector3(.5f, .5f, .5f);
        public Vector4 cubeAmbient = new Vector4(.357f, .357f, .357f, 1);
        public bool Mirror { get { return eye != null && eyeAmount > 0 || cube != null && cubeAmount > 0; } }
    }

    static Vector3 V(Color c) { return new Vector3(c.r, c.g, c.b); }
    static float Lum(Vector3 c) { return c.x * .2126f + c.y * .7152f + c.z * .0722f; }
    static Texture Get(Material m, string p) { return m.HasProperty(p) ? m.GetTexture(p) : null; }

    // how solid the piece of the picture is that a material uses. The Walrus' mittens share theirs with his fur, which is full of holes
    static readonly Dictionary<Material, float> SolidOf = new Dictionary<Material, float>();
    static void HowSolid(Renderer[] rs)
    {
        SolidOf.Clear(); var sum = new Dictionary<Material, Vector2>(); var seen = new Dictionary<Texture, Color32[]>(); const int S = 256;
        foreach (var r in rs)
        {
            var m = MeshOf(r); if (!m || !m.isReadable) continue; var uv = m.uv; var ms = r.sharedMaterials; if (uv.Length != m.vertexCount) continue;
            for (int i = 0; i < Mathf.Min(m.subMeshCount, ms.Length); i++)
            {
                var x = ms[i]; if (!x || !x.HasProperty("_DstBlend") || x.GetFloat("_DstBlend") < .5f || !x.HasProperty("_MainTex") || !x.GetTexture("_MainTex")) continue; var main = x.GetTexture("_MainTex"); Color32[] px;
                if (!seen.TryGetValue(main, out px)) { var rt = RenderTexture.GetTemporary(S, S, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(main, rt); var t = Read(rt); RenderTexture.ReleaseTemporary(rt); px = seen[main] = t.GetPixels32(); DestroyImmediate(t); }
                Vector2 sc = x.GetTextureScale("_MainTex"), of = x.GetTextureOffset("_MainTex"), had; sum.TryGetValue(x, out had); var tri = m.GetTriangles(i); Func<Vector2, float> at = u => { u = Vector2.Scale(u, sc) + of; return px[(Mathf.FloorToInt(u.y * S) % S + S) % S * S + (Mathf.FloorToInt(u.x * S) % S + S) % S].a / 255f; };
                for (int k = 0; k < tri.Length; k += 3) { Vector2 a = uv[tri[k]], b = uv[tri[k + 1]], c = uv[tri[k + 2]], q = (a + b + c) / 3; float big = Mathf.Abs((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)); had += new Vector2((at(q) + at((a + q) / 2) + at((b + q) / 2) + at((c + q) / 2)) / 4 * big, big); } sum[x] = had;
            }
        }
        foreach (var x in sum) if (x.Value.y > 0) SolidOf[x.Key] = x.Value.x / x.Value.y;
    }

    // Guitar strings are ribbons with a thin line painted on them. Quest gets the lines: each ribbon is made as narrow as its string
    static void Strings(Info i)
    {
        const int S = 256; var rt = RenderTexture.GetTemporary(S, S, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(i.main, rt); var t = Read(rt); RenderTexture.ReleaseTemporary(rt); var px = t.GetPixels32(); DestroyImmediate(t); var x = new float[S]; var y = new float[S];
        for (int k = 0; k < S * S; k++) { x[k % S] += px[k].a / 255f / S; y[k / S] += px[k].a / 255f / S; } Func<float[], float> spread = l => l.Max() - l.Min(); i.across = spread(x) >= spread(y); i.line = i.across ? x : y;
        i.see = i.cut = false; i.main = i.bump = null; i.gloss = null; i.tint = new Color(.7f, .69f, .66f, 1);
    }
    static void Thin(Part p)
    {
        var l = p.i.line; int S = l.Length; Func<float, float> at = u => { float x = u * S - .5f; int a = Mathf.FloorToInt(x); return Mathf.Lerp(l[(a % S + S) % S], l[((a + 1) % S + S) % S], x - a); }; float mark = l.Max() * .4f;
        var tri = new List<int>(); var uv = new List<Vector2>(); var mix = new List<Mix>(); var card = new List<int>();
        for (int k = 0; k < p.tri.Length; k += 3)
        {
            var u = new[] { p.uv[k], p.uv[k + 1], p.uv[k + 2] }; Func<Vector2, float> way = q => p.i.across ? q.x : q.y; float lo = u.Min(way), hi = u.Max(way); if (hi - lo < 1e-4f) continue;
            float den = (u[1].x - u[0].x) * (u[2].y - u[0].y) - (u[1].y - u[0].y) * (u[2].x - u[0].x); if (Mathf.Abs(den) < 1e-9f) continue;
            const int N = 96; float from = -1;
            for (int s = 0; s <= N; s++)
            {
                float v = lo + (hi - lo) * s / N; bool on = s < N && at(v) > mark; if (on && from < 0) from = v; if (on || from < 0) continue;
                foreach (var q in u) { float n = from + (way(q) - lo) / (hi - lo) * (v - from); var g = p.i.across ? new Vector2(n, q.y) : new Vector2(q.x, n); float b = ((g.x - u[0].x) * (u[2].y - u[0].y) - (g.y - u[0].y) * (u[2].x - u[0].x)) / den, c = ((u[1].x - u[0].x) * (g.y - u[0].y) - (u[1].y - u[0].y) * (g.x - u[0].x)) / den; tri.Add(p.tri[k]); uv.Add(g); mix.Add(new Mix { a = p.tri[k], b = p.tri[k + 1], c = p.tri[k + 2], w = new Vector3(1 - b - c, b, c) }); card.Add(tri.Count); }
                from = -1;
            }
        }
        if (tri.Count == 0) return; p.tri = tri.ToArray(); p.uv = uv.ToArray(); p.mix = mix.ToArray(); p.card = card.ToArray();
    }

    static bool IsFeather(Material m) { return m && m.name.ToLowerInvariant().Contains("feather"); }       // the game shades these as hair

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
            Color map = Average(m.GetTexture("_SpecMap")); i.gloss = m.GetTexture("_SpecMap"); i.glossTint = V(m.GetColor("_SpecRGB")); i.gloss2Tint = V(m.GetColor("_Spec2RGB")); i.powerMax = m.GetFloat("_SpecPower");
            i.spec = Vector3.Scale(V(m.GetColor("_SpecRGB")), V(map)); i.spec2 = Vector3.Scale(V(m.GetColor("_Spec2RGB")), V(map));
            i.power = m.GetFloat("_SpecPower") * map.a;
            i.rim = V(m.GetColor("_RimRGB")); i.rimPower = m.GetFloat("_RimPower"); i.rimAlways = m.GetFloat("_RimAlways");
            i.eye = m.GetTexture("_EyeTex"); i.eyeAmount = m.GetFloat("_EyeReflect");
            i.cube = m.GetTexture("_Cube"); i.cubeAmount = m.GetFloat("_CubeAmount"); i.cubeAmbient = m.GetColor("_CubeAmbient");
            i.bumpScale = 1 - m.GetFloat("_DeNormal");
            i.fur = m.GetFloat("_Fur") > .5f; i.cut = m.GetFloat("_AlphaCut") > .5f; i.feather = IsFeather(m); i.two = m.GetFloat("_Cull") < .5f;
            if (i.fur) { i.fur = false; i.furry = true; i.cut = false; i.bump = null; i.gloss = null; i.glossTint = i.gloss2Tint = i.spec = i.spec2 = i.rim = Vector3.zero; i.rimAlways = 0; i.tint *= (m.GetColor("_FurRoots") + m.GetColor("_FurEnds")) / 2; i.push = m.GetVector("_FurShape").x * .0254f * .6f; }
            if (!i.furry && m.GetFloat("_DstBlend") > .5f)
            {
                // blended, but with a solid middle (hair): Quest can only show that solid. The rest are lenses and lashes
                float solid; if (!SolidOf.TryGetValue(m, out solid)) solid = Average(i.main).a; i.see = m.GetFloat("_ZWrite") < .5f || i.kind != 2 && solid * i.tint.a < .6f; i.cut |= !i.see; if (i.main && Regex.IsMatch(m.name.ToLowerInvariant(), "string")) Strings(i);
            }
        }
        else                                                // some other shader: go by the name
        {
            string n = m.name.ToLowerInvariant();
            i.kind = Regex.IsMatch(n, "hair|beard|moustache|mustache|brow") ? 2 : Regex.IsMatch(n, "skin|face|head|hand") ? 1 : 0;
            i.see = m.renderQueue >= 2900; i.cut = !i.see && m.renderQueue >= 2450;
        }
        i.albedo = Vector3.Scale(V(Average(i.main)), V(i.tint));
        if (i.see && m.name.ToLowerInvariant().Contains("lens")) i.tint.a *= .35f;            // on PC their shine gives back most of the light they take
        // brows go with the hair and nails with the skin: fewer materials, and that's how they look anyway
        string nm = m.name.ToLowerInvariant();
        bool gloss = i.power * Lum(i.spec) >= .8f;                                           // leather, varnish, plastic and satin. Other cloth has a wide, soft sheen at most
        i.sort = i.see ? "See-through" : i.eye != null && i.eyeAmount > 0 ? "Eyes" : i.cube != null && i.cubeAmount > 0 ? "Metal" : Regex.IsMatch(nm, "brow|lash") ? "Hair" : nm.Contains("nail") ? "Skin" : i.kind == 0 ? (gloss ? "Shiny things" : "Cloth") : Kinds[i.kind];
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

    static float Gain(Material bake, float most = 4)        // how far the shading goes above white
    {
        bake.SetFloat("_Gain", most); var rt = RenderTexture.GetTemporary(64, 64, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        Graphics.Blit(null, rt, bake); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
        float top = 0; foreach (var c in t.GetPixels32()) top = Mathf.Max(top, Mathf.Max(c.r, Mathf.Max(c.g, c.b)) / 255f * most);
        DestroyImmediate(t); top = Mathf.Clamp(top, 1, most); bake.SetFloat("_Gain", top); return top;
    }

    static Texture2D Draw(Material bake, string path, int w, int h)
    {
        var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        Graphics.Blit(null, rt, bake); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
        return Keep(t, path, 256, h > 4, false, TextureWrapMode.Clamp);
    }

    static Texture2D Keep(Texture2D t, string path, int max, bool mips, bool normal, TextureWrapMode wrap)
    {
        File.WriteAllBytes(Path.GetFullPath(path), t.EncodeToPNG()); DestroyImmediate(t); AssetDatabase.ImportAsset(path);
        var imp = (TextureImporter)AssetImporter.GetAtPath(path);
        imp.textureType = normal ? TextureImporterType.NormalMap : TextureImporterType.Default; imp.sRGBTexture = !normal;
        imp.wrapMode = wrap; imp.streamingMipmaps = true; imp.mipmapEnabled = mips; imp.alphaSource = TextureImporterAlphaSource.None; imp.maxTextureSize = max;
        Android(imp, max, TextureImporterFormat.ASTC_6x6); imp.SaveAndReimport();
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    static void Android(TextureImporter imp, int max, TextureImporterFormat f)
    {
        var s = imp.GetPlatformTextureSettings("Android");
        s.name = "Android"; s.overridden = true; s.maxTextureSize = max; s.format = f; imp.SetPlatformTextureSettings(s);
    }

    static string Folder(string path)
    {
        string at = "Assets";
        foreach (var p in path.Split('/').Skip(1)) { if (!AssetDatabase.IsValidFolder(at + "/" + p)) AssetDatabase.CreateFolder(at, p); at += "/" + p; }
        return at;
    }

    static string Clean(string s) { return Regex.Replace(s, "[^\\w \\-()]", "_").Trim(); }
    static void Set(Material bake, int mode, Info i, Lights l, float amb, float shine)
    {
        bool stage = l == Lights.Stage;
        Func<Vector4, Vector4> col = c => stage ? c : Vector4.one * Lum(c);
        bake.SetFloat("_Mode", mode); bake.SetFloat("_Variation", i.kind); bake.SetFloat("_Ambient", amb);
        bake.SetVector("_AmbCol", Vector4.zero); bake.SetVector("_Print", Vector4.zero); bake.SetVector("_ThirdCol", Vector4.zero); bake.SetVector("_ThirdDir", Vector3.forward); bake.SetFloat("_Whole", 0); bake.SetFloat("_Gain", 1); bake.SetVector("_KeyDir", KeyDir); bake.SetVector("_FillDir", FillDir); bake.SetVector("_KeyCol", col(KeyCol)); bake.SetVector("_FillCol", col(FillCol));
        bake.SetVector("_Spec", i.spec * shine); bake.SetVector("_Spec2", i.spec2 * shine); bake.SetFloat("_Power", i.power);
        bake.SetVector("_Rim", i.edge ? Vector3.zero : i.rim); bake.SetFloat("_RimPower", i.rimPower); bake.SetFloat("_RimAlways", i.rimAlways);
        // skin and hair have one colour, so their highlights can keep the light's. Clothes come in all colours: only the brightness counts
        float grey = Mathf.Clamp(Lum(i.albedo), .2f, 1); Func<float, float> one = c => i.kind == 0 ? grey : Mathf.Clamp(c, .1f, 1);
        if (i.plain) one = c => Mathf.Clamp(c, .05f, 1);                                          // all one colour: then the shine can be white on it, as in the game
        bake.SetVector("_Albedo", new Vector4(one(i.albedo.x), one(i.albedo.y), one(i.albedo.z), 1)); bake.SetVector("_CubeAmbient", i.cubeAmbient * shine);
        bake.SetTexture("_Cube", i.cube); bake.SetFloat("_CubeAmount", i.cube == null ? 0 : i.cubeAmount);
        bake.SetTexture("_EyeTex", i.eye); bake.SetFloat("_EyeAmount", i.eye == null ? 0 : i.eyeAmount);
    }

    // One picture for everything of a sort: the average of their numbers
    static Info Shared(Info[] all, string sort)
    {
        int kind = sort == "Skin" || sort == "Eyes" ? 1 : sort == "Hair" ? 2 : 0;
        var a = all.Where(i => i.kind == kind).ToArray(); if (a.Length == 0) a = all;
        float k = 1f / a.Length; var s = new Info { kind = kind, rimPower = 0, albedo = new Vector3(), eye = a.Select(i => i.eye).FirstOrDefault(t => t), cube = a.Select(i => i.cube).FirstOrDefault(t => t), cubeAmbient = a[0].cubeAmbient };
        foreach (var i in a)
        {
            s.spec += i.spec * k; s.spec2 += i.spec2 * k; s.rim += i.rim * k; s.power += i.power * k; s.rimPower += i.rimPower * k; s.albedo += i.albedo * k;
            s.eyeAmount += i.eyeAmount * k; s.cubeAmount += i.cubeAmount * k;
        }
        s.rimAlways = a.Count(i => i.rimAlways > .5f) * 2 > a.Length ? 1 : 0;
        return s;
    }

    // ---------------------------------------------------------------- one sheet for all the textures
    class Cell { public Info i; public Vector2 lo = Vector2.one * 1e9f, hi = Vector2.one * -1e9f; public int x, y, w, h; public bool Flat { get { return i.main == null && i.bump == null; } } }
    class Sheet { public int w, h; public float scale; public Texture2D colour, bumps, shine; public readonly List<Cell> cells = new List<Cell>(); }
    const int Pad = 6;

    static string CellKey(Info i) { return (i.see ? "see" : "") + "|" + (i.main ? i.main.GetInstanceID() : 0) + "|" + (i.bump ? i.bump.GetInstanceID() : 0) + "|" + i.tint + "|" + i.bumpScale + "|" + i.cut + (i.glossTop > 0 ? "|" + (i.gloss ? i.gloss.GetInstanceID() : 0) + i.glossTint + i.glossTop + (i.cap ? i.sort + i.powerMax : "") : ""); }

    static bool Pack(Sheet s, int W, int H, float scale)
    {
        foreach (var c in s.cells)
        {
            if (c.Flat) { c.w = c.h = 4; continue; }
            int tw = Mathf.Max(c.i.main ? c.i.main.width : 0, c.i.bump ? c.i.bump.width : 0), th = Mathf.Max(c.i.main ? c.i.main.height : 0, c.i.bump ? c.i.bump.height : 0);
            c.w = Mathf.Max(4, Mathf.CeilToInt((c.hi.x - c.lo.x) * tw * scale)); c.h = Mathf.Max(4, Mathf.CeilToInt((c.hi.y - c.lo.y) * th * scale));
        }
        int x = 0, y = 0, row = 0;
        foreach (var c in s.cells.OrderByDescending(c => c.h).ThenByDescending(c => c.w))
        {
            int w = c.w + Pad * 2, h = c.h + Pad * 2; if (w > W) return false;
            if (x + w > W) { x = 0; y += row; row = 0; }
            if (y + h > H) return false; c.x = x + Pad; c.y = y + Pad; x += w; row = Mathf.Max(row, h);
        }
        s.w = W; s.h = H; s.scale = scale; return true;
    }

    static void Fit(Sheet s, int max)
    {
        // the smallest that takes everything at the game's own size, or nearly: a little smaller beats twice the upload for a half-empty sheet
        for (int n = 64; n <= max; n *= 2) foreach (int h in new[] { n / 2, n }) for (float k = 1; k > .84f; k -= .02f) if (Pack(s, n, h, k)) return;
        float lo = .02f, hi = 1; for (int k = 0; k < 14; k++) { float m = (lo + hi) / 2; if (Pack(s, max, max, m)) lo = m; else hi = m; }
        if (!Pack(s, max, max, lo)) throw new Exception("the textures don't fit on one sheet");
    }

    static void Paint(Sheet s, Material bake, string path, int max, Func<Info, Place> era)
    {
        Fit(s, max); var colour = new Texture2D(s.w, s.h, TextureFormat.RGBA32, false); var bumps = new Texture2D(s.w, s.h, TextureFormat.RGBA32, false, true);
        bool any = s.cells.Any(c => c.i.bump && !c.i.see); if (any) bumps.SetPixels32(Enumerable.Repeat(new Color32(128, 128, 255, 255), s.w * s.h).ToArray());
        bool gloss = s.cells.Any(c => c.i.glossTop > 0); var shine = gloss ? new Texture2D(s.w, s.h, TextureFormat.RGBA32, false, true) : null; if (gloss) shine.SetPixels32(new Color32[s.w * s.h]);
        for (int k = 0; k < s.cells.Count; k++)
        {
            var c = s.cells[k]; EditorUtility.DisplayProgressBar("Quest version", "Texture sheet: " + c.i.src.name, (float)k / s.cells.Count); int w = c.w + Pad * 2, h = c.h + Pad * 2;
            float ux = c.Flat ? 0 : (c.hi.x - c.lo.x) / c.w, uy = c.Flat ? 0 : (c.hi.y - c.lo.y) / c.h;      // the border is the texture's own next pixels
            bake.SetVector("_Rect", c.Flat ? new Vector4(.5f, .5f, 0, 0) : new Vector4(c.lo.x - ux * Pad, c.lo.y - uy * Pad, ux * w, uy * h)); bake.SetVector("_Tint", c.i.add ? Vector4.Scale(c.i.tint, Plainly(era(c.i))) : (Vector4)c.i.tint); bake.SetVector("_Spec", c.i.spec);
            bake.SetTexture("_MainTex", c.i.main ? c.i.main : Texture2D.whiteTexture); bake.SetFloat("_Mode", c.i.see ? 3 : 4);
            if (c.i.cap && !c.i.see)
            {
                Set(bake, 8, c.i, Lights.White, 0, 1); Lamps(bake, era(c.i)); bake.SetTexture("_CapTex", c.i.cap); bake.SetTexture("_SpecTex", c.i.gloss ? c.i.gloss : Texture2D.whiteTexture); bake.SetVector("_SpecTint", c.i.glossTint); bake.SetVector("_Spec2Tint", c.i.gloss2Tint); bake.SetFloat("_PowerMax", c.i.powerMax); bake.SetFloat("_Room", Room);
            }
            var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(null, rt, bake); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
            var px = t.GetPixels32(); DestroyImmediate(t); if (c.i.cut && !c.i.see) Fill(px, w, h); if (c.i.furry) Comb(px, w, h, c.i.up);
            if (c.i.add && c.i.gloss) { bake.SetTexture("_MainTex", c.i.gloss); bake.SetVector("_Tint", c.i.glossTint); bake.SetFloat("_Mode", 4); var two = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(null, two, bake); var t2 = Read(two); RenderTexture.ReleaseTemporary(two); Dye(px, t2.GetPixels32()); DestroyImmediate(t2); bake.SetTexture("_MainTex", c.i.main ? c.i.main : Texture2D.whiteTexture); }
            colour.SetPixels32(c.x - Pad, c.y - Pad, w, h, px);
            if (c.i.glossTop > 0 && !c.i.see)
            {
                if (c.i.cap) bake.SetFloat("_Mode", 9); else { bake.SetFloat("_Mode", 6); bake.SetTexture("_SpecTex", c.i.gloss ? c.i.gloss : Texture2D.whiteTexture); bake.SetVector("_Tint", c.i.glossTint); bake.SetFloat("_Gain", c.i.glossTop); }
                rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear); Graphics.Blit(null, rt, bake); t = Read(rt); RenderTexture.ReleaseTemporary(rt); shine.SetPixels32(c.x - Pad, c.y - Pad, w, h, t.GetPixels32()); DestroyImmediate(t);
            }
            if (c.i.bump && !c.i.see)
            {
                bake.SetFloat("_Mode", 5); bake.SetTexture("_BumpMap", c.i.bump); bake.SetFloat("_BumpScale", c.i.bumpScale);
                rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear); Graphics.Blit(null, rt, bake); t = Read(rt); RenderTexture.ReleaseTemporary(rt);
                bumps.SetPixels32(c.x - Pad, c.y - Pad, w, h, t.GetPixels32()); DestroyImmediate(t);
            }
        }
        bake.SetVector("_Rect", new Vector4(0, 0, 1, 1)); bake.SetTexture("_MainTex", null);
        colour.Apply(); s.colour = Keep(colour, path + ".png", Mathf.Max(s.w, s.h), true, false, TextureWrapMode.Clamp);
        if (gloss)
        {
            shine.Apply(); s.shine = Keep(shine, path + " shine.png", Mathf.Max(s.w, s.h) / 2, true, false, TextureWrapMode.Clamp);
            var imp = (TextureImporter)AssetImporter.GetAtPath(path + " shine.png"); imp.sRGBTexture = false; imp.SaveAndReimport(); s.shine = AssetDatabase.LoadAssetAtPath<Texture2D>(path + " shine.png");
        }
        if (any) { bumps.Apply(); s.bumps = Keep(bumps, path + " bumps.png", Mathf.Max(s.w, s.h) / 2, true, true, TextureWrapMode.Clamp); } else DestroyImmediate(bumps);
    }

    // A picture of fur has strands where it's solid, and the gaps between them can be any colour: on PC nobody sees those. Here the strands spread over
    // them. Black fur is kept brighter than it is (its material makes it dark again), or the small texture turns it into green and purple blocks. Only nearly black fur loses colour: a brown coat keeps all of it
    static void Comb(Color32[] p, int w, int h, float up)
    {
        int R = up > 4 ? 3 : 2; var lin = new float[256]; for (int k = 0; k < 256; k++) lin[k] = Mathf.GammaToLinearSpace(k / 255f); var src = (Color32[])p.Clone(); Func<float, byte> to = v => (byte)(Mathf.LinearToGammaSpace(Mathf.Clamp01(v)) * 255 + .5f);
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++)
        {
            float r = 0, g = 0, b = 0, n = 0; for (int v = Mathf.Max(0, y - R); v <= Mathf.Min(h - 1, y + R); v++) for (int u = Mathf.Max(0, x - R); u <= Mathf.Min(w - 1, x + R); u++) { var c = src[v * w + u]; float a = c.a / 255f; a = a * a * a / (1 + (u - x) * (u - x) + (v - y) * (v - y)) + 1e-5f; r += lin[c.r] * a; g += lin[c.g] * a; b += lin[c.b] * a; n += a; }
            r *= up / n; g *= up / n; b *= up / n; if (up > 4) { float l = r * .2126f + g * .7152f + b * .0722f; r = Mathf.Lerp(l, r, .5f); g = Mathf.Lerp(l, g, .5f); b = Mathf.Lerp(l, b, .5f); } p[y * w + x] = new Color32(to(r), to(g), to(b), 255);
        }
    }

    // Satin gets its colour from its shine: a teal lapel is black in the picture and teal in the shine map. The shine is white on Quest, so the colour goes in the picture
    static void Dye(Color32[] p, Color32[] shine)
    {
        for (int k = 0; k < p.Length; k++)
        {
            var c = p[k]; var s = shine[k]; int low = Mathf.Min(s.r, Mathf.Min(s.g, s.b)); if (Mathf.Max(s.r, Mathf.Max(s.g, s.b)) - low < 16) continue;
            Func<byte, byte, byte> mix = (a, b) => (byte)(255 * Mathf.LinearToGammaSpace(Mathf.Clamp01(Mathf.GammaToLinearSpace(a / 255f) + (Mathf.GammaToLinearSpace(b / 255f) - Mathf.GammaToLinearSpace(low / 255f) * .6f) * .6f)) + .5f); p[k] = new Color32(mix(c.r, s.r), mix(c.g, s.g), mix(c.b, s.b), c.a);
        }
    }

    // Quest has no cut-outs. What was cut away gets the colour beside it, so a string of beads is a ribbon of beads and not a black strip
    static void Fill(Color32[] p, int w, int h)
    {
        var q = new Queue<int>(); var done = new bool[p.Length]; for (int i = 0; i < p.Length; i++) if (p[i].a > 127) { done[i] = true; q.Enqueue(i); } if (q.Count == 0) return;
        while (q.Count > 0)
        {
            int i = q.Dequeue(), x = i % w, y = i / w;
            if (x > 0 && !done[i - 1]) { done[i - 1] = true; p[i - 1] = p[i]; q.Enqueue(i - 1); } if (x < w - 1 && !done[i + 1]) { done[i + 1] = true; p[i + 1] = p[i]; q.Enqueue(i + 1); }
            if (y > 0 && !done[i - w]) { done[i - w] = true; p[i - w] = p[i]; q.Enqueue(i - w); } if (y < h - 1 && !done[i + w]) { done[i + w] = true; p[i + w] = p[i]; q.Enqueue(i + w); }
        }
    }

    // ---------------------------------------------------------------- meshes
    class Part { public int[] tri; public Info i; public Vector2[] uv; public Cell cell; public Mix[] mix; public int[] card; public string box = ""; }          // uv: per triangle corner, moved into the first tile
    class Shape { public Renderer r; public Mesh src, made; public List<Part> parts = new List<Part>(); public string[] sorts; public int before, after; }

    struct Mix { public int a, b, c; public Vector3 w; }                  // a corner somewhere on a triangle that was there

    // Quest has no see-through, so a string of beads painted on a strip shows the whole strip. This cuts the strip along the edge of the beads
    const int Snips = 16000; const float Solid = .25f;                  // a low mark, or a thin cord breaks into dashes
    static void Snip(Part p)
    {
        var f = p.i; if (!f.cut || f.see || f.kind != 0 && !f.feather || !f.main) return; float solid = f.feather ? .45f : Solid, start = f.feather ? 4 : 8; int W = f.main.width, H = f.main.height;
        var rt = RenderTexture.GetTemporary(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(f.main, rt); var t = Read(rt); RenderTexture.ReleaseTemporary(rt); var px = t.GetPixels32(); DestroyImmediate(t); if (!px.Any(c => c.a < 128)) return;
        Func<int, int, float> get = (x, y) => px[(y % H + H) % H * W + (x % W + W) % W].a / 255f;
        Func<Vector2, float> see = u => { float x = u.x * W - .5f, y = u.y * H - .5f; int a = Mathf.FloorToInt(x), b = Mathf.FloorToInt(y); x -= a; y -= b; return Mathf.Lerp(Mathf.Lerp(get(a, b), get(a + 1, b), x), Mathf.Lerp(get(a, b + 1), get(a + 1, b + 1), x), y); };
        for (float small = start; ; small *= 1.4f)
        {
            var tri = new List<int>(); var uv = new List<Vector2>(); var mix = new List<Mix>(); var card = new List<int>(); bool any = false;
            for (int k = 0; k < p.tri.Length; k += 3)
            {
                Vector2 u0 = p.uv[k], u1 = p.uv[k + 1], u2 = p.uv[k + 2]; Func<Vector3, Vector2> at = w => u0 * w.x + u1 * w.y + u2 * w.z; int number = k;
                Action<Vector3, Vector3, Vector3> put = (a, b, c) => { foreach (var w in new[] { a, b, c }) { tri.Add(p.tri[number]); uv.Add(at(w)); mix.Add(new Mix { a = p.tri[number], b = p.tri[number + 1], c = p.tri[number + 2], w = w }); card.Add(number); } };
                var todo = new Stack<Vector3[]>(); todo.Push(new[] { Vector3.right, Vector3.up, Vector3.forward });
                while (todo.Count > 0)
                {
                    var q = todo.Pop(); var len = new float[3]; for (int e = 0; e < 3; e++) len[e] = Vector2.Scale(at(q[(e + 1) % 3]) - at(q[e]), new Vector2(W, H)).magnitude; float most = Mathf.Max(len[0], Mathf.Max(len[1], len[2])); int far = Array.IndexOf(len, most), n = Mathf.Clamp(Mathf.CeilToInt(most), 2, 48); float lo = 1, hi = 0;
                    for (int x = 0; x <= n; x++) for (int y = 0; x + y <= n; y++) { float a = see(at((q[0] * (n - x - y) + q[1] * x + q[2] * y) / n)); lo = Mathf.Min(lo, a); hi = Mathf.Max(hi, a); }
                    if (lo >= solid) { put(q[0], q[1], q[2]); continue; } any = true; if (hi < solid) continue;
                    if (most > small) { Vector3 a = q[far], b = q[(far + 1) % 3], c = q[(far + 2) % 3], h = (a + b) / 2; todo.Push(new[] { a, h, c }); todo.Push(new[] { h, b, c }); continue; }
                    var poly = new List<Vector3>(); for (int e = 0; e < 3; e++) { Vector3 a = q[e], b = q[(e + 1) % 3]; float x = see(at(a)), y = see(at(b)); if (x >= solid) poly.Add(a); if (x >= solid != y >= solid) poly.Add(Vector3.Lerp(a, b, (solid - x) / (y - x))); }
                    for (int e = 1; e + 1 < poly.Count; e++) put(poly[0], poly[e], poly[e + 1]);
                }
            }
            if (!any) return; if (tri.Count / 3 - p.tri.Length / 3 > Snips) continue;
            p.tri = tri.ToArray(); p.uv = uv.ToArray(); p.mix = mix.ToArray(); p.card = card.ToArray(); return;
        }
    }

    // for a Quest one made before feathers were cut out. Only the feather in the hat's own mesh changes: materials, menus and what's been added stay
    [MenuItem("TBRB/Fix Quest Feathers")]
    static void FixFeathers()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; var roots = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects(); int n = 0;
        foreach (var go in roots)
        {
            string pf = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(go); if (!pf.StartsWith(TBRBAvatarBuilder.Home + "/Quest/")) continue;
            string name = Regex.Replace(Path.GetFileNameWithoutExtension(pf), @" \(Quest [^)]*\)$", ""); var pc = roots.FirstOrDefault(g => g != go && g.name == name);
            if (!pc) pc = AssetDatabase.FindAssets("t:Prefab", new[] { TBRBAvatarBuilder.Home }).Select(AssetDatabase.GUIDToAssetPath).Where(p => p.Contains("/Versions/") && Path.GetFileNameWithoutExtension(p) == name).Select(p => AssetDatabase.LoadAssetAtPath<GameObject>(p)).FirstOrDefault();
            if (!pc) { Debug.LogWarning("[TBRB] " + go.name + ": can't find the PC one it was made from"); continue; }
            foreach (var r in pc.GetComponentsInChildren<Renderer>(true)) if (r.sharedMaterials.Any(IsFeather)) try { string said = Feather(r, go.transform.Find(Way(r.transform, pc.transform).TrimEnd('/')), pf); Debug.Log("[TBRB] " + go.name + ", " + r.name + ": " + said); n++; } catch (Exception e) { Debug.LogException(e); }
        }
        AssetDatabase.SaveAssets(); if (n == 0) Debug.LogWarning("[TBRB] There's no Quest Beatle with a feather in this scene");
    }

    static string Feather(Renderer pc, Transform to, string prefab)
    {
        var mine = to ? to.GetComponent<Renderer>() : null; var q = mine ? MeshOf(mine) : null; var m = MeshOf(pc); if (!q) return "isn't on the Quest one"; string at = AssetDatabase.GetAssetPath(q);
        if (Path.GetDirectoryName(at).Replace('\\', '/') != Path.GetDirectoryName(prefab).Replace('\\', '/')) return "has a mesh from somewhere else, so it's left alone"; int which = Array.FindIndex(pc.sharedMaterials, IsFeather); var mat = pc.sharedMaterials[which];
        // its corners are still where they were on the PC one. That says where on the game's picture each of them is
        Vector2 sc = mat.GetTextureScale("_MainTex"), of = mat.GetTextureOffset("_MainTex"); var V3 = m.vertices; var uv = m.uv; var all = m.GetTriangles(which).Distinct().ToArray(); var v = q.vertices; var u = q.uv; var has = new bool[v.Length]; var pairs = new List<(Vector2, Vector2)>();
        for (int i = 0; i < v.Length; i++) { var near = all.Where(x => (V3[x] - v[i]).sqrMagnitude < 2.5e-7f).ToArray(); if (near.Length == 0) continue; has[i] = true; var a = uv[near[0]]; if (near.All(x => (uv[x] - a).sqrMagnitude < 1e-8f)) pairs.Add((u[i], Vector2.Scale(a, sc) + of)); }
        if (pairs.Count < 8) return "the feather isn't where it was on the PC one, so it's left alone";
        Func<Func<Vector2, float>, Vector2> line = f => { float mx = pairs.Average(p => f(p.Item1)), my = pairs.Average(p => f(p.Item2)), k = pairs.Sum(p => (f(p.Item1) - mx) * (f(p.Item2) - my)) / pairs.Sum(p => (f(p.Item1) - mx) * (f(p.Item1) - mx)); return new Vector2(k, my - k * mx); };
        Vector2 X = line(p => p.x), Y = line(p => p.y); Func<Vector2, Vector2> back = p => new Vector2(p.x * X.x + X.y, p.y * Y.x + Y.y); float off = pairs.Max(p => (back(p.Item1) - p.Item2).magnitude); if (off > .01f) return "can't tell which part of the picture the feather uses (" + off.ToString("0.000") + " off), so it's left alone";
        var cell = new Cell { i = new Info { main = mat.GetTexture("_MainTex") }, lo = Vector2.zero, hi = Vector2.one, w = 1, h = 1 }; var sheet = new Sheet { w = 1, h = 1 }; var s = new Shape { r = mine, src = q }; bool cut = false; int before = 0, after = 0;
        for (int i = 0; i < q.subMeshCount; i++)
        {
            var t = q.GetTriangles(i); var yes = new List<int>(); var no = new List<int>(); for (int k = 0; k < t.Length; k += 3) { var l = has[t[k]] && has[t[k + 1]] && has[t[k + 2]] ? yes : no; l.Add(t[k]); l.Add(t[k + 1]); l.Add(t[k + 2]); }
            string sort = i.ToString(); if (no.Count > 0) s.parts.Add(new Part { tri = no.ToArray(), uv = no.Select(x => u[x]).ToArray(), i = new Info { sort = sort }, cell = cell }); if (yes.Count == 0) continue;
            var p = new Part { tri = yes.ToArray(), uv = yes.Select(x => back(u[x])).ToArray(), i = new Info { sort = sort, main = cell.i.main, cut = true, feather = true }, cell = cell }; Snip(p); cut |= p.mix != null; before += yes.Count / 3; after += p.tri.Length / 3;
            p.uv = p.mix == null ? p.tri.Select(x => u[x]).ToArray() : p.mix.Select(x => u[x.a] * x.w.x + u[x.b] * x.w.y + u[x.c] * x.w.z).ToArray(); s.parts.Add(p);
        }
        if (!cut) return "the feather is cut out already"; var pack = MeshUtility.GetMeshCompression(q); string called = q.name; var made = Build(s, sheet, sheet); if (made.subMeshCount != q.subMeshCount) return "its materials don't add up, so it's left alone";
        EditorUtility.CopySerialized(made, q); q.name = called; MeshUtility.SetMeshCompression(q, pack); EditorUtility.SetDirty(q); DestroyImmediate(made); return "the feather is cut out along its edge, " + before + " triangles to " + after;
    }

    static Mesh MeshOf(Renderer r) { var s = r as SkinnedMeshRenderer; if (s) return s.sharedMesh; var f = r.GetComponent<MeshFilter>(); return f ? f.sharedMesh : null; }

    // Fur is the same shape many times over, each a bit further out. Quest gets the innermost, which has no holes in it
    static int[] Skin_(Mesh m, int[] t)
    {
        var layer = m.uv2; if (layer.Length != m.vertexCount) return t; float low = t.Min(x => layer[x].x) + .001f; var keep = new List<int>();
        for (int k = 0; k < t.Length; k += 3) if (layer[t[k]].x <= low && layer[t[k + 1]].x <= low && layer[t[k + 2]].x <= low) { keep.Add(t[k]); keep.Add(t[k + 1]); keep.Add(t[k + 2]); }
        return keep.ToArray();
    }

    // Shine on black: the light on him is multiplied with his colours, and black times anything is black. So satin collars, buttons and black shoes
    // become a material of their own, where the shine is added. In pieces, so each takes only its own corner of the texture sheet
    static void Gloss(Part p, List<Part> to, bool worn)
    {
        var f = p.i; if (f.cap == null || f.kind != 0 || f.see || f.furry || f.gloss == null) { to.Add(p); return; } const int S = 256;
        Func<Texture, Color32[]> read = x => { var rt = RenderTexture.GetTemporary(S, S, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(x ? x : Texture2D.whiteTexture, rt); var t = Read(rt); RenderTexture.ReleaseTemporary(rt); var q = t.GetPixels32(); DestroyImmediate(t); return q; };
        var a = read(f.main); var g = read(f.gloss); var hot = new bool[S * S];
        for (int k = 0; k < hot.Length; k++) { float dark = Mathf.Max(.04f, Mathf.Max(a[k].r * f.tint.r, Mathf.Max(a[k].g * f.tint.g, a[k].b * f.tint.b)) / 255f), sp = Lum(Vector3.Scale(new Vector3(g[k].r, g[k].g, g[k].b) / 255f, f.glossTint)); hot[k] = sp > .17f && dark < .25f && (dark + .8f * sp) / dark > 2.25f; }
        Func<Vector2, int> at = u => hot[((Mathf.FloorToInt(u.y * S) % S + S) % S) * S + (Mathf.FloorToInt(u.x * S) % S + S) % S] ? 1 : 0;
        int n = p.tri.Length / 3; var yes = new bool[n]; for (int k = 0; k < n; k++) { Vector2 x = p.uv[k * 3], y = p.uv[k * 3 + 1], z = p.uv[k * 3 + 2], c = (x + y + z) / 3; yes[k] = at(c) * 2 + at((x + c) / 2) + at((y + c) / 2) + at((z + c) / 2) + at((x + y) / 2 * .8f + c * .2f) + at((y + z) / 2 * .8f + c * .2f) + at((z + x) / 2 * .8f + c * .2f) >= 5; }
        // only real pieces: something that shines ends where the picture changes. Where it's one cloth that gets darker in the folds, half of its triangles
        // would be in and half out, and that shows as patches. Satin also shines at least twice as much as the cloth it's sewn on. Things that aren't worn only get pieces that are loose on the picture
        if (yes.Any(x => x))
        {
            var over = Enumerable.Range(0, n).ToArray(); Func<int, int> root = null; root = x => over[x] == x ? x : over[x] = root(over[x]); var sides = new Dictionary<(int, int, int, int), List<int>>(); Func<Vector2, (int, int)> spot = u => (Mathf.RoundToInt(u.x * 2048), Mathf.RoundToInt(u.y * 2048));
            for (int k = 0; k < n; k++) for (int e = 0; e < 3; e++) { var x = spot(p.uv[k * 3 + e]); var y = spot(p.uv[k * 3 + (e + 1) % 3]); if (y.CompareTo(x) < 0) { var z = x; x = y; y = z; } var key = (x.Item1, x.Item2, y.Item1, y.Item2); List<int> l; if (!sides.TryGetValue(key, out l)) sides[key] = l = new List<int>(); l.Add(k); }
            foreach (var l in sides.Values) for (int x = 1; x < l.Count; x++) for (int y = 0; y < x; y++) if (yes[l[x]] && yes[l[y]]) over[root(l[x])] = root(l[y]);
            Func<Vector2, Vector2> what = u => { int x = (Mathf.FloorToInt(u.y * S) % S + S) % S * S + (Mathf.FloorToInt(u.x * S) % S + S) % S; return new Vector2(Lum(Vector3.Scale(new Vector3(g[x].r, g[x].g, g[x].b) / 255f, f.glossTint)), Mathf.Max(.04f, Mathf.Max(a[x].r * f.tint.r, Mathf.Max(a[x].g * f.tint.g, a[x].b * f.tint.b)) / 255f)); };
            var step = new Dictionary<int, Vector2>(); var side = new Dictionary<int, Vector2>(); var many = Enumerable.Range(0, n).Where(k => yes[k]).GroupBy(k => root(k)).ToDictionary(x => x.Key, x => x.Count());
            foreach (var l in sides) foreach (int x in l.Value) if (yes[x]) foreach (int y in l.Value) if (!yes[y])
            {
                Vector2 A = new Vector2(l.Key.Item1, l.Key.Item2) / 2048, B = new Vector2(l.Key.Item3, l.Key.Item4) / 2048, along = B - A, c = (p.uv[x * 3] + p.uv[x * 3 + 1] + p.uv[x * 3 + 2]) / 3; float len = along.magnitude; if (len < 1e-6f) continue; var off = new Vector2(-along.y, along.x) / len; if (Vector2.Dot(c - A, off) < 0) off = -off; off *= 2.2f / S; float d = 0;
                for (int s = 0; s < 5; s++) { var q = A + along * (.15f + .175f * s); Vector2 v = what(q + off), w = what(q - off); d += Mathf.Max(Mathf.Abs(v.x - w.x) / Mathf.Max(v.x + w.x, .05f), Mathf.Abs(v.y - w.y) / Mathf.Max(v.y + w.y, .12f)); }
                Vector2 had; step.TryGetValue(root(x), out had); step[root(x)] = had + new Vector2(len, len * d / 5);
                Vector2 o = (p.uv[y * 3] + p.uv[y * 3 + 1] + p.uv[y * 3 + 2]) / 3; side.TryGetValue(root(x), out had); side[root(x)] = had + new Vector2(what(c).x, what(o).x) * len;
            }
            var real = new bool[n]; for (int k = 0; k < n; k++) if (yes[k]) { Vector2 v; int r = root(k); real[k] = !step.TryGetValue(r, out v) || worn && many[r] >= 4 && v.y / v.x >= .7f && side[r].x >= side[r].y * 1.6f; } yes = real;
        }
        if (!yes.Any(x => x)) { to.Add(p); return; }
        Func<IEnumerable<int>, Info, string, Part> take = (which, i, box) => { var l = which.SelectMany(k => new[] { k * 3, k * 3 + 1, k * 3 + 2 }).ToArray(); return new Part { tri = l.Select(x => p.tri[x]).ToArray(), uv = l.Select(x => p.uv[x]).ToArray(), i = i, box = box }; };
        var rest = Enumerable.Range(0, n).Where(k => !yes[k]).ToArray(); if (rest.Length > 0) to.Add(take(rest, f, ""));
        if (f.shiny == null) { var c = f.Copy(); c.add = true; c.edge = false; c.cap = null; c.sort = f.sort + " shine"; f.shiny = c; }
        // what hangs together on the texture, and then what lies close
        var up = Enumerable.Range(0, n).ToArray(); Func<int, int> top = null; top = x => up[x] == x ? x : up[x] = top(up[x]); var corner = new Dictionary<(int, int), int>();
        for (int k = 0; k < n; k++) if (yes[k]) for (int e = 0; e < 3; e++) { var u = p.uv[k * 3 + e]; var key = (Mathf.RoundToInt(u.x * 2048), Mathf.RoundToInt(u.y * 2048)); int o; if (corner.TryGetValue(key, out o)) up[top(k)] = top(o); else corner[key] = k; }
        var groups = Enumerable.Range(0, n).Where(k => yes[k]).GroupBy(k => top(k)).Select(x => { var l = x.ToList(); var q = l.SelectMany(k => new[] { p.uv[k * 3], p.uv[k * 3 + 1], p.uv[k * 3 + 2] }).ToArray(); return new KeyValuePair<Rect, List<int>>(Rect.MinMaxRect(q.Min(v => v.x), q.Min(v => v.y), q.Max(v => v.x), q.Max(v => v.y)), l); }).ToList();
        for (bool more = true; more;)
        {
            more = false;
            for (int x = 0; x < groups.Count && !more; x++) for (int y = x + 1; y < groups.Count && !more; y++)
            {
                Rect b = groups[x].Key, c = groups[y].Key, both = Rect.MinMaxRect(Mathf.Min(b.xMin, c.xMin), Mathf.Min(b.yMin, c.yMin), Mathf.Max(b.xMax, c.xMax), Mathf.Max(b.yMax, c.yMax));
                if (both.width * both.height > (b.width * b.height + c.width * c.height) * 1.2f + .002f) continue; groups[x] = new KeyValuePair<Rect, List<int>>(both, groups[x].Value.Concat(groups[y].Value).ToList()); groups.RemoveAt(y); more = true;
            }
        }
        foreach (var x in groups) to.Add(take(x.Value, f.shiny, x.Key.ToString("0.000")));
    }

    static void Lower(Shape s, Dictionary<Material, Info> infos, Options o)
    {
        var m = s.src; if (!m.isReadable) throw new Exception(m.name + " can't be read. Tick Read/Write on its model"); var mats = s.r.sharedMaterials; int n = Mathf.Min(m.subMeshCount, mats.Length); var tris = new List<int[]>(); var who = new List<Info>();
        for (int i = 0; i < n; i++) { Info f; if (mats[i] == null || !infos.TryGetValue(mats[i], out f) || f.fur) continue; var t = m.GetTriangles(i); if (f.furry) t = Skin_(m, t); tris.Add(t); who.Add(f); }
        var v = m.vertices; var uv = m.uv; if (uv.Length != v.Length) uv = new Vector2[v.Length]; var nm = m.normals; if (nm.Length != v.Length) nm = new Vector3[v.Length]; var bw = m.boneWeights; s.before = tris.Sum(t => t.Length) / 3;
        bool face = m.blendShapeCount > 20; var keep = face ? new bool[v.Length] : null; int kept = 0;          // the face moves: it keeps all of its triangles
        if (face) for (int i = 0; i < tris.Count; i++) if (who[i].kind != 2) { kept += tris[i].Length / 3; foreach (int x in tris[i]) keep[x] = true; }
        float share = s.r.name.StartsWith("Outfit") ? o.clothes : o.rest; int target = kept + Mathf.RoundToInt((s.before - kept) * share);
        var P = new float[v.Length * 3]; var N = new float[v.Length * 3]; var U = new float[v.Length * 2]; for (int i = 0; i < v.Length; i++) { P[i * 3] = v[i].x; P[i * 3 + 1] = v[i].y; P[i * 3 + 2] = v[i].z; N[i * 3] = nm[i].x; N[i * 3 + 1] = nm[i].y; N[i * 3 + 2] = nm[i].z; U[i * 2] = uv[i].x; U[i * 2 + 1] = uv[i].y; }
        int[] wb = null; float[] ww = null;
        if (bw.Length == v.Length) { wb = new int[v.Length * 4]; ww = new float[v.Length * 4]; for (int i = 0; i < v.Length; i++) { var b = bw[i]; int q = i * 4; wb[q] = b.boneIndex0; wb[q + 1] = b.boneIndex1; wb[q + 2] = b.boneIndex2; wb[q + 3] = b.boneIndex3; ww[q] = b.weight0; ww[q + 1] = b.weight1; ww[q + 2] = b.weight2; ww[q + 3] = b.weight3; } }
        var low = TBRBLowPoly.Run(P, N, U, wb, ww, tris.ToArray(), keep, target);
        for (int i = 0; i < low.Length; i++) { if (low[i].Length == 0) continue; var part = new Part { tri = low[i], i = who[i], uv = Tile(low[i], uv, who[i]) }; s.after += part.tri.Length / 3; if (part.i.line != null) Thin(part); else Snip(part); s.after += part.tri.Length / 3 - low[i].Length / 3; if (part.mix == null) Gloss(part, s.parts, s.r.name.StartsWith("Outfit")); else s.parts.Add(part); }
    }

    // pieces that sit in another tile of a repeating texture move to the first one. It's the same picture there
    static Vector2[] Tile(int[] tri, Vector2[] uv, Info f)
    {
        var up = new Dictionary<int, int>(); Func<int, int> top = null; top = x => { int y; if (!up.TryGetValue(x, out y)) { up[x] = x; return x; } while (y != up[y]) y = up[y]; up[x] = y; return y; };
        for (int i = 0; i < tri.Length; i += 3) { up[top(tri[i + 1])] = top(tri[i]); up[top(tri[i + 2])] = top(tri[i]); }
        Vector2 sc = Vector2.one, of = Vector2.zero; if (f.src.HasProperty("_MainTex")) { sc = f.src.GetTextureScale("_MainTex"); of = f.src.GetTextureOffset("_MainTex"); }
        var lo = new Dictionary<int, Vector2>(); foreach (int x in tri) { int t = top(x); Vector2 a = Vector2.Scale(uv[x], sc) + of, b; lo[t] = lo.TryGetValue(t, out b) ? Vector2.Min(a, b) : a; }
        return tri.Select(x => { var l = lo[top(x)]; return Vector2.Scale(uv[x], sc) + of - new Vector2(Mathf.Floor(l.x + .002f), Mathf.Floor(l.y + .002f)); }).ToArray();
    }

    static BoneWeight Blend(BoneWeight[] all, Mix m)
    {
        var sum = new Dictionary<int, float>(); Action<int, float> add = (b, w) => { if (w <= 0) return; float x; sum.TryGetValue(b, out x); sum[b] = x + w; };
        for (int k = 0; k < 3; k++) { var x = all[k == 0 ? m.a : k == 1 ? m.b : m.c]; float w = m.w[k]; add(x.boneIndex0, x.weight0 * w); add(x.boneIndex1, x.weight1 * w); add(x.boneIndex2, x.weight2 * w); add(x.boneIndex3, x.weight3 * w); }
        var top = sum.OrderByDescending(x => x.Value).Take(4).ToArray(); if (top.Length == 0) return all[m.a]; float t = top.Sum(x => x.Value); var r = new BoneWeight { boneIndex0 = top[0].Key, weight0 = top[0].Value / t };
        if (top.Length > 1) { r.boneIndex1 = top[1].Key; r.weight1 = top[1].Value / t; } if (top.Length > 2) { r.boneIndex2 = top[2].Key; r.weight2 = top[2].Value / t; } if (top.Length > 3) { r.boneIndex3 = top[3].Key; r.weight3 = top[3].Value / t; } return r;
    }

    static Mesh Build(Shape s, Sheet solid, Sheet clear)
    {
        var src = s.src; var old = new List<Mix>(); var push = new List<float>(); var uv = new List<Vector2>(); var at = new Dictionary<(int, int, int), int>(); s.sorts = s.parts.Select(p => p.i.sort).Distinct().ToArray(); var tris = s.sorts.Select(x => new List<int>()).ToArray();
        foreach (var p in s.parts)
        {
            var c = p.cell; var sheet = p.i.see ? clear : solid; var t = tris[Array.IndexOf(s.sorts, p.i.sort)];
            for (int k = 0; k < p.tri.Length; k++)
            {
                var a = c.Flat ? Vector2.one * .5f : new Vector2((p.uv[k].x - c.lo.x) / Mathf.Max(1e-6f, c.hi.x - c.lo.x), (p.uv[k].y - c.lo.y) / Mathf.Max(1e-6f, c.hi.y - c.lo.y)); a = new Vector2((c.x + a.x * c.w) / sheet.w, (c.y + a.y * c.h) / sheet.h);
                var key = (p.mix == null ? p.tri[k] : -1 - p.card[k] - s.parts.IndexOf(p) * 10000000, Mathf.RoundToInt(a.x * 65536), Mathf.RoundToInt(a.y * 65536)); int id; if (!at.TryGetValue(key, out id)) { at[key] = id = old.Count; old.Add(p.mix == null ? new Mix { a = p.tri[k], b = p.tri[k], c = p.tri[k], w = Vector3.right } : p.mix[k]); push.Add(p.i.push); uv.Add(a); } t.Add(id);
            }
        }
        Func<Vector3[], Vector3[]> pick = a => old.Select(i => i.w.x == 1 ? a[i.a] : a[i.a] * i.w.x + a[i.b] * i.w.y + a[i.c] * i.w.z).ToArray(); int nv = src.vertexCount;
        var me = new Mesh { name = src.name, indexFormat = old.Count > 65535 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16 };
        var out_ = pick(src.vertices); if (push.Any(x => x > 0) && src.normals.Length == nv) { var by = pick(src.normals); for (int i = 0; i < out_.Length; i++) out_[i] += by[i].normalized * push[i]; } me.vertices = out_; if (src.normals.Length == nv) me.normals = pick(src.normals).Select(x => x.normalized).ToArray(); var tg = src.tangents; if (tg.Length == nv) me.tangents = old.Select(i => { if (i.w.x == 1) return tg[i.a]; var x = ((Vector3)tg[i.a] * i.w.x + (Vector3)tg[i.b] * i.w.y + (Vector3)tg[i.c] * i.w.z).normalized; return new Vector4(x.x, x.y, x.z, tg[i.a].w); }).ToArray(); me.uv = uv.ToArray();
        var bw = src.boneWeights; if (bw.Length == nv) { me.boneWeights = old.Select(i => i.w.x == 1 ? bw[i.a] : Blend(bw, i)).ToArray(); me.bindposes = src.bindposes; }
        me.subMeshCount = tris.Length; for (int i = 0; i < tris.Length; i++) me.SetTriangles(tris[i], i);
        var dv = new Vector3[nv]; var dn = new Vector3[nv]; var dt = new Vector3[nv];
        for (int b = 0; b < src.blendShapeCount; b++)
            for (int f = 0; f < src.GetBlendShapeFrameCount(b); f++)
            {
                src.GetBlendShapeFrameVertices(b, f, dv, dn, dt); bool flat = dn.All(x => x.sqrMagnitude < 1e-12f);
                me.AddBlendShapeFrame(src.GetBlendShapeName(b), src.GetBlendShapeFrameWeight(b, f), pick(dv), flat ? null : pick(dn), flat ? null : pick(dt));
            }
        if (src.blendShapeCount == 0) Mend(me, src); me.RecalculateBounds(); me.Optimize(); return me;
    }

    // ---------------------------------------------------------------- a smaller download
    // Quest avatars have to stay under 10 MB. This packs what's in his folder tighter, in place: next to nothing on him changes that you'd see
    [MenuItem("TBRB/Shrink the Quest Avatar")]
    static void ShrinkOne()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; Func<GameObject, string> home = g => { string f = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(g); f = f == "" ? "" : Path.GetDirectoryName(f).Replace('\\', '/'); return f.StartsWith(TBRBAvatarBuilder.Home + "/Quest/") ? f : ""; };
        var pick = Selection.activeGameObject ? home(Selection.activeGameObject.transform.root.gameObject) : ""; var all = pick != "" ? new[] { pick } : UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects().Select(home).Where(f => f != "").Distinct().ToArray();
        if (all.Length == 0) { Debug.LogWarning("[TBRB] There's no avatar in this scene that Quest Version made"); return; }
        try { foreach (var f in all) { Tight(f); Debug.Log("[TBRB] " + f + " is packed tighter now: " + Shrink(f)); } } catch (Exception e) { Debug.LogException(e); } finally { EditorUtility.ClearProgressBar(); }
    }

    static string Shrink(string dir)
    {
        int meshes = 0, pictures = 0; var files = Directory.GetFiles(Path.GetFullPath(dir)).Select(f => dir + "/" + Path.GetFileName(f)).ToArray();
        foreach (var f in files.Where(f => f.EndsWith(".asset")))
        {
            var m = AssetDatabase.LoadAssetAtPath<Mesh>(f); if (!m || MeshUtility.GetMeshCompression(m) != ModelImporterMeshCompression.Off) continue; EditorUtility.DisplayProgressBar("Quest version", "Packing " + m.name, .5f); Round(m); MeshUtility.SetMeshCompression(m, ModelImporterMeshCompression.Low); EditorUtility.SetDirty(m); meshes++;
        }
        foreach (var f in files.Where(f => f.EndsWith(".png")))
        {
            bool cap = Regex.IsMatch(f, " matcap(, [^/]*)?\\.png$"), map = f.EndsWith("/Sheet shine.png"); if (!cap && !map) continue; var imp = AssetImporter.GetAtPath(f) as TextureImporter; if (!imp) continue; var a = imp.GetPlatformTextureSettings("Android");
            if (cap ? a.maxTextureSize <= 128 : a.format == TextureImporterFormat.ASTC_8x8) continue; Android(imp, cap ? 128 : a.maxTextureSize, cap ? TextureImporterFormat.ASTC_6x6 : TextureImporterFormat.ASTC_8x8); imp.SaveAndReimport(); pictures++;
        }
        AssetDatabase.SaveAssets(); return meshes + " meshes, " + pictures + " pictures";
    }

    // Lip sync and expressions move a corner by fractions of a hair. Rounded to 1/30 of a millimetre they pack to less than half
    static void Round(Mesh m)
    {
        int n = m.blendShapeCount, nv = m.vertexCount; if (n == 0) return; var all = new List<(string, float, Vector3[], Vector3[])>();
        Func<Vector3, float, Vector3> near = (v, k) => new Vector3(Mathf.Round(v.x * k) / k, Mathf.Round(v.y * k) / k, Mathf.Round(v.z * k) / k);
        for (int b = 0; b < n; b++) for (int f = 0; f < m.GetBlendShapeFrameCount(b); f++)
        {
            var dv = new Vector3[nv]; var dn = new Vector3[nv]; m.GetBlendShapeFrameVertices(b, f, dv, dn, null); for (int i = 0; i < nv; i++) { dv[i] = near(dv[i], 32768); dn[i] = near(dn[i], 64); } all.Add((m.GetBlendShapeName(b), m.GetBlendShapeFrameWeight(b, f), dv, dn));
        }
        m.ClearBlendShapes(); foreach (var x in all) m.AddBlendShapeFrame(x.Item1, x.Item2, x.Item3, x.Item4.Any(v => v != Vector3.zero) ? x.Item4 : null, null);
    }

    // Clothes that shine the same way share a material. The ones that look most alike in a matcap go together, until the next two would show
    const float AlikeEnough = .035f; const int MostCloths = 14;
    static string Alike(Info[] worn, Dictionary<string, Place> own, Material bake, float shine)
    {
        const int S = 32; bake.SetVector("_Rect", new Vector4(0, 0, 1, 1)); var groups = new List<KeyValuePair<List<Info>, float[]>>(); int before = worn.Select(i => i.sort).Distinct().Count();
        foreach (var i in worn.Where(i => !i.furry && !i.edge && !i.Mirror).GroupBy(i => i.sort).Select(g => g.ToList()))
        {
            Cap(bake, i[0], own[i[0].sort], shine); float gain = bake.GetFloat("_Gain"); var rt = RenderTexture.GetTemporary(S, S, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(null, rt, bake); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
            var px = t.GetPixels32(); DestroyImmediate(t); var v = new List<float>(); for (int y = 0; y < S; y++) for (int x = 0; x < S; x++) { float a = (x + .5f) / S * 2 - 1, b = (y + .5f) / S * 2 - 1; if (a * a + b * b > .97f) continue; var c = px[y * S + x]; v.Add(Mathf.LinearToGammaSpace(Mathf.GammaToLinearSpace(Mathf.Max(c.r, Mathf.Max(c.g, c.b)) / 255f) * gain)); }
            groups.Add(new KeyValuePair<List<Info>, float[]>(i, v.ToArray()));
        }
        DestroyImmediate(bake); if (groups.Count < 2) return ""; float worst = 0;
        while (groups.Count > 1)
        {
            float best = float.MaxValue; int A = 0, B = 0;
            for (int a = 0; a < groups.Count; a++) for (int b = a + 1; b < groups.Count; b++)
            {
                if (own[groups[a].Key[0].sort] != own[groups[b].Key[0].sort]) continue; var x = groups[a].Value; var y = groups[b].Value; float d = 0; for (int k = 0; k < x.Length; k++) d += (x[k] - y[k]) * (x[k] - y[k]); d = Mathf.Sqrt(d / x.Length);
                if (d < best) { best = d; A = a; B = b; }
            }
            if (best == float.MaxValue || best > AlikeEnough && groups.Count <= MostCloths) break; worst = Mathf.Max(worst, best);
            float n = groups[A].Key.Count, m = groups[B].Key.Count; var mid = groups[A].Value.Zip(groups[B].Value, (x, y) => (x * n + y * m) / (n + m)).ToArray(); groups[A] = new KeyValuePair<List<Info>, float[]>(groups[A].Key.Concat(groups[B].Key).ToList(), mid); groups.RemoveAt(B);
        }
        int c_ = 0; foreach (var g in groups.Where(g => g.Key.Select(i => i.sort).Distinct().Count() > 1)) { string name = "Cloth " + ++c_; own[name] = own[g.Key[0].sort]; foreach (var i in g.Key) i.sort = name; }
        return "Clothes: " + before + " materials to " + worn.Select(i => i.sort).Distinct().Count() + ", the two least alike that share one differ by " + (worst * 100).ToString("0.0") + "%";
    }

    // the big textures at the same size, packed tighter: 15 MB came down to 11 on a John with every outfit
    static void Tight(string dir)
    {
        foreach (var x in new[] { ("Sheet.png", 0), ("Sheet bumps.png", 1024), ("Sheet shine.png", 1024) })
        {
            var i = AssetImporter.GetAtPath(dir + "/" + x.Item1) as TextureImporter; if (!i) continue; var a = i.GetPlatformTextureSettings("Android"); int size = x.Item2 == 0 ? a.maxTextureSize : Mathf.Min(a.maxTextureSize, x.Item2);
            if (a.format == TextureImporterFormat.ASTC_8x8 && a.maxTextureSize == size) continue; Android(i, size, TextureImporterFormat.ASTC_8x8); i.SaveAndReimport();
        }
    }

    // ---------------------------------------------------------------- the whole thing
    public static GameObject Make(GameObject avatar, Options o, out string report)
    {
        Shader toon = Shader.Find(Toon), see = Shader.Find(See), bakeShader = Shader.Find("Hidden/TBRB/QuestBake");
        if (toon == null || see == null) throw new Exception("This project's VRChat SDK has no " + Toon + ". Update the SDK to 3.8.1 or newer in the Creator Companion.");
        if (bakeShader == null) throw new Exception("TBRBQuestBake.shader isn't in the project");
        if (PlayerSettings.colorSpace != ColorSpace.Linear) throw new Exception("The project has to be in Linear colour space (Project Settings > Player), like every VRChat project");

        // what he's made of
        var rs = avatar.GetComponentsInChildren<Renderer>(true).Where(r => MeshOf(r) != null).ToArray();
        HowSolid(rs); var infos = rs.SelectMany(r => r.sharedMaterials).Where(m => m != null).Distinct().ToDictionary(m => m, Look_); if (infos.Count == 0) throw new Exception("There's nothing to change on " + avatar.name);
        if (o.look == Look.Bright) foreach (var i in infos.Values) if (i.sort == "Cloth" || i.sort == "Shiny things") i.sort = "Clothes";      // no shine baked in, so one material does for both
        bool lamps = o.look == Look.Era || o.look == Look.PC; string light = o.look == Look.PC ? White.name : o.era;
        // whose light: his clothes have their own place's, and the rest of him that of what he has on now
        var own = new Dictionary<string, Place>(); always = light; var wears = rs.Where(r => r.name.StartsWith("Outfit_")).ToArray(); var first = wears.FirstOrDefault(r => r.gameObject.activeSelf) ?? wears.FirstOrDefault(); var era = Where(first ? first.name : "", light); var places = wears.Select(r => Where(r.name, light)).Concat(new[] { era }).Distinct().ToArray();
        Func<Info, Place> at_ = i => { Place e; return own.TryGetValue(i.add ? i.sort.Substring(0, i.sort.Length - 6) : i.sort, out e) ? e : era; }; Lit.Clear(); SortOf.Clear(); dressed = null;
        string log_ = ""; bool full = wears.Length > 8;                                // that many outfits don't fit in 10 MB unless they're packed tighter
        if (o.look == Look.Shine || lamps)
        {
            // every piece of clothing shines its own way, so each is a material. Guitars and the rest share one
            foreach (var r in rs) foreach (var m in r.sharedMaterials) { Info i; if (m && infos.TryGetValue(m, out i) && !i.see && !i.fur && (i.sort == "Cloth" || i.sort == "Shiny things")) { bool worn = r.name.StartsWith("Outfit_"); i.sort = worn ? Clean(m.name) : "Things"; if (worn) { Plain(i); i.edge = i.kind == 0 && i.rimAlways > .5f && Lum(Vector3.Scale(i.rim, i.rim)) > .06f; if (!own.ContainsKey(i.sort)) own[i.sort] = Where(r.name, light); } } }
            if (lamps) log_ = Alike(infos.Values.Where(i => own.ContainsKey(i.sort)).ToArray(), own, new Material(bakeShader), o.shine);
            foreach (var g in infos.Values.Where(i => !i.see && !i.fur && !i.Mirror).GroupBy(i => i.sort)) { float top = Mathf.Max(.02f, g.Max(i => Top(i))); foreach (var i in g) { i.glossTop = top; if (lamps) i.cap = Texture2D.whiteTexture; } }
            if (lamps) foreach (var i in infos.Values) if (i.furry && i.main) { var c = Average(i.main); float v = Mathf.GammaToLinearSpace(Mathf.Max(c.r * i.tint.r, Mathf.Max(c.g * i.tint.g, c.b * i.tint.b))); i.up = Mathf.Clamp(.13f / Mathf.Max(v, .001f), 1, 14); }
        }
        var shapes = new List<Shape>();
        for (int k = 0; k < rs.Length; k++) { EditorUtility.DisplayProgressBar("Quest version", "Fewer triangles: " + rs[k].name, (float)k / rs.Length); var s = new Shape { r = rs[k], src = MeshOf(rs[k]) }; Lower(s, infos, o); shapes.Add(s); }

        var cells = new Dictionary<string, Cell>(); Sheet solid = new Sheet(), clear = new Sheet();
        foreach (var p in shapes.SelectMany(s => s.parts))
        {
            string key = CellKey(p.i) + p.box; Cell c; if (!cells.TryGetValue(key, out c)) { cells[key] = c = new Cell { i = p.i }; (p.i.see ? clear : solid).cells.Add(c); }
            p.cell = c; foreach (var a in p.uv) { c.lo = Vector2.Min(c.lo, a); c.hi = Vector2.Max(c.hi, a); }
        }

        // the one this made of him before is replaced, but it stays if you've changed one of its materials
        string name = avatar.name + " (Quest " + o.look + ")"; Vector3 spot = avatar.transform.position + Vector3.right * (o.look == Look.Bright ? 1.6f : o.look == Look.Matcap ? 3.2f : o.look == Look.Shine ? 4.8f : o.look == Look.Era ? 6.4f : 8); string id = "", stays = ""; var added = new List<KeyValuePair<string, GameObject>>();      // what somebody put on it by hand goes on the new one
        foreach (var g in avatar.scene.IsValid() ? avatar.scene.GetRootGameObjects().Where(g => g.name == name).ToArray() : new GameObject[0])
        {
            string pf = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(g), f = pf == "" ? "" : Path.GetDirectoryName(pf).Replace('\\', '/'); if (!f.StartsWith(TBRBAvatarBuilder.Home + "/Quest/")) continue;
            var t = File.GetLastWriteTimeUtc(Path.GetFullPath(pf)).AddSeconds(30); if (Directory.GetFiles(Path.GetFullPath(f), "*.mat").Any(x => File.GetLastWriteTimeUtc(x) > t)) { stays = f; continue; }
#if VRC_SDK_VRCSDK3
            if (id == "") id = TBRBAvatarBuilder.UploadId(g);
#endif
            foreach (var a in PrefabUtility.GetAddedGameObjects(g).Select(a => a.instanceGameObject).Where(a => a).ToArray()) { string at = AnimationUtility.CalculateTransformPath(a.transform.parent, g.transform); a.transform.SetParent(null, false); added.Add(new KeyValuePair<string, GameObject>(at, a)); }
            spot = g.transform.position; DestroyImmediate(g); AssetDatabase.MoveAssetToTrash(f);
        }

        string dir = AssetDatabase.GenerateUniqueAssetPath(Folder(TBRBAvatarBuilder.Home + "/Quest") + "/" + Clean(avatar.name + " " + o.look)); dir = Folder(dir); var bake = new Material(bakeShader); bake.SetVector("_Rect", new Vector4(0, 0, 1, 1));
        var caps_ = new Dictionary<string, Texture2D>(); var capOf = new Dictionary<string, Info>(); var gains = new Dictionary<string, float>();
        if (lamps) foreach (var g in shapes.SelectMany(s => s.parts).Select(p => p.i).Distinct().Where(i => i.cap).GroupBy(i => i.sort).ToArray())
        {
            var i = g.Count() == 1 ? g.First() : Shared(g.ToArray(), g.Key); Cap(bake, i, at_(i.sort == null ? new Info { sort = g.Key } : i), o.shine); capOf[g.Key] = i; gains[g.Key] = bake.GetFloat("_Gain"); var t = Draw(bake, dir + "/" + g.Key + " matcap.png", 256, 256); caps_[g.Key] = t; foreach (var x in g) x.cap = t;
        }
        bake.SetFloat("_Whole", 0); bake.SetFloat("_Gain", 1);
        if (solid.cells.Count > 0) Paint(solid, bake, dir + "/Sheet", o.sheet, at_); if (clear.cells.Count > 0) Paint(clear, bake, dir + "/See-through", 512, at_); if (full) Tight(dir);

        // a material for each sort of thing
        var mats = new Dictionary<string, Material>(); var ramp = new Texture2D[2]; var falls = new Dictionary<int, Texture2D>(); Texture2D pale = null; int caps = 0;
        foreach (var g in shapes.SelectMany(s => s.parts).Select(p => p.i).Distinct().GroupBy(i => i.sort))
        {
            if (g.Key == "See-through") { var m = new Material(see); m.SetTexture("_MainTex", clear.colour); AssetDatabase.CreateAsset(m, dir + "/See-through.mat"); mats[g.Key] = m; continue; }
            var all = g.ToArray(); var i = Shared(all, g.Key); int fall = Mathf.Min(i.kind, 1); bool mirror = i.Mirror;
            bool cap = o.look == Look.Matcap && !mirror;                                           // eyes and metal have their reflections in either
            if (!cap && ramp[fall] == null) { Set(bake, 2, new Info { kind = fall }, o.lights, 0, 0); ramp[fall] = Draw(bake, dir + "/" + (fall == 0 ? "Clothes" : "Skin and hair") + " ramp.png", 128, 4); }
            var n = new Material(toon); n.SetTexture("_MainTex", solid.colour); n.SetInt("_Culling", all.Any(x => x.two) ? 0 : 2);
            bool bumps = solid.bumps != null; n.SetTexture("_BumpMap", solid.bumps); n.SetFloat("_BumpScale", 1); Key(n, "USE_NORMAL_MAPS", bumps); n.SetFloat("_LimitBrightness", 1); n.SetFloat("_ShadowAlbedo", 0);
            if (cap)
            {
                bool soft = g.Key == "Cloth"; Set(bake, 0, i, o.lights, o.shadow + (soft ? Soft : 0), soft ? o.shine * o.cloth : o.shine); float up = Gain(bake); n.SetTexture("_Matcap", Draw(bake, dir + "/" + g.Key + " matcap.png", 256, 256)); caps++;
                n.SetInt("_MatcapType", 1); n.SetFloat("_MatcapStrength", 1); Key(n, "USE_MATCAP", true); n.SetFloat("_MinBrightness", .02f); n.SetTexture("_Ramp", null);      // no ramp = flat: the light is already in the matcap
                n.SetColor("_Color", new Color(up, up, up, 1));                                    // above white on purpose: the matcap is stored that much darker
            }
            else
            {
                bool eyes = g.Key == "Eyes"; n.SetTexture("_Ramp", eyes ? null : ramp[fall]); n.SetFloat("_ShadowBoost", mirror ? .3f : .55f); n.SetFloat("_MinBrightness", eyes ? .1f : .05f); Key(n, "USE_MATCAP", mirror);      // no shading on eyes: it makes the whites grey
                if (o.look == Look.Shine && !mirror)
                {
                    SceneLight(bake, avatar); n.SetTexture("_Ramp", falls.ContainsKey(fall) ? falls[fall] : falls[fall] = Fall(bake, fall, dir + "/" + (fall == 0 ? "Clothes" : "Skin and hair") + " falloff.png")); n.SetFloat("_ShadowBoost", 0); n.SetColor("_Color", new Color(1.07f, 1.07f, 1.07f, 1));      // measured: a touch darker than the PC one without it
                    // the shine alone, as strong as the brightest spot of its map. The map then takes away what the other spots don't have
                    if (all.Length == 1) i = all[0]; float l = Mathf.Max(Lum(i.spec), .001f), top = all[0].glossTop; var was = i.spec; i.spec = i.spec / l * top; i.spec2 = i.spec2 / l * top; Set(bake, 7, i, Lights.White, 0, o.shine); SceneLight(bake, avatar); i.spec = was;
                    n.SetTexture("_Matcap", Draw(bake, dir + "/" + g.Key + " shine.png", 256, 256)); caps++; n.SetInt("_MatcapType", 0); n.SetFloat("_MatcapStrength", 1); n.SetTexture("_MatcapMask", solid.shine); n.SetFloat("_MatcapMaskChannel", 0); Key(n, "USE_MATCAP", true);
                }
                if (lamps && !mirror)
                {
                    // nearly white from dark to lit: the light is in the matcap, so it doesn't matter where the sun is
                    if (!pale) { var t = new Texture2D(256, 4, TextureFormat.RGBA32, false); for (int x = 0; x < 256; x++) for (int y = 0; y < 4; y++) { float v = Mathf.Lerp(.906f, 1, x / 255f); t.SetPixel(x, y, new Color(v, v, v)); } t.Apply(); pale = Keep(t, dir + "/Soft ramp.png", 256, false, false, TextureWrapMode.Clamp); }
                    if (all[0].add)
                    {
                        i = all[0]; float l = Mathf.Max(Lum(i.spec), .001f); var was = i.spec; i.spec = i.spec / l * i.glossTop; Set(bake, 7, i, Lights.White, 0, o.shine); i.spec = was; Lamps(bake, at_(i)); bake.SetVector("_Albedo", Vector4.one * .08f);
                        n.SetTexture("_Ramp", pale); n.SetFloat("_ShadowBoost", 0); n.SetFloat("_MinBrightness", .02f); n.SetTexture("_Matcap", Draw(bake, dir + "/" + g.Key + " matcap.png", 256, 256)); n.SetInt("_MatcapType", 0); n.SetFloat("_MatcapStrength", 1); n.SetTexture("_MatcapMask", solid.shine); n.SetFloat("_MatcapMaskChannel", 0); Key(n, "USE_MATCAP", true); caps++;
                        AssetDatabase.CreateAsset(n, dir + "/" + g.Key + ".mat"); mats[g.Key] = n; continue;
                    }
                    { float v = Mathf.LinearToGammaSpace(Room / (all.Length == 1 ? all[0].up : 1)); n.SetColor("_Color", new Color(v, v, v)); } n.SetTexture("_Ramp", pale); n.SetFloat("_ShadowBoost", 0); n.SetFloat("_MinBrightness", .02f); n.SetTexture("_Matcap", caps_[g.Key]); n.SetInt("_MatcapType", 1); n.SetFloat("_MatcapStrength", 1); n.SetTexture("_MatcapMask", solid.shine); n.SetFloat("_MatcapMaskChannel", 0); Key(n, "USE_MATCAP", true); caps++;
                    if (all.Length == 1 && all[0].edge) Edge(n, all[0], at_(all[0]));
                }
                if (mirror) { Set(bake, 1, i, Lights.White, 0, o.shine); n.SetTexture("_Matcap", Draw(bake, dir + "/" + g.Key + " reflection.png", 256, 256)); caps++; n.SetInt("_MatcapType", 0); n.SetFloat("_MatcapStrength", 1); }
            }
            AssetDatabase.CreateAsset(n, dir + "/" + g.Key + ".mat"); mats[g.Key] = n;
            if (lamps && capOf.ContainsKey(g.Key) && !own.ContainsKey(g.Key) && places.Length > 1) foreach (var e in places)
            {
                var v = n; if (e != era)
                {
                    v = new Material(n); Cap(bake, capOf[g.Key], e, o.shine); float up = Mathf.LinearToGammaSpace(Room * bake.GetFloat("_Gain") / gains[g.Key]); v.SetColor("_Color", new Color(up, up, up)); v.SetTexture("_Matcap", Draw(bake, dir + "/" + g.Key + " matcap, " + e.name + ".png", 256, 256)); caps++; bake.SetFloat("_Whole", 0); bake.SetFloat("_Gain", 1);
                    AssetDatabase.CreateAsset(v, dir + "/" + g.Key + ", " + e.name + ".mat");
                }
                SortOf[v] = g.Key; Lit[g.Key + "|" + e.name] = v;
            }
        }

        var go = Instantiate(avatar); go.name = GameObjectUtility.GetUniqueNameForSibling(null, name); go.transform.position = spot; go.SetActive(true);
        var mine = go.GetComponentsInChildren<Renderer>(true).Where(r => MeshOf(r) != null).ToArray(); long bytes = 0;
        for (int k = 0; k < shapes.Count; k++)
        {
            var s = shapes[k]; var r = mine[k]; EditorUtility.DisplayProgressBar("Quest version", "Building " + r.name, (float)k / shapes.Count);
            if (s.parts.Count == 0) { DestroyImmediate(r.gameObject); continue; }                   // all fur: nothing left of it on Quest
            s.made = Build(s, solid, clear); AssetDatabase.CreateAsset(s.made, AssetDatabase.GenerateUniqueAssetPath(dir + "/" + Clean(r.name) + ".asset")); bytes += UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(s.made);
            var smr = r as SkinnedMeshRenderer; if (smr) { var w = Enumerable.Range(0, s.src.blendShapeCount).Select(b => smr.GetBlendShapeWeight(b)).ToArray(); smr.sharedMesh = s.made; for (int b = 0; b < w.Length; b++) smr.SetBlendShapeWeight(b, w[b]); } else r.GetComponent<MeshFilter>().sharedMesh = s.made;
            r.sharedMaterials = s.sorts.Select(x => mats[x]).ToArray();
        }
        string tufts = TBRBTufts.On(go);

#if VRC_SDK_VRCSDK3
        if (id != "" && TBRBAvatarBuilder.UploadId(go) == "") TBRBAvatarBuilder.ShareId(id, go);
#endif
        var log = new StringBuilder();
        log.AppendLine(go.name + " is in the scene, next to the PC one.\n");
        log.AppendLine("Triangles: " + shapes.Sum(s => s.before).ToString("N0") + " to " + shapes.Sum(s => s.after).ToString("N0") + " with everything on him counted");
        log.AppendLine("Textures: " + infos.Values.SelectMany(i => new[] { i.main, i.bump }).Where(t => t).Distinct().Count() + " to " + ((solid.colour ? 1 : 0) + (solid.bumps ? 1 : 0) + (clear.colour ? 1 : 0)) + ", plus " + caps + " little matcaps. The sheet is " + solid.w + " x " + solid.h + (solid.scale < 1 ? ", at " + Mathf.RoundToInt(solid.scale * 100) + "% of the game's size" : ", at the game's full size"));
        log.AppendLine("Materials: " + infos.Count + " to " + mats.Count); if (log_ != "") log.AppendLine(log_);
        double tex = (solid.w * (double)solid.h + (solid.bumps ? solid.w * (double)solid.h / 4 : 0) + clear.w * (double)clear.h) * 16 / 36 * 4 / 3; log.AppendLine("Before animations and compression: about " + (tex / 1048576).ToString("0.0") + " MB of textures and " + (bytes / 1048576.0).ToString("0.0") + " MB of meshes. Quest's limit is 10 MB to download and 40 MB unpacked: the SDK window shows the real numbers when you build");
#if VRC_SDK_VRCSDK3
        log.Append(TBRBAvatarBuilder.QuestLimits(go)); log.Append(TBRBAvatarBuilder.QuestMenu(go, dir)); log.Append(TBRBAvatarBuilder.QuestLoops(go, dir));
        if (Lit.Count > 0) { int n = Switches(go, dir); log.AppendLine("\nHis face, hands, hair and things change light with " + n + " outfits"); }
        dressed = go;
#endif
        Note(log, infos.Values, i => i.cut && i.main && Average(i.main).a < .995f, "Quest has no see-through edges, so these are cut out of the mesh instead. Look at beads and lace");
        if (stays != "") log.AppendLine("\nThe one from before is still there, because you changed its materials: " + stays);
        Note(log, infos.Values, i => i.furry, "Fur can't work on Quest, so these are one solid layer, as thick as the fur"); if (tufts != "") log.AppendLine("\nMesh fur: " + tufts);
        // Unity's own sun is yellow, and most worlds' light isn't: the pictures of this one are taken in white light
        var suns = lamps ? FindObjectsOfType<Light>().Where(x => x.type == LightType.Directional).ToDictionary(x => x, x => x.color) : new Dictionary<Light, Color>(); foreach (var x in suns.Keys) x.color = Color.white;
        try {
        if (o.look == Look.PC) { Rows(dir + "/Compared.png", InWhite(avatar, false), Outfits(go, false)); Rows(dir + "/Compared, face.png", InWhite(avatar, true), Outfits(go, false, null, null, true)); }
        else if (o.look == Look.Shine || lamps)
        {
            var lit = new Material(Shader.Find("Hidden/TBRB/QuestBake")); bool turn = SceneLight(lit, avatar); DestroyImmediate(lit); var old = avatar.scene.IsValid() ? avatar.scene.GetRootGameObjects().FirstOrDefault(g => g.name == avatar.name + (lamps ? " (Quest Shine)" : " (Quest Matcap)")) : null;
            Rows(dir + "/Compared.png", Outfits(avatar, turn), old ? Outfits(old, turn) : Outfits(go, !turn), Outfits(go, turn)); Rows(dir + "/Compared, face.png", Outfits(avatar, turn, null, null, true), old ? Outfits(old, turn, null, null, true) : Outfits(go, !turn, null, null, true), Outfits(go, turn, null, null, true));
        }
        if (o.look == Look.Era) { EditorUtility.DisplayProgressBar("Quest version", "Every era's light", .9f); Sheet_(go, bake, capOf, gains, o.shine, dir + "/Eras"); log.AppendLine("\nLight: " + string.Join(", ", wears.Select(r => r.name.Replace("Outfit_", "") + " = " + Where(r.name, light).name)) + ". Eras.png has him in all of them, from the top: " + string.Join(", ", EraNames)); }
        DestroyImmediate(bake);
        Picture(avatar, go, dir + "/PC and " + o.look + ".png"); Guitars(avatar, go, dir + "/Guitars.png");
        } finally { foreach (var x in suns) x.Key.color = x.Value; }
        log.AppendLine("\nEverything is in " + dir + ", with a picture of the PC one beside it");
        Shrink(dir); PrefabUtility.SaveAsPrefabAssetAndConnect(go, dir + "/" + Clean(go.name) + ".prefab", InteractionMode.AutomatedAction);
        foreach (var x in added) { var to = x.Key == "" ? go.transform : go.transform.Find(x.Key); if (!to) to = go.transform; if (to.Find(x.Value.name)) DestroyImmediate(x.Value); else { x.Value.transform.SetParent(to, false); log.AppendLine("Kept what you added: " + x.Value.name); } }
        Undo.RegisterCreatedObjectUndo(go, "Quest version"); Selection.activeGameObject = go; report = log.ToString(); Debug.Log("[TBRB] " + report); return go;
    }

    // ---------------------------------------------------------------- cloth on a Matcap one made before cloth had a matcap of its own
    // Changes that one in place: whatever you set on its materials stays, and so does its brightness
    [MenuItem("TBRB/Less Shine on Cloth (Matcap)")]
    static void Matte()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; const string tail = " (Quest Matcap)";
        var roots = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects(); int n = 0;
        foreach (var go in roots.Where(g => g.name.EndsWith(tail)))
        {
            var pc = roots.FirstOrDefault(g => g.name == go.name.Substring(0, go.name.Length - tail.Length)); if (!pc) { Debug.LogWarning("[TBRB] " + go.name + ": the PC one it was made from isn't in this scene"); continue; }
            try { Matte(pc, go, new Options()); n++; } catch (Exception e) { Debug.LogException(e); }
        }
        if (n == 0) Debug.LogWarning("[TBRB] There's no Matcap version in this scene to change");
    }

    static string Way(Transform t, Transform root) { string p = ""; for (; t && t != root; t = t.parent) p = t.name + "/" + p; return p; }
    static float Level(Material m) { return Mathf.Lerp(1, Mathf.GammaToLinearSpace(Usual(m.GetTexture("_Matcap"))), m.GetFloat("_MatcapStrength")) * Mathf.GammaToLinearSpace(m.GetColor("_Color").g); }      // how bright a usual spot is
    static float Usual(Texture t)
    {
        var rt = RenderTexture.GetTemporary(64, 64, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(t, rt); var small = Read(rt); RenderTexture.ReleaseTemporary(rt); var p = small.GetPixels32(); DestroyImmediate(small);
        var l = new List<float>(); for (int i = 0; i < p.Length; i++) { float x = i % 64 / 31.5f - 1, y = i / 64 / 31.5f - 1; if (x * x + y * y < 1) l.Add(Lum(new Vector3(p[i].r, p[i].g, p[i].b)) / 255); } l.Sort(); return l[l.Count / 2];
    }

    static void Matte(GameObject pc, GameObject go, Options o)
    {
        var mine = go.GetComponentsInChildren<Renderer>(true).Where(x => MeshOf(x) != null).ToArray(); var shiny = mine.SelectMany(x => x.sharedMaterials).FirstOrDefault(m => m && m.name == "Clothes" && AssetDatabase.GetAssetPath(m).StartsWith(TBRBAvatarBuilder.Home + "/Quest/"));
        if (!shiny) throw new Exception(go.name + " has no Clothes material of its own: its cloth is already apart");
        string dir = Path.GetDirectoryName(AssetDatabase.GetAssetPath(shiny)).Replace('\\', '/'); var log = new StringBuilder();
        var theirs = pc.GetComponentsInChildren<Renderer>(true).Where(x => MeshOf(x) != null).GroupBy(x => Way(x.transform, pc.transform)).ToDictionary(g => g.Key, g => g.First());
        var infos = theirs.Values.SelectMany(x => x.sharedMaterials).Where(m => m).Distinct().ToDictionary(m => m, Look_);
        var cloths = infos.Values.Where(i => i.sort == "Cloth").ToArray(); if (cloths.Length == 0) throw new Exception("There's no cloth on him");

        // the cloth's own matcap, as bright as the clothes are now
        var bake = new Material(Shader.Find("Hidden/TBRB/QuestBake")); bake.SetVector("_Rect", new Vector4(0, 0, 1, 1)); Set(bake, 0, Shared(cloths, "Cloth"), o.lights, o.shadow + Soft, o.shine * o.cloth); Gain(bake);
        var cloth = new Material(shiny) { name = "Cloth" }; cloth.SetTexture("_Matcap", Draw(bake, dir + "/Cloth matcap.png", 256, 256)); DestroyImmediate(bake); cloth.SetColor("_Color", Color.white);
        float up = Mathf.LinearToGammaSpace(Level(shiny) / Level(cloth)); cloth.SetColor("_Color", new Color(up, up, up, 1)); var had = AssetDatabase.LoadAssetAtPath<Material>(dir + "/Cloth.mat");
        if (had) { had.CopyPropertiesFromMaterial(cloth); EditorUtility.SetDirty(had); DestroyImmediate(cloth); cloth = had; } else AssetDatabase.CreateAsset(cloth, dir + "/Cloth.mat");      // done before: the same one again

        // which triangles are cloth: the light meshes only use corners the PC ones have, so look those up
        var now = new Dictionary<string, Material[]>();
        foreach (var x in mine)
        {
            var mats = x.sharedMaterials; int at = Array.IndexOf(mats, shiny), ct = Array.IndexOf(mats, cloth); Renderer their; string way = Way(x.transform, go.transform); if (at < 0 && ct < 0 || !theirs.TryGetValue(way, out their)) continue;
            var src = MeshOf(their); var v = src.vertices; var soft = new HashSet<Vector3>(); var hard = new HashSet<Vector3>(); var tm = their.sharedMaterials;
            for (int i = 0; i < Mathf.Min(src.subMeshCount, tm.Length); i++) { Info f; if (!tm[i] || !infos.TryGetValue(tm[i], out f)) continue; if (f.sort == "Cloth") soft.UnionWith(src.GetTriangles(i).Select(k => v[k])); else if (f.sort == "Shiny things") hard.UnionWith(src.GetTriangles(i).Select(k => v[k])); }
            if (soft.Count == 0 && ct < 0) continue; var me = MeshOf(x); var p = me.vertices; var t = (at < 0 ? new int[0] : me.GetTriangles(at)).Concat(ct < 0 ? new int[0] : me.GetTriangles(ct)).ToArray(); var a = new List<int>(); var b = new List<int>();
            for (int i = 0; i < t.Length; i += 3) { bool s = soft.Contains(p[t[i]]) && soft.Contains(p[t[i + 1]]) && soft.Contains(p[t[i + 2]]); var to = s ? a : b; to.Add(t[i]); to.Add(t[i + 1]); to.Add(t[i + 2]); }
            log.AppendLine(x.name + ": cloth " + a.Count / 3 + ", shiny " + b.Count / 3); 
            Action<int, Material, List<int>> put = (slot, m, list) => { if (slot < 0) { if (list.Count == 0) return; slot = me.subMeshCount++; mats = mats.Concat(new[] { m }).ToArray(); } me.SetTriangles(list, slot); };
            if (at < 0 != ct < 0 && (a.Count == 0 || b.Count == 0)) mats[Mathf.Max(at, ct)] = a.Count == 0 ? shiny : cloth; else { put(at, shiny, b); put(ct, cloth, a); EditorUtility.SetDirty(me); }
            now[way] = mats;
        }
        Wear(go, PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(go), now, "Less shine");
        string pic = dir + "/PC, before, less shine.png"; Rows(pic, Outfits(pc, true), Outfits(go, false, cloth, shiny), Outfits(go, false));
        Debug.Log("[TBRB] " + go.name + ": cloth has a matcap of its own now, with less shine. " + pic + "\n" + string.Join(", ", infos.Values.Where(i => i.sort == "Shiny things").Select(i => i.src.name)) + " keep theirs\n" + log);
    }

    // ---------------------------------------------------------------- the PC one's look, as he stands in this scene
    // The scene's sun and sky, worked out the way TBRB/Character does, go into the matcaps, and every piece of clothing gets one of its own
    // with its own shine. If the sun is behind him he's turned round first: that's how he's meant to look. New materials: yours stay in the folder
    [MenuItem("TBRB/PC Look (Matcap)")]
    static void PcLook()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; const string tail = " (Quest Matcap)";
        var roots = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects(); int n = 0;
        foreach (var go in roots.Where(g => g.name.EndsWith(tail)))
        {
            var pc = roots.FirstOrDefault(g => g.name == go.name.Substring(0, go.name.Length - tail.Length)); if (!pc) { Debug.LogWarning("[TBRB] " + go.name + ": the PC one it was made from isn't in this scene"); continue; }
            n++; try { PcLook(pc, go); } catch (Exception e) { Debug.LogException(e); } finally { EditorUtility.ClearProgressBar(); }
        }
        if (n == 0) Debug.LogWarning("[TBRB] There's no Matcap version in this scene to change");
    }

    static Vector3 Game(Color linear) { return new Vector3(Mathf.LinearToGammaSpace(Mathf.Max(linear.r, 0)), Mathf.LinearToGammaSpace(Mathf.Max(linear.g, 0)), Mathf.LinearToGammaSpace(Mathf.Max(linear.b, 0))); }
    static Vector3 Limit(Vector3 c) { return c * Mathf.Min(1, 1.5f / Mathf.Max(c.x, c.y, c.z, .0001f)); }

    // TBRB/Character's two lights and its shadow colour, seen from in front of him. True: he has to be turned round for it
    static bool SceneLight(Material bake, GameObject pc)
    {
        var sun = RenderSettings.sun ? RenderSettings.sun : FindObjectsOfType<Light>().FirstOrDefault(l => l.type == LightType.Directional && l.enabled);
        var f = pc.transform.forward; var to = sun ? -sun.transform.forward : f; bool turn = Vector3.Dot(to, f) < 0; if (turn) f = -f; var right = Vector3.Cross(Vector3.up, -f);
        Func<Vector3, Vector4> seen = d => new Vector4(-Vector3.Dot(d, right), d.y, Vector3.Dot(d, f), 0);      // the bake has x to the left
        var sh = RenderSettings.ambientProbe; var p = new Vector3(); for (int c = 0; c < 3; c++) p += new Vector3(sh[c, 3], sh[c, 1], sh[c, 2]); p = p.sqrMagnitude > 1e-6f ? p.normalized : Vector3.up;
        var two = new Color[2]; sh.Evaluate(new[] { p, -p }, two); var hi = Limit(Game(two[0])); var lo = Vector3.Min(hi, Limit(Game(two[1]))); var s = sun ? Limit(Game(sun.color.linear * sun.intensity)) : new Vector3();
        bake.SetVector("_KeyDir", seen(to)); bake.SetVector("_KeyCol", s); bake.SetVector("_FillDir", seen(p)); bake.SetVector("_FillCol", hi - lo); bake.SetVector("_AmbCol", Vector3.Max(lo, Vector3.one * .05f)); bake.SetFloat("_Ambient", 0);
        Debug.Log("[TBRB] Light: sun " + s.ToString("0.00") + " from " + seen(to).ToString("0.00") + ", sky " + (hi - lo).ToString("0.00") + " from " + seen(p).ToString("0.00") + ", shadows " + lo.ToString("0.00") + (turn ? ", turned round" : "")); return turn;
    }

    // From dark to lit, as on PC. The game adds its light to the shadow as display colours and Quest adds real light, so the middle is lifted by that difference
    static Texture2D Fall(Material bake, int kind, string path)
    {
        var amb = bake.GetVector("_AmbCol"); var sun = bake.GetVector("_KeyCol"); float a = Lum(amb), l = Mathf.Max(Lum(sun), .1f); var t = new Texture2D(128, 4, TextureFormat.RGBA32, false);
        Func<float, float> f = d => { float lo = Mathf.GammaToLinearSpace(a), hi = Mathf.GammaToLinearSpace(Mathf.Min(1, a + l)); return Mathf.LinearToGammaSpace((Mathf.GammaToLinearSpace(Mathf.Min(1, a + l * Mathf.Clamp01(d))) - lo) / Mathf.Max(hi - lo, .01f)); };
        for (int x = 0; x < 128; x++) { float d = x / 63.5f - 1; var c = kind == 0 ? new Color(f(d), f(d), f(d)) : new Color(f(d * .55f + .45f), f(d * .6f + .4f), f(d * .65f + .35f)); for (int y = 0; y < 4; y++) t.SetPixel(x, y, c); }
        t.Apply(); return Keep(t, path, 128, false, false, TextureWrapMode.Clamp);
    }

    static float Top(Info i)                                // the brightest shine on it, bar a few specks
    {
        if (i.gloss == null) return Lum(i.glossTint);
        var rt = RenderTexture.GetTemporary(128, 128, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(i.gloss, rt); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
        var a = t.GetPixels32().Select(c => Lum(Vector3.Scale(new Vector3(c.r, c.g, c.b) / 255f, i.glossTint))).ToArray(); DestroyImmediate(t); Array.Sort(a); return a[a.Length * 98 / 100];
    }

    // is nearly all of it one colour? Then that's its colour, not the average with the empty corners of its texture
    static void Plain(Info i)
    {
        if (i.main == null) { i.plain = true; return; }
        var rt = RenderTexture.GetTemporary(64, 64, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(i.main, rt); var t = Read(rt); RenderTexture.ReleaseTemporary(rt); var p = t.GetPixels32(); DestroyImmediate(t);
        Func<Func<Color32, byte>, float> mid = c => { var a = p.Select(c).ToArray(); Array.Sort(a); return a[a.Length / 2] / 255f; }; var m = new Vector3(mid(c => c.r), mid(c => c.g), mid(c => c.b));
        i.plain = p.Count(c => Mathf.Max(Mathf.Abs(c.r / 255f - m.x), Mathf.Max(Mathf.Abs(c.g / 255f - m.y), Mathf.Abs(c.b / 255f - m.z))) < .15f) > p.Length * .6f; if (i.plain) i.albedo = Vector3.Scale(m, V(i.tint));
    }

    // Fewer triangles bend differently, but their corners still have the PC one's normals, which gives dark patches. So those turn along with the
    // surface. And the tilted corners of a thin rounded edge, now stretched over a wide piece of cloth, lie down flat on it
    static int Mend(Mesh me, Mesh src)
    {
        var p = me.vertices; var nm = me.normals; var tg = me.tangents; var sp = src.vertices; var sn = src.normals; var st = src.tangents; if (nm.Length != p.Length || sn.Length != sp.Length) return 0; bool tan = tg.Length == p.Length && st.Length == sp.Length;
        // start from the PC one's own, so it comes out the same however often it's done
        var at = new Dictionary<Vector3, List<int>>(); for (int i = 0; i < sp.Length; i++) { List<int> l; if (!at.TryGetValue(sp[i], out l)) at[sp[i]] = l = new List<int>(); l.Add(i); }
        for (int i = 0; i < p.Length; i++)
        {
            List<int> l; if (!at.TryGetValue(p[i], out l)) continue; int best = -1; float most = -9;
            foreach (int k in l) { float q = Vector3.Dot(sn[k], nm[i]) + (tan ? .5f * Vector3.Dot(st[k], (Vector3)tg[i]) + (st[k].w == tg[i].w ? .5f : 0) : 0); if (q > most) { most = q; best = k; } }
            nm[i] = sn[best]; if (tan) tg[i] = st[best];
        }
        Func<Mesh, Vector3[], Vector3[], Dictionary<(Vector3, Vector3), Vector3>> lie = (m, v, n) =>
        {
            var all = new Dictionary<(Vector3, Vector3), Vector3>();
            for (int s = 0; s < m.subMeshCount; s++) { var t = m.GetTriangles(s); for (int i = 0; i < t.Length; i += 3) { var f = Vector3.Cross(v[t[i + 1]] - v[t[i]], v[t[i + 2]] - v[t[i]]) * 1e4f; for (int k = 0; k < 3; k++) { var key = (v[t[i + k]], n[t[i + k]]); Vector3 a; all.TryGetValue(key, out a); all[key] = a + f; } } }
            return all;
        };
        var was = lie(src, sp, sn); var now = lie(me, p, nm); int turned = 0;
        for (int i = 0; i < p.Length; i++)
        {
            Vector3 a, b; var key = (p[i], nm[i]); if (!was.TryGetValue(key, out a) || !now.TryGetValue(key, out b) || a.sqrMagnitude < 1e-12f || b.sqrMagnitude < 1e-12f) continue;
            var n = nm[i]; if (Vector3.Angle(a, b) > 12) n = Quaternion.FromToRotation(a, b) * n; float grew = b.magnitude / a.magnitude; if (Vector3.Angle(n, b) > 20) n = Vector3.Slerp(n, b.normalized, Mathf.Clamp01((grew - 1.3f) / .7f));
            if (Vector3.Angle(n, nm[i]) < 1) continue; if (tan) { var t = Quaternion.FromToRotation(nm[i], n) * (Vector3)tg[i]; tg[i] = new Vector4(t.x, t.y, t.z, tg[i].w); } nm[i] = n.normalized; turned++;
        }
        me.normals = nm; if (tan) me.tangents = tg; EditorUtility.SetDirty(me); return turned;
    }

    // how much brighter than its texture the brightest spot is, as the material's colour. Sets the bake up to be stored that much darker
    static float Strongest(Material bake)
    {
        bake.SetFloat("_Whole", 1); bake.SetFloat("_Gain", 64); var rt = RenderTexture.GetTemporary(128, 128, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(null, rt, bake); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
        float top = 0; foreach (var c in t.GetPixels32()) top = Mathf.Max(top, Mathf.Max(c.r, Mathf.Max(c.g, c.b)) / 255f); DestroyImmediate(t);
        top = Mathf.Clamp(Mathf.GammaToLinearSpace(top) * 64 * 1.03f, 1, 64); bake.SetFloat("_Gain", top); return Mathf.LinearToGammaSpace(top);
    }

    static Material Capture(Material bake, GameObject pc, Info i, Material like, string dir, string name)
    {
        Set(bake, 0, i, Lights.White, 0, 1); SceneLight(bake, pc); float up = Strongest(bake); string at = dir + "/PC look " + Clean(name);
        var m = AssetDatabase.LoadAssetAtPath<Material>(at + ".mat"); bool made = m; if (!made) m = new Material(like); m.name = "PC look " + Clean(name);
        m.SetTexture("_Matcap", Draw(bake, at + ".png", 256, 256)); m.SetFloat("_MatcapStrength", 1); m.SetColor("_Color", new Color(up, up, up, 1)); if (made) EditorUtility.SetDirty(m); else AssetDatabase.CreateAsset(m, at + ".mat"); return m;
    }

    // Eyes without shading, as bright as the PC one's when he looks at you. Lenses that hardly darken what's behind them
    static Material Clear(Material old, string dir, bool eyes)
    {
        string at = dir + "/PC look " + (eyes ? "Eyes" : "See-through"); if (AssetDatabase.GetAssetPath(old) == at + ".mat") return old;
        var m = AssetDatabase.LoadAssetAtPath<Material>(at + ".mat"); if (!m) { m = new Material(old); AssetDatabase.CreateAsset(m, at + ".mat"); }
        if (eyes) { m.SetTexture("_Ramp", null); m.SetFloat("_MinBrightness", .1f); m.SetColor("_Color", new Color(1.2f, 1.2f, 1.2f, 1)); }
        else
        {
            var tex = old.GetTexture("_MainTex"); var rt = RenderTexture.GetTemporary(tex.width, tex.height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(tex, rt); var t = Read(rt); RenderTexture.ReleaseTemporary(rt);
            var p = t.GetPixels32(); Func<byte, byte> up = b => (byte)(b < 170 ? b : 255 - (255 - b) * 3 / 10); for (int i = 0; i < p.Length; i++) p[i] = new Color32(up(p[i].r), up(p[i].g), up(p[i].b), 255);      // guitar strings are darker than that, and stay
            t.SetPixels32(p); t.Apply(); m.SetTexture("_MainTex", Keep(t, at + ".png", 512, true, false, TextureWrapMode.Clamp));
        }
        EditorUtility.SetDirty(m); return m;
    }

    static void PcLook(GameObject pc, GameObject go)
    {
        string pf = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(go), dir = pf == "" ? "" : Path.GetDirectoryName(pf).Replace('\\', '/'); if (!dir.StartsWith(TBRBAvatarBuilder.Home + "/Quest/")) throw new Exception(go.name + " isn't one that Quest Version made");
        var before = Outfits(go, false); var face = Outfits(go, false, null, null, true); var log = new StringBuilder(); var bake = new Material(Shader.Find("Hidden/TBRB/QuestBake")); bake.SetVector("_Rect", new Vector4(0, 0, 1, 1)); bool turn = SceneLight(bake, pc);
        var mine = go.GetComponentsInChildren<Renderer>(true).Where(x => MeshOf(x) != null).ToArray(); var theirs = pc.GetComponentsInChildren<Renderer>(true).Where(x => MeshOf(x) != null).GroupBy(x => Way(x.transform, pc.transform)).ToDictionary(g => g.Key, g => g.First());
        var infos = theirs.Values.SelectMany(x => x.sharedMaterials).Where(m => m).Distinct().ToDictionary(m => m, Look_); var now = new Dictionary<string, Material[]>(); var made = new Dictionary<string, Material>();
        Func<Material, bool> ours = m => m && AssetDatabase.GetAssetPath(m).StartsWith(dir + "/"); var like = mine.SelectMany(x => x.sharedMaterials).FirstOrDefault(m => ours(m) && m.IsKeywordEnabled("USE_MATCAP") && m.HasProperty("_MatcapType") && m.GetFloat("_MatcapType") > .5f); if (!like) throw new Exception("He has no matcap materials");
        Func<string, Material> shared = sort =>
        {
            Material m; if (made.TryGetValue(sort, out m)) return m; var all = infos.Values.Where(i => sort == "Things" ? i.sort == "Shiny things" && !i.src.name.StartsWith("j_") : i.sort == sort).ToArray(); if (all.Length == 0) all = infos.Values.Where(i => i.sort == "Shiny things").ToArray();
            return made[sort] = Capture(bake, pc, Shared(all, sort == "Things" ? "Cloth" : sort), like, dir, sort);
        };
        for (int q = 0; q < mine.Length; q++)
        {
            var x = mine[q]; var mats = x.sharedMaterials; Renderer their; string way = Way(x.transform, go.transform); if (!theirs.TryGetValue(way, out their)) continue; EditorUtility.DisplayProgressBar("The PC look", x.name, (float)q / mine.Length);
            var me = MeshOf(x); var keep = new List<Material>(); var tris = new List<int[]>(); var loose = new List<int>();
            for (int i = 0; i < Mathf.Min(mats.Length, me.subMeshCount); i++)
            {
                var m = mats[i]; bool cap = ours(m) && m.HasProperty("_MatcapType") && m.IsKeywordEnabled("USE_MATCAP") && m.GetFloat("_MatcapType") > .5f; string sort = !cap ? "" : m.name.EndsWith("Skin") ? "Skin" : m.name.EndsWith("Hair") ? "Hair" : "";
                if (cap && sort == "") { loose.AddRange(me.GetTriangles(i)); continue; }
                keep.Add(sort != "" ? shared(sort) : ours(m) && (m.name.EndsWith("Eyes") || m.name.EndsWith("See-through")) ? Clear(m, dir, m.name.EndsWith("Eyes")) : m); tris.Add(me.GetTriangles(i));
            }
            if (loose.Count > 0 && !x.name.StartsWith("Outfit_")) { keep.Add(shared("Things")); tris.Add(loose.ToArray()); }
            else if (loose.Count > 0)
            {
                // each piece of clothing apart. The light meshes only use corners the PC ones have, so look those up
                var src = MeshOf(their); var v = src.vertices; var p = me.vertices; var tm = their.sharedMaterials; var who = new List<Info>(); var has = new List<HashSet<Vector3>>(); var got = new List<List<int>>();
                for (int i = 0; i < Mathf.Min(src.subMeshCount, tm.Length); i++) { Info f; if (!tm[i] || !infos.TryGetValue(tm[i], out f) || f.kind != 0 || f.see || f.fur || f.furry || f.sort == "Metal") continue; who.Add(f); has.Add(new HashSet<Vector3>(src.GetTriangles(i).Select(k => v[k]))); got.Add(new List<int>()); }
                for (int i = 0; i < loose.Count; i += 3) { int k = Mathf.Max(0, has.FindIndex(h => h.Contains(p[loose[i]]) && h.Contains(p[loose[i + 1]]) && h.Contains(p[loose[i + 2]]))); got[k].Add(loose[i]); got[k].Add(loose[i + 1]); got[k].Add(loose[i + 2]); }
                for (int k = 0; k < who.Count; k++)
                {
                    if (got[k].Count == 0) continue; string name = who[k].src.name; Material m; if (!made.TryGetValue(name, out m)) { Plain(who[k]); made[name] = m = Capture(bake, pc, who[k], like, dir, name); } keep.Add(m); tris.Add(got[k].ToArray()); log.AppendLine(x.name + ": " + name + " " + got[k].Count / 3 + ", shine " + Lum(who[k].spec).ToString("0.00") + " x " + who[k].power.ToString("0.0") + ", x" + m.GetColor("_Color").g.ToString("0.0") + (who[k].plain ? ", one colour " + who[k].albedo.ToString("0.00") : ""));
                }
            }
            if (me.blendShapeCount == 0) { int bent = Mend(me, MeshOf(their)); if (bent > 0) log.AppendLine(x.name + ": " + bent + " of " + me.vertexCount + " corners turned with the surface"); }
            if (keep.SequenceEqual(mats)) continue; me.subMeshCount = keep.Count; for (int i = 0; i < keep.Count; i++) me.SetTriangles(tris[i], i); EditorUtility.SetDirty(me); now[way] = keep.ToArray();
        }
        DestroyImmediate(bake); Wear(go, pf, now, "The PC look");
        string pic = dir + "/PC, before, PC look.png"; Rows(pic, Outfits(pc, turn), before, Outfits(go, false)); Rows(dir + "/PC, before, PC look, face.png", Outfits(pc, turn, null, null, true), face, Outfits(go, false, null, null, true)); Debug.Log("[TBRB] " + go.name + " has the PC one's light now: " + pic + "\n" + made.Count + " matcaps\n" + log);
    }

    static void Wear(GameObject go, string pf, Dictionary<string, Material[]> now, string what)      // on the prefab and on the one in the scene
    {
        var inside = PrefabUtility.LoadPrefabContents(pf); foreach (var x in inside.GetComponentsInChildren<Renderer>(true)) { Material[] m; if (now.TryGetValue(Way(x.transform, inside.transform), out m)) x.sharedMaterials = m; } PrefabUtility.SaveAsPrefabAsset(inside, pf); PrefabUtility.UnloadPrefabContents(inside);
        foreach (var x in go.GetComponentsInChildren<Renderer>(true)) { Material[] m; if (now.TryGetValue(Way(x.transform, go.transform), out m) && !x.sharedMaterials.SequenceEqual(m)) { Undo.RecordObject(x, what); x.sharedMaterials = m; PrefabUtility.RecordPrefabInstancePropertyModifications(x); } }
        AssetDatabase.SaveAssets(); UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(go.scene);
    }

    static void Rows(string path, params Texture2D[] rows)
    {
        int W = rows[0].width, H = rows[0].height, n = rows.Length; var all = new Texture2D(W, H * n, TextureFormat.RGB24, false); for (int i = 0; i < n; i++) { all.SetPixels32(0, (n - 1 - i) * H, W, H, rows[i].GetPixels32()); DestroyImmediate(rows[i]); }
        all.Apply(); File.WriteAllBytes(Path.GetFullPath(path), all.EncodeToPNG()); DestroyImmediate(all); AssetDatabase.ImportAsset(path);
    }

    // the PC one in the same white light as White, so the two can be held side by side
    static Texture2D InWhite(GameObject pc, bool face)
    {
        var mode = RenderSettings.ambientMode; var probe = RenderSettings.ambientProbe; var sun = RenderSettings.sun ? RenderSettings.sun : FindObjectsOfType<Light>().FirstOrDefault(l => l.type == LightType.Directional && l.enabled); if (!sun) return Outfits(pc, false, null, null, face);
        var turn = sun.transform.rotation; var colour = sun.color; float bright = sun.intensity; var shadows = sun.shadows; var kelvin = sun.useColorTemperature;
        try
        {
            var sh = new UnityEngine.Rendering.SphericalHarmonicsL2(); sh.AddAmbientLight(Color.white * Mathf.GammaToLinearSpace(White.around.x)); RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Custom; RenderSettings.ambientProbe = sh;
            var from = White.lamps[1].normalized; sun.transform.rotation = Quaternion.LookRotation(-(pc.transform.forward * from.z + Vector3.up * from.y + pc.transform.right * from.x)); sun.useColorTemperature = false; sun.color = Color.white; sun.shadows = LightShadows.None; float v = Mathf.GammaToLinearSpace(White.lamps[0].x); sun.intensity = UnityEngine.Rendering.GraphicsSettings.lightsUseLinearIntensity ? v : White.lamps[0].x;
            return Outfits(pc, false, null, null, face);
        }
        finally { sun.transform.rotation = turn; sun.color = colour; sun.intensity = bright; sun.shadows = shadows; sun.useColorTemperature = kelvin; RenderSettings.ambientMode = mode; RenderSettings.ambientProbe = probe; }
    }

    // every guitar he has, close up: the PC ones above
    static void Guitars(GameObject pc, GameObject quest, string path)
    {
        const int S = 420; var names = quest.GetComponentsInChildren<Renderer>(true).Where(r => r.transform.parent && r.transform.parent.name == "Guitar").Select(r => r.name).ToArray(); if (names.Length == 0) return; var all = new Texture2D(S * names.Length, S * 2, TextureFormat.RGB24, false); int row = 1;
        foreach (var who in new[] { pc, quest })
        {
            var go = Instantiate(who); go.hideFlags = HideFlags.HideAndDontSave; go.SetActive(true); go.transform.position = new Vector3(0, -50, 0); if (who == pc) go.transform.Rotate(0, 180, 0); var eye = new GameObject("Picture") { hideFlags = HideFlags.HideAndDontSave }; var rt = new RenderTexture(S, S, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 };
            try
            {
                var c = eye.AddComponent<Camera>(); c.orthographic = true; c.orthographicSize = .2f; c.clearFlags = CameraClearFlags.SolidColor; c.backgroundColor = new Color(.45f, .5f, .58f); c.nearClipPlane = .01f; c.farClipPlane = 12; c.targetTexture = rt; var f = go.transform; eye.transform.rotation = Quaternion.LookRotation(-f.forward);
                foreach (var r in go.GetComponentsInChildren<Renderer>(true)) r.enabled = false;
                for (int k = 0; k < names.Length; k++)
                {
                    var r = go.GetComponentsInChildren<Renderer>(true).FirstOrDefault(x => x.name == names[k] && x.transform.parent && x.transform.parent.name == "Guitar"); if (!r) continue; for (var t = r.transform; t && t != f; t = t.parent) t.gameObject.SetActive(true);
                    r.enabled = true; var mid = r.bounds.center; eye.transform.position = mid + f.forward * 6; c.Render(); RenderTexture.active = rt; all.ReadPixels(new Rect(0, 0, S, S), k * S, row * S); RenderTexture.active = null; r.enabled = false;
                }
                c.targetTexture = null;
            }
            finally { DestroyImmediate(eye); DestroyImmediate(go); rt.Release(); DestroyImmediate(rt); }
            row--;
        }
        all.Apply(); File.WriteAllBytes(Path.GetFullPath(path), all.EncodeToPNG()); DestroyImmediate(all); AssetDatabase.ImportAsset(path);
    }

    // everything he can wear, side by side. The PC one is turned round, because a scene's sun usually comes from behind him
    const float Away = 6;                                   // from close by he's seen from above at his feet, and a matcap turns with that
    static Texture2D Outfits(GameObject who, bool turn, Material not = null, Material but = null, bool face = false)
    {
        const int W = 400, H = 560; var go = Instantiate(who); go.hideFlags = HideFlags.HideAndDontSave; go.SetActive(true); go.transform.position = new Vector3(0, -50, 0); if (turn) go.transform.Rotate(0, 180, 0);
        if (not) foreach (var x in go.GetComponentsInChildren<Renderer>(true)) x.sharedMaterials = x.sharedMaterials.Select(m => m == not ? but : m).ToArray();
        var wear = go.GetComponentsInChildren<Renderer>(true).Where(x => !face && x.name.StartsWith("Outfit_")).OrderBy(x => x.name).ToArray(); var all = new Texture2D(W * Mathf.Max(1, wear.Length), H, TextureFormat.RGB24, false);
        var eye = new GameObject("Picture") { hideFlags = HideFlags.HideAndDontSave }; var c = eye.AddComponent<Camera>(); c.orthographic = true; c.orthographicSize = .98f; c.clearFlags = CameraClearFlags.SolidColor; c.backgroundColor = new Color(.35f, .37f, .4f); c.nearClipPlane = .01f; c.farClipPlane = Away * 2;
        var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 }; c.targetTexture = rt; var f = go.transform; eye.transform.position = f.position + f.forward * Away + Vector3.up * .92f; eye.transform.rotation = Quaternion.LookRotation(-f.forward);
        if (face) { var an = go.GetComponent<Animator>(); var head = an && an.isHuman ? an.GetBoneTransform(HumanBodyBones.Head) : null; c.orthographicSize = .17f; eye.transform.position = new Vector3(f.position.x, head ? head.position.y + .09f : f.position.y + 1.65f, f.position.z) + f.forward * Away; }
        for (int k = 0; k < Mathf.Max(1, wear.Length); k++)
        {
            for (int i = 0; i < wear.Length; i++) { wear[i].gameObject.SetActive(i == k); wear[i].enabled = true; }
#if VRC_SDK_VRCSDK3
            var arms = wear.Length > 0 ? TBRBAvatarBuilder.ArmsOf(go, wear[k].name) : null; if (arms != null) { var a = go.transform.Find("Hands_short"); var b = go.transform.Find("Hands_long"); if (a && b) { a.gameObject.SetActive(arms == 0); b.gameObject.SetActive(arms == 1); } }
#endif
            if (who == dressed && wear.Length > 0) Dress(go, Where(wear[k].name, always));
            c.Render(); var old = RenderTexture.active; RenderTexture.active = rt; all.ReadPixels(new Rect(0, 0, W, H), k * W, 0); RenderTexture.active = old;
        }
        c.targetTexture = null; DestroyImmediate(eye); rt.Release(); DestroyImmediate(rt); DestroyImmediate(go); all.Apply(); return all;
    }

    static void Key(Material m, string k, bool on) { if (on) m.EnableKeyword(k); else m.DisableKeyword(k); }
    static void Note(StringBuilder log, IEnumerable<Info> all, Func<Info, bool> which, string text)
    {
        var n = all.Where(which).Select(i => i.src.name).ToArray(); if (n.Length > 0) log.AppendLine("\n" + text + ": " + string.Join(", ", n));
    }
}

#if VRC_SDK_VRCSDK3
public class TBRBQuestOnBuild : VRC.SDKBase.Editor.BuildPipeline.IVRCSDKPreprocessAvatarCallback
{
    public int callbackOrder { get { return 1000; } }
    public bool OnPreprocessAvatar(GameObject avatar)
    {
        var on = EditorUserBuildSettings.activeBuildTarget; if (on == BuildTarget.Android || on == BuildTarget.iOS) try { TBRBAvatarBuilder.LastCheck(avatar); } catch (Exception e) { Debug.LogException(e); }
        return true;
    }
}

public static partial class TBRBAvatarBuilder
{
    public static string UploadId(GameObject go) { var p = go ? go.GetComponent<VRC.Core.PipelineManager>() : null; return p && p.blueprintId != null ? p.blueprintId : ""; }
    public static void ShareId(string id, GameObject to)
    {
        var p = to.GetComponent<VRC.Core.PipelineManager>(); if (!p) p = to.AddComponent<VRC.Core.PipelineManager>(); Undo.RecordObject(p, "Same upload ID"); p.blueprintId = id; EditorUtility.SetDirty(p); PrefabUtility.RecordPrefabInstancePropertyModifications(p);
    }

    // VRChat takes ALL PhysBones off a Quest avatar that's over 8 of them, or over 64 bones. So all of his hair goes on one (HairAsOne), next to
    // the guitar's, and the rest is free for what people add themselves: a tail and a pair of ears used to put him over
    const int MostBones = 8, MostParts = 64;
    static int Parts(VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone p)
    {
        Func<Transform, int> n = null; n = t => p.ignoreTransforms != null && p.ignoreTransforms.Contains(t) ? 0 : 1 + t.Cast<Transform>().Sum(n);
        return n(p.rootTransform ? p.rootTransform : p.transform) + (p.endpointPosition != Vector3.zero ? 1 : 0);
    }

    // one PhysBone moves any number of locks when they share a parent that it leaves alone (Multi-Child Type: Ignore). It has one endpoint for all
    // of them, and each lock needs its own, so those become real bones. Only the locks that the hair on him uses: he has bones for every hairstyle
    public static string HairAsOne(GameObject go)
    {
        var all = go.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true).Where(p => p.transform.parent && p.transform.parent.name == "Head" && p.name.StartsWith("hair") && !p.rootTransform).ToArray();
        var head = go.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "Head" && t.Cast<Transform>().Any(c => c.name.StartsWith("hair"))); if (!head || head.Find("Hair Bones")) return "";
        var used = new Dictionary<Transform, float>();                       // and how much hair each one moves
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            if (!r.sharedMesh) continue; var bones = r.bones; var w = r.sharedMesh.GetAllBoneWeights();
            for (int i = 0; i < w.Length; i++)
            {
                if (w[i].weight < .02f || w[i].boneIndex >= bones.Length) continue; var t = bones[w[i].boneIndex]; if (!t || !t.name.StartsWith("hair")) continue;
                while (t && t.parent != head) t = t.parent; if (t) { float x; used.TryGetValue(t, out x); used[t] = x + w[i].weight; }
            }
        }
        // how it swings, and where a lock ends that has no bone to say so, come from the PhysBones it had on PC (Dedkidd's settings). A lock that
        // lost its PhysBone here already ends as far out as the others do
        var like = all.FirstOrDefault(); foreach (var p in all) if (used.ContainsKey(p.transform)) { like = p; break; }
        if (used.Count == 0 || !like) { foreach (var p in all) UnityEngine.Object.DestroyImmediate(p); return ""; }
        var one = new GameObject("Hair Bones"); one.transform.SetParent(head, false); var pb = one.AddComponent<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(); EditorUtility.CopySerialized(like, pb);
        pb.rootTransform = null; pb.ignoreTransforms = new List<Transform>(); pb.multiChildType = VRC.Dynamics.VRCPhysBoneBase.MultiChildType.Ignore; pb.endpointPosition = Vector3.zero;
        foreach (var t in used.Keys.OrderBy(t => t.name).ToArray())
        {
            var mine = all.FirstOrDefault(p => p.transform == t); var last = t; while (last.childCount > 0) last = last.GetChild(0);
            Vector3 end = mine && mine.endpointPosition != Vector3.zero ? mine.endpointPosition : TipOf(go, last);
            var tip = new GameObject(last.name + "_end"); tip.transform.SetParent(last, false); tip.transform.localPosition = end; t.SetParent(one.transform, true);
        }
        int had = all.Length; foreach (var p in all) UnityEngine.Object.DestroyImmediate(p);
        return "\nHair on one PhysBone (it was " + had + "): " + Fit(go, pb, RoomForHair(go)) + "\n";
    }

    // Somebody with every hairstyle has more locks than Quest allows, and one PhysBone over the limit means none at all. Each lock takes two bones at
    // least: one that turns, and one after it to say where it points. So every hairstyle gets its biggest lock, the one he's
    // wearing first, then the biggest of all the others, and what's left makes the long ones bend in more places. The rest of a lock goes along with the part that moves
    static string Fit(GameObject go, VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone pb, int room)
    {
        var one = pb.transform; var locks = one.Cast<Transform>().ToList(); var chain = locks.ToDictionary(t => t, t => { var l = new List<Transform>(); for (var x = t; x; x = x.childCount > 0 ? x.GetChild(0) : null) l.Add(x); return l; });
        var styles = new List<KeyValuePair<bool, Dictionary<Transform, float>>>(); var all = locks.ToDictionary(t => t, t => 0f);
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true).OrderBy(r => r.name))
        {
            // how far a lock can carry each point of the hair
            var m = r.sharedMesh; if (!m) continue; var bones = r.bones; var top = bones.Select(b => { while (b && b.parent != one) b = b.parent; return b; }).ToArray(); if (!top.Any(t => t)) continue;
            var at = top.Select((t, k) => t ? Array.IndexOf(bones, t) : -1).ToArray(); var v = m.vertices; var bw = m.boneWeights; var bind = m.bindposes; var had = new Dictionary<Transform, float>();
            for (int i = 0; i < v.Length && i < bw.Length; i++)
            {
                var b = bw[i]; Action<int, float> add = (k, w) => { if (w < .02f || k >= top.Length || !top[k]) return; float x, d = at[k] >= 0 && at[k] < bind.Length ? bind[at[k]].MultiplyPoint3x4(v[i]).magnitude : .02f; had.TryGetValue(top[k], out x); had[top[k]] = x + w * d; };
                add(b.boneIndex0, b.weight0); add(b.boneIndex1, b.weight1); add(b.boneIndex2, b.weight2); add(b.boneIndex3, b.weight3);
            }
            if (had.Count == 0) continue; styles.Add(new KeyValuePair<bool, Dictionary<Transform, float>>(r.gameObject.activeSelf, had)); foreach (var h in had) all[h.Key] += h.Value;
        }
        var turns = styles.OrderByDescending(x => x.Key).Select(x => x.Value.OrderByDescending(h => h.Value).Select(h => h.Key).ToList()).ToList(); var order = new List<Transform>();
        foreach (var l in turns) if (!order.Contains(l[0])) order.Add(l[0]); order.AddRange(all.Where(x => x.Value > 0 && !order.Contains(x.Key)).OrderByDescending(x => x.Value).Select(x => x.Key).ToArray());
        int left = room - 1; var parts = locks.ToDictionary(t => t, t => 0); foreach (var t in order) if (left >= 2 && chain[t].Count >= 2) { parts[t] = 2; left -= 2; }
        for (bool more = true; more && left > 0;) { more = false; foreach (var t in order.OrderByDescending(t => all[t])) if (left > 0 && parts[t] >= 2 && parts[t] < chain[t].Count) { parts[t]++; left--; more = true; } }
        pb.ignoreTransforms = new List<Transform>(); foreach (var t in locks) if (parts[t] == 0) pb.ignoreTransforms.Add(t); else if (parts[t] < chain[t].Count) pb.ignoreTransforms.Add(chain[t][parts[t]]);
        return order.Count(t => parts[t] > 0) + " of " + order.Count + " locks move";
    }

    // what's free for the hair next to everything else on him. Two stay free
    static int RoomForHair(GameObject go) { return MostParts - 2 - go.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true).Where(p => p.name != "Hair Bones" && !(p.name.StartsWith("hair") && p.transform.parent && p.transform.parent.name == "Head")).Sum(Parts); }

    // the last check, on the copy that's uploaded and after VRCFury: with a tail or ears added to him, his hair makes room for them
    public static void LastCheck(GameObject go)
    {
        var all = go.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true); var hair = all.FirstOrDefault(p => p.name == "Hair Bones"); if (!hair) return;
        if (all.Sum(Parts) > MostParts) { int room = RoomForHair(go); if (room >= 3) Debug.Log("[TBRB] " + go.name + ": his hair made room for what's added to him. " + Fit(go, hair, room)); else { UnityEngine.Object.DestroyImmediate(hair); Debug.LogWarning("[TBRB] " + go.name + ": what's added to him leaves no room for moving hair, so it stays still"); } }
        all = go.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true); int parts = all.Sum(Parts); string line = "[TBRB] " + go.name + ": PhysBones " + all.Length + " of 8, bones " + parts + " of 64";
        if (all.Length > MostBones || parts > MostParts) Debug.LogError(line + ". VRChat will take off ALL of them on Quest. Take some off what you added"); else Debug.Log(line);
    }

    // hair that lost its PhysBone to that limit gets it back
    static string HairBack(GameObject go)
    {
        var one = go.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "Hair Bones"); if (!one || one.childCount == 0 || one.GetComponent<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>()) return "";
        var pb = one.gameObject.AddComponent<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(); pb.version = VRC.Dynamics.VRCPhysBoneBase.Version.Version_1_1; pb.multiChildType = VRC.Dynamics.VRCPhysBoneBase.MultiChildType.Ignore; pb.ignoreTransforms = new List<Transform>();
        pb.pull = .5f; pb.spring = .8f; pb.stiffness = .2f; pb.gravity = 0; pb.radius = 0; pb.limitType = VRC.Dynamics.VRCPhysBoneBase.LimitType.Angle; pb.maxAngleX = 35;       // the same as TBRBPlayBuilder's Hair
        pb.allowCollision = VRC.Dynamics.VRCPhysBoneBase.AdvancedBool.False; pb.allowGrabbing = VRC.Dynamics.VRCPhysBoneBase.AdvancedBool.False; pb.allowPosing = VRC.Dynamics.VRCPhysBoneBase.AdvancedBool.False;
        return "\nHair: it moves again\n";
    }

    static string Refit(GameObject go, int room) { var pb = go.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true).FirstOrDefault(p => p.name == "Hair Bones"); return !pb ? "" : room < 3 ? "No room for moving hair" : "\nHair: " + Fit(go, pb, room) + "\n"; }

    // the middle of the hair that a bone moves, seen from the bone: that's where it points
    static Vector3 TipOf(GameObject go, Transform bone)
    {
        var sum = Vector3.zero; float n = 0;
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            var m = r.sharedMesh; int k = m ? Array.IndexOf(r.bones, bone) : -1; if (k < 0 || k >= m.bindposes.Length) continue; var to = m.bindposes[k]; var v = m.vertices; var bw = m.boneWeights;
            for (int i = 0; i < v.Length && i < bw.Length; i++) { var b = bw[i]; float w = (b.boneIndex0 == k ? b.weight0 : 0) + (b.boneIndex1 == k ? b.weight1 : 0) + (b.boneIndex2 == k ? b.weight2 : 0) + (b.boneIndex3 == k ? b.weight3 : 0); if (w < .02f) continue; sum += to.MultiplyPoint3x4(v[i]) * w; n += w; }
        }
        var tip = n > 0 ? sum / n * 1.6f : Vector3.zero; return tip.magnitude > .005f ? tip : Vector3.up * .03f;
    }

    public static string QuestLimits(GameObject go)
    {
        string said = HairAsOne(go);
        var all = go.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true); int n = 0, bones = 0, off = 0;
        foreach (var p in all.OrderByDescending(p => p.name == "Guitar").ThenByDescending(p => p.name == "Hair Bones").ThenByDescending(Parts).ThenBy(p => p.name).ToArray())
        {
            int s = Parts(p); if (n < MostBones && bones + s <= MostParts) { n++; bones += s; continue; } UnityEngine.Object.DestroyImmediate(p); off++;
        }
        return said + (off == 0 ? "" : "\nPhysBones: " + all.Length + " to " + n + ". Quest allows 8, and over that VRChat takes off every one. The guitar and his hair keep theirs\n");
    }

    // for a Quest one that's already made, with whatever has been added to him. Only John's own hair changes, inside his prefab
    [MenuItem("TBRB/Fix Quest PhysBones")]
    static void FixQuestBones()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; bool any = false;
        foreach (var go in UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects())
        {
            var fx = Fx(go); if (!fx || !AssetDatabase.GetAssetPath(fx).StartsWith(Home + "/Quest/")) continue; any = true;
            try
            {
                string path = PrefabUtility.IsPartOfPrefabInstance(go) ? PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(go) : "", said;
                if (path.StartsWith(Home + "/Quest/")) { var inside = PrefabUtility.LoadPrefabContents(path); try { said = HairAsOne(inside) + HairBack(inside) + Refit(inside, RoomForHair(go)); PrefabUtility.SaveAsPrefabAsset(inside, path); } finally { PrefabUtility.UnloadPrefabContents(inside); } }
                else { Undo.RegisterFullObjectHierarchyUndo(go, "Fix Quest PhysBones"); said = HairAsOne(go) + HairBack(go) + Refit(go, RoomForHair(go)); }
                var all = go.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true); int parts = all.Sum(Parts); bool over = all.Length > MostBones || parts > MostParts;
                string line = "[TBRB] " + go.name + ": " + said.Trim() + " PhysBones " + all.Length + " of 8, bones " + parts + " of 64" + (over ? ". STILL OVER, so VRChat takes off all of them" : "") + "\n" + string.Join("\n", all.Select(p => "  " + AnimationUtility.CalculateTransformPath(p.transform, go.transform) + ": " + Parts(p) + (p.enabled ? "" : ", off")));
                var hit = go.GetComponentsInChildren<VRC.Dynamics.VRCPhysBoneColliderBase>(true).Length; line += "\n  colliders " + hit + " of 16"; if (over) Debug.LogWarning(line); else Debug.Log(line);
            }
            catch (Exception e) { Debug.LogException(e); }
        }
        if (!any) Debug.LogWarning("[TBRB] There's no Quest Beatle in this scene");
    }

    // Play For Me is seven animations with a key on every frame, 3 MB of a Quest avatar's 10. This one gets a copy of its own without the keys that
    // change next to nothing. A copied file keeps the IDs of what's in it, so his controllers only have to look at the copy
    public static string QuestLoops(GameObject go, string dir)
    {
        var d = go.GetComponent<VRC.SDK3.Avatars.Components.VRCAvatarDescriptor>(); if (!d || d.baseAnimationLayers == null) return ""; var layers = d.baseAnimationLayers; string from = "", to = dir + "/Loops.fbx"; int n = 0; AssetDatabase.SaveAssets();
        for (int i = 0; i < layers.Length; i++)
        {
            var c = layers[i].animatorController; string at = c ? AssetDatabase.GetAssetPath(c) : ""; if (at == "" || !(c is AnimatorController)) continue;
            string fbx = AssetDatabase.GetDependencies(at, true).FirstOrDefault(x => x.StartsWith(Home + "/") && x.EndsWith("/loops.fbx")); if (fbx == null || from != "" && from != fbx) continue;
            if (from == "")
            {
                if (!AssetDatabase.CopyAsset(fbx, to)) return ""; from = fbx; var imp = (ModelImporter)AssetImporter.GetAtPath(to);
                imp.animationCompression = ModelImporterAnimationCompression.Optimal; imp.animationRotationError = .2f; imp.animationPositionError = .2f; imp.animationScaleError = .5f; imp.SaveAndReimport();
            }
            string mine = at.StartsWith(dir + "/") ? at : dir + "/" + layers[i].type + ".controller"; if (mine != at && !AssetDatabase.CopyAsset(at, mine)) continue;
            string file = Path.GetFullPath(mine); File.WriteAllText(file, File.ReadAllText(file).Replace(AssetDatabase.AssetPathToGUID(from), AssetDatabase.AssetPathToGUID(to))); AssetDatabase.ImportAsset(mine, ImportAssetOptions.ForceUpdate);
            layers[i].animatorController = AssetDatabase.LoadAssetAtPath<AnimatorController>(mine); n++;
        }
        d.baseAnimationLayers = layers; return n == 0 ? "" : "\nPlay For Me: packed tighter, " + n + " controllers use the copy\n";
    }

    // his Stage Lights dial can't do anything on Quest, so it goes. The parameter stays, or PC and Quest would fall out of step
    public static string QuestMenu(GameObject go, string dir)
    {
        var d = go.GetComponent<VRC.SDK3.Avatars.Components.VRCAvatarDescriptor>(); if (!d || d.baseAnimationLayers == null) return ""; var layers = d.baseAnimationLayers; bool ok = false;
        for (int i = 0; i < layers.Length; i++)
        {
            if (layers[i].type != VRC.SDK3.Avatars.Components.VRCAvatarDescriptor.AnimLayerType.FX || !layers[i].animatorController) continue;
            string at = dir + "/FX.controller"; if (!AssetDatabase.CopyAsset(AssetDatabase.GetAssetPath(layers[i].animatorController), at)) continue;
            var fx = AssetDatabase.LoadAssetAtPath<AnimatorController>(at); int l = Array.FindIndex(fx.layers, x => x.name == "Stage lights"); if (l < 0) { AssetDatabase.DeleteAsset(at); continue; }
            fx.RemoveLayer(l); Sweep(fx); layers[i].animatorController = fx; ok = true;
        }
        if (!ok) return ""; d.baseAnimationLayers = layers;
        if (d.expressionsMenu)
        {
            string at = dir + "/Menu.asset"; if (AssetDatabase.CopyAsset(AssetDatabase.GetAssetPath(d.expressionsMenu), at))
            {
                foreach (var m in AssetDatabase.LoadAllAssetsAtPath(at).OfType<VRCExpressionsMenu>())
                    if (m.controls.RemoveAll(c => c.subParameters != null && c.subParameters.Any(p => p != null && p.name == StageParam)) > 0) EditorUtility.SetDirty(m);
                d.expressionsMenu = AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(at);
            }
        }
        EditorUtility.SetDirty(d); return "\nMenu: Stage Lights is left out, because it can't work on Quest. Everything else is the same\n";
    }
}
#endif
#endif
