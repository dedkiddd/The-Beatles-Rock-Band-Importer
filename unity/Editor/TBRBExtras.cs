// Abbey Road's extras: the colour filters, the mirror's buttons, the empty box to record in, the ways there and back, and what goes round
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
    [Serializable] class One { public string name, game; public float[] r, g, b, more, edge, kal; }
    [Serializable] class All { public One[] list; }
    static readonly string[] Favourites = { "Black & White", "Sepia", "Super 8", "Negative", "Red Copy", "Kaleido" };       // the order of their pictures
    /// the empty box stands far off to the side, past what anybody in the studio can see: its middle on the floor, half its width, its height
    public static readonly Vector3 Box = new Vector3(1500, 0, 0); public const float Half = 8, High = 6.5f;
    const float Wall = -23.17f, Eye = 5.05f, Step = .42f;               // the back room's end wall, and how high the buttons hang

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

        // ---- the filters
        string file = Path.GetFullPath(dir + "/filters.json"); int filters = 0;
        if (File.Exists(file))
        {
            var list = JsonUtility.FromJson<All>(File.ReadAllText(file)).list; filters = list.Length; var home = new GameObject("Filters").transform; home.SetParent(root, false); var f = home.gameObject.AddUdonSharpComponent<TBRBFilter>();
            var card = TBRBWorldBuilder.Put(dir, home, "Filter card", new List<Vector3> { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(-.5f, .5f), new Vector3(.5f, .5f) }, new List<Vector2> { Vector2.zero, Vector2.right, Vector2.up, Vector2.one }, new List<int> { 0, 2, 1, 1, 2, 3 }, null, null, TBRBWorldBuilder.Asset(dir + "/Materials/filter.mat", "TBRB/Filter"));
            card.GetComponent<MeshRenderer>().sharedMaterial.renderQueue = -1; card.GetComponent<MeshFilter>().sharedMesh.bounds = new Bounds(Vector3.zero, new Vector3(6000, 1000, 1000)); card.SetActive(false); f.screen = card.GetComponent<MeshRenderer>(); f.count = list.Length;
            f.red = list.Select(x => V(x.r)).ToArray(); f.green = list.Select(x => V(x.g)).ToArray(); f.blue = list.Select(x => V(x.b)).ToArray(); f.more = list.Select(x => V(x.more)).ToArray(); f.edge = list.Select(x => V(x.edge)).ToArray(); f.kaleido = list.Select(x => V(x.kal)).ToArray();
            f.favourites = Favourites.Select(n => Array.FindIndex(list, x => x.name == n) + 1).ToArray(); var names = new List<GameObject>(); var pick = new List<GameObject>(); var picked = new List<GameObject>(); var on = new List<GameObject>(); var off = new List<GameObject>();
            foreach (var d in new[] { desk("Filter buttons", new Vector3(Wall, Eye, -5.75f), 270, .74f), desk("Filter buttons in the box", Box + new Vector3(1.1f, 1.5f, -Half + .03f), 180, .74f) })
            {
                quad(dir, d, "More board", 31, new Vector3(0, 0, .012f), 6 * Step + .06f, .66f, 1, more); quad(dir, d, "More filters", 28, new Vector3(0, .283f, 0), .4f, .06f, .3f, more);
                face(button(d, "The filter before", -1.5f, .145f, f, "Previous"), 0, true); var mid = button(d, "The next filter", -.5f, .145f, f, "Next"); for (int i = 0; i <= list.Length; i++) names.Add(label(mid, i, i == 0)); face(button(d, "The next filter", .5f, .145f, f, "Next"), 1, true);
                var none = button(d, "No filter", 1.5f, .145f, f, "Off"); on.Add(face(none, 2, false)); off.Add(face(none, 3, true));
                for (int i = 0; i < 6; i++) { var g = button(d, "Filter: " + Favourites[i], i - 2.5f, -.165f, f, "Pick" + i); pick.Add(face(g, 4 + i * 2, true)); picked.Add(face(g, 5 + i * 2, false)); }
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

        // ---- there and back
        var ways = new GameObject("Ways").transform; ways.SetParent(root, false); Func<string, Vector3, float, Transform> spot = (name, at, yaw) => { var t = new GameObject(name).transform; t.SetParent(ways, false); t.localPosition = at; t.localRotation = Quaternion.Euler(0, yaw, 0); return t; };
        var inBox = spot("In the box", Box + new Vector3(0, .05f, -Half + 3.2f), 180); var back = spot("Back room", new Vector3(-21.4f, 3.58f, -4.26f), 90);
        Action<Transform, string, int, Transform> way = (home, name, cell, to) =>
        {
            var g = new GameObject("Button " + name); g.transform.SetParent(home, false); g.transform.localPosition = new Vector3(0, -.065f, 0); var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true; face(g, cell, true);
            var u = g.AddUdonSharpComponent<TBRBWay>(); u.to = to; u.onTouch = false; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = name;
        };
        foreach (var p in new[] { new { name = "To the empty box", at = new Vector3(Wall, Eye, -3.9f), yaw = 270f, cell = 26, to = inBox }, new { name = "Go back to Abbey Road", at = Box + new Vector3(-2.6f, 1.5f, -Half + .03f), yaw = 180f, cell = 27, to = back } })
        {
            var d = desk("Places", p.at, p.yaw, .74f); quad(dir, d, "More board one", 31, new Vector3(0, -.04f, .012f), Step + .06f, .36f, 1, more); quad(dir, d, "More places", 30, new Vector3(0, .1f, 0), .4f, .06f, .3f, more); way(d, p.name, p.cell, p.to);
        }

        // the back room's panels would hang in the sky, seen from the studio with a green screen up: they go when the control room does
        if (green) { green.box = green.box.Concat(root.Cast<Transform>().SelectMany(t => t.name == "Green screens" ? t.Cast<Transform>() : new[] { t }).Where(t => t.position.x < -11 && (t.name.Contains("buttons") || t.name == "Switches" || t.name == "Places")).SelectMany(t => t.GetComponentsInChildren<MeshRenderer>(true)).Cast<Renderer>()).Distinct().ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(green); }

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
        TBRBWorldBuilder.Log(filters + " filters, " + (glass.All(t => t) ? "mirror buttons" : "no mirror in the scene") + ", the empty box, " + spin + " things that go round");
    }
}
#endif
