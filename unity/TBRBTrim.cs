// One big prefab with everything -> a Beatle with only what you picked. Version() makes one in the scene: the rest is really
// deleted from it and its menus are its own. The big prefab is never touched.
// A copy of the big prefab that's uploaded as it is loses what's unticked on it (TBRBBeatle) on the way.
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

    static bool With(Category c, int i, Option suit) { return Auto(c, suit) == i || c.name == "Hands" || c.options[i].of != null && c.options[i].of.Contains(suit.name); }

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

    // hair, moustaches, glasses, hats and so on: they go with the outfits unless somebody asked for more (keep) or less (off)
    static Manifest lastMan; static string lastKey; static List<Group> lastExtras;
    public static List<Group> Extras(string member, ICollection<string> outfits, ICollection<string> off, ICollection<string> keep)
    {
        var man = Read(member); var all = new List<Group>(); if (man == null) return all; var suits = man.wardrobe.First(c => c.name == "Outfit").options;
        // the window asks for these each time it's drawn
        string key = string.Join("|", outfits) + "#" + string.Join("|", off) + "#" + string.Join("|", keep); if (lastMan == man && lastKey == key) return lastExtras;
        foreach (var c in man.wardrobe.Where(c => c.name != "Outfit"))
        {
            var g = new Group { name = c.name };
            for (int i = 0; i < c.options.Length; i++)
            {
                string id = c.name + "/" + c.options[i].label; if (g.items.Any(x => x.id == id)) continue;
                var with = suits.Where(s => With(c, i, s)).ToArray(); bool auto = with.Length == 0 || with.Any(s => outfits.Contains(s.name));
                g.items.Add(new Choice { id = id, label = c.options[i].label, extra = auto, on = !off.Contains(id) && (auto || keep.Contains(id)), why = with.Length == 0 ? "" : "Comes with " + string.Join(", ", with.Select(s => s.label)) });
            }
            all.Add(g);
        }
        lastMan = man; lastKey = key; lastExtras = all;
        return all;
    }

    // a new Beatle in the scene with only these on him, saved as a prefab of his own
    public static GameObject Version(string member, ICollection<string> outfits, ICollection<string> instruments, ICollection<string> props, ICollection<string> off = null, ICollection<string> keep = null, string title = "")
    {
        var man = Read(member); string he = Nice(member); var full = AssetDatabase.LoadAssetAtPath<GameObject>(Home + "/" + member + "/" + he + ".prefab");
        if (man == null || full == null) throw new Exception(he + " hasn't been made yet");
        var suits = man.wardrobe.First(c => c.name == "Outfit").options; Func<Option, bool> picked = s => outfits.Contains(s.name) || s.also != null && s.also.Any(outfits.Contains); if (!suits.Any(picked)) throw new Exception("he needs at least one outfit that he's got");
        var go = (GameObject)PrefabUtility.InstantiatePrefab(full); var b = go.GetComponent<TBRBBeatle>(); if (!b) b = go.AddComponent<TBRBBeatle>(); b.member = member;
        b.off = suits.Where(s => !picked(s)).Select(s => "Outfit/" + s.name).Concat(man.instruments.Where(i => !instruments.Contains(i.name)).Select(i => "Inst/" + i.name)).Concat(man.props.Where(p => !props.Contains(p.name)).Select(p => "Prop/" + p.name)).Concat(off ?? new string[0]).ToList(); b.keep = (keep ?? new string[0]).ToList();
        return Finish(b, title);
    }

    // deletes what's unticked on a Beatle in the scene, for good
    public static GameObject Finish(TBRBBeatle b, string title = "")
    {
        var go = b.gameObject; var man = Read(b.member); if (man == null) throw new Exception("his export is gone. Make him again in TBRB > Beatle Maker");
        string at = Home + "/" + b.member + "/Versions"; if (!AssetDatabase.IsValidFolder(at)) AssetDatabase.CreateFolder(Home + "/" + b.member, "Versions");
        var on = man.wardrobe.First(c => c.name == "Outfit").options.Where(s => HasSuit(b, s)).Select(s => s.label).ToArray(); int total = man.wardrobe.First(c => c.name == "Outfit").options.Length;
        string name = Nice(b.member) + " (" + (on.Length == total ? "every outfit" : on.Length > 3 ? on.Length + " outfits" : string.Join(", ", on)) + ")"; if (title.Trim() != "") name = title.Trim(); name = string.Concat(name.Select(ch => Path.GetInvalidFileNameChars().Contains(ch) ? '-' : ch));
        string dir = AssetDatabase.GenerateUniqueAssetPath(at + "/" + name); AssetDatabase.CreateFolder(at, Path.GetFileName(dir)); name = Path.GetFileName(dir);
        if (PrefabUtility.IsPartOfPrefabInstance(go)) PrefabUtility.UnpackPrefabInstance(PrefabUtility.GetOutermostPrefabInstanceRoot(go), PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
        try { Log(Trim(b, dir)); } catch { UnityEngine.Object.DestroyImmediate(go); AssetDatabase.DeleteAsset(dir); throw; }
        go.name = name; PrefabUtility.SaveAsPrefabAssetAndConnect(go, dir + "/" + name + ".prefab", InteractionMode.AutomatedAction);
        Undo.RegisterCreatedObjectUndo(go, "Make " + name); Selection.activeGameObject = go; UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(go.scene);
        return go;
    }

    public static string Trim(TBRBBeatle b, string dir = null)
    {
        var man = Read(b.member); var go = b.gameObject;
        bool own = dir != null;                       // a version keeps copies of all he uses, so remaking the big one can't break him
        if (man == null || b.off.Count == 0 && !own) { UnityEngine.Object.DestroyImmediate(b); return "everything stays on"; }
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
        // the kits share one set of pads: out with the ones only a kit he lost had
        var pads = lift ? lift.Find("Contacts") : null;
        if (pads) { var need = new HashSet<string>(kits.Where(has).SelectMany(k => k.part.play.pads).SelectMany(p => p.cymbal ? new[] { p.name, p.name + "Edge" } : new[] { p.name })); foreach (var t in pads.Cast<Transform>().Where(t => !need.Contains(t.name)).ToArray()) UnityEngine.Object.DestroyImmediate(t.gameObject); }
        var noMenu = new HashSet<string>();
        if (guitars.Length > 0 && g0 < 0) { noMenu.Add("Guitars"); if (bone) { var place = bone.parent; for (var t = bone; t && t != go.transform; t = t.parent) if (t.name == "Guitar Place") place = t; UnityEngine.Object.DestroyImmediate(place.gameObject); } if (by.ContainsKey("GuitarPick") && by["GuitarPick"]) UnityEngine.Object.DestroyImmediate(by["GuitarPick"].gameObject); }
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
        var d = go.GetComponent<VRCAvatarDescriptor>(); if (dir == null) { dir = Home + "/" + b.member + "/Play/Upload"; if (!AssetDatabase.IsValidFolder(dir)) AssetDatabase.CreateFolder(Home + "/" + b.member + "/Play", "Upload"); }
        var tri = CutBody(by["Body"].GetComponent<SkinnedMeshRenderer>(), lose, dir + "/Body.asset");
        if (tri > 0) said.Add(tri + " triangles of hair and moustache");
        if (d.expressionsMenu) { string mp = dir + "/Menu.asset"; AssetDatabase.DeleteAsset(mp); var root = Prune(d.expressionsMenu, gone, noMenu, mp, true); d.expressionsMenu = root; }
        if ((own || start != first) && d.expressionParameters)
        {
            var ps = UnityEngine.Object.Instantiate(d.expressionParameters); foreach (var p in ps.parameters) if (p.name == P + "Outfit" && start != first) p.defaultValue = value[start];
            AssetDatabase.DeleteAsset(dir + "/Parameters.asset"); AssetDatabase.CreateAsset(ps, dir + "/Parameters.asset"); d.expressionParameters = ps;
        }
        if (own) { d.baseAnimationLayers = Copies(d.baseAnimationLayers, dir); d.specialAnimationLayers = Copies(d.specialAnimationLayers, dir); }
        if (own || start != first || g0 > 0 || d0 > 0)
        {
            var layers = d.baseAnimationLayers;
            for (int i = 0; i < layers.Length; i++)
            {
                if (layers[i].type != VRCAvatarDescriptor.AnimLayerType.FX || layers[i].animatorController == null) continue;
                string fp = dir + "/FX.controller"; if (!own) { AssetDatabase.DeleteAsset(fp); AssetDatabase.CopyAsset(AssetDatabase.GetAssetPath(layers[i].animatorController), fp); }
                var fx = AssetDatabase.LoadAssetAtPath<AnimatorController>(fp); if (fx == null) throw new Exception("his FX controller couldn't be copied");
                if (start != first) Restart(fx, man, suits, value, first, start);
                foreach (var st in fx.layers.Where(l => l.name == "Play for me").SelectMany(l => l.stateMachine.states))
                    foreach (var dr in st.state.behaviours.OfType<VRCAvatarParameterDriver>())
                        foreach (var p in dr.parameters) { if (p.name == P + "Guitar" && p.value == 1 && g0 > 0) p.value = g0 + 1; if (p.name == P + "Drums" && p.value == 1 && d0 > 0) p.value = d0 + 1; }
                if (own) Unreach(fx, gone);
                if (own) Tidy(fx, go, d.expressionParameters, man.wardrobe.Where(c => c.name != "Outfit" && !Enumerable.Range(0, c.options.Length).Any(k => Kept(b, c, k, suits))).Select(c => c.name));
                EditorUtility.SetDirty(fx); layers[i].animatorController = fx;
            }
            d.baseAnimationLayers = layers;
        }
        if (own) foreach (var l in d.baseAnimationLayers) { var c = l.animatorController as AnimatorController; if (c && l.type != VRCAvatarDescriptor.AnimLayerType.FX && AssetDatabase.GetAssetPath(c).StartsWith(dir + "/")) { Unreach(c, gone); Sweep(c); } }
        AssetDatabase.SaveAssets();
        UnityEngine.Object.DestroyImmediate(b);
        string r = "Left off " + go.name + ": " + string.Join(", ", said); Debug.Log("[TBRB] " + r);
        return r;
    }

    // kinds of extras he has none of left don't need a layer or synced bits, and clips needn't point at what's gone
    static void Tidy(AnimatorController fx, GameObject go, VRCExpressionParameters ps, IEnumerable<string> empty)
    {
        foreach (var n in empty)
        {
            string prm = P + n.Replace(" ", "").Replace("&", "And");
            int l = Array.FindIndex(fx.layers, x => x.name == n); if (l >= 0) fx.RemoveLayer(l);
            int q = Array.FindIndex(fx.parameters, x => x.name == prm); if (q >= 0) fx.RemoveParameter(q);
            if (ps) { ps.parameters = ps.parameters.Where(x => x.name != prm).ToArray(); EditorUtility.SetDirty(ps); }
        }
        Func<EditorCurveBinding, bool> dead = x => x.path != "" && !go.transform.Find(x.path);
        // a layer that only moves things that are gone
        for (int i = fx.layers.Length - 1; i > 0; i--)
        {
            var sm = fx.layers[i].stateMachine; if (sm.stateMachines.Length > 0) continue;
            var all = sm.states.SelectMany(x => Clips(x.state.motion)).Distinct().SelectMany(AnimationUtility.GetCurveBindings).ToArray(); if (all.Length > 0 && all.All(dead)) fx.RemoveLayer(i);
        }
        foreach (var c in fx.animationClips.Distinct().Where(c => AssetDatabase.GetAssetPath(c) == AssetDatabase.GetAssetPath(fx)))
        {
            var all = AnimationUtility.GetCurveBindings(c); var off = all.Where(dead).ToArray();
            if (off.Length == 0 || off.Length == all.Length || c.length > .02f) continue;          // an empty clip would get another length
            AnimationUtility.SetEditorCurves(c, off, new AnimationCurve[off.Length]);
        }
        Sweep(fx);
    }

    static IEnumerable<AnimationClip> Clips(Motion m)
    {
        var t = m as BlendTree; if (t) return t.children.SelectMany(c => Clips(c.motion)); var a = m as AnimationClip; return a ? new[] { a } : new AnimationClip[0];
    }

    // what nothing in the controller uses any more
    static void Sweep(AnimatorController c)
    {
        string p = AssetDatabase.GetAssetPath(c); var used = new HashSet<UnityEngine.Object>(); Action<Motion> use = null; Action<AnimatorStateMachine> all = null;
        use = m => { if (!m || !used.Add(m)) return; var t = m as BlendTree; if (t) foreach (var k in t.children) use(k.motion); };
        all = sm => { if (!sm) return; foreach (var x in sm.states) use(x.state.motion); foreach (var x in sm.stateMachines) all(x.stateMachine); };
        for (int i = 0; i < c.layers.Length; i++) { all(c.layers[i].stateMachine); if (c.layers[i].syncedLayerIndex >= 0) return; }        // a synced layer keeps its clips elsewhere: leave it all
        foreach (var o in AssetDatabase.LoadAllAssetsAtPath(p)) if (o && (o is AnimationClip || o is BlendTree) && !used.Contains(o)) { AssetDatabase.RemoveObjectFromAsset(o); UnityEngine.Object.DestroyImmediate(o, true); }
        EditorUtility.SetDirty(c);
    }

    // the states only a menu entry that's gone could lead to
    static void Unreach(AnimatorController c, HashSet<string> gone)
    {
        Func<AnimatorTransitionBase, bool> dead = t => t.conditions.Any(x => x.mode == AnimatorConditionMode.Equals && (int)x.threshold != 0 && gone.Contains(x.parameter + "=" + (int)x.threshold));
        foreach (var l in c.layers)
        {
            var sm = l.stateMachine; if (sm.stateMachines.Length > 0) continue;
            Func<HashSet<AnimatorState>> reach = () =>
            {
                var seen = new HashSet<AnimatorState>(); var todo = new Stack<AnimatorState>(sm.anyStateTransitions.Select(t => t.destinationState).Concat(sm.entryTransitions.Select(t => t.destinationState)).Concat(new[] { sm.defaultState }).Where(x => x));
                while (todo.Count > 0) { var s = todo.Pop(); if (seen.Add(s)) foreach (var t in s.transitions) if (t.destinationState) todo.Push(t.destinationState); }
                return seen;
            };
            var before = reach();
            foreach (var t in sm.anyStateTransitions.Where(x => dead(x)).ToArray()) sm.RemoveAnyStateTransition(t);
            foreach (var t in sm.entryTransitions.Where(x => dead(x)).ToArray()) sm.RemoveEntryTransition(t);
            foreach (var s in before) foreach (var t in s.transitions.Where(x => dead(x)).ToArray()) s.RemoveTransition(t);
            before.ExceptWith(reach()); foreach (var s in before) sm.RemoveState(s);
        }
        EditorUtility.SetDirty(c);
    }

    // Versions wear the same meshes as the big one. After he's been made again those can hang on other bones (hair has bones of
    // its own), and Unity draws nothing at all when they don't match. This gives every version the bones its meshes want now.
    public static string Refit(string member)
    {
        string at = Home + "/" + member + "/Versions"; var big = AssetDatabase.LoadAssetAtPath<GameObject>(Home + "/" + member + "/" + Nice(member) + ".prefab"); if (!big || !AssetDatabase.IsValidFolder(at)) return "";
        var said = new List<string>();
        foreach (var path in AssetDatabase.FindAssets("t:Prefab", new[] { at }).Select(AssetDatabase.GUIDToAssetPath).Distinct())
        {
            var go = PrefabUtility.LoadPrefabContents(path);
            try { int n = Refit(go, big) + Rehang(go, big) + Renew(go, big, member) + NewOnFace(go, big, member); if (n > 0) { PrefabUtility.SaveAsPrefabAsset(go, path); said.Add(go.name + " (" + n + " pieces)"); } }
            finally { PrefabUtility.UnloadPrefabContents(go); }
        }
        return said.Count == 0 ? "" : "Brought up to date: " + string.Join(", ", said);
    }

    // and hangs its guitars like the big one's: where each sits on the bone, and where the clips put it on him. Everything else stays, its
    // VRChat ID too, so he only has to be uploaded again
    static int Rehang(GameObject go, GameObject big)
    {
        Func<GameObject, Transform> find = g => g.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "Guitar" && t.parent && t.parent.name == "Guitars");
        Transform mine = find(go), his = find(big); if (!mine || !his) return 0; int n = 0;
        // one made before the guitars hung like this has other parts in between: its guitars stay as they are (make it again for the new ones)
        if (!AnimationUtility.CalculateTransformPath(mine, go.transform).Contains("/Guitar Place/")) return 0;
        Action<Transform, Transform> same = (t, like) =>
        {
            if ((t.localPosition - like.localPosition).sqrMagnitude < 1e-10f && Quaternion.Angle(t.localRotation, like.localRotation) < .01f) return;
            t.localPosition = like.localPosition; t.localRotation = like.localRotation; n++;
        };
        same(mine, his); foreach (Transform t in mine) { var like = his.Find(t.name); if (like) same(t, like); }
        Func<GameObject, List<AnimationClip>> clips = g => g.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers.Where(l => l.animatorController).SelectMany(l => AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GetAssetPath(l.animatorController))).OfType<AnimationClip>().Distinct().ToList();
        var names = new HashSet<string>(his.Cast<Transform>().Select(t => t.name)) { "No guitar", "Guitar held still" }; var from = clips(big).Where(c => names.Contains(c.name)).GroupBy(c => c.name).ToDictionary(g => g.Key, g => g.First());
        foreach (var c in clips(go)) if (from.ContainsKey(c.name))
        {
            bool changed = false;
            foreach (var b in AnimationUtility.GetCurveBindings(from[c.name]).Where(b => b.type == typeof(Transform) && b.path.Contains("Guitar Place") && go.transform.Find(b.path)))
            {
                var want = AnimationUtility.GetEditorCurve(from[c.name], b); var has = AnimationUtility.GetEditorCurve(c, b);
                if (has != null && Mathf.Abs(has.Evaluate(0) - want.Evaluate(0)) < 1e-6f) continue;
                AnimationUtility.SetEditorCurve(c, b, want); changed = true;
            }
            if (changed) { EditorUtility.SetDirty(c); n++; }
        }
        return n;
    }

    // A new moustache or beard is part of the face, and a version that still wears the big one's face gets it too, like it or not: unfolded,
    // and with no way to take it off. So it's folded away there, and his menu gets a button for it. A face that was cut to size has none of it
    static int NewOnFace(GameObject go, GameObject big, string member)
    {
        Func<GameObject, SkinnedMeshRenderer> face = g => g.GetComponentsInChildren<SkinnedMeshRenderer>(true).FirstOrDefault(r => r.name == "Body"); var mine = face(go); var his = face(big); var man = Read(member);
        var d = go.GetComponent<VRCAvatarDescriptor>(); if (!mine || !his || man == null || !mine.sharedMesh || mine.sharedMesh != his.sharedMesh || !d || !d.expressionsMenu) return 0;
        var fx = d.baseAnimationLayers.Where(l => l.type == VRCAvatarDescriptor.AnimLayerType.FX).Select(l => l.animatorController as AnimatorController).FirstOrDefault(); if (!fx) return 0;
        var known = new HashSet<string>(fx.animationClips.Distinct().SelectMany(c => AnimationUtility.GetCurveBindings(c)).Select(x => x.propertyName)); int n = 0;
        var old = mine.sharedMaterials; var now = his.sharedMaterials; if (old.Length < now.Length) { mine.sharedMaterials = old.Concat(now.Skip(old.Length)).ToArray(); n++; }
        var r = new Rig { go = go, fx = fx, menu = d.expressionsMenu, b = new Dictionary<string, Transform> { { "Body", mine.transform } } };
        var menus = new List<VRCExpressionsMenu>(); Action<VRCExpressionsMenu> walk = null; walk = m => { if (!m || menus.Contains(m)) return; menus.Add(m); foreach (var c in m.controls) if (c.type == VRCExpressionsMenu.Control.ControlType.SubMenu) walk(c.subMenu); }; walk(d.expressionsMenu);
        foreach (var c in man.wardrobe.Where(c => c.name != "Outfit"))
        {
            string prm = P + c.name.Replace(" ", "").Replace("&", "And"); var all = c.options.SelectMany(o => o.pieces).Distinct().ToArray();
            for (int k = 0; k < c.options.Length; k++)
            {
                var o = c.options[k]; var fresh = o.pieces.Where(x => x.StartsWith("hide_") && !known.Contains("blendShape." + x) && mine.sharedMesh.GetBlendShapeIndex(x) >= 0).ToArray(); if (fresh.Length == 0) continue;
                foreach (var x in fresh) mine.SetBlendShapeWeight(mine.sharedMesh.GetBlendShapeIndex(x), 100); n++;
                var layer = fx.layers.FirstOrDefault(l => l.name == c.name); var page = menus.LastOrDefault(m => m.controls.Any(x => x.parameter != null && x.parameter.name == prm)); if (layer == null || !page) continue;
                var q = new List<object>(); foreach (var x in all.Where(x => x.StartsWith("hide_") && mine.sharedMesh.GetBlendShapeIndex(x) >= 0)) Wear(r, q, x, o.pieces.Contains(x));
                foreach (var x in all.Where(x => !x.StartsWith("hide_"))) { var t = go.GetComponentsInChildren<Transform>(true).FirstOrDefault(y => y.name == x); if (t) { r.b[x] = t; Wear(r, q, x, o.pieces.Contains(x)); } }
                Any(layer.stateMachine, State(layer.stateMachine, o.label, Const(r, c.name + " " + o.label, q.ToArray())), 0, false).Eq(prm, k + 2);
                if (page.controls.Count > 7)
                {
                    var last = page.controls[page.controls.Count - 1]; page.controls.RemoveAt(page.controls.Count - 1); var more = SubMenu(r, page, "More"); more.controls.Add(last); EditorUtility.SetDirty(page); page = more; menus.Add(more);
                }
                Toggle(page, o.label, prm, k + 2); EditorUtility.SetDirty(page); EditorUtility.SetDirty(fx); EditorUtility.SetDirty(d.expressionsMenu);
            }
        }
        return n;
    }

    // His sticks, his pick and the kick pedal, as the big one has them now. A Quest one has meshes of its own: those are stretched to the same size
    static int Renew(GameObject go, GameObject big, string member)
    {
        Func<GameObject, string, Transform> find = (g, name) => g.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == name); int n = 0; var sticks = new List<Transform>();
        Func<Transform, Transform, bool> same = (t, like) => { if ((t.localPosition - like.localPosition).sqrMagnitude < 1e-10f && Quaternion.Angle(t.localRotation, like.localRotation) < .01f) return false; t.localPosition = like.localPosition; t.localRotation = like.localRotation; return true; };
        Func<Transform, Mesh> on = t => { var sk = t.GetComponent<SkinnedMeshRenderer>(); var f = t.GetComponent<MeshFilter>(); return sk ? sk.sharedMesh : f ? f.sharedMesh : null; };
        foreach (var name in new[] { "GuitarPick", "Stick Right", "Stick Left" })
        {
            Transform mine = find(go, name), his = find(big, name); if (!mine || !his) continue; if (name != "GuitarPick") sticks.Add(mine);
            if (same(mine, his)) n++; Mesh a = on(mine), b = on(his); if (a && b && a != b && SameSize(a, b)) n++;
            var tip = mine.Find("Tip"); var like = his.Find("Tip"); if (tip && like && same(tip, like)) n++;
            var sk = mine.GetComponent<SkinnedMeshRenderer>(); var hers = his.GetComponent<SkinnedMeshRenderer>(); if (sk && hers && sk.localBounds != hers.localBounds) { sk.localBounds = hers.localBounds; n++; }
        }
        var d = go.GetComponent<VRCAvatarDescriptor>(); if (sticks.Count == 0 || !d.expressionsMenu || !d.expressionParameters) return n;
        Func<GameObject, AnimatorController> fxOf = g => g.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers.Where(l => l.type == VRCAvatarDescriptor.AnimLayerType.FX).Select(l => l.animatorController as AnimatorController).FirstOrDefault(); AnimatorController fx = fxOf(go), from = fxOf(big); if (!fx || !from || fx == from) return n;
        var pedal = fx.layers.FirstOrDefault(l => l.name == "Kick");
        if (pedal != null)
        {
            Func<string, AnimatorState> st = x => pedal.stateMachine.states.Select(s => s.state).FirstOrDefault(s => s.name == x); AnimatorState up = st("Up"), kick = st("Kick"), held = st("Held");
            if (up && kick && held && kick.transitions.Any(t => t.hasExitTime && t.conditions.Length > 0)) { KickMoves(up, kick, held, up.transitions.Length > 0 ? up.transitions[0].offset : 0, P + "Drums"); EditorUtility.SetDirty(fx); n++; }
        }
        var drums = d.expressionsMenu.controls.Where(c => c.name == "Drums").Select(c => c.subMenu).FirstOrDefault();
        if (drums && !fx.parameters.Any(p => p.name == P + "StickLength"))
        {
            var beats = new List<int>(); int old = Array.FindIndex(fx.layers, l => l.name == "Stick length");
            if (old >= 0)
            {
                var sm = fx.layers[old].stateMachine; beats = sm.states.SelectMany(s => s.state.transitions).SelectMany(t => t.conditions).Where(c => c.parameter == P + "Play" && c.mode == AnimatorConditionMode.Equals).Select(c => (int)c.threshold).Distinct().ToList();
                var clips = sm.states.SelectMany(s => Clips(s.state.motion)).Distinct().ToArray(); fx.RemoveLayer(old); foreach (var c in clips) if (AssetDatabase.GetAssetPath(c) == AssetDatabase.GetAssetPath(fx)) UnityEngine.Object.DestroyImmediate(c, true);
            }
            var r = new Rig { go = go, fx = fx, menu = d.expressionsMenu }; var refs = (GameObject)UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(Home + "/" + member + "/refs.fbx"));
            try
            {
                // his list of kits moves over by one, to make room for "Sticks"
                var kits = new List<VRCExpressionsMenu.Control>(); Action<VRCExpressionsMenu> take = null;
                take = m => { foreach (var c in m.controls.ToArray()) if (c.parameter != null && c.parameter.name == P + "Drums") { kits.Add(c); m.controls.Remove(c); } else if (c.name == "More" && c.subMenu) { take(c.subMenu); m.controls.Remove(c); UnityEngine.Object.DestroyImmediate(c.subMenu, true); } };
                take(drums); var rf = refs.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
                StickSizes(r, rf, sticks, SubMenu(r, drums, "Sticks")); ShortSticks(r, beats.ToArray()); Paged(r, drums, kits.Select(k => (Action<VRCExpressionsMenu>)(m => m.controls.Add(k))).ToList(), drums.controls.Count);
            }
            finally { UnityEngine.Object.DestroyImmediate(refs); }
            d.expressionParameters.parameters = d.expressionParameters.parameters.Concat(r.prms).ToArray();
            foreach (var o in new UnityEngine.Object[] { fx, d.expressionParameters, d.expressionsMenu, drums }) EditorUtility.SetDirty(o); n++;
            Log(go.name + ": a dial for his sticks, " + d.expressionParameters.CalcTotalCost() + " of 256 synced bits");
        }
        else
        {
            var his = from.animationClips.Where(c => c.name.StartsWith("Sticks") || c.name.StartsWith("Giant sticks")).GroupBy(c => c.name).ToDictionary(g => g.Key, g => g.First());
            foreach (var c in fx.animationClips.Distinct().Where(c => his.ContainsKey(c.name)))
            {
                bool changed = false;
                foreach (var b in AnimationUtility.GetCurveBindings(his[c.name])) { var want = AnimationUtility.GetEditorCurve(his[c.name], b); var has = AnimationUtility.GetEditorCurve(c, b); if (has != null && Mathf.Abs(has.Evaluate(0) - want.Evaluate(0)) < 1e-6f) continue; AnimationUtility.SetEditorCurve(c, b, want); changed = true; }
                if (changed) { EditorUtility.SetDirty(c); n++; }
            }
        }
        return n;
    }
    // a stick's or pick's own mesh, made as big as the big one's, with the same lengths to grow to
    static bool SameSize(Mesh me, Mesh like)
    {
        Func<Mesh, Vector3> size = m => { var b = new Bounds(m.vertices[0], Vector3.zero); foreach (var x in m.vertices) b.Encapsulate(x); return b.size; };
        Vector3 a = size(me), c = size(like); var k = new Vector3(c.x / a.x, c.y / a.y, c.z / a.z); int game = me.GetBlendShapeIndex(GameLength); bool grow = game >= 0 && me.GetBlendShapeIndex(ExtraLength) < 0 && like.GetBlendShapeIndex(ExtraLength) >= 0;
        if ((k - Vector3.one).magnitude < .02f && !grow) return false;
        me.vertices = me.vertices.Select(x => Vector3.Scale(x, k)).ToArray();
        if (grow)
        {
            int all = me.vertexCount; var by = new Vector3[all]; me.GetBlendShapeFrameVertices(game, 0, by, null, null); me.ClearBlendShapes();
            me.AddBlendShapeFrame(GameLength, 100, by, null, null); me.AddBlendShapeFrame(ExtraLength, 100, by.Select(x => x * (-LongestSticks / LongerSticks)).ToArray(), null, null);
        }
        me.RecalculateBounds(); EditorUtility.SetDirty(me); return true;
    }

    static int Refit(GameObject go, GameObject big)
    {
        Func<Transform, Transform, string> path = (t, root) => AnimationUtility.CalculateTransformPath(t, root); int done = 0;
        var from = big.GetComponentsInChildren<SkinnedMeshRenderer>(true).GroupBy(r => path(r.transform, big.transform)).ToDictionary(g => g.Key, g => g.First());
        var rig = go.transform.Find("Armature"); if (!rig) return 0;
        var mine = rig.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First()); var made = new Dictionary<Transform, Transform>();
        Func<Transform, Transform> same = null;
        same = b =>
        {
            Transform t; if (mine.TryGetValue(b.name, out t)) return t; if (!b.parent) return rig;
            t = new GameObject(b.name).transform; t.SetParent(same(b.parent), false); t.localPosition = b.localPosition; t.localRotation = b.localRotation; t.localScale = b.localScale; mine[b.name] = t; made[b] = t; return t;
        };
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            SkinnedMeshRenderer src; if (!r.sharedMesh || !from.TryGetValue(path(r.transform, go.transform), out src) || r.sharedMesh != src.sharedMesh || !src.bones.All(b => b && path(b, big.transform).StartsWith("Armature"))) continue;
            if (r.bones.Length == src.bones.Length && r.bones.Zip(src.bones, (x, y) => x && x.name == y.name).All(x => x)) continue;
            r.bones = src.bones.Select(b => same(b)).ToArray(); if (src.rootBone) r.rootBone = same(src.rootBone); r.localBounds = src.localBounds; done++;
        }
        if (made.Count == 0) return done;
        // new hair bones swing like the big one's, and what nothing hangs on any more doesn't need to
        foreach (var b in big.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true))
        {
            var root = b.rootTransform ? b.rootTransform : b.transform; if (!made.ContainsKey(root)) continue; var on = b.transform == root ? made[root] : same(b.transform);
            if (!UnityEditorInternal.ComponentUtility.CopyComponent(b) || !UnityEditorInternal.ComponentUtility.PasteComponentAsNew(on.gameObject)) continue; var c = on.GetComponents<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>().Last();
            c.rootTransform = b.rootTransform ? same(b.rootTransform) : null; c.ignoreTransforms = b.ignoreTransforms.Where(x => x && mine.ContainsKey(x.name)).Select(x => mine[x.name]).ToList();
            c.colliders = b.colliders.Where(x => x).Select(x => { var h = go.transform.Find(path(x.transform, big.transform)); return h ? h.GetComponent<VRC.Dynamics.VRCPhysBoneColliderBase>() : null; }).Where(x => x).ToList();
        }
        var used = new HashSet<Transform>(go.GetComponentsInChildren<SkinnedMeshRenderer>(true).SelectMany(r => r.bones).Where(x => x));
        foreach (var b in rig.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>(true)) { var root = b.rootTransform ? b.rootTransform : b.transform; if (root.name.Contains("hair") && !root.GetComponentsInChildren<Transform>(true).Any(used.Contains)) UnityEngine.Object.DestroyImmediate(b); }
        return done;
    }

    static VRCAvatarDescriptor.CustomAnimLayer[] Copies(VRCAvatarDescriptor.CustomAnimLayer[] layers, string dir)
    {
        for (int i = 0; layers != null && i < layers.Length; i++)
        {
            string p = layers[i].animatorController ? AssetDatabase.GetAssetPath(layers[i].animatorController) : ""; if (!p.StartsWith(Home + "/")) continue;
            string to = dir + "/" + layers[i].type + ".controller"; if (!AssetDatabase.CopyAsset(p, to)) throw new Exception("couldn't copy " + p);
            layers[i].animatorController = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(to);
        }
        return layers;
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
