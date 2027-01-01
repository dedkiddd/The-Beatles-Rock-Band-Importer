// Builds a Beatles: Rock Band venue for a VRChat world out of what unity_world.py exported.
// TBRB > Worlds > Build <venue>. The set is lit by its own materials (TBRB/Set), so the scene has no Unity lights at all.
// Avatars get the game's band and crowd lighting from light probes.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

public static class TBRBWorldBuilder
{
    [Serializable] public class GLight { public string name, tex; public int type; public float[] pos, color, dark, dir, right, up; public float range, fall, top, bottom; }
    [Serializable] public class GMat { public string name, env, diffuse, normal, specularMap, emissive; public string[] game; public bool baked, reflects, lit, cull, rimAlways, perPixel, mixed, dry, repeat, slides, moves, back, propCube; public int order; public float drift, driftY, bright, dim = 1; public float[] ambient, ambientDark, specular, rim, tiling, glowColor; public GLight[] lights; public int blend; public float power, rimPower, deNormal, cut; }
    [Serializable] public class Part { public string name, room; public int tris; }
    [Serializable] public class Lamp { public string name, lens; public float[] pos, dir, color, dark; public float length, top, bottom, size, offset; }
    [Serializable] public class PLight { public float[] color, dir; }
    [Serializable] public class Person { public string name; public float[] ambient; public PLight[] lights; }
    [Serializable] public class Spot { public string name; public float[] pos, dir; }
    [Serializable] public class Setup { public Spot[] spots; }
    [Serializable] public class Crowd { public string name; public float mood = 1; public int people, girls; public Row[] moves; public float[] ambient, ambientDark, color, dark, dir, near; public float nearRange, nearFall; public GLight[] omni; }
    [Serializable] public class Row { public int start, length; }
    [Serializable] public class Look { public string name; public float[] r, g, b; }
    [Serializable] public class Curve { public string name; public float[] at; }
    [Serializable] public class Flare { public float[] pos, size, color, dir; public string tex; public float tight; }
    [Serializable] public class Column { public string name; public float[] pos, dir, color; public float length, width, widens; }
    [Serializable] public class Sky { public string name, tex; public bool bird, puff; public float tall; public float[] color2; public int blend; public float[] color, middle, rows; }
    [Serializable] public class SolidBox { public int piece; public string name; public float[] pos, up, side, size; }
    [Serializable] public class MovedLamp { public string name; public float[] pos, range, color; }
    [Serializable] public class BandLamp { public string name; public float[] pos, color, dir, right, up; public float range, fall, top, bottom, length; }
    [Serializable] public class FilmLook { public GLight[] sides, points; public string name, scene, lamp; public float[] pos, color, dir, right, up; public float range, fall, top, bottom, lens, away; }
    [Serializable] public class Manifest { public string light, lightDark; public string[] lookNames; public FilmLook[] films; public BandLamp[] spots; public int layouts; public SolidBox[] solids; public MovedLamp[] moved; public Setup[] bands; public bool measured; public string fog; public Sky[] sky; public string cube2; public int cube2Size, cube2Mips; public Curve[] slides; public int slideFrames, moveWidth, moveFrames; public float slideSeconds; public Flare[] flares; public float[] flashes; public string flashTex; public Column[] columns; public bool filmed; public Crowd[] crowds; public Look[] looks; public int cubeSize, cubeMips; public string cube, venue, lensTex, lensTex01; public GMat[] materials; public Part[] parts; public Lamp[] lamps; public Person[] people; public Setup[] setups; }

    public const string Home = "Assets/TBRB Worlds";
    // the switches need UdonSharp: Editor/TBRBWorldShow.cs adds them when it's there
    public class Built { public string dir; public Manifest man; public Transform root; public Camera main, film; public GameObject[] looks; public Pose? switches; public GameObject world; public List<Renderer> real = new List<Renderer>(); public List<Vector3> crew = new List<Vector3>(); }
    // what's different about each venue: where players arrive, where the switches go, and the picture the camera starts with
    public class Venue { public Vector3 spawn, eye; public float eyeTurn, beams, turn = 180, face = -90, eyeYaw = 180; public bool smoky, beamsStay; public Vector3 switches; }
    public static Venue For(string venue)
    {
        if (venue == "shea") return new Venue { spawn = new Vector3(0, -1.55f, 24), eye = new Vector3(0, .1f, 28), eyeTurn = -4, switches = Defaults[2], beams = 2.65f };
        if (venue == "cavern") return new Venue { spawn = new Vector3(18.2f, 5.15f, 13.2f), eye = new Vector3(1.9f, .75f, 7.5f), eyeTurn = 2, switches = Defaults[6], face = 180, turn = 270, beams = .83f, smoky = true };
        if (venue == "abbeyroad01") return new Venue { spawn = new Vector3(-21.4f, 3.58f, -4.26f), eye = new Vector3(5.6f, 2.1f, -4.6f), eyeTurn = 4, switches = Defaults[10], face = 180, turn = 90, eyeYaw = -62 };
        if (venue == "rooftop") return new Venue { spawn = new Vector3(3.4f, .05f, -1.2f), eye = new Vector3(1.2f, 1.7f, 4.6f), eyeTurn = 3, switches = Defaults[3], face = 90 };
        if (venue == "abc") return new Venue { beamsStay = true, spawn = new Vector3(0, -1.22f, 3.8f), eye = new Vector3(0, .6f, 5.5f), eyeTurn = -9, switches = Defaults[11], face = 180 };
        return new Venue { spawn = new Vector3(0, .05f, 8.2f), eye = new Vector3(0, 1.6f, 9.5f), eyeTurn = 3, switches = Defaults[0] };
    }
    public static Action<Built> After; static Built built; public static Func<bool> Ready;      // false while the switches' scripts are new here and still compiling
    public static StringBuilder log = new StringBuilder();
    public static Action<string> Step = s => { };                         // told what's about to happen, so a crash can be traced
    public static void Log(string s) { log.AppendLine(s); }
    public static Vector3 V(float[] a) { return new Vector3(a[0], a[1], a[2]); }
    static Color C(float[] a, float w = 1) { return new Color(a[0], a[1], a[2], w); }

    [MenuItem("TBRB/Worlds/Build Ed Sullivan")]
    static void Menu() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { Build("sullivan"); Debug.Log(log); } }

    [MenuItem("TBRB/Worlds/Build Shea Stadium")]
    static void MenuShea() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { Build("shea"); Debug.Log(log); } }

    [MenuItem("TBRB/Worlds/Build Rooftop")]
    static void MenuRoof() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { Build("rooftop"); Debug.Log(log); } }

    [MenuItem("TBRB/Worlds/Build Cavern Club")]
    static void MenuCavern() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { Build("cavern"); Debug.Log(log); } }

    [MenuItem("TBRB/Worlds/Build Abbey Road, Studio Two")]
    static void MenuAbbey() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { Build("abbeyroad01"); Debug.Log(log); } }

    [MenuItem("TBRB/Worlds/Build ABC Cinema, Manchester")]
    static void MenuAbc() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { Build("abc"); Debug.Log(log); } }

    [MenuItem("TBRB/Worlds/Refresh Lights (after moving the set)")]
    static void Refresh()
    {
        foreach (var t in SceneManager.GetActiveScene().GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<Transform>(true)).Where(t => t.name.EndsWith(" set")))
        {
            string dir = Home + "/" + t.name.Substring(0, t.name.Length - 4); if (!File.Exists(dir + "/manifest.json")) continue;
            foreach (var m in Read(dir).materials) { var mat = AssetDatabase.LoadAssetAtPath<Material>(dir + "/Materials/" + m.name + ".mat"); if (mat) Lights(mat, m, dir, t.localToWorldMatrix); }
            var man = Read(dir); foreach (var r in t.GetComponentsInChildren<Renderer>(true)) foreach (var m in r.sharedMaterials) if (m && m.IsKeywordEnabled("_AIR")) InAir(m, man, t.localToWorldMatrix);
        }
        AssetDatabase.SaveAssets();
    }

    public const int First = 1;                                          // the layout Abbey Road starts in, counted from 0: 66-68
    public static Manifest Read(string dir)
    {
        var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
        // lamps the game moves with the furniture stand where the first layout has them
        foreach (var l in man.materials.SelectMany(m => m.lights)) { var v = man.moved == null ? null : man.moved.FirstOrDefault(x => x.name == l.name); if (v == null) continue; float dim = l.dark[0] / Mathf.Max(l.color[0], .001f); l.pos = v.pos.Skip(First * 3).Take(3).ToArray(); l.color = v.color.Skip(First * 3).Take(3).ToArray(); l.dark = l.color.Select(c => c * dim).ToArray(); l.range = v.range[First]; }
        return man;
    }
    // where every piece stands in every layout, in the set's own space
    public static Matrix4x4[] Stands(string dir, Manifest man)
    {
        var raw = File.ReadAllBytes(Path.GetFullPath(dir + "/layouts.bytes")); var all = new Matrix4x4[man.moveWidth / 3 * man.layouts];
        for (int i = 0; i < all.Length; i++) { all[i] = Matrix4x4.identity; for (int r = 0; r < 3; r++) for (int c = 0; c < 4; c++) all[i][r, c] = BitConverter.ToSingle(raw, (i * 12 + r * 4 + c) * 4); }
        return all;
    }

    public static void Build(string venue)
    {
        log.Length = 0; spaces.Clear(); MovingLight = false; string dir = Home + "/" + venue; var man = Read(dir);
        if (Ready != null && !Ready()) { Log("First time here: Unity is compiling the switches. Nothing was built yet: build once more in a moment"); return; }
        foreach (var d in new[] { "Materials", "Meshes" }) if (!AssetDatabase.IsValidFolder(dir + "/" + d)) AssetDatabase.CreateFolder(dir, d);
        built = new Built { dir = dir, man = man }; Step("what was changed by hand"); Kept.Clear(); foreach (var d in new[] { dir }.Concat(AssetDatabase.IsValidFolder(dir + "/spaces") ? AssetDatabase.GetSubFolders(dir + "/spaces") : new string[0])) ByHand(d); var V_ = For(venue); Textures(dir, man); Cube(dir, man); Curves(dir, man);
        ModelIn(dir);

        // Building again swaps only the set. The rest of the scene stays: the VRCWorld with its world ID, the camera, anything added by hand
        // the open scene, if the set is in it (the owner may have saved it under another name, with its world ID). If not, one of its own
        var here = SceneManager.GetActiveScene(); string path = !string.IsNullOrEmpty(here.path) && here.GetRootGameObjects().Any(g => g.name == venue + " set") ? here.path : dir + "/" + venue + "_test.unity"; Pose? put = null; Scene scene; Transform root = null; bool again = File.Exists(Path.GetFullPath(path));
        if (again)
        {
            Step("open the scene"); scene = SceneManager.GetActiveScene().path == path ? SceneManager.GetActiveScene() : EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
            foreach (var g in scene.GetRootGameObjects().Where(g => g.name == venue + " set").ToArray())
            {
                // switches somebody dragged to a better place stay there
                var w = g.transform.Find("Switches"); if (w && Defaults.All(d => Vector3.Distance(d, w.localPosition) > .02f)) put = new Pose(w.localPosition, w.localRotation);
                // the object itself stays, emptied: a script of somebody's own may point at it (the rooftop's culling zone does)
                if (root) { UnityEngine.Object.DestroyImmediate(g); continue; } root = g.transform; for (int i = root.childCount - 1; i >= 0; i--) UnityEngine.Object.DestroyImmediate(root.GetChild(i).gameObject);
            }
        }
        else { Step("new scene"); scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); }
        if (!root) root = new GameObject(venue + " set").transform;
        var set = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/set.fbx"));
        PrefabUtility.UnpackPrefabInstance(set, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
        var mats = man.materials.ToDictionary(m => m.name, m => Make(dir, m, root.localToWorldMatrix));
        var rooms = new Dictionary<string, Transform>();
        foreach (var r in set.GetComponentsInChildren<MeshRenderer>(true))
        {
            int at = r.name.IndexOf(" - "); string room = at < 0 ? "Stage" : r.name.Substring(0, at), mn = at < 0 ? r.name : r.name.Substring(at + 3);
            Transform p; if (!rooms.TryGetValue(room, out p)) { p = new GameObject(room).transform; p.SetParent(root, false); rooms[room] = p; }
            r.transform.SetParent(p, true); r.name = mn;
            Material m; if (!mats.TryGetValue(mn, out m)) { Log("MISSING material " + mn); continue; }
            r.sharedMaterial = m; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off;
            if (man.layouts > 0) r.transform.name = mn; var g_ = man.materials.First(x => x.name == mn);
            if (man.layouts > 0 && g_.moves)
            {
                // it can be anywhere in the room, so Unity mustn't think it's out of the picture
                var f = r.GetComponent<MeshFilter>(); var big = UnityEngine.Object.Instantiate(f.sharedMesh); big.name = mn; big.bounds = new Bounds(Vector3.zero, Vector3.one * 60); f.sharedMesh = Save(big, dir + "/Meshes/" + mn + ".asset");
            }
 GameObjectUtility.SetStaticEditorFlags(r.gameObject, g_.moves || g_.back ? 0 : StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccludeeStatic | StaticEditorFlags.OccluderStatic);
            if (!g_.moves && !g_.back && !g_.slides && !NotSolid.Any(mn.StartsWith) && !(venue == "abc" && Soft.Any(mn.StartsWith)) && !(venue == "cavern" && mn.StartsWith("stairs_"))) r.gameObject.AddComponent<MeshCollider>();       // everything but cables on the floor and painted people
        }
        UnityEngine.Object.DestroyImmediate(set);
        foreach (var hidden in new[] { "Control room", "TV shop", "Hallway", "Street", "Intro" }) { Transform t; if (rooms.TryGetValue(hidden, out t)) t.gameObject.SetActive(false); }    // the rooms only the intro uses
        var hall = new[] { "Stage", "Stadium", "Rooftop", "Studio" }.Where(rooms.ContainsKey).Select(x => rooms[x]).First(); Lamps(dir, man, hall, V_); Flares(dir, man, hall); built.root = root;
        foreach (var c in man.crowds ?? new Crowd[0]) People(dir, c, root);
        foreach (var s in man.sky ?? new Sky[0]) Air(dir, s, hall);
        var marks = new GameObject("Band spots").transform; marks.SetParent(root, false);
        foreach (var s in (man.layouts > 0 ? man.bands[First] : man.setups[0]).spots) if (!s.name.Contains("mic") && !s.name.Contains("km54")) { var t = new GameObject(s.name).transform; t.SetParent(marks, false); t.localPosition = V(s.pos); t.localRotation = Quaternion.LookRotation(V(s.dir)); }

        RenderSettings.skybox = null; RenderSettings.ambientMode = AmbientMode.Flat; RenderSettings.ambientLight = Color.black; RenderSettings.fog = false;
        RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom; RenderSettings.reflectionIntensity = 0;
        var had = scene.GetRootGameObjects().FirstOrDefault(g => g.GetComponentsInChildren<Component>(true).Any(c => c && c.GetType().Name == "VRCSceneDescriptor"));
        var world = AssetDatabase.FindAssets("VRCWorld t:Prefab").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("/VRCWorld.prefab"));
        if (had) { built.world = had; if (venue == "abbeyroad01" && Vector3.Distance(had.transform.position, new Vector3(-8.6f, .05f, -3.6f)) < .03f) had.transform.SetPositionAndRotation(V_.spawn, Quaternion.Euler(0, V_.turn, 0)); }      // people used to arrive down in the studio
        else if (world != null) { built.world = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(world)); built.world.transform.SetPositionAndRotation(V_.spawn, Quaternion.Euler(0, V_.turn, 0)); }
        else Log("VRChat's VRCWorld prefab wasn't found: add it by hand");
        var cam = scene.GetRootGameObjects().Where(g => g.CompareTag("MainCamera")).Select(g => g.GetComponent<Camera>()).FirstOrDefault(c => c);
        if (!cam) { cam = new GameObject("Main Camera") { tag = "MainCamera" }.AddComponent<Camera>(); cam.transform.position = V_.eye; cam.transform.rotation = Quaternion.Euler(V_.eyeTurn, V_.eyeYaw, 0); cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.black; cam.nearClipPlane = .05f; cam.fieldOfView = 60; }

        if (venue == "abbeyroad01") BackRoom(dir, root);
        Solid(man, root);
        built.main = cam; built.switches = put; cam.allowHDR = false; built.looks = Looks(dir, man, root); Step("switches"); if (After != null) After(built); else Log("no switches: UdonSharp isn't here");
        Remember(); EditorSceneManager.SaveScene(scene, path);
        Probes(man, root); Step("save"); EditorSceneManager.SaveScene(scene, path);
        int n = root.GetComponentsInChildren<MeshRenderer>().Length;
        Log(venue + ": " + n + " objects showing, " + root.GetComponentsInChildren<MeshRenderer>().Select(x => x.sharedMaterial).Distinct().Count() + " materials, " + root.GetComponentsInChildren<MeshFilter>().Sum(f => (long)f.sharedMesh.GetIndexCount(0) / 3) + " triangles, " + UnityEngine.Object.FindObjectsOfType<Light>().Length + " Unity lights");
    }

    // ---- What somebody changed on a material by hand stays through every build. After a build each material is copied to _made~, as it was made.
    // The next build looks for what's different from that copy, and puts it back at the end
    class Change { public string mat, prop; public Texture tex; public Vector4 v; public Vector2 scale, offset; public int kind; }
    static readonly List<Change> Kept = new List<Change>();
    static readonly string[] Pictures = { "_MainTex", "_BumpMap", "_SpecMap", "_GlowMap", "_Cube" }, Colours = { "_Shine", "_Rim", "_Ambient", "_AmbientDark", "_GlowTint", "_DarkTint" }, Numbers = { "_Power", "_RimPower", "_RimAlways", "_DeNormal", "_Bright", "_Reflect", "_ReflectAmount", "_CornerReflect", "_Cull", "_CutAt", "_Over" };
    static void ByHand(string dir)
    {
        if (!AssetDatabase.IsValidFolder(dir + "/Materials")) return; string made = Path.GetFullPath(dir) + "/_made~"; const string Temp = Home + "/_old"; if (!AssetDatabase.IsValidFolder(Temp)) AssetDatabase.CreateFolder(Home, "_old");
        foreach (var id in AssetDatabase.FindAssets("t:Material", new[] { dir + "/Materials" }))
        {
            string p = AssetDatabase.GUIDToAssetPath(id); var m = AssetDatabase.LoadAssetAtPath<Material>(p); if (!m || m.shader.name != "TBRB/Set") continue; string was = made + "/" + Path.GetFileName(p); Material old = null; string temp = Temp + "/" + Path.GetFileName(p);
            if (File.Exists(was)) { File.Copy(was, Path.GetFullPath(temp), true); AssetDatabase.ImportAsset(temp, ImportAssetOptions.ForceSynchronousImport); old = AssetDatabase.LoadAssetAtPath<Material>(temp); }
            int n = Kept.Count;
            foreach (var x in Pictures)
            {
                var t = m.GetTexture(x); string from = t ? AssetDatabase.GetAssetPath(t) : "";
                // no copy yet: a picture from somewhere else can only have been put there by hand
                if (old ? t != old.GetTexture(x) || (m.GetTextureScale(x) - old.GetTextureScale(x)).sqrMagnitude > 1e-8f || (m.GetTextureOffset(x) - old.GetTextureOffset(x)).sqrMagnitude > 1e-8f : from != "" && !from.StartsWith(Home)) Kept.Add(new Change { mat = p, prop = x, kind = 0, tex = t, scale = m.GetTextureScale(x), offset = m.GetTextureOffset(x) });
            }
            if (old)
            {
                foreach (var x in Colours) if ((m.GetVector(x) - old.GetVector(x)).sqrMagnitude > 1e-7f) Kept.Add(new Change { mat = p, prop = x, kind = 1, v = m.GetVector(x) });
                foreach (var x in Numbers) if (Mathf.Abs(m.GetFloat(x) - old.GetFloat(x)) > 1e-4f) Kept.Add(new Change { mat = p, prop = x, kind = 2, v = new Vector4(m.GetFloat(x), 0) });
                AssetDatabase.DeleteAsset(temp);
            }
            if (Kept.Count > n) Log("changed by hand and kept: " + Path.GetFileNameWithoutExtension(p) + " (" + string.Join(", ", Kept.Skip(n).Select(c => c.prop + (c.tex ? " " + c.tex.name : ""))) + ")");
        }
        AssetDatabase.DeleteAsset(Temp);
    }
    static void Remember()
    {
        AssetDatabase.SaveAssets(); foreach (var dir in new[] { built.dir }.Concat(spaces.Select(s => s.dir)))
        {
            string made = Path.GetFullPath(dir) + "/_made~"; Directory.CreateDirectory(made); foreach (var f in Directory.GetFiles(Path.GetFullPath(dir) + "/Materials", "*.mat")) File.Copy(f, made + "/" + Path.GetFileName(f), true);
        }
        foreach (var c in Kept)
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(c.mat); if (!m) continue;
            if (c.kind == 0) { m.SetTexture(c.prop, c.tex); m.SetTextureScale(c.prop, c.scale); m.SetTextureOffset(c.prop, c.offset); if (c.prop == "_BumpMap") { if (c.tex) m.EnableKeyword("_BUMP"); else m.DisableKeyword("_BUMP"); } }
            else if (c.kind == 1) m.SetVector(c.prop, c.v); else { m.SetFloat(c.prop, c.v.x); if (c.prop == "_Reflect") { if (c.v.x > .5f) m.EnableKeyword("_REFLECT"); else m.DisableKeyword("_REFLECT"); } }
            EditorUtility.SetDirty(m);
        }
        AssetDatabase.SaveAssets();
    }

    /// the beam of one Beatle's spotlight, with the bright round it makes in the air at the lamp
    public static GameObject Beam(Space_ s, BandLamp l) { var home = new GameObject("Spotlight " + l.name).transform; home.SetParent(s.root, false); Beams(s.dir, s.man, home, For(""), new[] { new Lamp { name = l.name, pos = l.pos, dir = l.dir, length = l.length, top = l.top, bottom = l.bottom, color = new[] { .8f, .8f, .8f } } }, "beam " + l.name); return home.gameObject; }

    static void ModelIn(string dir)
    {
        var mi = (ModelImporter)AssetImporter.GetAtPath(dir + "/set.fbx");
        mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.importCameras = mi.importLights = mi.importBlendShapes = false;
        mi.importNormals = ModelImporterNormals.Import; mi.importTangents = ModelImporterTangents.CalculateMikk; mi.isReadable = false; mi.meshCompression = ModelImporterMeshCompression.Off;
        if (EditorUtility.IsDirty(mi) || mi.materialImportMode != ModelImporterMaterialImportMode.None || AssetDatabase.WriteImportSettingsIfDirty(dir + "/set.fbx")) mi.SaveAndReimport();
    }

    /// one of the game's performance spaces, standing somewhere in another set. Only its things: no spawn, no switches
    public class Space_ { public string dir; public Manifest man; public Transform root; }
    public static List<Space_> spaces = new List<Space_>();
    public static Space_ Space(string dir, Transform parent, Vector3 at)
    {
        Step(dir); var keep = built; var man = Read(dir); foreach (var d in new[] { "Materials", "Meshes" }) if (!AssetDatabase.IsValidFolder(dir + "/" + d)) AssetDatabase.CreateFolder(dir, d);
        built = new Built { dir = dir, man = man }; Textures(dir, man); Cube(dir, man); Curves(dir, man); ModelIn(dir); var root = new GameObject(man.venue).transform; root.SetParent(parent, false); root.localPosition = at;
        var set = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/set.fbx")); PrefabUtility.UnpackPrefabInstance(set, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction); set.transform.SetParent(root, false);
        var mats = man.materials.ToDictionary(m => m.name, m => Make(dir, m, root.localToWorldMatrix)); var rooms = new Dictionary<string, Transform>();
        foreach (var r in set.GetComponentsInChildren<MeshRenderer>(true))
        {
            int cut = r.name.IndexOf(" - "); string room = cut < 0 ? "Stage" : r.name.Substring(0, cut), mn = cut < 0 ? r.name : r.name.Substring(cut + 3); Transform p; if (!rooms.TryGetValue(room, out p)) { p = new GameObject(room).transform; p.SetParent(root, false); rooms[room] = p; }
            r.transform.SetParent(p, true); r.name = mn; Material m; if (!mats.TryGetValue(mn, out m)) { Log("MISSING material " + mn); continue; }
            r.sharedMaterial = m; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; bool look = room.StartsWith("Look ") || room == "Mics";       // mics have to be walked up to
            GameObjectUtility.SetStaticEditorFlags(r.gameObject, look ? 0 : StaticEditorFlags.BatchingStatic); if (!look && !new[] { "curtains_", "stage_curtain", "render_curtain", "cables", "shadow", "orig_shadow", "flag_cable", "banner_pole_shadow", "platform_shadow", "curtains_bottom", "curtains_nopix", "studio_ceiling" }.Any(mn.StartsWith)) r.gameObject.AddComponent<MeshCollider>();
        }
        UnityEngine.Object.DestroyImmediate(set); Lamps(dir, man, rooms["Stage"], For("")); Flares(dir, man, rooms["Stage"]); built = keep; var made = new Space_ { dir = dir, man = man, root = root }; spaces.Add(made); return made;
    }

    static void Textures(string dir, Manifest man)
    {
        var normals = new HashSet<string>(man.materials.Select(m => m.normal).Where(x => !string.IsNullOrEmpty(x)));
        var clamp = new HashSet<string>(man.materials.SelectMany(m => m.lights).Select(l => l.tex).Where(x => !string.IsNullOrEmpty(x))); foreach (var m in man.materials) if (!m.repeat && !string.IsNullOrEmpty(m.diffuse)) clamp.Add(m.diffuse); foreach (var l in new[] { man.light, man.lightDark }) if (!string.IsNullOrEmpty(l)) clamp.Add(l);
        foreach (var g in AssetDatabase.FindAssets("t:Texture2D", new[] { dir + "/Textures" }))
        {
            string p = AssetDatabase.GUIDToAssetPath(g), f = Path.GetFileName(p); var ti = AssetImporter.GetAtPath(p) as TextureImporter; if (ti == null) continue; bool nm = normals.Contains(f);
            // the shader works in display colours, so pictures come in as they are
            ti.textureType = nm ? TextureImporterType.NormalMap : TextureImporterType.Default; if (!nm) ti.sRGBTexture = false;
            ti.mipmapEnabled = ti.streamingMipmaps = f != man.light && f != man.lightDark; ti.anisoLevel = 4; ti.wrapMode = clamp.Contains(f) ? TextureWrapMode.Clamp : TextureWrapMode.Repeat; ti.alphaIsTransparency = false; ti.textureCompression = TextureImporterCompression.CompressedHQ;
            var holes = man.materials.FirstOrDefault(m => m.cut > 0 && m.diffuse == f); ti.mipMapsPreserveCoverage = holes != null; if (holes != null) ti.alphaTestReferenceValue = holes.cut;
            if (AssetDatabase.WriteImportSettingsIfDirty(p)) ti.SaveAndReimport();
        }
    }
    static readonly string[] NotSolid = { "stage_wires", "chords", "cloud", "bird", "rope", "lights_ring", "flare", "riser_shadow", "standing_crowd", "cop_group", "banners", "spotlight_wire", "wires_", "oc_", "oriental_rug", "soundwall_shadow", "clutter", "lightpole", "electrical", "window_", "soundwalls_glass_control_room" };      // the last one: the user wants to be able to go through the control room's window

    static readonly string[] Soft = { "seat_velvet", "curtain_", "drape_", "black", "cables", "beans", "cove_glow", "wall_glow", "port_glow", "foot_", "exit_sign", "gear_shadow", "gold_line", "fretwork", "door", "brass", "ceiling_", "steps" };      // the ABC Cinema: cloth, lamps and seats. What's behind them has boxes of its own

    // the slide of the painted crowds and the shake of the banners, as little pictures the shader reads
    static void Curves(string dir, Manifest man)
    {
        if (man.slides != null && man.slides.Length > 0)
        {
            var t = new Texture2D(man.slideFrames, man.slides.Length, TextureFormat.RFloat, false, true) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp, name = "slides" };
            t.SetPixelData(man.slides.SelectMany(c => c.at).ToArray(), 0); t.Apply(false, false); Save(t, dir + "/Meshes/slides.asset");
        }
        if (man.moveFrames > 0)
        {
            // the file's matrices are for the set as it stands. The model file's pieces are turned, so they're turned to match
            Vector4[] px; if (man.layouts > 0) px = Stands(dir, man).SelectMany(m => new[] { m.GetRow(0), m.GetRow(1), m.GetRow(2) }).ToArray();
            else { var raw = File.ReadAllBytes(Path.GetFullPath(dir + "/moves.bytes")); px = new Vector4[raw.Length / 8]; for (int i = 0; i < px.Length; i++) for (int k = 0; k < 4; k++) px[i][k] = Mathf.HalfToFloat(BitConverter.ToUInt16(raw, i * 8 + k * 2)); }
            var name = man.materials.First(g => g.moves).name; var piece = AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/set.fbx").GetComponentsInChildren<Transform>(true).First(x => x.name.EndsWith(" - " + name)); Matrix4x4 R = piece.localToWorldMatrix, back = R.inverse;
            for (int f = 0; f < man.moveFrames; f++) for (int i = 0; i < man.moveWidth; i += 3) { var m = Matrix4x4.identity; int at = f * man.moveWidth + i; for (int k = 0; k < 3; k++) m.SetRow(k, px[at + k]); m = back * m * R; for (int k = 0; k < 3; k++) px[at + k] = m.GetRow(k); }
            var t = new Texture2D(man.moveWidth, man.moveFrames, TextureFormat.RGBAFloat, false, true) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp, name = "moves" };
            t.SetPixelData(px, 0); t.Apply(false, false); Save(t, dir + "/Meshes/moves.asset");
        }
    }

    // columns of haze and film colours, for whatever has a material here
    static bool Graded(Manifest man) { return man.filmed && man.looks != null && man.looks.Length > 0; }
    public static void InAir(Material m, Manifest man, Matrix4x4 at)
    {
        bool on = Graded(man), all = !m.shader.name.EndsWith("/Flare") && !m.shader.name.EndsWith("/Beam"); if (all) On(m, "_Air", "_AIR", on); if (!on) return; float k = at.lossyScale.x;
        for (int i = 0; all && i < 3; i++)
        {
            var c = man.columns != null && i < man.columns.Length ? man.columns[i] : null; if (c == null) { m.SetVector("_ColP" + i, new Vector4(0, 0, 0, 1)); m.SetVector("_ColD" + i, Vector3.down); m.SetVector("_ColC" + i, new Vector4(0, 0, 0, 1)); continue; }
            Vector4 p = at.MultiplyPoint3x4(V(c.pos)), d = at.MultiplyVector(V(c.dir)).normalized; p.w = c.width * k; d.w = c.widens; m.SetVector("_ColP" + i, p); m.SetVector("_ColD" + i, d); m.SetVector("_ColC" + i, new Vector4(c.color[0], c.color[1], c.color[2], c.length * k));
        }
        var l = man.looks[0]; var mix = new Vector4((l.r[1] + l.r[2]) / 2, (l.g[0] + l.g[2]) / 2, (l.b[0] + l.b[1]) / 2); m.SetVector("_GradeMix", mix); m.SetVector("_GradeMul", new Vector4(l.r[0], l.g[1], l.b[2]) - mix); m.SetVector("_GradeAdd", new Vector4(l.r[3], l.g[3], l.b[3])); EditorUtility.SetDirty(m);
    }
    static Texture2D Tex(string dir, string f) { return string.IsNullOrEmpty(f) ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Textures/" + f); }

    // built with the rules measured on the rooftop. Sullivan and Shea came before them, and stay as they were approved
    static bool Exact(Manifest man) { return man.measured || !string.IsNullOrEmpty(man.cube2); }
    static void Cube(string dir, Manifest man)
    {
        bool asShown = Exact(man); Cube(dir, "reflection", man.cube, man.cubeSize, man.cubeMips, asShown); Cube(dir, "reflection_props", man.cube2, man.cube2Size, man.cube2Mips, asShown);
    }
    static void Cube(string dir, string name, string file, int size, int mips, bool asShown)     // asShown: kept as display colours, see Mirror in TBRBSet
    {
        if (string.IsNullOrEmpty(file)) return; string path = dir + "/Textures/" + name + ".asset"; var old = AssetDatabase.LoadAssetAtPath<Cubemap>(path); if (old && GraphicsFormatUtility.IsSRGBFormat(old.graphicsFormat) != asShown) return; if (old) AssetDatabase.DeleteAsset(path);
        var raw = File.ReadAllBytes(Path.GetFullPath(dir + "/Textures/" + file)); var c = new Cubemap(size, GraphicsFormatUtility.GetGraphicsFormat(TextureFormat.DXT1, !asShown), mips > 1 ? TextureCreationFlags.MipChain : TextureCreationFlags.None, mips); int o = 0;
        for (int f = 0; f < 6; f++) for (int k = 0; k < mips; k++) { int b = Mathf.Max(1, (size >> k) / 4); c.SetPixelData(raw, k, (CubemapFace)f, o); o += b * b * 8; }
        c.filterMode = FilterMode.Trilinear; c.Apply(false, false); AssetDatabase.CreateAsset(c, path);
    }

    public static Material Asset(string path, string shader)
    {
        var sh = Shader.Find(shader); if (sh == null) throw new Exception("The shader " + shader + " isn't in the project");
        var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(sh); AssetDatabase.CreateAsset(m, path); } else m.shader = sh;
        return m;
    }
    static void On(Material m, string prop, string key, bool on) { m.SetFloat(prop, on ? 1 : 0); if (on) m.EnableKeyword(key); else m.DisableKeyword(key); }

    static Material Make(string dir, GMat g, Matrix4x4 at)
    {
        var m = Asset(dir + "/Materials/" + g.name + ".mat", "TBRB/Set");
        m.SetTexture("_MainTex", Tex(dir, g.diffuse)); m.SetTextureScale("_MainTex", new Vector2(g.tiling[0], g.tiling[1])); m.SetTextureOffset("_MainTex", new Vector2(g.tiling[2], 1 - g.tiling[1] - g.tiling[3]));
        m.SetTexture("_BumpMap", Tex(dir, g.normal)); m.SetTexture("_SpecMap", Tex(dir, g.specularMap)); m.SetTexture("_GlowMap", Tex(dir, g.emissive));
        // colours are display colours: as vectors, so Unity doesn't convert them
        On(m, "_Reflect", "_REFLECT", g.reflects); m.SetTexture("_Cube", g.reflects ? AssetDatabase.LoadAssetAtPath<Cubemap>(dir + "/Textures/" + (g.propCube ? "reflection_props" : "reflection") + ".asset") : null);
        if (Exact(built.man)) { m.SetFloat("_CornerReflect", 1); m.SetFloat("_ReflectAmount", 1); }     // exactly the game's, now that the ambient light arrives whole
        m.SetVector("_Drift", new Vector4(g.drift, g.driftY, g.game != null && g.game.Any(x => x.Contains("bulb_flicker")) ? 1 : 0, 0)); m.SetFloat("_Over", g.order > 1 && g.order < 8 ? g.blend == 4 ? .72f : .55f : 0);
        // ...which only works for the ones the shader calls vectors: Unity converts its three Colors all the same, so they go in the other way round.
        // Shea and Sullivan were made without this and approved. Checked on Shea against the game: its stage floor is right as it is, and a third too bright with it. Leave them
        bool true_ = Exact(built.man); Func<float[], Vector4> D3 = c => true_ ? (Vector4)((Color)C(c)).gamma : (Vector4)C(c);
        m.SetVector("_AmbientDark", C(g.ambientDark)); m.SetVector("_Shine", D3(g.specular)); m.SetVector("_Rim", D3(g.rim)); m.SetVector("_Ambient", D3(g.ambient));
        if (!string.IsNullOrEmpty(built.man.light)) { On(m, "_Baked", "_BAKED", g.baked); m.SetTexture("_LightTex", g.baked ? Tex(dir, built.man.light) : null); m.SetTexture("_LightDark", g.baked ? Tex(dir, built.man.lightDark) : null); }
        m.SetFloat("_Power", g.power); m.SetFloat("_RimPower", g.rimPower); m.SetFloat("_RimAlways", g.rimAlways ? 1 : 0); m.SetFloat("_DeNormal", g.deNormal);
        if (g.bright > 0) m.SetFloat("_Bright", g.bright); On(m, "_Lit", "_LIT", g.lit); On(m, "_Pixel", "_PIXEL", g.perPixel); On(m, "_Mixed", "_MIXED", g.lit && g.mixed); On(m, "_Third", "_THIRD", false); On(m, "_Bump", "_BUMP", !string.IsNullOrEmpty(g.normal));
        var glow = g.glowColor != null && g.glowColor.Length == 4 ? g.glowColor : new float[] { 1, 1, 1, 0 }; m.SetVector("_GlowTint", new Vector4(glow[0], glow[1], glow[2], glow[3]));
        On(m, "_Cut", "_CUT", g.cut > 0); m.SetFloat("_CutAt", g.cut); m.SetFloat("_A2C", g.cut > 0 ? 1 : 0);
        On(m, "_Slide", "_SLIDE", g.slides); if (g.slides) { m.SetTexture("_SlideTex", AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Meshes/slides.asset")); m.SetVector("_SlideTime", new Vector4(built.man.slideFrames, built.man.slideSeconds, 1f / built.man.slides.Length)); }
        On(m, "_Move", "_MOVE", g.moves); if (g.moves) m.SetTexture("_MoveTex", AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Meshes/moves.asset")); m.SetFloat("_MoveStill", built.man.layouts > 0 ? First + 1 : 0);
        var which = Vector4.zero; for (int i = 0; built.man.moved != null && i < g.lights.Length && i < 4; i++) which[i] = Array.FindIndex(built.man.moved, x => x.name == g.lights[i].name) + 1; m.SetVector("_LampIx", which); On(m, "_Lamps", "_LAMPS", which != Vector4.zero);
        m.SetFloat("_ToneIx", built.man.venue != "abbeyroad01" ? 0 : 1 + Array.IndexOf(new[] { "main_room.env", "main_room_no_color.env", "control_room.env" }, g.env == "pillows.env" || g.env == "spotlights.env" ? "main_room_no_color.env" : g.env));      // which of the studio's looks work on it
        m.SetVector("_DarkTint", !g.lit && g.dim < 1 ? new Vector4(g.dim, g.dim, g.dim, 1) : Vector4.one);
        m.SetFloat("_AirKind", g.blend == 2 || g.blend == 4 ? 1 : g.blend == 6 ? 2 : 0); InAir(m, built.man, at);
        BlendMode s = BlendMode.One, d = BlendMode.Zero; int q = (int)RenderQueue.Geometry;
        if (g.blend == 2) { d = BlendMode.One; } else if (g.blend == 3) { s = BlendMode.SrcAlpha; d = BlendMode.OneMinusSrcAlpha; } else if (g.blend == 4) { s = BlendMode.SrcAlpha; d = BlendMode.One; } else if (g.blend == 6) { if (Graded(built.man)) { s = BlendMode.SrcAlpha; d = BlendMode.OneMinusSrcAlpha; } else s = BlendMode.DstColor; }
        if (g.blend > 1) q = (int)RenderQueue.Transparent; if (g.back) q = (int)RenderQueue.Background + g.order;      // the game's sky is a bowl smaller than its stadium, drawn before everything
        m.SetFloat("_Src", (float)s); m.SetFloat("_Dst", (float)d); m.SetFloat("_ZWrite", g.blend > 1 ? 0 : 1); m.SetFloat("_Bias", g.blend == 3 && g.name.Contains("shadow") ? -1 : 0); m.SetFloat("_Cull", g.cull ? 2 : 0); m.renderQueue = q;
        Lights(m, g, dir, at);
        return m;
    }

    // the game's particles in the sky, as cards that move themselves
    static void Air(string dir, Sky s, Transform parent)
    {
        var m = Asset(dir + "/Materials/" + s.name + ".mat", "TBRB/Sky"); m.SetTexture("_MainTex", Tex(dir, s.tex)); m.SetVector("_Tint", new Vector4(s.color[0], s.color[1], s.color[2], s.color[3])); m.SetVector("_Middle", V(s.middle));
        On(m, "_Bird", "_BIRD", s.bird); On(m, "_Puff", "_PUFF", s.puff); if (s.puff) { m.SetVector("_Tint2", V(s.color2)); m.SetFloat("_Tall", s.tall); m.SetFloat("_Wander", s.name == "Dust" ? .16f : .12f); } m.SetFloat("_Dst", (float)(s.blend == 4 ? BlendMode.One : BlendMode.OneMinusSrcAlpha)); m.renderQueue = s.bird || s.puff ? (int)RenderQueue.Transparent : (int)RenderQueue.Background + 9; InAir(m, built.man, parent.localToWorldMatrix);
        var v = new List<Vector3>(); var w = new List<Vector3>(); var u = new List<Vector2>(); var l = new List<Vector4>(); var t = new List<int>();
        for (int i = 0; i + 9 < s.rows.Length; i += 10) for (int k = 0; k < 4; k++)
        {
            v.Add(new Vector3(s.rows[i], s.rows[i + 1], s.rows[i + 2])); w.Add(new Vector3(s.rows[i + 3], s.rows[i + 4], s.rows[i + 5])); l.Add(new Vector4(s.rows[i + 6], s.rows[i + 7], s.rows[i + 8], s.rows[i + 9])); u.Add(new Vector2(k & 1, k >> 1));
            if (k == 3) { int b = v.Count - 4; t.AddRange(new[] { b, b + 2, b + 1, b + 1, b + 2, b + 3 }); }
        }
        var mesh = new Mesh { name = s.name }; mesh.SetVertices(v); mesh.SetNormals(w); mesh.SetUVs(0, u); mesh.SetUVs(1, l); mesh.SetTriangles(t, 0); mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 700); Save(mesh, dir + "/Meshes/" + s.name + ".asset");
        var g = new GameObject(s.name); g.transform.SetParent(parent, false); g.AddComponent<MeshFilter>().sharedMesh = mesh; var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off;
    }

    static void Lights(Material m, GMat g, string dir, Matrix4x4 at)
    {
        float k = at.lossyScale.x;
        for (int i = 0; i < 4; i++)
        {
            if (i >= g.lights.Length) { m.SetVector("_P" + i, new Vector4(0, 0, 0, -1)); m.SetVector("_C" + i, new Vector4(0, 0, 0, 1)); continue; }
            var l = g.lights[i]; Vector4 p = at.MultiplyPoint3x4(V(l.pos)), d = at.MultiplyVector(V(l.dir)).normalized;
            p.w = l.type; d.w = l.fall * k; m.SetVector("_P" + i, p); m.SetVector("_D" + i, d); m.SetVector("_C" + i, new Vector4(l.color[0], l.color[1], l.color[2], l.range * k)); m.SetVector("_K" + i, new Vector4(l.dark[0], l.dark[1], l.dark[2], l.range * k));
            if (l.type != 3) continue;
            Vector4 x = at.MultiplyVector(V(l.right)).normalized, y = at.MultiplyVector(V(l.up)).normalized; x.w = l.top * k; y.w = l.bottom * k;
            string two = g.lights.Take(i).Any(q => q.type == 3) ? "2" : ""; m.SetVector("_ProjX" + two, x); m.SetVector("_ProjY" + two, y); m.SetTexture("_ProjTex", Tex(dir, l.tex));      // a second one throws the same picture its own way
        }
        EditorUtility.SetDirty(m);
    }

    // the glass on the front of each lamp, and the beams of the big ones: one mesh each
    static void Lamps(string dir, Manifest man, Transform stage, Venue venue)
    {
        foreach (var kind in man.lamps.Where(l => l.size > 0).GroupBy(l => l.lens))
        {
            var v = new List<Vector3>(); var uv = new List<Vector2>(); var t = new List<int>();
            foreach (var l in kind)
            {
                var q = Quaternion.LookRotation(V(l.dir)); var c = V(l.pos) + V(l.dir) * l.offset; float r = l.size / 2; int b = v.Count;
                foreach (var a in new[] { new Vector2(-1, -1), new Vector2(1, -1), new Vector2(1, 1), new Vector2(-1, 1) }) { v.Add(c + q * new Vector3(a.x * r, a.y * r, 0)); uv.Add(a * .5f + Vector2.one * .5f); }
                t.AddRange(new[] { b, b + 1, b + 2, b, b + 2, b + 3 });
            }
            var m = Asset(dir + "/Materials/" + kind.Key + ".mat", "TBRB/Set"); m.SetTexture("_MainTex", Tex(dir, kind.Key == "spot_lens01" ? man.lensTex01 : man.lensTex)); m.SetTexture("_GlowMap", null);
            m.SetVector("_DarkTint", new Vector4(0, 0, 0, 1)); On(m, "_Lit", "_LIT", false); m.SetFloat("_Src", (float)BlendMode.SrcAlpha); m.SetFloat("_Dst", (float)BlendMode.OneMinusSrcAlpha); m.SetFloat("_ZWrite", 0); m.SetFloat("_Cull", 0); m.renderQueue = 3001;
            var tint = kind.Key == "spot_lens01" ? new Color32(255, 237, 194, 255) : new Color32(255, 255, 255, 255);
            Put(dir, stage, kind.Key, v, uv, t, null, Enumerable.Repeat(tint, v.Count).ToArray(), m);
        }
        Beams(dir, man, stage, venue, man.lamps, "beams");
    }
    static void Beams(string dir, Manifest man, Transform stage, Venue venue, IEnumerable<Lamp> lamps, string called)
    {
        var bv = new List<Vector3>(); var bu = new List<Vector2>(); var bt = new List<int>(); var bn = new List<Vector3>(); var bc = new List<Color32>(); var lamp = new List<Vector4>(); var way = new List<Vector4>(); const int N = 20;
        foreach (var l in lamps.Where(l => l.length > 0))
        {
            var q = Quaternion.LookRotation(V(l.dir)); int b = bv.Count; float slope = (l.bottom - l.top) / l.length, fat = venue.smoky ? 2.1f : 1;       // a soft edge needs room
            for (int i = 0; i <= N; i++)
            {
                float a = i * Mathf.PI * 2 / N; var o = new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0);
                for (int e = 0; e < 2; e++) { bv.Add(V(l.pos) + V(l.dir) * l.offset + q * (o * (e == 0 ? l.top : l.bottom) * fat + Vector3.forward * (e * l.length))); lamp.Add((Vector4)(V(l.pos) + V(l.dir) * l.offset) + new Vector4(0, 0, 0, l.top)); way.Add((Vector4)(V(l.dir) * l.length) + new Vector4(0, 0, 0, slope)); bn.Add(q * new Vector3(o.x, o.y, -slope * fat).normalized); bu.Add(new Vector2(i / (float)N, e)); bc.Add(new Color(l.color[0] / 1.4f, l.color[1] / 1.4f, l.color[2] / 1.4f, venue.beamsStay && l.dark != null && l.dark.Any(x => x > 0) ? 0 : 1)); }
                if (i < N) { int k = b + i * 2; bt.AddRange(new[] { k, k + 1, k + 2, k + 2, k + 1, k + 3 }); }
            }
        }
        if (bv.Count == 0) return; var beam = Asset(dir + "/Materials/beams.mat", "TBRB/Beam"); InAir(beam, man, stage.localToWorldMatrix);
        if (venue.beams > 0) { beam.SetVector("_Tint", new Vector4(1, 1, 1, venue.beams)); beam.SetFloat("_Measured", venue.smoky ? 2 : 1); if (venue.smoky) beam.SetTexture("_Fog", Tex(dir, man.fog)); }
        var made = Put(dir, stage, called, bv, bu, bt, bn, bc.ToArray(), beam).GetComponent<MeshFilter>().sharedMesh; if (venue.smoky) { made.SetUVs(1, lamp); made.SetUVs(2, way); EditorUtility.SetDirty(made); }
    }

    // glows that always face you, and the cameras going off in the crowd: see TBRBFlare.shader. One draw call each
    static void Flares(string dir, Manifest man, Transform stage)
    {
        Action<string, string, IEnumerable<Vector3>, Func<int, Vector2>, Color32, bool, Func<int, Vector3>> make = (name, tex, at, more, tint, flash, way) =>
        {
            var v = new List<Vector3>(); var uv = new List<Vector2>(); var u2 = new List<Vector2>(); var t = new List<int>(); var d = way == null ? null : new List<Vector3>(); int n = 0;
            foreach (var p in at) { int b = v.Count; for (int k = 0; k < 4; k++) { v.Add(p); if (d != null) d.Add(way(n)); uv.Add(new Vector2(k & 1, k >> 1)); u2.Add(more(n)); } t.AddRange(new[] { b, b + 2, b + 1, b + 1, b + 2, b + 3 }); n++; }
            if (n == 0) return; var m = Asset(dir + "/Materials/" + name + ".mat", "TBRB/Flare"); m.SetTexture("_MainTex", Tex(dir, tex)); On(m, "_Flash", "_FLASH", flash); m.SetFloat("_Pull", flash ? .97f : way != null ? .25f : .75f); InAir(m, man, stage.localToWorldMatrix);
            var g = Put(dir, stage, name, v, uv, t, d, Enumerable.Repeat(tint, v.Count).ToArray(), m); var mesh = g.GetComponent<MeshFilter>().sharedMesh; mesh.SetUVs(1, u2); var bb = mesh.bounds; bb.Expand(60); mesh.bounds = bb; EditorUtility.SetDirty(mesh);
        };
        if (man.flares != null && man.flares.Length > 0)
        {
            // The game hides a flare whose lamp is behind something, and here nearly all of them sit behind the bulbs they belong to: from
            // the field you see one or two on each tower. Its 'intensify' switch doubles the colour, and about three of them overlap
            foreach (var kind in man.venue == "performancespace02" ? man.flares.GroupBy(x => x.tex) : man.flares.GroupBy(x => man.venue == "abc" ? "of " + (int)(x.size[0] * 1000) : "")) {
            var f = kind.Where(x => man.venue != "shea" || x.pos[2] < -50 && (x.pos[0] > 0 && x.pos[0] < 32 || x.pos[0] < 0 && x.pos[0] > -28)).ToArray(); var c = f.Length == 0 ? new float[3] : f[0].color.Select(x => Mathf.Min(1, x * 6)).ToArray();       // a flare is this share of the view's width across; the game's view is about 75 degrees wide
            if (f.Length > 0) make(kind.Key == "" ? "flares" : "flares " + kind.Key.Replace(".png", ""), f[0].tex, f.Select(x => V(x.pos)), i => new Vector2(f[i].size[0] * 2 * Mathf.Tan(37.5f * Mathf.Deg2Rad), f[i].tight), new Color(c[0], c[1], c[2], 1), false, f[0].tight > 0 ? i => V(f[i].dir) : (Func<int, Vector3>)null);
            }
        }
        if (man.flashes != null && man.flashes.Length > 0) make("camera flashes", man.flashTex, Enumerable.Range(0, man.flashes.Length / 3).Select(i => new Vector3(man.flashes[i * 3], man.flashes[i * 3 + 1], man.flashes[i * 3 + 2])), i => new Vector2(.03f, i * .618034f % 1), new Color32(255, 255, 255, 255), true, null);
    }

    public static GameObject Put(string dir, Transform parent, string name, List<Vector3> v, List<Vector2> uv, List<int> t, List<Vector3> n, Color32[] c, Material mat)
    {
        string p = dir + "/Meshes/" + name + ".asset"; var m = AssetDatabase.LoadAssetAtPath<Mesh>(p); bool fresh = m == null; if (fresh) m = new Mesh(); m.Clear(); m.name = name;
        m.SetVertices(v); m.SetUVs(0, uv); m.SetTriangles(t, 0); if (n != null) m.SetNormals(n); else m.RecalculateNormals(); if (c != null) m.colors32 = c; m.RecalculateBounds();
        if (fresh) AssetDatabase.CreateAsset(m, p); else EditorUtility.SetDirty(m);
        var g = new GameObject(name); g.transform.SetParent(parent, false); g.AddComponent<MeshFilter>().sharedMesh = m; var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = mat;
        r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; EditorUtility.SetDirty(mat); return g;
    }

    // where the switches have been put by default: now on the wall at the side of the stage, out of the picture
    public static readonly Vector3[] Defaults = { new Vector3(-13.6f, 1.45f, 6.5f), new Vector3(-3.2f, 1.15f, 8.6f), new Vector3(6.12f, -.6f, -10.5f), new Vector3(4.6f, 1.45f, -3.41f), new Vector3(5.1f, 1.35f, -2.87f), new Vector3(-1.4f, .4f, 6.3f), new Vector3(6.4f, .42f, 11.78f), new Vector3(-6.95f, 1.2f, -5.42f), new Vector3(-7.6f, 1.36f, -5.42f), new Vector3(-12.684f, 4.275f, -3.05f), new Vector3(-19.5f, 5.05f, -7.27f), new Vector3(2.3f, -.67f, 1.95f) };

    // What the set's own thin meshes can't do for players: walls you can't slip through, a firm floor under the stage, solid
    // cameramen, and slopes up from the seats and onto the riser (the game never needed steps). All invisible.
    static void Solid(Manifest man, Transform root)
    {
        var home = new GameObject("Player walls (invisible)").transform; home.SetParent(root, false);
        Action<string, Vector3, Vector3, Vector3> box = (name, from, to, turn) =>
        {
            var g = new GameObject(name); g.transform.SetParent(home, false); g.transform.localPosition = (from + to) / 2; g.transform.localRotation = Quaternion.Euler(turn); g.AddComponent<BoxCollider>().size = to - from; g.isStatic = true;
        };
        var no = Vector3.zero; foreach (var p in built.crew) { var g = new GameObject(man.venue == "shea" ? "Policeman" : "Cameraman"); g.transform.SetParent(home, false); g.transform.localPosition = p + Vector3.up * .9f; var c = g.AddComponent<CapsuleCollider>(); c.height = 1.8f; c.radius = .25f; g.isStatic = true; }
        if (man.venue == "shea") { Stadium(box, home); return; }
        if (man.venue == "rooftop") { Roofs(box, home); return; }
        if (man.venue == "cavern") { Cellar(box, home); return; }
        if (man.venue == "abbeyroad01") { Studio(box, home); return; }
        if (man.venue == "abc") { Cinema(box, home); return; }
        if (man.venue != "sullivan") return;
        foreach (int s in new[] { -1, 1 })
        {
            string side = s < 0 ? " right" : " left"; Func<float, float, float, float, float, float, Vector3[]> at = (x0, x1, y0, y1, z0, z1) => new[] { new Vector3(Mathf.Min(s * x0, s * x1), y0, z0), new Vector3(Mathf.Max(s * x0, s * x1), y1, z1) };
            var b = at(13.7f, 14.7f, -2, 14, -8, 9.5f); box("Stage side" + side, b[0], b[1], no); b = at(21, 22, -2, 14, 8.5f, 39); box("Hall side" + side, b[0], b[1], no); b = at(13.7f, 22, -2, 14, 8.6f, 9.6f); box("Hall front" + side, b[0], b[1], no);
            // beside the walkway: 0.9 m up over 2 m
            float rise = .9f, run = 2f, thick = .2f, a = Mathf.Atan2(rise, run), len = Mathf.Sqrt(rise * rise + run * run); var mid = new Vector3(s * (2.3f + run / 2), -rise / 2, 10.9f) - new Vector3(s * Mathf.Sin(a), Mathf.Cos(a), 0) * thick / 2; var half = new Vector3(len, thick, 1.6f) / 2;
            box("Way up from the seats" + side, mid - half, mid + half, new Vector3(0, 0, -s * a * Mathf.Rad2Deg));
        }
        {
            // and onto Ringo's riser, from behind
            float rise = .76f, run = 1.4f, thick = .2f, t = Mathf.Atan2(rise, run), len = Mathf.Sqrt(rise * rise + run * run); var mid = new Vector3(.2f, .2f + rise / 2, -.1f - run / 2) - new Vector3(0, Mathf.Cos(t), -Mathf.Sin(t)) * thick / 2; var half = new Vector3(1, thick, len) / 2;
            box("Way up to the drums", mid - half, mid + half, new Vector3(-t * Mathf.Rad2Deg, 0, 0));
        }
        box("Behind the stage", new Vector3(-14.7f, -2, -8), new Vector3(14.7f, 14, -7), no); box("Back of the hall", new Vector3(-22, -2, 37.8f), new Vector3(22, 14, 38.8f), no);
        box("Stage floor", new Vector3(-13.6f, -.8f, -7), new Vector3(13.6f, -.03f, 8.4f), no); box("Hall floor", new Vector3(-22, -1.9f, 8.5f), new Vector3(22, -.95f, 38.8f), no);
    }

    // The Cavern: a floor under the crowd and the arches, the stairs as a slope, and an invisible ramp onto the stage at its side
    static void Cellar(Action<string, Vector3, Vector3, Vector3> box, Transform home)
    {
        Vector3 no = Vector3.zero; const float F = -1.07f; box("Cellar floor", new Vector3(-4.2f, F - .6f, 1.4f), new Vector3(8.3f, F - .01f, 20.4f), no); box("Stage", new Vector3(-1, F, -4.1f), new Vector3(5, -.02f, 1.5f), no);
        box("Behind the back wall", new Vector3(-4.2f, F, 20.07f), new Vector3(8.3f, 5, 20.6f), no); box("Behind the stage", new Vector3(-4.2f, F, -4.6f), new Vector3(8.3f, 5, -4.03f), no);
        Action<string, Vector3, Vector3, float> slope = (name, a, b, wide) =>
        {
            var d = b - a; float len = d.magnitude; const float thick = .3f; var q = Quaternion.LookRotation(d); var mid = (a + b) / 2 - q * Vector3.up * thick / 2; var half = new Vector3(wide, thick, len) / 2; box(name, mid - half, mid + half, q.eulerAngles);
        };
        slope("Stairs", new Vector3(8, F, 13.2f), new Vector3(18.35f, 5.16f, 13.2f), 1.9f); box("Top of the stairs", new Vector3(18.2f, 4.7f, 12), new Vector3(20.2f, 5.16f, 14.4f), no); box("Way out", new Vector3(18.95f, 5, 12), new Vector3(19.4f, 8.5f, 14.4f), no);
        slope("Way up to the stage", new Vector3(4.35f, F, 4), new Vector3(4.35f, 0, 1.45f), 1.1f);
    }

    // The ABC Cinema: firm floors, steps and a gallery you can walk up, seats you can't walk through, and walls behind the curtains
    public static float Near(float z) { return z > 3.5f ? 3.5f + (z - 3.5f) * .84f : z; }          // the same as near() in unity_abc.py: the rows stand closer than the room was laid out
    static void Cinema(Action<string, Vector3, Vector3, Vector3> box, Transform home)
    {
        var raw = box; box = (name, from, to, turn) => raw(name, new Vector3(from.x, from.y, Near(from.z)), new Vector3(to.x, to.y, Near(to.z)), turn); Action<string, Vector3, Vector3, float> slope = (name, a, b, wide) => Slope(raw, name, new Vector3(a.x, a.y, Near(a.z)), new Vector3(b.x, b.y, Near(b.z)), wide);
        Vector3 no = Vector3.zero; Func<float, float> stalls = z => z < 3.5f ? -1.25f : z < 23.8f ? Mathf.Lerp(-1.25f, -.36f, (z - 3.5f) / 20.3f) : z < 25.2f ? Mathf.Lerp(-.36f, -.28f, (z - 23.8f) / 1.4f) : Mathf.Lerp(-.28f, .78f, (z - 25.2f) / 18);
        box("Stage floor", new Vector3(-13.5f, -.6f, -9), new Vector3(13.5f, -.01f, .2f), no); box("Pit floor", new Vector3(-13.5f, -1.8f, -1), new Vector3(13.5f, -1.26f, 3.6f), no); box("Curtains", new Vector3(-9, 0, -6.9f), new Vector3(9, 6, -6.3f), no);
        foreach (int q in new[] { -1, 1 })
        {
            string side = q < 0 ? " right" : " left"; Func<float, float, float, float, float, float, Vector3[]> at = (x0, x1, y0, y1, z0, z1) => new[] { new Vector3(Mathf.Min(q * x0, q * x1), y0, z0), new Vector3(Mathf.Max(q * x0, q * x1), y1, z1) };
            var b = at(13.42f, 14.2f, -2, 11, -9, 43.4f); box("Hall side" + side, b[0], b[1], no); b = at(7.2f, 13.5f, 0, 8, -2.9f, -1.7f); box("House curtain" + side, b[0], b[1], no); b = at(11.5f, 13.5f, -1.3f, 5, -1, 3.2f); box("Beside the stage" + side, b[0], b[1], no);
            slope("Curtains" + side, new Vector3(q * 8.6f, 3, -2.3f), new Vector3(q * 4.7f, 3, -6.3f), .5f); var c = home.GetChild(home.childCount - 1).GetComponent<BoxCollider>(); c.size = new Vector3(.5f, 6, c.size.z + .4f);
            slope("Steps to the stage" + side, new Vector3(q * 9.6f, -1.25f, 2.75f), new Vector3(q * 9.6f, 0, .25f), 1.3f);
            // the gallery's two ways up, between the seats, and from each side box to the next
            slope("Circle steps" + side, new Vector3(q * 4.85f, 3.2f, 26.0f), new Vector3(q * 4.85f, 7.95f, 42.34f), 1);
            var fl = new[] { new Vector4(11.3f, 10.9f, 14.6f, 1.7f), new Vector4(10.7f, 14, 17.9f, 2.2f), new Vector4(9.95f, 17.2f, 21, 2.7f), new Vector4(9.15f, 20.2f, 25.9f, 3.2f) };
            foreach (var f in fl) { b = at(f.x, 13.45f, f.w - .25f, f.w - .004f, f.y, f.z); box("Box floor" + side, b[0], b[1], no); }
            float[] xi = { 11.3f, 10.7f, 9.95f }, z0_ = { 14.0f, 17.2f, 20.2f }, y0_ = { 1.7f, 2.2f, 2.7f };
            for (int i = 0; i < 3; i++) slope("Box steps " + i + side, new Vector3(q * (xi[i] + 13.4f) / 2, y0_[i], z0_[i] - 1.1f), new Vector3(q * (xi[i] + 13.4f) / 2, y0_[i] + .5f, z0_[i] + .05f), 13.4f - xi[i] - .1f);
        }
        box("Back of the hall", new Vector3(-14, -2, 43.15f), new Vector3(14, 11, 44), no); slope("Way up to the drums", new Vector3(-2.65f, 0, -4.1f), new Vector3(-1.13f, .85f, -4.1f), 1.2f); slope("Stalls floor", new Vector3(0, -1.255f, 3.4f), new Vector3(0, -.365f, 23.8f), 27); slope("Stalls floor, back", new Vector3(0, -.285f, 25.2f), new Vector3(0, .775f, 43.2f), 27);
        box("Under the ceiling", new Vector3(-14, 11.2f, -9), new Vector3(14, 11.6f, 44), no);
        // every row's backs as one low wall in each of the three blocks: you can look over them and walk along them, not through
        Action<float, float, float> row = (z, y, cut) => { foreach (var x in new[] { new Vector2(-12.6f, -5.35f), new Vector2(-4.35f, 4.35f), new Vector2(5.35f, 12.6f) }) { float a = Mathf.Max(x.x, -12.6f + cut), b = Mathf.Min(x.y, 12.6f - cut); if (b - a > .6f) box("Seats", new Vector3(a, y, z + .14f), new Vector3(b, y + .86f, z + .26f), no); } };
        for (int i = 0; i < 22; i++) row(4.9f + i * .865f, stalls(4.9f + i * .865f), Mathf.Max(0, 6 - i) * .512f); for (int i = 0; i < 20; i++) row(25.9f + i * .845f, stalls(25.9f + i * .845f), i < 2 || i == 14 || i == 15 ? 2 : 0); for (int i = 0; i < 20; i++) row(26.38f + i * .86f, 3.2f + i * .25f, i < 2 ? 2 : 0);
    }

    static void Slope(Action<string, Vector3, Vector3, Vector3> box, string name, Vector3 a, Vector3 b, float wide)
    {
        var d = b - a; const float thick = .3f; var q = Quaternion.LookRotation(d); var mid = (a + b) / 2 - q * Vector3.up * thick / 2; var half = new Vector3(wide, thick, d.magnitude) / 2; box(name, mid - half, mid + half, q.eulerAngles);
    }
    // Abbey Road: firm floors, walls you can't be pushed through, and the stairs to the control room as two slopes
    static void Studio(Action<string, Vector3, Vector3, Vector3> box, Transform home)
    {
        Vector3 no = Vector3.zero; const float up = 3.53f; box("Floor", new Vector3(-12, -.8f, -7.4f), new Vector3(7.6f, -.005f, 5.4f), no); box("Control room floor", new Vector3(BackX - .4f, up - .4f, -7.4f), new Vector3(-11.05f, up, -1.1f), no);
        box("Wall left", new Vector3(BackX - .4f, 0, -7.8f), new Vector3(7.6f, 8, -7.35f), no); box("Wall right", new Vector3(-11.8f, 0, 4.95f), new Vector3(7.6f, 8, 5.4f), no); box("Wall end", new Vector3(7.02f, 0, -7.4f), new Vector3(7.5f, 8, 5.4f), no);
        box("Wall under the control room", new Vector3(-11.9f, 0, -7.4f), new Vector3(-11.2f, up - .4f, 5.4f), no); box("Wall by the window", new Vector3(-11.6f, up, -5.3f), new Vector3(-11.1f, 8, -4.14f), no); box("Wall past the window", new Vector3(-11.6f, up, -1.89f), new Vector3(-11.1f, 8, 5.4f), no);
        box("Under the window", new Vector3(-11.6f, up, -4.14f), new Vector3(-11.1f, 3.82f, -1.89f), no); box("Over the window", new Vector3(-11.6f, 5.79f, -4.14f), new Vector3(-11.1f, 8, -1.89f), no); box("Over the door", new Vector3(-11.6f, 5.68f, -7.4f), new Vector3(-11.1f, 8, -5.3f), no);
        box("Back room end", new Vector3(BackX - .4f, up, -7.4f), new Vector3(BackX, 6.8f, -1), no); box("Control room side", new Vector3(BackX - .4f, up, -1.25f), new Vector3(-11.3f, 6.8f, -.9f), no);
        box("Beside the way through, left", new Vector3(BackDoorX, up, -7.4f), new Vector3(-17.02f, 6.8f, WayA), no); box("Beside the way through, right", new Vector3(BackDoorX, up, WayB), new Vector3(-17.02f, 6.8f, -1.1f), no);
        Slope(box, "Stairs, lower", new Vector3(-2.98f, 0, -6.15f), new Vector3(-4.75f, 1.08f, -6.15f), 1.3f); box("Stairs, landing", new Vector3(-5.6f, .8f, -6.8f), new Vector3(-4.75f, 1.08f, -5.5f), no);
        Slope(box, "Stairs, upper", new Vector3(-5.55f, 1.08f, -6.15f), new Vector3(-9.55f, 3.51f, -6.15f), 1.3f); box("Stairs, top", new Vector3(-11.2f, 3.2f, -6.8f), new Vector3(-9.55f, 3.51f, -4.95f), no);
    }

    // The room behind Abbey Road's control room isn't in the game: the user asked for the space. It's made of the game's own walls, ceiling and
    // floor, lit by a copy of the control room's lamp, and shaded in the corners like the painted shade next door. The buttons are on its wall
    const float BackX = -23.2f, BackDoorX = -17.27f, WayA = -5.86f, WayB = -2.66f, MixerX = -13.46f, MixerZ = -3.48f;
    static void BackRoom(string dir, Transform root)
    {
        const float F = 3.53f, C = 6.59f, X = -17.02f, Z0 = -7.31f, Z1 = -1.21f, Top = 5.95f; var home = new GameObject("Back room").transform; home.SetParent(root, false);
        Func<string, Material> get = n => AssetDatabase.LoadAssetAtPath<Material>(dir + "/Materials/" + n + ".mat"); var wall = get("white_wall_control_room"); if (!wall) { Log("MISSING the control room's walls: no back room"); return; }
        // the same material in another place: its own lamp, and none of the studio's
        Func<string, Material, Vector3, float, Material> lit = (name, from, lamp, reach) =>
        {
            var m = Asset(dir + "/Materials/" + name + ".mat", "TBRB/Set"); m.CopyPropertiesFromMaterial(from); m.shaderKeywords = from.shaderKeywords; m.renderQueue = from.renderQueue; m.DisableKeyword("_LAMPS"); m.SetVector("_LampIx", Vector4.zero); m.SetFloat("_ToneIx", 0);
            foreach (var c in new[] { "_Ambient", "_AmbientDark" }) m.SetVector(c, wall.GetVector(c)); foreach (int i in new[] { 0, 2, 3 }) m.SetVector("_P" + i, new Vector4(0, 0, 0, -1));
            Vector4 p = root.TransformPoint(lamp), a = wall.GetVector("_C1"), b = wall.GetVector("_K1"); p.w = wall.GetVector("_P1").w; a.w = b.w = reach; m.SetVector("_P1", p); m.SetVector("_C1", a); m.SetVector("_K1", b); m.SetVector("_D1", wall.GetVector("_D1")); EditorUtility.SetDirty(m); return m;
        };
        var over = new Vector3(-20.3f, 5.75f, -4.26f); var next = new Vector3(-14.46f, 5.03f, -3.36f); var walls = lit("back_room_walls", wall, over, 7); var floor = lit("back_room_floor", get("wood_floor_main_room"), over, 7); floor.SetTextureScale("_MainTex", new Vector2(2, 1)); var wood = lit("back_room_wood", get("dark_wood_main_room"), next, 5.715f);
        // a flat piece in small squares, since the light is worked out at the corners. shade: the walls it can touch, as a point and the way they face
        var parts = new Dictionary<Material, List<object>>(); var planes = new List<Vector4>(); var paint = Vector3.one;
        Action<Material, Vector3, Vector3, Vector3, float, bool> face = (mat, at, u, w, dense, shaded) =>
        {
            List<object> l; if (!parts.TryGetValue(mat, out l)) parts[mat] = l = new List<object> { new List<Vector3>(), new List<Vector3>(), new List<Vector2>(), new List<Color32>(), new List<int>() };
            var v = (List<Vector3>)l[0]; var n = (List<Vector3>)l[1]; var uv = (List<Vector2>)l[2]; var c = (List<Color32>)l[3]; var t = (List<int>)l[4]; int a = Mathf.Max(1, Mathf.CeilToInt(u.magnitude / .4f)), b = Mathf.Max(1, Mathf.CeilToInt(w.magnitude / .4f)), s = v.Count; var up = Vector3.Cross(w, u).normalized;
            for (int j = 0; j <= b; j++) for (int i = 0; i <= a; i++)
            {
                var p = at + u * i / a + w * j / b; float k = 1; if (shaded) foreach (var q in planes) { float d = Mathf.Abs(Vector3.Dot(q, p) + q.w); if (Mathf.Abs(Vector3.Dot(q, up)) < .5f) k *= 1 - .42f * Mathf.Exp(-d / .5f); }
                k = shaded ? Mathf.Max(.36f, k) : 1; var g = shaded ? paint * k * 255 : Vector3.one * 255; v.Add(p); n.Add(up); uv.Add(new Vector2(u.magnitude * i / a, w.magnitude * j / b) * dense); c.Add(new Color32((byte)g.x, (byte)g.y, (byte)g.z, 255));
                if (i < a && j < b) { int o = s + j * (a + 1) + i; t.AddRange(new[] { o, o + a + 1, o + 1, o + 1, o + a + 1, o + a + 2 }); }
            }
        };
        // seen from its front, u goes right and w goes up (Unity's front is where w x u points)
        Action<Material, Vector3, Vector3, Vector3, float> room = (m, at, u, w, d) => face(m, at, u, w, d, true); Vector3 x = Vector3.right, y = Vector3.up, z = Vector3.forward; const float W = .327f; float high = C - F, deep = BackDoorX - BackX;
        planes.AddRange(new[] { new Vector4(0, 1, 0, -F), new Vector4(0, 1, 0, -C), new Vector4(0, 0, 1, -Z0), new Vector4(0, 0, 1, -Z1) });
        // what's left of the back wall, from the control room. The colours are the walls' own once the painted shade is on them (the lamp's light counts twice there)
        paint = new Vector3(.56f, .51f, .39f);
        room(wall, new Vector3(X, F, WayB), z * (Z1 - WayB), y * high, W); room(wall, new Vector3(X, F, Z0), z * (WayA - Z0), y * high, W); room(wall, new Vector3(X, Top, WayA), z * (WayB - WayA), y * (C - Top), W);
        planes.AddRange(new[] { new Vector4(1, 0, 0, -BackX), new Vector4(1, 0, 0, -BackDoorX) });
        // and from the room behind it, a little lighter
        paint = new Vector3(.72f, .66f, .52f);
        room(walls, new Vector3(BackDoorX, F, WayA), -z * (WayA - Z0), y * high, W); room(walls, new Vector3(BackDoorX, F, Z1), -z * (Z1 - WayB), y * high, W); room(walls, new Vector3(BackDoorX, Top, WayB), -z * (WayB - WayA), y * (C - Top), W);
        room(walls, new Vector3(BackX, F, Z0), z * (Z1 - Z0), y * high, W); room(walls, new Vector3(BackX, F, Z1), x * deep, y * high, W); room(walls, new Vector3(BackDoorX, F, Z0), -x * deep, y * high, W);
        paint = new Vector3(.8f, .78f, .7f); room(walls, new Vector3(BackX, C, Z1), x * deep, -z * (Z1 - Z0), W); paint = Vector3.one * .84f; room(floor, new Vector3(BackX, F, Z0), x * deep, z * (Z1 - Z0), .546f);
        // the way through: its floor, sides and top, with a wooden frame on both sides
        float thick = X - BackDoorX; face(floor, new Vector3(BackDoorX - .01f, F + .002f, WayA), x * (thick + .05f), z * (WayB - WayA), .546f, false);
        Action<Vector3, Vector3> block = (a, b) =>
        {
            var d = b - a; const float D = 1.1f; face(wood, new Vector3(a.x, a.y, a.z), x * d.x, y * d.y, D, false); face(wood, new Vector3(b.x, a.y, b.z), -x * d.x, y * d.y, D, false); face(wood, new Vector3(b.x, a.y, a.z), z * d.z, y * d.y, D, false); face(wood, new Vector3(a.x, a.y, b.z), -z * d.z, y * d.y, D, false); face(wood, new Vector3(a.x, b.y, a.z), x * d.x, z * d.z, D, false); face(wood, new Vector3(a.x, a.y, b.z), x * d.x, -z * d.z, D, false);
        };
        const float E = .02f, B = .09f; block(new Vector3(BackDoorX - E, F, WayA), new Vector3(X + E, Top - B, WayA + B)); block(new Vector3(BackDoorX - E, F, WayB - B), new Vector3(X + E, Top - B, WayB)); block(new Vector3(BackDoorX - E, Top - B, WayA), new Vector3(X + E, Top, WayB));
        foreach (var p in parts)
        {
            var g = Put(dir, home, "Back room " + p.Key.name, (List<Vector3>)p.Value[0], (List<Vector2>)p.Value[2], (List<int>)p.Value[4], (List<Vector3>)p.Value[1], ((List<Color32>)p.Value[3]).ToArray(), p.Key); GameObjectUtility.SetStaticEditorFlags(g, StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccludeeStatic | StaticEditorFlags.OccluderStatic);
        }
        // and the game's two mixing desks, where the floor's painted shade has room for one: the REDD, and the TG for the 69 layout (TBRBRoom swaps them)
        string file = Path.GetFullPath(dir + "/mixers.bytes"); if (!File.Exists(file)) { Log("no mixers.bytes: the control room stays without its desk"); return; }
        using (var f = new BinaryReader(File.OpenRead(file))) for (int n = f.ReadInt32(); n > 0; n--)
        {
            string name = Encoding.UTF8.GetString(f.ReadBytes(f.ReadInt32())), kind = name.StartsWith("mixer_tg") ? "tg" : "redd"; bool meters = name.EndsWith("_meters"); int nv = f.ReadInt32(), nt = f.ReadInt32(); var v = new List<Vector3>(); var no = new List<Vector3>(); var uv = new List<Vector2>(); var t = new List<int>();
            for (int i = 0; i < nv; i++) { v.Add(new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle())); no.Add(new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle())); uv.Add(new Vector2(f.ReadSingle(), f.ReadSingle())); }
            for (int i = 0; i < nt * 3; i++) t.Add(f.ReadInt32());
            var m = lit(name, get("dark_wood_main_room"), next, 5.715f); m.SetTexture("_MainTex", Tex(dir, "emi_" + kind + (meters ? "_meter" : "") + "_diff.png")); m.SetTexture("_GlowMap", meters ? Tex(dir, "emi_" + kind + "_meter_emis.png") : null); m.SetVector("_GlowTint", new Vector4(1, 1, 1, 0));
            string whole = kind == "tg" ? "Mixer TG" : "Mixer REDD"; var stand = home.Find(whole); if (!stand) { stand = new GameObject(whole).transform; stand.SetParent(home, false); stand.localPosition = new Vector3(MixerX, F, MixerZ); stand.gameObject.SetActive(kind != "tg"); }
            Put(dir, stand, name, v, uv, t, no, Enumerable.Repeat(new Color32(255, 255, 255, 255), nv).ToArray(), m);
        }
    }

    // Rooftop: nothing stops anybody jumping off. The front lands you on the street, where the front door is; the yards
    // behind and across put you back on the roof. The ways themselves need UdonSharp: Editor/TBRBWorldShow.cs
    public const float Road = -26.94f;
    static void Roofs(Action<string, Vector3, Vector3, Vector3> box, Transform home)
    {
        var no = Vector3.zero; box("Deck", new Vector3(-4.4f, -.5f, -12.7f), new Vector3(8.1f, -.06f, 2.5f), no); box("Street", new Vector3(-46, Road - 1, 3.5f), new Vector3(62, Road - .02f, 19.5f), no);
        foreach (int s in new[] { -1, 1 }) { float x = s < 0 ? -46 : 62; box("End of the street", new Vector3(x - .5f, Road, 2), new Vector3(x + .5f, Road + 14, 21), no); }
    }

    // Shea: how far the fence is from (0, 8), every 10 degrees starting towards home plate and going round by +x
    static readonly float[] Fence = { 41.5f, 37.3f, 33.5f, 31.6f, 32.3f, 32.1f, 29.9f, 30.5f, 32.2f, 35.3f, 40.3f, 48.8f, 64.4f, 77.8f, 79.3f, 80.9f, 82.3f, 83.5f, 83.8f, 83.6f, 82.6f, 81.1f, 79.5f, 77.8f, 64.5f, 48.9f, 40.4f, 35.3f, 32.3f, 30.5f, 29.9f, 32.1f, 32.3f, 31.7f, 33.5f, 37.4f };
    static void Stadium(Action<string, Vector3, Vector3, Vector3> box, Transform home)
    {
        Vector3 no = Vector3.zero; const float G = -1.6f; box("Under the grass", new Vector3(-95, G - 1.5f, -90), new Vector3(95, G - .03f, 62), no);
        Func<int, Vector3> at = i => { float a = i * 10 * Mathf.Deg2Rad, r = Fence[i % 36] - .1f; return new Vector3(Mathf.Sin(a) * r, 0, 8 + Mathf.Cos(a) * r); };
        for (int i = 0; i < 36; i++)
        {
            Vector3 a = at(i), b = at(i + 1), d = (b - a).normalized; var g = new GameObject("Fence"); g.transform.SetParent(home, false); g.transform.localRotation = Quaternion.LookRotation(d);
            g.transform.localPosition = (a + b) / 2 + g.transform.localRotation * new Vector3(-.5f, 6, 0); g.AddComponent<BoxCollider>().size = new Vector3(1, 18, (b - a).magnitude + 1.2f); g.isStatic = true;
        }
        foreach (int s in new[] { -1, 1 })
        {
            // up onto the stage at the back, from both sides: 1.6 m over 3.2 m
            float rise = 1.6f, run = 3.2f, thick = .2f, a = Mathf.Atan2(rise, run), len = Mathf.Sqrt(rise * rise + run * run); var mid = new Vector3(s * (4.4f + run / 2), G + rise / 2, -15) - new Vector3(s * Mathf.Sin(a), Mathf.Cos(a), 0) * thick / 2; var half = new Vector3(len, thick, 1.8f) / 2;
            box("Way up to the stage" + (s < 0 ? " right" : " left"), mid - half, mid + half, new Vector3(0, 0, -s * a * Mathf.Rad2Deg));
        }
        {
            float rise = .95f, run = 1.5f, thick = .2f, t = Mathf.Atan2(rise, run), len = Mathf.Sqrt(rise * rise + run * run); var mid = new Vector3(0, rise / 2, -14.45f - run / 2) - new Vector3(0, Mathf.Cos(t), -Mathf.Sin(t)) * thick / 2; var half = new Vector3(1, thick, len) / 2;
            box("Way up to the drums", mid - half, mid + half, new Vector3(-t * Mathf.Rad2Deg, 0, 0));
        }
        {
            // the one people look for: straight up the front, over the police barriers and as wide as the stage there
            float rise = 1.6f, run = 3.7f, thick = .2f, t = Mathf.Atan2(rise, run), len = Mathf.Sqrt(rise * rise + run * run); var mid = new Vector3(0, G + rise / 2, -6.66f + run / 2) - new Vector3(0, Mathf.Cos(t), Mathf.Sin(t)) * thick / 2; var half = new Vector3(7.6f, thick, len) / 2;
            box("Way up to the stage front", mid - half, mid + half, new Vector3(t * Mathf.Rad2Deg, 0, 0));
        }
        box("Stage floor", new Vector3(-4.35f, -.5f, -16.2f), new Vector3(4.35f, -.03f, -7.75f), no); box("Stage floor sides", new Vector3(-5.95f, -.5f, -13.35f), new Vector3(5.95f, -.03f, -7.75f), no);
    }

    // film looks: one full-screen square each, off until a button turns it on
    static GameObject[] Looks(string dir, Manifest man, Transform root)
    {
        var home = new GameObject("Film looks").transform; home.SetParent(root, false); var all = new List<GameObject>(); if (Graded(man)) return all.ToArray();       // the film's colours are in the materials
        foreach (var l in man.looks ?? new Look[0])
        {
            var m = Asset(dir + "/Materials/" + l.name + ".mat", "TBRB/Look"); m.renderQueue = -1; m.SetVector("_R", V4(l.r, l.r[3])); m.SetVector("_G", V4(l.g, l.g[3])); m.SetVector("_B", V4(l.b, l.b[3]));
            var g = Put(dir, home, l.name, new List<Vector3> { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(-.5f, .5f), new Vector3(.5f, .5f) }, new List<Vector2> { Vector2.zero, Vector2.right, Vector2.up, Vector2.one }, new List<int> { 0, 2, 1, 1, 2, 3 }, null, null, m);
            g.GetComponent<MeshFilter>().sharedMesh.bounds = new Bounds(Vector3.zero, Vector3.one * 2000); g.SetActive(false); all.Add(g);
        }
        return all.ToArray();
    }

    // Crowds and crews: see TBRBPeople.shader. The .bytes file holds the thinned people, where each sits and the movement
    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
    struct Vtx { public Vector3 p; public sbyte nx, ny, nz, nw; public ushort u, v, who, start; public byte b0, b1, b2, b3, w0, w1, w2, w3; }
    static readonly VertexAttributeDescriptor[] Layout = {
        new VertexAttributeDescriptor(VertexAttribute.Position, VertexAttributeFormat.Float32, 3), new VertexAttributeDescriptor(VertexAttribute.Normal, VertexAttributeFormat.SNorm8, 4),
        new VertexAttributeDescriptor(VertexAttribute.TexCoord0, VertexAttributeFormat.Float16, 4), new VertexAttributeDescriptor(VertexAttribute.TexCoord1, VertexAttributeFormat.UNorm8, 4), new VertexAttributeDescriptor(VertexAttribute.TexCoord2, VertexAttributeFormat.UNorm8, 4) };
    class Model { public Vtx[] v; public int[] t; }

    public static T Save<T>(T a, string path) where T : UnityEngine.Object { AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(a, path); return a; }
    static Vector4 V4(float[] a, float w) { return a == null || a.Length < 3 ? new Vector4(0, 0, 0, w) : new Vector4(a[0], a[1], a[2], w); }
    static Renderer Draw(Transform parent, string name, string dir, Vtx[] v, int[] t, Bounds b, Material m)
    {
        var mesh = new Mesh { name = name, indexFormat = v.Length > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 }; mesh.SetVertexBufferParams(v.Length, Layout); mesh.SetVertexBufferData(v, 0, 0, v.Length);
        mesh.SetTriangles(t, 0, false); mesh.bounds = b; Save(mesh, dir + "/Meshes/" + name + ".asset");
        var g = new GameObject(name); g.transform.SetParent(parent, false); g.AddComponent<MeshFilter>().sharedMesh = mesh; var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = m;
        r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; return r;
    }
    static Vtx[] For(Model m, int who) { var v = (Vtx[])m.v.Clone(); ushort h = Mathf.FloatToHalf(who); for (int i = 0; i < v.Length; i++) v[i].who = h; return v; }
    static void Merge(List<Vtx> v, List<int> t, Model m, int who) { int b = v.Count; v.AddRange(For(m, who)); foreach (int i in m.t) t.Add(b + i); }

    static void People(string dir, Crowd c, Transform root)
    {
        var models = new List<Model>(); Texture2D moves, seats; bool[] flat; int[] kind; Vector4[] place;
        using (var f = new BinaryReader(File.OpenRead(Path.GetFullPath(dir + "/" + c.name + ".bytes"))))
        {
            int w = f.ReadInt32(), h = f.ReadInt32(), n = f.ReadInt32();
            for (int k = 0; k < n; k++)
            {
                int nv = f.ReadInt32(), nt = f.ReadInt32(); ushort start = Mathf.FloatToHalf(f.ReadInt32()); var m = new Model { v = new Vtx[nv], t = new int[nt * 3] };
                for (int i = 0; i < nv; i++)
                {
                    var x = new Vtx { p = new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle()) }; var q = new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle()).normalized * 127;
                    x.nx = (sbyte)Mathf.RoundToInt(q.x); x.ny = (sbyte)Mathf.RoundToInt(q.y); x.nz = (sbyte)Mathf.RoundToInt(q.z); x.u = Mathf.FloatToHalf(f.ReadSingle()); x.v = Mathf.FloatToHalf(f.ReadSingle()); x.start = start;
                    x.b0 = (byte)f.ReadSingle(); x.b1 = (byte)f.ReadSingle(); x.b2 = (byte)f.ReadSingle();
                    x.w0 = (byte)Mathf.RoundToInt(f.ReadSingle() * 255); x.w1 = (byte)Mathf.RoundToInt(f.ReadSingle() * 255); f.ReadSingle(); x.w2 = (byte)Mathf.Max(0, 255 - x.w0 - x.w1); m.v[i] = x;
                }
                for (int i = 0; i < m.t.Length; i++) m.t[i] = f.ReadInt32();
                models.Add(m);
            }
            int people = f.ReadInt32(); kind = new int[people]; flat = new bool[people]; place = new Vector4[people]; int sw = Mathf.Max(people, c.moves.Length); var px = new Vector4[sw * 4];
            for (int i = 0; i < people; i++)
            {
                kind[i] = f.ReadInt32(); var s = new float[11]; for (int k = 0; k < 11; k++) s[k] = f.ReadSingle();
                place[i] = px[i] = new Vector4(s[0], s[1], s[2], s[3]); px[sw + i] = new Vector4(s[8], s[9], s[10], s[6]); bool own = built.man.venue == "abc"; flat[i] = c.girls > 0 && s[7] > (own ? 1.99f : .5f);      // only ever a card: too far back for a real one. The cinema adds the light at her seat to that number
                px[2 * sw + i] = c.girls > 0 ? new Vector4(s[5], s[4], flat[i] ? 1 : 0, own ? s[7] % 2 : 1) : new Vector4(0, 0, s[5], 0);
            }
            for (int i = 0; i < c.moves.Length; i++) px[3 * sw + i] = new Vector4(c.moves[i].start, c.moves[i].length, 0, 0);
            seats = new Texture2D(sw, 4, TextureFormat.RGBAFloat, false, true) { filterMode = FilterMode.Point, name = c.name + " seats" }; seats.SetPixelData(px, 0); seats.Apply(false, false); Save(seats, dir + "/Meshes/" + c.name + " seats.asset");
            moves = new Texture2D(w, h, TextureFormat.RGBAHalf, false, true) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp, name = c.name + " moves" }; moves.SetPixelData(f.ReadBytes(w * h * 8), 0); moves.Apply(false, false); Save(moves, dir + "/Meshes/" + c.name + " moves.asset");
        }
        var home = new GameObject(c.girls > 0 ? "Crowd" : built.man.venue == "shea" ? "Policemen" : "Cameramen").transform; home.SetParent(root, false);
        Func<string, string, Material> mat = (name, key) =>
        {
            var m = Asset(dir + "/Materials/" + c.name + name + ".mat", "TBRB/People"); foreach (var k in new[] { "_FILM", "_CARD", "_CREW" }) if (k == key) m.EnableKeyword(k); else m.DisableKeyword(k);
            m.SetTexture("_MainTex", Tex(dir, "people.png")); m.SetTexture("_Moves", moves); m.SetTexture("_Seats", seats); m.SetVector("_Ambient", V4(c.ambient, 1)); m.SetVector("_AmbientDark", V4(c.ambientDark, 1)); m.SetFloat("_Girls", Mathf.Max(1, c.girls)); m.SetFloat("_SeatLight", built.man.venue == "abc" ? 1 : 0); m.SetFloat("_Behind", built.man.venue == "abc" ? .6f : 0); if (c.girls > 0) m.SetFloat("_Mood", c.mood);
            if (c.girls > 0) { m.SetVector("_P0", V4(c.dir, 0)); m.SetVector("_C0", V4(c.color, 1)); m.SetVector("_K0", V4(c.dark, 1)); }
            else
            {
                for (int i = 0; i < c.omni.Length && i < 2; i++) { var l = c.omni[i]; m.SetVector("_P" + i, V4(l.pos, l.fall)); m.SetVector("_C" + i, V4(l.color, l.range)); m.SetVector("_K" + i, V4(l.dark, l.range)); }
                m.SetVector("_C2", V4(c.near, c.nearRange)); m.SetFloat("_NearFall", c.nearFall);
            }
            m.SetFloat("_A2C", key == "_CARD" ? 1 : 0); InAir(m, built.man, root.localToWorldMatrix); return m;
        };
        Func<IEnumerable<int>, Bounds> around = who => { var b = new Bounds((Vector3)place[who.First()] + Vector3.up, Vector3.zero); foreach (int i in who) b.Encapsulate((Vector3)place[i] + Vector3.up); b.Expand(3); return b; };
        var all = Enumerable.Range(0, kind.Length); var vs = new List<Vtx>(); var ts = new List<int>();
        if (c.girls == 0) { built.crew.AddRange(place.Select(p => (Vector3)p)); foreach (int i in all) Merge(vs, ts, models[kind[i]], i); Draw(home, c.name, dir, vs.ToArray(), ts.ToArray(), around(all), mat("", "_CREW")); Log(c.name + ": " + kind.Length + " people, " + ts.Count / 3 + " triangles"); return; }

        // the film: 8 girls from 12 sides, shot out of sight below the hall by a small flat camera
        const int Sides = 12; const float W = 1.6f, H = 2.4f; int each = models.Count / c.girls;
        for (int s = 0; s < Sides; s++) for (int g = 0; g < c.girls; g++) Merge(vs, ts, models[g * each], s * c.girls + g);
        var studio = new GameObject("Film studio (for the cards)").transform; studio.SetParent(home, false); studio.localPosition = new Vector3(0, -200, 0);
        var mid = new Vector3(c.girls * W / 2, Sides * H / 2, 0); Draw(studio, c.name + " film", dir, vs.ToArray(), ts.ToArray(), new Bounds(mid, new Vector3(c.girls * W, Sides * H, 3)), mat(" film", "_FILM")); int filmed = ts.Count / 3;
        var rt = Save(new RenderTexture(c.girls * 128, Sides * 192, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear) { name = "crowd film", antiAliasing = 2, useMipMap = true, autoGenerateMips = true, filterMode = FilterMode.Trilinear, anisoLevel = 2, wrapMode = TextureWrapMode.Clamp }, dir + "/Meshes/crowd film.renderTexture");
        var cam = new GameObject("Film camera").AddComponent<Camera>(); cam.transform.SetParent(studio, false); cam.transform.localPosition = mid - Vector3.forward * 4; cam.orthographic = true; cam.orthographicSize = Sides * H / 2; cam.nearClipPlane = .1f; cam.farClipPlane = 8;
        cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.clear; cam.allowHDR = false; cam.useOcclusionCulling = false; cam.cullingMask = 1; cam.depth = -50; cam.targetTexture = rt; built.film = cam;

        // a card at every seat
        var card = mat(" cards", "_CARD"); card.SetTexture("_Film", rt); vs.Clear(); ts.Clear();
        foreach (int i in all) Merge(vs, ts, new Model { v = new[] { 0, 1, 2, 3 }.Select(k => new Vtx { p = place[i], u = Mathf.FloatToHalf(k & 1), v = Mathf.FloatToHalf(k >> 1), start = 0 }).ToArray(), t = new[] { 0, 2, 1, 1, 2, 3 } }, i);
        Draw(home, c.name + " cards", dir, vs.ToArray(), ts.ToArray(), around(all), card);

        // and the real girls, in blocks so the ones behind you aren't drawn
        var girls = mat("", ""); int block = 0, tris = 0;
        foreach (var b in all.Where(i => !flat[i]).GroupBy(i => new Vector3Int(kind[i] % each, Mathf.FloorToInt(place[i].x / 7), Mathf.FloorToInt(place[i].z / 7))))
        {
            vs.Clear(); ts.Clear(); foreach (int i in b) Merge(vs, ts, models[kind[i]], i); tris += ts.Count / 3;
            built.real.Add(Draw(home, c.name + " close " + block++, dir, vs.ToArray(), ts.ToArray(), around(b), girls));
        }
        Log(c.name + ": " + kind.Length + " cards, filmed from " + filmed + " triangles; close-up girls: " + tris + " triangles in " + block + " blocks");
    }

    // The game lights a Beatle with a warm light from one side and a cool one from the other. That goes into light probes
    // over the stage, and the crowd's own dim light into the ones over the seats. Baking lays the probes out; the values are ours.
    public static Action<LightingSettings> Quality;                     // for a scene that also holds something with baked light of its own
    public static bool MovingLight;                                    // set by TBRBExtras
    static void Probes(Manifest man, Transform root)
    {
        var g = new GameObject("Light probes").AddComponent<LightProbeGroup>(); g.transform.SetParent(root, false); var at = new List<Vector3>();
        bool shea = man.venue == "shea";
        if (shea) { for (float z = -76; z <= 52; z += z > -22 && z < 2 ? 3 : 12) for (float x = -48; x <= 48.1f; x += Mathf.Abs(x + .1f) < 12 ? 4 : 12) foreach (float y in new[] { -1.4f, .5f, 2.5f, 7f }) at.Add(new Vector3(x, y, z)); }
        else if (man.venue == "rooftop")
        {
            for (float z = -12; z <= 5; z += 3.4f) for (float x = -16; x <= 20.1f; x += 4) foreach (float y in new[] { .3f, 1.8f, 4.5f }) at.Add(new Vector3(x, y, z));
            for (float x = -44; x <= 60.1f; x += 13) foreach (float z in new[] { 6f, 12, 18 }) foreach (float y in new[] { Road + .3f, Road + 3, Road + 14 }) at.Add(new Vector3(x, y, z));
        }
        else if (man.venue == "cavern")
        {
            for (float z = -3.4f; z <= 20; z += 2.9f) for (float x = -3.4f; x <= 7.5f; x += 2.7f) foreach (float y in new[] { -.9f, .7f, 2.6f }) at.Add(new Vector3(x, y, z));
            for (float x = 9; x <= 18.7f; x += 3.2f) foreach (float z in new[] { 12.5f, 13.9f }) foreach (float y in new[] { .3f, 2 }) at.Add(new Vector3(x, -1.07f + (x - 8) * .602f + y, z));
        }
        else if (man.venue == "abbeyroad01")
        {
            for (float z = -6; z <= 4.4f; z += 2.6f) for (float x = -10.5f; x <= 6.4f; x += 2.8f) foreach (float y in new[] { .2f, 1.8f, 4.6f }) at.Add(new Vector3(x, y, z));
            foreach (float x in new[] { -22.6f, -20.4f, -18.3f, -16.4f, -14, -11.8f }) foreach (float z in new[] { -6.8f, -4, -1.6f }) foreach (float y in new[] { 3.7f, 5.4f }) at.Add(new Vector3(x, y, z));
        }
        else if (man.venue == "abc")
        {
            for (float z = -5.5f; z <= 1.1f; z += 2.2f) for (float x = -7.5f; x <= 7.6f; x += 3) foreach (float y in new[] { .2f, 1.8f, 4 }) at.Add(new Vector3(x, y, z));
            for (float z = 3.5f; z <= 42.6f; z += 6.5f) for (float x = -12; x <= 12.1f; x += 6) { float f = z < 24 ? Mathf.Lerp(-1.25f, -.36f, (z - 3.5f) / 20) : Mathf.Lerp(-.28f, .78f, (z - 25) / 18), up = z > 25 ? 3.2f + (z - 25.9f) * .29f : 3.6f; foreach (float y in new[] { f + .2f, f + 1.9f, up + .3f, up + 2.2f }) at.Add(new Vector3(x, y, Near(z))); }
        }
        else for (float z = -7.5f; z <= 44; z += z < 13 ? 2.5f : 6) for (float x = -12; x <= 12.1f; x += 3) foreach (float y in new[] { -.8f, 1f, 2.5f, 6f }) at.Add(new Vector3(x, y, z));
        foreach (var q in spaces) for (float z = -4; z <= 8.1f; z += 6) for (float x = -5; x <= 5.1f; x += 5) foreach (float y in new[] { .2f, 1.8f, 4 }) at.Add(q.root.localPosition + new Vector3(x, y, z));      // the spaces have their own light for people
        g.probePositions = at.ToArray();
        // A set that was baked before keeps its probes. The values are written into the asset as data: the LightProbes.bakedProbes
        // setter takes the whole editor down when probes are baked a second time.
        string kept = Path.ChangeExtension(SceneManager.GetActiveScene().path, null) + "/LightingData.asset";
        Func<LightProbes> find = () => AssetDatabase.LoadAllAssetsAtPath(kept).OfType<LightProbes>().FirstOrDefault(); var probes = find();
        if (probes == null)
        {
            var ls = new LightingSettings { name = "probes", bakedGI = true, realtimeGI = false, lightmapper = LightingSettings.Lightmapper.ProgressiveCPU, directSampleCount = 1, indirectSampleCount = 8, environmentSampleCount = 1, maxBounces = 1, ao = false };
            if (Quality != null) Quality(ls); Lightmapping.lightingSettings = ls; Step("bake the light probes"); bool ok = Lightmapping.Bake(); probes = find(); if (probes == null) { Log("PROBLEM: the light probes didn't bake (" + ok + ")"); return; }
        }
        Func<Manifest, string, SphericalHarmonicsL2> shOf = (from, who) =>
        {
            var s = new SphericalHarmonicsL2(); var p = from.people.FirstOrDefault(x => x.name == who); if (p == null) return s;
            var amb = C(p.ambient); s.AddAmbientLight(amb.linear);
            foreach (var l in p.lights) { var c = new Color(Mathf.Min(l.color[0] + amb.r, 2), Mathf.Min(l.color[1] + amb.g, 2), Mathf.Min(l.color[2] + amb.b, 2)).linear - amb.linear; s.AddDirectionalLight(-V(l.dir), c, 1); }
            return s;
        };
        Func<string, SphericalHarmonicsL2> sh = who => shOf(man, who); var band = sh("paul"); var seats = sh("crowd"); var theirs = spaces.Select(q => shOf(q.man, "paul")).ToArray(); if (shea) { seats *= .6f; seats.AddAmbientLight(new Color(.05f, .11f, .24f).linear * 1.5f); } Step("set the light probes");
        var data = new SerializedObject(probes); var where = data.FindProperty("m_Data.m_Positions"); var vals = data.FindProperty("m_BakedCoefficients");
        if (where == null || vals == null || where.arraySize < at.Count || vals.arraySize != where.arraySize) { Log("PROBLEM: the light probes don't match this set (" + (vals == null ? -1 : vals.arraySize) + " of " + at.Count + "): delete " + kept + " and build again"); return; }
        // probes somebody put in the same scene keep their own light
        Func<Vector3, Vector3Int> near = p => Vector3Int.RoundToInt(p * 20); var ours = new HashSet<Vector3Int>(at.Concat(at.Select(p => p + Vector3.one * .01f)).Concat(at.Select(p => p - Vector3.one * .01f)).Select(near)); int set = 0;
        for (int i = 0; i < vals.arraySize; i++)
        {
            var q = root.InverseTransformPoint(where.GetArrayElementAtIndex(i).vector3Value); if (!ours.Contains(near(q))) continue; set++; float t = man.venue == "rooftop" ? 0 : man.venue == "cavern" || man.venue == "abc" ? Mathf.InverseLerp(1.5f, 5, q.z) : shea ? Mathf.InverseLerp(6, 14, new Vector2(q.x, q.z + 11).magnitude) : Mathf.InverseLerp(9, 14, q.z); var v = band * (1 - t) + seats * t; for (int n = 0; n < spaces.Count; n++) if ((spaces[n].root.localPosition - q).sqrMagnitude < 1600) v = theirs[n]; var e = vals.GetArrayElementAtIndex(i); var end = e.GetEndProperty(); int k = 0;
            while (e.Next(true) && !SerializedProperty.EqualContents(e, end) && k < 27) if (e.propertyType == SerializedPropertyType.Float) { e.floatValue = v[k / 9, k % 9]; k++; }
            if (k != 27) { Log("PROBLEM: light probe data isn't laid out as expected (" + k + ")"); return; }
        }
        data.ApplyModifiedPropertiesWithoutUndo(); EditorUtility.SetDirty(probes); AssetDatabase.SaveAssets();
        // where the light on people changes, lamps do it instead (TBRBLights), and probes would only add their own to it
        if (MovingLight && set == vals.arraySize) { Lightmapping.lightingDataAsset = null; Log("no light probes: lamps light the people here"); return; }
        if (MovingLight) Log("PROBLEM: " + (vals.arraySize - set) + " light probes in this scene are somebody else's, so they stay, and people near them get their light too");
        Step("use the light probes"); Lightmapping.lightingDataAsset = AssetDatabase.LoadAssetAtPath<LightingDataAsset>(kept);
        Log(set + " of " + vals.arraySize + " light probes carry the band's and the crowd's light");
    }
}
#endif
