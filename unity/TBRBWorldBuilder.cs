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
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

public static class TBRBWorldBuilder
{
    [Serializable] public class GLight { public string name, tex; public int type; public float[] pos, color, dir, right, up; public float range, fall, top, bottom; }
    [Serializable] public class GMat { public string name, env, diffuse, normal, specularMap, emissive; public string[] game; public bool lit, cull, rimAlways, perPixel, repeat; public float[] ambient, specular, rim, tiling; public GLight[] lights; public int blend; public float power, rimPower, deNormal; }
    [Serializable] public class Part { public string name, room; public int tris; }
    [Serializable] public class Lamp { public string name, lens; public float[] pos, dir; public float length, top, bottom, size, offset; }
    [Serializable] public class PLight { public float[] color, dir; }
    [Serializable] public class Person { public string name; public float[] ambient; public PLight[] lights; }
    [Serializable] public class Spot { public string name; public float[] pos, dir; }
    [Serializable] public class Setup { public Spot[] spots; }
    [Serializable] public class Manifest { public string venue, lensTex, lensTex01; public GMat[] materials; public Part[] parts; public Lamp[] lamps; public Person[] people; public Setup[] setups; }

    public const string Home = "Assets/TBRB Worlds";
    public static StringBuilder log = new StringBuilder();
    static void Log(string s) { log.AppendLine(s); }
    public static Vector3 V(float[] a) { return new Vector3(a[0], a[1], a[2]); }
    static Color C(float[] a, float w = 1) { return new Color(a[0], a[1], a[2], w); }

    [MenuItem("TBRB/Worlds/Build Ed Sullivan")]
    static void Menu() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { Build("sullivan"); Debug.Log(log); } }

    [MenuItem("TBRB/Worlds/Refresh Lights (after moving the set)")]
    static void Refresh()
    {
        foreach (var t in SceneManager.GetActiveScene().GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<Transform>(true)).Where(t => t.name.EndsWith(" set")))
        {
            string dir = Home + "/" + t.name.Substring(0, t.name.Length - 4); if (!File.Exists(dir + "/manifest.json")) continue;
            foreach (var m in Read(dir).materials) { var mat = AssetDatabase.LoadAssetAtPath<Material>(dir + "/Materials/" + m.name + ".mat"); if (mat) Lights(mat, m, dir, t.localToWorldMatrix); }
        }
        AssetDatabase.SaveAssets();
    }

    public static Manifest Read(string dir) { return JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json"))); }

    public static void Build(string venue)
    {
        log.Length = 0; string dir = Home + "/" + venue; var man = Read(dir);
        foreach (var d in new[] { "Materials", "Meshes" }) if (!AssetDatabase.IsValidFolder(dir + "/" + d)) AssetDatabase.CreateFolder(dir, d);
        Textures(dir, man);
        var mi = (ModelImporter)AssetImporter.GetAtPath(dir + "/set.fbx");
        mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.importCameras = mi.importLights = mi.importBlendShapes = false;
        mi.importNormals = ModelImporterNormals.Import; mi.importTangents = ModelImporterTangents.CalculateMikk; mi.isReadable = false; mi.meshCompression = ModelImporterMeshCompression.Off;
        if (EditorUtility.IsDirty(mi) || mi.materialImportMode != ModelImporterMaterialImportMode.None || AssetDatabase.WriteImportSettingsIfDirty(dir + "/set.fbx")) mi.SaveAndReimport();

        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var root = new GameObject(venue + " set").transform;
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
            GameObjectUtility.SetStaticEditorFlags(r.gameObject, StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccludeeStatic | StaticEditorFlags.OccluderStatic);
            if (new[] { "stage_area_no", "stage_platform", "stage_arrows", "sullivan_wall", "floor_default", "09_-_Default_balcony", "Material_122" }.Any(mn.StartsWith)) r.gameObject.AddComponent<MeshCollider>();
        }
        UnityEngine.Object.DestroyImmediate(set);
        foreach (var hidden in new[] { "Control room", "TV shop" }) { Transform t; if (rooms.TryGetValue(hidden, out t)) t.gameObject.SetActive(false); }    // the intro's two little rooms
        Lamps(dir, man, rooms["Stage"]);
        var marks = new GameObject("Band spots").transform; marks.SetParent(root, false);
        foreach (var s in man.setups[0].spots) if (!s.name.Contains("mic") && !s.name.Contains("km54")) { var t = new GameObject(s.name).transform; t.SetParent(marks, false); t.localPosition = V(s.pos); t.localRotation = Quaternion.LookRotation(V(s.dir)); }

        RenderSettings.skybox = null; RenderSettings.ambientMode = AmbientMode.Flat; RenderSettings.ambientLight = Color.black; RenderSettings.fog = false;
        RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom; RenderSettings.reflectionIntensity = 0;
        var world = AssetDatabase.FindAssets("VRCWorld t:Prefab").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("/VRCWorld.prefab"));
        if (world != null) { var w = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(world)); w.transform.SetPositionAndRotation(new Vector3(0, .05f, 8.2f), Quaternion.Euler(0, 180, 0)); }
        else Log("VRChat's VRCWorld prefab wasn't found: add it by hand");
        var cam = new GameObject("Main Camera") { tag = "MainCamera" }.AddComponent<Camera>(); cam.transform.position = new Vector3(0, 1.6f, 9.5f); cam.transform.rotation = Quaternion.Euler(3, 180, 0); cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.black; cam.nearClipPlane = .05f; cam.fieldOfView = 60;

        string path = dir + "/" + venue + "_test.unity"; EditorSceneManager.SaveScene(scene, path);
        Probes(man, root); EditorSceneManager.SaveScene(scene, path);
        int n = root.GetComponentsInChildren<MeshRenderer>().Length;
        Log(venue + ": " + n + " objects showing, " + root.GetComponentsInChildren<MeshRenderer>().Select(x => x.sharedMaterial).Distinct().Count() + " materials, " + root.GetComponentsInChildren<MeshFilter>().Sum(f => (long)f.sharedMesh.GetIndexCount(0) / 3) + " triangles, " + UnityEngine.Object.FindObjectsOfType<Light>().Length + " Unity lights");
    }

    static void Textures(string dir, Manifest man)
    {
        var normals = new HashSet<string>(man.materials.Select(m => m.normal).Where(x => !string.IsNullOrEmpty(x)));
        var clamp = new HashSet<string>(man.materials.SelectMany(m => m.lights).Select(l => l.tex).Where(x => !string.IsNullOrEmpty(x))); foreach (var m in man.materials) if (!m.repeat && !string.IsNullOrEmpty(m.diffuse)) clamp.Add(m.diffuse);
        foreach (var g in AssetDatabase.FindAssets("t:Texture2D", new[] { dir + "/Textures" }))
        {
            string p = AssetDatabase.GUIDToAssetPath(g), f = Path.GetFileName(p); var ti = (TextureImporter)AssetImporter.GetAtPath(p); bool nm = normals.Contains(f);
            // the shader works in display colours, so pictures come in as they are
            ti.textureType = nm ? TextureImporterType.NormalMap : TextureImporterType.Default; if (!nm) ti.sRGBTexture = false;
            ti.mipmapEnabled = true; ti.streamingMipmaps = true; ti.anisoLevel = 4; ti.wrapMode = clamp.Contains(f) ? TextureWrapMode.Clamp : TextureWrapMode.Repeat; ti.alphaIsTransparency = false; ti.textureCompression = TextureImporterCompression.CompressedHQ;
            if (AssetDatabase.WriteImportSettingsIfDirty(p)) ti.SaveAndReimport();
        }
    }
    static Texture2D Tex(string dir, string f) { return string.IsNullOrEmpty(f) ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(dir + "/Textures/" + f); }

    static Material Asset(string path, string shader)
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
        m.SetVector("_Shine", C(g.specular)); m.SetVector("_Rim", C(g.rim)); m.SetVector("_Ambient", C(g.ambient));
        m.SetFloat("_Power", g.power); m.SetFloat("_RimPower", g.rimPower); m.SetFloat("_RimAlways", g.rimAlways ? 1 : 0); m.SetFloat("_DeNormal", g.deNormal);
        On(m, "_Lit", "_LIT", g.lit); On(m, "_Pixel", "_PIXEL", g.perPixel); On(m, "_Bump", "_BUMP", !string.IsNullOrEmpty(g.normal));
        BlendMode s = BlendMode.One, d = BlendMode.Zero; int q = (int)RenderQueue.Geometry;
        if (g.blend == 2) { d = BlendMode.One; } else if (g.blend == 3) { s = BlendMode.SrcAlpha; d = BlendMode.OneMinusSrcAlpha; } else if (g.blend == 4) { s = BlendMode.SrcAlpha; d = BlendMode.One; } else if (g.blend == 6) { s = BlendMode.DstColor; }
        if (g.blend > 1) q = (int)RenderQueue.Transparent;
        m.SetFloat("_Src", (float)s); m.SetFloat("_Dst", (float)d); m.SetFloat("_ZWrite", g.blend > 1 ? 0 : 1); m.SetFloat("_Cull", g.cull ? 2 : 0); m.renderQueue = q;
        Lights(m, g, dir, at);
        return m;
    }

    static void Lights(Material m, GMat g, string dir, Matrix4x4 at)
    {
        float k = at.lossyScale.x;
        for (int i = 0; i < 4; i++)
        {
            if (i >= g.lights.Length) { m.SetVector("_P" + i, new Vector4(0, 0, 0, -1)); m.SetVector("_C" + i, new Vector4(0, 0, 0, 1)); continue; }
            var l = g.lights[i]; Vector4 p = at.MultiplyPoint3x4(V(l.pos)), d = at.MultiplyVector(V(l.dir)).normalized;
            p.w = l.type; d.w = l.fall * k; m.SetVector("_P" + i, p); m.SetVector("_D" + i, d); m.SetVector("_C" + i, new Vector4(l.color[0], l.color[1], l.color[2], l.range * k));
            if (l.type != 3) continue;
            Vector4 x = at.MultiplyVector(V(l.right)).normalized, y = at.MultiplyVector(V(l.up)).normalized; x.w = l.top * k; y.w = l.bottom * k;
            m.SetVector("_ProjX", x); m.SetVector("_ProjY", y); m.SetTexture("_ProjTex", Tex(dir, l.tex));
        }
        EditorUtility.SetDirty(m);
    }

    // the glass on the front of each lamp, and the beams of the big ones: one mesh each
    static void Lamps(string dir, Manifest man, Transform stage)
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
            On(m, "_Lit", "_LIT", false); m.SetFloat("_Src", (float)BlendMode.SrcAlpha); m.SetFloat("_Dst", (float)BlendMode.OneMinusSrcAlpha); m.SetFloat("_ZWrite", 0); m.SetFloat("_Cull", 0); m.renderQueue = 3001;
            var tint = kind.Key == "spot_lens01" ? new Color32(255, 237, 194, 255) : new Color32(255, 255, 255, 255);
            Put(dir, stage, kind.Key, v, uv, t, null, Enumerable.Repeat(tint, v.Count).ToArray(), m);
        }
        var bv = new List<Vector3>(); var bu = new List<Vector2>(); var bt = new List<int>(); var bn = new List<Vector3>(); const int N = 20;
        foreach (var l in man.lamps.Where(l => l.length > 0))
        {
            var q = Quaternion.LookRotation(V(l.dir)); int b = bv.Count; float slope = (l.bottom - l.top) / l.length;
            for (int i = 0; i <= N; i++)
            {
                float a = i * Mathf.PI * 2 / N; var o = new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0);
                for (int e = 0; e < 2; e++) { bv.Add(V(l.pos) + V(l.dir) * l.offset + q * (o * (e == 0 ? l.top : l.bottom) + Vector3.forward * (e * l.length))); bn.Add(q * new Vector3(o.x, o.y, -slope).normalized); bu.Add(new Vector2(i / (float)N, e)); }
                if (i < N) { int k = b + i * 2; bt.AddRange(new[] { k, k + 1, k + 2, k + 2, k + 1, k + 3 }); }
            }
        }
        if (bv.Count > 0) Put(dir, stage, "beams", bv, bu, bt, bn, null, Asset(dir + "/Materials/beams.mat", "TBRB/Beam"));
    }

    static void Put(string dir, Transform parent, string name, List<Vector3> v, List<Vector2> uv, List<int> t, List<Vector3> n, Color32[] c, Material mat)
    {
        string p = dir + "/Meshes/" + name + ".asset"; var m = AssetDatabase.LoadAssetAtPath<Mesh>(p); bool fresh = m == null; if (fresh) m = new Mesh(); m.Clear(); m.name = name;
        m.SetVertices(v); m.SetUVs(0, uv); m.SetTriangles(t, 0); if (n != null) m.SetNormals(n); else m.RecalculateNormals(); if (c != null) m.colors32 = c; m.RecalculateBounds();
        if (fresh) AssetDatabase.CreateAsset(m, p); else EditorUtility.SetDirty(m);
        var g = new GameObject(name); g.transform.SetParent(parent, false); g.AddComponent<MeshFilter>().sharedMesh = m; var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = mat;
        r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; EditorUtility.SetDirty(mat);
    }

    // The game lights a Beatle with a warm light from one side and a cool one from the other. That goes into light probes
    // over the stage, and the crowd's own dim light into the ones over the seats. Baking lays the probes out; the values are ours.
    static void Probes(Manifest man, Transform root)
    {
        var g = new GameObject("Light probes").AddComponent<LightProbeGroup>(); g.transform.SetParent(root, false); var at = new List<Vector3>();
        for (float z = -7.5f; z <= 44; z += z < 13 ? 2.5f : 6) for (float x = -12; x <= 12.1f; x += 3) foreach (float y in new[] { -.8f, 1f, 2.5f, 6f }) at.Add(new Vector3(x, y, z));
        g.probePositions = at.ToArray();
        var ls = new LightingSettings { name = "probes", bakedGI = true, realtimeGI = false, lightmapper = LightingSettings.Lightmapper.ProgressiveCPU, directSampleCount = 1, indirectSampleCount = 8, environmentSampleCount = 1, maxBounces = 1, ao = false };
        Lightmapping.lightingSettings = ls; bool ok = Lightmapping.Bake(); var probes = LightmapSettings.lightProbes;
        if (!ok || probes == null || probes.count == 0) { Log("PROBLEM: the light probes didn't bake (" + ok + ")"); return; }
        Func<string, SphericalHarmonicsL2> sh = who =>
        {
            var s = new SphericalHarmonicsL2(); var p = man.people.FirstOrDefault(x => x.name == who); if (p == null) return s;
            var amb = C(p.ambient); s.AddAmbientLight(amb.linear);
            foreach (var l in p.lights) { var c = new Color(Mathf.Min(l.color[0] + amb.r, 2), Mathf.Min(l.color[1] + amb.g, 2), Mathf.Min(l.color[2] + amb.b, 2)).linear - amb.linear; s.AddDirectionalLight(-V(l.dir), c, 1); }
            return s;
        };
        var band = sh("paul"); var seats = sh("crowd"); var vals = probes.bakedProbes; var pos = probes.positions;
        for (int i = 0; i < vals.Length; i++) { float t = Mathf.InverseLerp(9, 14, root.InverseTransformPoint(pos[i]).z); vals[i] = band * (1 - t) + seats * t; }
        probes.bakedProbes = vals; EditorUtility.SetDirty(probes); AssetDatabase.SaveAssets();
        Log(probes.count + " light probes carry the band's and the crowd's light");
    }
}
#endif
