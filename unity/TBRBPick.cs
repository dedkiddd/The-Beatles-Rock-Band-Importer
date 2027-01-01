// "Guitar Pick": a switch in the Guitars menu that puts a pick in the hand he plays with (Paul's is his left) and closes his fingers on it.
// The pick is drawn here, in the size of the game's. The game's own pick bone is no help: it's beside the thumb, away from the fingers. So the hand
// is put in the game's pick shape for a moment, and the pick goes flat between the thumb and the side of the index finger, its point to the strings.
// TBRB > Add Guitar Pick does it for avatars that are already made, PC and Quest: nothing else on them changes, so their upload IDs stay
#if UNITY_EDITOR && VRC_SDK_VRCSDK3
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;

public static partial class TBRBAvatarBuilder
{
    const string PickOn = P + "GuitarPick", PickName = "Guitar Pick";

    // a triangle with round corners and slightly round sides, point to +x, flat on z, in inches: the game's is 1.41 long and 1.29 wide
    static Mesh PickMesh()
    {
        string path = Folder_(Home + "/Pick") + "/Guitar Pick.asset"; var old = AssetDatabase.LoadAssetAtPath<Mesh>(path); if (old) return old;
        var mid = new[] { new Vector2(.58f, 0), new Vector2(-.47f, .41f), new Vector2(-.47f, -.41f) }; var round = new[] { .12f, .23f, .23f }; var o = new List<Vector2>();
        for (int i = 0; i < 3; i++)
        {
            int a = (i + 2) % 3, b = (i + 1) % 3; Func<int, int, float> side = (f, t) => { var d = mid[t] - mid[f]; return Mathf.Atan2(d.y, d.x) - Mathf.PI / 2 + Mathf.Asin(Mathf.Clamp((round[f] - round[t]) / d.magnitude, -1, 1)); };
            float from = side(a, i), to = side(i, b); while (to < from) to += 2 * Mathf.PI;
            for (int k = 0; k <= 5; k++) { float w = Mathf.Lerp(from, to, k / 5f); o.Add(mid[i] + new Vector2(Mathf.Cos(w), Mathf.Sin(w)) * round[i]); }
            float n = side(i, b); var h = new Vector2(Mathf.Cos(n), Mathf.Sin(n)); o.Add((mid[i] + mid[b]) / 2 + h * ((round[i] + round[b]) / 2 + .035f));
        }
        const float In = .0254f, Half = .035f; var v = new List<Vector3>(); var nm = new List<Vector3>(); var tri = new List<int>(); int c = o.Count;
        foreach (float z in new[] { Half, -Half }) { int s = v.Count; v.Add(new Vector3(0, 0, z)); nm.Add(Vector3.forward * z); foreach (var p in o) { v.Add(new Vector3(p.x * .97f, p.y * .97f, z)); nm.Add(Vector3.forward * z); } for (int i = 0; i < c; i++) { int x = s + 1 + i, y = s + 1 + (i + 1) % c; tri.AddRange(z > 0 ? new[] { s, x, y } : new[] { s, y, x }); } }
        int e = v.Count; for (int i = 0; i < c; i++) { var d = (o[(i + 1) % c] - o[(i + c - 1) % c]).normalized; foreach (float z in new[] { Half, -Half }) { v.Add(new Vector3(o[i].x, o[i].y, z * .6f)); nm.Add(new Vector3(d.y, -d.x, 0)); } }
        for (int i = 0; i < c; i++) { int x = e + i * 2, y = e + (i + 1) % c * 2; tri.AddRange(new[] { x, x + 1, y, y, x + 1, y + 1 }); int f = 1 + i, g = 1 + (i + 1) % c, h = c + 1; tri.AddRange(new[] { f, x, g, g, x, y, f + h, g + h, x + 1, g + h, y + 1, x + 1 }); }
        var me = new Mesh { name = PickName }; me.SetVertices(v.Select(p => p * In).ToList()); me.SetNormals(nm.Select(n => n.normalized).ToList()); me.SetUVs(0, v.Select(p => new Vector2(p.x / 1.5f + .5f, p.y / 1.5f + .5f)).ToList());
        me.SetTriangles(tri, 0); me.RecalculateTangents(); me.RecalculateBounds(); AssetDatabase.CreateAsset(me, path); return me;
    }

    static string Folder_(string path) { if (!AssetDatabase.IsValidFolder(path)) AssetDatabase.CreateFolder(path.Substring(0, path.LastIndexOf('/')), path.Substring(path.LastIndexOf('/') + 1)); return path; }

    static Material PickMaterial(bool quest)
    {
        string path = Folder_(Home + "/Pick") + (quest ? "/Guitar Pick (Quest).mat" : "/Guitar Pick.mat"); var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m) return m;       // yours stays: give it any colour
        var s = Shader.Find(quest ? "VRChat/Mobile/Toon Standard" : "TBRB/Character"); if (!s) throw new Exception("The shader for the pick isn't in this project"); m = new Material(s); m.SetColor("_Color", new Color(.07f, .06f, .055f));        // the game's is nearly black
        if (quest) { m.SetFloat("_MinBrightness", .05f); m.SetFloat("_LimitBrightness", 1); } else { m.SetColor("_SpecRGB", new Color(.35f, .35f, .35f)); m.SetFloat("_SpecPower", 24); }
        AssetDatabase.CreateAsset(m, path); return m;
    }

    static AnimatorController Gestures(GameObject go)
    {
        var d = go ? go.GetComponent<VRCAvatarDescriptor>() : null; return d && d.baseAnimationLayers != null ? d.baseAnimationLayers.Where(l => l.type == VRCAvatarDescriptor.AnimLayerType.Gesture).Select(l => l.animatorController as AnimatorController).FirstOrDefault(c => c) : null;
    }

    static VRCExpressionsMenu MenuNamed(VRCExpressionsMenu m, string name, HashSet<VRCExpressionsMenu> seen = null)
    {
        seen = seen ?? new HashSet<VRCExpressionsMenu>(); if (!m || !seen.Add(m)) return null; foreach (var c in m.controls) if (c.subMenu && c.name == name) return c.subMenu;
        foreach (var c in m.controls) if (c.subMenu) { var x = MenuNamed(c.subMenu, name, seen); if (x) return x; } return null;
    }

    // a menu holds 8 things: what doesn't fit any more goes to the top of its "More"
    static void PutIn(VRCExpressionsMenu m, VRCExpressionsMenu.Control c, int at)
    {
        m.controls.Insert(Mathf.Min(at, m.controls.Count), c);
        if (m.controls.Count > 8)
        {
            var more = m.controls.LastOrDefault(x => x.name == "More" && x.subMenu);
            if (more == null)
            {
                var sub = ScriptableObject.CreateInstance<VRCExpressionsMenu>(); sub.name = "More"; AssetDatabase.AddObjectToAsset(sub, m); var last = m.controls.Skip(7).ToList(); m.controls.RemoveRange(7, last.Count); sub.controls.AddRange(last);
                m.controls.Add(new VRCExpressionsMenu.Control { name = "More", type = VRCExpressionsMenu.Control.ControlType.SubMenu, subMenu = sub }); EditorUtility.SetDirty(sub);
            }
            else { var last = m.controls.Last(x => x != more); m.controls.Remove(last); PutIn(more.subMenu, last, 0); }
        }
        EditorUtility.SetDirty(m);
    }

    // where it sits on the thumb, worked out on a copy of him with his hand in the game's pick shape
    static Matrix4x4 PickSpot(GameObject go, AnimationClip shape, bool left, out string said)
    {
        var copy = UnityEngine.Object.Instantiate(go); copy.hideFlags = HideFlags.HideAndDontSave;
        try
        {
            copy.SetActive(true); var an = copy.GetComponent<Animator>(); Func<string, Transform> bone = which => an.GetBoneTransform((HumanBodyBones)Enum.Parse(typeof(HumanBodyBones), (left ? "Left" : "Right") + which));
            Transform thumb = bone("ThumbDistal"), joint = bone("ThumbIntermediate"), tip = bone("IndexDistal"), knuckle = bone("IndexIntermediate"); if (!thumb || !joint || !tip || !knuckle) throw new Exception("his hand has no finger bones");
            float open = (thumb.position - tip.position).magnitude; shape.SampleAnimation(copy, 0); float shut = (thumb.position - tip.position).magnitude;
            var along = (thumb.position - joint.position); float inch = along.magnitude / 1.048f;              // the size of his hand: everything below is measured on the game's
            var x = new[] { thumb.right, thumb.up, thumb.forward, -thumb.right, -thumb.up, -thumb.forward }.OrderByDescending(a => Vector3.Dot(a, along)).First();                       // down the thumb
            var n_ = Vector3.ProjectOnPlane(tip.position - thumb.position, x); float gap = n_.magnitude; var n = n_ / gap;                                                              // from the thumb to the index finger beside it
            var u = Vector3.Cross(n, x).normalized; if (Vector3.Dot(u, knuckle.position - thumb.position) > 0) u = -u;                                                              // out of the hand, away from the knuckle
            float turn = 28 * Mathf.Deg2Rad; var point = u * Mathf.Cos(turn) + x * Mathf.Sin(turn); var at = thumb.position + (x * .88f + u * .38f) * inch + n * (gap * .78f);
            said = "thumb to finger " + (open * 100).ToString("0.0") + " cm open, " + (shut * 100).ToString("0.0") + " cm in the pick shape";
            if (shut > open * .8f) throw new Exception("the pick shape didn't close his hand (" + said + ")");
            return thumb.worldToLocalMatrix * Matrix4x4.TRS(at, Quaternion.LookRotation(n, Vector3.Cross(n, point)), Vector3.one * (inch / .0254f * .95f));
        }
        finally { UnityEngine.Object.DestroyImmediate(copy); }
    }

    // for one that's already made. Doing it again changes nothing but the spot
    public static string GuitarPick(GameObject go)
    {
        var d = go.GetComponent<VRCAvatarDescriptor>(); AnimatorController fx = Fx(go), hands = Gestures(go); var layer = hands ? hands.layers.FirstOrDefault(l => l.name == "TBRB Pick hand") : null; var menu = d ? MenuNamed(d.expressionsMenu, "Guitars") : null;
        if (!d || !fx || layer == null || !menu || !d.expressionParameters) return "no TBRB guitars on him, so no pick"; if (new UnityEngine.Object[] { fx, hands }.Any(a => !AssetDatabase.GetAssetPath(a).StartsWith(Home + "/"))) return "his controllers aren't the ones the Beatle Maker made";
        var states = layer.stateMachine.states.Select(s => s.state).ToArray(); var open = states.FirstOrDefault(s => s.name == "Off"); var shut = states.FirstOrDefault(s => s.name == "Pick"); var shape = shut ? shut.motion as AnimationClip : null; if (!open || !shape) return "the pick hand isn't in his controller";
        bool left = AnimationUtility.GetCurveBindings(shape).Any(b => b.propertyName.StartsWith("LeftHand.")); string said; var spot = PickSpot(go, shape, left, out said);

        // on his thumb
        var thumb = go.GetComponent<Animator>().GetBoneTransform(left ? HumanBodyBones.LeftThumbDistal : HumanBodyBones.RightThumbDistal); var o = thumb.Find(PickName); bool made = !o;
        if (made) { o = Child(thumb, PickName); Undo.RegisterCreatedObjectUndo(o.gameObject, "Guitar Pick"); o.gameObject.layer = thumb.gameObject.layer; o.gameObject.AddComponent<MeshFilter>().sharedMesh = PickMesh(); bool quest = go.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials).Any(m => m && m.shader && m.shader.name.StartsWith("VRChat/Mobile/Toon")); o.gameObject.AddComponent<MeshRenderer>().sharedMaterial = PickMaterial(quest); }
        o.localPosition = spot.GetColumn(3); o.localRotation = spot.rotation; o.localScale = spot.lossyScale; o.gameObject.SetActive(false);

        // the switch: the pick itself, and the fingers that hold it
        string path = AnimationUtility.CalculateTransformPath(o, go.transform); Param(fx, PickOn, AnimatorControllerParameterType.Bool); Param(hands, PickOn, AnimatorControllerParameterType.Bool);
        if (!fx.layers.Any(l => l.name == PickName))
        {
            var sm = Layer(fx, PickName); var s = new AnimatorState[2];
            for (int k = 0; k < 2; k++) { var c = new AnimationClip { name = k == 1 ? "Guitar pick" : "No guitar pick" }; AnimationUtility.SetEditorCurve(c, EditorCurveBinding.FloatCurve(path, typeof(GameObject), "m_IsActive"), AnimationCurve.Constant(0, 1 / 60f, k)); AssetDatabase.AddObjectToAsset(c, fx); s[k] = State(sm, k == 1 ? "Pick" : "No pick", c); }
            sm.defaultState = s[0]; Go(s[0], s[1], 0).If(PickOn, true); Go(s[1], s[0], 0).If(PickOn, false); EditorUtility.SetDirty(fx);
        }
        if (!open.transitions.Any(t => t.conditions.Any(c => c.parameter == PickOn)))
        {
            Go(open, shut, .08f).If(PickOn, true); foreach (var t in shut.transitions.Where(t => t.destinationState == open)) { t.If(PickOn, false); EditorUtility.SetDirty(t); } EditorUtility.SetDirty(open); EditorUtility.SetDirty(shut); EditorUtility.SetDirty(hands);
        }
        var ps = d.expressionParameters; if (!ps.parameters.Any(p => p.name == PickOn)) { ps.parameters = ps.parameters.Concat(new[] { new VRCExpressionParameters.Parameter { name = PickOn, valueType = VRCExpressionParameters.ValueType.Bool, defaultValue = 0, saved = true, networkSynced = true } }).ToArray(); EditorUtility.SetDirty(ps); }
        if (!menu.controls.Any(c => c.parameter != null && c.parameter.name == PickOn))
        {
            int at = menu.controls.FindIndex(c => c.parameter != null && c.parameter.name == P + "PickHand");
            PutIn(menu, new VRCExpressionsMenu.Control { name = PickName, type = VRCExpressionsMenu.Control.ControlType.Toggle, value = 1, parameter = new VRCExpressionsMenu.Control.Parameter { name = PickOn } }, at + 1);
        }
        // in his prefab too, so another copy of him has it
        string pf = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(go); if (made && pf.StartsWith(Home + "/") && PrefabUtility.IsAddedGameObjectOverride(o.gameObject)) PrefabUtility.ApplyAddedGameObject(o.gameObject, pf, InteractionMode.AutomatedAction);
        else if (pf.StartsWith(Home + "/") && !PrefabUtility.IsAddedGameObjectOverride(o.gameObject)) PrefabUtility.ApplyObjectOverride(o, pf, InteractionMode.AutomatedAction);
        if (go.scene.IsValid()) UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(go.scene);
        AssetDatabase.SaveAssets(); return "Guitar Pick is in his Guitars menu, for his " + (left ? "left" : "right") + " hand (" + said + ")";
    }

    [MenuItem("TBRB/Add Guitar Pick")]
    static void AddGuitarPick()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; var all = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects().Where(g => Suits(Fx(g)).Any()).ToArray(); if (all.Length == 0) { Debug.LogWarning("[TBRB] There's no Beatle in this scene"); return; }
        foreach (var g in all) try { Debug.Log("[TBRB] " + g.name + ": " + GuitarPick(g)); } catch (Exception e) { Debug.LogException(e); }
    }
}
#endif
