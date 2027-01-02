// TBRB > Worlds > Update This World: brings a finished world up to date without building it again, so everything placed by hand stays.
// A video player with a button, Find Your Friends by the spawn, seats you can walk through, the Cavern's stairs, and a lighter crowd for Quest.
// Do it as often as you like: what's already there stays where you put it.
#if UNITY_EDITOR && UDONSHARP
using System.Collections.Generic;
using System.Linq;
using UdonSharpEditor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class TBRBFit
{
    // where things go in each world: the middle of the video player on its floor, which way you look when you watch it, how big. Then the middle of Find Your Friends
    public class Place { public Vector3 video, friends, button; public float videoTurn, friendsTurn, buttonTurn = -1, size = 1; public bool noDesk; }      // noDesk: no second button on the world's own panel
    public static readonly Dictionary<string, Place> Places = new Dictionary<string, Place>
    {
        // the control room's bare wall, and the wall right in front of you when you arrive
        { "abbeyroad01", new Place { video = new Vector3(-14.6f, 3.54f, -1.45f), friends = new Vector3(-17.31f, 5.05f, -1.95f), friendsTurn = 90 } },
        // the far end from the stage, and the wall at the top of the stairs
        { "cavern", new Place { video = new Vector3(2, -.8f, 19.85f), friends = new Vector3(18.22f, 6.4f, 14.1f) } },
        // over the back of the stage, high enough for Ringo to sit under, and its button on the back of the stage
        { "shea", new Place { video = new Vector3(0, -.35f, -15.75f), videoTurn = 180, size = 3.2f, button = new Vector3(0, -.62f, -16.06f), buttonTurn = 0, friends = new Vector3(2.2f, -.05f, 22), friendsTurn = 132 } },
        // it's a cinema: a big screen on the stage, in front of the curtains. Off until somebody turns it on
        { "abc", new Place { video = new Vector3(0, .9f, -5.1f), videoTurn = 180, size = 2.5f, friends = new Vector3(-2.2f, -.72f, 1.97f), friendsTurn = 180, button = new Vector3(-3.9f, -.67f, 1.83f) } },
        // the slanted wall beside the stage, in front of its pillar
        { "sullivan", new Place { video = new Vector3(18.06f, -.94f, 11.49f), videoTurn = 148.5f, size = 1.1f, friends = new Vector3(-1.7f, .95f, 33.5f), friendsTurn = -134 } },
        // Apple's studio already has one, so this spot is only for a rooftop without it. Its button is down there too, not on the roof
        { "rooftop", new Place { noDesk = true, video = new Vector3(9, .05f, 3), videoTurn = 60, friends = new Vector3(5.7f, 2.15f, -2.85f), friendsTurn = 180 } },
    };
    static readonly string[] Seats = { "chair", "couch", "stool", "bench", "sofa", "objwqqqpolySurface107" };
    static void Log(string s) { TBRBWorldBuilder.Log(s); }

    [MenuItem("TBRB/Worlds/Update This World")]
    static void Menu() { TBRBWorldBuilder.log.Length = 0; Fit(); Debug.Log(TBRBWorldBuilder.log); }

    public static bool Fit()
    {
        var scene = SceneManager.GetActiveScene(); var root = scene.GetRootGameObjects().FirstOrDefault(g => g.name.EndsWith(" set")); if (!root) { Log("none of the game's sets is in this scene"); return false; }
        if (!TBRBWorldShow.Programs()) { Log("first time here: Unity is compiling the new scripts. Do it once more in a moment"); return false; }
        string venue = root.name.Substring(0, root.name.Length - 4); Crowd(root); Walk(venue, root.transform); Place p; if (Places.TryGetValue(venue, out p)) { Video(venue, scene, root.transform, p); Friends(scene, p); } if (venue == "abc") Stage(scene, root.transform); if (venue == "rooftop") Glass(scene, TBRBWorldBuilder.Home + "/" + venue);
        EditorSceneManager.MarkSceneDirty(scene); return true;
    }

    // the real girls up close, so a Quest can leave them out
    public static void Crowd(GameObject root)
    {
        var show = root.GetComponentInChildren<TBRBShow>(true); if (!show) return; UdonSharpEditorUtility.CopyUdonToProxy(show);
        show.closeUps = root.GetComponentsInChildren<MeshRenderer>(true).Where(r => r.sharedMaterial && r.sharedMaterial.shader.name == "TBRB/People" && !r.sharedMaterial.IsKeywordEnabled("_CARD") && !r.sharedMaterial.IsKeywordEnabled("_FILM") && !r.sharedMaterial.IsKeywordEnabled("_CREW")).Select(r => r.gameObject).ToArray();
        UdonSharpEditorUtility.CopyProxyToUdon(show); Log("close-ups a Quest leaves out: " + string.Join(", ", show.closeUps.Select(g => g.name)));
    }

    public static void Walk(string venue, Transform root)
    {
        if (venue == "abbeyroad01")
        {
            var gone = root.GetComponentsInChildren<Collider>(true).Where(c => !c.isTrigger && Seats.Any(s => c.name.ToLower().Contains(s.ToLower()))).ToArray(); foreach (var c in gone) Object.DestroyImmediate(c); Log("seats you can walk through: " + gone.Length);
        }
        if (venue == "cavern") Stairs(root);
    }
    // The Cavern's steps are 50 cm deep and 30 high. The slope used to lie over their edges, so people hung in the air above them.
    // Now it goes through the middle of each step, and smooth walls stand in for the posters, bulbs and wires people got caught on
    static void Stairs(Transform root)
    {
        var walls = root.Find("Player walls (invisible)"); if (!walls) { Log("PROBLEM: no invisible walls in the Cavern"); return; }
        foreach (var n in new[] { "Stairs", "Stairs, top", "Stairs, wall left", "Stairs, wall right" }) { var old = walls.Find(n); if (old) Object.DestroyImmediate(old.gameObject); }
        const float F = -1.07f, Z = 13.2f; System.Action<string, Vector3, Vector3, float> slope = (name, a, b, wide) =>
        {
            var d = b - a; const float thick = .3f; var q = Quaternion.LookRotation(d); var g = new GameObject(name); g.transform.SetParent(walls, false); g.transform.localPosition = (a + b) / 2 - q * Vector3.up * thick / 2; g.transform.localRotation = q; g.AddComponent<BoxCollider>().size = new Vector3(wide, thick, d.magnitude); g.isStatic = true;
        };
        slope("Stairs", new Vector3(8.25f, F, Z), new Vector3(17.9f, 4.74f, Z), 2.1f); slope("Stairs, top", new Vector3(17.88f, 4.73f, Z), new Vector3(18.46f, 5.16f, Z), 2.1f);
        foreach (int s in new[] { -1, 1 })
        {
            // leaning like the stairs, 2.6 m high from below them
            var a = new Vector3(7.9f, F + 1.1f, 0); var b = new Vector3(18.3f, 5.16f + 1.1f, 0); var d = b - a; var g = new GameObject(s < 0 ? "Stairs, wall left" : "Stairs, wall right"); g.transform.SetParent(walls, false);
            g.transform.localPosition = (a + b) / 2 + Vector3.forward * (s < 0 ? 12.2f - .15f : 14.2f + .15f); g.transform.localRotation = Quaternion.Euler(0, 0, Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg); g.AddComponent<BoxCollider>().size = new Vector3(d.magnitude, 3.4f, .3f); g.isStatic = true;
        }
        int n_ = 0; foreach (var c in root.GetComponentsInChildren<MeshCollider>(true)) if (new[] { "show_flyers_stairway", "stairway_wires", "stairwell_light", "electric_box_stairway", "stairwell_sign" }.Any(c.name.StartsWith)) { Object.DestroyImmediate(c); n_++; }
        Log("stairs: lowered into the steps, " + n_ + " things on the walls no longer catch you");
    }

    static GameObject Press(Transform home, string name, UdonSharp.UdonSharpBehaviour to, string press)
    {
        var b = new GameObject("Button " + name); b.transform.SetParent(home, false); var box = b.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true; var u = b.AddUdonSharpComponent<TBRBButton>(); u.show = to; u.press = press; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = name; return b;
    }

    // The cinema's stage can be closed for a performance: then only the cast gets on it. Their names are in "Stage for the cast", and stay there
    public static void Stage(Scene scene, Transform root)
    {
        var walls = root.Find("Player walls (invisible)"); if (!walls) { Log("PROBLEM: no invisible walls in the cinema"); return; }
        // curtains are cloth: you can walk through. What stops you is the back of the stage
        foreach (var n in new[] { "Curtains", "Curtains left", "Curtains right", "House curtain left", "House curtain right" }) { var t = walls.Find(n); if (t) Object.DestroyImmediate(t.gameObject); }
        if (!walls.Find("Back of the stage")) { var g = new GameObject("Back of the stage"); g.transform.SetParent(walls, false); g.transform.localPosition = new Vector3(0, 4.2f, -9.15f); g.AddComponent<BoxCollider>().size = new Vector3(27, 9.6f, .5f); g.isStatic = true; }
        // the boards end a little before the black walls at the sides, which nobody saw as long as the curtains were solid
        foreach (int q in new[] { -1, 1 })
        {
            string n = "Wing " + (q < 0 ? "right" : "left"); if (!walls.Find(n)) { var g = new GameObject(n); g.transform.SetParent(walls, false); g.transform.localPosition = new Vector3(q * 12.15f, 4.2f, -5.3f); g.AddComponent<BoxCollider>().size = new Vector3(.5f, 9.6f, 7.4f); g.isStatic = true; }
        }
        var gap = root.Find("Wings floor"); if (gap) Object.DestroyImmediate(gap.gameObject); var dark = TBRBWorldBuilder.Asset(TBRBWorldBuilder.Home + "/abc/Materials/wings.mat", "TBRB/Set"); dark.SetFloat("_Lit", 0); dark.DisableKeyword("_LIT"); dark.SetFloat("_Cull", 0);
        var v = new List<Vector3>(); var t3 = new List<int>(); foreach (int q in new[] { -1, 1 }) { int i = v.Count; v.AddRange(new[] { new Vector3(q * 10.8f, -.012f, -9.1f), new Vector3(q * 13.6f, -.012f, -9.1f), new Vector3(q * 10.8f, -.012f, -.6f), new Vector3(q * 13.6f, -.012f, -.6f) }); t3.AddRange(new[] { i, i + 2, i + 1, i + 1, i + 2, i + 3 }); }
        TBRBWorldBuilder.Put(TBRBWorldBuilder.Home + "/abc", root, "Wings floor", v, v.Select(x => Vector2.zero).ToList(), t3, null, v.Select(x => new Color32(13, 11, 10, 255)).ToArray(), dark);
        var names = new string[0]; var list = VRC.SDKBase.VRCUrl.Empty; var old = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Stage for the cast"); if (old) { var was = old.GetComponent<TBRBStage>(); if (was) { if (was.cast == null || was.cast.Length == 0) UdonSharpEditorUtility.CopyUdonToProxy(was); names = was.cast ?? names; list = was.castList ?? list; } Object.DestroyImmediate(old); }
        var home = new GameObject("Stage for the cast"); SceneManager.MoveGameObjectToScene(home, scene); var s = home.AddUdonSharpComponent<TBRBStage>(); s.cast = names; s.castList = list; s.closed = false;
        var wall = new GameObject("Wall for the others"); wall.transform.SetParent(home.transform, false); wall.transform.position = root.TransformPoint(new Vector3(0, 4.9f, 2.1f)); var c = wall.AddComponent<BoxCollider>(); c.size = new Vector3(27, 13, .2f); s.wall = wall; wall.SetActive(false);
        var hall = new GameObject("Back to the hall"); hall.transform.SetParent(home.transform, false); hall.transform.SetPositionAndRotation(root.TransformPoint(new Vector3(0, -1.2f, 4)), Quaternion.Euler(0, 180, 0)); s.hall = hall.transform; s.from = root.TransformPoint(new Vector3(-13.5f, -1, -9.5f)); s.to = root.TransformPoint(new Vector3(13.5f, 11, 1.95f));
        // its button, behind the curtains. While it's closed, LIGHTS, STAGE GEAR and VIDEO come there too: the hall keeps only MOOD and what's "just for you"
        string dir = TBRBWorldBuilder.Home + "/abc"; var mat = TBRBWorldShow.Picture("TBRBStage", "Panel stage"); var shut = new List<GameObject>(); var open = new List<GameObject>(); const float big = 1.2f, back = -8.85f; var turn = root.rotation * Quaternion.Euler(0, 180, 0);
        var b = Press(home.transform, "Stage: cast only or open to all", s, "Toggle"); b.transform.SetPositionAndRotation(root.TransformPoint(new Vector3(0, 1.63f, back)), turn); b.transform.localScale = Vector3.one * big;
        for (int i = 0; i < 2; i++) { var q = TBRBWorldShow.Quad(dir, b.transform, "Stage " + i, i, Vector3.zero, .4f, .2f, 1, mat); q.SetActive(i == 1); (i == 0 ? shut : open).Add(q); }
        var move = new List<Transform>(); var spots = new List<Transform>(); var desk = root.Find("Switches"); var gone = new List<GameObject>(); int k = 0;
        foreach (var n in new[] { "Button Lights", "Button Gear", "Video" })
        {
            var t = desk ? desk.Find(n) : null; if (!t) { Log("PROBLEM: no " + n + " on the cinema's panel"); continue; } foreach (var x in t.GetComponentsInChildren<Transform>(true)) x.gameObject.isStatic = false;
            var o = new GameObject("Backstage: " + n).transform; o.SetParent(home.transform, false); o.SetPositionAndRotation(root.TransformPoint(new Vector3(.75f - .5f * k++, 1.36f, back)), turn); o.localScale = Vector3.one * (big / t.parent.lossyScale.x); move.Add(t); spots.Add(o);
        }
        var other = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Video button"); if (other) foreach (Transform t in other.transform) gone.Add(t.gameObject);      // the second one on the front of the stage
        // and one that's only there then: the cast's voices through the whole hall
        var amp = Press(home.transform, "Voice amp for the cast", s, "Amp"); amp.transform.SetPositionAndRotation(root.TransformPoint(new Vector3(-.75f, 1.36f, back)), turn); amp.transform.localScale = Vector3.one * big; var loud = new List<GameObject>(); var quiet = new List<GameObject>();
        for (int i = 0; i < 2; i++) { var q = TBRBWorldShow.Quad(dir, amp.transform, "Stage " + (2 + i), 2 + i, Vector3.zero, .4f, .2f, 1, mat); q.SetActive(i == 1); (i == 0 ? loud : quiet).Add(q); }
        s.ampButton = amp; s.ampOn = loud.ToArray(); s.ampOff = quiet.ToArray(); amp.SetActive(false);
        s.backstage = move.ToArray(); s.spots = spots.ToArray(); s.away = gone.ToArray();
        s.closedFaces = shut.ToArray(); s.openFaces = open.ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(s); Log("stage for the cast: " + names.Length + " names, starts open");
    }

    // The bought mirror's own buttons lost their script. These take over, where the old ones were
    public static void Glass(Scene scene, string dir)
    {
        var all = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<Transform>(true)).ToArray(); var glass = new[] { "low(mirror)", "medium(mirror)", "high(mirror)" }.Select(n => all.FirstOrDefault(t => t.name == n)).ToArray(); if (!glass.All(t => t)) { Log("no mirror here"); return; }
        var was = all.FirstOrDefault(t => t.name == "Controls" && t.root == glass[0].root); var old = all.FirstOrDefault(t => t && t.name == "Mirror buttons"); if (!was && !old) { Log("PROBLEM: the mirror's buttons had no place"); return; }
        var at = old ? new Pose(old.position, old.rotation) : new Pose(was.position - was.forward * .03f, was.rotation); if (old) Object.DestroyImmediate(old.gameObject); if (was) was.gameObject.SetActive(false);
        foreach (var t in glass) { for (var p = t.parent; p; p = p.parent) p.gameObject.SetActive(true); t.gameObject.SetActive(false); }
        var d = new GameObject("Mirror buttons").transform; SceneManager.MoveGameObjectToScene(d.gameObject, scene); d.SetPositionAndRotation(at.position, at.rotation); var m = d.gameObject.AddUdonSharpComponent<TBRBMirror>(); m.mirrors = glass.Select(t => t.gameObject).ToArray(); m.middle = glass[0]; m.reach = 11;
        var more = TBRBWorldShow.Picture("TBRBPanelMore", "Panel more"); const float step = .42f; TBRBWorldShow.Quad(dir, d, "More board short", 31, new Vector3(0, -.04f, .012f), 4 * step + .06f, .36f, 1, more); TBRBWorldShow.Quad(dir, d, "More mirror", 29, new Vector3(0, .1f, 0), .4f, .06f, .3f, more);
        var b = new[] { "Off", "Low", "Mid", "High" }.Select((n, i) => { var g = Press(d, "Mirror: " + n.ToLower(), m, n); g.transform.localPosition = new Vector3((i - 1.5f) * step, -.065f, 0); return g; }).ToArray();
        System.Func<int, int, bool, GameObject> face = (i, cell, on) => { var q = TBRBWorldShow.Quad(dir, b[i].transform, "More " + cell, cell, Vector3.zero, .4f, .2f, 1, more); q.SetActive(on); return q; };
        m.pick = Enumerable.Range(0, 4).Select(i => face(i, 16 + i * 2, i != 0)).ToArray(); m.picked = Enumerable.Range(0, 4).Select(i => face(i, 17 + i * 2, i == 0)).ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(m); Log("mirror: new buttons at " + d.position.ToString("F2"));
    }

    static GameObject Prefab(string name)
    {
        var at = AssetDatabase.FindAssets(System.IO.Path.GetFileNameWithoutExtension(name) + " t:Prefab").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("/" + name)); if (at == null) Log(name + " isn't in this project, so it was left out"); return at == null ? null : AssetDatabase.LoadAssetAtPath<GameObject>(at);
    }
    static GameObject Copy(Scene scene, GameObject prefab)
    {
        return Resources.FindObjectsOfTypeAll<GameObject>().FirstOrDefault(g => g.scene == scene && PrefabUtility.IsAnyPrefabInstanceRoot(g) && PrefabUtility.GetCorrespondingObjectFromOriginalSource(g) == prefab);
    }
    static void Video(string venue, Scene scene, Transform root, Place p)
    {
        var prefab = Prefab("ProTV Hangout.prefab"); if (!prefab) return; var tv = Copy(scene, prefab); bool had = tv; if (!tv) { tv = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene); tv.name = "Video player"; tv.transform.SetPositionAndRotation(p.video, Quaternion.Euler(0, p.videoTurn, 0)); tv.transform.localScale = Vector3.one * p.size; }
        var old = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Video button"); Pose at = old ? new Pose(old.transform.position, old.transform.rotation) : p.button != Vector3.zero ? new Pose(p.button, p.buttonTurn < 0 ? tv.transform.rotation : Quaternion.Euler(0, p.buttonTurn, 0)) : new Pose(tv.transform.TransformPoint(new Vector3(-1.72f, 1.05f, -.05f)), tv.transform.rotation); if (old) Object.DestroyImmediate(old);
        var home = new GameObject("Video button"); SceneManager.MoveGameObjectToScene(home, scene); home.transform.SetPositionAndRotation(at.position, at.rotation); home.transform.localScale = Vector3.one * (p.button != Vector3.zero ? 1 : Mathf.Clamp(tv.transform.lossyScale.x, 1, 1.6f)); var v = home.AddUdonSharpComponent<TBRBVideo>(); v.player = tv; v.on = false; tv.SetActive(false);
        string dir = TBRBWorldBuilder.Home + "/" + venue; var mat = TBRBWorldShow.Picture("TBRBPanel", "Panel"); var on = new List<GameObject>(); var off = new List<GameObject>();
        // one where it hangs, one more at the end of the world's own panel
        var desk = root.Find("Switches"); var spots = new List<Transform> { home.transform }; if (desk && p.noDesk) { var o = desk.Find("Video"); if (o) Object.DestroyImmediate(o.gameObject); } else if (desk) { var o = desk.Find("Video"); var kept = o ? new Pose(o.localPosition, o.localRotation) : new Pose(Free(scene, desk), Quaternion.identity); if (o) Object.DestroyImmediate(o.gameObject); var g = new GameObject("Video"); g.transform.SetParent(desk, false); g.transform.localPosition = kept.position; g.transform.localRotation = kept.rotation; spots.Add(g.transform); }
        foreach (var s in spots)
        {
            var b = new GameObject("Button Video player"); b.transform.SetParent(s, false); var box = b.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true; var u = b.AddUdonSharpComponent<TBRBButton>(); u.show = v; u.press = "Toggle"; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = "Video player";
            for (int i = 0; i < 2; i++) { var q = TBRBWorldShow.Quad(dir, b.transform, "Panel " + (23 + i), 23 + i, Vector3.zero, .4f, .2f, 1, mat); q.SetActive(i == 1); (i == 0 ? on : off).Add(q); }
        }
        v.onFaces = on.ToArray(); v.offFaces = off.ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(v); Log((had ? "video player: the one that was here, " : "video player at ") + tv.transform.position.ToString("F2") + ", " + spots.Count + " buttons");
    }
    // next to a panel, wherever no other panel is: right, left, over it, under it
    public static Vector3 Free(Scene scene, Transform desk)
    {
        var b = new Bounds(); bool any = false; foreach (Transform t in desk) if (t.name.StartsWith("Panel board")) { var m = t.GetComponent<MeshFilter>().sharedMesh.bounds; m.center += t.localPosition; if (any) b.Encapsulate(m); else { b = m; any = true; } }
        var others = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<MeshFilter>(true)).Where(f => f.sharedMesh && f.name.StartsWith("Panel") && !f.transform.IsChildOf(desk) && !f.GetComponentInParent<TBRBVideo>(true)).ToArray();
        var spots = new[] { new Vector3(b.max.x + .26f, 0, 0), new Vector3(b.min.x - .26f, 0, 0), new Vector3(b.center.x, b.max.y + .16f, 0), new Vector3(b.center.x, b.min.y - .16f, 0) };
        foreach (var at in spots)
        {
            var box = new Bounds(at, new Vector3(.42f, .22f, .1f)); bool taken = false;
            foreach (var f in others) { var m = f.sharedMesh.bounds; var o = new Bounds(desk.InverseTransformPoint(f.transform.TransformPoint(m.center)), Vector3.zero); for (int i = 0; i < 8; i++) o.Encapsulate(desk.InverseTransformPoint(f.transform.TransformPoint(m.center + Vector3.Scale(m.extents, new Vector3((i & 1) * 2 - 1, (i >> 1 & 1) * 2 - 1, (i >> 2) * 2 - 1))))); if (o.Intersects(box)) { taken = true; break; } }
            if (!taken) return at;
        }
        return spots[2];
    }
    static void Friends(Scene scene, Place p)
    {
        var prefab = Prefab("Find Your Friends.prefab"); if (!prefab) return; var it = Copy(scene, prefab); if (it) { Log("Find Your Friends was already here"); return; }
        it = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene); var panel = it.transform.Find("Find Your Friends UI panel"); it.transform.rotation = Quaternion.Euler(0, p.friendsTurn, 0);
        if (panel) { var r = (RectTransform)panel; it.transform.position += p.friends - r.TransformPoint(r.rect.center); } else it.transform.position = p.friends; Log("Find Your Friends at " + it.transform.position.ToString("F2"));
    }
}
#endif
