// TBRB > Worlds > Build I Am the Walrus: makes the scene from walrus.json, walrus.bytes and Textures (tbrb_clip_importer/unity_walrus.py).
// Building again replaces only "walrus set", and keeps where you put the board and your own song. The VRCWorld with its world ID and anything you added yourself stay.
#if UDONSHARP
using System; using System.Collections.Generic; using System.IO; using System.Linq; using UdonSharp; using UdonSharpEditor; using UnityEditor; using UnityEditor.SceneManagement; using UnityEngine; using UnityEngine.Rendering; using UnityEngine.SceneManagement;

public static class TBRBWalrusBuilder
{
    [Serializable] public class File_ { public float @long, fade, rim; public float[] cues, keys, effects, colours, pan; public Back[] backdrops; public Layer[] wall; }
    [Serializable] public class Back { public string name; public Layer[] layers; }
    [Serializable] public class Layer { public string name, tex; public int blend, at, verts, tris; public float[] color, uv, slide, warp, circle, from; public float yaw, spin, fade, beat; public bool fades; }
    const string Set = "walrus set"; const float Down = -3000;
    static readonly int[] Picks = { 33, 1, 3 | 128, 5 | 128, 9, 17 };
    static readonly string[] PickNames = { "Wall", "Clouds", "Waves", "Bullseye", "Stripes", "Dots" };

    static string Home()                                               // wherever this script's folder was put
    {
        string at = AssetDatabase.FindAssets("TBRBWalrusBuilder t:MonoScript").Select(AssetDatabase.GUIDToAssetPath).First(p => p.EndsWith("/TBRBWalrusBuilder.cs")); return Path.GetDirectoryName(Path.GetDirectoryName(at)).Replace('\\', '/');
    }
    static bool Programs(string home)                                  // UdonSharp needs a program asset beside each script
    {
        bool ready = true;
        foreach (var n in new[] { "TBRBWalrus", "TBRBWalrusButton" })
        {
            string at = home + "/" + n + ".asset"; if (AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(at)) continue;
            var a = ScriptableObject.CreateInstance<UdonSharpProgramAsset>(); a.sourceCsScript = AssetDatabase.LoadAssetAtPath<MonoScript>(home + "/" + n + ".cs"); AssetDatabase.CreateAsset(a, at); ready = false;
        }
        if (!ready) { AssetDatabase.SaveAssets(); UdonSharpProgramAsset.CompileAllCsPrograms(true); }
        return ready;
    }
    static Vector4 V(float[] a, int n = 4) { return new Vector4(n > 0 && a.Length > 0 ? a[0] : 0, n > 1 && a.Length > 1 ? a[1] : 0, n > 2 && a.Length > 2 ? a[2] : 0, n > 3 && a.Length > 3 ? a[3] : 0); }

    static Mesh Shape(Layer l, byte[] b, bool film)
    {
        var f = new float[l.verts * 9]; Buffer.BlockCopy(b, l.at, f, 0, f.Length * 4); var t = new int[l.tris * 3]; Buffer.BlockCopy(b, l.at + f.Length * 4, t, 0, t.Length * 4); var all = Enumerable.Range(0, l.verts).ToArray();
        var m = new Mesh { name = l.name, vertices = all.Select(i => new Vector3(f[i * 9], f[i * 9 + 1], f[i * 9 + 2])).ToArray(), uv = all.Select(i => new Vector2(f[i * 9 + 3], f[i * 9 + 4])).ToArray() };
        m.SetUVs(1, all.Select(i => new Vector4(f[i * 9 + 5], f[i * 9 + 6], f[i * 9 + 7], f[i * 9 + 8])).ToList()); m.triangles = t;
        if (film) m.bounds = new Bounds(new Vector3(0, 0, 5), new Vector3(4, 4, 2)); else { m.RecalculateNormals(); m.RecalculateBounds(); }
        return m;
    }
    static T Keep<T>(T thing, string path) where T : UnityEngine.Object    // written over the old one, so what points at it still does
    {
        var old = AssetDatabase.LoadAssetAtPath<T>(path); if (!old) { AssetDatabase.CreateAsset(thing, path); return thing; }
        EditorUtility.CopySerialized(thing, old); old.name = Path.GetFileNameWithoutExtension(path); EditorUtility.SetDirty(old); return old;
    }
    static MeshRenderer Thing(string name, Transform home, Mesh mesh, Material mat)
    {
        var g = new GameObject(name); g.transform.SetParent(home, false); g.AddComponent<MeshFilter>().sharedMesh = mesh; var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = mat;
        r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; r.allowOcclusionWhenDynamic = false; return r;
    }
    static void Textures(string home)
    {
        // by file, not by "t:Texture2D": a picture whose .meta says nothing is imported as a cube map, and isn't a Texture2D then
        var all = Directory.GetFiles(Path.GetFullPath(home + "/Textures"), "*.png").Select(x => home + "/Textures/" + Path.GetFileName(x)).ToList(); all.Add(home + "/TBRBPanelWalrus.png");
        foreach (var p in all)
        {
            string f = Path.GetFileName(p); var ti = AssetImporter.GetAtPath(p) as TextureImporter; if (ti == null) continue; bool strip = f == "gradients.png", card = f == "TBRBPanelWalrus.png"; ti.textureType = TextureImporterType.Default; ti.textureShape = TextureImporterShape.Texture2D;
            // the shaders work in display colours, so pictures come in as they are
            ti.sRGBTexture = false; if (card) { ti.alphaSource = TextureImporterAlphaSource.FromInput; ti.maxTextureSize = 2048; } ti.alphaIsTransparency = false; ti.mipmapEnabled = !strip; ti.streamingMipmaps = !strip; ti.anisoLevel = card ? 8 : 4; ti.wrapMode = strip || card ? TextureWrapMode.Clamp : TextureWrapMode.Repeat; ti.npotScale = strip ? TextureImporterNPOTScale.None : TextureImporterNPOTScale.ToNearest;
            ti.textureCompression = strip ? TextureImporterCompression.Uncompressed : TextureImporterCompression.CompressedHQ; if (AssetDatabase.WriteImportSettingsIfDirty(p)) ti.SaveAndReimport();
        }
    }

    [MenuItem("TBRB/Worlds/Build I Am the Walrus")]
    static void Menu()
    {
        string home = Home();
        if (!File.Exists(Path.GetFullPath(home + "/walrus.json"))) { EditorUtility.DisplayDialog("I Am the Walrus", "walrus.json isn't in " + home + ". Export the set from your own game files first (docs/unity-worlds.md).", "OK"); return; }
        if (!Programs(home) || EditorApplication.isCompiling) { EditorUtility.DisplayDialog("I Am the Walrus", "The scripts are being prepared. Wait until Unity is done, then choose Build I Am the Walrus once more.", "OK"); return; }
        if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
        try { Build(home); }
        catch (Exception e) { Debug.LogException(e); EditorUtility.DisplayDialog("I Am the Walrus", "It stopped: " + e.Message, "OK"); }
        finally { EditorUtility.ClearProgressBar(); }
    }

    static void Build(string home)
    {
        EditorUtility.DisplayProgressBar("I Am the Walrus", "Pictures", .1f); Textures(home);
        var man = JsonUtility.FromJson<File_>(File.ReadAllText(Path.GetFullPath(home + "/walrus.json"))); var bytes = File.ReadAllBytes(Path.GetFullPath(home + "/walrus.bytes")); string made = home + "/Built", path = home + "/Walrus.unity"; if (!AssetDatabase.IsValidFolder(made)) AssetDatabase.CreateFolder(home, "Built");
        Func<string, Texture2D> pic = f => { var t = AssetDatabase.LoadAssetAtPath<Texture2D>(home + "/Textures/" + f); if (!t) throw new Exception("Textures/" + f + " is missing"); return t; };
        Func<string, Shader> shader = n => { var s = Shader.Find(n); if (!s) throw new Exception("the shader " + n + " is missing"); return s; };
        Shader film_ = shader("TBRB/Walrus Film"), sky_ = shader("TBRB/Walrus Sky"), wall_ = shader("TBRB/Walrus Wall"), look_ = shader("TBRB/Walrus Look");
        var scene = File.Exists(Path.GetFullPath(path)) ? EditorSceneManager.OpenScene(path) : EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        AudioClip clip = null; bool moved = false; var stood = new Vector3(); var faced = Quaternion.identity; foreach (var old in scene.GetRootGameObjects().Where(g => g.name == Set).ToArray()) { var a = old.GetComponentInChildren<AudioSource>(true); if (a) clip = a.clip; var p = old.transform.Find("Show/Panel"); if (p && Vector3.Distance(p.localPosition, new Vector3(-3.1f, 1.4f, -1.6f)) > .05f) { moved = true; stood = p.localPosition; faced = p.localRotation; } UnityEngine.Object.DestroyImmediate(old); }
        var root = new GameObject(Set).transform; EditorUtility.DisplayProgressBar("I Am the Walrus", "Backdrops", .4f);

        // ---- the layers and the camera that films them, far below everything
        var far = new GameObject("Film").transform; far.SetParent(root, false); far.position = new Vector3(0, Down, 0); var backs = new List<GameObject>(); int order = 0;
        foreach (var b in man.backdrops)
        {
            var g = new GameObject(b.name).transform; g.SetParent(far, false); backs.Add(g.gameObject);
            foreach (var l in b.layers)
            {
                var m = new Material(film_) { name = l.name, renderQueue = 3000 + order }; m.SetTexture("_MainTex", pic(l.tex)); m.SetVector("_Layer", V(l.color)); m.SetVector("_Size", V(l.uv)); m.SetVector("_Slide", V(l.slide, 2)); m.SetFloat("_Yaw", l.yaw); m.SetFloat("_Spin", l.spin); m.SetVector("_From", V(l.from, 3)); m.SetVector("_Circle", V(l.circle));
                m.SetVector("_Warp", V(l.warp, 2)); m.SetFloat("_Rim", man.rim); m.SetFloat("_FadeEnd", l.fade); m.SetFloat("_Fades", l.fades ? 1 : 0); m.SetFloat("_Beat", l.beat); m.SetFloat("_Dst", l.blend == 4 ? 1 : 10);
                var r = Thing(l.name, g, Keep(Shape(l, bytes, true), made + "/" + l.name + ".asset"), Keep(m, made + "/" + l.name + ".mat")); r.sortingOrder = order++;
            }
        }
        string rp = made + "/film.renderTexture"; var rt = AssetDatabase.LoadAssetAtPath<RenderTexture>(rp); if (!rt) { rt = new RenderTexture(2048, 2048, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear) { antiAliasing = 1, useMipMap = false, filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp }; AssetDatabase.CreateAsset(rt, rp); }
        var cam = new GameObject("Camera").AddComponent<Camera>(); cam.transform.SetParent(far, false); cam.orthographic = true; cam.orthographicSize = 1; cam.aspect = 1; cam.nearClipPlane = .1f; cam.farClipPlane = 10; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.black; cam.targetTexture = rt; cam.cullingMask = 1; cam.allowHDR = cam.allowMSAA = cam.useOcclusionCulling = false; cam.depth = -20;

        // ---- the dome, the concrete, the effects
        var ball = new Mesh { name = "dome" }; var v = new List<Vector3>(); var tr = new List<int>(); const int A = 32, B = 16;
        for (int i = 0; i <= B; i++) for (int j = 0; j <= A; j++) { float p = Mathf.PI * i / B, q = 2 * Mathf.PI * j / A; v.Add(new Vector3(Mathf.Sin(p) * Mathf.Cos(q), Mathf.Cos(p), Mathf.Sin(p) * Mathf.Sin(q))); }
        for (int i = 0; i < B; i++) for (int j = 0; j < A; j++) { int a = i * (A + 1) + j, d = a + A + 1; tr.AddRange(new[] { a, d, a + 1, a + 1, d, d + 1 }); }
        ball.SetVertices(v); ball.SetTriangles(tr, 0); ball.bounds = new Bounds(Vector3.zero, Vector3.one * 5000);
        var sm = new Material(sky_); sm.SetTexture("_MainTex", rt); sm.SetFloat("_Rim", man.rim); Thing("Sky", root, Keep(ball, made + "/dome.asset"), Keep(sm, made + "/sky.mat"));
        var stone = man.wall.Select(l => { var m = new Material(wall_); m.SetTexture("_MainTex", pic(l.tex)); return Thing(l.name, root, Keep(Shape(l, bytes, false), made + "/" + l.name + ".asset"), Keep(m, made + "/" + l.name + ".mat")); }).ToArray(); stone[1].gameObject.AddComponent<MeshCollider>();
        var size = stone[0].GetComponent<MeshFilter>().sharedMesh.bounds; var solid = new GameObject("Edges").transform; solid.SetParent(root, false);
        Action<Vector3, Vector3> box = (c, s) => { var b = solid.gameObject.AddComponent<BoxCollider>(); b.center = c; b.size = s; };
        box(new Vector3(size.center.x, -.25f, size.center.z), new Vector3(size.size.x + 1, .5f, size.size.z + 1)); foreach (int k in new[] { -1, 1 }) { box(new Vector3(size.center.x + k * (size.extents.x + .25f), 6, size.center.z), new Vector3(.5f, 13, size.size.z + 1)); box(new Vector3(size.center.x, 6, size.center.z + k * (size.extents.z + .25f)), new Vector3(size.size.x + 1, 13, .5f)); }
        var flat = new Mesh { name = "screen", vertices = new[] { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(.5f, .5f), new Vector3(-.5f, .5f) }, triangles = new[] { 0, 2, 1, 0, 3, 2 }, bounds = new Bounds(Vector3.zero, Vector3.one * 5000) };
        var lm = new Material(look_); lm.SetTexture("_Strips", pic("gradients.png")); lm.SetTexture("_Noise", pic("noise_mono.png")); lm = Keep(lm, made + "/look.mat"); var screen = Thing("Effects", root, Keep(flat, made + "/screen.asset"), lm); screen.gameObject.SetActive(false);

        // ---- the show
        EditorUtility.DisplayProgressBar("I Am the Walrus", "Buttons", .7f); var desk = new GameObject("Show").transform; desk.SetParent(root, false); var show = desk.gameObject.AddUdonSharpComponent<TBRBWalrus>();
        show.length = man.@long; show.cues = man.cues; show.picks = Picks; show.keys = man.keys; show.looks = man.effects; show.colours = man.colours; show.swingFrom = man.pan[0]; show.swingTo = man.pan[1]; show.swingLong = man.pan[2]; show.fadeLong = man.fade; show.backdrops = backs.ToArray(); show.wall = stone[1].gameObject; show.ground = stone[0].gameObject; show.lookScreen = screen.gameObject; show.look = lm; show.film = cam; show.filmPicture = rt;
        var sound = new GameObject("Song (put your own clip here)").AddComponent<AudioSource>(); sound.transform.SetParent(desk, false); sound.playOnAwake = false; sound.spatialBlend = 0; sound.volume = .5f; sound.clip = clip; show.song = sound;

        // ---- the buttons (context/BUTTONS.md), on a board with the loading screen's sky. Cells are counted as in tools/make_walrus_panel.py
        const float Wide = 1.86f, High = 1.32f; var spawn = new Vector3(0, .05f, -4.6f); var card = new GameObject("Panel").transform; card.SetParent(desk, false); card.localPosition = new Vector3(-1.75f, 1.42f, -2.9f); var way = card.localPosition - spawn; way.y = 0; card.localRotation = Quaternion.LookRotation(way); if (moved) { card.localPosition = stood; card.localRotation = faced; }      // where you last put it
        var was = AssetDatabase.LoadAssetAtPath<Material>(made + "/board.mat"); float sky = was && was.HasProperty("_Sky") ? was.GetFloat("_Sky") : 1; var bm = new Material(shader("TBRB/Walrus Board")); bm.SetFloat("_Sky", sky); bm.SetFloat("_Wide", Wide / High); bm = Keep(bm, made + "/board.mat");
        var pm = new Material(shader("TBRB/Walrus Label")); pm.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(home + "/TBRBPanelWalrus.png")); pm = Keep(pm, made + "/panel.mat"); var dark = Keep(new Material(Shader.Find("Unlit/Color")) { color = new Color(.05f, .043f, .07f) }, made + "/dark.mat");
        Func<string, float, float, float, float, float, Rect, Material, GameObject> quad = (n, x, y, z, w, h, uv, m) =>
        {
            float X = w / 2, Y = h / 2; string key = made + "/quad " + n + ".asset"; var q = new Mesh { name = n, vertices = new[] { new Vector3(-X, -Y, 0), new Vector3(X, -Y, 0), new Vector3(-X, Y, 0), new Vector3(X, Y, 0) }, uv = new[] { new Vector2(uv.xMin, uv.yMin), new Vector2(uv.xMax, uv.yMin), new Vector2(uv.xMin, uv.yMax), new Vector2(uv.xMax, uv.yMax) }, triangles = new[] { 0, 2, 1, 1, 2, 3 } }; q.RecalculateBounds();
            var r = Thing(n, card, Keep(q, key), m); r.transform.localPosition = new Vector3(x, y, z); return r.gameObject;
        };
        quad("Board", 0, 0, 0, Wide, High, new Rect(0, 0, 1, 1), bm);
        foreach (var k in new[] { new[] { 0, 0, .021f, Wide + .03f, High + .03f, .04f }, new[] { 0, -.98f, .03f, .08f, .8f, .04f } }) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = "Back"; g.transform.SetParent(card, false); g.transform.localPosition = new Vector3(k[0], k[1], k[2]); g.transform.localScale = new Vector3(k[3], k[4], k[5]); var r = g.GetComponent<MeshRenderer>(); r.sharedMaterial = dark; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; }
        int cell = 0; const float E = .001f; Func<int, float, Rect> at = (n, share) => new Rect(n % 4 * .25f + E, 1 - (n / 4 + 1) * .125f + .125f * (1 - share) / 2 + E, .25f - 2 * E, .125f * share - 2 * E);
        Func<string, string, string, int, float, float, GameObject[]> button = (name, press, tells, states, x, y) =>
        {
            var g = new GameObject(name); g.transform.SetParent(card, false); g.transform.localPosition = new Vector3(x, y, -.012f); var c = g.AddComponent<BoxCollider>(); c.size = new Vector3(.4f, .2f, .05f); c.isTrigger = true;
            var u = g.AddUdonSharpComponent<TBRBWalrusButton>(); u.show = show; u.press = press; UdonSharpEditorUtility.CopyProxyToUdon(u); var ub = UdonSharpEditorUtility.GetBackingUdonBehaviour(u); ub.InteractionText = tells; EditorUtility.SetDirty(ub);
            var faces = new GameObject[states]; for (int i = 0; i < states; i++) { faces[i] = quad(name + " " + i, x, y, -.012f, .4f, .2f, at(cell++, 1), pm); faces[i].SetActive(i == 0); } return faces;
        };
        Func<int, float> col = i => (i - 1.5f) * .42f; const float R1 = .27f, R2 = -.02f, R3 = -.42f;
        var picks = new List<GameObject>(button("Song show", "Show", "Play the song's show from the start", 2, col(0), R1)); for (int i = 0; i < 6; i++) picks.AddRange(button(PickNames[i], "Pick" + i, "Backdrop: " + PickNames[i].ToLower(), 2, col((i + 1) % 4), i < 3 ? R1 : R2)); show.pickFaces = picks.ToArray();
        show.colourFaces = button("Colour", "NextColour", "Colour: next one", 4, col(3), R2); show.effectFaces = button("Effects", "Effect", "Picture effects on or off (they flash)", 2, -.21f, R3); show.floorFaces = button("Floor", "Floor", "Keep the floor when the wall is gone, or not", 2, .21f, R3);
        quad("For everyone", 0, R1 + .138f, -.012f, .4f, .06f, at(cell++, .3f), pm); quad("Just for you", 0, R3 + .138f, -.012f, .4f, .06f, at(cell++, .3f), pm); quad("Title", 0, .55f, -.012f, .9f, .135f, at(cell++, .3f), pm);
        UdonSharpEditorUtility.CopyProxyToUdon(show); EditorUtility.SetDirty(show);
        for (int i = 1; i < backs.Count; i++) backs[i].SetActive(false);       // as the show begins: the wall in front of the clouds

        // ---- what avatars are lit by, and where people arrive
        RenderSettings.skybox = null; RenderSettings.fog = false; RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(.78f, .74f, .62f); RenderSettings.ambientEquatorColor = new Color(.56f, .53f, .47f); RenderSettings.ambientGroundColor = new Color(.32f, .34f, .36f); RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom; RenderSettings.reflectionIntensity = 0;
        string told = ""; if (!scene.GetRootGameObjects().Any(g => g.GetComponentsInChildren<Component>(true).Any(c => c && c.GetType().Name == "VRCSceneDescriptor")))
        {
            var world = AssetDatabase.FindAssets("VRCWorld t:Prefab").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("/VRCWorld.prefab"));
            if (world != null) ((GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(world))).transform.position = spawn; else told = "\n\nVRChat's VRCWorld prefab wasn't found: add it by hand.";
        }
        if (!scene.GetRootGameObjects().Any(g => g.CompareTag("MainCamera"))) { var main = new GameObject("Main Camera") { tag = "MainCamera" }.AddComponent<Camera>(); main.transform.position = spawn + Vector3.up * 1.6f; main.clearFlags = CameraClearFlags.SolidColor; main.backgroundColor = Color.black; main.nearClipPlane = .05f; main.farClipPlane = 1000; main.fieldOfView = 60; main.allowHDR = false; main.gameObject.AddComponent<AudioListener>(); }
        AssetDatabase.SaveAssets(); EditorSceneManager.MarkSceneDirty(scene); EditorSceneManager.SaveScene(scene, path);
        EditorUtility.ClearProgressBar(); if (UdonSharpProgramAsset.AnyUdonSharpScriptHasError()) told += "\n\nUdonSharp has a compile error: look in the Console."; EditorUtility.DisplayDialog("I Am the Walrus", "The world is built: " + path + "\nPress Play to see it." + told, "OK");
    }
}
#endif
