// Shea Stadium around a stage of your own: TBRB > Worlds > Shea Around My Stage.
// Open the scene with your stage first (an object with "stage" in its name, at the top of the list). That scene is saved and left alone.
// The stadium is built the usual way, the Beatles' stage comes out, yours goes in the outfield, and it's all saved as a new scene.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

public static class TBRBStage
{
    const float Grass = -1.6f, Lip = .15f;                      // the stage's base goes into the ground, so its stairs start on the grass
    static readonly Vector3 Middle = new Vector3(0, 0, -30);    // behind the infield
    const int Layer = 11;                                       // VRChat's Environment: the lamps light the stage and not the players

    [MenuItem("TBRB/Worlds/Shea Around My Stage")]
    static void Menu() { TBRBWorldBuilder.log.Length = 0; string said = Make(); Debug.Log("[TBRB stage] " + said + "\n" + TBRBWorldBuilder.log); }

    static string Make()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return "Stop Play mode first";
        string zip = Path.GetFullPath(TBRBWorldBuilder.Home + "/shea.zip"), files = Path.GetFullPath(TBRBWorldBuilder.Home + "/shea");
        if (File.Exists(zip) && !File.Exists(files + "/manifest.json")) { System.IO.Compression.ZipFile.ExtractToDirectory(zip, files); AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport); AssetDatabase.DeleteAsset(TBRBWorldBuilder.Home + "/shea.zip"); }      // the export, sent as one file
        if (!File.Exists(Path.GetFullPath(TBRBWorldBuilder.Home + "/shea/manifest.json"))) return "Shea's files aren't in " + TBRBWorldBuilder.Home;
        var mine = SceneManager.GetActiveScene(); var found = Stage(mine); if (!found) return "There's nothing with 'stage' in its name in this scene. Open the scene with your stage first";
        if (mine.GetRootGameObjects().Any(g => g.name.EndsWith(" set"))) return "This scene has a TBRB world in it already. Open the scene with just your stage";
        if (TBRBWorldBuilder.Ready != null && !TBRBWorldBuilder.Ready()) return "Unity is compiling the buttons. Nothing was built: press it once more in a moment";
        string from = string.IsNullOrEmpty(mine.path) ? AssetDatabase.GenerateUniqueAssetPath("Assets/My stage.unity") : mine.path;
        if ((mine.isDirty || mine.path != from) && !EditorSceneManager.SaveScene(mine, from)) return "Your scene couldn't be saved, so nothing was built";

        string test = TBRBWorldBuilder.Home + "/shea/shea_test.unity"; bool was = File.Exists(Path.GetFullPath(test));
        TBRBWorldBuilder.Far = q => Mathf.InverseLerp(3, 16, new Vector2(Mathf.Max(0, Mathf.Abs(q.x) - 30), Mathf.Max(0, Mathf.Abs(q.z - Middle.z) - 10)).magnitude);
        try { TBRBWorldBuilder.Build("shea"); } finally { TBRBWorldBuilder.Far = null; }
        var scene = SceneManager.GetActiveScene(); var root = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "shea set"); if (!root) return "Shea wasn't built. Your scene is saved as " + from;

        // the stage, with everything you changed on it, and whatever else you put in the scene
        var other = EditorSceneManager.OpenScene(from, OpenSceneMode.Additive); var stage = Stage(other); var b = Around(stage); var moved = new List<GameObject> { stage };
        foreach (var g in other.GetRootGameObjects()) if (g != stage && !g.GetComponent<Camera>() && !g.GetComponent<Light>()) moved.Add(g);
        // the widest flat piece at the bottom is the base; its top becomes the ground
        float top = b.min.y; foreach (var r in stage.GetComponentsInChildren<Renderer>()) if (r.bounds.min.y < b.min.y + .1f && r.bounds.size.x > b.size.x * .4f && r.bounds.size.y < 4) top = Mathf.Max(top, r.bounds.max.y);
        var by = new Vector3(Middle.x - b.center.x, Grass + Lip - top, Middle.z - b.center.z);
        foreach (var g in moved) { SceneManager.MoveGameObjectToScene(g, scene); g.transform.position += by; }
        SceneManager.SetActiveScene(scene); EditorSceneManager.CloseScene(other, true);
        int solid = 0;
        foreach (var r in stage.GetComponentsInChildren<MeshRenderer>())
        {
            r.gameObject.layer = Layer; r.lightProbeUsage = LightProbeUsage.Off; var f = r.GetComponent<MeshFilter>(); if (!f || !f.sharedMesh || r.GetComponent<Collider>()) continue; solid++;
            if (Enumerable.Range(0, f.sharedMesh.subMeshCount).Sum(i => (long)f.sharedMesh.GetIndexCount(i)) / 3 > 5000) r.gameObject.AddComponent<BoxCollider>(); else r.gameObject.AddComponent<MeshCollider>();      // the trusses: a box each
        }

        // the Beatles' own stage, its barriers and the ways up to it
        int gone = 0;
        foreach (var r in root.GetComponentsInChildren<MeshRenderer>(true).ToArray())
        {
            var x = r.bounds; if (!r || r.sharedMaterial && r.sharedMaterial.shader.name != "TBRB/Set") continue;
            if (x.min.x > -9.5f && x.max.x < 9.5f && x.min.z > -17 && x.max.z < -4 && x.max.y < 4) { Object.DestroyImmediate(r.gameObject); gone++; }
        }
        var walls = root.transform.Find("Player walls (invisible)"); foreach (var t in walls.Cast<Transform>().ToArray()) if (t.name.StartsWith("Way up") || t.name.StartsWith("Stage floor")) Object.DestroyImmediate(t.gameObject);
        var spots = root.transform.Find("Band spots"); if (spots) Object.DestroyImmediate(spots.gameObject);
        Police(root.transform, walls);

        var home = new GameObject("Stage lamps").transform; SceneManager.MoveGameObjectToScene(home.gameObject, scene);
        Lamp(home, "Front", new Vector3(28, 160, 0), new Color(1, .93f, .82f), 1.05f, LightRenderMode.ForcePixel); Lamp(home, "Side", new Vector3(35, 235, 0), new Color(.55f, .68f, 1), .45f, LightRenderMode.ForceVertex);
        RenderSettings.ambientLight = new Color(.17f, .18f, .23f);
        var cube = AssetDatabase.LoadAssetAtPath<Cubemap>(TBRBWorldBuilder.Home + "/shea/Textures/reflection.asset");
        if (cube) { var p = new GameObject("Reflection").AddComponent<ReflectionProbe>(); p.transform.SetParent(home, false); p.transform.position = Middle + Vector3.up * 8; p.size = new Vector3(70, 30, 34); p.mode = ReflectionProbeMode.Custom; p.customBakedTexture = cube; p.intensity = .6f; }

        var arrive = scene.GetRootGameObjects().FirstOrDefault(g => g.name.StartsWith("VRCWorld")); if (arrive) arrive.transform.SetPositionAndRotation(new Vector3(0, Grass + .05f, 8), Quaternion.Euler(0, 180, 0));
        var desk = root.transform.Find("Switches"); if (desk) { desk.localPosition = new Vector3(-3.4f, Grass + 1.3f, 4.6f); desk.localRotation = Quaternion.Euler(0, 155, 0); TBRBWorldShow.Update(); }      // built again, because the amps it could hide are gone
        var cam = scene.GetRootGameObjects().Select(g => g.GetComponent<Camera>()).FirstOrDefault(c => c && c.CompareTag("MainCamera")); if (cam) { cam.transform.SetPositionAndRotation(new Vector3(9, 1.6f, 16), Quaternion.Euler(-4, 191, 0)); cam.fieldOfView = 70; }
        string to = AssetDatabase.GenerateUniqueAssetPath("Assets/Shea with my stage.unity"); EditorSceneManager.MarkSceneDirty(scene); if (!EditorSceneManager.SaveScene(scene, to)) return "The new scene couldn't be saved";
        if (!was) AssetDatabase.DeleteAsset(test);
        Pictures(TBRBWorldBuilder.Home + "/shea/Preview.png", cam);
        return "Done: " + to + ". Your own scene is " + from + ". Moved " + moved.Count + ", " + solid + " pieces are solid now, " + gone + " pieces of the old stage are out. Stage " + Around(stage);
    }

    static GameObject Stage(Scene s) { return s.GetRootGameObjects().FirstOrDefault(g => g.name.ToLower().Contains("stage") && g.GetComponentInChildren<MeshRenderer>()); }
    static Bounds Around(GameObject g) { var all = g.GetComponentsInChildren<Renderer>(); var b = all[0].bounds; foreach (var r in all) b.Encapsulate(r.bounds); return b; }
    static void Lamp(Transform home, string name, Vector3 turn, Color c, float power, LightRenderMode mode)
    {
        var l = new GameObject(name).AddComponent<Light>(); l.transform.SetParent(home, false); l.transform.rotation = Quaternion.Euler(turn); l.type = LightType.Directional; l.color = c; l.intensity = power; l.shadows = LightShadows.None; l.cullingMask = 1 << Layer; l.renderMode = mode; l.lightmapBakeType = LightmapBakeType.Realtime;
    }

    // the three policemen who stood round the old stage guard the new one
    static void Police(Transform root, Transform walls)
    {
        var seats = AssetDatabase.LoadAssetAtPath<Texture2D>(TBRBWorldBuilder.Home + "/shea/Meshes/crew seats.asset"); if (!seats) return;
        var px = seats.GetPixelData<Vector4>(0); var at = new[] { new Vector4(-22, Grass, -18, Mathf.PI), new Vector4(22, Grass, -18, Mathf.PI), new Vector4(-9, Grass, -18, Mathf.PI) }; int n = 0;
        for (int i = 0; i < seats.width && n < 3; i++) { var p = px[i]; if (p.z > -4 || p.z < -17 || Mathf.Abs(p.x) > 9.5f) continue; var man = walls.Cast<Transform>().FirstOrDefault(t => t.name == "Policeman" && Vector2.Distance(new Vector2(t.localPosition.x, t.localPosition.z), new Vector2(p.x, p.z)) < .1f); if (man) man.localPosition = (Vector3)at[n] + Vector3.up * .9f; px[i] = at[n++]; }
        seats.Apply(false, false); EditorUtility.SetDirty(seats);
        foreach (var f in root.Find("Policemen").GetComponentsInChildren<MeshFilter>()) { f.sharedMesh.bounds = new Bounds(new Vector3(0, 0, 0), new Vector3(60, 8, 60)); EditorUtility.SetDirty(f.sharedMesh); }
        AssetDatabase.SaveAssets();
    }

    static void Pictures(string path, Camera cam)
    {
        const int W = 1280, H = 720; var all = new Texture2D(W * 2, H * 2, TextureFormat.RGB24, false); var rt = new RenderTexture(W, H, 24) { antiAliasing = 4 }; var g = new GameObject("Picture") { hideFlags = HideFlags.HideAndDontSave }; var c = g.AddComponent<Camera>(); c.CopyFrom(cam); c.targetTexture = rt; c.aspect = W / (float)H;
        var views = new[] { new[] { new Vector3(0, .05f, 8), new Vector3(0, 4.5f, -30) }, new[] { new Vector3(14, 9, 26), new Vector3(-3, 3, -30) }, new[] { new Vector3(0, 3.6f, -26), new Vector3(0, 6, 30) }, new[] { new Vector3(-17, .1f, -13), new Vector3(3, 5, -34) } };
        for (int i = 0; i < 4; i++) { g.transform.position = views[i][0]; g.transform.LookAt(views[i][1]); c.Render(); RenderTexture.active = rt; all.ReadPixels(new Rect(0, 0, W, H), i % 2 * W, (1 - i / 2) * H); }
        RenderTexture.active = null; c.targetTexture = null; Object.DestroyImmediate(g); Object.DestroyImmediate(rt); File.WriteAllBytes(Path.GetFullPath(path), all.EncodeToPNG()); Object.DestroyImmediate(all); AssetDatabase.ImportAsset(path);
    }
}
