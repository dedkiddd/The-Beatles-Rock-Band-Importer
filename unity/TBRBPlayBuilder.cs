// The playing half of TBRB > Beatle Maker.
//
//   Drums    Every kit you picked, one at a time: it locks itself in the world, has a stick contact on each drum and cymbal
//            with the game's own hit animations, right fist = kick, left fist = close the hi-hat, feet pinned to the pedals.
//   Guitars  All of them hang off one bone, each with its own offset, so there's one PhysBone: grab the neck and it
//            pivots on the body. The game's chord shapes are in a menu, and a pick hand.
//   Hair     PhysBones on the game's hair bones.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
#if VRC_SDK_VRCSDK3
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using VRC.SDK3.Dynamics.Constraint.Components;
using VRC.SDK3.Dynamics.Contact.Components;
using VRC.SDK3.Dynamics.PhysBone.Components;
using TrackingType = VRC.SDKBase.VRC_AnimatorTrackingControl.TrackingType;
#endif

public static partial class TBRBAvatarBuilder
{
    [Serializable] class Take { public string name; public string[] bones; }
    [Serializable] class Pad { public string name; public float[] middle, normal, target; public float radius; public bool cymbal; }
    [Serializable] class KitPlay { public Take[] takes; public Pad[] pads; public float[] hips; public float kickAt; }
    [Serializable] class Chord { public string label, take; public int value; }
    [Serializable] class ChordGroup { public string group; public Chord[] items; }
    [Serializable] class Play { public string poses, refs; public ChordGroup[] chords; public bool lefty; public string[] takes; public float[] stickColor, pickColor; }

    static bool HasTakes(Part p) { return p != null && p.play != null && p.play.takes != null && p.play.takes.Length > 0; }

    static void KitTakes(ModelImporter mi)
    {
        mi.importAnimation = true;
        mi.animationCompression = ModelImporterAnimationCompression.Off;
        mi.resampleCurves = true;                       // as quaternions. Euler curves lose their rotation order when they're copied
        mi.avatarSetup = ModelImporterAvatarSetup.NoAvatar;
    }

    // Blender's metres (Z up, facing -Y) as Unity's (Y up, facing +Z)
    static Vector3 U(float[] v) { return new Vector3(-v[0], v[2], -v[1]); }

#if VRC_SDK_VRCSDK3
    const string P = "TBRB/";

    // ---------------------------------------------------------------- small helpers
    class Rig
    {
        public string dir, play; public Manifest man; public GameObject go; public Dictionary<string, Transform> b;
        public AnimatorController fx, hands;
        public List<VRCExpressionParameters.Parameter> prms = new List<VRCExpressionParameters.Parameter>();
        public VRCExpressionsMenu menu; public AnimationClip still;
        public AnimatorStateMachine sticks; public AnimatorState[] stickOwn; public AnimationClip stickGame;
        public string Path(Transform t) { return AnimationUtility.CalculateTransformPath(t, go.transform); }
    }

    static AnimationClip Save(Rig r, AnimationClip c, string name)
    {
        c.name = name;
        AssetDatabase.AddObjectToAsset(c, r.fx);
        return c;
    }

    static AnimationClip Const(Rig r, string name, params object[] q)      // (path, type, property, value) ...
    {
        var c = new AnimationClip();
        for (int i = 0; i < q.Length; i += 4)
            AnimationUtility.SetEditorCurve(c, EditorCurveBinding.FloatCurve((string)q[i], (Type)q[i + 1], (string)q[i + 2]),
                AnimationCurve.Constant(0, 1 / 60f, Convert.ToSingle(q[i + 3])));
        return Save(r, c, name);
    }

    static AnimationClip Find(string fbx, string take)
    {
        return AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<AnimationClip>().FirstOrDefault(c => c.name == take || c.name.EndsWith("|" + take));
    }

    static void Param(AnimatorController c, string n, AnimatorControllerParameterType t, float v = 0)
    {
        if (c.parameters.Any(p => p.name == n)) return;
        c.AddParameter(new AnimatorControllerParameter { name = n, type = t, defaultBool = v > 0, defaultInt = (int)v, defaultFloat = v });
    }

    static void Synced(Rig r, string n, VRCExpressionParameters.ValueType t, float v = 0, bool saved = false)
    {
        r.prms.Add(new VRCExpressionParameters.Parameter { name = n, valueType = t, defaultValue = v, saved = saved, networkSynced = true });
    }

    static AnimatorStateMachine Layer(AnimatorController c, string name, AvatarMask mask = null)
    {
        var sm = new AnimatorStateMachine { name = name, hideFlags = HideFlags.HideInHierarchy };
        AssetDatabase.AddObjectToAsset(sm, c);
        c.AddLayer(new AnimatorControllerLayer { name = name, defaultWeight = mask == null ? 1 : 0, stateMachine = sm, avatarMask = mask });
        return sm;
    }

    static AnimatorState State(AnimatorStateMachine sm, string name, Motion m, bool writeDefaults = true)
    {
        var s = sm.AddState(name.Replace(".", ""));                          // a dot would split the state's path
        s.motion = m; s.writeDefaultValues = writeDefaults;
        return s;
    }

    // Write Defaults on everywhere. VRChat's own controllers come with it off, and an avatar with some of each is "a broken
    // mix" to VRCFury, which then stops every upload to ask about it
    static void SameDefaults(AnimatorController c)
    {
        Action<AnimatorStateMachine> all = null;
        all = sm => { foreach (var s in sm.states) s.state.writeDefaultValues = true; foreach (var x in sm.stateMachines) all(x.stateMachine); };
        foreach (var l in c.layers) if (l.stateMachine != null) all(l.stateMachine);
    }

    static AnimatorStateTransition Go(AnimatorState a, AnimatorState b, float blend, float exit = -1)
    {
        var t = a.AddTransition(b);
        t.hasFixedDuration = true; t.duration = blend; t.hasExitTime = exit >= 0; t.exitTime = Mathf.Max(0, exit);
        return t;
    }

    static AnimatorStateTransition Any(AnimatorStateMachine sm, AnimatorState b, float blend, bool again)
    {
        var t = sm.AddAnyStateTransition(b);
        t.hasFixedDuration = true; t.duration = blend; t.hasExitTime = false; t.canTransitionToSelf = again;
        return t;
    }

    static AnimatorStateTransition If(this AnimatorStateTransition t, string p, bool v) { t.AddCondition(v ? AnimatorConditionMode.If : AnimatorConditionMode.IfNot, 0, p); return t; }
    static AnimatorStateTransition On(this AnimatorStateTransition t, string p) { t.AddCondition(AnimatorConditionMode.Greater, 0, p); return t; }
    static AnimatorStateTransition Eq(this AnimatorStateTransition t, string p, int v, bool same = true) { t.AddCondition(same ? AnimatorConditionMode.Equals : AnimatorConditionMode.NotEqual, v, p); return t; }

    // picking up one thing puts the other one down
    static void PutDown(AnimatorState s, string prm)
    {
        var d = s.AddStateMachineBehaviour<VRCAvatarParameterDriver>();
        d.localOnly = true;
        d.parameters.Add(new VRC.SDKBase.VRC_AvatarParameterDriver.Parameter { name = prm, type = VRC.SDKBase.VRC_AvatarParameterDriver.ChangeType.Set, value = 0 });
    }

    static VRCExpressionsMenu SubMenu(Rig r, VRCExpressionsMenu parent, string name)
    {
        var m = ScriptableObject.CreateInstance<VRCExpressionsMenu>();
        m.name = name;
        AssetDatabase.AddObjectToAsset(m, r.menu);
        parent.controls.Add(new VRCExpressionsMenu.Control { name = name, type = VRCExpressionsMenu.Control.ControlType.SubMenu, subMenu = m });
        return m;
    }

    static void Toggle(VRCExpressionsMenu m, string name, string p, float v = 1)
    {
        m.controls.Add(new VRCExpressionsMenu.Control { name = name, type = VRCExpressionsMenu.Control.ControlType.Toggle, value = v, parameter = new VRCExpressionsMenu.Control.Parameter { name = p } });
    }

    // a menu holds 8 things: longer lists go on in "More"
    static void Paged(Rig r, VRCExpressionsMenu m, List<Action<VRCExpressionsMenu>> items, int used = 0)
    {
        int room = 8 - used;
        if (items.Count <= room) { foreach (var i in items) i(m); return; }
        foreach (var i in items.Take(room - 1)) i(m);
        Paged(r, SubMenu(r, m, "More"), items.Skip(room - 1).ToList());
    }

    static void Radial(VRCExpressionsMenu m, string name, string p)
    {
        m.controls.Add(new VRCExpressionsMenu.Control { name = name, type = VRCExpressionsMenu.Control.ControlType.RadialPuppet, subParameters = new[] { new VRCExpressionsMenu.Control.Parameter { name = p } } });
    }

    static Transform Child(Transform parent, string name)
    {
        var t = new GameObject(name).transform;
        t.SetParent(parent, false);
        return t;
    }

    // VRChat's own hand gestures, with room on top for ours
    static AnimatorController HandsController(string path)
    {
        string src = AssetDatabase.FindAssets("vrc_AvatarV3HandsLayer t:AnimatorController").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => p.EndsWith("vrc_AvatarV3HandsLayer.controller"));
        AssetDatabase.DeleteAsset(path);
        if (src == null || !AssetDatabase.CopyAsset(src, path)) throw new Exception("VRChat's hands controller wasn't found in the SDK");
        return AssetDatabase.LoadAssetAtPath<AnimatorController>(path);
    }

    static AvatarMask HandMask(Rig r, bool left)
    {
        var m = new AvatarMask { name = left ? "Left fingers" : "Right fingers" };
        for (var p = AvatarMaskBodyPart.Root; p < AvatarMaskBodyPart.LastBodyPart; p++)
            m.SetHumanoidBodyPartActive(p, p == (left ? AvatarMaskBodyPart.LeftFingers : AvatarMaskBodyPart.RightFingers));
        AssetDatabase.AddObjectToAsset(m, r.hands);
        return m;
    }

    static AnimationClip HandClip(Rig r, string poses, string take, bool left)
    {
        var src = Find(poses, take);
        if (src == null) { Log("MISSING hand shape " + take); return null; }
        var c = new AnimationClip { name = take };
        int n = 0;
        foreach (var b in AnimationUtility.GetCurveBindings(src))
        {
            if (b.type != typeof(Animator) || !b.propertyName.StartsWith(left ? "LeftHand." : "RightHand.")) continue;
            AnimationUtility.SetEditorCurve(c, b, AnimationCurve.Constant(0, 1 / 60f, AnimationUtility.GetEditorCurve(src, b).Evaluate(0)));
            n++;
        }
        if (n != 20) Log("Hand shape " + take + " has " + n + " finger curves instead of 20");
        AssetDatabase.AddObjectToAsset(c, r.hands);
        return c;
    }

    static void Fingers(AnimatorState s, bool left, bool ours)      // whether our shape or the controllers move the fingers
    {
        var t = s.AddStateMachineBehaviour<VRCAnimatorTrackingControl>();
        var v = ours ? TrackingType.Animation : TrackingType.Tracking;
        if (left) t.trackingLeftFingers = v; else t.trackingRightFingers = v;
    }

    // A hand layer has no say until one of its shapes is on: then it fades in over VRChat's own gestures
    static AnimatorState HandState(Rig r, AnimatorStateMachine sm, string name, AnimationClip c, bool left)
    {
        var s = State(sm, name, c, false);
        Fingers(s, left, c != null);
        var w = s.AddStateMachineBehaviour<VRCAnimatorLayerControl>();
        w.playable = VRC.SDKBase.VRC_AnimatorLayerControl.BlendableLayer.Gesture;
        w.layer = Array.FindIndex(r.hands.layers, l => l.stateMachine == sm);
        w.goalWeight = c != null ? 1 : 0; w.blendDuration = .08f;
        return s;
    }

    // ---------------------------------------------------------------- drums
    static void Drums(Rig r, Dictionary<string, Transform> rf, string poses, Inst[] kits)
    {
        var bt = AnimatorControllerParameterType.Bool;
        string On = P + "Drums", Move = P + "MoveKit", Pin = P + "PinFeet", Height = P + "KitHeight";       // On: 0, or which kit
        foreach (var c in new[] { r.fx, r.hands }) Param(c, On, AnimatorControllerParameterType.Int);
        Param(r.fx, Move, bt); Param(r.fx, Pin, bt, 1); Param(r.fx, Height, AnimatorControllerParameterType.Float, .5f);
        Synced(r, On, VRCExpressionParameters.ValueType.Int); Synced(r, Move, VRCExpressionParameters.ValueType.Bool);
        Synced(r, Pin, VRCExpressionParameters.ValueType.Bool, 1, true); Synced(r, Height, VRCExpressionParameters.ValueType.Float, .5f, true);
        var menu = SubMenu(r, r.menu, "Drums");
        Toggle(menu, "Pin Feet", Pin); Toggle(menu, "Move Kit", Move); Radial(menu, "Kit Height", Height); var stickMenu = SubMenu(r, menu, "Sticks");
        Paged(r, menu, kits.Select((k, i) => (Action<VRCExpressionsMenu>)(m => Toggle(m, k.label, On, i + 1))).ToList(), 4);

        // the kits: seat under his hips. They follow him until they lock to the world
        var root = Child(r.go.transform, "Drums");
        var lift = Child(root, "Height");
        var drop = root.gameObject.AddComponent<VRCParentConstraint>();
        Source(drop, r.go.transform); drop.IsActive = true;
        var his = r.go.transform.InverseTransformPoint(r.b["Hips"].position);
        var stickMat = StickMaterial(r);
        var stickObjs = new List<Transform>();
        foreach (var side in new[] { "Right", "Left" }) stickObjs.Add(Stick(r, rf, side, stickMat));
        StickSizes(r, rf, stickObjs, stickMenu);

        var kit = new List<Transform>(); var kb = new List<Dictionary<string, Transform>>();
        var hitBy = new Dictionary<string, HashSet<string>>(); var pads = new List<List<Spot>>();
        foreach (var k in kits)
        {
            var play = k.part.play;
            var t = ((GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(r.dir + "/" + k.part.mesh), lift)).transform;
            t.name = "Kit " + k.label;
            var hips = U(play.hips);
            t.localPosition = new Vector3(his.x - hips.x, 0, his.z - hips.z);
            kit.Add(t); kb.Add(t.GetComponentsInChildren<Transform>(true).GroupBy(x => x.name).ToDictionary(g => g.Key, g => g.First()));
            pads.Add(Pads(play, hips, hitBy));
            t.gameObject.SetActive(false);
        }

        // only one kit is out at a time, so they share their pads, which move to where the kit has them. Quest switches every contact
        // off when there are more than 16
        var contacts = Child(lift, "Contacts"); var pad = new Dictionary<string, Transform>(); var size = new Dictionary<string, float>();
        foreach (var x in pads.SelectMany((l, i) => l.Select(s => new { s, i })).GroupBy(x => x.s.name).Select(g => g.First()))
        {
            var o = Receiver(contacts, x.s); Put(o, kit[x.i], x.s); o.gameObject.SetActive(false); pad[x.s.name] = o; size[x.s.name] = Mathf.Max(x.s.height, x.s.radius);
        }

        // which kit, and the sticks
        var show = new List<Transform>(kit); show.AddRange(stickObjs);
        foreach (var t in stickObjs) t.gameObject.SetActive(false);
        var sm = Layer(r.fx, "Drum kit");
        for (int i = 0; i <= kits.Length; i++)
        {
            var q = new List<object>();
            foreach (var t in show) q.AddRange(new object[] { r.Path(t), typeof(GameObject), "m_IsActive", i > 0 && (stickObjs.Contains(t) || t == kit[i - 1]) ? 1 : 0 });
            foreach (var p in pad)
            {
                var s = i == 0 ? null : pads[i - 1].FirstOrDefault(x => x.name == p.Key); string at = r.Path(p.Value); q.AddRange(new object[] { at, typeof(GameObject), "m_IsActive", s != null ? 1 : 0 }); if (s == null) continue;
                Put(p.Value, kit[i - 1], s); var l = p.Value.localPosition; var w = p.Value.localRotation; float z = Mathf.Max(s.height, s.radius) / size[p.Key];
                for (int k = 0; k < 3; k++) q.AddRange(new object[] { at, typeof(Transform), "m_LocalPosition." + "xyz"[k], l[k], at, typeof(Transform), "m_LocalScale." + "xyz"[k], z });
                for (int k = 0; k < 4; k++) q.AddRange(new object[] { at, typeof(Transform), "m_LocalRotation." + "xyzw"[k], w[k] });
            }
            var st = State(sm, i == 0 ? "Off" : kits[i - 1].label, Const(r, "Kit " + (i == 0 ? "off" : kits[i - 1].label), q.ToArray()));
            if (i == 0) sm.defaultState = st; else if (r.man.instruments.Any(x => !HasTakes(x.part))) PutDown(st, P + "Guitar");
            Any(sm, st, 0, false).Eq(On, i);
        }

        // following him, or locked in the world
        string rp = r.Path(root);
        sm = Layer(r.fx, "Drums in the world");
        Func<string, int, AnimationClip> freeze = (n, v) => Const(r, n, rp, typeof(VRCParentConstraint), "FreezeToWorld", v);
        var off = State(sm, "Off", freeze("Drums off", 0)); var follow = State(sm, "Following", freeze("Drums following", 0));
        var placing = freeze("Drums placing", 0);
        foreach (var bd in AnimationUtility.GetCurveBindings(placing)) AnimationUtility.SetEditorCurve(placing, bd, AnimationCurve.Constant(0, .2f, 0));
        var place = State(sm, "Placing", placing); var locked = State(sm, "Locked", freeze("Drums locked", 1));
        sm.defaultState = off;
        Go(off, place, 0).On(On); Go(place, locked, 0, 1);                  // 0.2 s to settle under him, then it stays
        Go(locked, follow, 0).If(Move, true).On(On); Go(follow, locked, 0).If(Move, false).On(On);
        foreach (var s in new[] { place, follow, locked }) Go(s, off, 0).Eq(On, 0);

        sm = Layer(r.fx, "Kit height");
        var tree = new BlendTree { name = "Kit height", blendParameter = Height, blendType = BlendTreeType.Simple1D, useAutomaticThresholds = false, hideFlags = HideFlags.HideInHierarchy };
        AssetDatabase.AddObjectToAsset(tree, r.fx);
        tree.AddChild(Const(r, "Kit low", r.Path(lift), typeof(Transform), "m_LocalPosition.y", -.3f), 0);
        tree.AddChild(Const(r, "Kit high", r.Path(lift), typeof(Transform), "m_LocalPosition.y", .3f), 1);
        State(sm, "Height", tree);

        // the game's animations. One clip moves every kit's own drum of that name: only the kit that's out shows it
        Func<string, AnimationClip> take = name =>
        {
            var c = new AnimationClip { frameRate = 30 }; int n = 0;
            for (int i = 0; i < kits.Length; i++)
            {
                var t = kits[i].part.play.takes.FirstOrDefault(x => x.name == name); if (t == null) continue;
                var src = Find(r.dir + "/" + kits[i].part.mesh, name);
                if (src == null) { Log("MISSING take " + name + " in " + kits[i].name); continue; }
                var want = new HashSet<string>(t.bones);
                foreach (var bd in AnimationUtility.GetCurveBindings(src))
                {
                    if (bd.type != typeof(Transform) || bd.propertyName.StartsWith("m_LocalScale") || !want.Contains(bd.path.Split('/').Last())) continue;
                    AnimationUtility.SetEditorCurve(c, EditorCurveBinding.FloatCurve(r.Path(kit[i]) + "/" + bd.path, bd.type, bd.propertyName), AnimationUtility.GetEditorCurve(src, bd)); n++;
                }
            }
            if (n == 0) Log("MISSING curves for " + name);
            c.EnsureQuaternionContinuity();
            return Save(r, c, name);
        };
        foreach (var kv in hitBy)
        {
            foreach (var p in kv.Value) Param(r.fx, p, bt);
            sm = Layer(r.fx, kv.Key + " hit");
            var rest = State(sm, "Still", null); sm.defaultState = rest;
            var hits = kv.Key == "HiHat" ? new[] { "Hit_HiHatOpen", "Hit_HiHatClosed" } : new[] { "Hit_" + kv.Key };
            foreach (var h in hits)
            {
                var s = State(sm, h, take(h));
                foreach (var p in kv.Value)
                {
                    var t = Any(sm, s, .01f, true).If(p, true);
                    if (hits.Length > 1) t.Eq("GestureLeft", 1, h == "Hit_HiHatClosed");
                }
                Go(s, rest, .1f, 1);
            }
        }
        sm = Layer(r.fx, "Kick");
        var kRest = take("KickRest");
        var kickClip = take("Kick"); var up = State(sm, "Up", kRest); var kick = State(sm, "Kick", kickClip); var held = State(sm, "Held", kRest);
        sm.defaultState = up;
        KickMoves(up, kick, held, Mathf.Clamp01(Mathf.Max(0, kits[0].part.play.kickAt - .04f) / Mathf.Max(kickClip.length, .1f)), On);
        sm = Layer(r.fx, "Hi-hat pedal");
        var open = State(sm, "Open", take("HiHatUp")); var shut = State(sm, "Closed", take("HiHatDown"));
        sm.defaultState = open;
        Go(open, shut, .05f).Eq("GestureLeft", 1); Go(shut, open, .08f).Eq("GestureLeft", 1, false);

        // his legs follow the seated pair on the kit that's out, so the feet stay on its pedals and work them
        var pins = Child(root, "Leg pins");
        var made = new List<VRCConstraintBase>();
        foreach (var side in new[] { "Left", "Right" })
            foreach (var part in new[] { "UpperLeg", "LowerLeg", "Foot", "Toes" })
            {
                var o = Child(pins, side + part);
                VRCConstraintBase c = part == "UpperLeg" ? (VRCConstraintBase)o.gameObject.AddComponent<VRCParentConstraint>() : o.gameObject.AddComponent<VRCRotationConstraint>();
                c.TargetTransform = r.b[side + part];
                Source(c, kb.Select(x => x["Pin_" + side + part]).ToArray());
                c.IsActive = false;
                made.Add(c);
            }
        sm = Layer(r.fx, "Feet on the pedals");
        for (int i = 0; i <= kits.Length; i++)
        {
            var q = new List<object>();
            foreach (var c in made)
            {
                q.AddRange(new object[] { r.Path(c.transform), c.GetType(), "IsActive", i > 0 ? 1 : 0 });
                for (int k = 0; kits.Length > 1 && k < kits.Length; k++) q.AddRange(new object[] { r.Path(c.transform), c.GetType(), "Sources.source" + k + ".Weight", k == Mathf.Max(i - 1, 0) ? 1 : 0 });
            }
            var st = State(sm, i == 0 ? "Free" : kits[i - 1].label, Const(r, i == 0 ? "Feet free" : "Feet on " + kits[i - 1].label, q.ToArray()));
            if (i == 0) { sm.defaultState = st; Any(sm, st, 0, false).Eq(On, 0); Any(sm, st, 0, false).If(Pin, false); }
            else Any(sm, st, 0, false).Eq(On, i).If(Pin, true);
        }

        // both hands hold the sticks the way he does
        foreach (var left in new[] { true, false })
        {
            string side = left ? "Left" : "Right";
            sm = Layer(r.hands, "TBRB " + side + " stick", HandMask(r, left));
            var none = HandState(r, sm, "Off", null, left); var hold = HandState(r, sm, "Holding", HandClip(r, poses, "Sticks" + side, left), left);
            sm.defaultState = none;
            Go(none, hold, .1f).On(On); Go(hold, none, .1f).Eq(On, 0);
        }
        Log(kits.Length + " drum kit(s): " + string.Join(", ", kits.Select(k => k.label + " " + k.part.play.pads.Length + " pads")));
    }

    // A fist is a kick, every time, however fast: it starts just before the beater lands, letting go counts at once, and the next fist may cut in while
    // the beater is still on its way back. (No exit time for letting go: past that moment Unity waits for the clip's next round)
    static void KickMoves(AnimatorState up, AnimatorState kick, AnimatorState held, float from, string On)
    {
        foreach (var s in new[] { up, kick, held }) foreach (var t in s.transitions) s.RemoveTransition(t);
        var go = Go(up, kick, 0).Eq("GestureRight", 1).On(On); go.offset = from;
        var gone = Go(kick, up, .08f).Eq("GestureRight", 1, false); var rested = Go(kick, held, .05f, 1); Go(held, up, 0).Eq("GestureRight", 1, false);
        foreach (var t in new[] { gone, rested }) { t.interruptionSource = TransitionInterruptionSource.Destination; t.orderedInterruption = false; }
    }

    // where the sticks can land
    class Spot { public string name; public Vector3 at; public Quaternion rot; public float radius, height; }
    static void Put(Transform o, Transform kit, Spot s) { o.position = kit.TransformPoint(s.at); o.rotation = kit.rotation * s.rot; }
    static List<Spot> Pads(KitPlay play, Vector3 hips, Dictionary<string, HashSet<string>> hitBy)
    {
        var spots = new List<Spot>();
        foreach (var p in play.pads)
        {
            HashSet<string> list; if (!hitBy.TryGetValue(p.name, out list)) list = hitBy[p.name] = new HashSet<string>();
            Vector3 mid = U(p.middle), n = U(p.normal).normalized;
            if (!p.cymbal)
            {
                // a ball whose top just clears the head: 6 cm in the middle, nothing past the rim
                float a = p.radius * .97f, h = .06f, R = (a * a + h * h) / (2 * h);
                spots.Add(new Spot { name = p.name, at = mid + n * (h - R), rot = Quaternion.LookRotation(n), radius = R }); list.Add(P + "Hit/" + p.name);
            }
            else
            {
                // two flat strips across his side of the cymbal: a ball this wide would reach the drums below
                var to = Vector3.ProjectOnPlane(hips - mid, n).normalized;
                var along = Quaternion.LookRotation(n, Vector3.Cross(n, to));
                foreach (var f in new[] { .35f, .8f })
                {
                    float half = Mathf.Sqrt(1 - f * f) * p.radius;
                    string name = p.name + (f < .5f ? "" : "Edge"); spots.Add(new Spot { name = name, at = mid + to * (f * p.radius) - n * .035f, rot = along, radius = .06f, height = half * 2 }); list.Add(P + "Hit/" + name);
                }
            }
        }
        return spots;
    }

    static void Source(VRCConstraintBase c, params Transform[] ts)       // the first one leads
    {
        // through its constructor: a source made with "new VRCConstraintSource { ... }" is wiped back to None when it's saved
        c.Sources.Clear();
        for (int i = 0; i < ts.Length; i++) c.Sources.Add(new VRCConstraintSource(ts[i], i == 0 ? 1 : 0, Vector3.zero, Vector3.zero));
        c.GlobalWeight = 1; c.Locked = true;
    }

    static Transform Receiver(Transform parent, Spot s)
    {
        var o = Child(parent, s.name);
        var c = o.gameObject.AddComponent<VRCContactReceiver>();
        c.shapeType = s.height > 0 ? ContactBase.ShapeType.Capsule : ContactBase.ShapeType.Sphere;
        c.radius = s.radius; c.height = Mathf.Max(s.height, s.radius * 2);
        c.collisionTags = new List<string> { "Drumstick_right", "Drumstick_left" };
        c.allowSelf = true; c.allowOthers = true; c.localOnly = false;
        c.receiverType = ContactReceiver.ReceiverType.OnEnter;
        c.minVelocity = .4f;                                      // resting a stick on a drum isn't a hit
        c.parameter = P + "Hit/" + s.name;
        return o;
    }

    // The game's drumsticks have no picture on them: one flat colour, no shine, its usual rim light. That colour is (.84, .90, .65), which
    // only looks like wood under the game's warm stage lamps. In plain white light it's green, so this is the colour with the lamp in it
    static Material StickMaterial(Rig r)
    {
        var wood = new Color(.84f, .77f, .54f); var m = PlainMaterial(r, "drumstick", new[] { wood.r, wood.g, wood.b, 1f });
        var c = m.GetColor("_Color"); bool old = new[] { new Color(.72f, .52f, .30f), new Color(.8392f, .8980f, .6510f) }.Any(x => Mathf.Abs(c.r - x.r) + Mathf.Abs(c.g - x.g) + Mathf.Abs(c.b - x.b) < .02f);       // what this used before
        if (old || c == wood)
        {
            m.SetColor("_Color", wood); m.SetColor("_SpecRGB", Color.black); m.SetFloat("_SpecPower", 10);
            m.SetColor("_RimRGB", new Color(.35f, .35f, .35f)); m.SetFloat("_RimPower", 4); EditorUtility.SetDirty(m);
        }
        return m;
    }
    static Material PlainMaterial(Rig r, string name, float[] color)
    {
        string path = r.dir + "/Materials/" + name + ".mat";
        var m = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (m != null) return m;
        m = new Material(Shader.Find("TBRB/Character"));
        m.SetColor("_Color", Col(color));
        m.SetColor("_SpecRGB", new Color(.25f, .25f, .25f)); m.SetFloat("_SpecPower", 20);
        AssetDatabase.CreateAsset(m, path);
        return m;
    }

    // something he holds, as a plain mesh on one of his bones: placed there like it is on the game's bone `from`
    static Transform Held(Rig r, Dictionary<string, Transform> rf, string mesh, string boneName, Transform from, Transform his, Material mat)
    {
        var smr = rf[mesh].GetComponent<SkinnedMeshRenderer>(); var bone = rf[boneName];
        var src = smr.sharedMesh; var bind = src.bindposes[Array.IndexOf(smr.bones, bone)];
        var me = new Mesh { name = mesh, vertices = src.vertices.Select(v => bind.MultiplyPoint3x4(v)).ToArray(),
            normals = src.normals.Select(v => bind.MultiplyVector(v).normalized).ToArray(), uv = src.uv, triangles = src.triangles };
        me.RecalculateTangents(); me.RecalculateBounds();
        me = Keep(me, r.play + "/" + mesh + ".asset");
        var o = Child(his, mesh);
        o.localPosition = from.InverseTransformPoint(bone.position); o.localRotation = Quaternion.Inverse(from.rotation) * bone.rotation;
        o.gameObject.AddComponent<MeshFilter>().sharedMesh = me; o.gameObject.AddComponent<MeshRenderer>().sharedMaterial = mat;
        return o;
    }

    // Sticks are easier to play with when they reach a bit further. Only the shaft grows: the grip and the tip keep their shape.
    // The game's length is a shape key, for when he plays by himself: his arms in those beats were made for it
    const float LongerSticks = .09f, LongestSticks = .30f, GiantSticks = 4; public const string GameLength = "Game Length", ExtraLength = "Extra Length";
    static void Lengthen(Transform o)
    {
        var mf = o.GetComponent<MeshFilter>(); var mr = o.GetComponent<MeshRenderer>(); var me = mf.sharedMesh; var mat = mr.sharedMaterial;
        var v = me.vertices; var size = me.bounds.size; int ax = size.x > size.y && size.x > size.z ? 0 : size.y > size.z ? 1 : 2;
        float hi = v.Max(p => p[ax]), lo = v.Min(p => p[ax]), tip = Mathf.Max(hi, -lo), from = tip * .05f, to = tip * .85f, dir = hi > -lo ? 1 : -1;
        var back = new Vector3[v.Length]; var extra = new Vector3[v.Length];
        for (int i = 0; i < v.Length; i++) { float more = LongerSticks * Mathf.Clamp01((v[i][ax] * dir - from) / (to - from)) * dir; v[i][ax] += more; back[i][ax] = -more; extra[i][ax] = more * LongestSticks / LongerSticks; }
        me.ClearBlendShapes(); me.vertices = v; me.RecalculateTangents(); me.RecalculateBounds(); me.AddBlendShapeFrame(GameLength, 100, back, null, null); me.AddBlendShapeFrame(ExtraLength, 100, extra, null, null); EditorUtility.SetDirty(me);
        UnityEngine.Object.DestroyImmediate(mf); UnityEngine.Object.DestroyImmediate(mr);
        var sk = o.gameObject.AddComponent<SkinnedMeshRenderer>(); sk.sharedMesh = me; sk.sharedMaterial = mat; var room = me.bounds; var end = room.center; end[ax] += (room.extents[ax] + LongestSticks) * dir; room.Encapsulate(end); sk.localBounds = room; sk.updateWhenOffscreen = false;
    }

    // how long his sticks are, on a dial: the game's 39 cm at the bottom, 48 in the middle, 78 at the top. And giant ones, for fun: four times as big,
    // from where he holds them. They hit what they touch, whatever their size. While he plays by himself they're the game's, in the game's place
    static void StickSizes(Rig r, Dictionary<string, Transform> rf, List<Transform> sticks, VRCExpressionsMenu menu)
    {
        string Len = P + "StickLength", Big = P + "GiantSticks";
        Param(r.fx, Len, AnimatorControllerParameterType.Float, .5f); Param(r.fx, Big, AnimatorControllerParameterType.Bool);
        Synced(r, Len, VRCExpressionParameters.ValueType.Float, .5f, true); Synced(r, Big, VRCExpressionParameters.ValueType.Bool);
        Radial(menu, "Stick Length", Len); Toggle(menu, "Giant Sticks", Big);
        Func<string, float, float, bool, AnimationClip> clip = (name, more, size, game) =>
        {
            var q = new List<object>();
            foreach (var t in sticks)
            {
                string side = t.name.EndsWith("Right") ? "Right" : "Left", path = r.Path(t); var tip = t.Find("Tip"); var way = tip.localRotation * Vector3.up; var end = tip.localPosition;
                var grip = end - way * (.393f + LongerSticks - .048f);                  // 48 mm up from the thick end
                var at = t.localPosition; var turn = t.localRotation; Transform hand = rf[side + "Hand"], own;
                if (game && rf.TryGetValue(side + "StickGame", out own)) { var mesh = rf[side + "Stick"]; at = at + hand.InverseTransformPoint(own.position) - hand.InverseTransformPoint(mesh.position); turn = Quaternion.Inverse(hand.rotation) * own.rotation * Quaternion.Inverse(Quaternion.Inverse(hand.rotation) * mesh.rotation) * turn; }
                at += turn * (grip * (1 - size)); var there = end + way * more;
                q.AddRange(new object[] { path, typeof(SkinnedMeshRenderer), "blendShape." + GameLength, more < 0 ? -more / LongerSticks * 100 : 0f, path, typeof(SkinnedMeshRenderer), "blendShape." + ExtraLength, more > 0 ? more / LongestSticks * 100 : 0f });
                for (int a = 0; a < 3; a++) q.AddRange(new object[] { r.Path(tip), typeof(Transform), "m_LocalPosition." + "xyz"[a], there[a], path, typeof(Transform), "m_LocalPosition." + "xyz"[a], at[a], path, typeof(Transform), "m_LocalScale." + "xyz"[a], size });
                for (int a = 0; a < 4; a++) q.AddRange(new object[] { path, typeof(Transform), "m_LocalRotation." + "xyzw"[a], turn[a] });
            }
            return Const(r, name, q.ToArray());
        };
        r.sticks = Layer(r.fx, "Stick length"); r.stickOwn = new AnimatorState[2];
        for (int i = 0; i < 2; i++)
        {
            string name = i == 0 ? "Sticks" : "Giant sticks"; float size = i == 0 ? 1 : GiantSticks;
            var tree = new BlendTree { name = name, blendParameter = Len, blendType = BlendTreeType.Simple1D, useAutomaticThresholds = false, hideFlags = HideFlags.HideInHierarchy }; AssetDatabase.AddObjectToAsset(tree, r.fx);
            tree.AddChild(clip(name + " short", -LongerSticks, size, false), 0); tree.AddChild(clip(name + " own length", 0, size, false), .5f); tree.AddChild(clip(name + " long", LongestSticks, size, false), 1);
            r.stickOwn[i] = State(r.sticks, name, tree);
        }
        r.sticks.defaultState = r.stickOwn[0]; Go(r.stickOwn[0], r.stickOwn[1], .25f).If(Big, true); Go(r.stickOwn[1], r.stickOwn[0], .25f).If(Big, false);
        r.stickGame = clip("Sticks game length", -LongerSticks, 1, true);
    }

    static Transform Stick(Rig r, Dictionary<string, Transform> rf, string side, Material mat)
    {
        var o = Held(r, rf, "Stick" + side, side + "Stick", rf[side + "Hand"], r.b[side + "Hand"], mat); o.name = "Stick " + side; Lengthen(o); var me = o.GetComponent<SkinnedMeshRenderer>().sharedMesh;
        // the tip is the end furthest from the hand
        var grip = o.InverseTransformPoint(r.b[side + "Hand"].position);
        var ends = me.vertices.OrderByDescending(v => (v - grip).sqrMagnitude).ToArray();
        var tip = ends.Take(6).Aggregate(Vector3.zero, (a, v) => a + v) / 6;
        var butt = me.vertices.OrderByDescending(v => (v - tip).sqrMagnitude).First();
        var t = Child(o, "Tip");
        t.localPosition = tip; t.localRotation = Quaternion.FromToRotation(Vector3.up, tip - butt);
        var c = t.gameObject.AddComponent<VRCContactSender>();
        c.shapeType = ContactBase.ShapeType.Capsule; c.radius = .012f; c.height = .1f; c.position = new Vector3(0, -.045f, 0);
        c.collisionTags = new List<string> { side == "Right" ? "Drumstick_right" : "Drumstick_left" };
        Log(side + " stick: " + ((tip - butt).magnitude * 100).ToString("0") + " cm long, tip " + ((tip - grip).magnitude * 100).ToString("0") + " cm from the wrist");
        return o;
    }

    // ---------------------------------------------------------------- guitars
    static void Guitars(Rig r, Dictionary<string, Transform> rf, string poses, Inst[] all)
    {
        string On = P + "Guitar", Pick = P + "PickHand", Ch = P + "Chord";                                  // On: 0, or which guitar
        Param(r.fx, On, AnimatorControllerParameterType.Int); Param(r.hands, Pick, AnimatorControllerParameterType.Bool); Param(r.hands, Ch, AnimatorControllerParameterType.Int);
        Synced(r, On, VRCExpressionParameters.ValueType.Int); Synced(r, Pick, VRCExpressionParameters.ValueType.Bool); Synced(r, Ch, VRCExpressionParameters.ValueType.Int);
        var menu = SubMenu(r, r.menu, "Guitars");
        var chords = SubMenu(r, menu, "Chords"); Toggle(menu, "Pick Hand", Pick);
        string High = P + "GuitarHeight", Aside = P + "GuitarSide", Hold = P + "HoldPick"; var fit = SubMenu(r, menu, "Position");
        foreach (var p in new[] { High, Aside }) { Param(r.fx, p, AnimatorControllerParameterType.Float, .5f); Synced(r, p, VRCExpressionParameters.ValueType.Float, .5f, true); }
        Radial(fit, "Up / Down", High); Radial(fit, "Left / Right", Aside);
        Paged(r, menu, all.Select((g, i) => (Action<VRCExpressionsMenu>)(m => Toggle(m, g.label, On, i + 1))).ToList(), 3);

        // one bone on his chest. Every guitar's strings run along the very same line in front of it, so the fretboards are level and the neck is
        // in one place whatever he plays. The guitars are moved for that, never the bone: it sits in the middle of every body
        Transform chest = rf["Chest"]; var mine = r.b["Chest"];
        Func<Transform, Quaternion> rot = t => mine.rotation * Quaternion.Inverse(chest.rotation) * t.rotation;
        Func<Transform, Vector3> pos = t => mine.TransformPoint(chest.InverseTransformPoint(t.position));
        // the two dials move everything in here, along his own up and right
        var spot = Child(mine, "Guitar Place"); spot.rotation = r.go.transform.rotation;
        // (one object each: a clip that only moves something's height still writes its whole position, so on one object the second dial undoes the
        // first). Guitar Place itself moves to where he wears this guitar: every body has its own size, so it has its own place on him. The bone
        // comes along, so the pivot stays
        var rise = Child(spot, "Up Down"); var mount = Child(rise, "Guitars");
        var bone = Child(mount, "Guitar"); bone.SetPositionAndRotation(pos(rf["Guitar"]), rot(rf["Guitar"]));
        var gs = new List<Transform>(); var shapes = new List<Mesh>(); var necks = new List<Neck>(); var at_ = new List<Vector3>(); var turn_ = new List<Quaternion>(); float reach = 0; var tail = Vector3.up;
        for (int i = 0; i < all.Length; i++)
        {
            var g = all[i]; var model = AssetDatabase.LoadAssetAtPath<GameObject>(r.dir + "/" + g.part.mesh);
            var smr = model.GetComponentInChildren<SkinnedMeshRenderer>(true);
            var own = smr.bones.First(t => t.name == "Guitar"); var end = own.Find("Guitar_End").localPosition;
            if (i == 0) { tail = end; reach = end.magnitude; }
            // a plain mesh around its own bone, first where the game wears it
            var o = Child(bone, g.label);
            var at = rf[i == 0 ? "Guitar" : "Guitar_" + i];
            o.SetPositionAndRotation(pos(at), rot(at));
            var me = Still(r, smr, own, g.name, shapes);
            o.gameObject.AddComponent<MeshFilter>().sharedMesh = me;
            o.gameObject.AddComponent<MeshRenderer>().sharedMaterials = smr.sharedMaterials;
            o.gameObject.SetActive(false);
            gs.Add(o); necks.Add(NeckOf(me, smr.sharedMaterials, end));
        }
        // the line for all: how the game holds them on average
        Vector3 along = Vector3.zero, front = Vector3.zero, line = Vector3.zero;
        for (int i = 0; i < gs.Count; i++) { along += gs[i].TransformDirection(necks[i].along); front += gs[i].TransformDirection(necks[i].front); }
        along.Normalize(); front = Vector3.ProjectOnPlane(front, along).normalized;
        for (int i = 0; i < gs.Count; i++) line += gs[i].TransformPoint(necks[i].middle) / gs.Count;
        var stand = Quaternion.LookRotation(front, along);
        var flat = Vector3.ProjectOnPlane(necks[0].front, tail).normalized;
        foreach (var o in gs) o.SetParent(mount, true);                       // (they stay where they are while the bone moves)
        bone.SetPositionAndRotation(line, stand * Quaternion.Inverse(Quaternion.LookRotation(flat, tail.normalized)));
        foreach (var o in gs) o.SetParent(bone, true);
        // VRChat pulls the bone's line into the middle of your hand, so that's where the neck has to be: closer to him and a little lower, all of them alike
        var inHand = Vector3.ProjectOnPlane(Vector3.ProjectOnPlane(-r.go.transform.up, along), front).normalized * NeckLower - front * NeckNearer;
        var worn = new List<Vector3>();
        for (int i = 0; i < gs.Count; i++)
        {
            var k = necks[i]; var o = gs[i]; var turned = o.rotation;
            // the game's own spot, for while it plays for him: his fingers were made for that one
            at_.Add(o.localPosition); turn_.Add(o.localRotation);
            Vector3 there = o.TransformPoint(k.middle);
            o.rotation = stand * Quaternion.Inverse(Quaternion.LookRotation(k.front, k.along));
            o.position = line - o.TransformVector(k.middle) + inHand;     // the middle of its body on the bone, all but
            worn.Add(mine.InverseTransformVector(there - line + r.go.transform.up * Worn(all[i].name)));
            Log("  " + all[i].label + ": pivot in the middle of its " + (k.size * 100).ToString("0") + " cm body, neck turned " + Quaternion.Angle(o.rotation, turned).ToString("0.0") + " degrees to match the others, worn " + (worn[i] * 100).ToString("0.0") + " cm from the shared spot" + (k.found ? "" : " (no strings found: lined up by its neck)"));
        }
        Child(bone, "Guitar_End").localPosition = tail;

        // grab the neck, it pivots on its body (Dedkidd's own settings)
        var pb = bone.gameObject.AddComponent<VRCPhysBone>();
        pb.version = VRCPhysBoneBase.Version.Version_1_1;
        pb.ignoreTransforms = gs.ToList();                       // the guitars ride on the bone, they aren't part of the chain
        pb.pull = .06f; pb.spring = 0; pb.stiffness = .2f; pb.gravity = 0; pb.immobile = 0;
        pb.radius = .04f; pb.allowCollision = VRCPhysBoneBase.AdvancedBool.False;
        pb.limitType = VRCPhysBoneBase.LimitType.Angle; pb.maxAngleX = 50;
        pb.allowGrabbing = VRCPhysBoneBase.AdvancedBool.True; pb.allowPosing = VRCPhysBoneBase.AdvancedBool.True;
        pb.snapToHand = true; pb.grabMovement = 1; pb.maxStretch = 0; pb.resetWhenDisabled = true;

        mount.gameObject.SetActive(false);
        var sm = Layer(r.fx, "Guitar");
        for (int i = 0; i <= all.Length; i++)
        {
            var q = new List<object> { r.Path(mount), typeof(GameObject), "m_IsActive", i > 0 ? 1 : 0 };
            for (int k = 0; k < 3; k++) q.AddRange(new object[] { r.Path(spot), typeof(Transform), "m_LocalPosition." + "xyz"[k], spot.localPosition[k] + (i > 0 ? worn[i - 1][k] : 0f) });
            for (int k = 0; k < gs.Count; k++) q.AddRange(new object[] { r.Path(gs[k]), typeof(GameObject), "m_IsActive", k == i - 1 ? 1 : 0 });
            var st = State(sm, i == 0 ? "Off" : all[i - 1].label, Const(r, i == 0 ? "No guitar" : all[i - 1].label, q.ToArray()));
            if (i == 0) sm.defaultState = st; else if (r.man.instruments.Any(x => HasTakes(x.part))) PutDown(st, P + "Drums");
            Any(sm, st, 0, false).Eq(On, i);
        }

        foreach (var ax in new[] { new { n = "Guitar height", p = High, o = rise, q = "m_LocalPosition.y", far = .15f }, new { n = "Guitar side", p = Aside, o = mount, q = "m_LocalPosition.x", far = .12f } })
        {
            var tree = new BlendTree { name = ax.n, blendParameter = ax.p, blendType = BlendTreeType.Simple1D, useAutomaticThresholds = false, hideFlags = HideFlags.HideInHierarchy }; AssetDatabase.AddObjectToAsset(tree, r.fx);
            tree.AddChild(Const(r, ax.n + " least", r.Path(ax.o), typeof(Transform), ax.q, -ax.far), 0); tree.AddChild(Const(r, ax.n + " most", r.Path(ax.o), typeof(Transform), ax.q, ax.far), 1); State(Layer(r.fx, ax.n), ax.n, tree);
        }
        // for Play For Me: the game's own spot, and nobody can swing it out of his hands
        var still = new List<object> { r.Path(bone), typeof(VRCPhysBone), "m_Enabled", 0f, r.Path(mount), typeof(Transform), "m_LocalPosition.x", 0f, r.Path(rise), typeof(Transform), "m_LocalPosition.y", 0f, r.Path(spot), typeof(Transform), "m_LocalPosition.x", spot.localPosition.x, r.Path(spot), typeof(Transform), "m_LocalPosition.y", spot.localPosition.y, r.Path(spot), typeof(Transform), "m_LocalPosition.z", spot.localPosition.z };
        for (int i = 0; i < gs.Count; i++) { for (int k = 0; k < 3; k++) still.AddRange(new object[] { r.Path(gs[i]), typeof(Transform), "m_LocalPosition." + "xyz"[k], at_[i][k] }); for (int k = 0; k < 4; k++) still.AddRange(new object[] { r.Path(gs[i]), typeof(Transform), "m_LocalRotation." + "xyzw"[k], turn_[i][k] }); }
        r.still = Const(r, "Guitar held still", still.ToArray());

        bool fretLeft = !r.man.play.lefty;
        // the game's pick, between thumb and finger while the pick hand is on or the game plays for him
        if (rf.ContainsKey("GuitarPick") && rf.ContainsKey("Thumb"))
        {
            var pickBone = r.b[(fretLeft ? "Right" : "Left") + "ThumbDistal"]; var held = Held(r, rf, "GuitarPick", "Pick", rf["Thumb"], pickBone, PlainMaterial(r, "guitar_pick", r.man.play.pickColor)); held.gameObject.SetActive(false);
            foreach (var p in new[] { Pick, Hold }) Param(r.fx, p, AnimatorControllerParameterType.Bool, p == Hold ? 1 : 0); Param(r.fx, P + "Play", AnimatorControllerParameterType.Int);
            Synced(r, Hold, VRCExpressionParameters.ValueType.Bool, 1, true); Toggle(fit, "Hold a Pick", Hold);
            sm = Layer(r.fx, "Guitar pick"); var no = State(sm, "No pick", Const(r, "No pick", r.Path(held), typeof(GameObject), "m_IsActive", 0)); var yes = State(sm, "Pick", Const(r, "Pick", r.Path(held), typeof(GameObject), "m_IsActive", 1)); sm.defaultState = no;
            Go(no, yes, 0).If(Hold, true).If(Pick, true); Go(no, yes, 0).If(Hold, true).On(On).On(P + "Play"); Go(yes, no, 0).If(Hold, false); Go(yes, no, 0).If(Pick, false).Eq(P + "Play", 0); Go(yes, no, 0).If(Pick, false).Eq(On, 0);
        }
        sm = Layer(r.hands, "TBRB Chords", HandMask(r, fretLeft));
        var none = HandState(r, sm, "Off", null, fretLeft); sm.defaultState = none;
        Any(sm, none, .08f, false).Eq(Ch, 0);
        int n = 0;
        foreach (var gr in r.man.play.chords)
        {
            var m = SubMenu(r, chords, gr.group);
            foreach (var c in gr.items)
            {
                Toggle(m, c.label, Ch, c.value);
                Any(sm, HandState(r, sm, c.label, HandClip(r, poses, c.take, fretLeft), fretLeft), .08f, false).Eq(Ch, c.value); n++;
            }
        }
        sm = Layer(r.hands, "TBRB Pick hand", HandMask(r, !fretLeft));
        none = HandState(r, sm, "Off", null, !fretLeft); sm.defaultState = none;
        var pick = HandState(r, sm, "Pick", HandClip(r, poses, "PickHand", !fretLeft), !fretLeft);
        Go(none, pick, .08f).If(Pick, true); Go(pick, none, .08f).If(Pick, false);
        Log(all.Length + " guitar(s) on one bone, " + (reach * 100).ToString("0") + " cm long, " + n + " chord shapes on the " + (fretLeft ? "left" : "right") + " hand");
    }

    const float NeckNearer = .027f, NeckLower = .02f;                       // from that pivot
    const float StringsInFront = .042f;                                     // metres from the pivot to the strings: inside the wood of thin basses and thick acoustics
    // alike. Only the Framus 12 has its strings so high that the pivot is a centimetre in front of its top

    struct Neck { public Vector3 at, along, front, middle; public float size; public bool found; }

    // where a guitar's strings run, in its own bone's space: a point on them, the way up the neck, the way they face, and its pivot: halfway up
    // the body, StringsInFront behind the strings
    static Neck NeckOf(Mesh me, Material[] mats, Vector3 end)
    {
        var up = end.normalized; var v = me.vertices; var tri = new List<int>();
        for (int i = 0; i < me.subMeshCount && i < mats.Length; i++) if (mats[i] && mats[i].name.ToLower().Contains("string")) tri.AddRange(me.GetTriangles(i));
        bool found = tri.Count > 0; if (!found) tri.AddRange(me.triangles);
        float top = tri.Max(i => Vector3.Dot(v[i], up));
        Func<List<int>, Vector3, float, List<Vector3>> slice = (t, dir, h) =>
        {
            var p = new List<Vector3>();
            for (int i = 0; i < t.Count; i += 3) for (int k = 0; k < 3; k++)
            {
                Vector3 a = v[t[i + k]], b = v[t[i + (k + 1) % 3]]; float da = Vector3.Dot(a, dir) - h, db = Vector3.Dot(b, dir) - h;
                if (da * db < 0) p.Add(a + (b - a) * (da / (da - db)));
            }
            return p;
        };
        Func<List<Vector3>, Vector3> middle = p => { var b = new Bounds(p[0], Vector3.zero); foreach (var x in p) b.Encapsulate(x); return b.center; };
        List<Vector3> low = slice(tri, up, top * .5f), high = slice(tri, up, top * .88f); var n = new Neck { found = found };
        if (low.Count == 0 || high.Count == 0) { n.found = false; n.along = up; n.front = Vector3.ProjectOnPlane(Mathf.Abs(up.z) < .9f ? Vector3.forward : Vector3.right, up).normalized; return n; }
        Vector3 c = middle(low), d = middle(high), one = high.OrderByDescending(x => (x - d).sqrMagnitude).First(), two = high.OrderByDescending(x => (x - one).sqrMagnitude).First();
        n.along = (d - c).normalized; n.at = c - n.along * (Vector3.Dot(c, up) / Vector3.Dot(n.along, up));
        n.front = Vector3.Cross(n.along, one - two).normalized; if (Vector3.Dot(n.front, n.at) < 0) n.front = -n.front;      // the strings are on the front
        // the body is where it's wider than 16 cm. No neck or headstock is
        var all = me.triangles.ToList(); Vector3 side = Vector3.Cross(n.front, n.along); float from = float.MaxValue, to = float.MinValue;
        for (float h = -.5f; h < .6f; h += .01f) { var p = slice(all, n.along, h); if (p.Count > 1 && p.Max(x => Vector3.Dot(x, side)) - p.Min(x => Vector3.Dot(x, side)) > .16f) { from = Mathf.Min(from, h); to = Mathf.Max(to, h); } }
        float half = to > from ? (from + to) / 2 : 0; n.size = Mathf.Max(0, to - from);
        n.middle = n.at + n.along * (half - Vector3.Dot(n.at, n.along)) - n.front * StringsInFront;
        return n;
    }

    // how high he wears it, in metres from the game's one spot for all: the early ones high on his chest, the later ones lower
    static float Worn(string name)
    {
        Func<string, bool> has = name.Contains;
        if (has("325") || has("425") || has("1996")) return .055f;
        if (has("hofner")) return .05f;
        if (has("ricken360")) return .035f;
        if (has("gretsch")) return .025f;
        if (has("j160") || has("texan") || has("framus") || has("d28") || has("ramirez") || has("j200")) return .01f;
        if (has("casino") || has("es345")) return -.015f;
        if (has("lespaul") || has("sg_")) return -.03f;
        if (has("4001")) return -.035f;
        return -.05f;                                                       // the Fenders
    }

    // made again in the same file, so Beatles that were made from the big prefab keep theirs
    static Mesh Keep(Mesh me, string path)
    {
        var old = AssetDatabase.LoadAssetAtPath<Mesh>(path); if (old == null) { AssetDatabase.CreateAsset(me, path); return me; }
        EditorUtility.CopySerialized(me, old); EditorUtility.SetDirty(old); UnityEngine.Object.DestroyImmediate(me); return old;
    }

    // a skinned mesh as a plain one, in its bone's own space
    // (the same guitar in another finish uses the mesh of the first one: shapes)
    static Mesh Still(Rig r, SkinnedMeshRenderer smr, Transform bone, string name, List<Mesh> shapes)
    {
        var bind = smr.sharedMesh.bindposes[Array.IndexOf(smr.bones, bone)];
        var me = UnityEngine.Object.Instantiate(smr.sharedMesh); me.name = name;
        me.vertices = me.vertices.Select(v => bind.MultiplyPoint3x4(v)).ToArray();
        me.normals = me.normals.Select(v => bind.MultiplyVector(v).normalized).ToArray();
        me.tangents = me.tangents.Select(t => { var v = bind.MultiplyVector(t).normalized; return new Vector4(v.x, v.y, v.z, t.w); }).ToArray();
        me.boneWeights = null; me.bindposes = new Matrix4x4[0];
        me.RecalculateBounds();
        var twin = shapes.FirstOrDefault(x => Twin(x, me)); if (twin) { Log("  " + InstName(name) + " is the " + InstName(twin.name) + " in another finish: one mesh for both"); UnityEngine.Object.DestroyImmediate(me); return twin; }
        string path = r.play + "/" + name + ".asset";
        me = Keep(me, path); shapes.Add(me); return me;
    }

    // the same thing with another picture on it. The game's own copies differ in a few corners
    static bool Twin(Mesh a, Mesh b)
    {
        if (a == b) return true; if (a.vertexCount != b.vertexCount || a.subMeshCount != b.subMeshCount || a.blendShapeCount != b.blendShapeCount || a.bindposes.Length != b.bindposes.Length) return false;
        for (int i = 0; i < a.subMeshCount; i++) if (a.GetIndexCount(i) != b.GetIndexCount(i)) return false;
        Vector3[] va = a.vertices, vb = b.vertices; Vector2[] ua = a.uv, ub = b.uv; if (ua.Length != ub.Length) return false; int off = 0, most = va.Length / 50; float far = Mathf.Max(1e-6f, a.bounds.size.magnitude * .001f);
        for (int i = 0; i < va.Length; i++) if ((va[i] - vb[i]).magnitude > far || ua.Length > 0 && (ua[i] - ub[i]).magnitude > .003f) if (++off > most) return false;
        Matrix4x4[] ma = a.bindposes, mb = b.bindposes; for (int i = 0; i < ma.Length; i++) for (int k = 0; k < 16; k++) if (Mathf.Abs(ma[i][k] - mb[i][k]) > .002f) return false;
        BoneWeight[] wa = a.boneWeights, wb = b.boneWeights; off = 0; for (int i = 0; i < wa.Length; i++) if (wa[i].boneIndex0 != wb[i].boneIndex0 && ++off > most) return false;
        return true;
    }

    // ---------------------------------------------------------------- hair
    static void Hair(Rig r)
    {
        var made = 0;
        var skins = r.go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(s => s.name == "Body" || s.name.StartsWith("Hair_"))
            .Select(s => new { bones = s.bones, bind = s.sharedMesh.bindposes, v = s.sharedMesh.vertices, bw = s.sharedMesh.boneWeights }).ToArray();
        foreach (var root in r.b["Head"].Cast<Transform>().Where(t => t.name.StartsWith("hair")).ToArray())
        {
            if (root.GetComponent<VRCPhysBone>()) continue;                  // yours stays
            if (r.man.member == "george" && root.name.StartsWith("hair_back") && root.name.Contains("revolver")) continue;      // the back of his Revolver hair is one big piece, and swings like one
            var chain = new List<Transform> { root }; while (chain.Last().childCount > 0) chain.Add(chain.Last().GetChild(0));
            // the last bone has no child to point at: aim it down the middle of the hair it moves
            var end = Vector3.zero; bool used = false;
            foreach (var bone in chain)
            {
                var sum = Vector3.zero; float w = 0;
                foreach (var s in skins)
                {
                    int bi = Array.IndexOf(s.bones, bone); if (bi < 0) continue;
                    var bind = s.bind[bi]; var v = s.v; var bw = s.bw;
                    for (int i = 0; i < v.Length; i++)
                    {
                        float x = (bw[i].boneIndex0 == bi ? bw[i].weight0 : 0) + (bw[i].boneIndex1 == bi ? bw[i].weight1 : 0) + (bw[i].boneIndex2 == bi ? bw[i].weight2 : 0) + (bw[i].boneIndex3 == bi ? bw[i].weight3 : 0);
                        if (x > .05f) { sum += bind.MultiplyPoint3x4(v[i]) * x; w += x; }
                    }
                }
                used |= w > .5f;
                if (bone == chain.Last() && w > 0) end = sum / w * 1.6f;
            }
            if (!used) continue;                                             // this hairstyle doesn't move it
            var pb = root.gameObject.AddComponent<VRCPhysBone>();
            pb.version = VRCPhysBoneBase.Version.Version_1_1;
            pb.endpointPosition = end;
            pb.pull = .5f; pb.spring = .8f; pb.stiffness = .2f; pb.gravity = 0;      // Dedkidd's own hair settings
            pb.radius = 0; pb.limitType = VRCPhysBoneBase.LimitType.Angle; pb.maxAngleX = 35;
            pb.allowCollision = VRCPhysBoneBase.AdvancedBool.False; pb.allowGrabbing = VRCPhysBoneBase.AdvancedBool.False; pb.allowPosing = VRCPhysBoneBase.AdvancedBool.False;
            made++;
        }
        Log(made + " hair PhysBones added");
    }
#endif
}
#endif
