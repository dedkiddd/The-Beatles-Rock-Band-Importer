// Abbey Road's extras: the colour filters, the mirror's buttons, the empty box to record in, the performance spaces, the ways there and back, and what goes round
// (the tape machine's reels, the ashtray's smoke). Called by TBRBWorldShow after the panels are up.
#if UDONSHARP
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UdonSharpEditor;
using UnityEditor;
using UnityEngine;

public static class TBRBExtras
{
    [Serializable] class One { public string name, game; public float[] r, g, b, more, edge, kal; public float[] bend; public string map; public int to, how; public float @long; }
    [Serializable] class Dancers { public float[] flip; public Layer[] layers; }
    [Serializable] class Layer { public string name; public float[] at, uv, one, two; public int[] tris; public float alpha, @long, peak; }
    [Serializable] class All { public One[] list; }
    [Serializable] class Shot { public string cat; public float seconds, aFov, bFov; public float[] aPos, aWay, aUp, bPos, bWay, bUp; }
    [Serializable] class Shots { public Shot[] shots; }
    [Serializable] class Layouts { public Shots[] layouts; }
    static readonly string[] Favourites = { "Black & White", "Sepia", "Super 8", "Negative", "Red Copy", "Kaleido", "Ink", "Ripples" };       // the order of their pictures
    /// the empty box and the performance spaces hang over the studio, 100 m apart, and TBRBPlaces shows only the one you're in. Over it, not beside it: away from the middle
    /// of the world people creep sideways while they stand still (measured: 3 mm a second at 100 m, 6 at 200). Upwards the floor stops that. Box: its middle on the floor, half its width, its height
    public static readonly Vector3 Box = new Vector3(0, 100, 0); public const float Half = 8, High = 6.5f;
    const float Wall = -23.17f, Eye = 5.05f, Step = .42f;               // the back room's end wall, and how high the buttons hang

    [Serializable] class LightSet { public string place, look; public float @long; public float[] dirs, keys; }
    [Serializable] class LightSets { public LightSet[] sets; }
    class Place { public string name, show; public Vector3 at, spawn, low, high; public float board; public int first; public int[] cells; }       // board: where its buttons hang (z). cells: its looks' pictures. first: the look it starts with
    static readonly Place[] Spaces =
    {
        new Place { name = "performancespace01", show = "the sparkly curtain", at = new Vector3(0, 200, 0), spawn = new Vector3(0, .05f, 2.9f), low = new Vector3(-6.4f, 0, -5), high = new Vector3(6.4f, 0, 6.6f), board = 4.15f, cells = new[] { 8, 9, 10, 11 } },
        new Place { name = "performancespace06", show = "the color curtains", at = new Vector3(0, 300, 0), spawn = new Vector3(0, .05f, 2.9f), low = new Vector3(-6.4f, 0, -5), high = new Vector3(6.4f, 0, 6.6f), board = 4.15f, cells = new[] { 12, 13, 14, 15, 16, 17 } },
        new Place { name = "performancespace04", show = "Union Jack", at = new Vector3(0, 400, 0), spawn = new Vector3(0, -.4f, 7), low = new Vector3(-12, -.45f, -7.5f), high = new Vector3(12, -.45f, 13), board = 9, cells = new[] { 8, 9, 10, 11 } },
        new Place { name = "performancespace02", show = "the dark stage", at = new Vector3(0, 500, 0), spawn = new Vector3(0, .05f, 7.5f), low = new Vector3(-7.2f, 0, -3.2f), high = new Vector3(7.2f, 0, 13), board = 9.3f, cells = new[] { 36, 37, 38, 39, 40 } },
        // the stage stands .6 m over the main floor
        new Place { name = "performancespace03", show = "the flower stage", at = new Vector3(0, 600, 0), spawn = new Vector3(0, -.55f, 4.2f), low = new Vector3(-5.8f, -.6f, -3.1f), high = new Vector3(5.8f, -.6f, 5.6f), board = 5.5f, first = 1, cells = new[] { 34, 35, 60 } },
        new Place { name = "performancespace02rev", show = "Revolution", at = new Vector3(0, 700, 0), spawn = new Vector3(0, .05f, 7.5f), low = new Vector3(-7.2f, 0, -3.2f), high = new Vector3(7.2f, 0, 13), board = 9.3f, cells = new[] { 18, 19, 20, 21, 22, 23, 24, 25, 41, 42 } },
    };

    static Texture2D Black()
    {
        string p = TBRBWorldBuilder.Home + "/abbeyroad01/Materials/black.asset"; var t = AssetDatabase.LoadAssetAtPath<Texture2D>(p); if (t) return t;
        t = new Texture2D(4, 4, TextureFormat.RGBA32, false, true) { name = "black" }; t.SetPixels(Enumerable.Repeat(Color.black, 16).ToArray()); t.Apply(); AssetDatabase.CreateAsset(t, p); return t;
    }
    static Texture2D Ripple(string p)
    {
        var t = (TextureImporter)AssetImporter.GetAtPath(p); t.textureType = TextureImporterType.Default; t.sRGBTexture = false; t.mipmapEnabled = false; t.wrapMode = TextureWrapMode.Repeat; t.textureCompression = TextureImporterCompression.Uncompressed; if (AssetDatabase.WriteImportSettingsIfDirty(p)) t.SaveAndReimport(); return AssetDatabase.LoadAssetAtPath<Texture2D>(p);
    }
    // the flower stage's third look: cards that show the filmed dancer, one behind the other in changing colours
    static void Girls(string at, Transform root, Dancers d)
    {
        string p = at + "/Textures/dancer.png"; TBRBGreenBuilder.Dancer((TextureImporter)AssetImporter.GetAtPath(p)); var home = new GameObject("Look 2 girls").transform; home.SetParent(root, false);
        foreach (var l in d.layers)
        {
            var m = TBRBWorldBuilder.Asset(at + "/Materials/" + l.name + ".mat", "TBRB/Dancer"); m.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(p)); m.SetVector("_Flip", V(d.flip)); m.SetVector("_One", new Vector4(l.one[0], l.one[1], l.one[2], l.alpha)); m.SetVector("_Two", new Vector4(l.two[0], l.two[1], l.two[2], l.peak)); m.SetFloat("_Long", l.@long);
            var v = new List<Vector3>(); var uv = new List<Vector2>(); for (int i = 0; i < l.uv.Length / 2; i++) { v.Add(new Vector3(l.at[i * 3], l.at[i * 3 + 1], l.at[i * 3 + 2])); uv.Add(new Vector2(l.uv[i * 2], l.uv[i * 2 + 1])); }
            TBRBWorldBuilder.Put(at, home, l.name, v, uv, l.tris.ToList(), null, null, m);
        }
    }

    static Vector4 V(float[] a) { return new Vector4(a[0], a[1], a[2], a[3]); }

    public static void Add(TBRBWorldBuilder.Built b, Func<string, string, Material> picture, Func<string, Transform, string, int, Vector3, float, float, float, Material, GameObject> quad)
    {
        var root = b.root; string dir = b.dir; var more = picture("TBRBPanelMore", "Panel more"); var looks = picture("TBRBPanelLooks", "Panel looks");
        Func<string, Vector3, float, float, Transform> desk = (name, at, yaw, size) => { var d = new GameObject(name).transform; d.SetParent(root, false); d.localPosition = at; d.localRotation = Quaternion.Euler(0, yaw, 0); d.localScale = Vector3.one * size; return d; };
        Func<Transform, string, float, float, UdonSharp.UdonSharpBehaviour, string, GameObject> button = (home, name, x, y, to, press) =>
        {
            var g = new GameObject("Button " + name); g.transform.SetParent(home, false); g.transform.localPosition = new Vector3(x * Step, y, 0); var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true;
            var u = g.AddUdonSharpComponent<TBRBButton>(); u.show = to; u.press = press; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = name; return g;
        };
        Func<GameObject, int, bool, GameObject> face = (g, cell, on) => { var q = quad(dir, g.transform, "More " + cell, cell, Vector3.zero, .4f, .2f, 1, more); q.SetActive(on); return q; };
        Func<GameObject, int, bool, GameObject> label = (g, cell, on) => { var q = quad(dir, g.transform, "Looks " + cell, cell, Vector3.zero, .4f, .2f, 1, looks); q.SetActive(on); return q; };

        Func<GameObject, int, bool, GameObject> late = null;

        // ---- the filters
        string file = Path.GetFullPath(dir + "/filters.json"); int filters = 0;
        if (File.Exists(file))
        {
            var list = JsonUtility.FromJson<All>(File.ReadAllText(file)).list; filters = list.Length; var home = new GameObject("Filters").transform; home.SetParent(root, false); var f = home.gameObject.AddUdonSharpComponent<TBRBFilter>();
            var card = TBRBWorldBuilder.Put(dir, home, "Filter card", new List<Vector3> { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(-.5f, .5f), new Vector3(.5f, .5f) }, new List<Vector2> { Vector2.zero, Vector2.right, Vector2.up, Vector2.one }, new List<int> { 0, 2, 1, 1, 2, 3 }, null, null, TBRBWorldBuilder.Asset(dir + "/Materials/filter.mat", "TBRB/Filter"));
            card.GetComponent<MeshRenderer>().sharedMaterial.renderQueue = -1; card.GetComponent<MeshFilter>().sharedMesh.bounds = new Bounds(Vector3.zero, new Vector3(1000, 3000, 1000)); card.SetActive(false); f.screen = card.GetComponent<MeshRenderer>(); f.count = list.Length;
            f.red = list.Select(x => V(x.r)).ToArray(); f.green = list.Select(x => V(x.g)).ToArray(); f.blue = list.Select(x => V(x.b)).ToArray(); f.more = list.Select(x => V(x.more)).ToArray(); f.edge = list.Select(x => V(x.edge)).ToArray(); f.kaleido = list.Select(x => V(x.kal)).ToArray();
            f.bend = list.Select(x => V(x.bend)).ToArray(); f.how = list.Select(x => x.how).ToArray(); f.to = list.Select(x => x.to).ToArray(); f.seconds = list.Select(x => x.@long).ToArray(); f.ripple = list.Select(x => string.IsNullOrEmpty(x.map) ? null : (Texture)Ripple(dir + "/Textures/" + x.map + ".png")).ToArray();
            var looks2 = picture("TBRBPanelLooks2", "Panel looks 2"); var note = picture("TBRBSign", "Sign");
            late = (g, cell, on_) => { var q = quad(dir, g.transform, "Looks 2 " + cell, cell, Vector3.zero, .4f, .2f, 1, looks2); q.SetActive(on_); return q; };
            f.favourites = Favourites.Select(n => Array.FindIndex(list, x => x.name == n) + 1).ToArray(); var names = new List<GameObject>(); var pick = new List<GameObject>(); var picked = new List<GameObject>(); var on = new List<GameObject>(); var off = new List<GameObject>();
            foreach (var d in new[] { desk("Filter buttons", new Vector3(Wall, Eye, -5.75f), 270, .74f), desk("Filter buttons in the box", Box + new Vector3(1.1f, 1.5f, -Half + .03f), 180, .74f) })
            {
                quad(dir, d, "More board", 31, new Vector3(0, 0, .012f), 6 * Step + .06f, .66f, 1, more); quad(dir, d, "More filters", 28, new Vector3(0, .283f, 0), .4f, .06f, .3f, more);
                face(button(d, "The filter before", -1.5f, .145f, f, "Previous"), 0, true); var mid = button(d, "The next filter", -.5f, .145f, f, "Next"); for (int i = 0; i <= list.Length; i++) names.Add(i < 32 ? label(mid, i, i == 0) : late(mid, i - 32, false)); face(button(d, "The next filter", .5f, .145f, f, "Next"), 1, true);
                var none = button(d, "No filter", 1.5f, .145f, f, "Off"); on.Add(face(none, 2, false)); off.Add(face(none, 3, true));
                for (int i = 0; i < 6; i++) { var g = button(d, "Filter: " + Favourites[i], i - 2.5f, -.165f, f, "Pick" + i); pick.Add(face(g, 4 + i * 2, true)); picked.Add(face(g, 5 + i * 2, false)); }
                for (int i = 6; i < 8; i++) { var g = button(d, "Filter: " + Favourites[i], i == 6 ? -2.5f : 2.5f, .145f, f, "Pick" + i); pick.Add(late(g, 6 + (i - 6) * 2, true)); picked.Add(late(g, 7 + (i - 6) * 2, false)); }
                // the sign: how to get rid of one from anywhere
                var help = TBRBWorldBuilder.Put(dir, d, "Filter sign", new List<Vector3> { new Vector3(-.5f, -.25f), new Vector3(.5f, -.25f), new Vector3(-.5f, .25f), new Vector3(.5f, .25f) }, new List<Vector2> { Vector2.zero, Vector2.right, Vector2.up, Vector2.one }, new List<int> { 0, 2, 1, 1, 2, 3 }, null, null, note).transform; help.localPosition = new Vector3(0, .63f, 0);
            }
            f.names = names.ToArray(); f.pick = pick.ToArray(); f.picked = picked.ToArray(); f.on = on.ToArray(); f.off = off.ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(f);
        }

        // ---- the mirror somebody put in the scene: its own buttons lost their script, so these take over
        var everything = root.gameObject.scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<Transform>(true)).ToArray(); var glass = new[] { "low(mirror)", "medium(mirror)", "high(mirror)" }.Select(n => everything.FirstOrDefault(t => t.name == n)).ToArray();
        if (glass.All(t => t))
        {
            foreach (var t in everything.Where(t => t.name == "Controls" && t.root == glass[0].root)) t.gameObject.SetActive(false); foreach (var t in glass) t.gameObject.SetActive(false);
            var d = desk("Mirror buttons", new Vector3(Wall, Eye, -2.1f), 270, .74f); var m = d.gameObject.AddUdonSharpComponent<TBRBMirror>(); m.mirrors = glass.Select(t => t.gameObject).ToArray(); m.middle = glass[0];
            quad(dir, d, "More board short", 31, new Vector3(0, -.04f, .012f), 4 * Step + .06f, .36f, 1, more); quad(dir, d, "More mirror", 29, new Vector3(0, .1f, 0), .4f, .06f, .3f, more);
            var all = new[] { "Off", "Low", "Mid", "High" }.Select((n, i) => button(d, "Mirror: " + n.ToLower(), i - 1.5f, -.065f, m, n)).ToArray(); m.pick = all.Select((g, i) => face(g, 16 + i * 2, i != 0)).ToArray(); m.picked = all.Select((g, i) => face(g, 17 + i * 2, i == 0)).ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(m);
        }

        // ---- the empty box: nothing in it, and its sides step aside for a green screen
        var room = new GameObject("Empty box").transform; room.SetParent(root, false); room.localPosition = Box; var paint = TBRBWorldBuilder.Asset(dir + "/Materials/empty_box.mat", "TBRB/Set"); paint.SetFloat("_Lit", 0); paint.DisableKeyword("_LIT"); paint.SetFloat("_Cull", 0);
        Func<string, Vector3[][], Color32, Renderer> sides = (name, faces, c) =>
        {
            var v = new List<Vector3>(); var t = new List<int>(); foreach (var q in faces) { int s = v.Count; v.AddRange(q); t.AddRange(new[] { s, s + 1, s + 2, s, s + 2, s + 3 }); }
            return TBRBWorldBuilder.Put(dir, room, name, v, v.Select(p => Vector2.zero).ToList(), t, null, v.Select(p => c).ToArray(), paint).GetComponent<Renderer>();
        };
        const float H = Half; Func<float, float, float, Vector3> P = (x, y, z) => new Vector3(x, y, z);
        var round = sides("Empty box sides", new[] { new[] { P(-H, 0, H), P(-H, High, H), P(H, High, H), P(H, 0, H) }, new[] { P(H, 0, -H), P(H, High, -H), P(-H, High, -H), P(-H, 0, -H) }, new[] { P(-H, 0, -H), P(-H, High, -H), P(-H, High, H), P(-H, 0, H) }, new[] { P(H, 0, H), P(H, High, H), P(H, High, -H), P(H, 0, -H) }, new[] { P(-H, High, -H), P(H, High, -H), P(H, High, H), P(-H, High, H) } }, new Color32(0, 177, 64, 255));
        var under = sides("Empty box floor", new[] { new[] { P(-H, 0, -H), P(-H, 0, H), P(H, 0, H), P(H, 0, -H) } }, new Color32(0, 158, 57, 255));
        foreach (var w in new[] { new[] { P(0, -.25f, 0), P(2 * H + 1, .5f, 2 * H + 1) }, new[] { P(0, High + .25f, 0), P(2 * H + 1, .5f, 2 * H + 1) }, new[] { P(H + .25f, High / 2, 0), P(.5f, High, 2 * H + 1) }, new[] { P(-H - .25f, High / 2, 0), P(.5f, High, 2 * H + 1) }, new[] { P(0, High / 2, H + .25f), P(2 * H + 1, High, .5f) }, new[] { P(0, High / 2, -H - .25f), P(2 * H + 1, High, .5f) } }) { var c = room.gameObject.AddComponent<BoxCollider>(); c.center = w[0]; c.size = w[1]; }
        var green = root.GetComponentInChildren<TBRBGreen>(true); if (green) { green.walls = green.walls.Concat(new[] { round }).ToArray(); green.floors = green.floors.Concat(new[] { under }).ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(green); }

        // ---- the performance spaces, and the ways there and back
        var ways = new GameObject("Ways").transform; ways.SetParent(root, false); Func<string, Vector3, float, Transform> spot = (name, at, yaw) => { var t = new GameObject(name).transform; t.SetParent(ways, false); t.localPosition = at; t.localRotation = Quaternion.Euler(0, yaw, 0); return t; };
        var signs = picture("TBRBPanelPlaces", "Panel places"); var signs2 = picture("TBRBPanelPlaces2", "Panel places 2"); var back = spot("Back room", new Vector3(-21.4f, 3.58f, -4.26f), 90); var hold = new GameObject("Places").transform; hold.SetParent(root, false); var places = hold.gameObject.AddUdonSharpComponent<TBRBPlaces>();
        Func<GameObject, int, bool, GameObject> sign = (g, cell, on) => { var q = quad(dir, g.transform, "Places " + cell, cell, Vector3.zero, .4f, .2f, 1, cell < 32 ? signs : signs2); q.SetActive(on); return q; };
        Func<Transform, string, int, float, float, Transform, GameObject> way = (home, name, cell, x, y, to) =>
        {
            var g = new GameObject("Button " + name); g.transform.SetParent(home, false); g.transform.localPosition = new Vector3(x * Step, y, 0); var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true; sign(g, cell, true);
            var u = g.AddUdonSharpComponent<TBRBWay>(); u.to = to; u.onTouch = false; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = name; return g;
        };
        var wall = desk("Places buttons", new Vector3(Wall, Eye, -3.77f), 270, .74f); quad(dir, wall, "Places board", 31, new Vector3(0, 0, .012f), 4 * Step + .06f, .66f, 1, signs); quad(dir, wall, "Places head", 30, new Vector3(0, .283f, 0), .4f, .06f, .3f, signs);
        // ---- the game's camera: its switch hangs in every place
        var director = new GameObject("Director").transform; director.SetParent(root, false); var film_ = director.gameObject.AddUdonSharpComponent<TBRBDirector>(); var onFaces = new List<GameObject>(); var offFaces = new List<GameObject>();
        Action<Transform, float, float> film = (home, x, y) => { var g = button(home, "The game's camera (B or jump: leave)", x, y, film_, "Switch"); onFaces.Add(sign(g, 26, false)); offFaces.Add(sign(g, 27, true)); };
        // what else it can do: the same six buttons everywhere, where they are told to hang
        var camFaces = new List<GameObject>(); var camFaceOf = new List<int>(); var camFaceAt = new List<int>(); Action<GameObject, int, int, int, int> states = (g, cell, many_, of, first) => { for (int i = 0; i < many_; i++) { camFaces.Add(sign(g, cell + i, i == first)); camFaceOf.Add(of); camFaceAt.Add(i); } };
        Action<Transform, Vector2[]> bar = (home, at) =>
        {
            sign(button(home, "The shot before (M)", at[0].x, at[0].y, film_, "Last"), 47, true); sign(button(home, "Another shot (N)", at[1].x, at[1].y, film_, "Cut"), 28, true); states(button(home, "Hold this shot (H)", at[2].x, at[2].y, film_, "Hold"), 48, 2, 0, 1);
            states(button(home, "Which shots (G)", at[3].x, at[3].y, film_, "Shots"), 50, 3, 1, 0); states(button(home, "Zoom (X)", at[4].x, at[4].y, film_, "Zoom"), 53, 3, 2, 0); states(button(home, "Aim at the stage or at you (T)", at[5].x, at[5].y, film_, "Aim"), 56, 2, 3, 0);
        };
        Action<Transform, float> barBelow = (home, y) => { quad(dir, home, "Places board shots", 31, new Vector3(0, y, .012f), 6 * Step + .06f, .26f, 1, signs); bar(home, Enumerable.Range(0, 6).Select(i => new Vector2(i - 2.5f, y)).ToArray()); };
        var cam = desk("Camera buttons", new Vector3(-17.98f, Eye, -7.27f), 180, .74f); quad(dir, cam, "Places board camera tall", 31, new Vector3(0, .055f, .012f), 2 * Step + .06f, 1.05f, 1, signs); quad(dir, cam, "Places head camera", 29, new Vector3(0, .51f, 0), .4f, .06f, .3f, signs); film(cam, -.5f, .345f);
        bar(cam, new[] { new Vector2(-.5f, .115f), new Vector2(.5f, .345f), new Vector2(.5f, .115f), new Vector2(-.5f, -.115f), new Vector2(.5f, -.115f), new Vector2(-.5f, -.345f) });
        // a box to put your own VRChat camera in: it gets the game's camera then, and you go on seeing with your own eyes
        var camBoxes = new List<Transform>(); var boxEmpty = new List<GameObject>(); var boxFull = new List<GameObject>(); var tin = TBRBWorldBuilder.Asset(dir + "/Materials/camera_box.mat", "TBRB/Set"); tin.SetFloat("_Lit", 0); tin.DisableKeyword("_LIT"); tin.SetFloat("_Cull", 0); tin.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Textures/grey_metal.png"));
        Action<Transform, float, float> camBox = (home, x, y) =>
        {
            var g = new GameObject("Camera box").transform; g.SetParent(home, false); g.localPosition = new Vector3(x * Step, y, 0); boxEmpty.Add(sign(g.gameObject, 43, true)); boxFull.Add(sign(g.gameObject, 44, false)); const float W = .2f, T = -.13f, B = -.43f, D = -.36f, L = .015f;        // under its sign, open at the front, a little wider than the sign
            var v = new List<Vector3>(); var uv = new List<Vector2>(); var t = new List<int>(); var c = new List<Color32>();
            Action<Vector3, Vector3, byte> block = (a, e, shade) => { foreach (var f in new[] { new[] { 0, 2, 6, 4 }, new[] { 1, 5, 7, 3 }, new[] { 0, 4, 5, 1 }, new[] { 2, 3, 7, 6 }, new[] { 0, 1, 3, 2 }, new[] { 4, 6, 7, 5 } }) { int o = v.Count; for (int i = 0; i < 4; i++) { var p = new Vector3((f[i] & 1) == 0 ? a.x : e.x, (f[i] & 2) == 0 ? a.y : e.y, (f[i] & 4) == 0 ? a.z : e.z); v.Add(p); uv.Add(new Vector2(p.x + p.z, p.y + p.z) * 1.5f); c.Add(new Color32(shade, shade, shade, 255)); } t.AddRange(new[] { o, o + 1, o + 2, o, o + 2, o + 3 }); } };
            block(new Vector3(-W, B, -.01f), new Vector3(W, T, 0), 60); block(new Vector3(-W, B, D), new Vector3(W, B + L, 0), 130); block(new Vector3(-W, T - L, D), new Vector3(W, T, 0), 200); block(new Vector3(-W, B, D), new Vector3(-W + L, T, 0), 160); block(new Vector3(W - L, B, D), new Vector3(W, T, 0), 160);
            TBRBWorldBuilder.Put(dir, g, "Camera box " + camBoxes.Count, v, uv, t, null, c.ToArray(), tin); var mid = new GameObject("Middle").transform; mid.SetParent(g, false); mid.localPosition = new Vector3(0, (T + B) / 2, D / 2); camBoxes.Add(mid);
        };
        camBox(cam, .5f, -.345f);
        var shotLists = new List<Shots>(); var shotAt = new List<Vector3>(); Func<string, Layouts> shotsOf = d => { var f = Path.GetFullPath(d + "/shots.json"); return File.Exists(f) ? JsonUtility.FromJson<Layouts>(File.ReadAllText(f)) : null; }; var ours = shotsOf(dir); int layouts = b.man.layouts;
        for (int i = 0; i < layouts; i++) { shotLists.Add(ours == null ? null : ours.layouts[i]); shotAt.Add(Vector3.zero); }
        var borrowed = shotsOf(dir + "/spaces/performancespace01"); shotLists.Add(borrowed == null ? null : borrowed.layouts[1]); shotAt.Add(Box);      // the empty box has no shots of its own
        var micSets = new List<GameObject> { null }; var micsOut = new List<GameObject> { null }; var micsAway = new List<GameObject> { null }; var firsts = new List<int> { 0 }; var roots = new List<GameObject> { room.gameObject }; var middles = new List<Vector3> { Box }; var counts = new List<int> { 1 }; var things = new List<GameObject>(); var thingPlace = new List<int>(); var thingLook = new List<int>(); var faces = new List<GameObject>(); var facePlace = new List<int>(); var faceLook = new List<int>();
        var sided = new List<bool>(); var dots = new List<Vector4>(); var lit = new List<Material>(); var litPlace = new List<int>(); var litSlot = new List<int>(); var dry = new List<bool>(); var lampFrom = new List<int> { -1 }; var P4 = new List<Vector4>(); var C4 = new List<Vector4>(); var D4 = new List<Vector4>(); var X4 = new List<Vector4>(); var Y4 = new List<Vector4>(); var T4 = new List<Texture>();
        var inBox = spot("In the box", Box + new Vector3(0, .05f, -Half + 3.2f), 180); way(wall, "To the empty box", 0, -1.5f, .145f, inBox); var boxBack = desk("Back button in the box", Box + new Vector3(-2.6f, 1.5f, -Half + .03f), 180, .74f); quad(dir, boxBack, "Places board one", 31, new Vector3(0, 0, .012f), Step + .06f, .26f, 1, signs); way(boxBack, "Go back to Abbey Road", 7, 0, 0, back);
        for (int n = 0; n < Spaces.Length; n++)
        {
            var v = Spaces[n]; string at = dir + "/spaces/" + v.name; if (!File.Exists(Path.GetFullPath(at + "/manifest.json"))) continue; var s = TBRBWorldBuilder.Space(at, hold, v.at); var man = s.man; int k = roots.Count; roots.Add(s.root.gameObject); middles.Add(v.at); bool spots = man.spots != null && man.spots.Length > 0; int n_ = spots ? man.spots.Length + 1 : Mathf.Max(1, man.lookNames == null ? 1 : man.lookNames.Length); counts.Add(n_); firsts.Add(v.first); int air = TBRBGreenBuilder.Bits(at, s.root, man); if (air > 0) TBRBWorldBuilder.Log(v.show + ": " + air + " kinds of bits in the air");
            // the floor under it and the sides stay, whoever is there: you arrive before it does
            var solid = new GameObject("Sides of " + v.show + " (invisible)"); solid.transform.SetParent(ways, false); solid.transform.localPosition = v.at; Vector3 lo = v.low, hi = v.high, c0 = (lo + hi) / 2, w0 = hi - lo;
            foreach (var w in new[] { new[] { P(c0.x, lo.y - .25f, c0.z), P(w0.x + 1, .5f, w0.z + 1) }, new[] { P(lo.x - .25f, lo.y + 4, c0.z), P(.5f, 9, w0.z + 1) }, new[] { P(hi.x + .25f, lo.y + 4, c0.z), P(.5f, 9, w0.z + 1) }, new[] { P(c0.x, lo.y + 4, lo.z - .25f), P(w0.x + 1, 9, .5f) }, new[] { P(c0.x, lo.y + 4, hi.z + .25f), P(w0.x + 1, 9, .5f) } }) { var c = solid.AddComponent<BoxCollider>(); c.center = w[0]; c.size = w[1]; }
            var there = shotsOf(at); shotLists.Add(there == null ? null : there.layouts[1]); shotAt.Add(v.at);
            way(wall, "To " + v.show, n + 1, n < 3 ? n - .5f : n - 4, n < 3 ? .145f : -.165f, spot("In " + v.show, v.at + v.spawn, 180));
            if (v.name == "performancespace03")
                foreach (int side in new[] { -1, 1 })
                {
                    // two ways up to the stage, along its front
                    Vector3 a = P(side * 5.2f, -.6f, 2.95f), e = P(side * 3.6f, 0, 2.95f), way_ = e - a; var ramp = new GameObject("Way up").transform; ramp.SetParent(solid.transform, false); ramp.localRotation = Quaternion.LookRotation(way_); ramp.localPosition = (a + e) / 2 - ramp.localRotation * Vector3.up * .1f; ramp.gameObject.AddComponent<BoxCollider>().size = P(1.5f, .2f, way_.magnitude);
                    var top = solid.AddComponent<BoxCollider>(); top.center = P(side * 2.8f, -.3f, 2.95f); top.size = P(1.6f, .6f, 1.5f);
                }
            string girls = Path.GetFullPath(at + "/dancers.json"); if (File.Exists(girls)) Girls(at, s.root, JsonUtility.FromJson<Dancers>(File.ReadAllText(girls)));
            var micSet = s.root.Find("Mics"); bool two = n_ > 1; int wide = 2 + (two ? 1 : 0) + (micSet ? 1 : 0); float left = -(wide - 1) / 2f; int put = 1;
            var d = desk("Buttons", v.at + new Vector3(0, v.low.y + 1.5f, v.board), 0, .74f); d.SetParent(s.root, true); quad(dir, d, "Places board " + wide, 31, new Vector3(0, 0, .012f), wide * Step + .06f, .26f, 1, signs); film(d, left, 0); way(d, "Go back to Abbey Road", 7, left + wide - 1, 0, back); camBox(d, 3.65f, .1f); barBelow(d, -.26f);
            micSets.Add(micSet ? micSet.gameObject : null); if (micSet) { var g = button(d, "The mics", left + put++, 0, places, "Mics" + k); micsOut.Add(sign(g, 32, true)); micsAway.Add(sign(g, 33, false)); } else { micsOut.Add(null); micsAway.Add(null); }
            if (two)
            {
                var g = new GameObject("Button Another look"); g.transform.SetParent(d, false); g.transform.localPosition = new Vector3((left + put++) * Step, 0, 0); var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true; var u = g.AddUdonSharpComponent<TBRBButton>(); u.show = places; u.press = "Look" + k; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = "Another look";
                for (int i = 0; i < n_; i++) { faces.Add(sign(g, v.cells[i], i == v.first)); facePlace.Add(k); faceLook.Add(i); }
                foreach (Transform t in s.root) if (t.name.StartsWith("Look ")) { things.Add(t.gameObject); thingPlace.Add(k); thingLook.Add(t.name[5] - '0'); t.gameObject.SetActive(false); }
            }
            if (man.films == null) man.films = new TBRBWorldBuilder.FilmLook[0]; lampFrom.Add(man.films.Length > 0 || spots ? P4.Count / 3 : -1); if (man.films.Length == 0 && !spots) continue;
            // the lamp that throws a picture: as it is, and then once for each picture
            var rt = TBRBGreenBuilder.Small(at + "/Built.renderTexture"); var films = TBRBGreenBuilder.Films(at, s.root, rt, man.films.Length > 0 ? man.films[0].lens : 45, man.films.Length > 0 && man.films[0].away > 0 ? man.films[0].away : 1.2f); TBRBWorldBuilder.GLight plain = null;
            foreach (var g in man.materials) for (int i = 0; i < g.lights.Length && i < 4; i++) if (g.lights[i].type == 3) { var m = AssetDatabase.LoadAssetAtPath<Material>(at + "/Materials/" + g.name + ".mat"); if (!m) continue; plain = g.lights[i]; lit.Add(m); litPlace.Add(k); litSlot.Add(i); dry.Add(g.dry); bool three = spots || man.films[0].sides != null && man.films[0].sides.Length == 2; sided.Add(three); if (three) { m.EnableKeyword("_THIRD"); m.SetFloat("_Third", 1); m.SetVector("_P3", new Vector4(0, 0, 0, -1)); m.SetVector("_P4", new Vector4(0, 0, 0, -1)); EditorUtility.SetDirty(m); } break; }
            Action<float[], float[], float[], float[], float[], float, float, float, float, Texture> lamp = (pos, col, way_, right, up, range, fall, top, bottom, tex) =>
            {
                Vector4 p = s.root.TransformPoint(TBRBWorldBuilder.V(pos)), d_ = s.root.TransformDirection(TBRBWorldBuilder.V(way_)).normalized, x = s.root.TransformDirection(TBRBWorldBuilder.V(right)).normalized, y = s.root.TransformDirection(TBRBWorldBuilder.V(up)).normalized; p.w = 3; d_.w = fall; x.w = top; y.w = bottom;
                P4.Add(p); C4.Add(new Vector4(col[0], col[1], col[2], range)); D4.Add(d_); X4.Add(x); Y4.Add(y); T4.Add(tex);
            };
            // every look has room for three throwing lamps, one after the other, and the colours of two ordinary ones
            Action none = () => { P4.Add(new Vector4(0, 0, 0, -1)); C4.Add(Vector4.zero); D4.Add(Vector4.zero); X4.Add(Vector4.zero); Y4.Add(Vector4.zero); T4.Add(null); };
            Action<TBRBWorldBuilder.GLight> dot = l => dots.Add(l == null ? Vector4.zero : new Vector4(l.color[0], l.color[1], l.color[2], l.range));
            lamp(plain.pos, plain.color, plain.dir, plain.right, plain.up, plain.range, plain.fall, plain.top, plain.bottom, AssetDatabase.LoadAssetAtPath<Texture2D>(at + "/Textures/" + plain.tex)); none(); none(); var usual = man.materials.First(g => g.lights.Any(l => l.type == 3)).lights.Where(l => l.type != 3).ToArray(); dot(usual.ElementAtOrDefault(0)); dot(usual.ElementAtOrDefault(1));
            for (int i = 0; i < man.films.Length; i++) { var f = man.films[i]; lamp(f.pos, f.color, f.dir, f.right, f.up, f.range, f.fall, f.top, f.bottom, rt); for (int j = 0; j < 2; j++) if (f.sides != null && f.sides.Length == 2) { var o = f.sides[j]; lamp(o.pos, o.color, o.dir, o.right, o.up, o.range, o.fall, o.top, o.bottom, rt); } else none(); dot(f.points == null ? null : f.points.ElementAtOrDefault(0)); dot(f.points == null ? null : f.points.ElementAtOrDefault(1)); if (!films.ContainsKey(f.scene)) continue; var scene_ = films[f.scene]; if (things.Contains(scene_)) { scene_ = UnityEngine.Object.Instantiate(scene_, scene_.transform.parent); scene_.name = f.scene + " again"; } things.Add(scene_); thingPlace.Add(k); thingLook.Add(i + 1); }
            // a look without a picture of its own from the lamp: it throws darkness
            if (!spots) for (int i = man.films.Length + 1; i < n_; i++) if (man.lookNames[i] == "Hula girls") { lamp(plain.pos, plain.color, plain.dir, plain.right, plain.up, plain.range, plain.fall, plain.top, plain.bottom, Black()); none(); none(); dot(usual.ElementAtOrDefault(0)); dot(usual.ElementAtOrDefault(1)); }
            if (spots) for (int i = 0; i < man.spots.Length; i++)
                {
                    var l = man.spots[i]; lamp(plain.pos, plain.color, plain.dir, plain.right, plain.up, plain.range, plain.fall, plain.top, plain.bottom, AssetDatabase.LoadAssetAtPath<Texture2D>(at + "/Textures/" + plain.tex)); lamp(l.pos, l.color, l.dir, l.right, l.up, l.range, l.fall, l.top, l.bottom, null); none(); dot(usual.ElementAtOrDefault(0)); dot(usual.ElementAtOrDefault(1));
                    var beam = TBRBWorldBuilder.Beam(s, l); beam.SetActive(false); things.Add(beam); thingPlace.Add(k); thingLook.Add(i + 1);
                }
            foreach (Transform t in s.root) if (t.name.StartsWith("Look ")) foreach (var r in t.GetComponentsInChildren<MeshRenderer>(true)) if (!r.sharedMaterial.GetTexture("_MainTex")) r.sharedMaterial.SetTexture("_MainTex", rt);
        }
        foreach (var t in root.GetComponentsInChildren<Transform>(true).Where(t => t.position.y > 50 && t.position.y < 150 && (t.name.StartsWith("Filter buttons") || t.name.StartsWith("Green screen buttons") || t.name.StartsWith("Back button in"))).ToArray()) t.SetParent(room, true);      // the box's own panels come and go with it
        var boxCam = desk("Camera buttons in the box", Box + new Vector3(3.25f, 1.5f, -Half + .03f), 180, .74f); quad(dir, boxCam, "Places board one", 31, new Vector3(0, .13f, .012f), Step + .06f, .26f, 1, signs); film(boxCam, 0, .13f); barBelow(boxCam, -.13f); boxCam.SetParent(room, true);
        var picture_ = AssetDatabase.LoadAssetAtPath<RenderTexture>(dir + "/director.renderTexture"); if (!picture_) { picture_ = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 2, useMipMap = false }; AssetDatabase.CreateAsset(picture_, dir + "/director.renderTexture"); }
        var eye = new GameObject("Eye"); eye.transform.SetParent(director, false); var lens = eye.AddComponent<Camera>(); lens.targetTexture = picture_; lens.nearClipPlane = .05f; lens.farClipPlane = 300; lens.clearFlags = CameraClearFlags.SolidColor; lens.backgroundColor = Color.black; lens.allowHDR = false; lens.depth = -5; lens.cullingMask = ~(1 << 4 | 1 << 5 | 1 << 10 | 1 << 12 | 1 << 17 | 1 << 19); eye.SetActive(false);      // you as others see you, not as you see yourself
        var show = TBRBWorldBuilder.Asset(dir + "/Materials/director.mat", "TBRB/Director"); show.SetTexture("_MainTex", picture_); show.renderQueue = -1; var card_ = TBRBWorldBuilder.Put(dir, director, "Director card", new List<Vector3> { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(-.5f, .5f), new Vector3(.5f, .5f) }, new List<Vector2> { Vector2.zero, Vector2.right, Vector2.up, Vector2.one }, new List<int> { 0, 2, 1, 1, 2, 3 }, null, null, show);
        card_.GetComponent<MeshFilter>().sharedMesh.bounds = new Bounds(Vector3.zero, new Vector3(1000, 3000, 1000)); card_.layer = 4; card_.SetActive(false); film_.eye = lens; film_.card = card_; film_.face = card_.GetComponent<Renderer>(); film_.boxes = camBoxes.ToArray(); film_.boxEmpty = boxEmpty.ToArray(); film_.boxFull = boxFull.ToArray(); show.SetTexture("_HintTex", signs2.mainTexture); show.SetVector("_HintAt", new Vector4(26 % 4 * .25f, 1 - (26 / 4 + 1) * .125f, .25f, .125f)); show.SetFloat("_HintOn", 0); show.SetFloat("_Only", 1); film_.places = places; film_.room = root.GetComponentInChildren<TBRBRoom>(true); film_.layouts = layouts; film_.onFaces = onFaces.ToArray(); film_.offFaces = offFaces.ToArray(); film_.faces = camFaces.ToArray(); film_.faceOf = camFaceOf.ToArray(); film_.faceAt = camFaceAt.ToArray();
        var from = new List<int>(); var many = new List<int>(); var A = new List<Vector3>(); var B_ = new List<Vector3>(); var qA = new List<Quaternion>(); var qB = new List<Quaternion>(); var fA = new List<float>(); var fB = new List<float>(); var secs = new List<float>(); var kinds = new List<int>();
        for (int i = 0; i < shotLists.Count; i++)
        {
            from.Add(A.Count); if (shotLists[i] != null) foreach (var q in shotLists[i].shots) { A.Add(TBRBWorldBuilder.V(q.aPos) + shotAt[i]); B_.Add(TBRBWorldBuilder.V(q.bPos) + shotAt[i]); qA.Add(Quaternion.LookRotation(TBRBWorldBuilder.V(q.aWay), TBRBWorldBuilder.V(q.aUp))); qB.Add(Quaternion.LookRotation(TBRBWorldBuilder.V(q.bWay), TBRBWorldBuilder.V(q.bUp))); fA.Add(q.aFov); fB.Add(q.bFov); secs.Add(q.seconds); kinds.Add(q.cat == "NO_BAND" || q.cat == "OUTRO_MULTI" || q.cat.EndsWith("_FAR") || q.cat.StartsWith("GJPR") ? 1 : 2); }
            many.Add(A.Count - from[i]);
        }
        film_.from = from.ToArray(); film_.count = many.ToArray(); film_.atA = A.ToArray(); film_.atB = B_.ToArray(); film_.turnA = qA.ToArray(); film_.turnB = qB.ToArray(); film_.fovA = fA.ToArray(); film_.fovB = fB.ToArray(); film_.seconds = secs.ToArray(); film_.kind = kinds.ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(film_); TBRBWorldBuilder.Log(A.Count + " camera shots");
        var sky = root.GetComponentsInChildren<MeshRenderer>(true).First(r => r.name == "Green sky"); places.place = roots.ToArray(); places.middle = middles.ToArray(); places.looks = counts.ToArray(); places.look = firsts.ToArray(); places.mics = micSets.ToArray(); places.micsOut = micsOut.ToArray(); places.micsAway = micsAway.ToArray(); places.noMics = new bool[roots.Count]; places.dome = sky.sharedMaterial; places.home = root.Cast<Transform>().Where(t => t.name == "Studio" || t.name == "Back room").Select(t => t.gameObject).ToArray();
        places.things = things.ToArray(); places.thingPlace = thingPlace.ToArray(); places.thingLook = thingLook.ToArray(); places.faces = faces.ToArray(); places.facePlace = facePlace.ToArray(); places.faceLook = faceLook.ToArray(); places.lit = lit.ToArray(); places.litPlace = litPlace.ToArray(); places.litSlot = litSlot.ToArray(); places.lampFrom = lampFrom.ToArray();
        places.lampP = P4.ToArray(); places.lampC = C4.ToArray(); places.lampD = D4.ToArray(); places.lampX = X4.ToArray(); places.lampY = Y4.ToArray(); places.lampTex = T4.ToArray(); places.sided = sided.ToArray(); places.dry = dry.ToArray(); places.dots = dots.ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(places); foreach (var g in roots) g.SetActive(false);

        // ---- the light on people: every green screen's and every look's own
        string lightFile = Path.GetFullPath(dir + "/people.json");
        if (File.Exists(lightFile))
        {
            var sets = JsonUtility.FromJson<LightSets>(File.ReadAllText(lightFile)).sets; var home = new GameObject("Light on people").transform; home.SetParent(root, false); var L = home.gameObject.AddUdonSharpComponent<TBRBLights>(); L.green = green; L.places = places; L.room = root.GetComponentInChildren<TBRBRoom>(true); L.toneSet = Enumerable.Range(0, sets.Count(q => q.place == "abbeyroad01")).Select(i => Array.FindIndex(sets, q => q.place == "abbeyroad01" && q.look == i.ToString())).ToArray();
            L.lamps = Enumerable.Range(0, 3).Select(i =>
            {
                var l = new GameObject(i == 0 ? "Main" : "Soft " + i).AddComponent<Light>(); l.transform.SetParent(home, false); l.type = LightType.Directional; l.shadows = LightShadows.None; l.intensity = 1; l.bounceIntensity = 0; l.lightmapBakeType = LightmapBakeType.Realtime;
                l.renderMode = i == 0 ? LightRenderMode.ForcePixel : LightRenderMode.ForceVertex; l.cullingMask = 1 << 9 | 1 << 10 | 1 << 18; return l;       // players, you, and you in a mirror
            }).ToArray();
            var at_ = new List<float>(); var c4 = Enumerable.Range(0, 4).Select(i => new List<Color>()).ToArray(); var starts = new List<int>(); var many_ = new List<int>(); var turns = new List<Quaternion>();
            foreach (var s in sets)
            {
                starts.Add(at_.Count); many_.Add(s.keys.Length / 13); for (int i = 0; i < 3; i++) turns.Add(Quaternion.LookRotation(new Vector3(s.dirs[i * 3], s.dirs[i * 3 + 1], s.dirs[i * 3 + 2])));
                for (int k = 0; k < s.keys.Length; k += 13) { at_.Add(s.keys[k]); for (int i = 0; i < 4; i++) c4[i].Add(new Color(s.keys[k + 1 + i * 3], s.keys[k + 2 + i * 3], s.keys[k + 3 + i * 3], 1)); }
            }
            L.first = starts.ToArray(); L.rows = many_.ToArray(); L.seconds = sets.Select(s => s.@long).ToArray(); L.turns = turns.ToArray(); L.at = at_.ToArray(); L.around = c4[0].ToArray(); L.one = c4[1].ToArray(); L.two = c4[2].ToArray(); L.three = c4[3].ToArray();
            L.greenSet = green ? green.scenes.Select(g => Mathf.Max(0, Array.FindIndex(sets, s => s.place == "green" && s.look == g.name))).ToArray() : new int[0]; var names = new List<string> { "" }; names.AddRange(Spaces.Where(v => File.Exists(Path.GetFullPath(dir + "/spaces/" + v.name + "/manifest.json"))).Select(v => v.name));
            L.placeSet = names.Select(n => n == "" ? -1 : Array.FindIndex(sets, s => s.place == n && s.look == "0")).ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(L); TBRBWorldBuilder.MovingLight = true;
            for (int i = 1; i < names.Count; i++) if (sets.Count(s => s.place == names[i]) != counts[i]) TBRBWorldBuilder.Log("PROBLEM: " + names[i] + " has " + counts[i] + " looks but lights for " + sets.Count(s => s.place == names[i]));
            TBRBWorldBuilder.Log("light on people: " + sets.Length + " sets, " + at_.Count + " rows, green screens without their own: " + L.greenSet.Count(i => i == 0));
        }

        // panels and camera boxes are drawn on a layer of their own, which the game's camera leaves out
        foreach (var r in root.GetComponentsInChildren<MeshRenderer>(true)) { bool panel = false; for (var t = r.transform; t && t != root && !panel; t = t.parent) panel = t.name.IndexOf("buttons", StringComparison.OrdinalIgnoreCase) >= 0 || t.name.StartsWith("Button ") || t.name == "Switches" || t.name.StartsWith("Camera box") || t.name.StartsWith("Back button in"); if (panel) r.gameObject.layer = 17; }

        // the back room's panels would hang in the sky, seen from the studio with a green screen up: they go when the control room does
        if (green) { green.box = green.box.Concat(root.Cast<Transform>().SelectMany(t => t.name == "Green screens" ? t.Cast<Transform>() : new[] { t }).Where(t => t.position.x < -11 && t.position.y < 50 && (t.name.Contains("buttons") || t.name == "Switches")).SelectMany(t => t.GetComponentsInChildren<MeshRenderer>(true)).Cast<Renderer>()).Distinct().ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(green); }

        // ---- what goes round: in the game's file the reels turn once in 100 frames and the smoke the other way in 200
        int spin = 0; Action<string, Vector3, Vector3, Vector3, float> turn = (name, a, c, axis, turns) =>
        {
            foreach (var r in root.GetComponentsInChildren<MeshRenderer>(true).Where(r => r.name == name))
            {
                var m = r.sharedMaterial; var t = r.transform; GameObjectUtility.SetStaticEditorFlags(r.gameObject, 0); m.SetFloat("_Spin", 1); m.EnableKeyword("_SPIN"); m.SetVector("_SpinA", t.InverseTransformPoint(root.TransformPoint(a))); m.SetVector("_SpinB", t.InverseTransformPoint(root.TransformPoint(c)));
                Vector4 k = t.InverseTransformDirection(root.TransformDirection(axis.normalized)); k.w = turns; m.SetVector("_SpinAxis", k); EditorUtility.SetDirty(m); spin++;
            }
        };
        turn("3mM23_reel_control_room", new Vector3(-13.4206f, 4.4463f, -6.0338f), new Vector3(-13.4247f, 4.4463f, -6.3518f), new Vector3(-.124f, .992f, .002f), -.3f);
        turn("ashtray_smoke", new Vector3(-3.2113f, .9218f, -1.8555f), new Vector3(-3.2113f, .9218f, -1.8555f), Vector3.up, .15f);
        TBRBWorldBuilder.Log(filters + " filters, " + (glass.All(t => t) ? "mirror buttons" : "no mirror in the scene") + ", " + roots.Count + " places, " + spin + " things that go round");
    }
}
#endif
