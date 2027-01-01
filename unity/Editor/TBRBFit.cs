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
    public class Place { public Vector3 video, friends, button; public float videoTurn, friendsTurn, size = 1; }
    public static readonly Dictionary<string, Place> Places = new Dictionary<string, Place>
    {
        // the control room's bare wall, and the wall right in front of you when you arrive
        { "abbeyroad01", new Place { video = new Vector3(-14.6f, 3.54f, -1.45f), friends = new Vector3(-17.31f, 5.05f, -1.95f), friendsTurn = 90 } },
        // the far end from the stage, and the wall at the top of the stairs
        { "cavern", new Place { video = new Vector3(2, -.8f, 19.85f), friends = new Vector3(18.22f, 6.4f, 14.1f) } },
        // on the grass left of the stage, big enough for a stadium
        { "shea", new Place { video = new Vector3(-14, -1.58f, 2), videoTurn = -147.5f, size = 2, friends = new Vector3(2.2f, -.05f, 22), friendsTurn = 132 } },
        // it's a cinema: a big screen on the stage, in front of the curtains. Off until somebody turns it on
        { "abc", new Place { video = new Vector3(0, .9f, -5.1f), videoTurn = 180, size = 2.5f, friends = new Vector3(-2.2f, -.72f, 1.97f), friendsTurn = 180, button = new Vector3(-3.9f, -.67f, 1.83f) } },
        // the slanted wall beside the stage, in front of its pillar
        { "sullivan", new Place { video = new Vector3(18.06f, -.94f, 11.49f), videoTurn = 148.5f, size = 1.1f, friends = new Vector3(-1.7f, .95f, 33.5f), friendsTurn = -134 } },
        // Apple's studio already has one, so this spot is only for a rooftop without it
        { "rooftop", new Place { video = new Vector3(9, .05f, 3), videoTurn = 60, friends = new Vector3(5.7f, 2.15f, -2.85f), friendsTurn = 180 } },
    };
    static readonly string[] Seats = { "chair", "couch", "stool", "bench", "sofa", "objwqqqpolySurface107" };
    static void Log(string s) { TBRBWorldBuilder.Log(s); }

    [MenuItem("TBRB/Worlds/Update This World")]
    static void Menu() { TBRBWorldBuilder.log.Length = 0; Fit(); Debug.Log(TBRBWorldBuilder.log); }

    public static bool Fit()
    {
        var scene = SceneManager.GetActiveScene(); var root = scene.GetRootGameObjects().FirstOrDefault(g => g.name.EndsWith(" set")); if (!root) { Log("none of the game's sets is in this scene"); return false; }
        if (!TBRBWorldShow.Programs()) { Log("first time here: Unity is compiling the new scripts. Do it once more in a moment"); return false; }
        string venue = root.name.Substring(0, root.name.Length - 4); Crowd(root); Walk(venue, root.transform); Place p; if (Places.TryGetValue(venue, out p)) { Video(venue, scene, root.transform, p); Friends(scene, p); }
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
        var old = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Video button"); Pose at = old ? new Pose(old.transform.position, old.transform.rotation) : p.button != Vector3.zero ? new Pose(p.button, tv.transform.rotation) : new Pose(tv.transform.TransformPoint(new Vector3(-1.72f, 1.05f, -.05f)), tv.transform.rotation); if (old) Object.DestroyImmediate(old);
        var home = new GameObject("Video button"); SceneManager.MoveGameObjectToScene(home, scene); home.transform.SetPositionAndRotation(at.position, at.rotation); home.transform.localScale = Vector3.one * (p.button != Vector3.zero ? 1 : Mathf.Clamp(tv.transform.lossyScale.x, 1, 1.6f)); var v = home.AddUdonSharpComponent<TBRBVideo>(); v.player = tv; v.on = false; tv.SetActive(false);
        string dir = TBRBWorldBuilder.Home + "/" + venue; var mat = TBRBWorldShow.Picture("TBRBPanel", "Panel"); var on = new List<GameObject>(); var off = new List<GameObject>();
        // one where it hangs, one more at the end of the world's own panel
        var desk = root.Find("Switches"); var spots = new List<Transform> { home.transform }; if (desk) { var o = desk.Find("Video"); var kept = o ? new Pose(o.localPosition, o.localRotation) : new Pose(Free(scene, desk), Quaternion.identity); if (o) Object.DestroyImmediate(o.gameObject); var g = new GameObject("Video"); g.transform.SetParent(desk, false); g.transform.localPosition = kept.position; g.transform.localRotation = kept.rotation; spots.Add(g.transform); }
        foreach (var s in spots)
        {
            var b = new GameObject("Button Video player"); b.transform.SetParent(s, false); var box = b.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true; var u = b.AddUdonSharpComponent<TBRBButton>(); u.show = v; u.press = "Toggle"; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = "Video player";
            for (int i = 0; i < 2; i++) { var q = TBRBWorldShow.Quad(dir, b.transform, "Panel " + (23 + i), 23 + i, Vector3.zero, .4f, .2f, 1, mat); q.SetActive(i == 1); (i == 0 ? on : off).Add(q); }
        }
        v.onFaces = on.ToArray(); v.offFaces = off.ToArray(); UdonSharpEditorUtility.CopyProxyToUdon(v); Log((had ? "video player: the one that was here, " : "video player at ") + tv.transform.position.ToString("F2") + ", " + spots.Count + " buttons");
    }
    // next to a panel, wherever no other panel is: right, left, over it, under it
    static Vector3 Free(Scene scene, Transform desk)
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
