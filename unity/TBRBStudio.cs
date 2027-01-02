// TBRB > Photo Studio: pick who's in the picture, what they wear (custom songs' clothes too), your own textures on any part of it, and
// what they're doing. The preview is live: drag to look around, scroll to get closer. Pictures go to "TBRB Renders" in the project's folder,
// next to Assets. Your scene isn't touched, and nothing changes on the avatars.
#if UNITY_EDITOR && VRC_SDK_VRCSDK3
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static partial class TBRBAvatarBuilder
{
    [Serializable] public class StudioPick { public string key = "", value = ""; }
    [Serializable] public class StudioSeat
    {
        public string member = "", outfit = "sullivan", instrument = "", pose = "Standing", face = "", clip = ""; public bool on = true; public float moment = .3f, turn;
        public List<StudioPick> extras = new List<StudioPick>(), textures = new List<StudioPick>();
    }
    [Serializable] public class StudioSet
    {
        public List<StudioSeat> seats = new List<StudioSeat>(); public bool same = true, clear; public Color back = new Color(.45f, .47f, .5f); public float gap = 1, sun = 27, height = 38, bright = 1;
        public int frame, size = 1; public float yaw, pitch = 1.5f, zoom = 1; public Vector2 pan;
    }

    // one Beatle in the studio. He's posed, then frozen into plain meshes: Unity skins only once per editor frame
    class Sitter
    {
        public string member; public Manifest man; public GameObject go, frozen; public Dictionary<string, AnimationClip> clips; public List<KeyValuePair<Transform, Vector3[]>> rest; public readonly List<UnityEngine.Object> junk = new List<UnityEngine.Object>();
        public readonly List<KeyValuePair<string, string>> parts = new List<KeyValuePair<string, string>>();           // what he has on now: key -> what to call it
        public void Thaw() { if (frozen) UnityEngine.Object.DestroyImmediate(frozen); foreach (var j in junk) if (j) UnityEngine.Object.DestroyImmediate(j); junk.Clear(); parts.Clear(); }
    }

    public class Studio : IDisposable
    {
        static readonly string[,] Moves = { { "Wave", "proxy_stand_wave" }, { "Clap", "proxy_stand_clap" }, { "Point", "proxy_stand_point" }, { "Cheer", "proxy_stand_cheer" }, { "Dance", "proxy_dance" }, { "Sit", "proxy_sit" } };
        public const string Own = "My own animation", AtKit = "Sitting at the drums";
        readonly Scene scene; readonly Camera cam; readonly Light key, fill, rim; readonly Dictionary<string, Sitter> sitters = new Dictionary<string, Sitter>();
        readonly Dictionary<string, KeyValuePair<DateTime, Texture2D>> files = new Dictionary<string, KeyValuePair<DateTime, Texture2D>>();

        public Studio()
        {
            scene = EditorSceneManager.NewPreviewScene(); Func<string, GameObject> add = n => { var g = new GameObject(n); SceneManager.MoveGameObjectToScene(g, scene); return g; };
            cam = add("Camera").AddComponent<Camera>(); cam.scene = scene; cam.enabled = false; cam.cameraType = CameraType.Preview; cam.clearFlags = CameraClearFlags.SolidColor; cam.allowHDR = false; cam.renderingPath = RenderingPath.Forward; cam.nearClipPlane = .1f; cam.farClipPlane = 60;
            Func<string, Color, Light> lamp = (n, c) => { var l = add(n).AddComponent<Light>(); l.type = LightType.Directional; l.color = c; return l; };
            key = lamp("Key", new Color(1, .97f, .93f)); key.shadows = LightShadows.Soft; key.shadowStrength = .6f; fill = lamp("Fill", new Color(.82f, .9f, 1)); rim = lamp("Back", Color.white);
        }

        public void Dispose()
        {
            foreach (var s in sitters.Values) s.Thaw(); sitters.Clear(); foreach (var f in files.Values) if (f.Value) UnityEngine.Object.DestroyImmediate(f.Value); files.Clear(); EditorSceneManager.ClosePreviewScene(scene);
        }

        // ------------------------------------------------------------ who there is, and what he can do
        public static string Name(string member) { return Nice(member); }
        public static bool Here(string member) { return Read(member) != null && AssetDatabase.LoadAssetAtPath<GameObject>(Home + "/" + member + "/" + Nice(member) + ".prefab"); }
        public static List<StudioPick> Outfits(string member) { var m = Read(member); return m == null ? new List<StudioPick>() : m.wardrobe.First(c => c.name == "Outfit").options.Select(o => new StudioPick { key = o.name, value = (o.name.StartsWith("dlc_") ? "Custom songs/" : "") + o.label.Replace("/", "-") }).ToList(); }
        public static List<KeyValuePair<string, string[]>> Extras(string member) { var m = Read(member); return m == null ? new List<KeyValuePair<string, string[]>>() : m.wardrobe.Where(c => c.name != "Outfit").Select(c => new KeyValuePair<string, string[]>(c.name, c.options.Select(o => o.label).ToArray())).ToList(); }
        public static List<StudioPick> Instruments(string member) { var m = Read(member); return m == null ? new List<StudioPick>() : m.instruments.Select(i => new StudioPick { key = i.name, value = (i.kind == "drum" ? "Drums/" : i.label.Contains("Bass") || i.name.StartsWith("bass") ? "Basses/" : "Guitars/") + i.label.Replace("/", "-") }).ToList(); }
        public static string[] Faces { get { return Looks.Select(l => l.name).Concat(new[] { "Singing Oh", "Singing Ah" }).ToArray(); } }
        public static List<StudioPick> Poses(string member)
        {
            var l = new List<StudioPick> { new StudioPick { key = "Standing", value = "Standing" } }; for (int i = 0; i < Moves.GetLength(0); i++) if (Proxy(Moves[i, 1])) l.Add(new StudioPick { key = Moves[i, 0], value = Moves[i, 0] });
            var m = Read(member); if (m == null) return l;
            foreach (var n in LoopNames(m.loops)) { var x = m.loops.First(y => y.name == n); l.Add(new StudioPick { key = "Loop " + n, value = (x.kind == "sing" ? "Singing/" : x.kind == "drum" ? "Playing drums/" : "Playing guitar/") + n }); }
            if (m.instruments.Any(i => i.kind == "drum")) l.Add(new StudioPick { key = AtKit, value = AtKit });
            l.Add(new StudioPick { key = Own, value = Own }); return l;
        }
        // what a pose needs in his hands: "guitar", "drum" or ""
        public static string Needs(string member, string pose) { var m = Read(member); if (pose == AtKit) return "drum"; if (m == null || !pose.StartsWith("Loop ")) return ""; var l = m.loops.FirstOrDefault(x => x.name == pose.Substring(5)); return l == null || l.kind == "sing" ? "" : l.kind; }
        public static bool IsKit(string member, string instrument) { var m = Read(member); return m != null && m.instruments.Any(i => i.name == instrument && i.kind == "drum"); }

        static readonly Dictionary<string, AnimationClip> proxies = new Dictionary<string, AnimationClip>();
        static AnimationClip Proxy(string n) { AnimationClip c; if (!proxies.TryGetValue(n, out c) || (object)c != null && !c) proxies[n] = c = FindProxy(n); return c; }
        static AnimationClip FindProxy(string n) { var g = AssetDatabase.FindAssets(n + " t:AnimationClip").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => Path.GetFileNameWithoutExtension(p) == n); return g == null ? null : AssetDatabase.LoadAssetAtPath<AnimationClip>(g); }

        // ------------------------------------------------------------ dressing and posing
        Sitter Sit(string member)
        {
            Sitter s; string dir = Home + "/" + member; if (sitters.TryGetValue(member, out s) && s.go && s.man == Read(member)) return s;
            if (s != null) { s.Thaw(); if (s.go) UnityEngine.Object.DestroyImmediate(s.go); }
            var man = Read(member); var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/" + Nice(member) + ".prefab"); if (man == null || !prefab) return null;
            s = new Sitter { member = member, man = man, go = UnityEngine.Object.Instantiate(prefab), clips = AssetDatabase.LoadAllAssetsAtPath(dir + "/Play/FX.controller").OfType<AnimationClip>().GroupBy(c => c.name).ToDictionary(g => g.Key, g => g.First()) };
            SceneManager.MoveGameObjectToScene(s.go, scene); s.go.transform.position = Vector3.zero; s.go.transform.rotation = Quaternion.identity; s.rest = s.go.GetComponentsInChildren<Transform>(true).Select(t => new KeyValuePair<Transform, Vector3[]>(t, new[] { t.localPosition, t.localEulerAngles, t.localScale })).ToList();
            sitters[member] = s; return s;
        }

        static void Wear(Sitter s, string clip) { AnimationClip c; if (s.clips.TryGetValue(clip, out c)) { Apply(s.go, c); Apply(s.go, c, 0); } }

        void Dress(Sitter s, StudioSeat seat)
        {
            s.Thaw(); var go = s.go; go.SetActive(true); go.transform.position = Vector3.zero; go.transform.rotation = Quaternion.identity; foreach (var r in s.rest) if (r.Key) { r.Key.localPosition = r.Value[0]; r.Key.localEulerAngles = r.Value[1]; r.Key.localScale = r.Value[2]; }
            var body = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).First(x => x.name == "Body"); for (int i = 0; i < body.sharedMesh.blendShapeCount; i++) { var n = body.sharedMesh.GetBlendShapeName(i); if (n.StartsWith("tbrb_") || n.StartsWith("vrc.")) body.SetBlendShapeWeight(i, 0); }
            var suits = s.man.wardrobe.First(c => c.name == "Outfit").options; var suit = suits.FirstOrDefault(o => o.name == seat.outfit) ?? suits.FirstOrDefault(o => o.name == "sullivan") ?? suits[0]; Wear(s, "Wear " + suit.label);
            foreach (var c in s.man.wardrobe.Where(c => c.name != "Outfit"))
            {
                var p = seat.extras.FirstOrDefault(x => x.key == c.name); int a = Auto(c, suit); string what = p != null && p.value != "" && (p.value == "none" || c.options.Any(o => o.label == p.value)) ? p.value : a < 0 ? "none" : c.options[a].label; Wear(s, c.name + " " + what);
            }
            // what he plays. A pose that needs something brings it along
            string needs = Needs(s.member, seat.pose); var loop = seat.pose.StartsWith("Loop ") ? s.man.loops.Where(l => l.name == seat.pose.Substring(5)).ToArray() : new LoopInfo[0]; var inst = s.man.instruments.FirstOrDefault(i => i.name == seat.instrument); bool drum = inst != null && inst.kind == "drum";
            if (needs == "drum" && !drum) { inst = s.man.instruments.FirstOrDefault(i => i.kind == "drum" && (loop.Length == 0 || loop[0].kits == null || loop[0].kits.Length == 0 || loop[0].kits.Contains(i.name))); drum = true; }
            if (needs == "guitar" && (inst == null || drum)) { inst = s.man.instruments.FirstOrDefault(i => i.kind != "drum"); drum = false; }
            if (loop.Length > 0 && loop[0].kind == "sing") inst = null;
            Wear(s, inst != null && !drum ? inst.label : "No guitar"); Wear(s, inst != null && drum ? "Kit " + inst.label : "Kit off");
            // his face
            if (seat.face.StartsWith("Singing ")) { int i = body.sharedMesh.GetBlendShapeIndex(seat.face.EndsWith("Oh") ? "vrc.v_oh" : "vrc.v_aa"); if (i >= 0) body.SetBlendShapeWeight(i, 85); } else if (seat.face != "") Wear(s, "Face " + seat.face);
            // and what he's doing
            AnimationClip clip = null; bool quiet = false;
            if (loop.Length > 0)
            {
                var l = loop.FirstOrDefault(x => inst != null && x.kits != null && x.kits.Contains(inst.name)) ?? loop[0]; clip = Find(Home + "/" + s.member + "/loops.fbx", l.take); float at = seat.moment * l.seconds; if (l.kind == "guitar") Wear(s, "Guitar held still");
                if (clip) { clip.SampleAnimation(go, at); AnimationClip kit; if (l.kind == "drum" && s.clips.TryGetValue(l.take + " kit", out kit)) Apply(go, kit, at); }
            }
            else if (seat.pose == AtKit && inst != null) AtDrums(s, inst.label);
            else if (seat.pose == Own) { clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(AssetDatabase.GUIDToAssetPath(seat.clip)); if (clip) clip.SampleAnimation(go, clip.length * seat.moment); }
            else
            {
                string proxy = "proxy_stand_still"; for (int i = 0; i < Moves.GetLength(0); i++) if (Moves[i, 0] == seat.pose) proxy = Moves[i, 1]; quiet = proxy == "proxy_stand_still"; clip = Proxy(proxy); if (clip) { clip.SampleAnimation(go, clip.length * seat.moment); Hands(go, quiet); }
            }
            Freeze(s, seat); go.SetActive(false);
        }

        // his hips and legs where the kit wants them, his arms easy
        static void AtDrums(Sitter s, string label)
        {
            var still = Proxy("proxy_stand_still"); if (still) { still.SampleAnimation(s.go, 0); Hands(s.go, true); } Wear(s, "Feet on " + label); var k = s.go.transform.Find("Drums/Height/Kit " + label); if (!k) return;
            var kb = k.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First()); var b = s.go.transform.Find("Armature").GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First()); if (!kb.ContainsKey("Pin_Hips")) return;
            b["Hips"].position = kb["Pin_Hips"].position; foreach (var side in new[] { "Left", "Right" }) { b[side + "UpperLeg"].SetPositionAndRotation(kb["Pin_" + side + "UpperLeg"].position, kb["Pin_" + side + "UpperLeg"].rotation); foreach (var part in new[] { "LowerLeg", "Foot", "Toes" }) b[side + part].rotation = kb["Pin_" + side + part].rotation; }
        }

        // VRChat's own poses leave his hands like claws
        static void Hands(GameObject go, bool chin)
        {
            var an = go.GetComponent<Animator>(); if (!an || !an.avatar) return;
            using (var ph = new HumanPoseHandler(an.avatar, go.transform))
            {
                var hp = new HumanPose(); ph.GetHumanPose(ref hp); var mn = HumanTrait.MuscleName;
                for (int q = 0; q < mn.Length; q++)
                {
                    string k = mn[q]; if (k.Contains("Stretched")) hp.muscles[q] = k.Contains("Thumb 1") ? -.55f : k.Contains("Thumb") ? .55f : k.Contains("Index") ? .48f : k.Contains("Middle") ? .36f : k.Contains("Ring") ? .28f : .22f; if (k.Contains("Spread")) hp.muscles[q] = k.Contains("Thumb") ? .95f : -.45f;
                    if (!chin) continue; if (k.Contains("Forearm Twist")) hp.muscles[q] += .1f; if (k == "Head Nod Down-Up") hp.muscles[q] -= .16f; if (k == "Neck Nod Down-Up") hp.muscles[q] -= .05f;
                }
                ph.SetHumanPose(ref hp);
            }
        }

        static readonly string[] Words = { "torso", "jacket", "coat", "shirt", "vest", "pant", "shoe", "boot", "hat", "tie", "belt" };
        // torso_sul03_mat, g_torso_sul03 and r_torso_sul are all "torso": one picture can dress all four
        static string KindOf(string material, string piece, string member, ICollection<string> taken)
        {
            string n = material.ToLower(), k = piece.StartsWith("Outfit_") ? Words.FirstOrDefault(n.Contains) : null; if (k == null) return member + ":" + material; string key = k; for (int i = 2; taken.Contains(key); i++) key = k + " " + i; return key;
        }

        static bool Folded(Mesh me, Vector3[] vs, int part) { var t = me.GetTriangles(part); float a = 0; int step = Mathf.Max(3, t.Length / 3 / 80 * 3); for (int i = 0; i + 2 < t.Length; i += step) a += Vector3.Cross(vs[t[i + 1]] - vs[t[i]], vs[t[i + 2]] - vs[t[i]]).sqrMagnitude; return a < 1e-11f; }

        void Freeze(Sitter s, StudioSeat seat)
        {
            s.frozen = new GameObject(s.member + " frozen"); SceneManager.MoveGameObjectToScene(s.frozen, s.go.scene); var keys = new Dictionary<Material, string>(); var made = new Dictionary<Material, Material>();
            foreach (var r in s.go.GetComponentsInChildren<Renderer>(false).Where(r => r.enabled))
            {
                var sk = r as SkinnedMeshRenderer; Mesh me; var mf = r.GetComponent<MeshFilter>(); if (sk) { if (!sk.sharedMesh) continue; me = new Mesh(); sk.BakeMesh(me, true); s.junk.Add(me); } else if (r is MeshRenderer && mf && mf.sharedMesh) me = mf.sharedMesh; else continue;
                var c = new GameObject(r.name); c.transform.SetParent(s.frozen.transform, false); c.transform.SetPositionAndRotation(r.transform.position, r.transform.rotation); c.transform.localScale = r.transform.lossyScale; c.AddComponent<MeshFilter>().sharedMesh = me; var mr = c.AddComponent<MeshRenderer>(); mr.shadowCastingMode = r.shadowCastingMode;
                int part = -1; Vector3[] vs = null;
                mr.sharedMaterials = r.sharedMaterials.Select(m =>
                {
                    part++; if (!m || !m.HasProperty("_MainTex")) return m; if (sk && r.name == "Body" && part < me.subMeshCount) { if (vs == null) vs = me.vertices; if (Folded(me, vs, part)) return m; } string k; if (!keys.TryGetValue(m, out k)) { k = KindOf(m.name, r.name, s.member, keys.Values); keys[m] = k; s.parts.Add(new KeyValuePair<string, string>(k, k.Contains(":") ? r.name.Replace("_", " ") + " · " + m.name : char.ToUpper(k[0]) + k.Substring(1).Replace("ant", "ants").Replace("hoe", "hoes").Replace("oot", "oots"))); }
                    var p = seat.textures.FirstOrDefault(x => x.key == k && x.value != ""); var t = p == null ? null : Picture(p.value); if (!t) return m; Material own; if (!made.TryGetValue(m, out own)) { own = new Material(m); own.SetTexture("_MainTex", t); made[m] = own; s.junk.Add(own); } return own;
                }).ToArray();
            }
        }

        // straight from the file, so nothing is squeezed by Unity's import settings, and read again when you save it
        public Texture2D Picture(string path)
        {
            if (string.IsNullOrEmpty(path)) return null; string full = Path.GetFullPath(path), ext = Path.GetExtension(path).ToLower(); if (!File.Exists(full)) return null;
            if (ext != ".png" && ext != ".jpg" && ext != ".jpeg") return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            var time = File.GetLastWriteTimeUtc(full); KeyValuePair<DateTime, Texture2D> h; if (files.TryGetValue(full, out h) && h.Key == time && h.Value) return h.Value;
            byte[] data; try { data = File.ReadAllBytes(full); } catch (IOException) { return h.Value; }                       // still being saved
            if (h.Value) UnityEngine.Object.DestroyImmediate(h.Value); var t = new Texture2D(2, 2, TextureFormat.RGBA32, true, false) { anisoLevel = 16, filterMode = FilterMode.Trilinear, hideFlags = HideFlags.HideAndDontSave }; t.LoadImage(data); files[full] = new KeyValuePair<DateTime, Texture2D>(time, t); return t;
        }
        public bool Changed() { return files.Any(f => File.Exists(f.Key) && File.GetLastWriteTimeUtc(f.Key) != f.Value.Key); }

        public List<KeyValuePair<string, string>> Parts(string member) { Sitter s; return sitters.TryGetValue(member, out s) ? s.parts : new List<KeyValuePair<string, string>>(); }

        static StudioSeat As(StudioSet set, StudioSeat seat)
        {
            var first = set.seats.FirstOrDefault(x => x.on && Here(x.member)); if (!set.same || first == null || first == seat) return seat;
            // the clothes and your pictures on them are everybody's. What he holds, does and how he looks is his own
            return new StudioSeat { member = seat.member, outfit = first.outfit, instrument = seat.instrument, pose = seat.pose, face = seat.face, clip = seat.clip, on = true, moment = seat.moment, turn = seat.turn, extras = seat.extras, textures = first.textures.Where(t => !t.key.Contains(":")).Concat(seat.textures.Where(t => t.key.Contains(":"))).ToList() };
        }

        // everybody in his place, John on the left
        public void Set(StudioSet set)
        {
            var on = set.seats.Where(x => x.on && Here(x.member)).ToList(); foreach (var s in sitters.Values.Where(s => on.All(x => x.member != s.member))) { s.Thaw(); if (s.go) s.go.SetActive(false); }
            Func<StudioSeat, string> holds = x => { string n = Needs(x.member, x.pose); return n != "" ? n : x.pose.StartsWith("Loop ") || x.instrument == "" ? "" : IsKit(x.member, x.instrument) ? "drum" : "guitar"; };
            var wide = on.Select(x => { string h = holds(x); return (h == "drum" ? 1.75f : h == "guitar" ? 1.32f : x.pose == "Standing" ? .74f : 1) * set.gap; }).ToArray(); float left = wide.Sum() / 2;
            for (int i = 0; i < on.Count; i++)
            {
                var s = Sit(on[i].member); if (s == null) continue; Dress(s, As(set, on[i])); float x = left - wide[i] / 2; left -= wide[i]; if (on.Count == 1) x = 0; bool behind = on.Count > 1 && holds(on[i]) == "drum";
                s.frozen.transform.position = new Vector3(x, 0, behind ? -1.1f : 0); s.frozen.transform.rotation = Quaternion.Euler(0, on[i].turn - x * 8, 0);
            }
        }

        // ------------------------------------------------------------ the camera
        void Aim(StudioSet set, float aspect)
        {
            cam.fieldOfView = 17; var rs = sitters.Values.Where(s => s.frozen).SelectMany(s => s.frozen.GetComponentsInChildren<Renderer>()).ToArray(); var b = rs.Length == 0 ? new Bounds(Vector3.up * .9f, new Vector3(1, 1.8f, .5f)) : rs[0].bounds; foreach (var r in rs) b.Encapsulate(r.bounds);
            if (set.frame > 0) { float top = b.max.y, h = set.frame == 1 ? .95f : .42f; b.SetMinMax(new Vector3(b.min.x, top - h, b.min.z), new Vector3(b.max.x, top, b.max.z)); if (set.frame == 2) b.extents = new Vector3(Mathf.Max(.2f, b.extents.x - .28f), b.extents.y, b.extents.z); }
            var turn = Quaternion.Euler(-set.pitch, set.yaw, 0); float tan = Mathf.Tan(cam.fieldOfView * Mathf.Deg2Rad / 2), side = Mathf.Abs(Mathf.Cos(set.yaw * Mathf.Deg2Rad)) * b.extents.x + Mathf.Abs(Mathf.Sin(set.yaw * Mathf.Deg2Rad)) * b.extents.z, far = Mathf.Max(b.extents.y / tan, side / (tan * aspect)) * 1.12f * set.zoom + b.extents.z;
            var at = b.center; float seen = far * tan; if (set.frame > 0 && seen > b.extents.y) at.y = b.max.y + seen * .1f - seen;               // more room than needed goes below, not over their heads
            var dir = turn * Vector3.forward; cam.transform.position = at + dir * far; cam.transform.LookAt(at); var off = cam.transform.right * (set.pan.x * far * tan) + cam.transform.up * (set.pan.y * far * tan); cam.transform.position += off;
            key.transform.rotation = Quaternion.Euler(set.height, 180 + set.sun, 0); fill.transform.rotation = Quaternion.Euler(14, 180 + set.sun - 72, 0); rim.transform.rotation = Quaternion.Euler(30, set.sun - 7, 0); key.intensity = .95f * set.bright; fill.intensity = .42f * set.bright; rim.intensity = .55f * set.bright;
        }

        // best settings while a picture is taken, and then everything the way the project had it
        // (the texture settings only for the real picture: changing them makes Unity send every texture to the graphics card again)
        static void Best(Action a, bool textures = true)
        {
            float d = QualitySettings.shadowDistance; var r = QualitySettings.shadowResolution; int c = QualitySettings.shadowCascades, m = QualitySettings.globalTextureMipmapLimit, p = QualitySettings.pixelLightCount; var an = QualitySettings.anisotropicFiltering; var sm = QualitySettings.streamingMipmapsActive; var sh = QualitySettings.shadows;
            try { QualitySettings.shadows = ShadowQuality.All; QualitySettings.shadowDistance = 25; QualitySettings.shadowResolution = ShadowResolution.VeryHigh; QualitySettings.shadowCascades = 1; QualitySettings.pixelLightCount = 4; if (textures) { QualitySettings.globalTextureMipmapLimit = 0; QualitySettings.anisotropicFiltering = AnisotropicFiltering.ForceEnable; QualitySettings.streamingMipmapsActive = false; } a(); }
            finally { QualitySettings.shadows = sh; QualitySettings.shadowDistance = d; QualitySettings.shadowResolution = r; QualitySettings.shadowCascades = c; QualitySettings.pixelLightCount = p; if (textures) { QualitySettings.globalTextureMipmapLimit = m; QualitySettings.anisotropicFiltering = an; QualitySettings.streamingMipmapsActive = sm; } }
        }

        public void Preview(StudioSet set, RenderTexture to) { cam.aspect = (float)to.width / to.height; cam.ResetProjectionMatrix(); Aim(set, cam.aspect); cam.backgroundColor = set.back; cam.targetTexture = to; Best(() => cam.Render(), false); cam.targetTexture = null; }

        // twice as wide and high as asked, in tiles a small graphics card can hold, and every four pixels become one
        Color32[] Shoot(int w, int h, Color back)
        {
            const int Tile = 1024; var all = new Color32[w * h]; cam.backgroundColor = back; cam.ResetProjectionMatrix(); cam.aspect = (float)w / h; var full = cam.projectionMatrix; var big = new RenderTexture(Tile * 2, Tile * 2, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 }; var small = new RenderTexture(Tile, Tile, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var t = new Texture2D(Tile, Tile, TextureFormat.RGBA32, false); var was = RenderTexture.active;
            try
            {
                for (int y = 0; y < h; y += Tile) for (int x = 0; x < w; x += Tile)
                {
                    float sx = (float)w / Tile, sy = (float)h / Tile; var crop = Matrix4x4.identity; crop.m00 = sx; crop.m11 = sy; crop.m03 = sx - 1 - 2f * x / Tile; crop.m13 = sy - 1 - 2f * y / Tile; cam.projectionMatrix = crop * full; cam.targetTexture = big; cam.Render(); Graphics.Blit(big, small); RenderTexture.active = small; t.ReadPixels(new Rect(0, 0, Tile, Tile), 0, 0); var px = t.GetPixels32();
                    for (int j = 0; j < Mathf.Min(Tile, h - y); j++) Array.Copy(px, j * Tile, all, (y + j) * w + x, Mathf.Min(Tile, w - x));
                }
            }
            finally { RenderTexture.active = was; cam.targetTexture = null; cam.ResetProjectionMatrix(); UnityEngine.Object.DestroyImmediate(big); UnityEngine.Object.DestroyImmediate(small); UnityEngine.Object.DestroyImmediate(t); }
            return all;
        }

        public void Take(StudioSet set, int w, int h, string file)
        {
            cam.ResetProjectionMatrix(); cam.aspect = (float)w / h; Aim(set, cam.aspect); Color32[] px = null;
            Best(() =>
            {
                if (!set.clear) { px = Shoot(w, h, set.back); for (int i = 0; i < px.Length; i++) px[i].a = 255; return; }
                // see-through: once on black and once on white. What changes is background
                var k = Shoot(w, h, Color.black); var wh = Shoot(w, h, Color.white); var lin = Enumerable.Range(0, 256).Select(i => Mathf.GammaToLinearSpace(i / 255f)).ToArray(); px = k;
                for (int i = 0; i < k.Length; i++) { float a = Mathf.Clamp01(1 - (lin[wh[i].g] - lin[k[i].g])); if (a > .998f) { k[i].a = 255; continue; } if (a < .002f) { k[i] = new Color32(0, 0, 0, 0); continue; } k[i] = new Color(Mathf.LinearToGammaSpace(Mathf.Min(1, lin[k[i].r] / a)), Mathf.LinearToGammaSpace(Mathf.Min(1, lin[k[i].g] / a)), Mathf.LinearToGammaSpace(Mathf.Min(1, lin[k[i].b] / a)), a); }
            });
            var o = new Texture2D(w, h, TextureFormat.RGBA32, false); o.SetPixels32(px); Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(file))); File.WriteAllBytes(file, o.EncodeToPNG()); UnityEngine.Object.DestroyImmediate(o);
        }
    }
}

// -------------------------------------------------------------------- the window
public class TBRBStudio : EditorWindow
{
    static readonly string[] Members = { "john", "paul", "george", "ringo" }, Frames = { "Full body", "Waist up", "Faces" }, Sizes = { "1920 x 1080", "3840 x 2560 (4K)", "3840 x 2160 (4K wide)", "2160 x 3840 (4K tall)", "4096 x 4096 (square)", "7680 x 5120 (8K, slow)" };
    static readonly int[,] Pixels = { { 1920, 1080 }, { 3840, 2560 }, { 3840, 2160 }, { 2160, 3840 }, { 4096, 4096 }, { 7680, 5120 } };
    TBRBAvatarBuilder.StudioSet set; TBRBAvatarBuilder.Studio studio; RenderTexture shot; Vector2 scroll; int who; bool dress = true, look = true, more; double check; string said = "";

    [MenuItem("TBRB/Photo Studio")] static void Open() { var w = GetWindow<TBRBStudio>("Photo Studio"); w.minSize = new Vector2(860, 560); }

    static string File_ { get { return Path.GetFullPath(TBRBAvatarBuilder.Home) + "/_work~/studio.json"; } }
    static string Folder { get { return Path.GetDirectoryName(Application.dataPath).Replace('\\', '/') + "/TBRB Renders"; } }

    void OnEnable()
    {
        try { set = JsonUtility.FromJson<TBRBAvatarBuilder.StudioSet>(File.ReadAllText(File_)); } catch { } if (set == null) set = new TBRBAvatarBuilder.StudioSet();
        foreach (var m in Members) if (set.seats.All(s => s.member != m)) set.seats.Add(new TBRBAvatarBuilder.StudioSeat { member = m }); set.seats = Members.Select(m => set.seats.First(s => s.member == m)).ToList(); dress = look = true;
    }
    void OnDisable() { Store(); if (studio != null) studio.Dispose(); studio = null; if (shot) DestroyImmediate(shot); }
    void Store() { try { Directory.CreateDirectory(Path.GetDirectoryName(File_)); File.WriteAllText(File_, JsonUtility.ToJson(set, true)); } catch { } }
    void OnInspectorUpdate() { if (studio == null || EditorApplication.timeSinceStartup < check) return; check = EditorApplication.timeSinceStartup + 1; if (studio.Changed()) { dress = true; Repaint(); } }

    // what there is to choose from, looked up once: the window redraws all the time. Coming back to the window looks again
    readonly Dictionary<string, object> known = new Dictionary<string, object>();
    T Know<T>(string key, Func<T> find) { object o; if (!known.TryGetValue(key, out o)) known[key] = o = find(); return (T)o; }
    void OnFocus() { known.Clear(); }
    bool Here(string m) { return Know("here " + m, () => TBRBAvatarBuilder.Studio.Here(m)); }
    List<TBRBAvatarBuilder.StudioPick> Outfits(string m) { return Know("outfits " + m, () => TBRBAvatarBuilder.Studio.Outfits(m)); }
    List<TBRBAvatarBuilder.StudioPick> Instruments(string m) { return Know("instruments " + m, () => TBRBAvatarBuilder.Studio.Instruments(m)); }
    List<TBRBAvatarBuilder.StudioPick> Poses(string m) { return Know("poses " + m, () => TBRBAvatarBuilder.Studio.Poses(m)); }
    List<KeyValuePair<string, string[]>> Extras(string m) { return Know("extras " + m, () => TBRBAvatarBuilder.Studio.Extras(m)); }
    string Needs(string m, string pose) { return Know("needs " + m + pose, () => TBRBAvatarBuilder.Studio.Needs(m, pose)); }
    bool IsKit(string m, string i) { return Know("kit " + m + i, () => TBRBAvatarBuilder.Studio.IsKit(m, i)); }

    // ------------------------------------------------ small things
    static string Pop(string label, string now, List<TBRBAvatarBuilder.StudioPick> from, string none = null)
    {
        var l = from.ToList(); if (none != null) l.Insert(0, new TBRBAvatarBuilder.StudioPick { key = "", value = none }); int i = l.FindIndex(x => x.key == now); int n = EditorGUILayout.Popup(label, Mathf.Max(0, i), l.Select(x => x.value).ToArray()); return n == i || l.Count == 0 ? now : l[n].key;
    }
    static List<TBRBAvatarBuilder.StudioPick> List(IEnumerable<string> s) { return s.Select(x => new TBRBAvatarBuilder.StudioPick { key = x, value = x.Replace("/", "-") }).ToList(); }

    void TextureRow(TBRBAvatarBuilder.StudioSeat seat, string key, string label)
    {
        var p = seat.textures.FirstOrDefault(x => x.key == key); string now = p == null ? "" : p.value, next = now; var row = EditorGUILayout.BeginHorizontal();
        EditorGUILayout.LabelField(new GUIContent(label, label), GUILayout.Width(118)); GUILayout.Label(now == "" ? "the game's (drop a picture here)" : Path.GetFileName(now) + (File.Exists(now) ? "" : "  (missing)"), now == "" ? EditorStyles.centeredGreyMiniLabel : EditorStyles.miniLabel, GUILayout.ExpandWidth(true), GUILayout.MinWidth(60));
        if (GUILayout.Button("File...", EditorStyles.miniButton, GUILayout.Width(44))) { string f = EditorUtility.OpenFilePanel("Picture for " + label, now == "" ? "" : Path.GetDirectoryName(now), "png,jpg,jpeg"); if (f != "") next = f; }
        using (new EditorGUI.DisabledScope(now == "")) if (GUILayout.Button("x", EditorStyles.miniButton, GUILayout.Width(18))) next = "";
        EditorGUILayout.EndHorizontal(); var e = Event.current;
        if (row.Contains(e.mousePosition) && (e.type == EventType.DragUpdated || e.type == EventType.DragPerform) && DragAndDrop.paths.Length > 0) { DragAndDrop.visualMode = DragAndDropVisualMode.Copy; if (e.type == EventType.DragPerform) { DragAndDrop.AcceptDrag(); next = DragAndDrop.paths[0].Replace('\\', '/'); } e.Use(); }
        if (next == now) return; if (p == null) seat.textures.Add(p = new TBRBAvatarBuilder.StudioPick { key = key }); p.value = next; dress = true;
    }

    // ------------------------------------------------ the window itself
    void OnGUI()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) { EditorGUILayout.HelpBox("The studio is closed in Play mode.", MessageType.Info); return; }
        EditorGUILayout.BeginHorizontal(); EditorGUILayout.BeginVertical(GUILayout.Width(372)); scroll = EditorGUILayout.BeginScrollView(scroll); EditorGUIUtility.labelWidth = 118; EditorGUI.BeginChangeCheck();
        GUILayout.Label("Who's in the picture", EditorStyles.boldLabel); EditorGUILayout.BeginHorizontal();
        foreach (var s in set.seats) using (new EditorGUI.DisabledScope(!Here(s.member))) s.on = GUILayout.Toggle(s.on && Here(s.member), TBRBAvatarBuilder.Studio.Name(s.member), "Button");
        EditorGUILayout.EndHorizontal(); var on = set.seats.Where(s => s.on && Here(s.member)).ToList(); if (EditorGUI.EndChangeCheck()) { dress = true; }
        if (on.Count == 0) { EditorGUILayout.HelpBox("Pick at least one. If they're all grey, make them in TBRB > Beatle Maker first.", MessageType.Info); EditorGUILayout.EndScrollView(); EditorGUILayout.EndVertical(); EditorGUILayout.EndHorizontal(); return; }

        EditorGUI.BeginChangeCheck(); if (on.Count > 1) set.same = EditorGUILayout.ToggleLeft("Same clothes and textures for everybody", set.same); var first = on[0];
        EditorGUILayout.Space(4); who = Mathf.Clamp(who, 0, on.Count - 1); if (on.Count > 1) { int n = GUILayout.Toolbar(who, on.Select(s => TBRBAvatarBuilder.Studio.Name(s.member)).ToArray()); if (n != who) { who = n; GUI.FocusControl(null); } } var me = on[who]; var clothes = set.same ? first : me; string he = TBRBAvatarBuilder.Studio.Name(me.member);

        GUILayout.Label(on.Count > 1 && set.same ? "Clothes (everybody)" : "Clothes", EditorStyles.boldLabel); clothes.outfit = Pop("Outfit", clothes.outfit, Outfits(clothes.member));
        foreach (var k in (studio == null ? new List<KeyValuePair<string, string>>() : studio.Parts(clothes.member)).Where(k => !k.Key.Contains(":"))) TextureRow(clothes, k.Key, k.Value);
        EditorGUILayout.LabelField("Save your picture again and it updates here by itself. More custom song clothes: TBRB > Beatle Maker.", EditorStyles.wordWrappedMiniLabel);

        EditorGUILayout.Space(4); GUILayout.Label(he, EditorStyles.boldLabel); var poses = Poses(me.member); string pose = Pop("Doing", poses.Any(p => p.key == me.pose) ? me.pose : "Standing", poses);
        string inst = Pop("Instrument", me.instrument, Instruments(me.member), Needs(me.member, pose) == "" ? "None" : "His usual one");
        // picking a guitar means playing it, putting it away means not playing
        string needs = Needs(me.member, pose);
        if (inst != me.instrument) { string kind = inst == "" ? "" : IsKit(me.member, inst) ? "drum" : "guitar"; if (kind != needs) { var fit = poses.FirstOrDefault(p => p.key.StartsWith("Loop ") && Needs(me.member, p.key) == kind) ?? (kind == "drum" ? poses.FirstOrDefault(p => p.key == TBRBAvatarBuilder.Studio.AtKit) : null); pose = kind == "" || fit == null ? "Standing" : fit.key; } }
        else if (pose != me.pose && needs == "") inst = "";
        me.instrument = inst; me.pose = pose; if (me.pose == TBRBAvatarBuilder.Studio.Own) { var c = AssetDatabase.LoadAssetAtPath<AnimationClip>(AssetDatabase.GUIDToAssetPath(me.clip)); var c2 = (AnimationClip)EditorGUILayout.ObjectField("Animation", c, typeof(AnimationClip), false); if (c2 != c) me.clip = c2 ? AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(c2)) : ""; }
        if (me.pose != TBRBAvatarBuilder.Studio.AtKit) me.moment = EditorGUILayout.Slider(new GUIContent("Moment", "Which moment of the animation"), me.moment, 0, 1); me.turn = EditorGUILayout.Slider("Turn him", me.turn, -180, 180); me.face = Pop("Face", me.face, List(TBRBAvatarBuilder.Studio.Faces), "Resting");
        more = EditorGUILayout.Foldout(more, "Hair, hats, and textures of everything else", true);
        if (more)
        {
            foreach (var c in Extras(me.member)) { var p = me.extras.FirstOrDefault(x => x.key == c.Key); string now = p == null ? "" : p.value, next = Pop(c.Key, now, List(new[] { "none" }.Concat(c.Value)), "Match outfit"); if (next != now) { if (p == null) me.extras.Add(p = new TBRBAvatarBuilder.StudioPick { key = c.Key }); p.value = next; } }
            if (studio != null) foreach (var k in studio.Parts(me.member).Where(k => k.Key.Contains(":"))) TextureRow(me, k.Key, k.Value);
        }
        if (on.Count > 1)
        {
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("All do this", EditorStyles.miniButton)) foreach (var s in on) { s.pose = Poses(s.member).Any(p => p.key == me.pose) ? me.pose : "Standing"; if (Needs(s.member, s.pose) == "") s.instrument = ""; s.moment = me.moment; s.clip = me.clip; }
            if (GUILayout.Button("All just stand", EditorStyles.miniButton)) foreach (var s in on) { s.pose = "Standing"; s.instrument = ""; s.face = ""; s.turn = 0; }
            if (GUILayout.Button("The band plays", EditorStyles.miniButton)) for (int i = 0; i < on.Count; i++) { var all = Poses(on[i].member); var fit = all.FirstOrDefault(p => p.key == (on[i].member == "ringo" ? "Loop Medium Beat" : "Loop Medium")) ?? all.FirstOrDefault(p => Needs(on[i].member, p.key) != ""); if (fit != null) { on[i].pose = fit.key; on[i].moment = .15f + .2f * i; if (Needs(on[i].member, fit.key) == "drum" != (on[i].instrument != "" && IsKit(on[i].member, on[i].instrument))) on[i].instrument = ""; } }
            EditorGUILayout.EndHorizontal();
        }
        if (on.Count > 1) set.gap = EditorGUILayout.Slider("Space between", set.gap, .6f, 2.5f); if (EditorGUI.EndChangeCheck()) dress = true;

        EditorGUI.BeginChangeCheck(); EditorGUILayout.Space(4); GUILayout.Label("Picture", EditorStyles.boldLabel); int fr = EditorGUILayout.Popup("Framing", set.frame, Frames); if (fr != set.frame) { set.frame = fr; set.zoom = 1; set.pan = Vector2.zero; }
        EditorGUILayout.BeginHorizontal(); EditorGUILayout.PrefixLabel("Look from"); foreach (var v in new[] { new { n = "Front", y = 0f }, new { n = "Left", y = 45f }, new { n = "Right", y = -45f }, new { n = "Back", y = 180f } }) if (GUILayout.Button(v.n, EditorStyles.miniButton)) { set.yaw = v.y; set.pitch = 1.5f; set.zoom = 1; set.pan = Vector2.zero; } EditorGUILayout.EndHorizontal();
        set.clear = EditorGUILayout.Toggle("No background", set.clear); using (new EditorGUI.DisabledScope(set.clear)) set.back = EditorGUILayout.ColorField(new GUIContent("Background"), set.back, true, false, false); set.bright = EditorGUILayout.Slider("Brightness", set.bright, .3f, 1.8f); set.sun = EditorGUILayout.Slider("Light from", set.sun, -180, 180); set.height = EditorGUILayout.Slider("Light height", set.height, 0, 85); set.size = EditorGUILayout.Popup("Size", Mathf.Clamp(set.size, 0, Sizes.Length - 1), Sizes); if (EditorGUI.EndChangeCheck()) look = true;
        EditorGUILayout.EndScrollView(); bool take = GUILayout.Button("Take picture", GUILayout.Height(36)); if (GUILayout.Button("Open the pictures folder", EditorStyles.miniButton)) { Directory.CreateDirectory(Folder); EditorUtility.RevealInFinder(Folder + "/"); } if (said != "") EditorGUILayout.LabelField(said, EditorStyles.wordWrappedMiniLabel); EditorGUILayout.EndVertical();

        var room = GUILayoutUtility.GetRect(100, 10000, 100, 10000); float aspect = (float)Pixels[set.size, 0] / Pixels[set.size, 1]; var view = room; if (room.width / room.height > aspect) { view.width = room.height * aspect; view.x += (room.width - view.width) / 2; } else { view.height = room.width / aspect; view.y += (room.height - view.height) / 2; } EditorGUILayout.EndHorizontal();
        var ev = Event.current; int id = GUIUtility.GetControlID(FocusType.Passive);
        if (ev.type == EventType.MouseDown && view.Contains(ev.mousePosition)) { GUIUtility.hotControl = id; GUI.FocusControl(null); ev.Use(); }
        if (ev.type == EventType.MouseDrag && GUIUtility.hotControl == id) { if (ev.button == 0 && !ev.shift) { set.yaw = Mathf.Repeat(set.yaw + ev.delta.x * .35f + 180, 360) - 180; set.pitch = Mathf.Clamp(set.pitch + ev.delta.y * .25f, -20, 80); } else set.pan += new Vector2(-ev.delta.x, ev.delta.y) * 2 / view.height; look = true; ev.Use(); }
        if (ev.type == EventType.MouseUp && GUIUtility.hotControl == id) { GUIUtility.hotControl = 0; ev.Use(); } if (ev.type == EventType.ScrollWheel && view.Contains(ev.mousePosition)) { set.zoom = Mathf.Clamp(set.zoom * (1 + ev.delta.y * .03f), .12f, 3); look = true; ev.Use(); }
        if (ev.type == EventType.Repaint && view.width > 8)
        {
            if (studio == null) studio = new TBRBAvatarBuilder.Studio(); bool parts = false; if (dress) { dress = false; look = true; parts = true; try { studio.Set(set); } catch (Exception x) { Debug.LogException(x); said = "That didn't work: " + x.Message; } Store(); }
            int w = Mathf.Max(8, Mathf.RoundToInt(view.width * EditorGUIUtility.pixelsPerPoint)), h = Mathf.Max(8, Mathf.RoundToInt(view.height * EditorGUIUtility.pixelsPerPoint)); if (!shot || shot.width != w || shot.height != h) { if (shot) DestroyImmediate(shot); shot = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4, hideFlags = HideFlags.HideAndDontSave }; look = true; }
            if (look) { look = false; var was = RenderTexture.active; studio.Preview(set, shot); RenderTexture.active = was; } GUI.DrawTexture(view, shot, ScaleMode.StretchToFill, false); if (parts) Repaint();
        }
        if (view.Contains(ev.mousePosition) || GUIUtility.hotControl == id) GUI.Label(new Rect(view.x + 8, view.yMax - 22, 420, 18), "Drag: look around.  Scroll: closer.  Shift + drag: move.", EditorStyles.whiteMiniLabel);
        if (look || dress) Repaint(); if (take) { Snap(on, clothes); GUIUtility.ExitGUI(); }
    }

    void Snap(List<TBRBAvatarBuilder.StudioSeat> on, TBRBAvatarBuilder.StudioSeat clothes)
    {
        if (studio == null) return; var suit = Outfits(clothes.member).FirstOrDefault(o => o.key == clothes.outfit); string name = (on.Count == 4 ? "Beatles" : string.Join(" ", on.Select(s => TBRBAvatarBuilder.Studio.Name(s.member)))) + " - " + (suit == null ? "" : suit.value.Split('/').Last()) + " " + DateTime.Now.ToString("yyyy-MM-dd HH-mm-ss"); name = string.Concat(name.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '-' : c)); string file = Folder + "/" + name + ".png";
        try { EditorUtility.DisplayProgressBar("Photo Studio", "Taking the picture", .5f); studio.Set(set); studio.Take(set, Pixels[set.size, 0], Pixels[set.size, 1], file); said = "Saved: " + name + ".png"; } catch (Exception x) { Debug.LogException(x); said = "That didn't work: " + x.Message; } finally { EditorUtility.ClearProgressBar(); } look = true; Repaint();
    }
}
#endif
