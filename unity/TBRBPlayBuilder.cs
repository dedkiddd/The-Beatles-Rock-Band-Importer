// Makes a Beatle playable in VRChat. Select an avatar folder that has been built (see TBRBAvatarBuilder.cs), then:
//   TBRB > Make Playable
// It makes "<name>_play.prefab", a variant of the avatar's own prefab: changes to the avatar show up in it too.
//
//   Drums    A kit that locks itself in the world, stick contacts on every drum and cymbal with the game's own hit
//            animations, right fist = kick, left fist = close the hi-hat, and feet pinned to the pedals.
//   Guitars  Strapped on where the game has it, a PhysBone to grab the neck and pivot it on its body, the game's
//            chord shapes in a menu, and a pick hand.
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
    [Serializable] class KitPlay { public Take[] takes; public Pad[] pads; public float[] hips; }
    [Serializable] class Chord { public string label, take; public int value; }
    [Serializable] class ChordGroup { public string group; public Chord[] items; }
    [Serializable] class Play { public string poses, refs; public ChordGroup[] chords; public bool lefty; public string[] takes; public float[] stickColor; }

    static bool HasTakes(Manifest m) { return m.prop != null && m.prop.play != null && m.prop.play.takes != null && m.prop.play.takes.Length > 0; }

    static void KitTakes(ModelImporter mi)
    {
        mi.importAnimation = true;
        mi.animationCompression = ModelImporterAnimationCompression.Off;
        mi.resampleCurves = false;
        mi.avatarSetup = ModelImporterAvatarSetup.NoAvatar;
    }

    // Blender's metres (Z up, facing -Y) as Unity's (Y up, facing +Z)
    static Vector3 U(float[] v) { return new Vector3(-v[0], v[2], -v[1]); }

#if VRC_SDK_VRCSDK3
    const string P = "TBRB/";

    [MenuItem("TBRB/Make Playable")]
    static void PlayableMenu()
    {
        var dir = Selection.activeObject ? AssetDatabase.GetAssetPath(Selection.activeObject) : "";
        if (dir != "" && !AssetDatabase.IsValidFolder(dir)) dir = Path.GetDirectoryName(dir).Replace('\\', '/');
        if (dir == "" || !File.Exists(Path.GetFullPath(dir + "/manifest.json")))
        {
            EditorUtility.DisplayDialog("TBRB", "Select the avatar's folder first (the one with manifest.json in it).", "OK");
            return;
        }
        var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
        string path = dir + "/" + man.name + "_play.prefab";
        if (AssetDatabase.LoadAssetAtPath<GameObject>(path) != null && !EditorUtility.DisplayDialog("TBRB",
            man.name + "_play already exists. Make it again? Anything you added to that prefab itself will be lost " +
            "(your changes to " + man.name + " are safe).", "Make it again", "Cancel")) return;
        log.Length = 0;
        try { EditorGUIUtility.PingObject(MakePlayable(dir)); Debug.Log("[TBRB] " + log); }
        catch (Exception e) { Debug.LogException(e); }
    }

    // ---------------------------------------------------------------- small helpers
    class Rig
    {
        public string dir; public Manifest man; public GameObject go; public Dictionary<string, Transform> b;
        public AnimatorController fx, hands;
        public List<VRCExpressionParameters.Parameter> prms = new List<VRCExpressionParameters.Parameter>();
        public VRCExpressionsMenu menu;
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
        var s = sm.AddState(name);
        s.motion = m; s.writeDefaultValues = writeDefaults;
        return s;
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
    static AnimatorStateTransition Eq(this AnimatorStateTransition t, string p, int v, bool same = true) { t.AddCondition(same ? AnimatorConditionMode.Equals : AnimatorConditionMode.NotEqual, v, p); return t; }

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

    // ---------------------------------------------------------------- build
    static GameObject MakePlayable(string dir)
    {
        var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
        if (man.play == null || string.IsNullOrEmpty(man.play.poses)) throw new Exception("This export has no playing data. Export it again with add-on 2.5 or newer, with an instrument.");
        var basePrefab = AssetDatabase.LoadAssetAtPath<GameObject>(dir + "/" + man.name + ".prefab");
        if (basePrefab == null) basePrefab = Build(dir, false);

        string prop = dir + "/" + man.prop.mesh, poses = dir + "/" + man.play.poses, refs = dir + "/" + man.play.refs;
        var pi = (ModelImporter)AssetImporter.GetAtPath(prop);
        if (pi.animationType != ModelImporterAnimationType.Generic || (HasTakes(man) && !pi.importAnimation))
        {
            pi.animationType = ModelImporterAnimationType.Generic;
            if (HasTakes(man)) KitTakes(pi);
            pi.SaveAndReimport();
        }
        var bi = (ModelImporter)AssetImporter.GetAtPath(dir + "/" + man.avatar.mesh);
        if (MakeHuman(bi, dir + "/" + man.avatar.mesh)) bi.SaveAndReimport();
        var hi = (ModelImporter)AssetImporter.GetAtPath(poses);
        hi.importAnimation = true; hi.animationCompression = ModelImporterAnimationCompression.Off;
        MakeHuman(hi, poses);
        hi.SaveAndReimport();
        var ri = (ModelImporter)AssetImporter.GetAtPath(refs);
        if (!ri.isReadable || ri.animationType != ModelImporterAnimationType.Generic)
        {
            ri.isReadable = true; ri.importAnimation = false; ri.animationType = ModelImporterAnimationType.Generic;
            ri.avatarSetup = ModelImporterAvatarSetup.NoAvatar; ri.materialImportMode = ModelImporterMaterialImportMode.None;
            ri.SaveAndReimport();
        }
        if (!AssetDatabase.IsValidFolder(dir + "/Play")) AssetDatabase.CreateFolder(dir, "Play");

        var go = (GameObject)PrefabUtility.InstantiatePrefab(basePrefab);
        var refGo = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(refs));
        refGo.hideFlags = HideFlags.HideAndDontSave;
        try
        {
            go.name = man.name + "_play";
            go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            var r = new Rig { dir = dir, man = man, go = go, b = new Dictionary<string, Transform>() };
            foreach (var t in go.GetComponentsInChildren<Transform>(true)) if (!r.b.ContainsKey(t.name)) r.b[t.name] = t;
            var rf = refGo.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());

            r.fx = StageController(go, dir, "/Play/FX.controller");
            r.hands = HandsController(dir + "/Play/Hands.controller");
            r.menu = Fresh<VRCExpressionsMenu>(dir + "/Play/Menu.asset");
            Synced(r, StageParam, VRCExpressionParameters.ValueType.Float, 0, true);
            foreach (var c in new[] { r.fx, r.hands })
            {
                Param(c, "GestureLeft", AnimatorControllerParameterType.Int);
                Param(c, "GestureRight", AnimatorControllerParameterType.Int);
            }
            if (HasTakes(man)) Drums(r, rf, poses, prop); else Guitar(r, rf, poses);
            Radial(r.menu, "Stage Lights", StageParam);
            Hair(r);

            var ps = Fresh<VRCExpressionParameters>(dir + "/Play/Parameters.asset");
            ps.parameters = r.prms.ToArray();
            var d = go.GetComponent<VRCAvatarDescriptor>();
            d.customExpressions = true; d.expressionParameters = ps; d.expressionsMenu = r.menu;
            var layers = d.baseAnimationLayers;
            for (int i = 0; i < layers.Length; i++)
            {
                if (layers[i].type == VRCAvatarDescriptor.AnimLayerType.FX) layers[i] = Layer(VRCAvatarDescriptor.AnimLayerType.FX, r.fx);
                if (layers[i].type == VRCAvatarDescriptor.AnimLayerType.Gesture) layers[i] = Layer(VRCAvatarDescriptor.AnimLayerType.Gesture, r.hands);
            }
            d.baseAnimationLayers = layers;
            foreach (var o in new UnityEngine.Object[] { ps, r.menu, r.fx, r.hands }) EditorUtility.SetDirty(o);
            foreach (var m in AssetDatabase.LoadAllAssetsAtPath(dir + "/Play/Menu.asset")) EditorUtility.SetDirty(m);
            AssetDatabase.SaveAssets();
            Log("Synced parameters: " + ps.CalcTotalCost() + " of 256 bits");
            return PrefabUtility.SaveAsPrefabAsset(go, dir + "/" + man.name + "_play.prefab");
        }
        finally { UnityEngine.Object.DestroyImmediate(go); UnityEngine.Object.DestroyImmediate(refGo); }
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
    static void Drums(Rig r, Dictionary<string, Transform> rf, string poses, string prop)
    {
        var play = r.man.prop.play;
        var bt = AnimatorControllerParameterType.Bool;
        string On = P + "Drums", Move = P + "MoveKit", Pin = P + "PinFeet", Height = P + "KitHeight";
        foreach (var c in new[] { r.fx, r.hands }) Param(c, On, bt);
        Param(r.fx, Move, bt); Param(r.fx, Pin, bt, 1); Param(r.fx, Height, AnimatorControllerParameterType.Float, .5f);
        Synced(r, On, VRCExpressionParameters.ValueType.Bool); Synced(r, Move, VRCExpressionParameters.ValueType.Bool);
        Synced(r, Pin, VRCExpressionParameters.ValueType.Bool, 1, true); Synced(r, Height, VRCExpressionParameters.ValueType.Float, .5f, true);
        var menu = SubMenu(r, r.menu, "Drums");
        Toggle(menu, "Drums", On); Toggle(menu, "Move Kit", Move); Toggle(menu, "Pin Feet", Pin); Radial(menu, "Kit Height", Height);

        // the kit: seat under his hips. It follows him until it locks to the world
        var root = Child(r.go.transform, "Drums");
        var lift = Child(root, "Height");
        var kit = ((GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(r.dir + "/" + r.man.instrument + ".prefab"), lift)).transform;
        kit.name = "Kit";
        var hips = U(play.hips); var his = r.go.transform.InverseTransformPoint(r.b["Hips"].position);
        kit.localPosition = new Vector3(his.x - hips.x, 0, his.z - hips.z);
        var kb = kit.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
        var drop = root.gameObject.AddComponent<VRCParentConstraint>();
        Source(drop, r.go.transform); drop.IsActive = true;

        // sticks
        var stickMat = StickMaterial(r);
        var stickObjs = new List<Transform>();
        foreach (var side in new[] { "Right", "Left" }) stickObjs.Add(Stick(r, rf, side, stickMat));

        // where they can land
        var pads = Child(kit, "Contacts");
        int count = 0;
        var hitBy = new Dictionary<string, List<string>>();
        foreach (var p in play.pads)
        {
            var list = hitBy[p.name] = new List<string>();
            Vector3 mid = U(p.middle), n = U(p.normal).normalized;
            if (!p.cymbal)
            {
                // a ball whose top just clears the head: 6 cm in the middle, nothing past the rim
                float a = p.radius * .97f, h = .06f, R = (a * a + h * h) / (2 * h);
                list.Add(Receiver(pads, p.name, mid + n * (h - R), Quaternion.LookRotation(n), R, 0)); count++;
            }
            else
            {
                // two flat strips across his side of the cymbal: a ball this wide would reach the drums below
                var to = Vector3.ProjectOnPlane(hips - mid, n).normalized;
                var along = Quaternion.LookRotation(n, Vector3.Cross(n, to));
                foreach (var f in new[] { .35f, .8f })
                {
                    float half = Mathf.Sqrt(1 - f * f) * p.radius;
                    list.Add(Receiver(pads, p.name + (f < .5f ? "" : "Edge"), mid + to * (f * p.radius) - n * .035f, along, .06f, half * 2)); count++;
                }
            }
        }
        Log(play.pads.Length + " drums and cymbals, " + count + " contact receivers, 2 senders");

        // on / off / locked in the world
        string kp = r.Path(kit), rp = r.Path(root);
        var active = new List<object>(); var idle = new List<object>();
        foreach (var t in stickObjs.Concat(new[] { kit })) { active.AddRange(new object[] { r.Path(t), typeof(GameObject), "m_IsActive", 1 }); idle.AddRange(new object[] { r.Path(t), typeof(GameObject), "m_IsActive", 0 }); t.gameObject.SetActive(false); }
        Func<List<object>, int, object[]> with = (l, f) => l.Concat(new object[] { rp, typeof(VRCParentConstraint), "FreezeToWorld", f }).ToArray();
        var sm = Layer(r.fx, "Drums");
        var off = State(sm, "Off", Const(r, "Drums off", with(idle, 0)));
        var follow = State(sm, "Following", Const(r, "Drums following", with(active, 0)));
        var placing = Const(r, "Drums placing", with(active, 0));
        foreach (var bd in AnimationUtility.GetCurveBindings(placing)) AnimationUtility.SetEditorCurve(placing, bd, AnimationCurve.Constant(0, .2f, AnimationUtility.GetEditorCurve(placing, bd).Evaluate(0)));
        var place = State(sm, "Placing", placing);
        var locked = State(sm, "Locked", Const(r, "Drums locked", with(active, 1)));
        sm.defaultState = off;
        Go(off, place, 0).If(On, true); Go(place, locked, 0, 1);            // 0.2 s to settle under him, then it stays
        Go(locked, follow, 0).If(Move, true).If(On, true); Go(follow, locked, 0).If(Move, false).If(On, true);
        foreach (var s in new[] { place, follow, locked }) Go(s, off, 0).If(On, false);

        sm = Layer(r.fx, "Kit height");
        var tree = new BlendTree { name = "Kit height", blendParameter = Height, blendType = BlendTreeType.Simple1D, useAutomaticThresholds = false, hideFlags = HideFlags.HideInHierarchy };
        AssetDatabase.AddObjectToAsset(tree, r.fx);
        tree.AddChild(Const(r, "Kit low", r.Path(lift), typeof(Transform), "m_LocalPosition.y", -.3f), 0);
        tree.AddChild(Const(r, "Kit high", r.Path(lift), typeof(Transform), "m_LocalPosition.y", .3f), 1);
        State(sm, "Height", tree);

        // the game's animations
        Func<string, AnimationClip> take = name =>
        {
            var src = Find(prop, name); var t = play.takes.First(x => x.name == name);
            if (src == null) throw new Exception("The kit has no take " + name);
            var c = new AnimationClip { frameRate = src.frameRate };
            var want = new HashSet<string>(t.bones); int n = 0;
            foreach (var b in AnimationUtility.GetCurveBindings(src))
            {
                if (b.type != typeof(Transform) || b.propertyName.StartsWith("m_LocalScale") || !want.Contains(b.path.Split('/').Last())) continue;
                AnimationUtility.SetEditorCurve(c, EditorCurveBinding.FloatCurve(kp + "/" + b.path, b.type, b.propertyName), AnimationUtility.GetEditorCurve(src, b)); n++;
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
        var up = State(sm, "Up", kRest); var kick = State(sm, "Kick", take("Kick")); var held = State(sm, "Held", kRest);
        sm.defaultState = up;
        Go(up, kick, .02f).Eq("GestureRight", 1).If(On, true);
        Go(kick, up, .06f, .35f).Eq("GestureRight", 1, false);
        Go(kick, held, .05f, 1);
        Go(held, up, 0).Eq("GestureRight", 1, false);
        sm = Layer(r.fx, "Hi-hat pedal");
        var open = State(sm, "Open", take("HiHatUp")); var shut = State(sm, "Closed", take("HiHatDown"));
        sm.defaultState = open;
        Go(open, shut, .05f).Eq("GestureLeft", 1); Go(shut, open, .08f).Eq("GestureLeft", 1, false);

        // his legs follow the seated pair on the kit, so the feet stay on the pedals and work them
        var pins = Child(root, "Leg pins");
        var pinOn = new List<object>(); var pinOff = new List<object>();
        foreach (var side in new[] { "Left", "Right" })
            foreach (var part in new[] { "UpperLeg", "LowerLeg", "Foot", "Toes" })
            {
                var o = Child(pins, "Pin " + side + part);              // not the bone's own name: two of those confuse things
                VRCConstraintBase c = part == "UpperLeg" ? (VRCConstraintBase)o.gameObject.AddComponent<VRCParentConstraint>() : o.gameObject.AddComponent<VRCRotationConstraint>();
                c.TargetTransform = r.b[side + part];
                Source(c, kb["Pin_" + side + part]);
                c.IsActive = false;
                foreach (var l in new[] { pinOn, pinOff }) l.AddRange(new object[] { r.Path(o), c.GetType(), "IsActive", l == pinOn ? 1 : 0 });
            }
        sm = Layer(r.fx, "Feet on the pedals");
        var free = State(sm, "Free", Const(r, "Feet free", pinOff.ToArray())); var pinned = State(sm, "Pinned", Const(r, "Feet pinned", pinOn.ToArray()));
        sm.defaultState = free;
        Go(free, pinned, 0).If(On, true).If(Pin, true);
        Go(pinned, free, 0).If(On, false); Go(pinned, free, 0).If(Pin, false);

        // both hands hold the sticks the way he does
        foreach (var left in new[] { true, false })
        {
            string side = left ? "Left" : "Right";
            sm = Layer(r.hands, "TBRB " + side + " stick", HandMask(r, left));
            var none = HandState(r, sm, "Off", null, left); var hold = HandState(r, sm, "Holding", HandClip(r, poses, "Sticks" + side, left), left);
            sm.defaultState = none;
            Go(none, hold, .1f).If(On, true); Go(hold, none, .1f).If(On, false);
        }
    }

    static void Source(VRCConstraintBase c, Transform t)
    {
        var s = new VRCConstraintSource { SourceTransform = t, Weight = 1 };
        c.Sources.Clear(); c.Sources.Add(s);
        c.GlobalWeight = 1; c.Locked = true;
    }

    static string Receiver(Transform parent, string name, Vector3 at, Quaternion rot, float radius, float height)
    {
        var o = Child(parent, name);
        o.localPosition = at; o.localRotation = rot;
        var c = o.gameObject.AddComponent<VRCContactReceiver>();
        c.shapeType = height > 0 ? ContactBase.ShapeType.Capsule : ContactBase.ShapeType.Sphere;
        c.radius = radius; c.height = Mathf.Max(height, radius * 2);
        c.collisionTags = new List<string> { "Drumstick_right", "Drumstick_left" };
        c.allowSelf = true; c.allowOthers = true; c.localOnly = false;
        c.receiverType = ContactReceiver.ReceiverType.OnEnter;
        c.minVelocity = .4f;                                      // resting a stick on a drum isn't a hit
        c.parameter = P + "Hit/" + name;
        return c.parameter;
    }

    static Material StickMaterial(Rig r)
    {
        string path = r.dir + "/Materials/drumstick.mat";
        var m = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (m != null) return m;
        m = new Material(Shader.Find("TBRB/Character"));
        m.SetColor("_Color", Col(r.man.play.stickColor));
        m.SetColor("_SpecRGB", new Color(.25f, .25f, .25f)); m.SetFloat("_SpecPower", 20);
        AssetDatabase.CreateAsset(m, path);
        return m;
    }

    static Transform Stick(Rig r, Dictionary<string, Transform> rf, string side, Material mat)
    {
        var smr = rf["Stick" + side].GetComponent<SkinnedMeshRenderer>();
        var bone = rf[side + "Stick"]; var hand = rf[side + "Hand"];
        var src = smr.sharedMesh; var bind = src.bindposes[Array.IndexOf(smr.bones, bone)];
        var me = new Mesh { name = "Stick" + side, vertices = src.vertices.Select(v => bind.MultiplyPoint3x4(v)).ToArray(),
            normals = src.normals.Select(v => bind.MultiplyVector(v).normalized).ToArray(), uv = src.uv, triangles = src.triangles };
        me.RecalculateTangents(); me.RecalculateBounds();
        string path = r.dir + "/Play/Stick" + side + ".asset";
        AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(me, path);

        var o = Child(r.b[side + "Hand"], "Stick " + side);
        o.localPosition = hand.InverseTransformPoint(bone.position);
        o.localRotation = Quaternion.Inverse(hand.rotation) * bone.rotation;
        o.gameObject.AddComponent<MeshFilter>().sharedMesh = me;
        o.gameObject.AddComponent<MeshRenderer>().sharedMaterial = mat;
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
    static void Guitar(Rig r, Dictionary<string, Transform> rf, string poses)
    {
        var bt = AnimatorControllerParameterType.Bool;
        string On = P + "Guitar", Pick = P + "PickHand", Ch = P + "Chord";
        Param(r.fx, On, bt); Param(r.hands, Pick, bt); Param(r.hands, Ch, AnimatorControllerParameterType.Int);
        Synced(r, On, VRCExpressionParameters.ValueType.Bool); Synced(r, Pick, VRCExpressionParameters.ValueType.Bool); Synced(r, Ch, VRCExpressionParameters.ValueType.Int);
        string label = r.man.instrument.StartsWith("bass") ? "Bass" : "Guitar";
        var menu = SubMenu(r, r.menu, label);
        Toggle(menu, label, On); Toggle(menu, "Pick Hand", Pick);

        // on his chest, where the game straps it
        var mount = Child(r.b["Chest"], label);
        var g = ((GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(r.dir + "/" + r.man.instrument + ".prefab"), mount)).transform;
        var bone = g.GetComponentsInChildren<Transform>(true).First(t => t.name == "Guitar" && t.Find("Guitar_End"));
        Transform chest = rf["Chest"], at = rf["Guitar"];
        var wantRot = r.b["Chest"].rotation * Quaternion.Inverse(chest.rotation) * at.rotation;
        var wantPos = r.b["Chest"].TransformPoint(chest.InverseTransformPoint(at.position));
        g.rotation = wantRot * Quaternion.Inverse(bone.rotation) * g.rotation;
        g.position += wantPos - bone.position;

        // grab the neck, it pivots on its body (Dedkidd's own settings)
        var pb = bone.gameObject.AddComponent<VRCPhysBone>();
        pb.version = VRCPhysBoneBase.Version.Version_1_1;
        pb.pull = .06f; pb.spring = 0; pb.stiffness = .2f; pb.gravity = 0; pb.immobile = 0;
        pb.radius = .04f; pb.allowCollision = VRCPhysBoneBase.AdvancedBool.False;
        pb.limitType = VRCPhysBoneBase.LimitType.Angle; pb.maxAngleX = 50;
        pb.allowGrabbing = VRCPhysBoneBase.AdvancedBool.True; pb.allowPosing = VRCPhysBoneBase.AdvancedBool.True;
        pb.snapToHand = true; pb.grabMovement = 1; pb.maxStretch = 0; pb.resetWhenDisabled = true;

        mount.gameObject.SetActive(false);
        var sm = Layer(r.fx, label);
        var off = State(sm, "Off", Const(r, label + " off", r.Path(mount), typeof(GameObject), "m_IsActive", 0));
        var on = State(sm, "On", Const(r, label + " on", r.Path(mount), typeof(GameObject), "m_IsActive", 1));
        sm.defaultState = off;
        Go(off, on, 0).If(On, true); Go(on, off, 0).If(On, false);

        bool fretLeft = !r.man.play.lefty;
        sm = Layer(r.hands, "TBRB Chords", HandMask(r, fretLeft));
        var none = HandState(r, sm, "Off", null, fretLeft); sm.defaultState = none;
        Any(sm, none, .08f, false).Eq(Ch, 0);
        var chords = SubMenu(r, menu, "Chords"); int n = 0;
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
        Log(label + " on his chest, " + n + " chord shapes on the " + (fretLeft ? "left" : "right") + " hand");
    }

    // ---------------------------------------------------------------- hair
    static void Hair(Rig r)
    {
        var made = 0;
        var skins = r.go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(s => s.name == "Body" || s.name == "Outfit").ToArray();
        foreach (var root in r.b["Head"].Cast<Transform>().Where(t => t.name.StartsWith("hair")).ToArray())
        {
            if (root.GetComponent<VRCPhysBone>()) continue;                  // yours stays
            var chain = new List<Transform> { root }; while (chain.Last().childCount > 0) chain.Add(chain.Last().GetChild(0));
            // the last bone has no child to point at: aim it down the middle of the hair it moves
            var end = Vector3.zero; bool used = false;
            foreach (var bone in chain)
            {
                var sum = Vector3.zero; float w = 0;
                foreach (var s in skins)
                {
                    int bi = Array.IndexOf(s.bones, bone); if (bi < 0) continue;
                    var bind = s.sharedMesh.bindposes[bi]; var v = s.sharedMesh.vertices; var bw = s.sharedMesh.boneWeights;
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
        Log(made + " hair PhysBones");
    }

    // ---------------------------------------------------------------- test pictures ("Preview~/play.txt")
    static void Reach(Transform[] joints, Transform tip, Vector3 goal)
    {
        for (int k = 0; k < 40; k++)
            foreach (var j in joints)
                j.rotation = Quaternion.Slerp(Quaternion.identity, Quaternion.FromToRotation(tip.position - j.position, goal - j.position), .5f) * j.rotation;
    }

    static void TestPlay(string dir)
    {
        log.Length = 0;
        Scene scene = default(Scene); bool open = false;
        try
        {
            string path = dir + "/" + Path.GetFileName(dir) + "_play.prefab";
            var prefab = MakePlayable(dir);
            var man = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.GetFullPath(dir + "/manifest.json")));
            scene = EditorSceneManager.NewPreviewScene(); open = true;
            var go = UnityEngine.Object.Instantiate(prefab); SceneManager.MoveGameObjectToScene(go, scene);
            var cgo = new GameObject("cam"); SceneManager.MoveGameObjectToScene(cgo, scene);
            var cam = cgo.AddComponent<Camera>();
            cam.scene = scene; cam.enabled = false; cam.clearFlags = CameraClearFlags.SolidColor; cam.allowHDR = false;
            cam.backgroundColor = new Color(.18f, .2f, .25f); cam.nearClipPlane = .03f; cam.farClipPlane = 50; cam.renderingPath = RenderingPath.Forward;
            var lgo = new GameObject("sun"); SceneManager.MoveGameObjectToScene(lgo, scene);
            var sun = lgo.AddComponent<Light>(); sun.type = LightType.Directional; lgo.transform.rotation = Quaternion.Euler(40, 205, 0);
            var b = go.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
            var fx = AssetDatabase.LoadAllAssetsAtPath(dir + "/Play/FX.controller").OfType<AnimationClip>().GroupBy(c => c.name).ToDictionary(g => g.Key, g => g.First());
            var hands = AssetDatabase.LoadAllAssetsAtPath(dir + "/Play/Hands.controller").OfType<AnimationClip>().GroupBy(c => c.name).ToDictionary(g => g.Key, g => g.First());
            var an = go.GetComponent<Animator>();
            var h = new HumanPoseHandler(an.avatar, go.transform);
            Action<string> hand = name =>                                        // a finger clip, straight onto the muscles
            {
                var pose = new HumanPose(); var hipPos = b["Hips"].position; var hipRot = b["Hips"].rotation; h.GetHumanPose(ref pose);
                foreach (var bd in AnimationUtility.GetCurveBindings(hands[name]))
                {
                    string m = bd.propertyName.Replace("LeftHand.", "Left ").Replace("RightHand.", "Right ").Replace(".", " ");
                    int q = Array.IndexOf(HumanTrait.MuscleName, m);
                    if (q < 0) Log("no muscle " + m); else pose.muscles[q] = AnimationUtility.GetEditorCurve(hands[name], bd).Evaluate(0);
                }
                h.SetHumanPose(ref pose);
                b["Hips"].SetPositionAndRotation(hipPos, hipRot);
            };
            if (HasTakes(man))
            {
                foreach (var n in new[] { "Kit", "Stick Right", "Stick Left" }) b[n].gameObject.SetActive(true);
                hand("SticksRight"); hand("SticksLeft");
                // a player who really sits: hips on the seat, leaning a little
                b["Hips"].position = b["Pin_Hips"].position;
                Action pins = () =>
                {
                    foreach (var side in new[] { "Left", "Right" })
                    {
                        b[side + "UpperLeg"].SetPositionAndRotation(b["Pin_" + side + "UpperLeg"].position, b["Pin_" + side + "UpperLeg"].rotation);
                        foreach (var part in new[] { "LowerLeg", "Foot", "Toes" }) b[side + part].rotation = b["Pin_" + side + part].rotation;
                    }
                };
                foreach (var side in new[] { "Left", "Right" })
                    Log(side + " foot from its pin: " + PinGap(b, side, pins).ToString("0.0") + " mm");
                b["Spine"].rotation = Quaternion.AngleAxis(12, Vector3.right) * b["Spine"].rotation;
                var pads = b["Contacts"];
                Func<string, Vector3> pad = n => { var p = man.prop.play.pads.First(x => x.name == n); return pads.TransformPoint(U(p.target)); };
                foreach (var p in man.prop.play.pads)
                {
                    float best = 9; foreach (var side in new[] { "Right", "Left" })
                    { Reach(new[] { b[side + "LowerArm"], b[side + "UpperArm"] }, Tip(b, side), pad(p.name)); best = Mathf.Min(best, (Tip(b, side).position - pad(p.name)).magnitude); }
                    Log("  reach " + p.name + ": " + (best * 100).ToString("0.0") + " cm short");
                }
                Reach(new[] { b["RightLowerArm"], b["RightUpperArm"] }, Tip(b, "Right"), pad("HiHat") + Vector3.up * .06f);
                Reach(new[] { b["LeftLowerArm"], b["LeftUpperArm"] }, Tip(b, "Left"), pad("Snare") + Vector3.up * .05f);
                var c0 = go.transform.TransformPoint(new Vector3(0, .75f, .35f));
                Save(dir, "play_front.png", Posed(go, cam, 1000, 800, c0 + new Vector3(-1.3f, .55f, 2.4f), c0, 34));
                Save(dir, "play_side.png", Posed(go, cam, 1000, 800, c0 + new Vector3(2.5f, .6f, -.5f), c0, 34));
                Save(dir, "play_eyes.png", Posed(go, cam, 1000, 800, b["LeftEye"].position + new Vector3(.03f, .03f, .08f), pad("Snare") + new Vector3(0, .1f, .15f), 85));
                var feet = new[] { b["LeftToes"].position, b["RightToes"].position }; var fm = (feet[0] + feet[1]) / 2;
                int k = 0;
                foreach (var clip in new[] { "", "Kick", "HiHatDown" })
                {
                    if (clip != "") fx[clip].SampleAnimation(go, clip == "Kick" ? 2 / 30f : 0);
                    pins();
                    Save(dir, "play_feet" + k++ + ".png", Posed(go, cam, 600, 500, fm + new Vector3(-1.0f, .35f, -.35f), fm + new Vector3(0, .12f, .1f), 34));
                }
                // the contact shapes, drawn
                var mat = new Material(Shader.Find("Unlit/Transparent")) { color = Color.white };
                var tex = new Texture2D(1, 1); tex.SetPixel(0, 0, new Color(.2f, 1, .3f, .45f)); tex.Apply(); mat.mainTexture = tex;
                foreach (var c in go.GetComponentsInChildren<ContactBase>(true))
                {
                    var o = GameObject.CreatePrimitive(c.shapeType == ContactBase.ShapeType.Sphere ? PrimitiveType.Sphere : PrimitiveType.Capsule);
                    o.transform.SetParent(c.transform, false); o.transform.localPosition = c.position;
                    o.transform.localScale = c.shapeType == ContactBase.ShapeType.Sphere ? Vector3.one * c.radius * 2 : new Vector3(c.radius * 2, c.height / 2, c.radius * 2);
                    o.GetComponent<Renderer>().sharedMaterial = mat;
                }
                Save(dir, "play_contacts.png", Posed(go, cam, 1000, 800, c0 + new Vector3(-1.3f, 1.1f, 1.9f), c0, 36));
            }
            else
            {
                string label = man.instrument.StartsWith("bass") ? "Bass" : "Guitar";
                b[label].gameObject.SetActive(true);
                var c0 = new Vector3(0, 1.15f, 0);
                Save(dir, "play_front.png", Posed(go, cam, 800, 1000, c0 + new Vector3(-.5f, .15f, 2.6f), c0, 32));
                Save(dir, "play_side.png", Posed(go, cam, 800, 1000, c0 + new Vector3(2.3f, .3f, 1.1f), c0, 32));
                string side = man.play.lefty ? "Right" : "Left"; float sg = side == "Left" ? -1 : 1;
                var names = man.play.chords.SelectMany(g => g.items).Select(c => c.take).Take(24).Concat(new[] { "PickHand" }).ToArray();
                b[label].gameObject.SetActive(false);
                var sheet = new Texture2D(5 * 260, 5 * 260, TextureFormat.RGB24, false);
                for (int i = 0; i < names.Length; i++)
                {
                    hand(names[i]);
                    string s = names[i] == "PickHand" ? (side == "Left" ? "Right" : "Left") : side; float g2 = s == "Left" ? -1 : 1;
                    var m = b[s + "MiddleProximal"].position;
                    var t = Posed(go, cam, 260, 260, m + new Vector3(-g2 * .45f, -.12f, .45f), m, 20);
                    sheet.SetPixels(260 * (i % 5), 260 * (4 - i / 5), 260, 260, t.GetPixels()); UnityEngine.Object.DestroyImmediate(t);
                }
                sheet.Apply(); Save(dir, "play_hands.png", sheet);
            }
            Log("Done.");
        }
        catch (Exception e) { Log("ERROR " + e); Debug.LogException(e); }
        finally
        {
            if (open) EditorSceneManager.ClosePreviewScene(scene);
            File.WriteAllText(Path.GetFullPath(dir + "/Preview~/play_report.txt"), DateTime.Now + "\n" + log);
        }
    }

    static Transform Tip(Dictionary<string, Transform> b, string side) { return b["Stick " + side].Find("Tip"); }

    static float PinGap(Dictionary<string, Transform> b, string side, Action pins)
    {
        pins();
        return Mathf.Max((b[side + "Foot"].position - b["Pin_" + side + "Foot"].position).magnitude, (b[side + "Toes"].position - b["Pin_" + side + "Toes"].position).magnitude) * 1000;
    }
#endif
}
#endif
