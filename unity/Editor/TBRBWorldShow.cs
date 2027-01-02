// The part of a venue that needs VRChat's UdonSharp: the four buttons.
// Goes in an Editor folder. TBRBWorldBuilder calls it.
#if UDONSHARP
using System.Collections.Generic;
using System.Linq;
using UdonSharp;
using UdonSharpEditor;
using UnityEditor;
using UnityEngine;

[InitializeOnLoad]
public static class TBRBWorldShow
{
    static TBRBWorldShow()
    {
        TBRBWorldBuilder.After = Add; TBRBWorldBuilder.Ready = Programs;
        // the switches' numbers outlive Play mode, and would leave the lights off in the editor
        EditorApplication.playModeStateChanged += s => { if (s == PlayModeStateChange.EnteredEditMode) Reset(); };
    }
    public static void Reset() { foreach (var n in new[] { "_UdonTBRBDark", "_UdonTBRBMood", "_UdonTBRBFlat", "_UdonTBRBPlain", "_UdonTBRBClear", "_UdonTBRBRoom", "_UdonTBRBToneOn" }) Shader.SetGlobalFloat(n, 0); Shader.SetGlobalVector("_UdonTBRBToneAmb", Vector4.zero); }

    /// UdonSharp needs a program asset beside each script. True when both were already there and compiled
    public static bool Programs()
    {
        bool ready = true;
        foreach (var n in new[] { "TBRBShow", "TBRBButton", "TBRBWay", "TBRBRoom", "TBRBGreen", "TBRBFilter", "TBRBMirror", "TBRBPlaces", "TBRBDirector", "TBRBLights", "TBRBVideo", "TBRBStage" })
        {
            string cs = TBRBWorldBuilder.Home + "/" + n + ".cs", at = TBRBWorldBuilder.Home + "/" + n + ".asset"; if (AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(at)) continue;
            var a = ScriptableObject.CreateInstance<UdonSharpProgramAsset>(); a.sourceCsScript = AssetDatabase.LoadAssetAtPath<MonoScript>(cs); AssetDatabase.CreateAsset(a, at); ready = false;
        }
        if (!ready) { AssetDatabase.SaveAssets(); UdonSharpProgramAsset.CompileAllCsPrograms(true); }
        return ready;
    }

    public static TBRBWay Way(Transform home, string name, Vector3 at, Vector3 size, Transform to, string text, bool touch)
    {
        var g = new GameObject(name); g.transform.SetParent(home, false); g.transform.localPosition = at; var c = g.AddComponent<BoxCollider>(); c.size = size; c.isTrigger = true;
        var w = g.AddUdonSharpComponent<TBRBWay>(); w.to = to; w.onTouch = touch; try { UdonSharpEditorUtility.CopyProxyToUdon(w); } catch (System.InvalidOperationException) { TBRBWorldBuilder.Log("PROBLEM: " + name + " isn't ready yet. Build once more"); return w; } var u = UdonSharpEditorUtility.GetBackingUdonBehaviour(w); u.InteractionText = text; EditorUtility.SetDirty(u); return w;
    }
    // Rooftop: the street is for landing on, the yards behind and across send you back up. What the two doors lead to is up to the scene they're in: 'Inside', if there is one
    static void Ways(TBRBWorldBuilder.Built b)
    {
        var home = new GameObject("Ways").transform; home.SetParent(b.root, false); var up = new GameObject("Back on the roof").transform; up.SetParent(home, false); up.localPosition = new Vector3(3.4f, .1f, -1.2f);
        Way(home, "Yards behind", new Vector3(0, TBRBWorldBuilder.Road + 1, -84), new Vector3(340, 2.4f, 173), up, "", true); Way(home, "Yards across", new Vector3(0, TBRBWorldBuilder.Road + 1, 95), new Vector3(340, 2.4f, 150), up, "", true);
        Way(home, "Net", new Vector3(0, TBRBWorldBuilder.Road - 2.4f, 0), new Vector3(420, 1.6f, 420), up, "", true);
        var inside = b.root.gameObject.scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Inside"); if (!inside) return;
        Way(home, "Front door", new Vector3(3.45f, TBRBWorldBuilder.Road + 2.6f, 5.05f), new Vector3(1.5f, 3, 1), inside.transform, "Into Apple", true);
        Way(home, "Hut door", new Vector3(5.1f, 1, -4.45f), new Vector3(.5f, 2.2f, .9f), inside.transform, "Down to Apple", true);
    }

    // ABC Cinema: the real stairs to the circle are out in the lobby, which isn't built. The doors take you there instead: use one and you come out of the one above
    static void Circle(TBRBWorldBuilder.Built b)
    {
        var home = new GameObject("Ways").transform; home.SetParent(b.root, false);
        foreach (int q in new[] { -1, 1 })
        {
            string side = q < 0 ? " right" : " left"; System.Func<string, Vector3, Transform> spot = (n, p) => { var t = new GameObject(n).transform; t.SetParent(home, false); t.localPosition = p; t.localRotation = Quaternion.Euler(0, 180, 0); return t; };
            var up = spot("In the circle" + side, new Vector3(q * 12.2f, 3.25f, TBRBWorldBuilder.Near(25.2f))); var down = spot("In the stalls" + side, new Vector3(q * 12.2f, -.35f, TBRBWorldBuilder.Near(24.5f))); var size = new Vector3(.5f, 2.2f, 2);
            foreach (float z in new[] { 7.2f, 21.8f, 38.5f }) Way(home, "Door to the circle" + side, new Vector3(q * 13.3f, (z < 24 ? Mathf.Lerp(-1.25f, -.36f, (z - 3.5f) / 20.3f) : Mathf.Lerp(-.28f, .78f, (z - 25.2f) / 18)) + 1.1f, TBRBWorldBuilder.Near(z)), size, up, "Up to the circle", false);
            Way(home, "Door to the stalls" + side, new Vector3(q * 13.3f, 4.3f, TBRBWorldBuilder.Near(26.6f)), size, down, "Down to the stalls", false);
        }
    }

    [MenuItem("TBRB/Worlds/Update The Buttons (in this scene)")]
    static void MenuPanel() { TBRBWorldBuilder.log.Length = 0; Update(); Debug.Log(TBRBWorldBuilder.log); }

    /// Swaps just the switches of the open scene for the newest ones, where they are. Nothing else is touched
    public static bool Update()
    {
        Programs(); var old = Object.FindObjectOfType<TBRBShow>(true); if (!old) { TBRBWorldBuilder.Log("no switches in this scene"); return false; }
        var root = old.transform.parent; if (!root || !root.name.EndsWith(" set")) { TBRBWorldBuilder.Log("the switches aren't in their set any more"); return false; }
        UdonSharpEditorUtility.CopyUdonToProxy(old); string dir = TBRBWorldBuilder.Home + "/" + root.name.Substring(0, root.name.Length - 4); var at = new Pose(old.transform.localPosition, old.transform.localRotation); var looks = old.looks; var film = old.film; if (film && old.filmPicture) film.targetTexture = old.filmPicture;
        Object.DestroyImmediate(old.gameObject); int n = Panel(dir, TBRBWorldBuilder.Read(dir), root, at, looks, film); UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(root.gameObject.scene);
        TBRBWorldBuilder.Log(root.name + ": " + n + " switches"); return true;
    }

    // what stands on a stage for the band, by the names of the game's materials
    static readonly string[] Gear = { "ac_", "amp_", "vox", "VoxContinental", "gibson62", "guitar_stand", "music_stand", "mic_", "neumann", "chords", "roadcase", "road_case" };
    struct Kind { public string name, press; public int first, states, now; public System.Func<TBRBShow, GameObject[], int> faces; public System.Action<TBRBShow, TBRBButton> button; }

    // The panel: a row for everybody, a row just for you. Each button shows what it's set to. Buttons with nothing to do here are left out
    static int Panel(string dir, TBRBWorldBuilder.Manifest man, Transform root, Pose at, GameObject[] looks, Camera film)
    {
        var mat = Picture("TBRBPanel", "Panel");
        var desk = new GameObject("Switches").transform; desk.SetParent(root, false); desk.localPosition = at.position; desk.localRotation = at.rotation; desk.localScale = Vector3.one * (man.venue == "rooftop" || man.venue == "cavern" ? .62f : man.venue == "abc" ? .9f : man.layouts > 0 ? .88f : 1.2f);
        var show = desk.gameObject.AddUdonSharpComponent<TBRBShow>(); bool people = man.crowds != null && man.crowds.Length > 0, baked = man.filmed && man.looks != null && man.looks.Length > 0;
        show.looks = looks; show.film = film; show.filmPicture = film ? film.targetTexture : null; show.lookNames = new[] { "colour film", "black and white TV" }; show.inMaterials = baked; show.look = baked || man.venue == "abc" ? 0 : looks.Length;      // the cinema is known from one colour film, so it starts in its colours
        if (people) show.mood = Mathf.RoundToInt(man.crowds[0].mood); if (man.venue == "rooftop") show.claps = 15;
        var all = root.GetComponentsInChildren<MeshRenderer>(true).Where(r => r.sharedMaterial).ToArray();
        show.people = all.Where(r => r.sharedMaterial.shader.name == "TBRB/People").Select(r => r.gameObject).ToArray();
        show.props = all.Where(r => r.sharedMaterial.shader.name == "TBRB/Set" && r.transform.parent && !r.transform.parent.name.Contains("room") && !r.transform.parent.name.Contains("shop") && (Gear.Any(r.name.StartsWith) || r.transform.parent.name == "Gear")).Select(r => r.gameObject).ToArray();
        show.smoke = all.Where(r => r.sharedMaterial.shader.name == "TBRB/Beam" || r.sharedMaterial.IsKeywordEnabled("_PUFF")).Select(r => r.gameObject).ToArray();
        if (man.layouts > 0) show.props = new GameObject[0];             // there the whole room can be emptied
        bool dark = man.materials.Any(m => m.lights.Any(l => !l.dark.SequenceEqual(l.color)));      // Shea has only the one lighting
        var shared = new List<Kind>(); var mine = new List<Kind>();
        if (dark) shared.Add(new Kind { name = "Lights", press = "NextLights", first = 0, states = 2, now = show.lights, button = (s, b) => s.lightsButton = b, faces = (s, f) => { s.lightsFaces = f; return 0; } });
        if (people) shared.Add(new Kind { name = "Mood", press = "NextMood", first = show.claps > 0 ? 5 : 2, states = show.claps > 0 ? 2 : 3, now = show.mood, button = (s, b) => s.moodButton = b, faces = (s, f) => { s.moodFaces = f; return 0; } });
        if (show.props.Length > 0) shared.Add(new Kind { name = "Gear", press = "NextGear", first = 7, states = 2, button = (s, b) => s.gearButton = b, faces = (s, f) => { s.gearFaces = f; return 0; } });
        if (show.people.Length > 0) mine.Add(new Kind { name = "Crowd", press = "NextCrowd", first = 9, states = 2, button = (s, b) => s.crowdButton = b, faces = (s, f) => { s.crowdFaces = f; return 0; } });
        if (people) mine.Add(new Kind { name = "Close", press = "NextClose", first = 11, states = 2, button = (s, b) => s.closeButton = b, faces = (s, f) => { s.closeFaces = f; return 0; } });
        if (baked || looks.Length > 0) mine.Add(new Kind { name = "Look", press = "NextLook", first = !baked && looks.Length == 2 ? 15 : 13, states = !baked && looks.Length == 2 ? 3 : 2, now = show.look, button = (s, b) => s.lookButton = b, faces = (s, f) => { s.lookFaces = f; return 0; } });
        if (man.venue != "rooftop" && (show.smoke.Length > 0 || man.columns != null && man.columns.Length > 0)) mine.Add(new Kind { name = "Smoke", press = "NextSmoke", first = 18, states = 2, button = (s, b) => s.smokeButton = b, faces = (s, f) => { s.smokeFaces = f; return 0; } });
        if (man.layouts > 0) { int m2 = Room(dir, man, root, desk, show, mat); UdonSharpEditorUtility.CopyProxyToUdon(show); return m2; }
        float wide = Mathf.Max(shared.Count, mine.Count) * .42f;
        Quad(dir, desk, "Panel board", 22, new Vector3(0, 0, .012f), wide + .06f, .66f, 1, mat); int made = 0;
        foreach (var row in new[] { shared, mine })
        {
            float y = row == shared ? .165f : -.165f; if (row.Count == 0) continue; Quad(dir, desk, row == shared ? "Panel everyone" : "Panel you", row == shared ? 20 : 21, new Vector3(0, y + .118f, 0), .4f, .06f, .3f, mat);
            for (int i = 0; i < row.Count; i++)
            {
                var k = row[i]; var g = new GameObject("Button " + k.name); g.transform.SetParent(desk, false); g.transform.localPosition = new Vector3((i - (row.Count - 1) * .5f) * .42f, y - .02f, 0);
                var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true;
                var faces = Enumerable.Range(0, k.states).Select(n => Quad(dir, g.transform, "Panel " + (k.first + n), k.first + n, Vector3.zero, .4f, .2f, 1, mat)).ToArray(); for (int n = 0; n < faces.Length; n++) faces[n].SetActive(n == k.now);
                var b = g.AddUdonSharpComponent<TBRBButton>(); b.show = show; b.press = k.press; UdonSharpEditorUtility.CopyProxyToUdon(b); k.button(show, b); k.faces(show, faces); made++;
            }
        }
        UdonSharpEditorUtility.CopyProxyToUdon(show); return made;
    }
    public static Material Picture(string file, string name)
    {
        string pic = TBRBWorldBuilder.Home + "/" + file + ".png"; var ti = (TextureImporter)AssetImporter.GetAtPath(pic); ti.sRGBTexture = false; ti.mipmapEnabled = true; ti.anisoLevel = 8; ti.maxTextureSize = 2048; ti.wrapMode = TextureWrapMode.Clamp; ti.textureCompression = TextureImporterCompression.CompressedHQ; if (AssetDatabase.WriteImportSettingsIfDirty(pic)) ti.SaveAndReimport();
        var mat = TBRBWorldBuilder.Asset(TBRBWorldBuilder.Home + "/" + name + ".mat", "TBRB/Set"); mat.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(pic)); mat.SetFloat("_Lit", 0); mat.DisableKeyword("_LIT"); mat.SetFloat("_Cull", 0); return mat;
    }

    // Abbey Road's panel: the layouts and the lights. TBRBRoom does the moving
    static readonly int[] Favourites = { 5, 1, 2, 7, 11 };               // Yellow Submarine, 66-68, 69, at the back, nothing. The order of their pictures
    [System.Serializable] class Tone { public string name; public string[] lamps; public float[] colors, ambient, tone; }
    [System.Serializable] class Tones { public Tone[] looks; }
    static int Room(string dir, TBRBWorldBuilder.Manifest man, Transform root, Transform desk, TBRBShow show, Material panel)
    {
        var mat = Picture("TBRBPanelRoom", "Panel room"); var g = new GameObject("Layouts"); g.transform.SetParent(desk, false); var room = g.AddUdonSharpComponent<TBRBRoom>(); const int Start = TBRBWorldBuilder.First;
        room.set = root; room.count = man.layouts; room.layout = Start; room.favourites = Favourites; var move = new HashSet<string>(man.materials.Where(m => m.moves).Select(m => m.name));
        room.furniture = root.GetComponentsInChildren<MeshRenderer>(true).Where(r => move.Contains(r.name)).Select(r => r.gameObject).ToArray();
        // the boxes, in every layout
        var home = new GameObject("Furniture boxes (invisible)").transform; home.SetParent(root, false); var stands = TBRBWorldBuilder.Stands(dir, man); int pieces = man.moveWidth / 3; var at = new List<Vector3>(); var turn = new List<Quaternion>();
        System.Func<float[], Vector3> V = TBRBWorldBuilder.V;
        for (int k = 0; k < man.layouts; k++) foreach (var s in man.solids) { var m = stands[k * pieces + s.piece]; at.Add(m.MultiplyPoint3x4(V(s.pos))); turn.Add(m.rotation * Quaternion.LookRotation(Vector3.Cross(V(s.side), V(s.up)), V(s.up))); }
        room.solids = man.solids.Select((s, i) => { var b = new GameObject(s.name.Replace(".mesh", "")); b.transform.SetParent(home, false); b.AddComponent<BoxCollider>().size = V(s.size); int j = Start * man.solids.Length + i; b.transform.localPosition = at[j]; b.transform.localRotation = turn[j]; return b.transform; }).ToArray();
        room.solidAt = at.ToArray(); room.solidTurn = turn.ToArray(); room.lamps = man.moved.Length;
        room.lampAt = Enumerable.Range(0, man.layouts).SelectMany(k => man.moved.Select(l => new Vector3(l.pos[k * 3], l.pos[k * 3 + 1], l.pos[k * 3 + 2]))).ToArray(); room.lampColor = Enumerable.Range(0, man.layouts).SelectMany(k => man.moved.Select(l => new Vector4(l.color[k * 3], l.color[k * 3 + 1], l.color[k * 3 + 2], l.range[k]))).ToArray();

        int made = 0; const float Step = .42f; string toneFile = System.IO.Path.GetFullPath(dir + "/studio.json"); bool tones = System.IO.File.Exists(toneFile); room.toneLamp = room.toneAround = room.toneRows = new Vector4[0]; room.toneFaces = new GameObject[0];
        Quad(dir, desk, tones ? "Panel board 6" : "Panel board", 31, new Vector3(tones ? Step / 2 : 0, 0, .012f), (tones ? 6 : 5) * Step + .06f, .66f, 1, mat); Quad(dir, desk, "Panel room", 24, new Vector3(0, .283f, 0), .4f, .06f, .3f, mat);
        System.Func<string, float, float, UdonSharpBehaviour, string, TBRBButton> button = (name, x, y, to, press) =>
        {
            var b = new GameObject("Button " + name); b.transform.SetParent(desk, false); b.transform.localPosition = new Vector3(x, y, 0); var box = b.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true;
            var u = b.AddUdonSharpComponent<TBRBButton>(); u.show = to; u.press = press; UdonSharpEditorUtility.CopyProxyToUdon(u); UdonSharpEditorUtility.GetBackingUdonBehaviour(u).InteractionText = name; made++; return u;
        };
        System.Func<TBRBButton, int, Material, bool, GameObject> face = (b, cell, m, on) => { var q = Quad(dir, b.transform, (m == mat ? "Room " : "Panel ") + cell, cell, Vector3.zero, .4f, .2f, 1, m); q.SetActive(on); return q; };
        var prev = button("The layout before", -2 * Step, .145f, room, "Previous"); face(prev, 0, mat, true); var show_ = button("The next layout", -Step, .145f, room, "Next"); room.numberFaces = Enumerable.Range(0, man.layouts + 1).Select(i => face(show_, 2 + i, mat, i == Start)).ToArray();
        var next = button("The next layout", 0, .145f, room, "Next"); face(next, 1, mat, true); var light = button("Lights", Step, .145f, show, "NextLights"); show.lightsButton = light; show.lightsFaces = Enumerable.Range(0, 2).Select(i => face(light, i, panel, i == show.lights)).ToArray();
        var names = new[] { "Yellow Submarine", "66 to 68", "69", "At the back", "Empty the room" }; var picks = names.Select((n, i) => button(n, (i - 2) * Step, -.165f, room, "Pick" + i)).ToArray();
        room.pickFaces = picks.Select((b, i) => face(b, 14 + i * 2, mat, Favourites[i] != Start)).ToArray(); room.pickedFaces = picks.Select((b, i) => face(b, 15 + i * 2, mat, Favourites[i] == Start)).ToArray(); room.nextButton = next; room.previousButton = prev;
        var a = root.Find("Back room/Mixer REDD"); var c = root.Find("Back room/Mixer TG"); room.mixers = a && c ? new[] { a.gameObject, c.gameObject } : new GameObject[0];
        room.desk = Start == room.late ? 1 : 0; var swap = button("Swap the mixer", 2 * Step, .145f, room, "SwapDesk"); var more = Picture("TBRBPanelMore", "Panel more"); room.deskFaces = Enumerable.Range(0, 2).Select(i => { var q = Quad(dir, swap.transform, "More " + (24 + i), 24 + i, Vector3.zero, .4f, .2f, 1, more); q.SetActive(i == room.desk); return q; }).ToArray();
        if (tones)
        {
            // the room's looks, on one button beside the others. Their faces are in what was free on its picture
            var list = JsonUtility.FromJson<Tones>(System.IO.File.ReadAllText(toneFile)).looks; var paint = Picture("TBRBPanelPlaces2", "Panel places 2"); var tb = button("The studio's colors", 3 * Step, .145f, room, "NextTone"); Quad(dir, button("The studio's own colors", 3 * Step, -.165f, room, "NoTone").transform, "Places 59", 59, Vector3.zero, .4f, .2f, 1, paint); float[] one = { 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0 };
            room.toneFaces = list.Select((l, i) => { var q = Quad(dir, tb.transform, "Room " + (25 + i), 25 + i, Vector3.zero, .4f, .2f, 1, mat); q.SetActive(i == 0); return q; }).ToArray();
            room.toneLamp = list.SelectMany(l => man.moved.Select(m => { int k = System.Array.IndexOf(l.lamps, m.name); return k < 0 ? Vector4.zero : new Vector4(l.colors[k * 3], l.colors[k * 3 + 1], l.colors[k * 3 + 2], 1); })).ToArray();
            room.toneAround = list.Select(l => l.ambient.Length == 3 ? new Vector4(l.ambient[0], l.ambient[1], l.ambient[2], 1) : Vector4.zero).ToArray();
            room.toneRows = list.SelectMany(l => Enumerable.Range(0, 12).Select(i => { var t = l.tone.Length == 36 ? l.tone : null; int k = i * 3; return t == null ? new Vector4(one[i % 4 * 3], one[i % 4 * 3 + 1], one[i % 4 * 3 + 2], 0) : new Vector4(t[k], t[k + 1], t[k + 2], i == 0 ? 1 : 0); })).ToArray();
            TBRBWorldBuilder.Log(list.Length + " looks for the studio");
        }
        UdonSharpEditorUtility.CopyProxyToUdon(room); return made;
    }
    // one cell of the picture. share = how much of its height, from the middle
    public static GameObject Quad(string dir, Transform home, string name, int cell, Vector3 at, float w, float h, float share, Material mat)
    {
        cell %= 32; float x = cell % 4 * .25f, y = 1 - (cell / 4 + 1) * .125f, e = .001f, cut = .125f * (1 - share) / 2; w /= 2; h /= 2;
        var g = TBRBWorldBuilder.Put(dir, home, name, new List<Vector3> { new Vector3(-w, -h, 0), new Vector3(w, -h, 0), new Vector3(-w, h, 0), new Vector3(w, h, 0) }, new List<Vector2> { new Vector2(x + e, y + cut + e), new Vector2(x + .25f - e, y + cut + e), new Vector2(x + e, y + .125f - cut - e), new Vector2(x + .25f - e, y + .125f - cut - e) },
            new List<int> { 0, 2, 1, 1, 2, 3 }, null, Enumerable.Repeat(new Color32(255, 255, 255, 255), 4).ToArray(), mat); g.transform.localPosition = at; return g;
    }

    static void Add(TBRBWorldBuilder.Built b)
    {
        // players take their view distance from this camera. VRChat's thumbnail tool leaves it drawing into the thumbnail
        if (b.main.targetTexture && b.main.targetTexture.name == "ThumbnailCapture") b.main.targetTexture = null;
        if (b.world != null)
        {
            var d = b.world.GetComponentsInChildren<Component>(true).FirstOrDefault(c => c && c.GetType().Name == "VRCSceneDescriptor"); var so = d ? new SerializedObject(d) : null; var r = so == null ? null : so.FindProperty("ReferenceCamera");
            if (r != null) { r.objectReferenceValue = b.main.gameObject; for (var n = so.FindProperty("NetworkIDs"); n != null; n = null) for (int i = n.arraySize - 1; i >= 0; i--) { var o = n.GetArrayElementAtIndex(i).FindPropertyRelative("gameObject"); if (o != null && !o.objectReferenceValue) n.DeleteArrayElementAtIndex(i); }
                so.ApplyModifiedPropertiesWithoutUndo(); } else TBRBWorldBuilder.Log("PROBLEM: no ReferenceCamera on the VRCWorld, so players get VRChat's own camera settings");
        }

        // ---- the switches
        if (!Programs()) TBRBWorldBuilder.Log("first time here: Unity is still compiling the switches. If some are missing, build once more");
        var v_ = TBRBWorldBuilder.For(b.man.venue); var at = b.switches ?? new Pose(v_.switches, Quaternion.Euler(0, v_.face, 0));
        int made = Panel(b.dir, b.man, b.root, at, b.looks, b.film);
        if (b.man.venue == "rooftop") Ways(b); if (b.man.venue == "abc") Circle(b);
        if (System.IO.File.Exists(System.IO.Path.GetFullPath(b.dir + "/green/green.json"))) TBRBGreenBuilder.Add(b.dir + "/green", b.root, new[] { new Pose(new Vector3(-21.9f, 5.05f, -7.27f), Quaternion.Euler(0, 180, 0)), new Pose(TBRBExtras.Box + new Vector3(-1.1f, 1.5f, -TBRBExtras.Half + .03f), Quaternion.Euler(0, 180, 0)) }, Picture, Quad);      // beside the panel for the room, and in the empty box
        if (b.man.venue == "abbeyroad01") TBRBExtras.Add(b, Picture, Quad);
        TBRBFit.Crowd(b.root.gameObject); TBRBFit.Walk(b.man.venue, b.root);
        TBRBWorldBuilder.Log(made + " switches, " + b.looks.Length + " film looks" + (UdonSharpProgramAsset.AnyUdonSharpScriptHasError() ? "; PROBLEM: UdonSharp has a compile error" : ""));
    }
}
#endif
