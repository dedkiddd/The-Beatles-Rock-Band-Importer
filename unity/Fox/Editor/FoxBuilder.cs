// Fox > Build The Theater: Green Day: Rock Band's Fox Theater as a VRChat world. Reads what gdrb_world.py wrote into Assets/Fox Theater/Game.
// Fox > Build American Idiot: its Milton Keynes stage, out of Assets/American Idiot/Game. Scripts, shaders and buttons are shared and stay in Assets/Fox Theater.
// Building again swaps only "Fox Theater": the VRCWorld with its world ID, the camera and whatever somebody added to the scene stay.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
#if UDONSHARP
using UdonSharp;
using UdonSharpEditor;
#endif

public static partial class FoxBuilder
{
    public const string Home = "Assets/Fox Theater";
    public static string SetName, Base, Game, Made, ScenePath; public static bool idiot;
    public static void Use(bool second) { idiot = second; SetName = second ? "American Idiot" : "Fox Theater"; Base = "Assets/" + SetName; Game = Base + "/Game"; Made = Base + "/Made"; ScenePath = Base + "/" + SetName + ".unity"; }
    [Serializable] class Lamp { public string name; }
    [Serializable] class Mat { public string name, env, diffuse, normal, specularMap, emissive; public bool lit, cull, rimAlways, repeat; public Lamp[] lights; public float[] glowColor, specular, rim, tiling; public int blend; public float power, rimPower, cut, deNormal; }
    [Serializable] class Move { public int start, length; }
    [Serializable] class Crowd { public string name; public Move[] moves; public int girls, people; public float mood; }
    [Serializable] class Can { public string name, tex; }
    [Serializable] class Stage { public Can[] cans; public string star, lens; }
    [Serializable] class Manifest { public Mat[] materials; public Crowd[] crowds; public Stage stage; public Sign sign; }
    [Serializable] class Pattern { public string name; public int anim; public float start, end; }
    [Serializable] class Wave { public int wave; public float x, y, turn, alpha; }
    [Serializable] class Sign { public Pattern[] patterns; public Wave[] waves; public float drop; }
    [Serializable] class Look { public string name; public int first, count; public float[] hold, fade; public bool strobe; }
    [Serializable] class Light_ { public string name, can; public float[] pos; public float length, top, bottom; public bool star; }
    [Serializable] class Looks { public int width, rows; public string[] spots, lamps; public Look[] looks; public Light_[] lights; }
    static readonly System.Text.StringBuilder log = new System.Text.StringBuilder(); static void Log(string s) { log.AppendLine(s); }
    static Manifest man; static Looks looks; static Texture2D table; static RenderTexture now; static Vector4[] cells; static float row0;

    /// opens a world as it was last saved, and builds nothing
    [MenuItem("Fox/Open The Theater", false, 0)] public static void Open() { Use(false); Open_(); }
    [MenuItem("Fox/Open American Idiot", false, 1)] public static void OpenIdiot() { Use(true); Open_(); }
    static void Open_()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) { Debug.LogWarning("[Fox] Leave Play mode first"); return; } if (!File.Exists(Full(ScenePath))) { Debug.LogWarning("[Fox] " + SetName + " isn't built yet"); return; }
        if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
    }

    [MenuItem("Fox/Build The Theater", false, 50)] public static void Build() { Use(false); Build_(); }
    [MenuItem("Fox/Build American Idiot", false, 51)] public static void BuildIdiot() { Use(true); Build_(); }
    static void Build_()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) { Debug.LogWarning("[Fox] Leave Play mode first"); return; } log.Length = 0; if (!File.Exists(Full(Game + "/manifest.json"))) { Debug.LogWarning("[Fox] " + Game + " is empty: export the venue first"); return; }
#if UDONSHARP
        if (!Programs()) { Debug.LogWarning("[Fox] First time here: Unity is compiling the buttons. Nothing was built yet: choose it once more in a moment"); return; }
#endif
        try { Go(); Debug.Log("[Fox] Done.\n" + log); } catch (Exception e) { Debug.LogException(e); Debug.Log("[Fox] stopped.\n" + log); } finally { EditorUtility.ClearProgressBar(); }
        File.WriteAllText(Full(Base) + "/build.txt", log.ToString());
    }
    static void Step(string s, float k) { EditorUtility.DisplayProgressBar(SetName, s, k); }
    static string Full(string p) { return Path.GetFullPath(p); }
    static Vector3 V(float[] a) { return new Vector3(a[0], a[1], a[2]); }
    static T Save<T>(T a, string path) where T : UnityEngine.Object { AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(a, path); return a; }
    static Texture2D Tex(string f) { return string.IsNullOrEmpty(f) ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(Game + "/Textures/" + f); }

    static void Go()
    {
        man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Full(Game + "/manifest.json"))); looks = JsonUtility.FromJson<Looks>(File.ReadAllText(Full(Game + "/looks.json")));
        foreach (var d in new[] { Made, Made + "/Materials", Made + "/Meshes" }) if (!AssetDatabase.IsValidFolder(d)) AssetDatabase.CreateFolder(d.Substring(0, d.LastIndexOf('/')), d.Substring(d.LastIndexOf('/') + 1));
        Step("Pictures", .05f); Pictures(); Step("Light looks", .2f); Table();

        // the scene: its own. What was open is saved first if it was ever saved
        var here = SceneManager.GetActiveScene(); Scene scene;
        if (here.path == ScenePath) scene = here;
        else { if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) throw new Exception("the open scene wasn't saved, so nothing was built"); scene = File.Exists(Full(ScenePath)) ? EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single) : EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); }
        foreach (var g in scene.GetRootGameObjects().Where(g => g.name == SetName).ToArray()) UnityEngine.Object.DestroyImmediate(g);
        var root = new GameObject(SetName).transform;
        Step("The room", .3f); Room(root); Step("Stage lights", .5f); StageLights(root); Step("The crowd", .6f); Camera film; var close = People(root, out film); Step("Walls and ramps", .8f); if (idiot) Field(root); else Solid(root);

        RenderSettings.skybox = null; RenderSettings.ambientMode = AmbientMode.Flat; RenderSettings.ambientLight = new Color(.13f, .11f, .12f); RenderSettings.fog = false; RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom; RenderSettings.reflectionIntensity = 0;
        var world = scene.GetRootGameObjects().FirstOrDefault(g => g.GetComponentsInChildren<Component>(true).Any(c => c && c.GetType().Name.Contains("SceneDescriptor")));
        if (!world)
        {
            var pf = AssetDatabase.FindAssets("VRCWorld t:Prefab").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("/VRCWorld.prefab"));
            if (pf == null) Log("VRChat's VRCWorld prefab wasn't found: add it by hand"); else { world = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(pf)); world.transform.SetPositionAndRotation(new Vector3(0, idiot ? 1.56f : 1.25f, idiot ? 40.8f : 39.5f), Quaternion.Euler(0, 180, 0)); }
        }
        var cam = scene.GetRootGameObjects().Where(g => g.CompareTag("MainCamera")).Select(g => g.GetComponent<Camera>()).FirstOrDefault(c => c);
        if (!cam) { cam = new GameObject("Main Camera") { tag = "MainCamera" }.AddComponent<Camera>(); cam.transform.SetPositionAndRotation(new Vector3(0, idiot ? 5.5f : 2.6f, 24), Quaternion.Euler(-4, 180, 0)); cam.farClipPlane = idiot ? 700 : 1000; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.black; cam.nearClipPlane = .05f; cam.fieldOfView = 60; }
        // what players see is decided by this camera: no clipping of their hands, and the whole hall
        if (world) foreach (var c in world.GetComponentsInChildren<Component>(true).Where(c => c && c.GetType().Name.Contains("SceneDescriptor"))) { var so = new SerializedObject(c); var rc = so.FindProperty("ReferenceCamera"); if (rc != null && !rc.objectReferenceValue) { rc.objectReferenceValue = cam.gameObject; } var ry = so.FindProperty("RespawnHeightY"); if (ry != null) ry.floatValue = -20; so.ApplyModifiedPropertiesWithoutUndo(); }
        Step("Buttons", .9f); Buttons(root, film, close);
        EditorSceneManager.MarkSceneDirty(scene); AssetDatabase.SaveAssets(); EditorSceneManager.SaveScene(scene, ScenePath);
        Log(root.GetComponentsInChildren<MeshRenderer>(true).Length + " objects, " + root.GetComponentsInChildren<MeshRenderer>(true).Select(r => r.sharedMaterial).Distinct().Count() + " materials");
    }

    static string Panel { get { return Home + (idiot ? "/IdiotPanel.png" : "/FoxPanel.png"); } }
    static void Pictures()
    {
        var normals = new HashSet<string>(man.materials.Select(m => m.normal).Where(x => !string.IsNullOrEmpty(x))); var clamp = new HashSet<string>(man.materials.Where(m => !m.repeat && !string.IsNullOrEmpty(m.diffuse)).Select(m => m.diffuse)) { man.stage.star, man.stage.lens, "floor_spot.png", "fx_flame.png", "fx_glow.png", "fx_smoke.png" };
        foreach (var p in AssetDatabase.FindAssets("t:Texture2D", new[] { Game + "/Textures" }).Select(AssetDatabase.GUIDToAssetPath).Concat(new[] { Panel }))
        {
            string f = Path.GetFileName(p); var ti = AssetImporter.GetAtPath(p) as TextureImporter; if (ti == null) continue; bool nm = normals.Contains(f), panel = p == Panel;
            ti.textureType = nm ? TextureImporterType.NormalMap : TextureImporterType.Default; if (!nm) ti.sRGBTexture = panel;            // the shaders count in display colours, so pictures come in as they are
            ti.mipmapEnabled = true; ti.streamingMipmaps = !panel; ti.anisoLevel = panel ? 8 : 4; ti.wrapMode = clamp.Contains(f) || panel ? TextureWrapMode.Clamp : TextureWrapMode.Repeat; ti.alphaIsTransparency = false; ti.textureCompression = TextureImporterCompression.CompressedHQ;
            var android = ti.GetPlatformTextureSettings("Android"); android.overridden = true; android.maxTextureSize = panel ? 2048 : 1024; android.format = TextureImporterFormat.ASTC_6x6; ti.SetPlatformTextureSettings(android);
            if (AssetDatabase.WriteImportSettingsIfDirty(p)) ti.SaveAndReimport();
        }
    }

    // every moment of every look, one a row: see FoxLook.cginc
    static void Table()
    {
        var raw = File.ReadAllBytes(Full(Game + "/looks.bytes")); cells = new Vector4[looks.width * looks.rows]; for (int i = 0; i < cells.Length; i++) cells[i] = new Vector4(BitConverter.ToSingle(raw, i * 16), BitConverter.ToSingle(raw, i * 16 + 4), BitConverter.ToSingle(raw, i * 16 + 8), BitConverter.ToSingle(raw, i * 16 + 12));
        table = new Texture2D(looks.width, looks.rows, TextureFormat.RGBAFloat, false, true) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp, name = "looks" }; table.SetPixelData(cells, 0); table.Apply(false, false); Save(table, Made + "/looks.asset");
        now = Save(new RenderTexture(looks.width, 1, 0, RenderTextureFormat.ARGBFloat, RenderTextureReadWrite.Linear) { name = "look now", filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp, useMipMap = false }, Made + "/look now.renderTexture");
        row0 = looks.looks.First(l => l.name == (idiot ? "Warm_Red_White" : "Patriot_Static")).first;
    }
    static Material Asset(string name, string shader)
    {
        var sh = Shader.Find(shader); if (!sh) throw new Exception("The shader " + shader + " isn't in the project"); string path = Made + "/Materials/" + name + ".mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (!m) { m = new Material(sh); AssetDatabase.CreateAsset(m, path); } else m.shader = sh;
        if (m.HasProperty("_Table")) { m.SetTexture("_Table", table); m.SetTexture("_Now", now); m.SetFloat("_Row0", row0); m.SetFloat("_Spots", looks.spots.Length); } return m;
    }
    static void On(Material m, string prop, string key, bool on) { m.SetFloat(prop, on ? 1 : 0); if (on) m.EnableKeyword(key); else m.DisableKeyword(key); }
    static Renderer Plain(Renderer r) { r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; return r; }

    static Material Make(Mat g)
    {
        var m = Asset(g.name, "Fox/Set"); m.SetTexture("_MainTex", Tex(g.diffuse)); m.SetTextureScale("_MainTex", new Vector2(g.tiling[0], g.tiling[1])); m.SetTextureOffset("_MainTex", new Vector2(g.tiling[2], 1 - g.tiling[1] - g.tiling[3]));
        m.SetTexture("_BumpMap", Tex(g.normal)); m.SetTexture("_SpecMap", Tex(g.specularMap)); m.SetTexture("_GlowMap", Tex(g.emissive)); m.SetTexture("_Spot", Tex("floor_spot.png"));
        m.SetVector("_Shine", V(g.specular)); m.SetVector("_Rim", V(g.rim)); m.SetFloat("_Power", g.power); m.SetFloat("_RimPower", g.rimPower); m.SetFloat("_RimAlways", g.rimAlways ? 1 : 0); m.SetFloat("_DeNormal", g.deNormal);
        var w = g.glowColor != null && g.glowColor.Length == 4 ? g.glowColor : new float[] { 1, 1, 1, 0 }; m.SetVector("_GlowTint", new Vector4(w[0], w[1], w[2], w[3]));
        On(m, "_Lit", "_LIT", g.lit); On(m, "_Bump", "_BUMP", !string.IsNullOrEmpty(g.normal)); On(m, "_Cut", "_CUT", g.cut > 0); m.SetFloat("_CutAt", g.cut); m.SetFloat("_A2C", g.cut > 0 ? 1 : 0);
        var ix = Enumerable.Repeat(-1f, 5).ToArray(); for (int i = 0; i < g.lights.Length && i < 5; i++) ix[i] = Array.IndexOf(looks.lamps, g.lights[i].name); m.SetVector("_L0", new Vector4(ix[0], ix[1], ix[2], ix[3])); m.SetFloat("_L1", ix[4]);
        BlendMode s = BlendMode.One, d = BlendMode.Zero; if (g.blend == 2) d = BlendMode.One; else if (g.blend == 3) { s = BlendMode.SrcAlpha; d = BlendMode.OneMinusSrcAlpha; } else if (g.blend == 4) { s = BlendMode.SrcAlpha; d = BlendMode.One; } else if (g.blend == 6) s = BlendMode.DstColor;
        m.SetFloat("_Src", (float)s); m.SetFloat("_Dst", g.blend == 6 ? (float)BlendMode.Zero : (float)d); m.SetFloat("_ZWrite", g.blend > 1 ? 0 : 1); m.SetFloat("_Kind", g.blend == 6 ? 2 : 0); m.SetFloat("_Bias", g.blend == 6 ? -1 : 0); m.SetFloat("_Cull", g.cull ? 2 : 0); m.renderQueue = (int)(g.blend > 1 ? RenderQueue.Transparent : g.cut > 0 ? RenderQueue.AlphaTest : RenderQueue.Geometry);
        if (g.name.StartsWith("MK_Static")) { m.SetVector("_Gap", new Vector4(1.7f, 16, 13, 37)); m.SetVector("_Grey", new Vector4(.8f, .55f, 0, 0)); }          // painted red in the game: too red next to the real people
        if (g.name == "Barrier_Crowd_LEnv_Field") { On(m, "_Cut", "_CUT", true); m.SetFloat("_CutAt", 0); m.SetVector("_Gap", new Vector4(1.6f, 30, 1.6f, 999)); }          // a way through the fence
        if (g.name.StartsWith("StaticCrowd")) { On(m, "_Lit", "_LIT", false); m.SetFloat("_Bright", 3); m.SetVector("_Gap", new Vector4(1.3f, 24, 11, 38)); }                        // the painted people at the back are nearly black in the game, which never gets close
        m.SetVector("_Ambient", new Vector4(.03f, .025f, .028f, 0)); m.SetVector("_Floor", new Vector4(.15f, .125f, .11f, 0));          // the game never shows the hall's floor, here you walk on it
        if (g.name.StartsWith("Landscape")) { m.SetVector("_Floor", new Vector4(.2f, .23f, .14f, 0)); m.SetVector("_Shine", Vector4.zero); }
        EditorUtility.SetDirty(m); return m;
    }

    static readonly string[] Soft = { "StaticCrowd", "BlackCables", "Flare_Fake", "duct_tape", "keg_cup", "drumstick", "Amp_Shadow", "Drumriser_Shadow", "Monitor_Shadow", "Lamp_", "light_truss", "Proscenium_Curtain", "Tapestry", "mic_", "EV_hanging", "Exit_Sign", "sky", "treeline", "Barrier_Crowd", "People_Soundmixer", "MK_Static", "RailJoint", "BlackMetal", "Star_Decal", "RedTape", "Shadow_", "exteriorsign", "Rainbow", "Greendaysign", "Banner_", "Videoscreen", "JumboTron_Screen", "MainStage", "Speakertower_Braces", "Jumbotron_Braces", "SoundMixer_Braces", "TowerSupports", "LogoTarp", "speakers_droopy", "SpeakerTower_Canvas", "Roof", "Bronze", "Gold_", "Scroll", "Altar_Details", "Altar_Filagree", "Altar_Column", "Altar_Screen" };
    static void Room(Transform root)
    {
        string fbx = Game + "/set.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(fbx); mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.importCameras = mi.importLights = mi.importBlendShapes = false; mi.importNormals = ModelImporterNormals.Import; mi.importTangents = ModelImporterTangents.CalculateMikk; mi.isReadable = false; mi.meshCompression = ModelImporterMeshCompression.Off;
        if (AssetDatabase.WriteImportSettingsIfDirty(fbx)) mi.SaveAndReimport();
        var home = new GameObject("Room").transform; home.SetParent(root, false); var set = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(fbx)); PrefabUtility.UnpackPrefabInstance(set, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction); var mats = man.materials.ToDictionary(m => m.name, Make); int n = 0;
        foreach (var r in set.GetComponentsInChildren<MeshRenderer>(true))
        {
            string mn = r.name.Contains(" - ") ? r.name.Substring(r.name.IndexOf(" - ") + 3) : r.name; r.transform.SetParent(home, true); r.name = mn; Material m; if (!mats.TryGetValue(mn, out m)) { Log("MISSING material " + mn); continue; }
            Plain(r).sharedMaterial = m; if (idiot && Show(mn, r)) { n++; continue; } GameObjectUtility.SetStaticEditorFlags(r.gameObject, StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccludeeStatic | StaticEditorFlags.OccluderStatic); n++; if (!Soft.Any(mn.StartsWith)) r.gameObject.AddComponent<MeshCollider>();
        }
        UnityEngine.Object.DestroyImmediate(set); Log("room: " + n + " pieces");
    }

    // ---------------------------------------------------------------- the 94 stage lights: housings, beams and glare
    static void StageLights(Transform root)
    {
        var home = new GameObject("Stage lights").transform; home.SetParent(root, false); var all = looks.lights; Func<int, Vector4> at = i => { var p = V(all[i].pos); return new Vector4(p.x, p.y, p.z, i); };
        var hall = idiot ? new Bounds(new Vector3(0, 10, 30), new Vector3(150, 70, 170)) : new Bounds(new Vector3(0, 8, 12), new Vector3(60, 40, 90));
        Action<string, List<Vector3>, List<Vector3>, List<Vector2>, List<Vector4>, List<Vector4>, List<int>, Material> draw = (name, v, nm, uv, a, s, t, mat) =>
        {
            var me = new Mesh { name = name, indexFormat = v.Count > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 }; me.SetVertices(v); me.SetNormals(nm); me.SetUVs(0, uv); me.SetUVs(1, a); me.SetUVs(2, s); me.SetTriangles(t, 0); me.bounds = hall; Save(me, Made + "/Meshes/" + name + ".asset");
            var g = new GameObject(name); g.transform.SetParent(home, false); g.AddComponent<MeshFilter>().sharedMesh = me; Plain(g.AddComponent<MeshRenderer>()).sharedMaterial = mat;
        };
        Func<string, string, string, bool, Material> made = (name, key, tex, add) =>
        {
            var m = Asset(name, "Fox/Stage"); foreach (var k in new[] { "_CAN", "_BEAM", "_FLARE" }) if (k == key) m.EnableKeyword(k); else m.DisableKeyword(k); m.SetTexture("_MainTex", Tex(tex)); m.SetFloat("_Src", 1); m.SetFloat("_Dst", add ? 1 : 0); m.SetFloat("_ZWrite", add ? 0 : 1); m.SetFloat("_Cull", add ? 0 : 2); m.renderQueue = add ? 3010 : 2000; EditorUtility.SetDirty(m); return m;
        };
        using (var f = new BinaryReader(File.OpenRead(Full(Game + "/stage.bytes"))))
        {
            int kinds = f.ReadInt32(); for (int k = 0; k < kinds; k++)
            {
                int nv = f.ReadInt32(), nt = f.ReadInt32(); var v = new List<Vector3>(); var nm = new List<Vector3>(); var uv = new List<Vector2>(); var a = new List<Vector4>(); var s = new List<Vector4>(); var t = new List<int>();
                for (int i = 0; i < nv; i++) { v.Add(new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle())); nm.Add(new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle())); uv.Add(new Vector2(f.ReadSingle(), f.ReadSingle())); int w = (int)f.ReadSingle(); a.Add(w < 0 ? new Vector4(0, 0, 0, -1) : at(w)); s.Add(Vector4.zero); }
                for (int i = 0; i < nt; i++) t.Add(f.ReadInt32()); draw("Housings " + man.stage.cans[k].name, v, nm, uv, a, s, t, made("Housings " + man.stage.cans[k].name, "_CAN", man.stage.cans[k].tex, false));
            }
        }
        {
            const int Sides = 20; var v = new List<Vector3>(); var nm = new List<Vector3>(); var uv = new List<Vector2>(); var a = new List<Vector4>(); var s = new List<Vector4>(); var t = new List<int>(); int beams = 0;
            for (int i = 0; i < all.Length; i++) if (all[i].length > 0)
            {
                beams++; int b = v.Count; for (int k = 0; k <= Sides; k++) for (int e = 0; e < 2; e++) { float w = k * 2 * Mathf.PI / Sides; var o = new Vector3(Mathf.Cos(w), Mathf.Sin(w), 0); v.Add(o + Vector3.forward * e); nm.Add(o); uv.Add(new Vector2((float)k / Sides, e)); a.Add(at(i)); s.Add(new Vector4(all[i].length, all[i].top, all[i].bottom, 0)); }
                for (int k = 0; k < Sides; k++) { int x = b + k * 2; t.AddRange(new[] { x, x + 1, x + 2, x + 2, x + 1, x + 3 }); }
            }
            var m = made("Beams", "_BEAM", "", true); m.SetFloat("_Strength", .55f); draw("Beams", v, nm, uv, a, s, t, m); Log(beams + " beams of " + all.Length + " stage lights");
        }
        foreach (bool star in new[] { true, false })
        {
            var v = new List<Vector3>(); var nm = new List<Vector3>(); var uv = new List<Vector2>(); var a = new List<Vector4>(); var s = new List<Vector4>(); var t = new List<int>();
            for (int i = 0; i < all.Length; i++) if (all[i].star == star) { int b = v.Count; for (int k = 0; k < 4; k++) { float x = k & 1, y = k >> 1; v.Add(new Vector3(x - .5f, y - .5f, 0)); nm.Add(Vector3.back); uv.Add(new Vector2(x, y)); a.Add(at(i)); s.Add(new Vector4(0, 0, 0, star ? 1 : 0)); } t.AddRange(new[] { b, b + 2, b + 1, b + 1, b + 2, b + 3 }); }
            if (t.Count == 0) continue; string n = star ? "Glare of the strobes" : "Glare"; var m = made(n, "_FLARE", star ? man.stage.star : man.stage.lens, true); m.SetFloat("_Size", star ? 1.1f : .7f); m.renderQueue = 3020; draw(n, v, nm, uv, a, s, t, m);
        }
    }

    // ---------------------------------------------------------------- the crowd: see FoxPeople.shader. Made the way TBRBWorldBuilder makes its crowds
    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
    struct Vtx { public Vector3 p; public sbyte nx, ny, nz, nw; public ushort u, v, who, start; public byte b0, b1, b2, b3, w0, w1, w2, w3; }
    static readonly VertexAttributeDescriptor[] Layout = {
        new VertexAttributeDescriptor(VertexAttribute.Position, VertexAttributeFormat.Float32, 3), new VertexAttributeDescriptor(VertexAttribute.Normal, VertexAttributeFormat.SNorm8, 4),
        new VertexAttributeDescriptor(VertexAttribute.TexCoord0, VertexAttributeFormat.Float16, 4), new VertexAttributeDescriptor(VertexAttribute.TexCoord1, VertexAttributeFormat.UNorm8, 4), new VertexAttributeDescriptor(VertexAttribute.TexCoord2, VertexAttributeFormat.UNorm8, 4) };
    class Model { public Vtx[] v; public int[] t; }
    static void Merge(List<Vtx> v, List<int> t, Model m, int who) { int b = v.Count; ushort h = Mathf.FloatToHalf(who % 2048); foreach (var x in m.v) { var y = x; y.who = h; y.b3 = (byte)(who / 2048); v.Add(y); } foreach (int i in m.t) t.Add(b + i); }
    static Renderer Draw(Transform parent, string name, List<Vtx> v, List<int> t, Bounds b, Material m)
    {
        var mesh = new Mesh { name = name, indexFormat = v.Count > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 }; mesh.SetVertexBufferParams(v.Count, Layout); mesh.SetVertexBufferData(v, 0, 0, v.Count); mesh.SetTriangles(t, 0, false); mesh.bounds = b; Save(mesh, Made + "/Meshes/" + name + ".asset");
        var g = new GameObject(name); g.transform.SetParent(parent, false); g.AddComponent<MeshFilter>().sharedMesh = mesh; var r = Plain(g.AddComponent<MeshRenderer>()); r.sharedMaterial = m; return r;
    }
    static List<Renderer> People(Transform root, out Camera film)
    {
        var c = man.crowds[0]; var models = new List<Model>(); Texture2D moves, seats; int[] kind; Vector4[] place;
        using (var f = new BinaryReader(File.OpenRead(Full(Game + "/" + c.name + ".bytes"))))
        {
            int w = f.ReadInt32(), h = f.ReadInt32(), n = f.ReadInt32();
            for (int k = 0; k < n; k++)
            {
                int nv = f.ReadInt32(), nt = f.ReadInt32(); ushort start = Mathf.FloatToHalf(f.ReadInt32()); var m = new Model { v = new Vtx[nv], t = new int[nt * 3] };
                for (int i = 0; i < nv; i++)
                {
                    var x = new Vtx { p = new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle()) }; var q = new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle()).normalized * 127;
                    x.nx = (sbyte)Mathf.RoundToInt(q.x); x.ny = (sbyte)Mathf.RoundToInt(q.y); x.nz = (sbyte)Mathf.RoundToInt(q.z); x.u = Mathf.FloatToHalf(f.ReadSingle()); x.v = Mathf.FloatToHalf(f.ReadSingle()); x.start = start;
                    x.b0 = (byte)f.ReadSingle(); x.b1 = (byte)f.ReadSingle(); x.b2 = (byte)f.ReadSingle(); x.w0 = (byte)Mathf.RoundToInt(f.ReadSingle() * 255); x.w1 = (byte)Mathf.RoundToInt(f.ReadSingle() * 255); f.ReadSingle(); x.w2 = (byte)Mathf.Max(0, 255 - x.w0 - x.w1); m.v[i] = x;
                }
                for (int i = 0; i < m.t.Length; i++) m.t[i] = f.ReadInt32(); models.Add(m);
            }
            int people = f.ReadInt32(); kind = new int[people]; place = new Vector4[people]; int sw = Mathf.Max(people, c.moves.Length); var px = new Vector4[sw * 4];
            for (int i = 0; i < people; i++) { kind[i] = f.ReadInt32(); var s = new float[11]; for (int k = 0; k < 11; k++) s[k] = f.ReadSingle(); place[i] = px[i] = new Vector4(s[0], s[1], s[2], s[3]); px[sw + i] = new Vector4(s[8], s[9], s[10], s[6]); px[2 * sw + i] = new Vector4(s[5], s[4], 0, 0); }
            for (int i = 0; i < c.moves.Length; i++) px[3 * sw + i] = new Vector4(c.moves[i].start, c.moves[i].length, 0, 0);
            seats = new Texture2D(sw, 4, TextureFormat.RGBAFloat, false, true) { filterMode = FilterMode.Point, name = "seats" }; seats.SetPixelData(px, 0); seats.Apply(false, false); Save(seats, Made + "/Meshes/seats.asset");
            moves = new Texture2D(w, h, TextureFormat.RGBAHalf, false, true) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp, name = "moves" }; moves.SetPixelData(f.ReadBytes(w * h * 8), 0); moves.Apply(false, false); Save(moves, Made + "/Meshes/moves.asset");
        }
        var home = new GameObject("Crowd").transform; home.SetParent(root, false);
        Func<string, string, Material> mat = (name, key) =>
        {
            var m = Asset("Crowd" + name, "Fox/People"); foreach (var k in new[] { "_FILM", "_CARD", "_CREW" }) if (k == key) m.EnableKeyword(k); else m.DisableKeyword(k); m.SetTexture("_MainTex", Tex("people.png")); m.SetTexture("_Moves", moves); m.SetTexture("_Seats", seats); m.SetVector("_Ambient", new Vector4(.07f, .06f, .07f, 1));
            m.SetFloat("_Girls", c.girls); m.SetFloat("_Mood", 1); m.SetFloat("_Near", 7); m.SetVector("_P0", new Vector3(0, -.45f, .89f).normalized); m.SetFloat("_Lamp", Array.IndexOf(looks.lamps, idiot ? "Crowds_Light" : "Crowd_Light")); m.SetVector("_Pit", new Vector4(3, idiot ? 20 : 13, 0, 0)); m.SetFloat("_A2C", key == "_CARD" ? 1 : 0); EditorUtility.SetDirty(m); return m;
        };
        Func<IEnumerable<int>, Bounds> around = who => { var b = new Bounds((Vector3)place[who.First()] + Vector3.up, Vector3.zero); foreach (int i in who) b.Encapsulate((Vector3)place[i] + Vector3.up); b.Expand(3); return b; };
        var all = Enumerable.Range(0, kind.Length).Where(i => !idiot || Stands(place[i])).ToArray(); var vs = new List<Vtx>(); var ts = new List<int>(); const int Sides = 12; const float W = 1.6f, H = 2.4f; int each = models.Count / c.girls;
        for (int s = 0; s < Sides; s++) for (int g = 0; g < c.girls; g++) Merge(vs, ts, models[g * each], s * c.girls + g);
        var studio = new GameObject("Film studio (for the cards)").transform; studio.SetParent(home, false); studio.localPosition = new Vector3(0, -200, 0); var mid = new Vector3(c.girls * W / 2, Sides * H / 2, 0); Draw(studio, "Crowd film", vs, ts, new Bounds(mid, new Vector3(c.girls * W, Sides * H, 3)), mat(" film", "_FILM"));
        var rt = Save(new RenderTexture(c.girls * 128, Sides * 192, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear) { name = "crowd film", antiAliasing = 2, useMipMap = true, autoGenerateMips = true, filterMode = FilterMode.Trilinear, anisoLevel = 2, wrapMode = TextureWrapMode.Clamp }, Made + "/Meshes/crowd film.renderTexture");
        film = new GameObject("Film camera").AddComponent<Camera>(); film.transform.SetParent(studio, false); film.transform.localPosition = mid - Vector3.forward * 4; film.orthographic = true; film.orthographicSize = Sides * H / 2; film.nearClipPlane = .1f; film.farClipPlane = 8;
        film.clearFlags = CameraClearFlags.SolidColor; film.backgroundColor = Color.clear; film.allowHDR = false; film.useOcclusionCulling = false; film.cullingMask = 1; film.depth = -50; film.targetTexture = rt;
        var card = mat(" cards", "_CARD"); card.SetTexture("_Film", rt); vs.Clear(); ts.Clear(); foreach (int i in all) Merge(vs, ts, new Model { v = new[] { 0, 1, 2, 3 }.Select(k => new Vtx { p = place[i], u = Mathf.FloatToHalf(k & 1), v = Mathf.FloatToHalf(k >> 1), start = 0 }).ToArray(), t = new[] { 0, 2, 1, 1, 2, 3 } }, i); Draw(home, "Crowd cards", vs, ts, around(all), card);
        var close = new List<Renderer>(); var real = mat("", ""); int block = 0, tris = 0; foreach (var b in all.GroupBy(i => new Vector2Int(Mathf.FloorToInt(place[i].x / 7), Mathf.FloorToInt(place[i].z / 7)))) { vs.Clear(); ts.Clear(); foreach (int i in b) Merge(vs, ts, models[kind[i]], i); tris += ts.Count / 3; var r = Draw(home, "Crowd close " + block++, vs, ts, around(b), real); r.gameObject.SetActive(false); close.Add(r); }
        Log("crowd: " + all.Length + " people, " + block + " blocks for close up (" + tris + " triangles, only those around you are drawn)"); return close;
    }

    // ---------------------------------------------------------------- what you walk on and bump into
    static void Solid(Transform root)
    {
        var home = new GameObject("Walls and ramps (invisible)").transform; home.SetParent(root, false);
        Action<string, Vector3, Vector3> box = (n, at, size) => { var g = new GameObject(n); g.transform.SetParent(home, false); g.transform.localPosition = at; g.AddComponent<BoxCollider>().size = size; };
        // a slope from a to b, its top on the line between them
        Func<string, Vector3, Vector3, float, Transform> slope = (n, a, b, wide) => { var g = new GameObject(n); g.transform.SetParent(home, false); var d = b - a; var turn = Quaternion.LookRotation(d, Vector3.up); g.transform.localRotation = turn; g.transform.localPosition = (a + b) / 2 - turn * Vector3.up * .1f; g.AddComponent<BoxCollider>().size = new Vector3(wide, .2f, d.magnitude); return g.transform; };
        slope("Pit to terrace", new Vector3(0, -1.69f, 5.6f), new Vector3(0, -1.26f, 7.0f), 33);
        foreach (int s in new[] { -1, 1 })
        {
            slope("Steps 1", new Vector3(s * 10.15f, -1.28f, 13.9f), new Vector3(s * 10.15f, -.45f, 15.9f), 3); slope("Steps 2", new Vector3(s * 19.9f, -.47f, 25.4f), new Vector3(s * 19.9f, .37f, 27.4f), 3); slope("Steps 3", new Vector3(s * 19.7f, .35f, 31.3f), new Vector3(s * 19.7f, 1.18f, 33.3f), 2.4f);
            // up onto the stage, along its front: this one you can see
            var up = slope("Ramp to the stage", new Vector3(s * 2.6f, -1.68f, .5f), new Vector3(s * 7.4f, 0, .5f), 1.3f); var g = GameObject.CreatePrimitive(PrimitiveType.Cube); UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>()); g.name = "Ramp to the stage (seen)"; g.transform.SetParent(up, false); g.transform.localScale = up.GetComponent<BoxCollider>().size;
            box("Ramp landing", new Vector3(s * 7.9f, -.1f, .5f), new Vector3(1.2f, .2f, 1.3f)); var m = Asset("Ramp", "Fox/Set"); On(m, "_Lit", "_LIT", true); m.SetTexture("_MainTex", Tex("Stagetop_Base_Diff.png")); m.SetVector("_L0", new Vector4(Array.IndexOf(looks.lamps, "StageFront"), Array.IndexOf(looks.lamps, "ProsceniumMain_Left"), -1, -1)); m.SetFloat("_L1", -1); m.SetVector("_Ambient", new Vector4(.1f, .09f, .1f, 0)); m.SetVector("_Floor", new Vector4(.3f, .26f, .24f, 0)); EditorUtility.SetDirty(m); Plain(g.GetComponent<MeshRenderer>()).sharedMaterial = m;
            var land = UnityEngine.Object.Instantiate(g, home); land.name = "Ramp landing (seen)"; land.transform.localPosition = new Vector3(s * 7.9f, -.1f, .5f); land.transform.localRotation = Quaternion.identity; land.transform.localScale = new Vector3(1.2f, .2f, 1.3f);
            box("Side wall", new Vector3(s * 28.5f, 8, 15), new Vector3(1, 34, 70)); box("Stage side", new Vector3(s * 13.6f, 6, -8.5f), new Vector3(1, 16, 17));
        }
        box("Behind the stage", new Vector3(0, 8, -17), new Vector3(60, 34, 1)); box("Behind the hall", new Vector3(0, 11, 46.8f), new Vector3(60, 34, 1)); box("Lid", new Vector3(0, 24.2f, 15), new Vector3(60, 1, 70)); box("Under it all", new Vector3(0, -2.3f, 15), new Vector3(60, 1, 70));
        box("Balcony front", new Vector3(0, 7.6f, 12.9f), new Vector3(34, 1.6f, .3f));
    }

    // ---------------------------------------------------------------- buttons, and the light on players
#if UDONSHARP
    static bool Programs()
    {
        bool ready = true; foreach (var n in new[] { "FoxShow", "FoxButton", "FoxExtra" }) { string at = Home + "/" + n + ".asset"; if (AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(at)) continue; var a = ScriptableObject.CreateInstance<UdonSharpProgramAsset>(); a.sourceCsScript = AssetDatabase.LoadAssetAtPath<MonoScript>(Home + "/" + n + ".cs"); AssetDatabase.CreateAsset(a, at); ready = false; }
        if (!ready) { AssetDatabase.SaveAssets(); UdonSharpProgramAsset.CompileAllCsPrograms(true); } return ready;
    }
    static void Buttons(Transform root, Camera film, List<Renderer> close)
    {
        Func<string, Color[]> colour = n => { int x = looks.spots.Length * 2 + Array.IndexOf(looks.lamps, n) * 3 + 1; return Enumerable.Range(0, looks.rows).Select(r => { var c = cells[r * looks.width + x]; return new Color(c.x, c.y, c.z); }).ToArray(); };
        Func<Color[], Color[], float, float, Color[]> both = (a, b, k, least) => a.Zip(b, (x, y) => { var c = (x + y) * .5f * k; return new Color(Mathf.Min(1.2f, Mathf.Max(least, c.r)), Mathf.Min(1.2f, Mathf.Max(least, c.g)), Mathf.Min(1.2f, Mathf.Max(least, c.b))); }).ToArray();
        var show = new GameObject("Light show").AddUdonSharpComponent<FoxShow>(); show.transform.SetParent(root, false);
        show.now = now; show.table = table; show.mix = Asset("Mix", "Hidden/Fox/Mix"); show.mix.SetTexture("_Table", table); show.first = looks.looks.Select(l => l.first).ToArray(); show.count = looks.looks.Select(l => l.count).ToArray(); show.hold = looks.looks.SelectMany(l => l.hold).ToArray(); show.fade = looks.looks.SelectMany(l => l.fade).ToArray();
        show.names = looks.looks.Select(l => System.Text.RegularExpressions.Regex.Replace(System.Text.RegularExpressions.Regex.Replace(l.name.Replace("OVERRIDE_", ""), @"[\[\(].*?[\]\)]", ""), "[_ ]+", " ").Trim()).ToArray();
        var use = Enumerable.Range(0, looks.looks.Length).Where(i => !looks.looks[i].name.StartsWith("CharOnly") && !looks.looks[i].name.StartsWith("ALL_OFF") && !looks.looks[i].name.StartsWith("Single_Fade")).ToArray(); show.all = use; show.calm = use.Where(i => !looks.looks[i].strobe).ToArray();
        show.crowdColor = both(colour(idiot ? "Crowds_Light" : "Crowd_Light"), colour("Crowd_Left"), .7f, .12f); show.stageColor = both(colour(idiot ? "StageMainL" : "StageMain_Left_01"), colour(idiot ? "StageMainR" : "StageMain_Right_01"), .9f, 0); show.bandColor = both(colour("billiejoe_left"), colour("billiejoe_right"), .9f, .06f);

        var lights = new GameObject("Light on players").transform; lights.SetParent(root, false); int mask = LayerMask.GetMask("Default", "Interactive", "Player", "PlayerLocal", "MirrorReflection", "Pickup", "PickupNoEnvironment", "Walkthrough");
        Func<string, LightType, Vector3, Vector3, float, float, float, Light> lamp = (n, kind, at, to, range, angle, power) => { var l = new GameObject(n).AddComponent<Light>(); l.transform.SetParent(lights, false); l.transform.localPosition = at; l.transform.rotation = Quaternion.LookRotation(to - at); l.type = kind; l.range = range; l.spotAngle = angle; l.innerSpotAngle = angle * .6f; l.intensity = power; l.shadows = LightShadows.None; l.cullingMask = mask; l.lightmapBakeType = LightmapBakeType.Realtime; return l; };
        if (idiot) { show.bandLight = lamp("Front, on the band", LightType.Spot, new Vector3(0, 14, 24), new Vector3(0, 4, 5), 42, 52, 2.4f); show.stageLight = lamp("Behind the band", LightType.Point, new Vector3(0, 9, 1), Vector3.zero, 18, 0, 1.5f); show.crowdLight = lamp("From the stage, on the crowd", LightType.Spot, new Vector3(0, 13, 9), new Vector3(0, 1.5f, 34), 75, 115, 1.8f); }
        else { show.bandLight = lamp("Front, on the band", LightType.Spot, new Vector3(0, 11, 12), new Vector3(0, .5f, -4), 34, 58, 2.2f); show.stageLight = lamp("Behind the band", LightType.Point, new Vector3(0, 5.5f, -9.5f), Vector3.zero, 15, 0, 1.5f); show.crowdLight = lamp("From the stage, on the crowd", LightType.Spot, new Vector3(0, 10, 1), new Vector3(0, 0, 24), 60, 110, 1.6f); }

        var mat = Asset("Panel", "Fox/Panel"); mat.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(Panel));
        var spots = new GameObject("Places to go").transform; spots.SetParent(root, false); Func<string, Vector3, float, Transform> place = (n, at, yaw) => { var t = new GameObject(n).transform; t.SetParent(spots, false); t.localPosition = at; t.localRotation = Quaternion.Euler(0, yaw, 0); return t; };
        var go = new[] { place("Stage", new Vector3(0, .05f, -3.2f), 0), place("Pit", new Vector3(0, -1.2f, 11.5f), 180), place("Balcony", new Vector3(4, 10.5f, 28), 188) }; if (idiot) go = new[] { place("Stage", new Vector3(0, 3.05f, 7), 0), place("Runway", new Vector3(0, 3.05f, 14.5f), 0), place("Sound tower", new Vector3(0, 7.05f, 45), 180) };
        var mirror = GameObject.CreatePrimitive(PrimitiveType.Quad); mirror.name = "Mirror"; mirror.transform.SetParent(root, false); mirror.transform.localPosition = idiot ? new Vector3(-6.2f, 3.1f, 42.7f) : new Vector3(-7.2f, 2.75f, 42.7f); mirror.transform.localScale = new Vector3(5, 3, 1); UnityEngine.Object.DestroyImmediate(mirror.GetComponent<Collider>()); mirror.layer = LayerMask.NameToLayer("Water");
        var glass = AppDomain.CurrentDomain.GetAssemblies().Select(a => a.GetType("VRC.SDK3.Components.VRCMirrorReflection")).FirstOrDefault(t => t != null); if (glass != null) { var c = mirror.AddComponent(glass); var so = new SerializedObject(c); var lay = so.FindProperty("m_ReflectLayers"); if (lay != null) lay.intValue = ~(LayerMask.GetMask("UI", "Water", "PlayerLocal", "UiMenu")); so.ApplyModifiedPropertiesWithoutUndo(); } else Log("VRChat's mirror wasn't found");
        var mm = AssetDatabase.FindAssets("VRCMirror t:Prefab").Select(AssetDatabase.GUIDToAssetPath).Select(AssetDatabase.LoadAssetAtPath<GameObject>).Select(p => p.GetComponentInChildren<MeshRenderer>()).FirstOrDefault(r => r && r.sharedMaterial); if (mm) mirror.GetComponent<MeshRenderer>().sharedMaterial = mm.sharedMaterial; else { var ms = Shader.Find("FX/MirrorReflection"); if (ms) { var x = new Material(ms); mirror.GetComponent<MeshRenderer>().sharedMaterial = Save(x, Made + "/Materials/Mirror.mat"); } else Log("no mirror material found"); } Plain(mirror.GetComponent<MeshRenderer>()); mirror.SetActive(false); show.mirror = mirror;

        show.film = film; show.filmPicture = film.targetTexture; show.closeUps = close.Select(r => r.gameObject).ToArray(); show.closeAt = close.Select(r => r.GetComponent<MeshFilter>().sharedMesh.bounds.center).ToArray(); show.crowdAll = new[] { root.Find("Crowd/Crowd cards").gameObject, root.Find("Crowd/Film studio (for the cards)/Crowd film").gameObject };
        var desk = new GameObject("Buttons").transform; desk.SetParent(root, false); desk.localPosition = idiot ? new Vector3(0, 3.32f, 42.72f) : new Vector3(0, 2.75f, 42.72f); desk.localRotation = Quaternion.identity;
        Func<string, int, float, float, float, float, MeshRenderer> quad = (n, cell, x, y, w, h) =>
        {
            string mp = Made + "/Meshes/Button " + cell + ".asset"; var me = AssetDatabase.LoadAssetAtPath<Mesh>(mp); if (!me) { me = new Mesh { name = "Button " + cell }; me.vertices = new[] { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(-.5f, .5f), new Vector3(.5f, .5f) }; float u0 = cell % 4 * .25f, v0 = 1 - .125f * (cell / 4 + 1); me.uv = new[] { new Vector2(u0, v0), new Vector2(u0 + .25f, v0), new Vector2(u0, v0 + .125f), new Vector2(u0 + .25f, v0 + .125f) }; me.triangles = new[] { 0, 2, 1, 1, 2, 3 }; me.RecalculateNormals(); Save(me, mp); }
            var g = new GameObject(n); g.transform.SetParent(desk, false); g.transform.localPosition = new Vector3(x, y, n == "Board" ? .02f : 0); g.transform.localScale = new Vector3(w, h, 1); g.AddComponent<MeshFilter>().sharedMesh = me; var r = (MeshRenderer)Plain(g.AddComponent<MeshRenderer>()); r.sharedMaterial = mat;
            return r;
        };
        var plate = quad("Board", 23, 0, 0, 4.1f, idiot ? 2.95f : 2.35f); int cells_ = 0; if (idiot) { var pm = Asset("Plate", "Fox/Panel"); var dark = AssetDatabase.LoadAssetAtPath<Texture2D>(Made + "/plate.asset"); if (!dark) { dark = new Texture2D(4, 4, TextureFormat.RGBA32, false) { name = "plate" }; dark.SetPixels32(Enumerable.Repeat(new Color32(14, 13, 14, 255), 16).ToArray()); dark.Apply(); AssetDatabase.CreateAsset(dark, Made + "/plate.asset"); } pm.SetTexture("_MainTex", dark); EditorUtility.SetDirty(pm); plate.sharedMaterial = pm; }
        UdonSharpBehaviour aim = show;
        Func<string, string, int, float, float, string, Transform, MeshRenderer> button = (n, press, cell, x, y, hint, to) =>
        {
            var r = quad(n, cell, x, y, .74f, .37f); var b = r.gameObject.AddComponent<BoxCollider>(); b.size = new Vector3(1, 1, .06f); b.isTrigger = true; var u = r.gameObject.AddUdonSharpComponent<FoxButton>(); u.show = aim; u.press = press; u.to = to; UdonSharpEditorUtility.CopyProxyToUdon(u); var ub = UdonSharpEditorUtility.GetBackingUdonBehaviour(u); ub.InteractionText = hint; EditorUtility.SetDirty(ub); cells_++; return r;
        };
        float[] xs = { -1.58f, -.79f, 0, .79f, 1.58f };
        if (idiot) { Idiot(root, show, quad, button, x => aim = x, go, xs); } else {
        quad("For everybody", 20, -1.58f, .98f, .74f, .3f); show.autoFace = button("Auto show", "Auto", 0, xs[0], .68f, "The show changes by itself", null); show.nextFace = button("Next look", "Next", 2, xs[1], .68f, "Another look", null); show.houseFace = button("House lights", "House", 3, xs[2], .68f, "House lights", null); show.strobeFace = button("Strobes", "Strobes", 5, xs[3], .68f, "Flashing lights on or off", null); show.moodFace = button("Mood", "Mood", 8, xs[4], .68f, "What the crowd does", null);
        quad("Just for you", 21, -1.58f, .28f, .74f, .3f); show.crowdFace = button("Crowd", "Crowd", 10, xs[0], -.02f, "Where the crowd stands", null); show.beamFace = button("Beams", "Beams", 13, xs[1], -.02f, "Light beams", null); show.mirrorFace = button("Mirror", "Mirror", 15, xs[2], -.02f, "Mirror", null);
        quad("Go to", 22, -1.58f, -.42f, .74f, .3f); button("To the stage", "", 17, xs[0], -.72f, "Go to the stage", go[0]); button("To the pit", "", 18, xs[1], -.72f, "Go to the pit", go[1]); button("To the balcony", "", 19, xs[2], -.72f, "Go to the balcony", go[2]);
        }
        var canvas = new GameObject("Look's name").AddComponent<Canvas>(); canvas.renderMode = RenderMode.WorldSpace; var ct = (RectTransform)canvas.transform; ct.SetParent(desk, false); ct.sizeDelta = new Vector2(1500, 160); ct.localScale = Vector3.one * .001f; ct.localPosition = idiot ? new Vector3(0, -1.24f, -.01f) : new Vector3(1.15f, -.05f, -.01f);
        var text = new GameObject("Text").AddComponent<UnityEngine.UI.Text>(); text.transform.SetParent(ct, false); ((RectTransform)text.transform).sizeDelta = new Vector2(1500, 160); text.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"); text.fontSize = 90; text.fontStyle = FontStyle.Bold; text.alignment = TextAnchor.MiddleCenter; text.horizontalOverflow = HorizontalWrapMode.Wrap; text.resizeTextForBestFit = true; text.resizeTextMinSize = 30; text.resizeTextMaxSize = 90; text.color = new Color(.9f, .1f, .13f); text.text = idiot ? "Warm Red White" : "Patriot Static"; show.title = text;
        UdonSharpEditorUtility.CopyProxyToUdon(show); Log(cells_ + " buttons, " + show.calm.Length + " calm looks, " + show.all.Length + " with the strobes");
    }
#else
    static void Buttons(Transform root, Camera film, List<Renderer> close) { Log("UdonSharp isn't in this project, so there are no buttons"); }
#endif
}
