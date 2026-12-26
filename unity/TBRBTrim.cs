// What's unticked on a Beatle (TBRBBeatle) comes off the copy VRChat uploads: meshes, materials, menu entries and all.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
#if VRC_SDK_VRCSDK3
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;

// before VRCFury (-10000), so what's gone isn't built by it either
public class TBRBTrimOnBuild : VRC.SDKBase.Editor.BuildPipeline.IVRCSDKPreprocessAvatarCallback
{
    public int callbackOrder { get { return -11000; } }
    public bool OnPreprocessAvatar(GameObject avatar)
    {
        try
        {
            foreach (var b in avatar.GetComponentsInChildren<TBRBBeatle>(true)) TBRBAvatarBuilder.Trim(b);
            return true;
        }
        catch (Exception e) { Debug.LogException(e); Debug.LogError("[TBRB] Couldn't take the unticked things off " + avatar.name + ", so the upload was stopped."); return false; }
    }
}

public static partial class TBRBAvatarBuilder
{
    public class Choice { public string id, label, why = ""; public bool on, extra; internal int cat, index; }
    public class Group { public string name; public List<Choice> items = new List<Choice>(); }

    static readonly Dictionary<string, KeyValuePair<DateTime, Manifest>> read = new Dictionary<string, KeyValuePair<DateTime, Manifest>>();
    static Manifest Read(string member)
    {
        string f = Path.GetFullPath(Home + "/" + member + "/manifest.json"); if (member == "" || !File.Exists(f)) return null;
        var t = File.GetLastWriteTimeUtc(f); KeyValuePair<DateTime, Manifest> h;
        if (read.TryGetValue(member, out h) && h.Key == t) return h.Value;
        var m = JsonUtility.FromJson<Manifest>(File.ReadAllText(f)); foreach (var i in m.instruments) i.label = InstName(i.name); if (m.loops == null) m.loops = new LoopInfo[0];
        read[member] = new KeyValuePair<DateTime, Manifest>(t, m);
        return m;
    }

    static bool HasSuit(TBRBBeatle b, Option s) { return !b.off.Contains("Outfit/" + s.name); }
    static int Auto(Category c, Option suit) { var p = suit.auto == null ? null : suit.auto.FirstOrDefault(x => x.category == c.name); return p == null ? -1 : p.option; }

    static bool With(Category c, int i, Option suit) { return Auto(c, suit) == i || c.options[i].of != null && c.options[i].of.Contains(suit.name); }

    public static List<Group> Choices(TBRBBeatle b)
    {
        var man = Read(b.member); if (man == null) return null;
        var all = new List<Group>(); var suits = man.wardrobe.First(c => c.name == "Outfit").options;
        for (int c = 0; c < man.wardrobe.Length; c++)
        {
            var cat = man.wardrobe[c]; bool isSuit = cat.name == "Outfit"; var g = new Group { name = isSuit ? "Outfits" : cat.name };
            for (int i = 0; i < cat.options.Length; i++)
            {
                string id = cat.name + "/" + (isSuit ? cat.options[i].name : cat.options[i].label); var x = new Choice { id = id, label = cat.options[i].label, cat = c, index = i, extra = !isSuit };
                if (isSuit) x.on = !b.off.Contains(id);
                else
                {
                    var with = suits.Where(s => With(cat, i, s)).ToArray();
                    x.on = !b.off.Contains(id) && (with.Length == 0 || with.Any(s => HasSuit(b, s)) || b.keep.Contains(id));
                    x.why = with.Length == 0 ? "" : "Comes with " + string.Join(", ", with.Select(s => s.label));
                }
                g.items.Add(x);
            }
            all.Add(g);
        }
        Action<string, IEnumerable<Inst>, string> add = (name, list, pre) =>
        {
            var g = new Group { name = name }; foreach (var i in list) g.items.Add(new Choice { id = pre + i.name, label = i.label, on = !b.off.Contains(pre + i.name), cat = -1 });
            if (g.items.Count > 0) all.Add(g);
        };
        add("Guitars", man.instruments.Where(i => i.kind != "drum"), "Inst/"); add("Drums", man.instruments.Where(i => i.kind == "drum"), "Inst/");
        foreach (var k in man.props.GroupBy(p => p.kind)) add(k.Key, k, "Prop/");
        return all;
    }

    public static void Tick(TBRBBeatle b, Choice c, bool on)
    {
        if (on) { b.off.Remove(c.id); if (c.extra && !b.keep.Contains(c.id)) b.keep.Add(c.id); }
        else
        {
            b.keep.Remove(c.id);
            var man = Read(b.member);
            if (c.id.StartsWith("Outfit/") && man.wardrobe.First(x => x.name == "Outfit").options.Count(s => HasSuit(b, s)) < 2) return;      // he keeps something on
            if (!b.off.Contains(c.id)) b.off.Add(c.id);
        }
    }

    static int Start(TBRBBeatle b, Option[] suits) { int f = First(suits); return HasSuit(b, suits[f]) ? f : Mathf.Max(0, Array.FindIndex(suits, s => HasSuit(b, s))); }

    // what he wears before anyone touches the menu
    public static void Dress(TBRBBeatle b)
    {
        var man = Read(b.member); if (man == null) return;
        var suits = man.wardrobe.First(c => c.name == "Outfit").options; var suit = suits[Start(b, suits)];
        var by = b.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
        foreach (var c in man.wardrobe)
        {
            string[] on = c.name == "Outfit" ? suit.pieces : Auto(c, suit) < 0 || !Kept(b, c, Auto(c, suit), suits) ? new string[0] : c.options[Auto(c, suit)].pieces;
            foreach (var p in c.options.SelectMany(o => o.pieces).Distinct())
            {
                if (!p.StartsWith("hide_")) { if (by.ContainsKey(p)) by[p].gameObject.SetActive(on.Contains(p)); continue; }
                var body = by["Body"].GetComponent<SkinnedMeshRenderer>(); int i = body.sharedMesh.GetBlendShapeIndex(p); if (i >= 0) body.SetBlendShapeWeight(i, on.Contains(p) ? 0 : 100);
            }
        }
    }

    static bool Kept(TBRBBeatle b, Category c, int i, Option[] suits)
    {
        string id = c.name + "/" + c.options[i].label; if (b.off.Contains(id)) return false;
        var with = suits.Where(s => With(c, i, s)).ToArray();
        return with.Length == 0 || with.Any(s => HasSuit(b, s)) || b.keep.Contains(id);
    }

    public static string Trim(TBRBBeatle b)
    {
        var man = Read(b.member); var go = b.gameObject;
        if (man == null || b.off.Count == 0) { UnityEngine.Object.DestroyImmediate(b); return "everything stays on"; }
        var suits = man.wardrobe.First(c => c.name == "Outfit").options; var value = Values(suits); int first = First(suits), start = Start(b, suits);
        Dress(b);
        var by = go.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
        var gone = new HashSet<string>(); var said = new List<string>();                                     // menu entries: parameter=value
        Action<string, int> menuOff = (p, v) => gone.Add(p + "=" + v);

        // clothes, hair and so on. A piece stays if anything that's left wears it
        var lose = new HashSet<string>(); var stay = new HashSet<string>();
        for (int i = 0; i < suits.Length; i++) { bool k = HasSuit(b, suits[i]); foreach (var p in suits[i].pieces) (k ? stay : lose).Add(p); if (!k) menuOff(P + "Outfit", value[i]); }
        foreach (var c in man.wardrobe.Where(c => c.name != "Outfit"))
        {
            string prm = P + c.name.Replace(" ", "").Replace("&", "And");
            for (int i = 0; i < c.options.Length; i++) { bool k = Kept(b, c, i, suits); foreach (var p in c.options[i].pieces) (k ? stay : lose).Add(p); if (!k) menuOff(prm, i + 2); }
        }
        lose.ExceptWith(stay);
        foreach (var p in lose) if (!p.StartsWith("hide_") && by.ContainsKey(p)) UnityEngine.Object.DestroyImmediate(by[p].gameObject);
        said.Add(suits.Count(s => !HasSuit(b, s)) + " outfits");

        // instruments
        var guitars = man.instruments.Where(i => i.kind != "drum").ToArray(); var kits = man.instruments.Where(i => HasTakes(i.part)).ToArray();
        Func<Inst, bool> has = i => !b.off.Contains("Inst/" + i.name);
        int g0 = Array.FindIndex(guitars, i => has(i)), d0 = Array.FindIndex(kits, i => has(i));
        var bone = go.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "Guitar" && t.parent && t.parent.name == "Guitars"); var lift = go.transform.Find("Drums/Height");
        for (int i = 0; i < guitars.Length; i++) if (!has(guitars[i])) { menuOff(P + "Guitar", i + 1); var t = bone ? bone.Find(guitars[i].label) : null; if (t) UnityEngine.Object.DestroyImmediate(t.gameObject); }
        for (int i = 0; i < kits.Length; i++) if (!has(kits[i])) { menuOff(P + "Drums", i + 1); var t = lift ? lift.Find("Kit " + kits[i].label) : null; if (t) UnityEngine.Object.DestroyImmediate(t.gameObject); }
        var noMenu = new HashSet<string>();
        if (guitars.Length > 0 && g0 < 0) { noMenu.Add("Guitars"); if (bone) UnityEngine.Object.DestroyImmediate(bone.parent.gameObject); }
        if (kits.Length > 0 && d0 < 0)
        {
            noMenu.Add("Drums"); var t = go.transform.Find("Drums"); if (t) UnityEngine.Object.DestroyImmediate(t.gameObject);
            foreach (var n in new[] { "Stick Left", "Stick Right" }) if (by.ContainsKey(n) && by[n]) UnityEngine.Object.DestroyImmediate(by[n].gameObject);
        }
        var loops = man.loops.Where(l => l.kind == "sing" || l.kind == "guitar" && guitars.Length > 0 || l.kind == "drum" && kits.Length > 0).ToArray();
        var names = LoopNames(loops);
        foreach (var l in loops) if (l.kind == "guitar" && g0 < 0 || l.kind == "drum" && d0 < 0) menuOff(P + "Play", Array.IndexOf(names, l.name) + 1);
        said.Add(man.instruments.Count(i => !has(i)) + " instruments");

        // mics, amps and desks, with their VRCFury toggles
        var props = go.transform.Find("Props"); int np = 0;
        foreach (var p in man.props.Where(p => b.off.Contains("Prop/" + p.name))) { var t = props ? props.Find(p.label) : null; if (t) { UnityEngine.Object.DestroyImmediate(t.gameObject); np++; } }
        said.Add(np + " props");

        // the menu, parameters and controller he's built with are copies
        var d = go.GetComponent<VRCAvatarDescriptor>(); string dir = Home + "/" + b.member + "/Play/Upload"; if (!AssetDatabase.IsValidFolder(dir)) AssetDatabase.CreateFolder(Home + "/" + b.member + "/Play", "Upload");
        var tri = CutBody(by["Body"].GetComponent<SkinnedMeshRenderer>(), lose, dir + "/Body.asset");
        if (tri > 0) said.Add(tri + " triangles of hair and moustache");
        if (d.expressionsMenu) { string mp = dir + "/Menu.asset"; AssetDatabase.DeleteAsset(mp); var root = Prune(d.expressionsMenu, gone, noMenu, mp, true); d.expressionsMenu = root; }
        if (start != first && d.expressionParameters)
        {
            var ps = UnityEngine.Object.Instantiate(d.expressionParameters); foreach (var p in ps.parameters) if (p.name == P + "Outfit") p.defaultValue = value[start];
            AssetDatabase.DeleteAsset(dir + "/Parameters.asset"); AssetDatabase.CreateAsset(ps, dir + "/Parameters.asset"); d.expressionParameters = ps;
        }
        if (start != first || g0 > 0 || d0 > 0)
        {
            var layers = d.baseAnimationLayers;
            for (int i = 0; i < layers.Length; i++)
            {
                if (layers[i].type != VRCAvatarDescriptor.AnimLayerType.FX || layers[i].animatorController == null) continue;
                string fp = dir + "/FX.controller"; AssetDatabase.DeleteAsset(fp); AssetDatabase.CopyAsset(AssetDatabase.GetAssetPath(layers[i].animatorController), fp);
                var fx = AssetDatabase.LoadAssetAtPath<AnimatorController>(fp); if (fx == null) throw new Exception("his FX controller couldn't be copied");
                if (start != first) Restart(fx, man, suits, value, first, start);
                foreach (var st in fx.layers.Where(l => l.name == "Play for me").SelectMany(l => l.stateMachine.states))
                    foreach (var dr in st.state.behaviours.OfType<VRCAvatarParameterDriver>())
                        foreach (var p in dr.parameters) { if (p.name == P + "Guitar" && p.value == 1 && g0 > 0) p.value = g0 + 1; if (p.name == P + "Drums" && p.value == 1 && d0 > 0) p.value = d0 + 1; }
                EditorUtility.SetDirty(fx); layers[i].animatorController = fx;
            }
            d.baseAnimationLayers = layers;
        }
        AssetDatabase.SaveAssets();
        UnityEngine.Object.DestroyImmediate(b);
        string r = "Left off " + go.name + ": " + string.Join(", ", said); Debug.Log("[TBRB] " + r);
        return r;
    }

    // the outfit at value 0 is gone: value 0 (what a toggle falls back to) now wears the first one that's left
    static void Restart(AnimatorController fx, Manifest man, Option[] suits, int[] value, int first, int start)
    {
        foreach (var l in fx.layers)
        {
            var sm = l.stateMachine;
            if (l.name == "Clothes")
            {
                Func<int, AnimatorState> of = v => sm.anyStateTransitions.First(t => t.conditions.Any(c => c.parameter == P + "Outfit" && (int)c.threshold == v)).destinationState;
                of(0).motion = of(value[start]).motion;
            }
            else if (man.wardrobe.Any(c => c.name == l.name))
            {
                Func<int, AnimatorStateTransition> of = v => sm.anyStateTransitions.FirstOrDefault(t => t.conditions.Any(c => c.parameter == P + "Outfit" && (int)c.threshold == v));
                var a = of(0); var b = of(value[start]); if (a != null && b != null) { a.destinationState = b.destinationState; sm.defaultState = b.destinationState; }
            }
        }
    }

    // a menu without the entries that are gone. Its "More" pages are closed up
    static VRCExpressionsMenu Prune(VRCExpressionsMenu m, HashSet<string> gone, HashSet<string> without, string path, bool root = false)
    {
        var list = new List<VRCExpressionsMenu.Control>(); var page = m;
        while (page != null)
        {
            VRCExpressionsMenu next = null;
            foreach (var c in page.controls)
            {
                if (c.type == VRCExpressionsMenu.Control.ControlType.SubMenu && c.name == "More") { next = c.subMenu; continue; }
                if (c.type == VRCExpressionsMenu.Control.ControlType.SubMenu && root && without.Contains(c.name)) continue;
                if (c.type == VRCExpressionsMenu.Control.ControlType.Toggle && c.parameter != null && gone.Contains(c.parameter.name + "=" + (int)c.value)) continue;
                var n = new VRCExpressionsMenu.Control { name = c.name, icon = c.icon, type = c.type, parameter = c.parameter, value = c.value, style = c.style, subParameters = c.subParameters, labels = c.labels, subMenu = c.subMenu };
                if (c.type == VRCExpressionsMenu.Control.ControlType.SubMenu && c.subMenu != null) { n.subMenu = null; list.Add(n); continue; }
                list.Add(n);
            }
            page = next;
        }
        var made = ScriptableObject.CreateInstance<VRCExpressionsMenu>(); made.name = m.name;
        if (root) AssetDatabase.CreateAsset(made, path); else AssetDatabase.AddObjectToAsset(made, path);
        // the submenus, now there's a file to put them in
        var from = new Dictionary<string, VRCExpressionsMenu>(); for (page = m; page != null; ) { VRCExpressionsMenu next = null; foreach (var c in page.controls) if (c.type == VRCExpressionsMenu.Control.ControlType.SubMenu && c.subMenu) { if (c.name == "More") next = c.subMenu; else from[c.name] = c.subMenu; } page = next; }
        foreach (var c in list.ToArray()) if (c.type == VRCExpressionsMenu.Control.ControlType.SubMenu && from.ContainsKey(c.name)) { c.subMenu = Prune(from[c.name], gone, without, path); if (c.subMenu.controls.All(x => x.name == "Match Outfit" || x.name == "None")) list.Remove(c); }
        var at = made;
        while (list.Count > 8)
        {
            at.controls = list.Take(7).ToList(); list = list.Skip(7).ToList();
            var more = ScriptableObject.CreateInstance<VRCExpressionsMenu>(); more.name = "More"; AssetDatabase.AddObjectToAsset(more, path);
            at.controls.Add(new VRCExpressionsMenu.Control { name = "More", type = VRCExpressionsMenu.Control.ControlType.SubMenu, subMenu = more }); EditorUtility.SetDirty(at); at = more;
        }
        at.controls = list; EditorUtility.SetDirty(at);
        return made;
    }

    // moustaches and some hair are part of Body, because the mouth moves them. Cut out the ones that are gone
    static int CutBody(SkinnedMeshRenderer body, HashSet<string> lose, string path)
    {
        var src = body.sharedMesh; int nv = src.vertexCount; var cut = new bool[nv]; bool any = false;
        var dv = new Vector3[nv]; var dn = new Vector3[nv]; var dt = new Vector3[nv];
        foreach (var p in lose.Where(p => p.StartsWith("hide_")))
        {
            int s = src.GetBlendShapeIndex(p); if (s < 0) continue;
            src.GetBlendShapeFrameVertices(s, src.GetBlendShapeFrameCount(s) - 1, dv, dn, dt);
            for (int i = 0; i < nv; i++) if (dv[i].sqrMagnitude > 1e-9f) { cut[i] = true; any = true; }
        }
        if (!any) return 0;
        var tris = Enumerable.Range(0, src.subMeshCount).Select(i => src.GetTriangles(i)).ToArray(); int before = tris.Sum(t => t.Length);
        for (int i = 0; i < tris.Length; i++) { var t = tris[i]; var k = new List<int>(t.Length); for (int j = 0; j < t.Length; j += 3) if (!(cut[t[j]] && cut[t[j + 1]] && cut[t[j + 2]])) { k.Add(t[j]); k.Add(t[j + 1]); k.Add(t[j + 2]); } tris[i] = k.ToArray(); }
        var map = Enumerable.Repeat(-1, nv).ToArray(); var old = new List<int>();
        foreach (var t in tris) foreach (int v in t) if (map[v] < 0) { map[v] = old.Count; old.Add(v); }
        Func<Vector3[], Vector3[]> pick = a => old.Select(i => a[i]).ToArray();
        var me = new Mesh { name = "Body", indexFormat = old.Count > 65535 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16 };
        me.vertices = pick(src.vertices); me.normals = pick(src.normals); var tg = src.tangents; me.tangents = old.Select(i => tg[i]).ToArray();
        for (int ch = 0; ch < 4; ch++) { var uv = new List<Vector4>(); src.GetUVs(ch, uv); if (uv.Count == nv) me.SetUVs(ch, old.Select(i => uv[i]).ToList()); }
        var col = src.colors32; if (col.Length == nv) me.colors32 = old.Select(i => col[i]).ToArray();
        var bw = src.boneWeights; me.boneWeights = old.Select(i => bw[i]).ToArray(); me.bindposes = src.bindposes;
        // parts with nothing left go, and their materials with them
        var mats = body.sharedMaterials; var live = Enumerable.Range(0, tris.Length).Where(i => tris[i].Length > 0).ToArray();
        me.subMeshCount = live.Length; for (int i = 0; i < live.Length; i++) me.SetTriangles(tris[live[i]].Select(v => map[v]).ToArray(), i);
        for (int s = 0; s < src.blendShapeCount; s++)
            for (int f = 0; f < src.GetBlendShapeFrameCount(s); f++) { src.GetBlendShapeFrameVertices(s, f, dv, dn, dt); me.AddBlendShapeFrame(src.GetBlendShapeName(s), src.GetBlendShapeFrameWeight(s, f), pick(dv), pick(dn), pick(dt)); }
        me.RecalculateBounds();
        var w = Enumerable.Range(0, src.blendShapeCount).Select(i => body.GetBlendShapeWeight(i)).ToArray();
        AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(me, path);
        body.sharedMesh = me; body.sharedMaterials = live.Where(i => i < mats.Length).Select(i => mats[i]).ToArray();
        for (int i = 0; i < w.Length; i++) body.SetBlendShapeWeight(i, w[i]);
        return (before - tris.Sum(t => t.Length)) / 3;
    }
}
#endif
#endif
