// "Play For Me": the game plays his instrument for him. Made for desktop players, and it works in VR too: like an emote, it moves the whole body.
//
//   Action layer   where VRChat's emotes live, so it does nothing until it's switched on: the whole body plays while he
//                  stands still; when you walk, his legs are VRChat's own and the rest goes on playing.
//   FX layer       takes the instrument out, and works the drum kit in time with his hands.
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
using TrackingType = VRC.SDKBase.VRC_AnimatorTrackingControl.TrackingType;
#endif

public static partial class TBRBAvatarBuilder
{
    [Serializable] class Hit { public string pad; public float time; }
    [Serializable] class LoopInfo { public string name, kind, take; public float seconds; public Hit[] hits; public string[] kits; }

    static void ImportLoops(string fbx, string him, LoopInfo[] loops)
    {
        var mi = (ModelImporter)AssetImporter.GetAtPath(fbx);
        mi.importAnimation = true; mi.animationCompression = ModelImporterAnimationCompression.Optimal; mi.animationRotationError = mi.animationPositionError = loops.Any(l => l.kind == "drum") ? .03f : .1f; mi.animationScaleError = .5f;       // they were a quarter of a Quest avatar. A drummer's arms are fast, so his are finer
        mi.materialImportMode = ModelImporterMaterialImportMode.None;
        MakeHuman(mi, fbx, AssetDatabase.LoadAssetAtPath<GameObject>(him));
        mi.SaveAndReimport();
        var clips = mi.defaultClipAnimations;
        foreach (var c in clips)
        {
            c.name = c.name.Split('|').Last();
            c.loopTime = true;
            // he moves within the clip, the avatar itself stays where you put it
            c.lockRootRotation = c.lockRootHeightY = c.lockRootPositionXZ = true;
            c.keepOriginalOrientation = c.keepOriginalPositionY = c.keepOriginalPositionXZ = true;
        }
        mi.clipAnimations = clips;
        mi.SaveAndReimport();
        foreach (var l in loops) if (Find(fbx, l.take) == null) Log("MISSING loop " + l.name);
    }

#if VRC_SDK_VRCSDK3
    const float Settle = .6f;                                              // the emote before it gets this long to leave

    static AnimatorController SdkCopy(string name, string to)
    {
        string src = SdkController(name);
        AssetDatabase.DeleteAsset(to);
        return src != null && AssetDatabase.CopyAsset(src, to) ? AssetDatabase.LoadAssetAtPath<AnimatorController>(to) : null;
    }
    static string SdkController(string name)
    {
        return AssetDatabase.FindAssets(name + " t:AnimatorController").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("/" + name + ".controller"));
    }

    // when he may play: on his feet, not in an emote. In VR somebody may really be sitting down
    static void Ready(AnimatorState from, AnimatorState to)
    {
        foreach (bool vr in new[] { false, true })
        {
            var t = Go(from, to, 0).Eq(P + "Play", 0, false).Eq("VRMode", 0, !vr).Eq("VRCEmote", 0).If("AFK", false).If("Seated", false).If("Grounded", true);
            if (!vr) t.AddCondition(AnimatorConditionMode.Greater, .7f, "Upright");
        }
    }
    static void Stop(AnimatorState s, AnimatorState off, AnimatorState emote, float blend)
    {
        Go(s, emote, .1f).Eq("VRCEmote", 0, false); Go(s, emote, .1f).If("AFK", true);
        Go(s, off, blend).Eq(P + "Play", 0); Go(s, off, blend).If("Seated", true); Go(s, off, blend).If("Grounded", false);
        Go(s, off, blend).Eq("VRMode", 0).AddCondition(AnimatorConditionMode.Less, .65f, "Upright");
    }
    static void Needs(AnimatorController c)
    {
        Param(c, P + "Play", AnimatorControllerParameterType.Int); Param(c, "VRMode", AnimatorControllerParameterType.Int); Param(c, "VRCEmote", AnimatorControllerParameterType.Int);
        foreach (var b in new[] { "AFK", "Seated", "Grounded" }) Param(c, b, AnimatorControllerParameterType.Bool);
        foreach (var f in new[] { "Upright", "VelocityMagnitude" }) Param(c, f, AnimatorControllerParameterType.Float);
        foreach (var n in new[] { "Guitar", "Drums" }) Param(c, P + n, AnimatorControllerParameterType.Int);
    }

    static string Holds(LoopInfo l) { return l.kind == "guitar" ? P + "Guitar" : l.kind == "drum" ? P + "Drums" : null; }

    static AnimatorController Loops(Rig r, Inst[] kits, Inst[] guitars)
    {
        var loops = r.man.loops.Where(l => l.kind == "sing" || l.kind == "guitar" && guitars.Length > 0 || l.kind == "drum" && kits.Length > 0).ToArray();
        if (loops.Length == 0) return null;
        var a = SdkCopy("vrc_AvatarV3ActionLayer", r.play + "/Action.controller");
        string walkSrc = SdkController("vrc_AvatarV3LocomotionLayer");
        var walkCtl = walkSrc == null ? null : AssetDatabase.LoadAssetAtPath<AnimatorController>(walkSrc);
        if (a == null || walkCtl == null) { Log("VRChat's own action controller wasn't found in the SDK, so no Play For Me"); return null; }
        string Play = P + "Play", fbx = r.dir + "/loops.fbx";
        Synced(r, Play, VRCExpressionParameters.ValueType.Int);
        Needs(a); Needs(r.fx);
        foreach (var p in walkCtl.parameters) if (!a.parameters.Any(x => x.name == p.name)) a.AddParameter(p);
        var menu = SubMenu(r, r.menu, "Play For Me");
        // kits laid out differently have beats of their own under one name
        var names = LoopNames(loops); Func<LoopInfo, int> at = l => Array.IndexOf(names, l.name) + 1;
        Func<LoopInfo, int, bool> suits = (l, k) => l.kits == null || l.kits.Length == 0 || l.kits.Contains(kits[k].name);
        Paged(r, menu, names.Select((n, i) => (Action<VRCExpressionsMenu>)(m => Toggle(m, n, Play, i + 1))).ToList());
        var clips = loops.Select(l => Find(fbx, l.take)).ToArray();
        var walking = walkCtl.layers[0].stateMachine.states.Select(s => s.state).First(s => s.name == "Standing").motion;

        var upper = new AvatarMask { name = "All but legs" };
        for (var p = AvatarMaskBodyPart.Root; p < AvatarMaskBodyPart.LastBodyPart; p++)
            upper.SetHumanoidBodyPartActive(p, p == AvatarMaskBodyPart.Body || p == AvatarMaskBodyPart.Head || p == AvatarMaskBodyPart.LeftArm || p == AvatarMaskBodyPart.RightArm || p == AvatarMaskBodyPart.LeftFingers || p == AvatarMaskBodyPart.RightFingers);
        AssetDatabase.AddObjectToAsset(upper, a);

        foreach (bool top in new[] { false, true })
        {
            var sm = Layer(a, top ? "TBRB playing on the move" : "TBRB playing", null);
            if (top) { var ls = a.layers; ls[ls.Length - 1].avatarMask = upper; a.layers = ls; }
            var off = State(sm, "Off", null, false); var emote = State(sm, "In an emote", null, false); var wait = State(sm, "Getting ready", Pause(a), false);
            sm.defaultState = off;
            Ready(off, wait); Ready(emote, wait); Go(emote, off, 0).Eq(Play, 0).Eq("VRCEmote", 0).If("AFK", false);
            Stop(wait, off, emote, 0);
            AnimatorState walk = null;
            if (!top)
            {
                Whole(off, 0, false); Track(off, false); Move(off, true);
                Move(emote, true);
                walk = State(sm, "Walking", walking, false); Whole(walk, 1, true); Stop(walk, off, emote, .25f);
            }
            for (int i = 0; i < loops.Length; i++)
            {
                var s = State(sm, loops[i].take + " " + loops[i].name, clips[i], false); int v = at(loops[i]);
                string holds = Holds(loops[i]);
                Stop(s, off, emote, .25f); if (holds != null) Go(s, off, .25f).Eq(holds, 0);
                Go(s, wait, .1f).Eq(Play, v, false);
                if (loops[i].kind == "drum") Seats(wait, s, v, kits, k => suits(loops[i], k));
                else { var t = Go(wait, s, .25f, 1).Eq(Play, v); if (holds != null) t.On(holds); }
                if (top) continue;
                Whole(s, 1, true); Track(s, true);
                if (loops[i].kind == "drum") { Move(s, false); continue; }                       // he's sitting down
                Go(s, walk, .2f).AddCondition(AnimatorConditionMode.Greater, .1f, "VelocityMagnitude");
                var back = Go(walk, s, .25f).Eq(Play, v); back.AddCondition(AnimatorConditionMode.Less, .1f, "VelocityMagnitude"); if (holds != null) { back.On(holds); Go(walk, off, .25f).Eq(Play, v).Eq(holds, 0); }
            }
        }

        // the instrument comes out by itself, and the kit comes along to where he sits
        var fx = Layer(r.fx, "Play for me");
        var no = State(fx, "Off", null); fx.defaultState = no;
        for (int i = 0; i < names.Length; i++)
        {
            var l = loops.First(x => x.name == names[i]); string holds = Holds(l);
            var on = State(fx, l.name, l.kind == "guitar" ? r.still : null);
            var set = new List<KeyValuePair<string, float>>();
            if (l.kind == "sing") { if (guitars.Length > 0) set.Add(new KeyValuePair<string, float>(P + "Guitar", 0)); if (kits.Length > 0) set.Add(new KeyValuePair<string, float>(P + "Drums", 0)); }
            if (l.kind == "drum") set.Add(new KeyValuePair<string, float>(P + "MoveKit", 1));
            if (set.Count > 0) Drive(on, set.ToArray());
            if (holds == null) Go(no, on, 0).Eq(Play, i + 1);
            else
            {
                Go(no, on, 0).Eq(Play, i + 1).On(holds);
                var take = State(fx, "Pick up for " + l.name, null);
                Drive(take, new KeyValuePair<string, float>(holds, 1));
                Go(no, take, 0).Eq(Play, i + 1).Eq(holds, 0);
                Go(take, on, 0).On(holds); Go(take, no, 0).Eq(Play, i + 1, false);
            }
            if (l.kind == "drum")
            {
                var leave = State(fx, "Leave " + l.name, null); Drive(leave, new KeyValuePair<string, float>(P + "MoveKit", 0));
                Go(on, leave, 0).Eq(Play, i + 1, false); Go(leave, no, 0, 0);
            }
            else Go(on, no, 0).Eq(Play, i + 1, false);
        }

        // the kit answers his sticks and feet in the loop's own time: same waits and fades as his body above
        if (loops.Any(l => l.kind == "drum"))
        {
            var sm = Layer(r.fx, "Kit plays along");
            var off = State(sm, "Off", null); var emote = State(sm, "In an emote", null); var wait = State(sm, "Getting ready", Pause(r.fx)); sm.defaultState = off;
            Ready(off, wait); Ready(emote, wait); Go(emote, off, 0).Eq(Play, 0).Eq("VRCEmote", 0).If("AFK", false);
            Stop(wait, off, emote, 0);
            for (int i = 0; i < loops.Length; i++)
            {
                if (loops[i].kind != "drum") continue;
                var l = loops[i]; int v = at(l); var s = State(sm, l.take + " " + l.name, Beat(r, l, kits.Where((k, n) => suits(l, n)).ToArray()));
                Stop(s, off, emote, .25f); Go(s, off, .25f).Eq(P + "Drums", 0); Go(s, wait, .1f).Eq(Play, v, false);
                Seats(wait, s, v, kits, k => suits(l, k));
            }
            ShortSticks(r, names.Select((n, i) => loops.Any(l => l.name == n && l.kind == "drum") ? i + 1 : 0).Where(i => i > 0).ToArray());
        }
        Log("Play For Me: " + string.Join(", ", names));
        EditorUtility.SetDirty(a);
        return a;
    }

    // his arms in a beat were made for the game's stick length: the longer ones go back to it while he plays by himself
    static void ShortSticks(Rig r, int[] beats)
    {
        var o = new List<object>(); var s = new List<object>();
        foreach (var side in new[] { "Left", "Right" })
        {
            var t = r.b[side + "Hand"].Find("Stick " + side); if (t == null) continue; var tip = t.Find("Tip");
            o.AddRange(new object[] { r.Path(t), typeof(SkinnedMeshRenderer), "blendShape." + GameLength, 0f }); s.AddRange(new object[] { r.Path(t), typeof(SkinnedMeshRenderer), "blendShape." + GameLength, 100f });
            if (tip == null) continue;
            var there = tip.localPosition; var back = there - tip.localRotation * Vector3.up * LongerSticks;
            for (int a = 0; a < 3; a++) { string q = "m_LocalPosition." + "xyz"[a]; o.AddRange(new object[] { r.Path(tip), typeof(Transform), q, there[a] }); s.AddRange(new object[] { r.Path(tip), typeof(Transform), q, back[a] }); }
        }
        if (o.Count == 0) return;
        var sm = Layer(r.fx, "Stick length"); var own = State(sm, "Longer", Const(r, "Sticks longer", o.ToArray())); var game = State(sm, "Game length", Const(r, "Sticks game length", s.ToArray())); sm.defaultState = own;
        foreach (int b in beats) Go(own, game, .1f).Eq(P + "Play", b);
        var end = Go(game, own, .1f); foreach (int b in beats) end.Eq(P + "Play", b, false);
    }

    static string[] LoopNames(LoopInfo[] loops) { return loops.Select(l => l.name).Distinct().ToArray(); }

    // at the kits this beat was made for; swapped for another one, he starts again with that one's
    static void Seats(AnimatorState wait, AnimatorState s, int play, Inst[] kits, Func<int, bool> mine)
    {
        for (int k = 0; k < kits.Length; k++) if (mine(k)) Go(wait, s, .25f, 1).Eq(P + "Play", play).Eq(P + "Drums", k + 1); else Go(s, wait, .1f).Eq(P + "Drums", k + 1);
    }

    static AnimationClip Pause(AnimatorController c)
    {
        var p = new AnimationClip { name = "Pause" };
        AnimationUtility.SetEditorCurve(p, EditorCurveBinding.FloatCurve("tbrb pause", typeof(Transform), "m_LocalPosition.x"), AnimationCurve.Constant(0, Settle, 0));
        AssetDatabase.AddObjectToAsset(p, c);
        return p;
    }

    static void Whole(AnimatorState s, float weight, bool on)
    {
        var w = s.AddStateMachineBehaviour<VRCPlayableLayerControl>();
        w.layer = VRC.SDKBase.VRC_PlayableLayerControl.BlendableLayer.Action; w.goalWeight = weight; w.blendDuration = .25f;
    }
    static void Track(AnimatorState s, bool ours)
    {
        var t = s.AddStateMachineBehaviour<VRCAnimatorTrackingControl>(); var v = ours ? TrackingType.Animation : TrackingType.Tracking;
        t.trackingHead = t.trackingLeftHand = t.trackingRightHand = t.trackingHip = t.trackingLeftFoot = t.trackingRightFoot = t.trackingLeftFingers = t.trackingRightFingers = v;
    }
    static void Move(AnimatorState s, bool free) { s.AddStateMachineBehaviour<VRCAnimatorLocomotionControl>().disableLocomotion = !free; }
    static void Drive(AnimatorState s, params KeyValuePair<string, float>[] set)
    {
        var d = s.AddStateMachineBehaviour<VRCAvatarParameterDriver>(); d.localOnly = true;
        foreach (var kv in set) d.parameters.Add(new VRC.SDKBase.VRC_AvatarParameterDriver.Parameter { name = kv.Key, type = VRC.SDKBase.VRC_AvatarParameterDriver.ChangeType.Set, value = kv.Value });
    }

    // the kits' own hit animations, laid end to end on the beat. Every kit gets it, only the one that's out shows
    static AnimationClip Beat(Rig r, LoopInfo l, Inst[] kits)
    {
        var c = new AnimationClip { frameRate = 30 }; int n = Mathf.RoundToInt(l.seconds * 30), made = 0;
        foreach (var k in kits)
        {
            var kit = r.go.transform.Find("Drums/Height/Kit " + k.label); string fbx = r.dir + "/" + k.part.mesh; var done = new HashSet<string>();
            Action<string, float[], float> lay = (take, at, lead) =>
            {
                var t = k.part.play.takes.FirstOrDefault(x => x.name == take); var src = t == null ? null : Find(fbx, take); if (src == null) return;
                var want = new HashSet<string>(t.bones);
                foreach (var bd in AnimationUtility.GetCurveBindings(src))
                {
                    if (bd.type != typeof(Transform) || bd.propertyName.StartsWith("m_LocalScale") || !want.Contains(bd.path.Split('/').Last()) || !done.Add(bd.path + bd.propertyName)) continue;
                    var cv = AnimationUtility.GetEditorCurve(src, bd); var v = new float[n + 1];
                    for (int i = 0; i <= n; i++)
                    {
                        float now = i / 30f, since = src.length;                       // since the last hit, going round
                        foreach (var h in at) { float d = Mathf.Repeat(now - h + lead, l.seconds); if (d < since) since = d; }
                        v[i] = cv.Evaluate(since);
                    }
                    // only the keys that a straight line between its neighbours would miss, by 0.1 degrees or 0.2 mm
                    float miss = bd.propertyName.StartsWith("m_LocalPosition") ? 2e-4f : 9e-4f;
                    var keys = new List<Keyframe> { new Keyframe(0, v[0]) };
                    for (int from = 0; from < n;)
                    {
                        int to = from + 1;
                        for (int next = to + 1; next <= n; next++)
                        {
                            bool fits = true;
                            for (int i = from + 1; i < next && fits; i++) fits = Mathf.Abs(Mathf.Lerp(v[from], v[next], (i - from) / (float)(next - from)) - v[i]) <= miss;
                            if (!fits) break;
                            to = next;
                        }
                        keys.Add(new Keyframe(to / 30f, v[to])); from = to;
                    }
                    var o = new AnimationCurve(keys.ToArray());
                    for (int i = 0; i < keys.Count; i++) { AnimationUtility.SetKeyLeftTangentMode(o, i, AnimationUtility.TangentMode.Linear); AnimationUtility.SetKeyRightTangentMode(o, i, AnimationUtility.TangentMode.Linear); }
                    AnimationUtility.SetEditorCurve(c, EditorCurveBinding.FloatCurve(r.Path(kit) + "/" + bd.path, bd.type, bd.propertyName), o); made++;
                }
            };
            foreach (var g in l.hits.GroupBy(h => h.pad))
                lay(g.Key == "Kick" ? "Kick" : "Hit_" + g.Key, g.Select(h => h.time).ToArray(), g.Key == "Kick" ? k.part.play.kickAt : 0);
            lay("HiHatDown", new float[0], 0);
        }
        if (made == 0) Log("MISSING kit animations for " + l.name);
        if (AnimationUtility.GetCurveBindings(c).Any(b => b.propertyName.StartsWith("localEuler"))) Log("PROBLEM: " + l.name + " has Euler curves, his legs would point the wrong way");
        var s = AnimationUtility.GetAnimationClipSettings(c); s.loopTime = true; AnimationUtility.SetAnimationClipSettings(c, s);
        return Save(r, c, l.take + " kit");
    }
#endif
}
#endif
