// "Swap Arms": the game has two pairs of arms for him. The short ones are only hands, for long sleeves, and the long ones have forearms too.
// They have a layer of their own that goes by the outfit, and a switch in the Clothes menu that puts the other pair on.
// TBRB > Add Swap Arms does it for avatars that are already made, PC and Quest: only their switches change, so their upload IDs stay
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
#if VRC_SDK_VRCSDK3
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
#endif

public static partial class TBRBAvatarBuilder
{
    const string Short = "Hands_short", Long = "Hands_long";

    // sleeves that stop before the short arms start would leave him without forearms (the Cavern vest's are rolled up)
    static bool Bare(GameObject go, string outfit)
    {
        Func<string, Vector3[]> at = n => { var t = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).FirstOrDefault(x => x.name == n); return t && t.sharedMesh && t.sharedMesh.isReadable ? t.sharedMesh.vertices : new Vector3[0]; };
        var sleeve = at(outfit); var hand = at(Short); return sleeve.Length > 0 && hand.Length > 0 && sleeve.Max(v => Mathf.Abs(v.x)) < hand.Min(v => Mathf.Abs(v.x));
    }

#if VRC_SDK_VRCSDK3
    const string Swap = P + "SwapArms";

    // wears: an outfit's value in the menu, and whether it goes with the long ones
    static void ArmsLayer(AnimatorController fx, string shorts, string longs, Dictionary<int, bool> wears, bool startLong)
    {
        Param(fx, Swap, AnimatorControllerParameterType.Bool); var sm = Layer(fx, "Arms"); var states = new AnimatorState[2];
        for (int k = 0; k < 2; k++)
        {
            var c = new AnimationClip { name = k == 1 ? "Arms long" : "Arms short" }; foreach (var on in new[] { false, true }) AnimationUtility.SetEditorCurve(c, EditorCurveBinding.FloatCurve(on ? longs : shorts, typeof(GameObject), "m_IsActive"), AnimationCurve.Constant(0, 1 / 60f, on == (k == 1) ? 1 : 0));
            AssetDatabase.AddObjectToAsset(c, fx); states[k] = State(sm, k == 1 ? "Long" : "Short", c);
        }
        sm.defaultState = states[startLong ? 1 : 0];
        foreach (var w in wears.OrderBy(x => x.Key)) foreach (var other in new[] { false, true }) Any(sm, states[w.Value != other ? 1 : 0], 0, false).Eq(P + "Outfit", w.Key).If(Swap, other);
        EditorUtility.SetDirty(fx);
    }

    static AnimatorController Fx(GameObject go)
    {
        var d = go ? go.GetComponent<VRCAvatarDescriptor>() : null; return d && d.baseAnimationLayers != null ? d.baseAnimationLayers.Where(l => l.type == VRCAvatarDescriptor.AnimLayerType.FX).Select(l => l.animatorController as AnimatorController).FirstOrDefault(c => c) : null;
    }

    static IEnumerable<KeyValuePair<int, AnimatorState>> Suits(AnimatorController fx)
    {
        var l = fx ? fx.layers.FirstOrDefault(x => x.name == "Clothes") : null; if (l == null) yield break;
        foreach (var t in l.stateMachine.anyStateTransitions) foreach (var c in t.conditions) if (c.parameter == P + "Outfit" && c.mode == AnimatorConditionMode.Equals) yield return new KeyValuePair<int, AnimatorState>((int)c.threshold, t.destinationState);
    }

    static bool Puts(AnimationClip c, string name)
    {
        return AnimationUtility.GetCurveBindings(c).Any(b => b.propertyName == "m_IsActive" && b.path.Split('/').Last() == name && AnimationUtility.GetEditorCurve(c, b).Evaluate(0) > .5f);
    }

    static string Suit(AnimationClip c) { return AnimationUtility.GetCurveBindings(c).Where(b => b.propertyName == "m_IsActive" && b.path.Split('/').Last().StartsWith("Outfit_") && AnimationUtility.GetEditorCurve(c, b).Evaluate(0) > .5f).Select(b => b.path.Split('/').Last()).FirstOrDefault(); }

    // the arms he has with this outfit before anyone swaps them: true = the long ones. Null if he has no Arms layer
    public static bool? ArmsOf(GameObject go, string outfit)
    {
        var fx = Fx(go); var arms = fx ? fx.layers.FirstOrDefault(x => x.name == "Arms") : null; if (arms == null) return null;
        foreach (var s in Suits(fx)) { var c = s.Value.motion as AnimationClip; if (!c || Suit(c) != outfit) continue; foreach (var t in arms.stateMachine.anyStateTransitions) if (t.conditions.Any(x => x.parameter == P + "Outfit" && (int)x.threshold == s.Key) && t.conditions.Any(x => x.parameter == Swap && x.mode == AnimatorConditionMode.IfNot)) return t.destinationState.name == "Long"; }
        return null;
    }

    // for one that's already made. Doing it again changes nothing
    public static string ArmSwap(GameObject go)
    {
        var d = go.GetComponent<VRCAvatarDescriptor>(); var fx = Fx(go); if (!d || !fx || !Suits(fx).Any()) return "no TBRB clothes on him"; if (!AssetDatabase.GetAssetPath(fx).StartsWith(Home + "/")) return "his FX controller isn't one the Beatle Maker made";
        var shorts = go.transform.Find(Short); var longs = go.transform.Find(Long); if (!shorts || !longs) return "he only has one pair of arms. Make him again in TBRB > Beatle Maker, which keeps both now"; if (!d.expressionsMenu || !d.expressionParameters) return "he has no menu"; string said = "";
        if (!fx.layers.Any(l => l.name == "Arms"))
        {
            var wears = new Dictionary<int, bool>(); var clips = new HashSet<AnimationClip>();
            foreach (var s in Suits(fx).ToArray()) { var c = s.Value.motion as AnimationClip; if (!c) continue; string suit = Suit(c); bool own = Puts(c, Long), bare = !own && suit != null && Bare(go, suit); wears[s.Key] = own || bare; clips.Add(c); if (bare) said += ", " + s.Value.name + " gets the long ones by itself (its sleeves are short)"; }
            // his clothes don't touch his arms any more
            foreach (var c in clips) { foreach (var b in AnimationUtility.GetCurveBindings(c).Where(b => b.propertyName == "m_IsActive" && (b.path == Short || b.path == Long)).ToArray()) AnimationUtility.SetEditorCurve(c, b, null); EditorUtility.SetDirty(c); }
            var q = d.expressionParameters.parameters.FirstOrDefault(p => p.name == P + "Outfit"); bool start; if (!wears.TryGetValue(q == null ? 0 : (int)q.defaultValue, out start)) start = longs.gameObject.activeSelf;
            ArmsLayer(fx, Short, Long, wears, start);
            foreach (var x in new[] { shorts, longs }) if (x.gameObject.activeSelf != (x == longs == start)) { Undo.RecordObject(x.gameObject, "Swap Arms"); x.gameObject.SetActive(x == longs == start); PrefabUtility.RecordPrefabInstancePropertyModifications(x.gameObject); }
        }
        var ps = d.expressionParameters; if (!ps.parameters.Any(p => p.name == Swap)) { ps.parameters = ps.parameters.Concat(new[] { new VRCExpressionParameters.Parameter { name = Swap, valueType = VRCExpressionParameters.ValueType.Bool, defaultValue = 0, saved = true, networkSynced = true } }).ToArray(); EditorUtility.SetDirty(ps); }
        var menu = d.expressionsMenu.controls.Where(c => c.name == "Clothes" && c.subMenu).Select(c => c.subMenu).FirstOrDefault() ?? d.expressionsMenu;
        for (var m = menu; m; )
        {
            if (m.controls.Any(c => c.parameter != null && c.parameter.name == Swap)) break; var more = m.controls.Where(c => c.name == "More" && c.subMenu).Select(c => c.subMenu).FirstOrDefault();
            if (m.controls.Count < 8) { Toggle(m, "Swap Arms", Swap); EditorUtility.SetDirty(m); break; } if (!more) return "his Clothes menu is full"; m = more;
        }
        AssetDatabase.SaveAssets(); return "Swap Arms is in his Clothes menu" + said;
    }

    [MenuItem("TBRB/Add Swap Arms")]
    static void AddSwapArms()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; var all = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects().Where(g => Suits(Fx(g)).Any()).ToArray(); if (all.Length == 0) { Debug.LogWarning("[TBRB] There's no Beatle in this scene"); return; }
        foreach (var g in all) try { Debug.Log("[TBRB] " + g.name + ": " + ArmSwap(g)); } catch (Exception e) { Debug.LogException(e); }
    }
#endif
}
#endif
