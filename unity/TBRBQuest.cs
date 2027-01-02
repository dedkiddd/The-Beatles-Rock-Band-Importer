// The Quest half of an avatar. Takes a finished PC Beatle from the Beatle Maker and makes a second one next to it that Quest
// allows: VRChat's Toon Standard on everything, one atlas for the clothes and one for the instruments (colour, normals, shine),
// see-through parts cut out as real mesh, and fur made of little tufts. Same menus and parameters, so upload it under the same
// blueprint ID with the platform on Android.
//
//   Like the game: light ramps and matcaps made with the game's own numbers (its light wrap, shine power, reflections)
//   Bright:        no shading from the world's lights, the folds are painted into the texture instead
#if UNITY_EDITOR && VRC_SDK_VRCSDK3
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Dynamics.PhysBone.Components;

// the PC one and the Quest one are one avatar on VRChat, so they need the same blueprint ID
[InitializeOnLoad]
static class TBRBQuestIds
{
    static TBRBQuestIds() { Selection.selectionChanged += Same; EditorApplication.focusChanged += on => { if (on) Same(); }; }
    static void Same()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return;
        for (int i = 0; i < UnityEngine.SceneManagement.SceneManager.sceneCount; i++)
        {
            var sc = UnityEngine.SceneManagement.SceneManager.GetSceneAt(i); if (!sc.isLoaded) continue;
            var all = sc.GetRootGameObjects().Select(g => g.GetComponent<VRC.Core.PipelineManager>()).Where(p => p).ToArray();
            foreach (var q in all.Where(p => string.IsNullOrEmpty(p.blueprintId)))
            {
                int cut = q.name.LastIndexOf(" Quest"); if (cut < 0) continue; string name = q.name.Substring(0, cut); var pc = all.FirstOrDefault(p => p.name == name && !string.IsNullOrEmpty(p.blueprintId)); if (!pc) continue;
                Undo.RecordObject(q, "Same blueprint ID"); q.blueprintId = pc.blueprintId; PrefabUtility.RecordPrefabInstancePropertyModifications(q); UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(sc); Debug.Log("[TBRB] " + q.name + " has " + name + "'s blueprint ID now");
            }
        }
    }

    [MenuItem("TBRB/Quest Version of the Selected Beatle/Like the Game")] static void Game() { TBRBAvatarBuilder.Quest(Selection.activeGameObject, false); }
    [MenuItem("TBRB/Quest Version of the Selected Beatle/Bright")] static void Bright() { TBRBAvatarBuilder.Quest(Selection.activeGameObject, true); }
    [MenuItem("TBRB/Quest Version of the Selected Beatle/Like the Game", true)] [MenuItem("TBRB/Quest Version of the Selected Beatle/Bright", true)]
    static bool Can() { var g = Selection.activeGameObject; return g && g.GetComponent<VRCAvatarDescriptor>() && g.scene.IsValid() && !g.name.Contains(" Quest"); }
}

public static partial class TBRBAvatarBuilder
{
    const int Gap = 6;

    // one of his materials, and where it went
    class Stuff
    {
        public Material m; public int kind; public bool fur, glass, cut, strings, own, two; public Rect uv; public bool any; public int page; public RectInt at; public float weight = 1;
        public float[] alpha; public int aw, ah; public float spec, power = 9, mask = 1; public int sharp; public string tone = ""; public Color hue = Color.white; public bool rim, dark, plume; public float gain = 1;
    }
    enum K { Cloth, Skin, Hair, Eye, Shiny }

    // light: how far he may be off the PC one, 0 nowhere (every triangle), 1 a little, 2 more
    public static GameObject Quest(GameObject pc, bool bright, int light = 1)
    {
        log.Length = 0; Cutter.light = light;
        string file = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(pc); if (string.IsNullOrEmpty(file)) file = AssetDatabase.GetAssetPath(pc);
        if (string.IsNullOrEmpty(file)) throw new Exception("make the PC one first");
        string name = pc.name + (bright ? " Quest Bright" : " Quest"), home = Path.GetDirectoryName(file).Replace('\\', '/'), dir = home + "/" + (bright ? "Quest Bright" : "Quest");
        AssetDatabase.DeleteAsset(dir); AssetDatabase.CreateFolder(home, Path.GetFileName(dir));
        var go = UnityEngine.Object.Instantiate(pc); go.name = name; go.transform.position = pc.transform.position + new Vector3(-10, 0, 0);
        if (PrefabUtility.IsPartOfPrefabInstance(go)) PrefabUtility.UnpackPrefabInstance(go, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
        try
        {
            EditorUtility.DisplayProgressBar("Making " + name, "Textures", .2f);
            foreach (var b in go.GetComponentsInChildren<TBRBBeatle>(true)) UnityEngine.Object.DestroyImmediate(b);
            foreach (var l in go.GetComponentsInChildren<Light>(true)) UnityEngine.Object.DestroyImmediate(l);             // Quest allows none
            foreach (var l in go.GetComponentsInChildren<AudioSource>(true)) UnityEngine.Object.DestroyImmediate(l);
            QuestLook(go, dir, bright);
            Limits(go);
            PrefabUtility.SaveAsPrefabAssetAndConnect(go, home + "/" + name + ".prefab", InteractionMode.AutomatedAction);
            AssetDatabase.SaveAssets();
            QuestMB = Heavy(go);
            // over the limit: pack his pictures tighter, what he plays first
            foreach (var n in new[] { "Instruments", "Clothes" }) { if (QuestMB < 9.5f) break; bool any = false; foreach (var x in new[] { " Colour.png", " Normal.png", " Shine.png" }) any |= Tighter(dir + "/" + n + x); if (any) { float was = QuestMB; QuestMB = Heavy(go); Log("  " + was.ToString("0.0") + " MB was too much, so the " + n.ToLower() + "' pictures are packed tighter"); } }
            Log("About " + QuestMB.ToString("0.0") + " MB to upload, Quest allows 10");
        }
        catch { UnityEngine.Object.DestroyImmediate(go); throw; }
        finally { EditorUtility.ClearProgressBar(); }
        Undo.RegisterCreatedObjectUndo(go, "Make " + name); if (go.scene.IsValid()) UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(go.scene);
        Debug.Log("[TBRB] " + name + "\n" + log);
        return go;
    }

    // A Quest version that's there already, brought up to date with its PC one. A new one is made on the side and only its meshes and pictures
    // move over, so the prefab stays itself: the eyes, colliders, extras and VRChat ID somebody gave it in a scene all still fit
    public static string QuestAgain(string pc, bool bright, int light = 1)
    {
        string home = Path.GetDirectoryName(pc).Replace('\\', '/'), name = Path.GetFileNameWithoutExtension(pc) + (bright ? " Quest Bright" : " Quest"), mine = home + "/" + name + ".prefab", kind = bright ? "Quest Bright" : "Quest", side = home + "/_new";
        if (!AssetDatabase.LoadAssetAtPath<GameObject>(mine)) return "";
        AssetDatabase.DeleteAsset(side); AssetDatabase.CreateFolder(home, "_new"); GameObject fresh = null, old = null;
        try
        {
            if (!AssetDatabase.CopyAsset(pc, side + "/" + Path.GetFileName(pc))) throw new Exception("couldn't copy " + pc);
            fresh = Quest(AssetDatabase.LoadAssetAtPath<GameObject>(side + "/" + Path.GetFileName(pc)), bright, light); old = PrefabUtility.LoadPrefabContents(mine);
            Func<Transform, GameObject, string> path = (t, g) => AnimationUtility.CalculateTransformPath(t, g.transform);
            var has = old.GetComponentsInChildren<Renderer>(true).GroupBy(r => path(r.transform, old)).ToDictionary(g => g.Key, g => g.First()); var bones = old.GetComponentsInChildren<Transform>(true).GroupBy(t => path(t, old)).ToDictionary(g => g.Key, g => g.First());
            var now = fresh.GetComponentsInChildren<Renderer>(true).Where(r => MeshOf(r)).ToArray(); var lost = now.Where(r => !has.ContainsKey(path(r.transform, fresh))).Select(r => r.name).ToArray();
            if (lost.Length > 0) throw new Exception("these aren't on the old one: " + string.Join(", ", lost));
            int a = 0, b = 0; Func<Renderer, int> tris = r => { var m = MeshOf(r); int n = 0; if (m) for (int i = 0; i < m.subMeshCount; i++) n += (int)m.GetIndexCount(i) / 3; return n; };
            foreach (var r in now)
            {
                var to = has[path(r.transform, fresh)]; a += tris(to); b += tris(r); var sk = r as SkinnedMeshRenderer; var mk = to as SkinnedMeshRenderer;
                if (sk && mk)
                {
                    var bs = sk.bones.Select(x => { Transform t; return x && bones.TryGetValue(path(x, fresh), out t) ? t : null; }).ToArray(); if (sk.bones.Zip(bs, (x, y) => x && !y).Any(x => x)) throw new Exception(r.name + " hangs on a bone the old one doesn't have");
                    var w = new Dictionary<string, float>(); if (mk.sharedMesh) for (int i = 0; i < mk.sharedMesh.blendShapeCount; i++) w[mk.sharedMesh.GetBlendShapeName(i)] = mk.GetBlendShapeWeight(i);
                    mk.sharedMesh = sk.sharedMesh; mk.bones = bs; mk.localBounds = sk.localBounds;
                    for (int i = 0; i < sk.sharedMesh.blendShapeCount; i++) { float v; mk.SetBlendShapeWeight(i, w.TryGetValue(sk.sharedMesh.GetBlendShapeName(i), out v) ? v : sk.GetBlendShapeWeight(i)); }
                }
                else { var f = r.GetComponent<MeshFilter>(); var g = to.GetComponent<MeshFilter>(); if (f && g) g.sharedMesh = f.sharedMesh; }
                to.sharedMaterials = r.sharedMaterials;
            }
            PrefabUtility.SaveAsPrefabAsset(old, mine);
            UnityEngine.Object.DestroyImmediate(fresh); fresh = null;
            AssetDatabase.DeleteAsset(home + "/" + kind); string moved = AssetDatabase.MoveAsset(side + "/" + kind, home + "/" + kind); if (moved != "") throw new Exception(moved);
            AssetDatabase.SaveAssets();
            return name + ": " + now.Length + " meshes, " + a + " triangles before, " + b + " now, about " + QuestMB.ToString("0.0") + " MB";
        }
        finally { if (fresh) UnityEngine.Object.DestroyImmediate(fresh); if (old) PrefabUtility.UnloadPrefabContents(old); AssetDatabase.DeleteAsset(side); }
    }

    // What he'll weigh. Only VRChat's own build knows for sure, but that takes minutes: this is what its parts came to when they were built
    public static float QuestMB;
    static bool Tighter(string path)
    {
        var i = AssetImporter.GetAtPath(path) as TextureImporter; if (!i) return false; var s = i.GetPlatformTextureSettings("Android"); if (s.format != TextureImporterFormat.ASTC_6x6) return false;
        s.format = TextureImporterFormat.ASTC_8x8; i.SetPlatformTextureSettings(s); i.SaveAndReimport(); return true;
    }
    static float PerPixel(Texture t) { var i = AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(t)) as TextureImporter; var s = i ? i.GetPlatformTextureSettings("Android") : null; return s == null || !s.overridden ? .5f : s.format == TextureImporterFormat.ASTC_8x8 ? .25f : s.format == TextureImporterFormat.RGB24 ? 3 : .445f; }
    static float Heavy(GameObject go)
    {
        float meshes = 0, pictures = 0, moves = 0;
        foreach (var m in go.GetComponentsInChildren<Renderer>(true).Select(MeshOf).Where(x => x).Distinct())
        {
            float tri = 0; for (int i = 0; i < m.subMeshCount; i++) tri += m.GetIndexCount(i) / 3; bool big = m.vertexCount > 65535;
            meshes += m.vertexCount * (big ? 90 : 25) + tri * (big ? 12 : 6); if (m.blendShapeCount > 0) meshes += m.vertexCount * m.blendShapeCount * 2f;
        }
        var seen = new HashSet<Texture>(); foreach (var m in go.GetComponentsInChildren<Renderer>(true).SelectMany(x => x.sharedMaterials).Where(x => x).Distinct()) foreach (var n in m.GetTexturePropertyNames()) { var t = m.GetTexture(n); if (t && seen.Add(t)) pictures += t.width * t.height * PerPixel(t) * (t.mipmapCount > 1 ? 1.333f : 1); }
        var d = go.GetComponent<VRCAvatarDescriptor>(); foreach (var c in d.baseAnimationLayers.Concat(d.specialAnimationLayers).Select(x => x.animatorController).Where(x => x).Distinct().SelectMany(x => x.animationClips).Distinct()) moves += UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(c);
        Log("  raw: meshes " + (meshes / 1e6f).ToString("0.0") + ", pictures " + (pictures / 1e6f).ToString("0.0") + ", animations " + (moves / 1e6f).ToString("0.0") + " MB");
        return (meshes * .5f + pictures * .7f + moves * .021f + 7e5f) / 1048576f;
    }

    // ---------------------------------------------------------------- reading what's there
    static Mesh MeshOf(Renderer r) { var s = r as SkinnedMeshRenderer; if (s) return s.sharedMesh; var f = r.GetComponent<MeshFilter>(); return f ? f.sharedMesh : null; }

    static void QuestLook(GameObject go, string dir, bool bright)
    {
        var bake = Shader.Find("Hidden/TBRB/Bake"); if (!bake) throw new Exception("TBRBBake.shader isn't in the project");
        var toon = Shader.Find("VRChat/Mobile/Toon Standard"); if (!toon) throw new Exception("this VRChat SDK has no Toon Standard shader. Update it in the Creator Companion");
        var all = go.GetComponentsInChildren<Renderer>(true).Where(r => MeshOf(r) && r.sharedMaterials.Any(m => m && m.shader.name == "TBRB/Character")).ToArray();
        var looks = new Dictionary<string, Stuff>(); Func<Renderer, Material, string> key = (r, m) => Page(go.transform, r) + "/" + m.GetInstanceID();
        foreach (var r in all)
        {
            var me = MeshOf(r); var uv = me.uv; var ms = r.sharedMaterials;
            for (int s = 0; s < me.subMeshCount && s < ms.Length; s++)
            {
                var m = ms[s]; if (!m || m.shader.name != "TBRB/Character") continue; Stuff k;
                if (!looks.TryGetValue(key(r, m), out k)) looks[key(r, m)] = k = Read(m, Page(go.transform, r));
                var t = me.GetTriangles(s);
                for (int i = 0; i < t.Length && uv.Length > 0; i += 3)
                {
                    var o = Tile(uv[t[i]], uv[t[i + 1]], uv[t[i + 2]]);
                    for (int j = 0; j < 3; j++) { var p = uv[t[i + j]] - o; if (!k.any) { k.uv = new Rect(p, Vector2.zero); k.any = true; } else k.uv = Rect.MinMaxRect(Mathf.Min(k.uv.xMin, p.x), Mathf.Min(k.uv.yMin, p.y), Mathf.Max(k.uv.xMax, p.x), Mathf.Max(k.uv.yMax, p.y)); }
                }
            }
        }
        foreach (var k in looks.Values) Shine(k); var twins = new List<string>();
        Cutter.coats = all.Sum(r => r.sharedMaterials.Count(m => m && m.shader.name == "TBRB/Character" && m.GetFloat("_Fur") > .5f));      // they share what fur he can have
        foreach (var k in looks.Values) { if (k.uv.width > 2.2f || k.uv.height > 2.2f) k.own = true; if (k.glass || k.own) k.page = -1; }
        var shine = new Dictionary<string, Material>(); var pages = looks.Values.Where(k => k.page >= 0).GroupBy(k => k.page).ToDictionary(g => g.Key, g => Atlas(g.ToList(), dir, g.Key == 0 ? "Clothes" : "Instruments", bright, bake));
        AssetDatabase.StartAssetEditing(); AssetDatabase.StopAssetEditing(); AssetDatabase.Refresh();
        foreach (var g in pages.Keys.ToArray()) Import(pages[g]);

        hairs = new HashSet<Material>(looks.Values.Where(k => k.kind == (int)K.Hair).Select(k => k.m));
        if (!bright) for (int page = 0; page < 2; page++) HairShine(all.Where(r => Page(go.transform, r) == page).ToArray(), dir, page);
        // meshes, with whatever they need cut
        var store = new Mesh { name = "Meshes" }; string mp = dir + "/Meshes.asset"; AssetDatabase.CreateAsset(store, mp);
        var done = new Dictionary<string, KeyValuePair<Mesh, Material[]>>(); int before = 0, after = 0, tufts = 0; var shared = new List<Shared>();
        Func<Stuff, Out, Material> paint = (k, o) => QuestMaterial(new Out { look = k, glass = o.glass, fur = o.fur }, dir, bright, toon, bake, pages, shine);
        foreach (var r in all)
        {
            var me = MeshOf(r); var ms = r.sharedMaterials; string id = me.GetInstanceID() + ":" + Page(go.transform, r) + ":" + string.Join(",", ms.Select(m => m ? m.GetInstanceID() : 0)); KeyValuePair<Mesh, Material[]> d;
            if (!done.TryGetValue(id, out d))
            {
                EditorUtility.DisplayProgressBar("Making " + go.name, r.name, .4f + .5f * done.Count / all.Length);
                var mine = Enumerable.Range(0, me.subMeshCount).Select(s => { Stuff k; return s < ms.Length && ms[s] && looks.TryGetValue(key(r, ms[s]), out k) ? k : null; }).ToArray();
                // the same guitar or drum kit in another finish: one mesh, and materials that look somewhere else on the atlas
                var twin = shared.FirstOrDefault(x => x.Fits(me, mine));
                if (twin != null)
                {
                    done[id] = d = new KeyValuePair<Mesh, Material[]>(twin.made, twin.parts.Select(o => o.keep ? o.keep : Elsewhere(paint(mine[Array.IndexOf(twin.looks, o.look)], o), o.look, mine[Array.IndexOf(twin.looks, o.look)], pages, dir, shine)).ToArray());
                    twins.Add(r.name);
                }
                else
                {
                    bool again = mine.All(k => k != null) && all.Any(x => x != r && !x.sharedMaterials.SequenceEqual(ms) && MeshOf(x).vertexCount == me.vertexCount && Twin(me, MeshOf(x)));
                    var c = new Cutter(me, r, mine.Select(k => k == null || k.cut || k.fur || k.glass || k.strings).ToArray());
                    for (int s = 0; s < me.subMeshCount && s < ms.Length; s++) { var k = mine[s]; if (k != null) c.Add(k, s, k.page < 0 ? null : pages[k.page]); else if (ms[s]) c.Keep(s, ms[s]); }
                    int tri = 0; for (int s = 0; s < me.subMeshCount; s++) tri += (int)me.GetIndexCount(s) / 3; before += tri; tufts += c.tufts; if (c.turned > 0) Log(r.name + ": " + c.turned + " of " + me.vertexCount + " normals pointed inwards");
                    var mats = new List<Material>(); var parts = new List<Out>(); var made = c.Build(o => o.keep ? o.keep : paint(o.look, o), mats, parts, again, !bright);
                    if (made) { made.name = me.name; MeshUtility.SetMeshCompression(made, ModelImporterMeshCompression.Low); AssetDatabase.AddObjectToAsset(made, mp); for (int s = 0; s < made.subMeshCount; s++) after += (int)made.GetIndexCount(s) / 3; }
                    if (made && again) shared.Add(new Shared { me = me, made = made, looks = mine, parts = parts });
                    done[id] = d = new KeyValuePair<Mesh, Material[]>(made, mats.ToArray());
                }
            }
            var sk = r as SkinnedMeshRenderer;
            if (!d.Key) { UnityEngine.Object.DestroyImmediate(r); continue; }
            if (sk) { var w = Enumerable.Range(0, me.blendShapeCount).Select(i => sk.GetBlendShapeWeight(i)).ToArray(); sk.sharedMesh = d.Key; for (int i = 0; i < w.Length; i++) sk.SetBlendShapeWeight(i, w[i]); }
            else r.GetComponent<MeshFilter>().sharedMesh = d.Key;
            r.sharedMaterials = d.Value;
        }
        AssetDatabase.SaveAssets();
        Log(before + " triangles on PC, " + after + " on Quest" + (tufts > 0 ? ", " + tufts + " of them fur" : "") + (twins.Count > 0 ? ". Share a mesh with another finish: " + string.Join(", ", twins) : ""));
        Log(shine.Count + " materials, " + pages.Count + " atlas" + (pages.Count == 1 ? "" : "es") + (looks.Values.Any(k => k.own) ? ", too tiled for an atlas: " + string.Join(", ", looks.Values.Where(k => k.own).Select(k => k.m.name)) : ""));
    }

    class Shared
    {
        public Mesh me, made; public Stuff[] looks; public List<Out> parts;
        public bool Fits(Mesh m, Stuff[] mine)
        {
            if (m.vertexCount != me.vertexCount || mine.Length != looks.Length) return false;
            for (int i = 0; i < mine.Length; i++)
            {
                Stuff a = looks[i], b = mine[i]; if (a == null || b == null) return false; if (Array.IndexOf(looks, a) != i && mine[Array.IndexOf(looks, a)] != b) return false; if (a == b) continue;
                if (a.page != b.page || a.cut || b.cut || a.fur || b.fur || a.glass || b.glass || a.strings != b.strings || a.uv.width < 1e-4f || a.uv.height < 1e-4f || b.uv.width < 1e-4f || b.uv.height < 1e-4f) return false;
            }
            return Twin(me, m);
        }
    }
    // a material of b, for a mesh that was laid out for a
    static Material Elsewhere(Material m, Stuff a, Stuff b, Dictionary<int, Sheet> pages, string dir, Dictionary<string, Material> made)
    {
        if (a == b || b.page < 0) return m; var s = pages[b.page]; var size = new Vector2(s.w, s.h);
        Vector2 by = new Vector2(b.at.width / b.uv.width / (a.at.width / a.uv.width), b.at.height / b.uv.height / (a.at.height / a.uv.height)), from = new Vector2(a.at.x - a.uv.x * a.at.width / a.uv.width, a.at.y - a.uv.y * a.at.height / a.uv.height), to = new Vector2(b.at.x - b.uv.x * b.at.width / b.uv.width, b.at.y - b.uv.y * b.at.height / b.uv.height);
        var off = new Vector2((to.x - from.x * by.x) / size.x, (to.y - from.y * by.y) / size.y); string id = m.name + " for " + b.m.name + " " + a.m.name; Material x; if (made.TryGetValue(id, out x)) return x;
        x = new Material(m) { name = m.name + " " + b.m.name }; foreach (var n in new[] { "_MainTex", "_BumpMap", "_MatcapMask" }) if (x.HasProperty(n)) { x.SetTextureScale(n, by); x.SetTextureOffset(n, off); }
        AssetDatabase.CreateAsset(x, AssetDatabase.GenerateUniqueAssetPath(dir + "/" + string.Concat(x.name.Select(ch => Path.GetInvalidFileNameChars().Contains(ch) ? '-' : ch)) + ".mat")); made[id] = x; return x;
    }

    static int Page(Transform root, Renderer r)      // 0: him and his clothes, 1: what he plays and stands next to
    {
        for (var t = r.transform; t && t != root; t = t.parent) if (t.name == "Guitars" || t.name == "Drums" || t.name == "Props" || t.name.StartsWith("Stick ") || t.name == "GuitarPick") return 1;
        return 0;
    }
    static Vector2 Tile(Vector2 a, Vector2 b, Vector2 c) { var m = (a + b + c) / 3; return new Vector2(Mathf.Floor(m.x), Mathf.Floor(m.y)); }

    static Stuff Read(Material m, int page)
    {
        var k = new Stuff { m = m, page = page, fur = m.GetFloat("_Fur") > .5f, two = m.GetFloat("_Cull") < .5f }; float v = m.GetFloat("_Variation");
        k.kind = (int)(m.GetFloat("_EyeReflect") > .001f && m.GetTexture("_EyeTex") ? K.Eye : m.GetFloat("_CubeAmount") > .001f && m.GetTexture("_Cube") ? K.Shiny : v > 1.5f ? K.Hair : v > .5f ? K.Skin : K.Cloth);
        var tex = m.GetTexture("_MainTex"); bool see = m.GetFloat("_DstBlend") > .5f;
        k.glass = !tex && see && m.GetColor("_Color").a < .95f;                      // spectacle lenses are a plain colour
        k.strings = m.name.ToLower().Contains("string"); k.cut = tex && !k.fur && (see || m.GetFloat("_AlphaCut") > .5f);
        k.weight = k.kind == (int)K.Skin ? 1.5f : k.kind == (int)K.Eye ? 1.3f : 1;
        if (k.cut || k.fur)
        {
            k.aw = Mathf.Min(1024, tex.width); k.ah = Mathf.Min(1024, tex.height); var c = Draw(m, 5, k.aw, k.ah, false); k.alpha = c.Select(x => x.r / 255f).ToArray();
            if (!k.fur && k.alpha.Min() > .6f) k.cut = false;
        }
        return k;
    }

    // how strong and how sharp his shine is here, averaged over what's used of the texture
    static readonly float[] Sharp = { .8f, 3, 9, 22, 55 };
    const float MirrorLight = .36f;                      // the game holds its reflections back to this when the light round him is low
    static void Shine(Stuff k)
    {
        if (k.glass || k.fur || k.kind == (int)K.Eye) return;
        var c = Draw(k.m, 6, 48, 48, false, null, k.uv); Func<Color32, float> most = x => Mathf.Max(x.r, x.g, x.b) / 255f; float s = c.Sum(most); k.spec = s / c.Length; float p = s < .01f ? .3f : c.Sum(x => most(x) * x.a / 255f) / s; k.power = Mathf.Max(.5f, p * k.m.GetFloat("_SpecPower"));
        // nails and George's feather use the game's hair shader too, but they have no strands and a shine of their own
        if (k.kind == (int)K.Hair && k.power < 60) { k.kind = (int)K.Cloth; k.plume = true; }
        // a shine this broad catches every light round him at once, and together they come close to white: amp stands
        if ((k.kind == (int)K.Cloth || k.kind == (int)K.Shiny) && !k.plume && k.power < 2 && k.spec > .3f) k.gain = 1.9f;
        var d = Draw(k.m, 2, 48, 48, false, m => { m.SetFloat("_Mirror", Mirror(k)); m.SetFloat("_Gain", k.gain); if (k.plume) m.SetFloat("_Variation", 0); m.SetFloat("_Hue", 1); }, k.uv).Select(x => ((Color)x).linear).ToArray(); var h = new Color(d.Average(x => x.r), d.Average(x => x.g), d.Average(x => x.b)); float mean = Mathf.Max((h.r + h.g + h.b) / 3, .0001f), top = Mathf.Max(h.r, h.g, h.b, .0001f), H, S, V;
        k.sharp = k.spec < .02f ? 2 : Enumerable.Range(0, Sharp.Length).OrderBy(i => Mathf.Abs(Mathf.Log(Sharp[i] / k.power))).First();
        // coloured shine (Paul's Pepper coat shines cyan) and a rim that's always there get a material of their own
        Color.RGBToHSV(h, out H, out S, out V); if (k.kind == (int)K.Hair) k.hue = h / top; else if (k.spec > .04f && S > .15f) { k.hue = h / mean; k.tone += " h" + Mathf.RoundToInt(H * 8) % 8 + (S > .5f ? "b" : "a"); }
        var b = Draw(k.m, 0, 48, 48, true, null, k.uv); k.dark = k.kind == (int)K.Cloth && !k.plume && k.gain < 1.1f && b.Average(x => Mathf.Max(x.r, x.g, x.b) / 255f) < .3f;
        k.rim = k.m.GetFloat("_RimAlways") > .5f && k.kind != (int)K.Hair; if (k.rim) { var m = k.m.GetColor("_RimRGB").gamma; k.tone += " r" + Mathf.RoundToInt(m.r * 5) + Mathf.RoundToInt(m.g * 5) + Mathf.RoundToInt(m.b * 5); }
        k.mask = Draw(k.m, 2, 48, 48, false, m => { m.SetFloat("_Mirror", Mirror(k)); m.SetFloat("_Gain", k.gain); if (k.plume) m.SetFloat("_Variation", 0); }, k.uv).Average(x => x.r / 255f);
    }
    static float Mirror(Stuff k) { return k.kind == (int)K.Shiny ? MirrorLight * k.m.GetFloat("_CubeAmount") : 0; }

    // a material through one pass of the bake shader
    static Color32[] Draw(Material src, int pass, int w, int h, bool srgb, Action<Material> set = null, Rect? uv = null)
    {
        var m = new Material(Shader.Find("Hidden/TBRB/Bake")); if (src) m.CopyPropertiesFromMaterial(src); if (set != null) set(m);
        var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, srgb ? RenderTextureReadWrite.sRGB : RenderTextureReadWrite.Linear); var old = RenderTexture.active;
        Graphics.SetRenderTarget(rt); Quad(m, pass, new Rect(0, 0, 1, 1), uv ?? new Rect(0, 0, 1, 1));
        var t = new Texture2D(w, h, TextureFormat.RGBA32, false, !srgb); t.ReadPixels(new Rect(0, 0, w, h), 0, 0); var c = t.GetPixels32();
        RenderTexture.active = old; RenderTexture.ReleaseTemporary(rt); UnityEngine.Object.DestroyImmediate(t); UnityEngine.Object.DestroyImmediate(m); return c;
    }
    static void Quad(Material m, int pass, Rect at, Rect uv)
    {
        GL.PushMatrix(); GL.LoadOrtho(); m.SetPass(pass); GL.Begin(GL.QUADS);
        GL.TexCoord2(uv.xMin, uv.yMin); GL.Vertex3(at.xMin, at.yMin, 0); GL.TexCoord2(uv.xMin, uv.yMax); GL.Vertex3(at.xMin, at.yMax, 0); GL.TexCoord2(uv.xMax, uv.yMax); GL.Vertex3(at.xMax, at.yMax, 0); GL.TexCoord2(uv.xMax, uv.yMin); GL.Vertex3(at.xMax, at.yMin, 0);
        GL.End(); GL.PopMatrix();
    }

    // ---------------------------------------------------------------- the atlas
    class Sheet { public string color, normal, mask; public int w, h; public Texture2D c, n, k; }

    static Sheet Atlas(List<Stuff> list, string dir, string name, bool bright, Shader bake)
    {
        // as big as fits: everything keeps its proportion to the others
        Func<float, int, int, RectInt[]> fit = (s, w, h) =>
        {
            var want = list.Select(k => { var t = k.m.GetTexture("_MainTex"); float tw = t ? t.width : 16, th = t ? t.height : 16; return new Vector2Int(Mathf.Clamp(Mathf.CeilToInt(k.uv.width * tw * Mathf.Min(1, k.weight * s)), 4, w - 2 * Gap), Mathf.Clamp(Mathf.CeilToInt(k.uv.height * th * Mathf.Min(1, k.weight * s)), 4, h - 2 * Gap)); }).ToArray();
            return Pack(want, w, h);
        };
        // the smallest sheet it all fits on as it is, or the biggest one with everything shrunk a bit
        var sheets = new[] { new Vector2Int(512, 512), new Vector2Int(1024, 512), new Vector2Int(1024, 1024), new Vector2Int(2048, 1024), new Vector2Int(2048, 2048) }; Vector2Int full = sheets[0]; float lo = 0, hi = 1; RectInt[] best = null;
        foreach (var x in sheets) { full = x; best = fit(1, x.x, x.y); if (best != null) break; }
        if (best == null) for (int i = 0; i < 12; i++) { float mid = (lo + hi) / 2; var r = fit(mid, full.x, full.y); if (r != null) { lo = mid; best = r; } else hi = mid; }
        if (best == null) throw new Exception("there's too much on him for one atlas. Pick fewer outfits or instruments");
        for (int i = 0; i < list.Count; i++) list[i].at = best[i];
        var sh = new Sheet { w = full.x, h = full.y, color = dir + "/" + name + " Colour.png" };
        Paint(list, sh.color, full, 0, true, bright, bake);
        if (!bright) { sh.normal = dir + "/" + name + " Normal.png"; sh.mask = dir + "/" + name + " Shine.png"; Paint(list, sh.normal, full, 1, false, false, bake); Paint(list, sh.mask, full, 2, false, false, bake); }
        Log(name + ": " + list.Count + " textures in " + full.x + " x " + full.y + (lo > 0 ? ", at " + (int)(lo * 100) + "% of their size" : ""));
        return sh;
    }

    // skyline packing, tallest first
    static RectInt[] Pack(Vector2Int[] want, int size, int tall)
    {
        var top = new int[size]; var r = new RectInt[want.Length];
        foreach (int i in Enumerable.Range(0, want.Length).OrderByDescending(i => want[i].y).ThenByDescending(i => want[i].x))
        {
            int w = want[i].x + 2 * Gap, h = want[i].y + 2 * Gap, bx = -1, by = int.MaxValue; if (w > size) return null;
            for (int x = 0; x + w <= size; x += 4) { int y = 0; for (int q = x; q < x + w; q++) { if (top[q] > y) y = top[q]; if (y >= by) break; } if (y < by) { by = y; bx = x; } }
            if (bx < 0 || by + h > tall) return null;
            for (int q = bx; q < bx + w; q++) top[q] = by + h; r[i] = new RectInt(bx + Gap, by + Gap, want[i].x, want[i].y);
        }
        return r;
    }

    static void Paint(List<Stuff> list, string path, Vector2Int size, int pass, bool srgb, bool bright, Shader bake)
    {
        var rt = RenderTexture.GetTemporary(size.x, size.y, 0, RenderTextureFormat.ARGB32, srgb ? RenderTextureReadWrite.sRGB : RenderTextureReadWrite.Linear); var old = RenderTexture.active; Graphics.SetRenderTarget(rt);
        GL.Clear(true, true, pass == 1 ? new Color(.5f, .5f, 1, 1) : pass == 2 ? Color.black : Color.gray);
        foreach (var k in list)
        {
            var m = new Material(bake); m.CopyPropertiesFromMaterial(k.m); bool flat = k.kind == (int)K.Eye || k.fur;
            m.SetFloat("_Shade", bright && !flat ? k.kind == (int)K.Skin ? .35f : .6f : 0); m.SetFloat("_Plain", flat ? 1 : 0); m.SetFloat("_Mirror", Mirror(k)); m.SetFloat("_Gain", k.gain); if (k.plume) m.SetFloat("_Variation", 0);
            m.SetVector("_Tint", k.fur ? new Vector4(0, 0, 0, 0) : new Vector4(1, 1, 1, 1));
            // painted a little past its edges, so neighbours don't bleed in
            float px = k.uv.width / k.at.width * Gap, py = k.uv.height / k.at.height * Gap;
            Quad(m, pass, new Rect((k.at.x - Gap) / (float)size.x, (k.at.y - Gap) / (float)size.y, (k.at.width + 2 * Gap) / (float)size.x, (k.at.height + 2 * Gap) / (float)size.y), new Rect(k.uv.x - px, k.uv.y - py, k.uv.width + 2 * px, k.uv.height + 2 * py));
            UnityEngine.Object.DestroyImmediate(m);
        }
        Save(path, size.x, size.y); RenderTexture.active = old; RenderTexture.ReleaseTemporary(rt);
    }
    static void Save(string path, int w, int h)
    {
        var t = new Texture2D(w, h, TextureFormat.RGBA32, false, true); t.ReadPixels(new Rect(0, 0, w, h), 0, 0); File.WriteAllBytes(Path.GetFullPath(path), t.EncodeToPNG()); UnityEngine.Object.DestroyImmediate(t);
    }

    static void Import(Sheet s) { s.c = Import(s.color, 0, s.w); if (s.normal != null) { s.n = Import(s.normal, 1, s.w); s.k = Import(s.mask, 2, s.w); } }
    static Texture2D Import(string path, int kind, int max)       // 0 colour, 1 normal, 2 numbers, 3 ramp, 4 matcap
    {
        AssetDatabase.ImportAsset(path); var i = (TextureImporter)AssetImporter.GetAtPath(path);
        i.textureType = kind == 1 ? TextureImporterType.NormalMap : TextureImporterType.Default; i.sRGBTexture = kind == 0 || kind > 2; i.alphaSource = TextureImporterAlphaSource.None; i.maxTextureSize = max; i.npotScale = TextureImporterNPOTScale.None;
        i.mipmapEnabled = kind < 3; i.streamingMipmaps = kind < 3; i.wrapMode = TextureWrapMode.Clamp; i.anisoLevel = kind < 3 ? 4 : 1; i.textureCompression = kind == 3 ? TextureImporterCompression.Uncompressed : TextureImporterCompression.CompressedHQ;
        i.SetPlatformTextureSettings(new TextureImporterPlatformSettings { name = "Android", overridden = true, maxTextureSize = max, format = kind == 3 ? TextureImporterFormat.RGB24 : (kind == 1 || kind == 2) && max > 1024 ? TextureImporterFormat.ASTC_8x8 : TextureImporterFormat.ASTC_6x6, compressionQuality = 100 });
        i.SaveAndReimport(); return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    // ---------------------------------------------------------------- Toon Standard
    static Material QuestMaterial(Out o, string dir, bool bright, Shader toon, Shader bake, Dictionary<int, Sheet> pages, Dictionary<string, Material> made)
    {
        var k = o.look; var cube = k.kind == (int)K.Shiny ? k.m.GetTexture("_Cube") : null;
        bool lone = bright && k.kind != (int)K.Shiny && k.kind != (int)K.Eye;
        string id = o.glass ? "Glass" : (k.own ? k.m.name : k.page == 0 ? "Clothes" : "Instruments") + " " + (o.fur ? "Fur" : lone ? "" : ((K)k.kind).ToString()) + (cube ? " " + cube.name : "") + (!lone && !o.fur && (k.kind == (int)K.Cloth || cube) ? " " + k.sharp + (bright ? "" : k.tone + (k.dark ? " dark" : "") + (k.plume ? " soft" : "")) : "") + (k.two && !o.fur ? " both sides" : ""); id = id.Replace("  ", " ").Trim();
        Material m; if (made.TryGetValue(id, out m)) return m;
        if (o.glass) { m = new Material(Shader.Find("VRChat/Mobile/Particles/Multiply")); }
        else
        {
            m = new Material(toon); var s = k.own ? null : pages[k.page];
            m.SetTexture("_MainTex", s != null ? s.c : k.m.GetTexture("_MainTex")); var main = s != null ? Color.white : k.m.GetColor("_Color"); if (!bright) main = (main.linear * 1.5f).gamma; main.a = 1; m.SetColor("_Color", main);       // the game's lights add up past full, Toon Standard's stop there
            m.SetFloat("_Culling", k.two && !o.fur ? 0 : 2); m.SetFloat("_VertexColor", o.fur ? 1 : 0); m.SetFloat("_LimitBrightness", 1);
            if (bright)
            {
                m.SetTexture("_Ramp", Resources.Load<Texture2D>("VRChat/ShadowRampRealisticSoft")); m.SetFloat("_ShadowBoost", 1); m.SetFloat("_ShadowAlbedo", 1); m.SetFloat("_MinBrightness", .1f);
            }
            else
            {
                bool soft = k.kind == (int)K.Skin || k.kind == (int)K.Hair || k.plume; m.SetTexture("_Ramp", Ramp(dir, soft)); m.SetFloat("_ShadowBoost", 0); m.SetFloat("_ShadowAlbedo", 0); m.SetFloat("_MinBrightness", .02f);
                var bump = s != null ? s.n : k.m.GetTexture("_BumpMap"); if (bump && !o.fur && k.kind != (int)K.Eye) { m.SetTexture("_BumpMap", bump); m.SetFloat("_BumpScale", k.kind == (int)K.Hair ? 1.6f : k.kind == (int)K.Skin ? 1.1f : 1.25f); m.EnableKeyword("USE_NORMAL_MAPS"); }
                if (k.rim && k.kind != (int)K.Eye && !o.fur)      // most rims in the game only show with a light behind him, which Toon Standard can't tell. Some are always there
                {
                    var c = k.m.GetColor("_RimRGB").gamma; bool skin = k.kind == (int)K.Skin; float top = Mathf.Max(c.r, c.g, c.b, .01f), p = k.m.GetFloat("_RimPower"), thin = Mathf.Clamp01((p - 3) / 27);
                    var sq = new Color(c.r * c.r, c.g * c.g, c.b * c.b, 1) / (top * top); m.SetColor("_RimColor", sq.gamma); m.SetFloat("_RimIntensity", Mathf.Clamp01(top * top * (skin ? .12f : .16f))); m.SetFloat("_RimAlbedoTint", skin ? 1 : .15f);
                    m.SetFloat("_RimRange", Mathf.Lerp(.38f, .12f, thin)); m.SetFloat("_RimSharpness", Mathf.Lerp(.3f, .12f, thin)); m.SetFloat("_RimEnvironmental", 1); m.EnableKeyword("USE_RIMLIGHT");
                }
            }
        }
        if (!o.glass && !o.fur && (!bright || k.kind == (int)K.Shiny || k.kind == (int)K.Eye))
        {
            bool mask = !k.own && pages[k.page].k; m.SetTexture("_Matcap", Matcap(dir, k, cube)); if (mask) m.SetTexture("_MatcapMask", pages[k.page].k); m.SetFloat("_MatcapMaskChannel", 0); m.SetFloat("_MatcapType", 0); m.SetFloat("_MatcapStrength", mask || k.kind == (int)K.Eye ? 1 : Mathf.Clamp01(k.mask)); m.EnableKeyword("USE_MATCAP");
        }
        m.name = id; AssetDatabase.CreateAsset(m, dir + "/" + string.Concat(id.Select(ch => Path.GetInvalidFileNameChars().Contains(ch) ? '-' : ch)) + ".mat"); made[id] = m; return m;
    }

    // how light falls off in the game: plain on clothes, wrapped round on skin and hair, red furthest. Plus a bit of the light round
    // him, which the game adds in gamma
    static Texture2D Ramp(string dir, bool soft)
    {
        string p = dir + "/Ramp " + (soft ? "Skin" : "Cloth") + ".png"; var t = AssetDatabase.LoadAssetAtPath<Texture2D>(p); if (t) return t;
        var x = new Texture2D(256, 4, TextureFormat.RGB24, false);
        for (int i = 0; i < 256; i++) { float n = i / 255f * 2 - 1; var c = soft ? new Color(n * .55f + .45f, n * .60f + .40f, n * .65f + .35f) : new Color(n, n, n); for (int q = 0; q < 3; q++) c[q] = (Mathf.Clamp01(c[q]) + .15f) / 1.15f; for (int y = 0; y < 4; y++) x.SetPixel(i, y, new Color(Mathf.Clamp01(c.r), Mathf.Clamp01(c.g), Mathf.Clamp01(c.b))); }
        File.WriteAllBytes(Path.GetFullPath(p), x.EncodeToPNG()); UnityEngine.Object.DestroyImmediate(x); return Import(p, 3, 256);
    }

    // the game's shine on a ball, lit from the front like its stage lights
    static Texture2D Matcap(string dir, Stuff k, Texture cube)
    {
        bool eye = k.kind == (int)K.Eye, hair = k.kind == (int)K.Hair, skin = k.kind == (int)K.Skin;
        var mine = hair ? AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Matcap Hair " + k.page + ".png") : null; if (mine) return mine;
        string p = dir + "/Matcap " + (cube ? cube.name + " " + k.sharp : ((K)k.kind) + (hair || skin || eye ? "" : " " + k.sharp)) + (hair || skin || eye || k.tone.IndexOf(" h") < 0 ? "" : k.tone.Substring(0, 4)) + (k.dark ? " dark" : "") + ".png"; var t = AssetDatabase.LoadAssetAtPath<Texture2D>(p); if (t) return t;
        int S = cube ? 256 : 128; Color32[] px = cube || eye ? Draw(k.m, cube ? 3 : 4, S, S, true, m => m.SetVector("_Tint", Vector4.one)) : null;
        var x = new Texture2D(S, S, TextureFormat.RGBA32, false); Vector3 key = new Vector3(.35f, .5f, .79f).normalized, fill = new Vector3(-.6f, .35f, .72f).normalized;
        float pow = hair || skin ? k.power : Sharp[k.sharp]; float mirror = Mirror(k), part = cube ? k.spec / (k.spec + mirror) : 1;
        var a = k.m.GetColor("_SpecRGB"); var b = hair ? k.m.GetColor("_Spec2RGB") : Color.black; if (hair) { a = Color.white; float x2 = k.m.GetColor("_Spec2RGB").gamma.maxColorComponent, x1 = Mathf.Max(.01f, k.m.GetColor("_SpecRGB").gamma.maxColorComponent); a = k.hue * x1; b = k.hue * x2 * .6f; } float top = Mathf.Max(a.maxColorComponent + b.maxColorComponent, .01f);
        for (int j = 0; j < S; j++) for (int i = 0; i < S; i++)
        {
            var q = new Vector2((i + .5f) / S * 2 - 1, (j + .5f) / S * 2 - 1); if (q.magnitude > .995f) q *= .995f / q.magnitude; var n = new Vector3(q.x, q.y, Mathf.Sqrt(Mathf.Max(0, 1 - q.sqrMagnitude)));
            var r = 2 * n.z * n - Vector3.forward; float f = 1 - n.z * n.z; var c = Color.black;
            if (eye) { c = px[j * S + i]; c.a = 1; x.SetPixel(i, j, c); continue; }
            foreach (var l in new[] { new KeyValuePair<Vector3, float>(key, 1), new KeyValuePair<Vector3, float>(fill, .4f) })
            {
                float d = Mathf.Clamp01(Vector3.Dot(r, l.Key));
                if (hair) { var strand = Vector3.ProjectOnPlane(Vector3.up, n).normalized; float s = Mathf.Sqrt(Mathf.Clamp01(1 - Mathf.Pow(Vector3.Dot(r, strand), 2))); c += (a * Mathf.Max(Mathf.Pow(s, pow), Mathf.Pow(d, 7)) + b * Mathf.Max(Mathf.Pow(s, pow * .075f), Mathf.Pow(d, 3))) * (l.Value * d / top); }       // strands run every way on a head and a matcap only knows one, so where the light hits counts too
                else c += k.hue * (l.Value * Mathf.Pow(d, pow) * (skin ? f * f : 1));
            }
            for (int h = 0; h < 3; h++) { float v = Mathf.Clamp01(c[h] * (hair ? 1.5f : 1)); if (px != null) v = v * part + ((Color)px[j * S + i])[h] * (1 - part); c[h] = Mathf.Pow(v, k.dark ? 1.15f : .6f); }       // see pass 2 of TBRBBake: how the difference grows with the shine. On something black a half shine is much less than half of it
            c.a = 1; x.SetPixel(i, j, c);
        }
        File.WriteAllBytes(Path.GetFullPath(p), x.EncodeToPNG()); UnityEngine.Object.DestroyImmediate(x); return Import(p, 4, S);
    }

    // The shine on hair is what people know the game's look by. It runs along the strands, which no matcap can know. So his own hair
    // is lit with the game's shader from six sides, and what shines is written down by which way that spot faces.
    static HashSet<Material> hairs = new HashSet<Material>();
    static void HairShine(Renderer[] all, string dir, int page)
    {
        const int S = 512, N = 64; const float Heavier = 3.1f;            // spread over a whole head the thin glints even out, so they get some of their strength back
        var sum = new Vector3[N * N]; var weight = new float[N * N]; var scene = UnityEditor.SceneManagement.EditorSceneManager.NewPreviewScene(); var bake = Shader.Find("Hidden/TBRB/Bake"); var junk = new List<UnityEngine.Object>(); int used = 0;
        var cg = new GameObject("cam"); SceneManager.MoveGameObjectToScene(cg, scene); var cam = cg.AddComponent<Camera>(); cam.scene = scene; cam.enabled = false; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.black; cam.allowHDR = false; cam.allowMSAA = false; cam.orthographic = true; cam.nearClipPlane = .01f; cam.farClipPlane = 20; cam.renderingPath = RenderingPath.Forward;
        foreach (var l in new[] { new KeyValuePair<Vector3, float>(new Vector3(-.35f, -.5f, .79f), 1), new KeyValuePair<Vector3, float>(new Vector3(.6f, -.35f, .72f), .25f) }) { var g = new GameObject("light"); g.transform.SetParent(cg.transform, false); g.transform.localRotation = Quaternion.LookRotation(l.Key); var li = g.AddComponent<Light>(); li.type = LightType.Directional; li.intensity = l.Value; li.shadows = LightShadows.None; li.renderMode = LightRenderMode.ForcePixel; }
        var rt = new RenderTexture(S, S, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var raw = new RenderTexture(S, S, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear); var old = RenderTexture.active;
        Func<RenderTexture, Color32[]> read = t => { RenderTexture.active = t; var x = new Texture2D(S, S, TextureFormat.RGBA32, false, true); x.ReadPixels(new Rect(0, 0, S, S), 0, 0); var c = x.GetPixels32(); UnityEngine.Object.DestroyImmediate(x); return c; };
        try
        {
            foreach (var r in all.OrderByDescending(r => r.gameObject.activeInHierarchy))
            {
                var ms = r.sharedMaterials; var src = MeshOf(r); var subs = Enumerable.Range(0, Mathf.Min(src.subMeshCount, ms.Length)).Where(i => ms[i] && hairs.Contains(ms[i]) && src.GetIndexCount(i) > 900).ToArray(); if (subs.Length == 0 || used >= 4) continue;
                var me = new Mesh(); var sk = r as SkinnedMeshRenderer; if (sk) sk.BakeMesh(me, true); else me = UnityEngine.Object.Instantiate(src); junk.Add(me); var tris = subs.Select(i => me.GetTriangles(i)).ToArray(); me.subMeshCount = subs.Length; for (int i = 0; i < subs.Length; i++) me.SetTriangles(tris[i], i); me.RecalculateBounds();
                var o = new GameObject("hair"); SceneManager.MoveGameObjectToScene(o, scene); o.transform.SetPositionAndRotation(r.transform.position, r.transform.rotation); o.transform.localScale = r.transform.lossyScale; o.AddComponent<MeshFilter>().sharedMesh = me; var mr = o.AddComponent<MeshRenderer>(); used++;
                var shine = subs.Select(i => { var m = new Material(ms[i]); m.SetColor("_Color", Color.black); m.SetColor("_RimRGB", Color.black); m.SetFloat("_MinLight", 0); m.SetFloat("_Stage", 0); junk.Add(m); return m; }).ToArray(); mr.sharedMaterials = shine;
                var parts = subs.Select(i => { var m = new Material(bake); m.CopyPropertiesFromMaterial(ms[i]); junk.Add(m); return m; }).ToArray(); var box = mr.bounds; cam.orthographicSize = box.extents.magnitude; cam.aspect = 1;
                for (int v = 0; v < 6; v++)
                {
                    cg.transform.rotation = Quaternion.Euler(v == 5 ? 30 : 8, 180 + new[] { 0, 45, -45, 100, -100, 180 }[v], 0); cg.transform.position = box.center - cg.transform.forward * 5; cam.targetTexture = rt; cam.Render(); var lit = read(rt);
                    var got = new Color32[3][]; for (int q = 0; q < 3; q++)
                    {
                        var to = q == 1 ? rt : raw; var cb = new CommandBuffer(); cb.SetRenderTarget(to); cb.ClearRenderTarget(true, true, Color.clear); cb.SetViewProjectionMatrices(cam.worldToCameraMatrix, cam.projectionMatrix); for (int i = 0; i < subs.Length; i++) cb.DrawRenderer(mr, parts[i], i, 7 + q); Graphics.ExecuteCommandBuffer(cb); cb.Release(); got[q] = read(to);
                    }
                    for (int i = 0; i < S * S; i++)
                    {
                        if (got[0][i].a < 128) continue; float mask = got[2][i].r / 255f; if (mask < .01f) continue; float nx = got[0][i].r / 127.5f - 1, ny = got[0][i].g / 127.5f - 1; int b = Mathf.Clamp((int)((ny * .5f + .5f) * N), 0, N - 1) * N + Mathf.Clamp((int)((nx * .5f + .5f) * N), 0, N - 1); Color a = got[1][i], s = lit[i];
                        Func<float, float, float> more = (x, y) => Mathf.Pow(Mathf.Min(1, x + y), 2.2f) - Mathf.Pow(x, 2.2f); sum[b] += new Vector3(more(a.r, s.r), more(a.g, s.g), more(a.b, s.b)) * mask; weight[b] += mask * mask;
                    }
                }
                UnityEngine.Object.DestroyImmediate(o);
            }
            if (used == 0 || weight.Sum() < .5f) return;
            // smooth it, and fill in what his hair never faced
            for (int pass = 0; pass < 24; pass++)
            {
                var s2 = (Vector3[])sum.Clone(); var w2 = (float[])weight.Clone();
                for (int y = 0; y < N; y++) for (int x = 0; x < N; x++) { int b = y * N + x; bool thin = weight[b] < .4f; if (!thin && pass > 1) continue; for (int d = 0; d < 4; d++) { int q = x + (d == 0 ? 1 : d == 1 ? -1 : 0), w = y + (d == 2 ? 1 : d == 3 ? -1 : 0); if (q < 0 || w < 0 || q >= N || w >= N) continue; s2[b] += sum[w * N + q] * .5f; w2[b] += weight[w * N + q] * .5f; } }
                sum = s2; weight = w2;
            }
            var t = new Texture2D(N, N, TextureFormat.RGBA32, false); float top = 0;
            for (int i = 0; i < N * N; i++) { var c = weight[i] > 1e-4f ? sum[i] / weight[i] * Heavier : Vector3.zero; float most = Mathf.Max(c.x, c.y, c.z); top = Mathf.Max(top, most); if (most > 1) c /= most; t.SetPixel(i % N, i / N, new Color(Mathf.Pow(Mathf.Clamp01(c.x), 1 / 2.2f), Mathf.Pow(Mathf.Clamp01(c.y), 1 / 2.2f), Mathf.Pow(Mathf.Clamp01(c.z), 1 / 2.2f))); }
            string p = dir + "/Matcap Hair " + page + ".png"; File.WriteAllBytes(Path.GetFullPath(p), t.EncodeToPNG()); junk.Add(t); Import(p, 4, N); Log("Hair shine measured on " + used + " with the game's shader, brightest " + top.ToString("0.00"));
        }
        finally { RenderTexture.active = old; cam.targetTexture = null; foreach (var j in junk) UnityEngine.Object.DestroyImmediate(j); rt.Release(); raw.Release(); UnityEngine.Object.DestroyImmediate(rt); UnityEngine.Object.DestroyImmediate(raw); UnityEditor.SceneManagement.EditorSceneManager.ClosePreviewScene(scene); }
    }

    // ---------------------------------------------------------------- the mesh
    class Out { public Stuff look; public Material keep; public bool glass, fur; public List<int> tri = new List<int>(); }
    struct Pt { public float a, b, c; public Pt(float a, float b, float c) { this.a = a; this.b = b; this.c = c; } public static Pt Mix(Pt p, Pt q, float t) { return new Pt(Mathf.Lerp(p.a, q.a, t), Mathf.Lerp(p.b, q.b, t), Mathf.Lerp(p.c, q.c, t)); } }

    class Cutter
    {
        readonly Mesh me; readonly Vector3[] vs, ns; readonly Vector4[] ts; readonly Vector2[] uv; readonly Vector2[] layer; readonly BoneWeight[] bw; readonly Matrix4x4 world; public int tufts, turned; public static int coats = 1, light = 1; readonly int[][] thin;
        // every new corner: a mix of three old ones, and what fur adds to that
        readonly List<int> ia = new List<int>(), ib = new List<int>(), ic = new List<int>(); readonly List<Pt> mix = new List<Pt>(); readonly List<Vector2> nuv = new List<Vector2>(); readonly List<Vector3> push = new List<Vector3>(), nn = new List<Vector3>(); readonly List<Color> col = new List<Color>();
        readonly List<Out> outs = new List<Out>(); readonly Dictionary<long, int> plain = new Dictionary<long, int>(); bool colored;

        public Cutter(Mesh m, Renderer r, bool[] whole)
        {
            me = m; vs = m.vertices; ns = m.normals; ts = m.tangents; uv = m.uv; bw = m.boneWeights; layer = m.uv2; if (uv.Length == 0) uv = new Vector2[vs.Length]; if (ns.Length == 0) { m = UnityEngine.Object.Instantiate(m); m.RecalculateNormals(); ns = m.normals; UnityEngine.Object.DestroyImmediate(m); }
            if (ts.Length == 0) ts = Enumerable.Repeat(new Vector4(1, 0, 0, 1), vs.Length).ToArray();
            // a few of the game's meshes have their normals inwards (the black AC30's stand). Its shine doesn't care, Toon Standard's light does
            var face = new Vector3[vs.Length]; for (int q = 0; q < me.subMeshCount; q++) { if (me.GetTopology(q) != MeshTopology.Triangles) continue; var t = me.GetTriangles(q); for (int i = 0; i < t.Length; i += 3) { var f = Vector3.Cross(vs[t[i + 1]] - vs[t[i]], vs[t[i + 2]] - vs[t[i]]); for (int j = 0; j < 3; j++) face[t[i + j]] += f; } }
            ts = (Vector4[])ts.Clone(); ns = (Vector3[])ns.Clone(); for (int i = 0; i < vs.Length; i++) if (Vector3.Dot(face[i].normalized, ns[i].normalized) < -.5f) { ns[i] = -ns[i]; ts[i].w = -ts[i].w; turned++; }
            var s = r as SkinnedMeshRenderer; world = s && s.bones.Length > 0 && s.bones[0] ? s.bones[0].localToWorldMatrix * me.bindposes[0] : r.localToWorldMatrix;
            thin = light == 0 ? null : Thinner.Run(me, whole, (light == 1 ? .0028f : .0055f) / Mathf.Max(1e-6f, world.MultiplyVector(Vector3.one.normalized).magnitude));
        }
        Out To(Stuff k, bool glass, bool fur) { var o = outs.FirstOrDefault(x => x.look == k && x.glass == glass && x.fur == fur); if (o == null) outs.Add(o = new Out { look = k, glass = glass, fur = fur }); return o; }

        int Vert(int a, int b, int c, Pt p, Vector2 at, Vector3 off, Vector3 n, Color color)
        {
            ia.Add(a); ib.Add(b); ic.Add(c); mix.Add(p); nuv.Add(at); push.Add(off); nn.Add(n); col.Add(color); return ia.Count - 1;
        }
        int Plain(Stuff k, int v, Vector2 tile, Sheet s)
        {
            long key = ((long)v << 20) + ((long)(tile.x + 64) << 10) + (long)(tile.y + 64); int i; if (plain.TryGetValue(key, out i) && nuv[i] == Map(k, uv[v] - tile, s)) return i;
            return plain[key] = Vert(v, v, v, new Pt(1, 0, 0), Map(k, uv[v] - tile, s), Vector3.zero, Vector3.zero, Color.white);
        }
        static Vector2 Map(Stuff k, Vector2 p, Sheet s) { return s == null ? p : new Vector2((k.at.x + (k.uv.width < 1e-5f ? .5f : (p.x - k.uv.x) / k.uv.width) * k.at.width) / s.w, (k.at.y + (k.uv.height < 1e-5f ? .5f : (p.y - k.uv.y) / k.uv.height) * k.at.height) / s.h); }
        static Vector2 At(Vector2 a, Vector2 b, Vector2 c, Pt p) { return a * p.a + b * p.b + c * p.c; }

        int[] Tris(int s) { return thin != null ? thin[s] : me.GetTriangles(s); }

        public void Keep(int s, Material m) { var o = new Out { keep = m }; outs.Add(o); foreach (int v in Tris(s)) o.tri.Add(Vert(v, v, v, new Pt(1, 0, 0), uv[v], Vector3.zero, Vector3.zero, Color.white)); }

        public void Add(Stuff k, int sub, Sheet s)
        {
            var t = Tris(sub);
            if (k.glass) { var c = k.m.GetColor("_Color").linear; float a = k.m.GetColor("_Color").a; var tint = Color.Lerp(Color.white, new Color(c.r, c.g, c.b, 1), a); colored = true; var o = To(k, true, false); foreach (int v in t) o.tri.Add(Vert(v, v, v, new Pt(1, 0, 0), uv[v], Vector3.zero, Vector3.zero, tint)); return; }
            if (k.fur) { Fur(k, t, s); return; }
            var to = To(k, false, false); KeyValuePair<bool, List<Vector2>>? bands = null; if (k.strings && k.cut) bands = Bands(k);
            for (int i = 0; i < t.Length; i += 3)
            {
                int a = t[i], b = t[i + 1], c = t[i + 2]; var tile = k.own ? Vector2.zero : Tile(uv[a], uv[b], uv[c]);
                if (!k.cut) { to.tri.Add(Plain(k, a, tile, s)); to.tri.Add(Plain(k, b, tile, s)); to.tri.Add(Plain(k, c, tile, s)); continue; }
                if (bands.HasValue) foreach (var z in bands.Value.Value) Slice(k, to, a, b, c, tile, s, bands.Value.Key, z.x, z.y);
                else Cut(k, to, a, b, c, tile, s, new Pt(1, 0, 0), new Pt(0, 1, 0), new Pt(0, 0, 1), 0);
            }
        }

        // --- see-through becomes real: follow the edge of the picture through the triangle
        static float Alpha(Stuff k, Vector2 p) { float x = Mathf.Repeat(p.x, 1) * k.aw - .5f, y = Mathf.Repeat(p.y, 1) * k.ah - .5f; int x0 = Mathf.FloorToInt(x), y0 = Mathf.FloorToInt(y); float fx = x - x0, fy = y - y0; Func<int, int, float> g = (i, j) => k.alpha[(j + k.ah) % k.ah * k.aw + (i + k.aw) % k.aw]; return Mathf.Lerp(Mathf.Lerp(g(x0, y0), g(x0 + 1, y0), fx), Mathf.Lerp(g(x0, y0 + 1), g(x0 + 1, y0 + 1), fx), fy); }
        const float Edge = .4f;
        void Emit(Stuff k, Out to, int a, int b, int c, Vector2 tile, Sheet s, IList<Pt> poly)
        {
            var id = poly.Select(p => p.a > .9999f ? Plain(k, a, tile, s) : p.b > .9999f ? Plain(k, b, tile, s) : p.c > .9999f ? Plain(k, c, tile, s) : Vert(a, b, c, p, Map(k, At(uv[a], uv[b], uv[c], p) - tile, s), Vector3.zero, Vector3.zero, Color.white)).ToArray();
            for (int i = 1; i + 1 < id.Length; i++) { to.tri.Add(id[0]); to.tri.Add(id[i]); to.tri.Add(id[i + 1]); }
        }
        void Cut(Stuff k, Out to, int a, int b, int c, Vector2 tile, Sheet s, Pt p, Pt q, Pt r, int deep)
        {
            Func<Pt, Vector2> at = x => At(uv[a], uv[b], uv[c], x); Func<Pt, bool> inside = x => Alpha(k, at(x)) > Edge; var px = new Vector2(k.aw, k.ah);
            float size = Mathf.Max(Vector2.Scale(at(p) - at(q), px).magnitude, Vector2.Scale(at(q) - at(r), px).magnitude, Vector2.Scale(at(r) - at(p), px).magnitude); int n = Mathf.Clamp((int)(size / 3), 1, 14), yes = 0, all = 0; var got = new List<KeyValuePair<Pt, bool>>();
            for (int i = 0; i <= n; i++) for (int j = 0; j <= n - i; j++) { float u = i / (float)n, v = j / (float)n; var x = new Pt(p.a * u + q.a * v + r.a * (1 - u - v), p.b * u + q.b * v + r.b * (1 - u - v), p.c * u + q.c * v + r.c * (1 - u - v)); bool y = inside(x); all++; if (y) yes++; got.Add(new KeyValuePair<Pt, bool>(x, y)); }
            if (yes == 0) return; if (yes == all) { Emit(k, to, a, b, c, tile, s, new[] { p, q, r }); return; }
            // one straight cut, if that's close enough
            var ring = new[] { p, q, r }; var keep = new List<Pt>(); var line = new List<Pt>();
            for (int i = 0; i < 3; i++) { Pt x = ring[i], y = ring[(i + 1) % 3]; bool ix = inside(x), iy = inside(y); if (ix) keep.Add(x); if (ix != iy) { float lo = 0, hi = 1; for (int g = 0; g < 7; g++) { float m = (lo + hi) / 2; if (inside(Pt.Mix(x, y, m)) == ix) lo = m; else hi = m; } var z = Pt.Mix(x, y, (lo + hi) / 2); keep.Add(z); line.Add(z); } }
            bool stop = deep >= 5 || size < 4;
            if (!stop)
            {
                int wrong = 0;
                if (line.Count == 2)
                {
                    Vector2 l0 = at(line[0]), l1 = at(line[1]); Func<Pt, float> side = x => { var h = at(x); return (l1.x - l0.x) * (h.y - l0.y) - (l1.y - l0.y) * (h.x - l0.x); };
                    var inn = ring.First(x => inside(x)); float sg = Mathf.Sign(side(inn)); foreach (var g in got) if (side(g.Key) * sg > 0 != g.Value) wrong++;
                }
                else foreach (var g in got) if (g.Value != (keep.Count > 0)) wrong++;
                if (wrong > all * .05f) { Pt pq = Pt.Mix(p, q, .5f), qr = Pt.Mix(q, r, .5f), rp = Pt.Mix(r, p, .5f); Cut(k, to, a, b, c, tile, s, p, pq, rp, deep + 1); Cut(k, to, a, b, c, tile, s, pq, q, qr, deep + 1); Cut(k, to, a, b, c, tile, s, rp, qr, r, deep + 1); Cut(k, to, a, b, c, tile, s, pq, qr, rp, deep + 1); return; }
            }
            if (keep.Count > 2) Emit(k, to, a, b, c, tile, s, keep);
        }

        // guitar strings: a card with lines on it. One long strip for each line
        static KeyValuePair<bool, List<Vector2>>? Bands(Stuff k)
        {
            Func<bool, float[]> sum = across => { int n = across ? k.aw : k.ah, o = across ? k.ah : k.aw; var v = new float[n]; for (int i = 0; i < n; i++) { for (int j = 0; j < o; j++) v[i] += across ? k.alpha[j * k.aw + i] : k.alpha[i * k.aw + j]; v[i] /= o; } return v; };
            Func<float[], float> vary = v => { float m = v.Average(); return v.Sum(x => (x - m) * (x - m)) / v.Length; };
            var u = sum(true); var w = sum(false); bool x0 = vary(u) >= vary(w); var line = x0 ? u : w; float lim = (line.Max() + line.Min()) / 2; var got = new List<Vector2>(); int from = -1;
            for (int i = 0; i <= line.Length; i++) { bool on = i < line.Length && line[i] > lim; if (on && from < 0) from = i; if (!on && from >= 0) { got.Add(new Vector2(from / (float)line.Length, i / (float)line.Length)); from = -1; } }
            return got.Count == 0 || got.Count > 16 ? (KeyValuePair<bool, List<Vector2>>?)null : new KeyValuePair<bool, List<Vector2>>(x0, got);
        }
        void Slice(Stuff k, Out to, int a, int b, int c, Vector2 tile, Sheet s, bool x, float from, float till)
        {
            float lo = Mathf.Min(uv[a][x ? 0 : 1], uv[b][x ? 0 : 1], uv[c][x ? 0 : 1]), hi = Mathf.Max(uv[a][x ? 0 : 1], uv[b][x ? 0 : 1], uv[c][x ? 0 : 1]);
            for (int n = Mathf.FloorToInt(lo - till); n <= Mathf.CeilToInt(hi - from); n++)
            {
                IList<Pt> p = new List<Pt> { new Pt(1, 0, 0), new Pt(0, 1, 0), new Pt(0, 0, 1) };
                foreach (int side in new[] { 0, 1 })
                {
                    var q = new List<Pt>(); Func<Pt, float> d = z => { float v = At(uv[a], uv[b], uv[c], z)[x ? 0 : 1]; return side == 0 ? v - (from + n) : till + n - v; };
                    for (int i = 0; i < p.Count; i++) { Pt e = p[i], f = p[(i + 1) % p.Count]; float de = d(e), df = d(f); if (de >= 0) q.Add(e); if (de >= 0 != df >= 0) q.Add(Pt.Mix(e, f, de / (de - df))); }
                    p = q; if (p.Count < 3) break;
                }
                if (p.Count > 2) Emit(k, to, a, b, c, tile, s, p);
            }
        }

        // --- fur: the coat itself is one smooth layer in the full colour of its fur, halfway up. Thousands of thin hairs grow out of it, two
        // triangles each, along the very curve the game's fur takes: out, and then drooping. Each has the colour of the coat on the spot it
        // grows from, darker at its root and lighter at its tip, and the coat's light. So they melt into it and what you notice is a hairy outline
        void Fur(Stuff k, int[] t, Sheet s)
        {
            colored = true; Vector4 shape = k.m.GetVector("_FurShape"), move = k.m.GetVector("_FurMotion"); var back = world.inverse; const float Inch = .0254f, Half = .6f;
            // see FurOffset in TBRBCharacter.shader
            Func<Vector3, Vector3> droop = n => { var d = n * n.y - Vector3.up; return d.magnitude < .05f ? Vector3.ProjectOnPlane(Vector3.forward, n).normalized : d.normalized; };
            Func<Vector3, Vector3, float, Vector3> grow = (n, d, f) => { float slide = move.y * Mathf.Pow(f, shape.y), stretch = move.x * f, g = move.z; return (n * (shape.x * Mathf.Pow(f, 1 - .7f * shape.z)) + d * Mathf.Min(slide, Mathf.Max(g * slide, 0)) - Vector3.up * (Mathf.Max(-n.y, 0) * Mathf.Min(stretch, Mathf.Max(g * stretch, 0)))) * Inch; };
            float len = Mathf.Max(.012f, (grow(Vector3.forward, Vector3.down, 1.1f) - grow(Vector3.forward, Vector3.down, Half * .8f)).magnitude);
            var o = To(k, false, true); var skin = new List<int>(); float area = 0; var sum = new List<float>(); bool layered = layer.Length == vs.Length; float inner = layered ? t.Min(v => layer[v].y) : 0;
            for (int i = 0; i < t.Length; i += 3)
            {
                if (layered && (layer[t[i]].y > inner + 1e-4f || layer[t[i + 1]].y > inner + 1e-4f || layer[t[i + 2]].y > inner + 1e-4f)) continue;
                var tile = Tile(uv[t[i]], uv[t[i + 1]], uv[t[i + 2]]);
                for (int j = 0; j < 3; j++) { var nw = world.MultiplyVector(ns[t[i + j]]).normalized; o.tri.Add(Vert(t[i + j], t[i + j], t[i + j], new Pt(1, 0, 0), Map(k, uv[t[i + j]] - tile, s), back.MultiplyVector(grow(nw, droop(nw), Half)), Vector3.zero, Color.white)); skin.Add(t[i + j]); }
                Vector3 a = world.MultiplyPoint3x4(vs[t[i]]), b = world.MultiplyPoint3x4(vs[t[i + 1]]), c = world.MultiplyPoint3x4(vs[t[i + 2]]); area += Vector3.Cross(b - a, c - a).magnitude / 2; sum.Add(area);
            }
            // a mesh with more than 65535 corners can't be compressed, and then this coat alone weighs as much as all his other clothes together
            int Most = Mathf.Min(light == 2 ? 6000 : light == 1 ? 9000 : 13000, 24000 / Mathf.Max(1, coats), (64000 - ia.Count - vs.Length) / 4); float fat = Mathf.Sqrt(13000f / Mathf.Clamp(Most, 3000, 13000)); float wide = Mathf.Clamp(len * .11f, .003f, .006f) * fat; int count = Mathf.Clamp((int)(area / (len * wide) * 3f), 200, Most); var rnd = new System.Random(7); Func<float> R = () => (float)rnd.NextDouble();
            for (int n = 0; n < count; n++)
            {
                float want = (n + R()) / count * area; int f = sum.BinarySearch(want); if (f < 0) f = ~f; f = Mathf.Min(f, sum.Count - 1); int a = skin[f * 3], b = skin[f * 3 + 1], c = skin[f * 3 + 2];
                // the best of a few spots: hairs grow where the game's strands are the longest
                var p = new Pt(); var at = Vector2.zero; float high = -1; for (int q = 0; q < 3; q++) { float u = Mathf.Sqrt(R()), v = R(); var p2 = new Pt(1 - u, u * (1 - v), u * v); var at2 = At(uv[a], uv[b], uv[c], p2); float h = Alpha(k, at2); if (h > high) { high = h; p = p2; at = at2; } }
                float top = Mathf.Pow(Mathf.Clamp01(high), 1 / (1 + 2 * shape.w)) * Mathf.Lerp(.35f, .5f, R()) + Mathf.Lerp(.75f, 1.05f, R());
                var nw = world.MultiplyVector(ns[a] * p.a + ns[b] * p.b + ns[c] * p.c).normalized; var d = Quaternion.AngleAxis((R() - .5f) * 50, nw) * droop(nw); var lean = (nw + Vector3.Cross(nw, d) * ((R() - .5f) * .35f)).normalized;
                var foot = grow(nw, d, Half * .8f); var tip = grow(lean, d, top) + nw * (len * R() * .12f); var mid = grow(lean, d, Mathf.Lerp(Half * .8f, top, .55f)) + nw * (len * .05f);
                var side = Vector3.Cross(nw, tip - foot).normalized; float w = wide * Mathf.Lerp(.7f, 1.35f, R());
                float bold = Mathf.Lerp(.86f, 1.06f, R()); Func<float, Color> dye = m => { float v = Mathf.Min(1, bold * m); return new Color(v, v, v, 1); };
                var spot = Map(k, at - Tile(uv[a], uv[b], uv[c]), s); var nl = back.MultiplyVector(nw).normalized; Func<Vector3, float, int> add = (x, m) => Vert(a, b, c, p, spot, back.MultiplyVector(x), nl, dye(m)); bool flip = Vector3.Dot(Vector3.Cross(side, tip - foot), nw) < 0; if (world.determinant < 0) flip = !flip;
                Action<int, int, int> face = (x, y, z) => { o.tri.Add(x); o.tri.Add(flip ? z : y); o.tri.Add(flip ? y : z); tufts++; };
                int i0 = add(foot - side * w / 2, .72f), i1 = add(foot + side * w / 2, .72f), m1 = add(mid + side * w * .45f, .95f), i2 = add(tip, 1.12f); face(i0, i1, m1); face(i0, m1, i2);
            }
            Log(k.m.name + ": " + count + " hairs of " + (len * 100).ToString("0.0") + " cm on " + area.ToString("0.0") + " m2");
        }

        public Mesh Build(Func<Out, Material> material, List<Material> mats, List<Out> order, bool apart, bool bumpy)
        {
            // parts that end up with the same material are one part
            var live = outs.Where(o => o.tri.Count > 0).ToList(); if (live.Count == 0) return null;
            int nv = ia.Count; var m = new Mesh { indexFormat = nv > 65535 ? IndexFormat.UInt32 : IndexFormat.UInt16 };
            Func<Vector3[], int, Vector3> v3 = (x, i) => x[ia[i]] * mix[i].a + x[ib[i]] * mix[i].b + x[ic[i]] * mix[i].c;
            var pos = new Vector3[nv]; var nor = new Vector3[nv]; var tan = new Vector4[nv];
            for (int i = 0; i < nv; i++) { pos[i] = v3(vs, i) + push[i]; nor[i] = nn[i] != Vector3.zero ? nn[i] : v3(ns, i).normalized; var t = ts[ia[i]] * mix[i].a + ts[ib[i]] * mix[i].b + ts[ic[i]] * mix[i].c; var d = new Vector3(t.x, t.y, t.z).normalized; tan[i] = new Vector4(d.x, d.y, d.z, ts[ia[i]].w); }
            m.vertices = pos; m.normals = nor; if (bumpy) m.tangents = tan; m.uv = nuv.ToArray(); if (colored) m.colors32 = col.Select(c => (Color32)c).ToArray();
            if (bw.Length > 0)
            {
                var w = new BoneWeight[nv];
                for (int i = 0; i < nv; i++)
                {
                    if (mix[i].a > .9999f) { w[i] = bw[ia[i]]; continue; }
                    var d = new Dictionary<int, float>(); Action<int, float> add = (b, x) => { if (x > 0) { float o; d.TryGetValue(b, out o); d[b] = o + x; } }; Action<BoneWeight, float> put = (b, x) => { add(b.boneIndex0, b.weight0 * x); add(b.boneIndex1, b.weight1 * x); add(b.boneIndex2, b.weight2 * x); add(b.boneIndex3, b.weight3 * x); };
                    put(bw[ia[i]], mix[i].a); put(bw[ib[i]], mix[i].b); put(bw[ic[i]], mix[i].c); var q = d.OrderByDescending(x => x.Value).Take(4).ToArray(); float sum = q.Sum(x => x.Value); var r = new BoneWeight();
                    if (q.Length > 0) { r.boneIndex0 = q[0].Key; r.weight0 = q[0].Value / sum; } if (q.Length > 1) { r.boneIndex1 = q[1].Key; r.weight1 = q[1].Value / sum; } if (q.Length > 2) { r.boneIndex2 = q[2].Key; r.weight2 = q[2].Value / sum; } if (q.Length > 3) { r.boneIndex3 = q[3].Key; r.weight3 = q[3].Value / sum; } w[i] = r;
                }
                m.boneWeights = w; m.bindposes = me.bindposes;
            }
            var a0 = new Vector3[vs.Length]; var a1 = new Vector3[vs.Length]; var b0 = new Vector3[nv]; var b1 = new Vector3[nv]; float tiny = 3e-5f / Mathf.Max(1e-6f, world.MultiplyVector(Vector3.one.normalized).magnitude); tiny *= tiny;
            for (int s = 0; s < me.blendShapeCount; s++) for (int f = 0; f < me.GetBlendShapeFrameCount(s); f++)
            {
                me.GetBlendShapeFrameVertices(s, f, a0, a1, null); for (int i = 0; i < nv; i++) { b0[i] = v3(a0, i); if (bumpy) b1[i] = v3(a1, i); if (b0[i].sqrMagnitude < tiny) b0[i] = b1[i] = Vector3.zero; }
                m.AddBlendShapeFrame(me.GetBlendShapeName(s), me.GetBlendShapeFrameWeight(s, f), b0, bumpy ? b1 : null, null);
            }
            var parts = apart ? live.Select(o => new[] { o }).ToArray() : live.GroupBy(material).Select(g => g.ToArray()).ToArray(); m.subMeshCount = parts.Length; for (int i = 0; i < parts.Length; i++) { m.SetTriangles(parts[i].SelectMany(o => o.tri).ToList(), i); mats.Add(material(parts[i][0])); order.Add(parts[i][0]); }
            m.RecalculateBounds(); m.Optimize(); return m;
        }
    }

    // ---------------------------------------------------------------- fewer triangles
    // One corner at a time slides onto a neighbour, the least visible first, until the next one would move the surface, its picture or how it
    // bends by more than `err`. No corner is ever invented, so weights, face shapes and seams stay exactly what they were.
    class Thinner
    {
        struct Step { public double cost; public int u, v; }
        readonly Vector3[] p, n; readonly Vector2[] uv; readonly BoneWeight[] bw; readonly int[] to, sub; readonly int[][] tri; readonly List<int>[] at; readonly bool[] dead, fixd, rim; readonly double[][] q; readonly double[] w, sofar; readonly double most;
        readonly List<Step> heap = new List<Step>(); readonly int subs;

        public static int[][] Run(Mesh me, bool[] whole, float err) { return new Thinner(me, whole, err).Go(); }

        Thinner(Mesh me, bool[] whole, float err)
        {
            p = me.vertices; n = me.normals; uv = me.uv; bw = me.boneWeights; subs = me.subMeshCount; most = (double)err * err; int N = p.Length; to = new int[N]; var seen = new Dictionary<Vector3, int>(); for (int i = 0; i < N; i++) { int k; if (!seen.TryGetValue(p[i], out k)) seen[p[i]] = k = i; to[i] = k; }
            var all = new List<int[]>(); var of = new List<int>(); for (int s = 0; s < me.subMeshCount; s++) { var t = me.GetTriangles(s); for (int i = 0; i < t.Length; i += 3) { all.Add(new[] { t[i], t[i + 1], t[i + 2] }); of.Add(s); } }
            tri = all.ToArray(); sub = of.ToArray(); dead = new bool[tri.Length]; at = new List<int>[N]; fixd = new bool[N]; rim = new bool[N]; q = new double[N][]; w = new double[N]; sofar = new double[N];
            for (int i = 0; i < N; i++) if (to[i] == i) { at[i] = new List<int>(6); q[i] = new double[10]; }
            var edge = new Dictionary<long, int[]>();
            for (int t = 0; t < tri.Length; t++)
            {
                int a = to[tri[t][0]], b = to[tri[t][1]], c = to[tri[t][2]]; if (a == b || b == c || a == c) { foreach (int x in new[] { a, b, c }) fixd[x] = true; continue; }
                foreach (int x in new[] { a, b, c }) { at[x].Add(t); if (sub[t] < whole.Length && whole[sub[t]]) fixd[x] = true; }
                var f = Vector3.Cross(p[b] - p[a], p[c] - p[a]); float ar = f.magnitude; if (ar < 1e-14f) continue; foreach (int x in new[] { a, b, c }) { Plane(x, f / ar, p[a], ar); w[x] += ar; }
                for (int k = 0; k < 3; k++) { long e = Key(to[tri[t][k]], to[tri[t][(k + 1) % 3]]); int[] l; if (!edge.TryGetValue(e, out l)) edge[e] = new[] { t, -1, 1 }; else { if (l[1] < 0) l[1] = t; l[2]++; } }
            }
            foreach (var e in edge)
            {
                int a = (int)(e.Key >> 32), b = (int)(e.Key & 0xffffffff), t = e.Value[0]; if (e.Value[2] > 2) { fixd[a] = fixd[b] = true; continue; } bool open = e.Value[2] == 1; if (open) rim[a] = rim[b] = true;
                bool seam = !open && (sub[t] != sub[e.Value[1]] || Side(t, a) != Side(e.Value[1], a) || Side(t, b) != Side(e.Value[1], b)); if (!open && !seam) continue;
                var d = p[b] - p[a]; var f = Vector3.Cross(p[to[tri[t][1]]] - p[to[tri[t][0]]], p[to[tri[t][2]]] - p[to[tri[t][0]]]); var g = Vector3.Cross(d, f).normalized; if (g == Vector3.zero) continue; float l2 = d.sqrMagnitude * (open ? 3 : 1); Plane(a, g, p[a], l2); Plane(b, g, p[a], l2);
            }
            // the mouth and the eyelids keep every corner
            var d0 = new Vector3[N]; float still = err * .2f; for (int s = 0; s < me.blendShapeCount; s++) { if (me.GetBlendShapeName(s).StartsWith("hide_")) continue; me.GetBlendShapeFrameVertices(s, me.GetBlendShapeFrameCount(s) - 1, d0, null, null); for (int i = 0; i < N; i++) if (d0[i].sqrMagnitude > still * still) fixd[to[i]] = true; }
        }
        static long Key(int a, int b) { return a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a; }
        int Side(int t, int c) { var x = tri[t]; return to[x[0]] == c ? x[0] : to[x[1]] == c ? x[1] : x[2]; }
        bool Has(int t, int c) { var x = tri[t]; return to[x[0]] == c || to[x[1]] == c || to[x[2]] == c; }
        void Plane(int i, Vector3 m, Vector3 o, double k) { double a = m.x, b = m.y, c = m.z, d = -(a * o.x + b * o.y + c * o.z); var z = q[i]; z[0] += k * a * a; z[1] += k * a * b; z[2] += k * a * c; z[3] += k * a * d; z[4] += k * b * b; z[5] += k * b * c; z[6] += k * b * d; z[7] += k * c * c; z[8] += k * c * d; z[9] += k * d * d; }
        static double Off(double[] z, Vector3 o) { double x = o.x, y = o.y, h = o.z; return Math.Max(0, z[0] * x * x + 2 * z[1] * x * y + 2 * z[2] * x * h + 2 * z[3] * x + z[4] * y * y + 2 * z[5] * y * h + 2 * z[6] * y + z[7] * h * h + 2 * z[8] * h + z[9]); }

        // what it costs to slide corner u onto its neighbour v, and which of v's sides each side of u becomes
        double Cost(int u, int v, Dictionary<int, int> map)
        {
            const double No = double.MaxValue; map.Clear(); if (fixd[u] || at[u].Count == 0 || w[u] <= 0) return No; int both = 0;
            foreach (int t in at[u]) if (Has(t, v)) { both++; int a = Side(t, u), b = Side(t, v), old; if (map.TryGetValue(a, out old) && old != b) return No; map[a] = b; }
            if (both == 0 || both > 2 || rim[u] && both != 1) return No;
            foreach (int t in at[u]) if (!map.ContainsKey(Side(t, u))) return No;
            var near = new HashSet<int>(); foreach (int t in at[u]) foreach (int x in tri[t]) near.Add(to[x]); var two = new HashSet<int>(); foreach (int t in at[v]) foreach (int x in tri[t]) if (near.Contains(to[x])) two.Add(to[x]); if (two.Count - 2 != both) return No;
            double cost = Off(q[u], p[v]) / w[u]; if (cost > most) return No; var fit = new Dictionary<int, double>(); var bad = new Dictionary<int, double>();
            foreach (int t in at[u])
            {
                if (Has(t, v)) continue; var x = tri[t]; int k = to[x[0]] == u ? 0 : to[x[1]] == u ? 1 : 2, wu = x[k], wv = map[wu], ib = x[(k + 1) % 3], ic = x[(k + 2) % 3]; Vector3 a = p[v], b = p[ib], c = p[ic], f0 = Vector3.Cross(b - p[u], c - p[u]), f1 = Vector3.Cross(b - a, c - a);
                float m1 = f1.magnitude; if (m1 < 1e-14f || Vector3.Dot(f0, f1) < .35f * f0.magnitude * m1) return No;
                // where u was, on the new triangle
                var f = f1 / m1; float l0 = Vector3.Dot(Vector3.Cross(b - p[u], c - p[u]), f) / m1, l1 = Vector3.Dot(Vector3.Cross(c - p[u], a - p[u]), f) / m1, l2 = 1 - l0 - l1, inn = Mathf.Min(l0, l1, l2); double had; if (fit.TryGetValue(wu, out had) && had >= inn) continue; fit[wu] = inn;
                if (inn < -.02f) { float z = 1 / (Mathf.Max(0, l0) + Mathf.Max(0, l1) + Mathf.Max(0, l2)); l0 = Mathf.Max(0, l0) * z; l1 = Mathf.Max(0, l1) * z; l2 = Mathf.Max(0, l2) * z; }
                double e = 0; if (uv.Length > 0) { Vector2 da = uv[ib] - uv[wv], db = uv[ic] - uv[wv]; float ua = Mathf.Abs(da.x * db.y - da.y * db.x), per = ua > 1e-10f ? Mathf.Sqrt(m1 / ua) : 0; var miss = uv[wv] * l0 + uv[ib] * l1 + uv[ic] * l2 - uv[wu]; double g = miss.magnitude * per; e += g * g; }
                float span = (p[u] - a).magnitude; if (n.Length > 0) { var nn = (n[wv] * l0 + n[ib] * l1 + n[ic] * l2).normalized; e += span * span * .03 * Math.Max(0, 1 - Vector3.Dot(nn, n[wu])); }
                if (bw.Length > 0) { double g = span * .12 * Bend(bw[wu], bw[wv], l0, bw[ib], l1, bw[ic], l2); e += g * g; }
                bad[wu] = e;
            }
            if (bad.Count > 0) cost += bad.Values.Max(); double all = Math.Sqrt(cost) + sofar[u]; cost = all * all; return cost > most ? No : cost;       // small steps add up
        }
        static double Bend(BoneWeight u, BoneWeight a, float x, BoneWeight b, float y, BoneWeight c, float z)
        {
            var d = new Dictionary<int, float>(); Action<BoneWeight, float> put = (k, s) => { Add(d, k.boneIndex0, k.weight0 * s); Add(d, k.boneIndex1, k.weight1 * s); Add(d, k.boneIndex2, k.weight2 * s); Add(d, k.boneIndex3, k.weight3 * s); };
            put(u, -1); put(a, x); put(b, y); put(c, z); double sum = 0; foreach (var v in d.Values) sum += Math.Abs(v); return sum;
        }
        static void Add(Dictionary<int, float> d, int i, float v) { if (v == 0) return; float o; d.TryGetValue(i, out o); d[i] = o + v; }

        void Push(Step s) { heap.Add(s); int i = heap.Count - 1; while (i > 0) { int u = (i - 1) / 2; if (heap[u].cost <= heap[i].cost) break; var t = heap[u]; heap[u] = heap[i]; heap[i] = t; i = u; } }
        Step Pop()
        {
            var r = heap[0]; int l = heap.Count - 1; heap[0] = heap[l]; heap.RemoveAt(l); int i = 0;
            while (true) { int a = 2 * i + 1, b = a + 1, m = i; if (a < l && heap[a].cost < heap[m].cost) m = a; if (b < l && heap[b].cost < heap[m].cost) m = b; if (m == i) break; var t = heap[m]; heap[m] = heap[i]; heap[i] = t; i = m; }
            return r;
        }
        void Try(int u, int v, Dictionary<int, int> map) { double c = Cost(u, v, map); if (c < double.MaxValue) Push(new Step { cost = c, u = u, v = v }); }

        int[][] Go()
        {
            var map = new Dictionary<int, int>(); var gone = new bool[p.Length]; for (int t = 0; t < tri.Length; t++) for (int k = 0; k < 3; k++) { int a = to[tri[t][k]], b = to[tri[t][(k + 1) % 3]]; if (a == b || at[a].Count == 0) continue; Try(a, b, map); if (rim[a] || rim[b]) Try(b, a, map); }
            while (heap.Count > 0)
            {
                var s = Pop(); if (gone[s.u] || gone[s.v]) continue; double c = Cost(s.u, s.v, map); if (c == double.MaxValue) continue; if (c > s.cost * 1.001 + 1e-16) { Push(new Step { cost = c, u = s.u, v = s.v }); continue; }
                foreach (int t in at[s.u].ToArray())
                {
                    if (Has(t, s.v)) { dead[t] = true; foreach (int x in tri[t]) if (to[x] != s.u) at[to[x]].Remove(t); continue; }
                    for (int k = 0; k < 3; k++) if (to[tri[t][k]] == s.u) tri[t][k] = map[tri[t][k]]; at[s.v].Add(t);
                }
                gone[s.u] = true; at[s.u].Clear(); for (int k = 0; k < 10; k++) q[s.v][k] += q[s.u][k]; w[s.v] += w[s.u]; sofar[s.v] = Math.Max(sofar[s.v], Math.Sqrt(c));
                var near = new HashSet<int>(); foreach (int t in at[s.v]) foreach (int x in tri[t]) near.Add(to[x]); near.Remove(s.v); foreach (int x in near) { Try(s.v, x, map); Try(x, s.v, map); }
            }
            return Enumerable.Range(0, subs).Select(g => Enumerable.Range(0, tri.Length).Where(t => sub[t] == g && !dead[t]).SelectMany(t => tri[t]).ToArray()).ToArray();
        }
    }

    // ---------------------------------------------------------------- what Quest allows of the moving parts
    // Past these VRChat switches off all of them, so the least important ones go first
    static void Limits(GameObject go)
    {
        var bones = go.GetComponentsInChildren<VRCPhysBone>(true).ToList(); int had = bones.Count;
        Func<VRCPhysBone, int> size = b => { var root = b.rootTransform ? b.rootTransform : b.transform; var no = new HashSet<Transform>(b.ignoreTransforms.Where(x => x)); Func<Transform, int> n = null; n = t => no.Contains(t) ? 0 : 1 + t.Cast<Transform>().Sum(n); return n(root); };
        var worn = new HashSet<Transform>(go.GetComponentsInChildren<SkinnedMeshRenderer>(false).SelectMany(s => s.bones).Where(x => x));
        var order = bones.OrderByDescending(b => b.allowGrabbing != VRC.Dynamics.VRCPhysBoneBase.AdvancedBool.False && b.name.Contains("Guitar") ? 2 : (b.rootTransform ? b.rootTransform : b.transform).GetComponentsInChildren<Transform>(true).Any(worn.Contains) ? 1 : 0).ThenByDescending(size).ToList();
        int count = 0, moved = 0; var gone = new List<VRCPhysBone>(); foreach (var b in order) { int n = size(b); if (count + 1 > 8 || moved + n > 64) gone.Add(b); else { count++; moved += n; } }
        foreach (var b in gone) UnityEngine.Object.DestroyImmediate(b);
        int hits = go.GetComponentsInChildren<VRC.Dynamics.ContactBase>(true).Length;
        Log("PhysBones: " + count + " of " + had + " (" + moved + " of 64 bones)" + (had > count ? ", Quest allows 8" : "") + ". Contacts: " + hits + (hits > 16 ? " (Quest allows 16)" : ""));
    }
}
#endif
