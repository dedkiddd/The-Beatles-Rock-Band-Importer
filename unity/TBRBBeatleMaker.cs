// TBRB > Beatle Maker. Blender runs once per Beatle and brings everything: every outfit, hair, instrument, mic and amp, in one
// big prefab. After that you tick what you want and press the big button: you get a Beatle in the scene with only that on him,
// menus included, ready to upload. Another one with other picks is another press, without Blender.
//
// Blender reads the game files (a hidden one of its own: the one you have open isn't touched), so the TBRB add-on 2.7 or
// newer has to be installed in it. Then this builds:
//
//   <folder>/<beatle>/<Beatle>.prefab         the big one with everything. It's never overwritten
//   <folder>/<beatle>/Versions/<name>/        the ones you made from it, with their own menus
//   <folder>/<beatle>/Play/<beatle>_base.prefab   made new every time; yours is a variant of it, so updates show up there
//
// Menu: Clothes, Hair & Extras (each can follow the outfit), Face, Guitars or Drums, Props (world drops, with VRCFury),
// Stage Lights.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using Debug = UnityEngine.Debug;
#if VRC_SDK_VRCSDK3
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using TrackingType = VRC.SDKBase.VRC_AnimatorTrackingControl.TrackingType;
#endif

public static partial class TBRBAvatarBuilder
{
    // where the builder scripts are: the avatars go next to them
    static string home;
    public static string Home
    {
        get
        {
            // searching a big project takes ages, and the window asks for this many times each time it's drawn
            if (home != null && File.Exists(home + "/TBRBBeatleMaker.cs")) return home;
            var g = AssetDatabase.FindAssets("TBRBBeatleMaker t:MonoScript").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("/TBRBBeatleMaker.cs"));
            return g == null ? "Assets/TBRB Avatars" : (home = Path.GetDirectoryName(g).Replace('\\', '/'));
        }
    }
    static readonly Dictionary<string, string> InstNames = new Dictionary<string, string>
    {
        { "bass_lh_fender_jazz_sunburst", "Fender Jazz Bass" }, { "bass_lh_hofner61_pick", "Hofner Bass '61" }, { "bass_lh_hofner63_pick", "Hofner Bass '63" }, { "bass_lh_hofner63_nopick", "Hofner Bass '63, no guard" }, { "bass_lh_hofner_sunburst", "Hofner Bass Sunburst" },
        { "bass_lh_ricken_4001s_fireglo", "Rick 4001S Fireglo" }, { "bass_lh_ricken_4001s_painted", "Rick 4001S Painted" }, { "bass_lh_ricken_4001s_stripped", "Rick 4001S Stripped" },
        { "drum_budokan", "Budokan" }, { "drum_wii_premier", "Cavern Premier (Wii)" }, { "drum_cavern", "Cavern" }, { "drum_dream01", "Dreamscape 1" }, { "drum_dream02", "Dreamscape 2" }, { "drum_dream03", "Dreamscape 3" }, { "drum_dream04", "Dreamscape 4" }, { "drum_pepper", "Sgt. Pepper" }, { "drum_rooftop", "Rooftop" }, { "drum_shea", "Shea Stadium" }, { "drum_sullivan", "Ed Sullivan" },
        { "guitar_lh_epi_casino_sunburst", "Epiphone Casino" }, { "guitar_lh_epi_texan", "Epiphone Texan" }, { "guitar_lh_fender_esquire_sunburst", "Fender Esquire" },
        { "guitar_rh_casino_sunburst", "Casino Sunburst" }, { "guitar_rh_epi65casino_burst", "Epiphone Casino" }, { "guitar_rh_epi65casino_strip", "Casino Stripped" }, { "guitar_rh_epi_casino_sunburst_nopick", "Casino, no guard" },
        { "guitar_rh_fender69tele", "Rosewood Telecaster" }, { "guitar_rh_fender_strat_blue", "Stratocaster Blue" }, { "guitar_rh_fender_strat_rocky", "Stratocaster Rocky" }, { "guitar_rh_fender_vi_sunburst", "Fender VI" }, { "guitar_rh_stratocaster", "Stratocaster" },
        { "guitar_rh_framus_12", "Framus 12-String" }, { "guitar_rh_gibson62j160", "Gibson J-160E" }, { "guitar_rh_gibson62j160_shea", "J-160E Shea Sunburst" }, { "guitar_rh_gibson_j160e_paint", "J-160E Painted" }, { "guitar_rh_gibson_j160e_stripped", "J-160E Stripped" }, { "guitar_rh_gibson_es345", "Gibson ES-345" }, { "guitar_rh_gibson_j200", "Gibson J-200" }, { "guitar_rh_gibson_lespaul_red", "Les Paul Red" }, { "guitar_rh_gibson_sg_cherry", "Gibson SG Cherry" },
        { "guitar_rh_gretsch57duo", "Gretsch Duo Jet" }, { "guitar_rh_gretsch62chet", "Gretsch Country Gent" }, { "guitar_rh_gretsch63tenn", "Gretsch Tennessean" }, { "guitar_rh_martin_d28", "Martin D-28" }, { "guitar_rh_ramirez_classical", "Ramirez Classical" },
        { "guitar_rh_ricken360_12", "Rick 360-12" }, { "guitar_rh_ricken360_12_fireglo", "Rick 360-12 Fireglo" }, { "guitar_rh_ricken64_325", "Rick 325 '64" }, { "guitar_rh_ricken_325_1996_fireglo", "Rick 1996 Fireglo" }, { "guitar_rh_ricken_325bigsby", "Rick 325 Bigsby" }, { "guitar_rh_ricken_325bigsbyblack", "Rick 325 Bigsby Black" }, { "guitar_rh_ricken_425_black", "Rick 425 Black" },
    };
    public static string InstName(string i)
    {
        if (i.EndsWith("_mirrored")) return InstName(i.Substring(0, i.Length - 9)) + " (flipped)";
        string n; if (InstNames.TryGetValue(i, out n)) return n;
        return string.Join(" ", i.Split('_').Skip(1).Where(w => w != "lh" && w != "rh").Select(w => char.ToUpper(w[0]) + w.Substring(1)));
    }
    public static string LastLog { get { return log.ToString(); } }

    // what's on the Beatle that's in the project now: { outfits, instruments, props, custom songs }, or null
    static readonly Dictionary<string, KeyValuePair<DateTime, string[][]>> had = new Dictionary<string, KeyValuePair<DateTime, string[][]>>();
    public static string[][] Has(string member)
    {
        string f = Path.GetFullPath(Home + "/" + member + "/manifest.json");
        if (!File.Exists(f)) return null;
        var t = File.GetLastWriteTimeUtc(f); KeyValuePair<DateTime, string[][]> h;
        if (had.TryGetValue(member, out h) && h.Key == t) return h.Value;
        string[][] v = null;
        try
        {
            var m = JsonUtility.FromJson<Manifest>(File.ReadAllText(f));
            v = new[] { m.wardrobe.First(c => c.name == "Outfit").options.SelectMany(o => new[] { o.name }.Concat(o.also ?? new string[0])).ToArray(), m.instruments.Select(i => i.name).ToArray(), m.props.Select(i => i.name).ToArray(), m.songs ?? new string[0] };
        }
        catch { }                                                       // halfway through being replaced: look again next time
        had[member] = new KeyValuePair<DateTime, string[][]>(t, v);
        return v;
    }

#if VRC_SDK_VRCSDK3
    // ---------------------------------------------------------------- the whole avatar
    public static GameObject MakeBeatle(string dir, bool ps3)
    {
        log.Length = 0;
        var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
        ps3 &= man.hasPS3;
        foreach (var i in man.instruments) i.label = InstName(i.name);
        Func<string, float, bool> step = (s, f) => EditorUtility.DisplayCancelableProgressBar("Making " + Nice(man.name), s, f);
        try
        {
            step("Textures", .05f);
            Textures(dir, man);
            step("Materials and rig", .35f);
            string fbx = dir + "/" + man.avatar.mesh;
            var mi = (ModelImporter)AssetImporter.GetAtPath(fbx);
            Remap(mi, Materials(dir, man.avatar, ps3));
            MakeHuman(mi, fbx);
            mi.SaveAndReimport();
            var rig = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<Avatar>().FirstOrDefault();
            Log("Humanoid rig: " + (rig ? "valid " + rig.isValid + ", human " + rig.isHuman : "MISSING"));
            step("Instruments and props", .55f);
            foreach (var i in man.instruments.Concat(man.props))
            {
                var pi = (ModelImporter)AssetImporter.GetAtPath(dir + "/" + i.part.mesh);
                Remap(pi, Materials(dir, i.part, ps3));
                pi.animationType = man.props.Contains(i) ? ModelImporterAnimationType.None : ModelImporterAnimationType.Generic;      // "None" drops the weights
                if (HasTakes(i.part)) KitTakes(pi);
                pi.SaveAndReimport();
            }
            string poses = dir + "/poses.fbx", refs = dir + "/refs.fbx";
            if (man.instruments.Length > 0)
            {
                var hi = (ModelImporter)AssetImporter.GetAtPath(poses);
                hi.importAnimation = true; hi.animationCompression = ModelImporterAnimationCompression.Off;
                MakeHuman(hi, poses);
                hi.SaveAndReimport();
                var ri = (ModelImporter)AssetImporter.GetAtPath(refs);
                ri.isReadable = true; ri.importAnimation = false; ri.animationType = ModelImporterAnimationType.Generic;
                ri.avatarSetup = ModelImporterAvatarSetup.NoAvatar; ri.materialImportMode = ModelImporterMaterialImportMode.None;
                ri.SaveAndReimport();
            }
            if (man.loops == null) man.loops = new LoopInfo[0];
            if (man.loops.Length > 0) ImportLoops(dir + "/loops.fbx", fbx, man.loops);
            step("Menus and animations", .8f);
            if (!AssetDatabase.IsValidFolder(dir + "/Play")) AssetDatabase.CreateFolder(dir, "Play");
            var made = Assemble(dir, man, poses, refs);
            string mine = dir + "/" + Nice(man.name) + ".prefab";
            var final = AssetDatabase.LoadAssetAtPath<GameObject>(mine);
            if (final == null)
            {
                var v = (GameObject)PrefabUtility.InstantiatePrefab(made);
                try { v.name = Nice(man.name); final = PrefabUtility.SaveAsPrefabAsset(v, mine); }
                finally { UnityEngine.Object.DestroyImmediate(v); }
            }
            else Log("Kept your " + Nice(man.name) + ".prefab: the update shows up in it by itself");
            string fit = Refit(man.name); if (fit != "") Log(fit);
            foreach (var f in stale.Where(f => f.StartsWith(dir + "/"))) AssetDatabase.DeleteAsset(f);
            stale = new string[0];
            AssetDatabase.SaveAssets();
            return final;
        }
        finally { EditorUtility.ClearProgressBar(); }
    }

    static string Nice(string s) { return char.ToUpper(s[0]) + s.Substring(1); }

    // all import settings in one go: much quicker than one texture after another
    static void Textures(string dir, Manifest man)
    {
        var kinds = new Dictionary<string, int>();
        foreach (var m in man.avatar.materials.Concat(man.instruments.Concat(man.props).SelectMany(i => i.part.materials)))
            foreach (var t in new[] { new { f = m.diffuse, k = 0 }, new { f = m.specular, k = 0 }, new { f = m.eye, k = 0 }, new { f = m.normal, k = 1 }, new { f = m.detail, k = 1 }, new { f = m.normalPS3, k = 2 }, new { f = m.detailPS3, k = 2 } })
                if (!string.IsNullOrEmpty(t.f)) kinds[t.f] = t.k;
        AssetDatabase.StartAssetEditing();
        try { foreach (var kv in kinds) Tex(dir, kv.Key, kv.Value); }
        finally { AssetDatabase.StopAssetEditing(); }
        Log(kinds.Count + " textures");
    }

    static GameObject Assemble(string dir, Manifest man, string poses, string refs)
    {
        string play = dir + "/Play", path = play + "/" + man.name + "_base.prefab";
        var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/" + man.avatar.mesh));
        var refAsset = man.instruments.Length > 0 ? AssetDatabase.LoadAssetAtPath<GameObject>(refs) : null;
        var refGo = refAsset ? UnityEngine.Object.Instantiate(refAsset) : new GameObject();
        refGo.hideFlags = HideFlags.HideAndDontSave;
        try
        {
            go.name = man.name + "_base";
            go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            Setup(go);
            var r = new Rig { dir = dir, play = play, man = man, go = go, b = new Dictionary<string, Transform>() };
            foreach (var t in go.GetComponentsInChildren<Transform>(true)) if (!r.b.ContainsKey(t.name)) r.b[t.name] = t;
            var rf = refGo.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());

            AssetDatabase.DeleteAsset(play + "/FX.controller");
            r.fx = AnimatorController.CreateAnimatorControllerAtPath(play + "/FX.controller");
            r.hands = HandsController(play + "/Hands.controller");
            r.menu = Fresh<VRCExpressionsMenu>(play + "/Menu.asset");
            foreach (var c in new[] { r.fx, r.hands })
            {
                Param(c, "GestureLeft", AnimatorControllerParameterType.Int);
                Param(c, "GestureRight", AnimatorControllerParameterType.Int);
            }
            Wardrobe(r);
            Faces(r);
            if (man.member != "ringo") Sing(r);
            var kits = man.instruments.Where(i => HasTakes(i.part)).ToArray();
            var guitars = man.instruments.Where(i => i.kind == "guitar" || i.kind == "bass").ToArray();
            if (kits.Length > 0) Drums(r, rf, poses, kits);
            if (guitars.Length > 0) Guitars(r, rf, poses, guitars);
            if (man.props.Length > 0) Props(r);
            var action = Loops(r, kits, guitars);
            SameDefaults(r.hands); if (action != null) SameDefaults(action);
            Hair(r);
            StageLights(r);
            go.AddComponent<TBRBBeatle>().member = man.member;

            var ps = Fresh<VRCExpressionParameters>(play + "/Parameters.asset");
            ps.parameters = r.prms.ToArray();
            var d = go.GetComponent<VRCAvatarDescriptor>();
            d.customExpressions = true; d.expressionParameters = ps; d.expressionsMenu = r.menu;
            var layers = d.baseAnimationLayers;
            for (int i = 0; i < layers.Length; i++)
            {
                if (layers[i].type == VRCAvatarDescriptor.AnimLayerType.FX) layers[i] = Layer(VRCAvatarDescriptor.AnimLayerType.FX, r.fx);
                if (layers[i].type == VRCAvatarDescriptor.AnimLayerType.Gesture) layers[i] = Layer(VRCAvatarDescriptor.AnimLayerType.Gesture, r.hands);
            }
            if (action != null) for (int i = 0; i < layers.Length; i++) if (layers[i].type == VRCAvatarDescriptor.AnimLayerType.Action) layers[i] = Layer(VRCAvatarDescriptor.AnimLayerType.Action, action);
            d.baseAnimationLayers = layers;
            foreach (var o in new UnityEngine.Object[] { ps, r.menu, r.fx, r.hands }) EditorUtility.SetDirty(o);
            foreach (var m in AssetDatabase.LoadAllAssetsAtPath(play + "/Menu.asset")) EditorUtility.SetDirty(m);
            AssetDatabase.SaveAssets();
            Log("Synced parameters: " + (ps.CalcTotalCost() + man.props.Length) + " of 256 bits");
            return PrefabUtility.SaveAsPrefabAsset(go, path);
        }
        finally { UnityEngine.Object.DestroyImmediate(go); UnityEngine.Object.DestroyImmediate(refGo); }
    }

    // ---------------------------------------------------------------- clothes, hair, moustaches, glasses, hats ...
    // a piece is a mesh of its own, or, when the mouth has to move it, part of Body with a shape key that folds it away
    static void Wear(Rig r, List<object> q, string piece, bool on)
    {
        if (piece.StartsWith("hide_")) q.AddRange(new object[] { r.Path(r.b["Body"]), typeof(SkinnedMeshRenderer), "blendShape." + piece, on ? 0 : 100 });
        else q.AddRange(new object[] { r.Path(r.b[piece]), typeof(GameObject), "m_IsActive", on ? 1 : 0 });
    }

    static void Rest(Rig r, string piece, bool on)
    {
        if (!piece.StartsWith("hide_")) { r.b[piece].gameObject.SetActive(on); return; }
        var body = r.b["Body"].GetComponent<SkinnedMeshRenderer>();
        body.SetBlendShapeWeight(body.sharedMesh.GetBlendShapeIndex(piece), on ? 0 : 100);
    }

    static int First(Option[] suits) { return Mathf.Max(0, Array.FindIndex(suits, s => s.name == "sullivan")); }
    static int[] Values(Option[] suits) { int first = First(suits); return suits.Select((s, i) => i == first ? 0 : i < first ? i + 1 : i).ToArray(); }

    static void Wardrobe(Rig r)
    {
        var it = AnimatorControllerParameterType.Int;
        string Out = P + "Outfit";
        var suits = r.man.wardrobe.First(c => c.name == "Outfit").options;
        // value 0 is what he wears to begin with (and what a menu toggle falls back to): the Ed Sullivan suit if it's there
        int first = First(suits); var value = Values(suits);
        Param(r.fx, Out, it); Synced(r, Out, VRCExpressionParameters.ValueType.Int, 0, true);
        Paged(r, SubMenu(r, r.menu, "Clothes"), suits.Select((s, i) => (Action<VRCExpressionsMenu>)(m => Toggle(m, s.label, Out, value[i]))).ToList());

        var all = suits.SelectMany(s => s.pieces).Distinct().ToArray();
        var sm = Layer(r.fx, "Clothes");
        for (int i = 0; i < suits.Length; i++)
        {
            var q = new List<object>();
            foreach (var p in all) Wear(r, q, p, suits[i].pieces.Contains(p));
            var st = State(sm, suits[i].label, Const(r, "Wear " + suits[i].label, q.ToArray()));
            if (i == first) { sm.defaultState = st; foreach (var p in all) Rest(r, p, suits[i].pieces.Contains(p)); }
            Any(sm, st, 0, false).Eq(Out, value[i]);
        }

        // the rest follows the outfit until you pick something: 0 = as the outfit has it, 1 = none, 2.. = this one
        var extras = SubMenu(r, r.menu, "Hair & Extras");
        foreach (var c in r.man.wardrobe.Where(c => c.name != "Outfit"))
        {
            string prm = P + c.name.Replace(" ", "").Replace("&", "And");
            Func<int, int> auto = s => { var p = suits[s].auto.FirstOrDefault(x => x.category == c.name); return p == null ? -1 : p.option; };
            bool follows = Enumerable.Range(0, suits.Length).Any(s => auto(s) >= 0);
            Param(r.fx, prm, it); Synced(r, prm, VRCExpressionParameters.ValueType.Int, 0, true);
            var items = new List<Action<VRCExpressionsMenu>>();
            if (follows) items.Add(m => Toggle(m, "Match Outfit", prm, 0));
            if (c.name != "Hands") items.Add(m => Toggle(m, "None", prm, follows ? 1 : 0));
            for (int k = 0; k < c.options.Length; k++) { int v = k + 2; string l = c.options[k].label; items.Add(m => Toggle(m, l, prm, v)); }
            Paged(r, SubMenu(r, extras, c.name), items);

            all = c.options.SelectMany(o => o.pieces).Distinct().ToArray();
            sm = Layer(r.fx, c.name);
            for (int k = -1; k < c.options.Length; k++)
            {
                var on = k < 0 ? new string[0] : c.options[k].pieces;
                var q = new List<object>();
                foreach (var p in all) Wear(r, q, p, on.Contains(p));
                var st = State(sm, k < 0 ? "None" : c.options[k].label, Const(r, c.name + " " + (k < 0 ? "none" : c.options[k].label), q.ToArray()));
                if (auto(first) == k) { sm.defaultState = st; foreach (var p in all) Rest(r, p, on.Contains(p)); }
                Any(sm, st, 0, false).Eq(prm, k + 2);
                for (int s = 0; s < suits.Length; s++) if (auto(s) == k) Any(sm, st, 0, false).Eq(prm, 0).Eq(Out, value[s]);
            }
        }
        Log(suits.Length + " outfits; " + string.Join(", ", r.man.wardrobe.Where(c => c.name != "Outfit").Select(c => c.options.Length + " " + c.name.ToLower())));
    }

    // ---------------------------------------------------------------- faces, from the game's own face shapes
    class Look { public string name; public bool lids; public string shapes; }
    static readonly Look[] Looks =
    {
        new Look { name = "Smile", shapes = "lr_smile_closed 100, lr_squint 25" },
        new Look { name = "Big Smile", shapes = "lr_smile_open 100, lr_uplip_up 25, jaw_open 15, lr_squint 35" },
        new Look { name = "Cheeky", shapes = "l_smile_closed 110, l_brow_up 70, r_squint 30" },
        new Look { name = "Wink", lids = true, shapes = "l_lids 100, l_smile_closed 70, r_smile_closed 40, r_brow_up 40" },
        new Look { name = "Surprised", shapes = "lr_brow_up 100, m_brow_up 100, jaw_open 45, lr_open_pucker 30" },
        new Look { name = "Worried", shapes = "m_brow_up 100, lr_brow_dn 35, lr_frown 45" },
        new Look { name = "Sad", shapes = "m_brow_up 70, lr_frown 100, lr_lids 25, lr_lolip_up 40" },
        new Look { name = "Angry", shapes = "lr_brow_dn 100, m_brow_dn 100, lr_sneer_narrow 60, lr_frown 35, lr_squint 40" },
        new Look { name = "Unimpressed", shapes = "lr_lids 35, r_brow_up 80, lr_frown 40" },
        new Look { name = "Kiss", shapes = "lr_mouth_pucker 100, lr_lids 20" },
        new Look { name = "Tongue Out", shapes = "tongue_out 100, jaw_open 40, lr_smile_open 40" },
        new Look { name = "Puffed Cheeks", shapes = "lr_cheek_puff 100, m_lips_close 60" },
        new Look { name = "Eyes Closed", lids = true, shapes = "lr_lids 100" },
    };
    static readonly Look[] Sliders =
    {
        new Look { name = "Smile", shapes = "lr_smile_closed 100" }, new Look { name = "Frown", shapes = "lr_frown 100" },
        new Look { name = "Brows Up", shapes = "lr_brow_up 100, m_brow_up 100" }, new Look { name = "Brows Down", shapes = "lr_brow_dn 100, m_brow_dn 100" },
        new Look { name = "Squint", shapes = "lr_squint 100" }, new Look { name = "Open Mouth", shapes = "jaw_open 100" },
    };

    static Dictionary<string, float> Shapes(Rig r, string s)
    {
        var me = r.b["Body"].GetComponent<SkinnedMeshRenderer>().sharedMesh;
        var d = new Dictionary<string, float>();
        foreach (var x in s.Split(','))
        {
            var w = x.Trim().Split(' ');
            foreach (var n in w[0].StartsWith("lr_") ? new[] { "l" + w[0].Substring(2), "r" + w[0].Substring(2) } : new[] { w[0] })
                if (me.GetBlendShapeIndex("tbrb_" + n) >= 0) d["tbrb_" + n] = float.Parse(w[1]); else Log("no face shape " + n);
        }
        return d;
    }

    static void Faces(Rig r)
    {
        string Face = P + "Face", body = r.Path(r.b["Body"]);
        Param(r.fx, Face, AnimatorControllerParameterType.Int); Synced(r, Face, VRCExpressionParameters.ValueType.Int);
        var menu = SubMenu(r, r.menu, "Face");
        var by = SubMenu(r, menu, "Sliders");
        Func<string, Dictionary<string, float>, IEnumerable<string>, AnimationClip> clip = (n, on, over) =>
            Const(r, n, over.SelectMany(s => new object[] { body, typeof(SkinnedMeshRenderer), "blendShape." + s, on.ContainsKey(s) ? on[s] : 0f }).ToArray());

        // sliders first: a face picked from the menu goes over them
        foreach (var s in Sliders)
        {
            string prm = P + "Face" + s.name.Replace(" ", "");
            Param(r.fx, prm, AnimatorControllerParameterType.Float); Synced(r, prm, VRCExpressionParameters.ValueType.Float);
            Radial(by, s.name, prm);
            var sh = Shapes(r, s.shapes);
            var tree = new BlendTree { name = s.name, blendParameter = prm, blendType = BlendTreeType.Simple1D, useAutomaticThresholds = false, hideFlags = HideFlags.HideInHierarchy };
            AssetDatabase.AddObjectToAsset(tree, r.fx);
            tree.AddChild(clip(s.name + " 0", new Dictionary<string, float>(), sh.Keys), 0); tree.AddChild(clip(s.name + " 1", sh, sh.Keys), 1);
            State(Layer(r.fx, "Face slider " + s.name), s.name, tree);
        }
        var sm = Layer(r.fx, "Face");
        var none = State(sm, "Resting", null); sm.defaultState = none;
        Eyes(none, false);
        Any(sm, none, .15f, false).Eq(Face, 0);
        var items = new List<Action<VRCExpressionsMenu>>();
        for (int i = 0; i < Looks.Length; i++)
        {
            var l = Looks[i]; int v = i + 1; var sh = Shapes(r, l.shapes);
            var st = State(sm, l.name, clip("Face " + l.name, sh, sh.Keys));
            if (l.lids) Eyes(st, true); else Eyes(st, false);
            Any(sm, st, .15f, false).Eq(Face, v);
            items.Add(m => Toggle(m, l.name, Face, v));
        }
        Paged(r, menu, items, r.man.member == "ringo" ? 1 : 2);                // Sliders, and Sing With Hand
    }

    // sings with your hand: rock and roll is Oh, pointing is Ah. Paul's left hand does it, his right one is on the neck
    static void Sing(Rig r)
    {
        string on = P + "SingHand", hand = r.man.member == "paul" ? "GestureLeft" : "GestureRight", body = r.Path(r.b["Body"]); var me = r.b["Body"].GetComponent<SkinnedMeshRenderer>().sharedMesh;
        if (me.GetBlendShapeIndex("vrc.v_oh") < 0 || me.GetBlendShapeIndex("vrc.v_aa") < 0) { Log("no mouth shapes to sing with"); return; }
        Param(r.fx, on, AnimatorControllerParameterType.Bool); Synced(r, on, VRCExpressionParameters.ValueType.Bool, 0, true); Toggle(r.menu.controls.First(c => c.name == "Face").subMenu, "Sing With Hand", on);
        var sm = Layer(r.fx, "Sing with hand"); var no = State(sm, "Not singing", null); sm.defaultState = no; Mouth(no, false);
        Any(sm, no, .1f, false).If(on, false); Any(sm, no, .1f, false).Eq(hand, 5, false).Eq(hand, 3, false);
        foreach (var x in new[] { new { n = "Oh", shape = "vrc.v_oh", g = 5 }, new { n = "Ah", shape = "vrc.v_aa", g = 3 } })
        {
            var st = State(sm, x.n, Const(r, "Sing " + x.n, body, typeof(SkinnedMeshRenderer), "blendShape.vrc.v_oh", x.g == 5 ? 100 : 0, body, typeof(SkinnedMeshRenderer), "blendShape.vrc.v_aa", x.g == 3 ? 100 : 0)); Mouth(st, true);
            Any(sm, st, .08f, false).If(on, true).Eq(hand, x.g);
        }
    }
    static void Mouth(AnimatorState s, bool ours) { s.AddStateMachineBehaviour<VRCAnimatorTrackingControl>().trackingMouth = ours ? TrackingType.Animation : TrackingType.Tracking; }

    static void Eyes(AnimatorState s, bool ours)      // shut eyes mustn't blink
    {
        s.AddStateMachineBehaviour<VRCAnimatorTrackingControl>().trackingEyes = ours ? TrackingType.Animation : TrackingType.Tracking;
    }

    // ---------------------------------------------------------------- mics and amps, dropped in the world by VRCFury
    static Type Fury(string name)
    {
        return AppDomain.CurrentDomain.GetAssemblies().Select(a => a.GetType(name)).FirstOrDefault(t => t != null);
    }

    static void Props(Rig r)
    {
        var make = Fury("com.vrcfury.api.FuryComponents"); var dropType = Fury("VF.Model.StateAction.WorldDropAction");
        if (make == null || dropType == null) { Log("VRCFury isn't in this project, so no mics or amps"); return; }
        var root = Child(r.go.transform, "Props"); int n = 0;
        foreach (var p in r.man.props)
        {
            var holder = Child(root, p.label);                      // VRCFury's component sits here, the prop itself is switched
            var o = ((GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(r.dir + "/" + p.part.mesh), holder)).transform;
            o.name = p.label + " Prop";
            float deep = p.size[1] / 2;
            bool mic = p.kind.EndsWith("Mics"), front = mic || p.kind == "Desks";
            holder.localPosition = new Vector3(0, 0, mic ? .2f + p.reach : p.kind == "Desks" ? .35f + deep : -.6f - deep);
            if (front) holder.localRotation = Quaternion.Euler(0, 180, 0);                      // it faces him
            o.gameObject.SetActive(false);
            var t = make.GetMethod("CreateToggle").Invoke(null, new object[] { holder.gameObject });
            t.GetType().GetMethod("SetMenuPath").Invoke(t, new object[] { "Props/" + p.kind + "/" + p.label });
            var acts = t.GetType().GetMethod("GetActions").Invoke(t, null);
            acts.GetType().GetMethod("AddTurnOn").Invoke(acts, new object[] { o.gameObject });
            // VRCFury has a world drop, but its script API doesn't offer it yet
            var state = acts.GetType().GetField("s", BindingFlags.NonPublic | BindingFlags.Instance).GetValue(acts);
            var list = (System.Collections.IList)state.GetType().GetField("actions").GetValue(state);
            var drop = Activator.CreateInstance(dropType, true); dropType.GetField("obj").SetValue(drop, o.gameObject);
            list.Add(drop);
            n++;
        }
        Log(n + " mics, amps and desks to drop in the world");
    }

    // ---------------------------------------------------------------- the game's stage light, on everything
    static void StageLights(Rig r)
    {
        Param(r.fx, StageParam, AnimatorControllerParameterType.Float);
        Synced(r, StageParam, VRCExpressionParameters.ValueType.Float, 0, true);
        Radial(r.menu, "Stage Lights", StageParam);
        var rs = r.go.GetComponentsInChildren<Renderer>(true).Where(x => x.sharedMaterials.Any(m => m && m.HasProperty("_Stage"))).ToArray();
        var tree = new BlendTree { name = "Stage lights", blendParameter = StageParam, blendType = BlendTreeType.Simple1D, useAutomaticThresholds = false, hideFlags = HideFlags.HideInHierarchy };
        AssetDatabase.AddObjectToAsset(tree, r.fx);
        for (int v = 0; v < 2; v++)
            tree.AddChild(Const(r, v == 0 ? "World lights" : "Stage lights", rs.SelectMany(x => new object[] { r.Path(x.transform), x.GetType(), "material._Stage", v }).ToArray()), v);
        State(Layer(r.fx, "Stage lights"), "Stage lights", tree);
    }
#endif
}

#if VRC_SDK_VRCSDK3
// -------------------------------------------------------------------- the window
public class TBRBBeatleMaker : EditorWindow
{
    [Serializable] class Settings { public string game = "", ps3 = "", wii = "", dlc = "", blender = ""; public bool ps3Look, noSwaps, noPC, noQuest, bright; public int version, polys;       // polys: 0 lighter, 1 every one, 2 lightest
        public List<Picks> picks = new List<Picks>(); }
    [Serializable] class Picks { public string member; public List<string> outfits = new List<string>(), instruments = new List<string>(), props = new List<string>(), extrasOff = new List<string>(), extrasOn = new List<string>(); public string title = ""; }
    [Serializable] class Job { public string root, ps3_root, wii_root, dlc_root, out_dir, member, log; public string[] outfits, instruments, props, dlc; }

    static readonly string[] Members = { "john", "paul", "george", "ringo" };
    static readonly string[] Classics = { "cavern", "sullivan", "shea", "budokan01", "revolver01", "straw", "sgtpepper", "love", "walrus01", "yellow01", "sixtyeight", "sixtynine", "rooftop" };
    static readonly string[] Order = { "cavern", "sullivan", "shea", "budokan", "revolver", "straw", "sgtpepper", "love", "walrus", "yellow", "sixtyeight", "sixtynine", "rooftop" };
    static readonly string[] OrderNames = { "Cavern", "Ed Sullivan", "Shea Stadium", "Budokan", "Revolver", "Strawberry Fields", "Sgt. Pepper", "All You Need Is Love", "Walrus", "Yellow Submarine", "1968", "1969", "Rooftop" };
    // what each of them gets: first what he plays in the game's songs, most played first, then what else suits him
    static readonly Dictionary<string, string[]> His = new Dictionary<string, string[]>
    {
        { "john", new[] { "guitar_rh_epi65casino_strip", "guitar_rh_epi65casino_burst", "guitar_rh_gibson62j160", "guitar_rh_ricken_325bigsby", "guitar_rh_ricken64_325", "guitar_rh_ricken_325bigsbyblack", "guitar_rh_martin_d28", "guitar_rh_fender_vi_sunburst", "guitar_rh_gibson_j160e_stripped",
            "guitar_rh_gibson62j160_shea", "guitar_rh_gibson_j160e_paint", "guitar_rh_gibson_sg_cherry", "guitar_rh_fender_strat_blue", "guitar_rh_ricken_325_1996_fireglo", "guitar_rh_gibson_j200", "guitar_rh_framus_12", "guitar_rh_ramirez_classical" } },
        { "paul", new[] { "bass_lh_hofner63_pick", "bass_lh_hofner63_nopick", "bass_lh_hofner61_pick", "bass_lh_ricken_4001s_stripped", "bass_lh_ricken_4001s_fireglo", "bass_lh_ricken_4001s_painted", "guitar_lh_epi_casino_sunburst", "guitar_lh_fender_esquire_sunburst", "bass_lh_fender_jazz_sunburst", "guitar_lh_epi_texan", "guitar_rh_gibson_lespaul_red_mirrored" } },
        { "george", new[] { "guitar_rh_gibson_lespaul_red", "guitar_rh_epi65casino_burst", "guitar_rh_fender69tele", "guitar_rh_gretsch57duo", "guitar_rh_gretsch63tenn", "guitar_rh_gretsch62chet", "guitar_rh_ricken360_12", "guitar_rh_ricken360_12_fireglo", "guitar_rh_gibson_sg_cherry", "guitar_rh_fender_strat_rocky", "guitar_rh_gibson_j200",
            "guitar_rh_fender_strat_blue", "guitar_rh_gibson62j160", "guitar_rh_framus_12" } },
        { "ringo", new[] { "drum_sullivan", "drum_wii_premier", "drum_shea", "drum_pepper", "drum_rooftop", "drum_budokan", "drum_dream03", "drum_dream02", "drum_cavern", "drum_dream04", "drum_dream01" } },
    };
    static readonly string[,] PropList =
    {
        { "Mics", "mic_cavern", "Cavern" }, { "Mics", "mic_sullivan", "Ed Sullivan" }, { "Mics", "mic_shea", "Shea Stadium" }, { "Mics", "mic_budokan", "Budokan" }, { "Mics", "mic_rooftop", "Rooftop" },
        { "Mics", "mic_neumann_u47", "Neumann U47" }, { "Mics", "mic_neumann_u47_boom", "Neumann U47 hanging" }, { "Mics", "mic_akg_c12", "AKG C12" }, { "Mics", "mic_akg_d19", "AKG D19" },
        { "Drum Mics", "mic_drum_overhead", "Drum overhead" }, { "Drum Mics", "mic_neumann_km54", "Neumann KM54" }, { "Drum Mics", "mic_neumann_km56", "Neumann KM56" }, { "Drum Mics", "mic_akg_d19_c", "AKG D19 C" },
        { "Amps", "amp_ac30_black", "Vox AC30" }, { "Amps", "amp_ac30_blonde", "Vox AC30 blonde" }, { "Amps", "amp_super_beatle", "Vox Super Beatle" }, { "Amps", "amp_ac100_guitar", "Vox AC100" }, { "Amps", "amp_ac100_bass", "Vox AC100 bass" }, { "Amps", "amp_ac50_supertwin", "Vox AC50 Super Twin" }, { "Amps", "amp_vox_7120", "Vox 7120" }, { "Amps", "amp_fender_bassman", "Fender Bassman" }, { "Amps", "amp_fender_twin", "Fender Twin Reverb" },
        { "Desks", "desk_emi_redd", "EMI REDD desk" }, { "Desks", "desk_emi_tg", "EMI TG desk" },
    };

    // amps to begin with, different ones for everybody. Ringo needs none
    static readonly Dictionary<string, string[]> HisAmps = new Dictionary<string, string[]>
    {
        { "john", new[] { "amp_ac30_black", "amp_ac50_supertwin", "amp_super_beatle", "amp_fender_twin" } }, { "paul", new[] { "amp_ac100_bass", "amp_fender_bassman" } }, { "george", new[] { "amp_ac30_blonde", "amp_ac100_guitar", "amp_vox_7120" } }, { "ringo", new string[0] },
    };
    static List<string> HisProps(string member) { return AllProps.Where(p => p.StartsWith("amp_") ? HisAmps[member].Contains(p) : Kind(p) != "Drum Mics" || member == "ringo").ToList(); }
    static string Kind(string prop) { return Enumerable.Range(0, PropList.GetLength(0)).Where(i => PropList[i, 1] == prop).Select(i => PropList[i, 0]).FirstOrDefault(); }

    Settings set; bool others; int who; Vector2 scroll; bool more, folders, swap; string[] outfits = new string[0], instruments = new string[0], swaps = new string[0]; string scanned = "";

    [MenuItem("TBRB/Beatle Maker")]
    static void Open() { var w = GetWindow<TBRBBeatleMaker>("Beatle Maker"); w.minSize = new Vector2(420, 520); w.Show(); }

    static string Work { get { return Path.GetFullPath(TBRBAvatarBuilder.Home) + "/_work~"; } }
    static string File_ { get { return Work + "/settings.json"; } }

    void OnEnable()
    {
        try { set = JsonUtility.FromJson<Settings>(File.ReadAllText(File_)); } catch { }
        if (set == null) set = new Settings { version = 3 };
        if (set.version < 2)                                             // everybody used to start with all six amps
        {
            string[] six = { "amp_ac100_guitar", "amp_ac100_bass", "amp_ac50_supertwin", "amp_vox_7120", "amp_fender_bassman", "amp_fender_twin" };
            foreach (var p in set.picks) if (six.All(p.props.Contains)) p.props = HisProps(p.member);
            set.version = 2; if (set.game != "") Store();
        }
        if (set.version < 3)                                             // whoever still had exactly the shorter list gets the longer one
        {
            foreach (var p in set.picks.Where(x => His.ContainsKey(x.member)))
            {
                int first = p.member == "john" || p.member == "paul" ? 9 : 11; var his = His[p.member];
                if (Same(p.instruments, his.Take(first))) p.instruments = his.ToList();
            }
            set.version = 3; if (set.game != "") Store();
        }
        if (set.blender == "" || !File.Exists(set.blender)) set.blender = FindBlender();
        folders = !Ready;
    }

    void Store() { Directory.CreateDirectory(Work); File.WriteAllText(File_, JsonUtility.ToJson(set, true)); }

    static string FindBlender()
    {
        foreach (var root in new[] { Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles) + "/Blender Foundation" })
            if (Directory.Exists(root))
            {
                var f = Directory.GetDirectories(root).OrderByDescending(d => d).Select(d => d + "/blender.exe").FirstOrDefault(File.Exists);
                if (f != null) return f.Replace('\\', '/');
            }
        return "";
    }

    bool Ready
    {
        get { if (EditorApplication.timeSinceStartup > readyAt) { readyAt = EditorApplication.timeSinceStartup + 1; ready = Directory.Exists(set.game + "/char") && File.Exists(set.blender); } return ready; }
    }
    bool ready; double readyAt;
    string Member { get { return Members[who]; } }

    Picks Mine
    {
        get
        {
            var p = set.picks.FirstOrDefault(x => x.member == Member);
            if (p == null)
            {
                p = new Picks { member = Member, outfits = outfits.ToList(), instruments = His[Member].Where(CanHave).ToList(), props = HisProps(Member) };
                if (outfits.Length > 0) set.picks.Add(p);
            }
            return p;
        }
    }

    void Scan()
    {
        string key = set.game + set.wii + Member; if (scanned == key) return; scanned = key;
        Func<string, IEnumerable<string>> files = d => Directory.Exists(set.game + d) ? Directory.GetFiles(set.game + d, "*.milo_xbox").Select(Path.GetFileNameWithoutExtension) : new string[0];
        outfits = files("/char/" + Member + "/outfit/gen").Where(o => !o.EndsWith("_alt") && !o.EndsWith("_hdp") && !o.StartsWith("silhouette"))
            .OrderBy(o => { int i = Array.FindIndex(Order, o.StartsWith); return i < 0 ? 99 : i; }).ThenBy(o => o).ToArray();
        var all = files("/char/instrument/gen").Where(i => !i.Contains("silhouette") && (i.StartsWith("drum_") || i.StartsWith("guitar_") || i.StartsWith("bass_"))).OrderBy(i => i).ToList();
        if (File.Exists(set.wii + "/char/instrument/gen/drum_cavern.milo_wii")) all.Insert(0, "drum_wii_premier");
        if (all.Contains("guitar_rh_gibson_j160e_stripped") && File.Exists(set.game + "/world/shea/gen/shea.milo_xbox")) all.Insert(all.IndexOf("guitar_rh_gibson62j160") + 1, "guitar_rh_gibson62j160_shea");       // the add-on puts this one together
        string hand = Member == "paul" ? "_lh_" : "_rh_";
        Func<string, bool> own = i => Member == "ringo" ? i.StartsWith("drum_") : i.Contains(hand);
        instruments = all.Where(own).ToArray();
        swaps = all.Where(i => !own(i)).Select(i => i.StartsWith("drum_") || i.Contains(hand) ? i : i + "_mirrored").ToArray();
        var has = TBRBAvatarBuilder.Has(Member); if (has == null) return;                // without the game files: what he's got is all there is to pick from
        if (outfits.Length == 0) outfits = has[0].OrderBy(o => { int i = Array.FindIndex(Order, o.StartsWith); return i < 0 ? 99 : i; }).ThenBy(o => o).ToArray();
        if (instruments.Length == 0 && swaps.Length == 0) { instruments = has[1].Where(i => own(i) && !i.EndsWith("_mirrored")).ToArray(); swaps = has[1].Except(instruments).ToArray(); }
    }

    // custom songs that bring clothes: id -> title. An outfit of theirs is called dlc_<id>, and dlc_<id>_studio if the studio has one of its own
    Dictionary<string, string> songs = new Dictionary<string, string>(); string songsFrom = "";
    void Songs()
    {
        if (songsFrom == set.dlc) return; songsFrom = set.dlc; songs.Clear(); string f = set.dlc + "/songs.dta"; if (set.dlc == "" || !File.Exists(f)) return;
        string t = File.ReadAllText(f, System.Text.Encoding.GetEncoding("iso-8859-1")); var at = System.Text.RegularExpressions.Regex.Matches(t, "\\((\\w+)\\s+\\(name\\s+\"([^\"]+)\"");
        for (int i = 0; i < at.Count; i++)
        {
            string body = t.Substring(at[i].Index, (i + 1 < at.Count ? at[i + 1].Index : t.Length) - at[i].Index);
            if (body.Contains("chars_dir") && body.Contains("diffuse_tex")) songs[at[i].Groups[1].Value] = at[i].Groups[2].Value;
        }
    }
    static bool OfSong(string o) { return o.StartsWith("dlc_"); }
    static IEnumerable<string> Both(IEnumerable<string> picked) { return picked.SelectMany(o => OfSong(o) ? new[] { o, o + "_studio" } : new[] { o }); }
    string SongName(string o) { string n; return songs.TryGetValue(o.Substring(4), out n) ? n : o.Substring(4); }
    string[] MySongs(Picks p) { return p.outfits.Where(o => OfSong(o) && songs.ContainsKey(o.Substring(4))).Select(o => o.Substring(4)).ToArray(); }

    static string OutfitName(string o)
    {
        int i = Array.FindIndex(Order, o.StartsWith); if (i < 0) return o;
        string n = o.Substring(Order[i].Length).TrimStart('0'); return OrderNames[i] + (n == "" ? "" : " " + n);
    }

    void Grid(IEnumerable<string> ids, Func<string, string> name, List<string> on)
    {
        int cols = Mathf.Max(1, (int)((position.width - 30) / 190)), c = 0;
        EditorGUILayout.BeginHorizontal();
        foreach (var id in ids)
        {
            if (c++ == cols) { EditorGUILayout.EndHorizontal(); EditorGUILayout.BeginHorizontal(); c = 1; }
            bool was = on.Contains(id), now = GUILayout.Toggle(was, new GUIContent(name(id), id), GUILayout.Width(186));
            if (now != was) { if (now) on.Add(id); else on.Remove(id); Store(); }
        }
        EditorGUILayout.EndHorizontal();
    }

    // more or fewer of these than the outfits bring
    void Extras(Picks p)
    {
        var all = TBRBAvatarBuilder.Extras(Member, Both(p.outfits).ToArray(), p.extrasOff, p.extrasOn); if (all.Count == 0) return;
        extras = EditorGUILayout.Foldout(extras, "Hair & extras (" + string.Join(", ", all.Select(g => g.items.Count(c => c.on) + " of " + g.items.Count + " " + g.name.ToLower())) + ")", true); if (!extras) return;
        EditorGUILayout.BeginHorizontal(); GUILayout.FlexibleSpace(); GUILayout.Label("All kinds:", EditorStyles.miniLabel); foreach (int k in new[] { 0, 1, 2 }) if (GUILayout.Button(Ways[k], EditorStyles.miniButton)) foreach (var g in all) Way(p, g, k); EditorGUILayout.EndHorizontal();
        foreach (var g in all)
        {
            EditorGUILayout.BeginHorizontal(); GUILayout.Label(g.name + "  (" + g.items.Count(c => c.on) + " of " + g.items.Count + ")", EditorStyles.miniBoldLabel); GUILayout.FlexibleSpace();
            foreach (int k in new[] { 0, 1, 2 }) if (GUILayout.Button(Ways[k], EditorStyles.miniButton)) Way(p, g, k);
            EditorGUILayout.EndHorizontal();
            int cols = Mathf.Max(1, (int)((position.width - 30) / 190)), n = 0; EditorGUILayout.BeginHorizontal();
            foreach (var c in g.items)
            {
                if (n++ == cols) { EditorGUILayout.EndHorizontal(); EditorGUILayout.BeginHorizontal(); n = 1; }
                bool now = GUILayout.Toggle(c.on, new GUIContent(c.label, c.why), GUILayout.Width(186)); if (now != c.on) { One(p, c, now); Store(); }
            }
            EditorGUILayout.EndHorizontal();
        }
    }
    bool extras, custom; static readonly string[] Ways = { "Match outfits", "All", "None" };
    static void One(Picks p, TBRBAvatarBuilder.Choice c, bool on)
    {
        p.extrasOff.Remove(c.id); p.extrasOn.Remove(c.id); if (on != c.extra) (on ? p.extrasOn : p.extrasOff).Add(c.id);
    }
    void Way(Picks p, TBRBAvatarBuilder.Group g, int k)
    {
        foreach (var c in g.items)
        {
            p.extrasOff.Remove(c.id); p.extrasOn.Remove(c.id);
            if (k == 1) p.extrasOn.Add(c.id); if (k == 2) p.extrasOff.Add(c.id);
        }
        Store();
    }

    void Title(string t, List<string> on, params KeyValuePair<string, IEnumerable<string>>[] sets)
    {
        EditorGUILayout.Space(8);
        EditorGUILayout.BeginHorizontal();
        GUILayout.Label(t + "  (" + on.Count + ")", EditorStyles.boldLabel);
        GUILayout.FlexibleSpace();
        foreach (var s in sets) if (GUILayout.Button(s.Key, EditorStyles.miniButton)) { on.Clear(); on.AddRange(s.Value); Store(); }
        EditorGUILayout.EndHorizontal();
    }
    static KeyValuePair<string, IEnumerable<string>> S(string n, IEnumerable<string> v) { return new KeyValuePair<string, IEnumerable<string>>(n, v.ToArray()); }

    string PathField(string label, string v, bool file)
    {
        EditorGUILayout.BeginHorizontal();
        string n = EditorGUILayout.TextField(label, v);
        if (GUILayout.Button("...", GUILayout.Width(28)))
        {
            string p = file ? EditorUtility.OpenFilePanel(label, "", "exe") : EditorUtility.OpenFolderPanel(label, v, "");
            if (p != "") n = p;
        }
        EditorGUILayout.EndHorizontal();
        if (n != v) { scanned = ""; }
        return n;
    }

    void OnGUI()
    {
        Scan(); Songs();
        EditorGUILayout.Space(6);
        int w = GUILayout.Toolbar(who, new[] { "John", "Paul", "George", "Ringo" }, GUILayout.Height(30));
        if (w != who) { who = w; Scan(); }
        scroll = EditorGUILayout.BeginScrollView(scroll);
        folders = EditorGUILayout.Foldout(folders, "Game files and Blender", true);
        if (folders)
        {
            EditorGUI.BeginChangeCheck();
            set.game = PathField("Xbox game files", set.game, false);
            set.ps3 = PathField("PS3 game files", set.ps3, false);
            set.wii = PathField("Wii game files", set.wii, false);
            set.dlc = PathField("Custom songs", set.dlc, false);
            set.blender = PathField("Blender", set.blender, true);
            if (EditorGUI.EndChangeCheck()) { readyAt = 0; Store(); }
        }
        if (!Ready) EditorGUILayout.HelpBox("Point it at the Xbox game files (the folder that holds \"char\") and at blender.exe. The PS3 files are optional: they add the PS3 look. So are the Wii files: they have Ringo's real Cavern kit, the Premier. And so are custom songs, for the clothes in them: the folder with songs.dta.", MessageType.Info);
        var p = Mine; string he = char.ToUpper(Member[0]) + Member.Substring(1);
        var made = AssetDatabase.LoadAssetAtPath<GameObject>(TBRBAvatarBuilder.Home + "/" + Member + "/" + he + ".prefab"); var has = made ? TBRBAvatarBuilder.Has(Member) : null;
        bool idle = !TBRBMakerJob.Busy && !EditorApplication.isPlayingOrWillChangePlaymode; var every = Every(); bool full = has != null && outfits.All(has[0].Contains) && every.All(has[1].Contains) && AllProps.All(has[2].Contains) && MySongs(p).All(has[3].Contains);
        EditorGUILayout.Space(6);
        GUILayout.Label("1.  Everything from the game, once", EditorStyles.boldLabel);
        EditorGUILayout.LabelField(has == null ? "Blender reads every outfit, hair, instrument, mic and amp he has and makes one big " + he + ". You only do this once." : he + " has " + Count(has) + (full ? ". That's everything, so Blender isn't needed any more." : ". There's more in the game files."), EditorStyles.wordWrappedMiniLabel);
        if (!full || set.noSwaps)
        {
            bool sw = EditorGUILayout.ToggleLeft(Member == "ringo" ? "Guitars too" : "Drums and the other hand's guitars too", !set.noSwaps, EditorStyles.miniLabel); if (sw == set.noSwaps) { set.noSwaps = !sw; Store(); }
        }
        using (new EditorGUI.DisabledScope(!Ready || !idle || outfits.Length == 0))
            if (GUILayout.Button(has == null ? "Get everything" : full ? "Get everything again" : "Get the rest", full ? EditorStyles.miniButton : GUI.skin.button, GUILayout.Height(full ? 18 : 30))) MakeAll();
        if (TBRBMakerJob.Status != "") EditorGUILayout.HelpBox(TBRBMakerJob.Status, TBRBMakerJob.Failed ? MessageType.Error : MessageType.Info);
        EditorGUILayout.Space(8);
        GUILayout.Label("2.  Tick what this one gets", EditorStyles.boldLabel);
        using (new EditorGUI.DisabledScope(TBRBMakerJob.Busy))
        {
            Title("Outfits", p.outfits, S("Classics", Classics.Where(outfits.Contains).Concat(p.outfits.Where(OfSong))), S("All", outfits.Concat(p.outfits.Where(OfSong))), S("None", new string[0]));
            Grid(outfits, OutfitName, p.outfits);
            var theirs_ = songs.Keys.Select(x => "dlc_" + x).Union(has == null ? new string[0] : has[3].Select(x => "dlc_" + x)).ToArray();
            if (theirs_.Length > 0)
            {
                custom = EditorGUILayout.Foldout(custom, "Clothes from custom songs (" + theirs_.Count(p.outfits.Contains) + "/" + theirs_.Length + ")", true);
                if (custom) Grid(theirs_, SongName, p.outfits);
            }
            EditorGUILayout.LabelField("Hair, moustaches, glasses, hats and headphones go with the outfits you tick, unless you pick your own here:", EditorStyles.miniLabel);
            Extras(p);
            var his = His[Member].Where(CanHave).ToArray(); var theirs = swaps.Except(his).ToArray();
            Title("Instruments", p.instruments, S("His", his), S("All", instruments.Union(his).Union(p.instruments.Intersect(swaps))), S("None", new string[0]));
            Grid(his, TBRBAvatarBuilder.InstName, p.instruments);
            var rest = instruments.Except(his).ToArray();
            if (rest.Length > 0)
            {
                more = EditorGUILayout.Foldout(more, "More of the game's (" + rest.Count(p.instruments.Contains) + "/" + rest.Length + ")", true);
                if (more) Grid(rest, TBRBAvatarBuilder.InstName, p.instruments);
            }
            if (theirs.Length > 0)
            {
                swap = EditorGUILayout.Foldout(swap, "Everybody else's instruments (" + theirs.Count(p.instruments.Contains) + "/" + theirs.Length + ")", true);
                if (swap)
                {
                    if (Member != "ringo") { GUILayout.Label("Drums", EditorStyles.miniBoldLabel); Grid(theirs.Where(i => i.StartsWith("drum_")), TBRBAvatarBuilder.InstName, p.instruments); }
                    GUILayout.Label(Member == "ringo" ? "Guitars" : "The other hand's guitars, mirrored: headstock logos read backwards", EditorStyles.miniBoldLabel);
                    Grid(theirs.Where(i => !i.StartsWith("drum_")), TBRBAvatarBuilder.InstName, p.instruments);
                }
            }
            if (Member == "ringo") EditorGUILayout.LabelField("Sticks, pedals and pinned feet come with any kit.", EditorStyles.miniLabel);
            foreach (var kind in Member == "ringo" ? new[] { "Drum Mics", "Mics", "Amps", "Desks" } : new[] { "Mics", "Amps", "Drum Mics", "Desks" })
            {
                var ids = Enumerable.Range(0, PropList.GetLength(0)).Where(i => PropList[i, 0] == kind).ToDictionary(i => PropList[i, 1], i => PropList[i, 2]);
                var mine = kind == "Amps" ? ids.Keys.Where(HisAmps[Member].Contains).ToArray() : ids.Keys.ToArray(); var rest_ = ids.Keys.Except(mine).ToArray();
                EditorGUILayout.Space(8); EditorGUILayout.BeginHorizontal(); GUILayout.Label(kind + (kind == "Mics" ? " (dropped in the world)" : ""), EditorStyles.boldLabel); GUILayout.FlexibleSpace();
                foreach (var s in new[] { S("His", HisProps(Member).Where(ids.ContainsKey)), S("All", ids.Keys), S("None", new string[0]) }) if (GUILayout.Button(s.Key, EditorStyles.miniButton)) { p.props.RemoveAll(ids.ContainsKey); p.props.AddRange(s.Value); Store(); }
                EditorGUILayout.EndHorizontal(); Grid(mine, i => ids[i], p.props);
                if (rest_.Length > 0 && (others = EditorGUILayout.Foldout(others, (mine.Length == 0 ? "He doesn't need one, but he can have" : "The others' amps") + " (" + rest_.Count(p.props.Contains) + "/" + rest_.Length + ")", true))) Grid(rest_, i => ids[i], p.props);
            }
        }
        EditorGUILayout.EndScrollView();

        EditorGUILayout.Space(4);
        using (new EditorGUI.DisabledScope(set.ps3 == ""))
        {
            int look = EditorGUILayout.Popup("Console look", set.ps3Look && set.ps3 != "" ? 1 : 0, new[] { "Xbox 360", "PS3" });
            if (look == 1 != set.ps3Look && set.ps3 != "") { set.ps3Look = look == 1; Store(); }
        }
        var lacks = has == null ? new string[0] : outfits.Where(p.outfits.Contains).Except(has[0]).Select(OutfitName).Concat(MySongs(p).Except(has[3]).Select(x => songs[x])).Concat(Wanted(p).Except(has[1]).Select(TBRBAvatarBuilder.InstName)).ToArray();
        if (lacks.Length > 0) EditorGUILayout.HelpBox("He hasn't got these yet, so they won't be on him: " + string.Join(", ", lacks.Take(6)) + (lacks.Length > 6 ? " and " + (lacks.Length - 6) + " more" : "") + ". Press \"Get the rest\" at the top for them.", MessageType.Warning);
        if (p.outfits.Count > 6 || Wanted(p).Length > 6) EditorGUILayout.HelpBox("That's a lot to upload. Fewer outfits and instruments make him quicker to load for everybody.", MessageType.None);
        string title = EditorGUILayout.TextField(new GUIContent("Name (optional)", "Empty: he's named after his outfits"), p.title); if (title != p.title) { p.title = title; Store(); }
        GUILayout.Label("3.  Everything that isn't ticked is deleted from him, menus too. The big " + he + " keeps it all.", EditorStyles.wordWrappedMiniLabel);
        EditorGUILayout.BeginHorizontal(); EditorGUI.BeginChangeCheck();
        set.noPC = !EditorGUILayout.ToggleLeft(new GUIContent("PC", "With the game's own shader, at 0"), !set.noPC, GUILayout.Width(50));
        set.noQuest = !EditorGUILayout.ToggleLeft(new GUIContent("Quest", "What Quest and phones can show, at x -10. Upload both under the same blueprint ID"), !set.noQuest, GUILayout.Width(64));
        using (new EditorGUI.DisabledScope(set.noQuest)) set.bright = EditorGUILayout.Popup(set.bright ? 1 : 0, new[] { "Quest looks like the game", "Quest looks bright" }) == 1;
        using (new EditorGUI.DisabledScope(set.noQuest)) set.polys = EditorGUILayout.Popup(set.polys, new[] { "Fewer polys, so more fits", "Every poly", "Fewest polys" });
        if (EditorGUI.EndChangeCheck()) Store(); EditorGUILayout.EndHorizontal();
        if (!set.noQuest && (p.outfits.Count > 2 || Wanted(p).Length > 3)) EditorGUILayout.HelpBox("Quest avatars can be 10 MB at most. When he's made, it says about how big he came out. Everybody shares one texture for all clothes, so more outfits make each of them blurrier.", MessageType.Info);
        EditorGUILayout.BeginHorizontal();
        using (new EditorGUI.DisabledScope(has == null || !idle || set.noPC && set.noQuest || !Both(p.outfits).Any(has[0].Contains)))
            if (GUILayout.Button("Put my " + he + " in the scene", GUILayout.Height(34)))
            {
                Store();
                try
                {
                    var pc = TBRBAvatarBuilder.Version(Member, Both(p.outfits).ToArray(), p.instruments, p.props, p.extrasOff, p.extrasOn, p.title); string said = pc.name; float mb = 0; pc.transform.position = Vector3.zero;
                    if (!set.noQuest) { said = TBRBAvatarBuilder.Quest(pc, set.bright, new[] { 1, 0, 2 }[Mathf.Clamp(set.polys, 0, 2)]).name; mb = TBRBAvatarBuilder.QuestMB; if (set.noPC) DestroyImmediate(pc); else said = pc.name + " and his Quest one are"; }
                    TBRBMakerJob.Say(said + (said.EndsWith(" are") ? "" : " is") + " in your scene, ready to upload." + (mb > 0 ? " The Quest one is about " + mb.ToString("0.0") + " MB, and 10 is the most." + (mb > 9.5f ? " That's too close: untick something, or pick Fewest polys." : "") : "") + (set.noQuest || set.noPC ? "" : " Upload the PC one first: the Quest one takes over its blueprint ID, then switch the platform to Android and upload that one."), false);
                }
                catch (Exception e) { TBRBMakerJob.Say("That didn't work: " + e.Message, true); Debug.LogException(e); }
                GUIUtility.ExitGUI();
            }
        using (new EditorGUI.DisabledScope(made == null || !idle))
            if (GUILayout.Button("Take pictures", GUILayout.Height(34), GUILayout.Width(100))) TBRBAvatarBuilder.TakePictures(Member);
        EditorGUILayout.EndHorizontal();
        EditorGUILayout.Space(4);
    }

    static bool Same(IEnumerable<string> a, IEnumerable<string> b) { return new HashSet<string>(a).SetEquals(b); }
    static string Many(int n, string what) { return n + " " + what + (n == 1 ? "" : "s"); }
    static string Count(string[][] h) { return Many(h[0].Length, "outfit") + ", " + Many(h[1].Length, "instrument") + " and " + Many(h[2].Length, "prop"); }
    string[] Wanted(Picks p) { return His[Member].Concat(instruments).Concat(swaps).Distinct().Where(i => p.instruments.Contains(i) && (instruments.Contains(i) || swaps.Contains(i))).ToArray(); }

    static string[] AllProps { get { return Enumerable.Range(0, PropList.GetLength(0)).Select(i => PropList[i, 1]).ToArray(); } }
    bool CanHave(string i) { return instruments.Contains(i) || swaps.Contains(i); }
    string[] Every() { return His[Member].Where(CanHave).Concat(instruments).Concat(set.noSwaps ? new string[0] : swaps).Distinct().ToArray(); }

    // everything he can have, plus anything he's got already
    void MakeAll()
    {
        Store(); var has = TBRBAvatarBuilder.Has(Member); var got = has == null ? new string[0] : has[1].Where(i => instruments.Contains(i) || swaps.Contains(i));
        var job = new Job { root = set.game, ps3_root = set.ps3, wii_root = set.wii, out_dir = Work + "/out", member = Member, log = Work + "/" + Member + ".log",
            outfits = outfits, instruments = Every().Union(got).ToArray(), props = AllProps, dlc_root = set.dlc, dlc = (has == null ? new string[0] : has[3]).Union(MySongs(Mine)).Where(songs.ContainsKey).ToArray() };
        Directory.CreateDirectory(job.out_dir);
        File.WriteAllText(Work + "/" + Member + ".json", JsonUtility.ToJson(job, true));
        TBRBMakerJob.Start(Member, set.blender, Work, set.ps3Look && set.ps3 != "");
    }

    void OnInspectorUpdate() { if (TBRBMakerJob.Busy) Repaint(); }
}

// the background Blender, then the build. Survives Unity reloading its scripts halfway
[InitializeOnLoad]
public static class TBRBMakerJob
{
    static string status = ""; static double next;
    public static bool Failed;
    public static bool Busy { get { return SessionState.GetString("TBRB.job", "") != ""; } }
    public static string Status { get { return status; } }

    static TBRBMakerJob() { EditorApplication.update += Tick; }

    public static void Say(string s, bool failed) { status = s; Failed = failed; }

    public static void Start(string member, string blender, string work, bool ps3)
    {
        string job = (work + "/" + member + ".json").Replace('/', '\\'), l = work + "/" + member + ".log";
        if (File.Exists(l)) File.Delete(l);
        var p = Process.Start(new ProcessStartInfo(blender, "-b --python-expr \"import tbrb_clip_importer.unity_wardrobe as w; w.run_job(r'" + job + "')\"") { UseShellExecute = false, CreateNoWindow = true });
        SessionState.SetInt("TBRB.pid", p.Id); SessionState.SetString("TBRB.work", work); SessionState.SetBool("TBRB.ps3", ps3); SessionState.SetString("TBRB.job", member);
        status = "Blender is reading the game files..."; Failed = false;
    }

    static bool Alive(int pid) { try { return !Process.GetProcessById(pid).HasExited; } catch { return false; } }

    static void Tick()
    {
        string member = SessionState.GetString("TBRB.job", "");
        if (member == "" || EditorApplication.timeSinceStartup < next || EditorApplication.isCompiling || EditorApplication.isUpdating) return;
        next = EditorApplication.timeSinceStartup + .5;
        string work = SessionState.GetString("TBRB.work", ""), text = "";
        try { using (var f = new StreamReader(new FileStream(work + "/" + member + ".log", FileMode.Open, FileAccess.Read, FileShare.ReadWrite))) text = f.ReadToEnd(); } catch (IOException) { }
        bool done = text.Contains("\nDONE"), bad = text.Contains("\nFAILED") || !done && !Alive(SessionState.GetInt("TBRB.pid", 0));
        if (!done && !bad)
        {
            var lines = text.Trim().Split('\n');
            status = "Blender is reading the game files... " + (text == "" ? "" : "(" + lines.Length + ")\n" + lines.Last().Trim());
            return;
        }
        if (done && EditorUtility.scriptCompilationFailed) { status = "He's ready, but a script in this project has an error, and Unity can't build him until that's fixed. Look in the Console."; Failed = true; return; }
        SessionState.SetString("TBRB.job", "");
        if (bad)
        {
            Failed = true;
            status = text == "" ? "Blender closed without doing anything. Is the TBRB add-on 2.7 or newer installed and switched on in it?" : "That didn't work:\n" + string.Join("\n", text.Trim().Split('\n').Reverse().Take(4).Reverse());
            Debug.LogError("[TBRB] " + text);
            return;
        }
        try
        {
            var go = TBRBAvatarBuilder.MakeBeatle(TBRBAvatarBuilder.Bring(work + "/out/" + member, member), SessionState.GetBool("TBRB.ps3", false));
            status = go.name + " has everything now. Tick what you want below and put him in the scene."; Failed = false;
            EditorGUIUtility.PingObject(go);
            Debug.Log("[TBRB] " + text + "\n" + TBRBAvatarBuilder.LastLog);
        }
        catch (Exception e) { Failed = true; status = "Building him in Unity didn't work: " + e.Message; Debug.LogException(e); }
    }
}

public static partial class TBRBAvatarBuilder
{
    // Blender's finished export into Assets: only what changed, and out with what it no longer uses
    static string[] stale = new string[0];
    public static string Bring(string from, string member)
    {
        string dir = Home + "/" + member, to = Path.GetFullPath(dir);
        var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(from + "/manifest.json"));
        var old = File.Exists(to + "/manifest.json") ? JsonUtility.FromJson<Manifest>(File.ReadAllText(to + "/manifest.json")).files : null;
        // what he no longer uses goes once his prefab has been made without it
        stale = (old ?? new string[0]).Except(man.files).Select(f => dir + "/" + f).ToArray();
        AssetDatabase.StartAssetEditing();
        try
        {
            foreach (var f in man.files.Concat(new[] { "manifest.json" }))
            {
                string a = from + "/" + f, b = to + "/" + f;
                Directory.CreateDirectory(Path.GetDirectoryName(b));
                if (File.Exists(b) && new FileInfo(a).Length == new FileInfo(b).Length && File.ReadAllBytes(a).SequenceEqual(File.ReadAllBytes(b))) continue;
                File.Copy(a, b, true);
            }
        }
        finally { AssetDatabase.StopAssetEditing(); }
        AssetDatabase.Refresh();
        return dir;
    }
}
#endif
#endif
