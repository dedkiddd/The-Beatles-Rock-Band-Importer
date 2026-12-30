// Makes the green screens from green.json and green.bytes (tbrb_clip_importer/unity_green.py): a prefab each, with one looping clip.
// Then their camera, the screen itself and the buttons. TBRBWorldShow calls it when it builds Abbey Road and finds abbeyroad01/green.
#if UDONSHARP
using System; using System.Collections.Generic; using System.IO; using System.Linq; using UdonSharpEditor; using UnityEditor; using UnityEditor.Animations; using UnityEngine; using UnityEngine.Rendering;

public static class TBRBGreenBuilder
{
    [Serializable] public class File_ { public Scene_[] scenes; }
    [Serializable] public class Eye_ { public float[] pos, dir, up; public float lens; }
    [Serializable] public class Scene_ { public Eye_ eye; public string name; public float @long; public Node[] nodes; public Mat[] mats; public Draw[] draws; public Track[] tracks; public float filmLens, partLong; public int filmNode; public float[] ink, look; }
    [Serializable] public class Node { public string name; public int parent; public float[] pos, rot, size; }
    [Serializable] public class Lamp { public int type; public float[] pos, dir, color; public float range, fall; }
    [Serializable] public class Mat { public string name, tex; public int blend, z; public bool prelit, repeat; public float cut; public float[] color, uv, move, tint, ambient, adjust, flip; public Lamp[] lights; }
    [Serializable] public class Part { public bool align, stretch; public float stretchBy; }
    [Serializable] public class Draw { public string name, kind; public int node, mat, verts, at, tris, count, order, hide; public bool shown, film; public float bend; public float[] force; public Part part; }
    [Serializable] public class Track { public string on, what; public int ix, size; public bool step; public float[] keys; }

    // the favourites and their versions, by name. In the order of the buttons
    static readonly string[][] Favourites = { new[] { "cloudy" }, new[] { "vines01" }, new[] { "russr" }, new[] { "rhelter" }, new[] { "kaleido01", "kaleido02", "rkaleido03", "lucykaleido", "withinkaleido" }, new[] { "fireworks01", "fireworks02" }, new[] { "cometogether", "cometogether2" } };
    static readonly string[] FavouriteNames = { "Clouds", "Vines", "USSR", "Helter", "Kaleido", "Fireworks", "Come Together" };
    // what the game fades out for a green screen (wall.anim, roomhide.anim), by its materials
    static readonly string[] Walls = { "white_wall", "brick_wall", "electrical", "side_board", "control_room_wall", "details", "grey_", "grill", "white_metal", "dark_wood", "floor_door", "cabot_cloth", "window_", "black_", "lightpole", "ceiling", "oc_", "soundwall", "clock", "beams", "spot_lens" };
    const float Down = -3000;                                          // where they stand: under everything, past what anybody can see

    static float[] F(byte[] b, int at, int n) { var v = new float[n]; Buffer.BlockCopy(b, at, v, 0, n * 4); return v; }
    static Vector4 V(float[] a, int o = 0, int n = 4) { return new Vector4(a[o], a[o + 1], n > 2 ? a[o + 2] : 0, n > 3 ? a[o + 3] : 0); }

    static Mesh Shape(Scene_ s, Draw d, byte[] b)
    {
        var m = new Mesh { name = d.name };
        if (d.kind == "mask")
        {
            m.vertices = new[] { new Vector3(-.6f, .36f, 1), new Vector3(.6f, .36f, 1), new Vector3(.6f, -.36f, 1), new Vector3(-.6f, -.36f, 1) }; m.normals = Enumerable.Repeat(Vector3.back, 4).ToArray();
            // the picture fills just what the camera sees, so it runs on a little past the edges
            float x = .5f * .6f / .4802f, y = .5f * .36f / .2701f; m.uv = new[] { new Vector2(.5f - x, .5f - y), new Vector2(.5f + x, .5f - y), new Vector2(.5f + x, .5f + y), new Vector2(.5f - x, .5f + y) }; m.triangles = new[] { 0, 1, 2, 0, 2, 3 };
        }
        else if (d.kind == "mesh")
        {
            var a = F(b, d.at, d.verts * 15); var t = new ushort[d.tris * 3]; Buffer.BlockCopy(b, d.at + d.verts * 60, t, 0, d.tris * 6); Func<int, int, Vector3> v3 = (i, o) => new Vector3(a[i * 15 + o], a[i * 15 + o + 1], a[i * 15 + o + 2]); var all = Enumerable.Range(0, d.verts).ToArray();
            m.vertices = all.Select(i => v3(i, 0)).ToArray(); m.normals = all.Select(i => v3(i, 3)).ToArray(); m.uv = all.Select(i => new Vector2(a[i * 15 + 6], a[i * 15 + 7])).ToArray();
            m.colors = all.Select(i => new Color(a[i * 15 + 8], a[i * 15 + 9], a[i * 15 + 10], a[i * 15 + 11])).ToArray(); m.SetUVs(1, all.Select(i => (Vector4)v3(i, 12)).ToList()); m.triangles = t.Select(i => (int)i).ToArray();
        }
        else
        {
            const int R = 28; var a = F(b, d.at, d.count * R); int n = d.count * 4; var p = new List<Vector3>(n); var g = new List<Vector3>(n); var uv = new List<Vector2>(n); var u = Enumerable.Range(0, 6).Select(i => new List<Vector4>(n)).ToArray(); var t = new List<int>(d.count * 6); m.indexFormat = IndexFormat.UInt32;
            for (int i = 0; i < d.count; i++)
            {
                int o = i * R; for (int k = 0; k < 4; k++)
                {
                    p.Add(new Vector3(a[o + 2], a[o + 3], a[o + 4])); g.Add(new Vector3(a[o + 12], a[o + 13], a[o + 14])); uv.Add(new Vector2(k == 1 || k == 2 ? 1 : 0, k < 2 ? 1 : 0));
                    u[0].Add(new Vector4(a[o], a[o + 1], a[o + 8], a[o + 9])); u[1].Add(new Vector4(a[o + 2], a[o + 3], a[o + 4], a[o + 10])); u[2].Add(new Vector4(a[o + 5], a[o + 6], a[o + 7], a[o + 11])); for (int c = 0; c < 3; c++) u[3 + c].Add(V(a, o + 16 + c * 4));
                }
                t.AddRange(new[] { i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3 });
            }
            m.SetVertices(p); m.SetNormals(g); m.SetUVs(0, uv); for (int c = 0; c < 6; c++) m.SetUVs(1 + c, u[c]); m.SetTriangles(t, 0);
        }
        m.bounds = new Bounds(new Vector3(0, 0, 50), Vector3.one * 400); return m;
    }

    static Material Look(Mat g, Draw d, float loop, Func<string, Texture> tex)
    {
        var m = new Material(Shader.Find("TBRB/Green")) { name = d.name, renderQueue = 3000 }; if (!string.IsNullOrEmpty(g.tex)) m.SetTexture("_MainTex", tex(g.tex));
        m.SetVector("_Color", V(g.color)); m.SetVector("_Tint", V(g.tint)); m.SetVector("_UV", V(g.uv)); m.SetVector("_Move", V(g.move, 0, 2)); m.SetVector("_Ambient", V(g.ambient, 0, 3)); m.SetFloat("_Cut", g.cut); m.SetFloat("_Prelit", g.prelit && d.kind == "mesh" ? 1 : 0); m.SetFloat("_Wrap", g.repeat ? 1 : 0); m.SetFloat("_Bend", d.bend); m.SetFloat("_Long", loop);
        var reach = new float[6]; for (int i = 0; i < g.lights.Length && i < 3; i++) { var l = g.lights[i]; var at = V(l.type == 1 ? l.dir : l.pos, 0, 3); at.w = l.type; m.SetVector("_L" + i, at); m.SetVector("_C" + i, V(l.color, 0, 3)); reach[i * 2] = l.range; reach[i * 2 + 1] = l.fall; }
        m.SetVector("_R0", V(reach)); m.SetVector("_R1", V(reach, 4, 2)); if (g.adjust.Length == 12) for (int i = 0; i < 4; i++) m.SetVector(new[] { "_A0", "_A1", "_A2", "_AV" }[i], V(g.adjust, i * 3, 3));
        if (g.flip != null && g.flip.Length == 4) m.SetVector("_Flip", V(g.flip));
        // the game's blend modes: 1 solid, 2 add, 3 see-through, 4 add by alpha, 5 take away (whatever its alpha says), 6 multiply
        var mix = g.blend == 0 ? new[] { 0, 1 } : g.blend == 1 ? new[] { 1, 0 } : g.blend == 2 ? new[] { 1, 1 } : g.blend == 4 ? new[] { 5, 1 } : g.blend == 5 ? new[] { 1, 1 } : g.blend == 6 ? new[] { 2, 0 } : new[] { 5, 10 };
        m.SetFloat("_Op", g.blend == 5 ? 2 : 0); m.SetFloat("_Src", mix[0]); m.SetFloat("_Dst", mix[1]); m.SetFloat("_ZWrite", g.z == 1 || g.z == 3 ? 1 : 0); m.SetFloat("_ZTest", g.z == 0 || g.z == 3 ? 8 : 4);
        m.SetFloat("_Cull", d.hide); if (d.kind == "part") { m.SetVector("_Part", new Vector4(1, d.part.align ? 1 : 0, d.part.stretch ? d.part.stretchBy : 0, 0)); m.SetVector("_Force", V(d.force, 0, 3)); }
        return m;
    }

    static AnimationCurve Line(float[] k, int size, int o, bool step)
    {
        int n = k.Length / (size + 1); var t = new List<float>(); var v = new List<float>();
        for (int i = 0; i < n; i++)
        {
            float a = k[i * (size + 1)], b = k[i * (size + 1) + 1 + o]; if (t.Count > 0 && a <= t[t.Count - 1] + 1e-5f) { v[v.Count - 1] = b; continue; }
            if (v.Count > 0 && step && v[v.Count - 1] == b) continue; if (v.Count > 1 && v[v.Count - 1] == b && v[v.Count - 2] == b) { t[t.Count - 1] = a; continue; } t.Add(a); v.Add(b);
        }
        var c = new Keyframe[t.Count]; for (int i = 0; i < c.Length; i++)
        {
            float left = i > 0 ? (v[i] - v[i - 1]) / (t[i] - t[i - 1]) : 0, right = i + 1 < c.Length ? (v[i + 1] - v[i]) / (t[i + 1] - t[i]) : 0;
            c[i] = step ? new Keyframe(t[i], v[i], float.PositiveInfinity, float.PositiveInfinity) : new Keyframe(t[i], v[i], left, right);
        }
        return new AnimationCurve(c);
    }

    // the seconds, starting over each time the bits do
    static AnimationCurve Clock(float whole, float bits)
    {
        var k = new List<Keyframe>(); int n = Mathf.Max(1, Mathf.RoundToInt(whole / bits));
        for (int i = 0; i < n; i++) { k.Add(new Keyframe(i * whole / n, 0, i > 0 ? float.PositiveInfinity : 1, 1)); k.Add(new Keyframe((i + 1) * whole / n - .0005f, bits, 1, i + 1 < n ? float.PositiveInfinity : 1)); }
        return new AnimationCurve(k.ToArray());
    }
    static void Eye(GameObject g, RenderTexture to, float lens, float far, Color clear, int depth)
    {
        var c = g.AddComponent<Camera>(); c.fieldOfView = lens; c.nearClipPlane = .02f; c.farClipPlane = far; c.clearFlags = CameraClearFlags.SolidColor; c.backgroundColor = clear; c.targetTexture = to; c.cullingMask = 1; c.allowHDR = c.allowMSAA = c.useOcclusionCulling = false; c.depth = depth;
    }
    static RenderTexture Screen_(string p, int w, int h)
    {
        var rt = AssetDatabase.LoadAssetAtPath<RenderTexture>(p); if (rt) return rt;
        rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear) { antiAliasing = 1, useMipMap = false, filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp }; AssetDatabase.CreateAsset(rt, p); return rt;
    }

    /// the pictures a performance space's lamps throw: each a little scene with a small camera of its own (dir/films.json)
    public static Dictionary<string, GameObject> Films(string dir, Transform home, RenderTexture to, float lens, float away = 1.2f)
    {
        var made = new Dictionary<string, GameObject>(); string json = Path.GetFullPath(dir + "/films.json"); if (!File.Exists(json)) return made; if (!AssetDatabase.IsValidFolder(dir + "/Built")) AssetDatabase.CreateFolder(dir, "Built");
        var file = JsonUtility.FromJson<File_>(File.ReadAllText(json)); var b = File.ReadAllBytes(Path.GetFullPath(dir + "/films.bytes")); float x = 0;
        foreach (var s in file.scenes)
        {
            var g = (GameObject)PrefabUtility.InstantiatePrefab(Make(dir, s, b, f => (Texture)AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Textures/" + f))); g.transform.SetParent(home, false); g.transform.position = new Vector3(home.position.x + x, Down - 1000, home.position.z); x += 60;
            var eye = new GameObject("Eye"); eye.transform.SetParent(g.transform, false); eye.transform.localPosition = (Vector3)V(s.nodes[0].pos, 0, 3) + Vector3.up * away; eye.transform.localRotation = Quaternion.LookRotation(Vector3.down, Vector3.forward);      // they lie flat, and are filmed from above
            if (s.eye != null && s.eye.lens > 0)
            {
                // taken out of a whole set, with the camera the game films it with: its bits have to face that camera, wherever it looks
                eye.transform.localPosition = V(s.eye.pos, 0, 3); eye.transform.localRotation = Quaternion.LookRotation(V(s.eye.dir, 0, 3), V(s.eye.up, 0, 3)); lens = s.eye.lens;
                foreach (var r in g.GetComponentsInChildren<MeshRenderer>(true)) if (r.sharedMaterial.GetVector("_Part").x > .5f) r.sharedMaterial = Bit(dir + "/Built/" + s.name + " " + r.sharedMaterial.name + ".mat", r.sharedMaterial);
            }
            Eye(eye, to, lens, 40, Color.black, -22); g.SetActive(false); made[s.name] = g;
        }
        return made;
    }
    static Material Bit(string path, Material like)
    {
        var m = TBRBWorldBuilder.Asset(path, "TBRB/Bits"); m.SetTexture("_MainTex", like.GetTexture("_MainTex")); foreach (var x in new[] { "_Color", "_Ambient", "_Force" }) m.SetVector(x, like.GetVector(x)); foreach (var x in new[] { "_Long", "_Src", "_Dst" }) m.SetFloat(x, like.GetFloat(x));
        m.SetFloat("_Add", like.GetFloat("_Dst") == 1 ? 1 : 0); m.renderQueue = 3000; return m;
    }
    /// what floats in the air of a performance space (dir/bits.json): sparkles, fog. In its own metres, under home
    public static int Bits(string dir, Transform home, TBRBWorldBuilder.Manifest man)
    {
        string json = Path.GetFullPath(dir + "/bits.json"); if (!File.Exists(json)) return 0; if (!AssetDatabase.IsValidFolder(dir + "/Built")) AssetDatabase.CreateFolder(dir, "Built");
        var file = JsonUtility.FromJson<File_>(File.ReadAllText(json)); var b = File.ReadAllBytes(Path.GetFullPath(dir + "/bits.bytes")); int made = 0;
        foreach (var s in file.scenes) foreach (var d in s.draws)
        {
            if (d.kind != "part" || d.count == 0) continue; var g = new GameObject(s.name + " " + d.name.Replace(".part", "")); g.transform.SetParent(home, false); g.transform.localRotation = Quaternion.Euler(0, 180, 0); g.transform.localScale = Vector3.one * 2.54f;       // from hundredths of an inch, facing the other way
            var mesh = TBRBWorldBuilder.Save(Shape(s, d, b), dir + "/Built/" + g.name + ".asset"); mesh.bounds = new Bounds(new Vector3(0, .7f, 0), Vector3.one * 8); EditorUtility.SetDirty(mesh); g.AddComponent<MeshFilter>().sharedMesh = mesh; var look = Look(s.mats[d.mat], d, s.partLong > 0 ? s.partLong : s.@long, f => (Texture)AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Textures/" + f));
            var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = Bit(dir + "/Built/" + g.name + ".mat", look); TBRBWorldBuilder.InAir(r.sharedMaterial, man, home.localToWorldMatrix); r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; made++;
        }
        return made;
    }
    // the curtains show it again and again, side by side
    public static RenderTexture Small(string p)
    {
        var rt = Screen_(p, 512, 512); if (rt.width != 512 || rt.wrapMode != TextureWrapMode.Repeat) { rt.Release(); rt.width = rt.height = 512; rt.wrapMode = TextureWrapMode.Repeat; EditorUtility.SetDirty(rt); }
        return rt;
    }

    static GameObject Make(string dir, Scene_ s, byte[] b, Func<string, Texture> tex)
    {
        string at = dir + "/Built/" + s.name; AssetDatabase.DeleteAsset(at + ".controller"); var ctl = AnimatorController.CreateAnimatorControllerAtPath(at + ".controller"); var clip = new AnimationClip { name = "Loop", frameRate = 60 }; AssetDatabase.AddObjectToAsset(clip, ctl);
        var root = new GameObject(s.name); var place = new Transform[s.nodes.Length]; var path = new string[s.nodes.Length];
        for (int left = s.nodes.Length, guard = 0; left > 0 && guard < 40; guard++) for (int i = 0; i < place.Length; i++)
        {
            var n = s.nodes[i]; if (place[i] || n.parent >= 0 && !place[n.parent]) continue; var t = place[i] = new GameObject(i + " " + n.name.Replace('/', '_')).transform; t.SetParent(n.parent < 0 ? root.transform : place[n.parent], false);
            t.localPosition = V(n.pos, 0, 3); t.localRotation = new Quaternion(n.rot[0], n.rot[1], n.rot[2], n.rot[3]); t.localScale = V(n.size, 0, 3); path[i] = (n.parent < 0 ? "" : path[n.parent] + "/") + t.name; left--;
        }
        if (s.filmLens > 0) Eye(place[s.filmNode].gameObject, (RenderTexture)tex("@film"), s.filmLens, 55, Color.black, -21);      // its second camera, whose picture is part of the scene
        var who = new string[s.draws.Length]; var bind = new List<EditorCurveBinding>(); var line = new List<AnimationCurve>(); var R = typeof(MeshRenderer);
        for (int i = 0; i < s.draws.Length; i++)
        {
            var d = s.draws[i]; var g = new GameObject("d" + i); int on = d.kind == "mesh" ? d.node : d.film ? s.filmNode : -1; g.transform.SetParent(on >= 0 ? place[on] : root.transform, false); who[i] = (on >= 0 ? path[on] + "/" : "") + g.name;
            var mesh = Shape(s, d, b); float bits = s.partLong > 0 ? s.partLong : s.@long; var mat = Look(s.mats[d.mat], d, bits, tex); AssetDatabase.AddObjectToAsset(mesh, ctl); AssetDatabase.AddObjectToAsset(mat, ctl); g.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = mat; r.sortingOrder = d.order; r.enabled = d.shown; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; r.allowOcclusionWhenDynamic = false;
            if (d.kind == "part" || i == 0) { bind.Add(EditorCurveBinding.FloatCurve(who[i], R, "material._Clock")); line.Add(Clock(s.@long, bits)); }
        }
        foreach (var t in s.tracks)
        {
            Action<string, Type, string[]> put = (p, type, names) => { for (int o = 0; o < names.Length && o < t.size; o++) { bind.Add(EditorCurveBinding.FloatCurve(p, type, names[o])); line.Add(Line(t.keys, t.size, o, t.step)); } };
            Func<string, string, string[]> of = (prop, parts) => parts.Select(c => "material." + prop + "." + c).ToArray();
            if (t.on == "node") { string k = t.what == "position" ? "m_LocalPosition." : t.what == "rotation" ? "m_LocalRotation." : "m_LocalScale."; put(path[t.ix], typeof(Transform), "xyzw".Substring(0, t.size).Select(c => k + c).ToArray()); }
            else if (t.on == "draw") put(who[t.ix], R, new[] { t.what == "shown" ? "m_Enabled" : "material._Bend" });
            else
            {
                string[] n = t.what == "color" ? of("_Color", "xyz") : t.what == "alpha" ? of("_Color", "w") : t.what == "move" ? of("_Move", "xy") : t.what == "moveX" ? of("_Move", "x") : t.what == "moveY" ? of("_Move", "y") : t.what == "uv" ? of("_UV", "xyzw") : t.what == "tint" ? of("_Tint", "xyz") : t.what == "tintA" ? of("_Tint", "w")
                    : t.what == "ambient" ? of("_Ambient", "xyz") : t.what.StartsWith("light") ? of("_C" + t.what[5], "xyz") : t.what == "adjust" ? of("_A0", "xyz").Concat(of("_A1", "xyz")).Concat(of("_A2", "xyz")).Concat(of("_AV", "xyz")).ToArray() : new string[0];
                for (int i = 0; i < s.draws.Length; i++) if (s.draws[i].mat == t.ix) put(who[i], R, n);
            }
        }
        // two tracks can end up on the same number: the last one counts
        var last = new Dictionary<EditorCurveBinding, AnimationCurve>(); for (int i = 0; i < bind.Count; i++) if (line[i].length > 0) last[bind[i]] = line[i];
        // a number that moves takes its three neighbours with it: left out, Unity makes them 0
        foreach (var k in last.Keys.Where(k => k.propertyName.StartsWith("material._") && k.propertyName[k.propertyName.Length - 2] == '.').ToArray())
        {
            string stem = k.propertyName.Substring(0, k.propertyName.Length - 1); var at_ = root.transform.Find(k.path).GetComponent<MeshRenderer>().sharedMaterial.GetVector(stem.Substring(9, stem.Length - 10));
            for (int o = 0; o < 4; o++) { var q = EditorCurveBinding.FloatCurve(k.path, R, stem + "xyzw"[o]); if (!last.ContainsKey(q)) last[q] = new AnimationCurve(new Keyframe(0, at_[o]), new Keyframe(s.@long, at_[o])); }
        }
        AnimationUtility.SetEditorCurves(clip, last.Keys.ToArray(), last.Values.ToArray()); var set = AnimationUtility.GetAnimationClipSettings(clip); set.loopTime = true; set.stopTime = s.@long; AnimationUtility.SetAnimationClipSettings(clip, set);
        var state = ctl.layers[0].stateMachine.AddState("Loop"); state.motion = clip; state.writeDefaultValues = true; var an = root.AddComponent<Animator>(); an.runtimeAnimatorController = ctl; an.cullingMode = AnimatorCullingMode.AlwaysAnimate; an.applyRootMotion = false;
        EditorUtility.SetDirty(ctl); var made = PrefabUtility.SaveAsPrefabAsset(root, at + ".prefab"); UnityEngine.Object.DestroyImmediate(root); return made;
    }

    /// the filmed dancer's picture has to keep every spot it has, and only needs one colour
    public static void Dancer(TextureImporter t)
    {
        t.sRGBTexture = false; t.mipmapEnabled = false; t.maxTextureSize = 2048; t.wrapMode = TextureWrapMode.Clamp; t.textureCompression = TextureImporterCompression.CompressedHQ; var pc = t.GetPlatformTextureSettings("Standalone"); pc.overridden = true; pc.maxTextureSize = 2048; pc.format = TextureImporterFormat.BC4; t.SetPlatformTextureSettings(pc);
        if (AssetDatabase.WriteImportSettingsIfDirty(t.assetPath)) t.SaveAndReimport();
    }

    /// everything in dir (abbeyroad01/green), under the set. Returns how many
    public static int Add(string dir, Transform root, Pose[] panels, Func<string, string, Material> picture, Func<string, Transform, string, int, Vector3, float, float, float, Material, GameObject> quad)
    {
        string json = Path.GetFullPath(dir + "/green.json"), stamp = new FileInfo(json).Length + " " + new FileInfo(Path.GetFullPath(dir + "/green.bytes")).Length + " 6", mark = Path.GetFullPath(dir + "/Built/made.txt");
        var file = JsonUtility.FromJson<File_>(File.ReadAllText(json)); bool fresh = !File.Exists(mark) || File.ReadAllText(mark) != stamp || file.scenes.Any(s => !AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/Built/" + s.name + ".prefab"));
        if (fresh)
        {
            if (!AssetDatabase.IsValidFolder(dir + "/Built")) AssetDatabase.CreateFolder(dir, "Built"); var b = File.ReadAllBytes(Path.GetFullPath(dir + "/green.bytes"));
            var repeats = new HashSet<string>(file.scenes.SelectMany(s => s.mats).Where(m => m.repeat).Select(m => m.tex));
            AssetDatabase.StartAssetEditing(); try
            {
                foreach (var g in AssetDatabase.FindAssets("t:Texture2D", new[] { dir + "/Textures" }))
                {
                    string p = AssetDatabase.GUIDToAssetPath(g); var ti = AssetImporter.GetAtPath(p) as TextureImporter; if (ti == null) continue; if (p.EndsWith("/dancer.png")) { Dancer(ti); continue; } ti.sRGBTexture = false; ti.alphaIsTransparency = false; ti.mipmapEnabled = true; ti.streamingMipmaps = true; ti.maxTextureSize = 1024; ti.textureCompression = TextureImporterCompression.Compressed;
                    ti.wrapMode = repeats.Contains(Path.GetFileName(p)) ? TextureWrapMode.Repeat : TextureWrapMode.Clamp; if (AssetDatabase.WriteImportSettingsIfDirty(p)) ti.SaveAndReimport();
                }
            } finally { AssetDatabase.StopAssetEditing(); }
            foreach (var s in file.scenes) { TBRBWorldBuilder.Step("green screen " + s.name); Make(dir, s, b, f => f == "@film" ? Screen_(dir + "/Built/film.renderTexture", 512, 512) : (Texture)AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Textures/" + f)); }
            AssetDatabase.SaveAssets(); File.WriteAllText(mark, stamp);
        }
        var home = new GameObject("Green screens").transform; home.SetParent(root, false); var green = home.gameObject.AddUdonSharpComponent<TBRBGreen>(); var far = new GameObject("Far below").transform; far.SetParent(home, false); far.position = new Vector3(0, Down, 0); far.rotation = Quaternion.identity;
        var all = file.scenes.Select(s => { var g = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/Built/" + s.name + ".prefab")); g.transform.SetParent(far, false); g.SetActive(false); return g; }).ToArray();
        var rt = Screen_(dir + "/Built/screen.renderTexture", 1280, 720);
        var cam = new GameObject("Camera"); cam.transform.SetParent(far, false); Eye(cam, rt, 30.23f, 500, Color.clear, -20); cam.SetActive(false);
        // the screen: a ball that is always round whoever looks
        var v = new List<Vector3>(); var t = new List<int>(); const int A = 24, B = 12; for (int j = 0; j <= B; j++) for (int i = 0; i <= A; i++) { float a = i * Mathf.PI * 2 / A, e = j * Mathf.PI / B; v.Add(new Vector3(Mathf.Sin(a) * Mathf.Sin(e), Mathf.Cos(e), Mathf.Cos(a) * Mathf.Sin(e))); }
        for (int j = 0; j < B; j++) for (int i = 0; i < A; i++) { int k = j * (A + 1) + i; t.AddRange(new[] { k, k + 1, k + A + 1, k + 1, k + A + 2, k + A + 1 }); }
        var skyMat = TBRBWorldBuilder.Asset(dir + "/Built/sky.mat", "TBRB/Green Sky"); skyMat.SetTexture("_MainTex", rt); var sky = TBRBWorldBuilder.Put(Path.GetDirectoryName(dir).Replace('\\', '/'), home, "Green sky", v, v.Select(x => Vector2.zero).ToList(), t, v, null, skyMat); sky.GetComponent<MeshFilter>().sharedMesh.bounds = new Bounds(Vector3.zero, new Vector3(1000, 3000, 1000)); sky.SetActive(false);
        // Come Together's ink: one card over the whole view
        green.skyLook = skyMat; green.inkLook = TBRBWorldBuilder.Asset(dir + "/Built/ink.mat", "TBRB/Ink"); green.inkLook.renderQueue = skyMat.renderQueue = -1; skyMat.SetFloat("_Film", 0); green.inkRows = file.scenes.SelectMany(s => s.ink != null && s.ink.Length == 12 ? Enumerable.Range(0, 6).Select(i => V(i < 3 ? s.ink : s.look, i % 3 * 4)) : Enumerable.Repeat(new Vector4(0, 0, 0, -99), 6)).ToArray();
        green.ink = TBRBWorldBuilder.Put(Path.GetDirectoryName(dir).Replace('\\', '/'), home, "Ink card", new List<Vector3> { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(-.5f, .5f), new Vector3(.5f, .5f) }, new List<Vector2> { Vector2.zero, Vector2.right, Vector2.up, Vector2.one }, new List<int> { 0, 2, 1, 1, 2, 3 }, null, null, green.inkLook); green.ink.GetComponent<MeshFilter>().sharedMesh.bounds = new Bounds(Vector3.zero, new Vector3(1000, 3000, 1000)); green.ink.SetActive(false);

        green.scenes = all; green.clips = all.Select(g => g.GetComponent<Animator>()).ToArray(); green.lengths = file.scenes.Select(s => s.@long).ToArray(); green.film = cam; green.sky = sky; green.boxFrom = 50;
        var set = root.GetComponentsInChildren<MeshRenderer>(true).Where(r => !r.transform.IsChildOf(home) && !r.transform.IsChildOf(root.Find("Switches"))).ToArray(); var up = new HashSet<Renderer>(set.Where(r => root.InverseTransformPoint(r.bounds.max).x < -10.6f || r.transform.IsChildOf(root.Find("Back room"))));
        green.box = up.ToArray(); green.floors = set.Where(r => !up.Contains(r) && r.name.StartsWith("wood_floor")).ToArray(); green.walls = set.Where(r => !up.Contains(r) && Walls.Any(r.name.StartsWith)).ToArray();
        int c0 = 0; green.first = new int[Favourites.Length]; green.count = new int[Favourites.Length]; var order = new List<int>(); for (int i = 0; i < Favourites.Length; i++) { green.first[i] = c0; green.count[i] = Favourites[i].Length; c0 += Favourites[i].Length; order.AddRange(Favourites[i].Select(n => Array.FindIndex(file.scenes, s => s.name == n) + 1)); } green.order = order.ToArray();

        // ---- the buttons
        var one = picture("TBRBPanelGreen", "Panel green"); var two = picture("TBRBPanelGreen2", "Panel green 2"); string flat = Path.GetDirectoryName(dir).Replace('\\', '/'); const float Step = .42f;
        green.names = green.pick = green.picked = green.offFaces = green.seeFaces = new GameObject[0]; Func<GameObject[], IEnumerable<GameObject>, GameObject[]> plus = (a, b) => a.Concat(b).ToArray();
        foreach (var panel in panels)
        {
        var desk = new GameObject("Green screen buttons").transform; desk.SetParent(home, false); desk.localPosition = panel.position; desk.localRotation = panel.rotation; desk.localScale = Vector3.one * .74f;
        quad(flat, desk, "Panel green board", 63, new Vector3(0, 0, .012f), 6 * Step + .06f, .66f, 1, two); quad(flat, desk, "Panel green head", 62, new Vector3(0, .283f, 0), .4f, .06f, .3f, two);
        Func<string, float, float, string, GameObject> button = (name, x, y, press) =>
        {
            var g = new GameObject("Button " + name); g.transform.SetParent(desk, false); g.transform.localPosition = new Vector3(x * Step, y, 0); var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true;
            var u = g.AddUdonSharpComponent<TBRBButton>(); u.show = green; u.press = press; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = name; return g;
        };
        Func<GameObject, int, bool, GameObject> face = (g, cell, on) => { var q = quad(flat, g.transform, "Green " + cell, cell, Vector3.zero, .4f, .2f, 1, cell < 32 ? one : two); q.SetActive(on); return q; };
        face(button("The green screen before", -2.5f, .145f, "Previous"), 0, true); var mid = button("The next green screen", -1.5f, .145f, "Next"); green.names = plus(green.names, Enumerable.Range(0, all.Length + 1).Select(i => face(mid, 20 + i, i == 0))); face(button("The next green screen", -.5f, .145f, "Next"), 1, true);
        var off = button("Back to the studio", .5f, .145f, "Off"); green.offFaces = plus(green.offFaces, new[] { face(off, 2, false), face(off, 3, true) }); var see = button("See it or not, just for you", 1.5f, .145f, "See"); green.seeFaces = plus(green.seeFaces, new[] { face(see, 4, true), face(see, 5, false) });
        var fav = FavouriteNames.Select((n, i) => button(n, i < 6 ? i - 2.5f : 2.5f, i < 6 ? -.165f : .145f, "Pick" + i)).ToArray(); green.pick = plus(green.pick, fav.Select((g, i) => face(g, 6 + i * 2, true))); green.picked = plus(green.picked, fav.Select((g, i) => face(g, 7 + i * 2, false)));
        }
        UdonSharpEditorUtility.CopyProxyToUdon(green); TBRBWorldBuilder.Log(all.Length + " green screens" + (fresh ? " (made anew)" : "") + ", " + green.walls.Length + " walls, " + green.floors.Length + " floors and " + green.box.Length + " control room pieces step aside"); return all.Length;
    }
}
#endif
