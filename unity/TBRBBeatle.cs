// Sits on the big prefab with everything. The Beatle Maker makes finished ones with only what you ticked. With a copy of the big
// one in the scene you can also untick things here and press the button: they're deleted from that copy and its menus are rebuilt.
// Upload it without pressing the button and they're left out all the same.
using System.Collections.Generic;
using UnityEngine;

[DisallowMultipleComponent]
[AddComponentMenu("")]
public class TBRBBeatle : MonoBehaviour
#if VRC_SDK_VRCSDK3
    , VRC.SDKBase.IEditorOnly
#endif
{
    public string member = "";
    public List<string> off = new List<string>();        // unticked
    public List<string> keep = new List<string>();       // hair, hats and so on of outfits that are off, wanted anyway
}

#if UNITY_EDITOR && VRC_SDK_VRCSDK3
[UnityEditor.CustomEditor(typeof(TBRBBeatle))]
public class TBRBBeatleEditor : UnityEditor.Editor
{
    readonly HashSet<string> open = new HashSet<string> { "Outfits", "Guitars", "Drums" };

    public override void OnInspectorGUI()
    {
        var b = (TBRBBeatle)target; var all = TBRBAvatarBuilder.Choices(b);
        if (all == null) { UnityEditor.EditorGUILayout.HelpBox("His export is gone. Make him again in TBRB > Beatle Maker.", UnityEditor.MessageType.Warning); return; }
        if (UnityEditor.PrefabUtility.IsPartOfPrefabAsset(b)) UnityEditor.EditorGUILayout.HelpBox("This is the prefab: what you untick here is off for every copy of him. Drop him in a scene to pick for that one only.", UnityEditor.MessageType.Info);
        else UnityEditor.EditorGUILayout.HelpBox("This is the big one with everything. Untick what you don't want and press the button at the bottom, or make a finished one in TBRB > Beatle Maker. The big prefab itself always keeps everything.", UnityEditor.MessageType.None);
        foreach (var g in all)
        {
            int on = 0; foreach (var c in g.items) if (c.on) on++;
            UnityEditor.EditorGUILayout.BeginHorizontal();
            bool was = open.Contains(g.name), now = UnityEditor.EditorGUILayout.Foldout(was, g.name + "  (" + on + " of " + g.items.Count + ")", true);
            if (was != now) { if (now) open.Add(g.name); else open.Remove(g.name); }
            if (GUILayout.Button("All", UnityEditor.EditorStyles.miniButtonLeft, GUILayout.Width(40))) Set(b, g, true);
            if (GUILayout.Button("None", UnityEditor.EditorStyles.miniButtonRight, GUILayout.Width(44))) Set(b, g, false);
            UnityEditor.EditorGUILayout.EndHorizontal();
            if (!now) continue;
            UnityEditor.EditorGUI.indentLevel++;
            foreach (var c in g.items)
            {
                bool t = UnityEditor.EditorGUILayout.ToggleLeft(new GUIContent(c.label, c.why), c.on);
                if (t != c.on) { Change(b); TBRBAvatarBuilder.Tick(b, c, t); Done(b); }
            }
            UnityEditor.EditorGUI.indentLevel--;
        }
        UnityEditor.EditorGUILayout.Space();
        UnityEditor.EditorGUILayout.LabelField("Hair, moustaches, hats and so on go with their outfits. Tick one to keep it anyway.", UnityEditor.EditorStyles.wordWrappedMiniLabel);
        if (!UnityEditor.PrefabUtility.IsPartOfPrefabAsset(b) && !UnityEditor.EditorApplication.isPlayingOrWillChangePlaymode)
            using (new UnityEditor.EditorGUI.DisabledScope(b.off.Count == 0))
                if (GUILayout.Button("Delete what's unticked from this one", GUILayout.Height(30))) { TBRBAvatarBuilder.Finish(b); GUIUtility.ExitGUI(); }
    }

    void Set(TBRBBeatle b, TBRBAvatarBuilder.Group g, bool on)
    {
        Change(b);
        foreach (var c in g.items) TBRBAvatarBuilder.Tick(b, c, on);
        Done(b);
    }
    void Change(TBRBBeatle b) { UnityEditor.Undo.RegisterFullObjectHierarchyUndo(b.gameObject, "Pick what's on " + b.name); }
    void Done(TBRBBeatle b)
    {
        TBRBAvatarBuilder.Dress(b);
        UnityEditor.PrefabUtility.RecordPrefabInstancePropertyModifications(b); UnityEditor.EditorUtility.SetDirty(b);
        GUIUtility.ExitGUI();
    }
}
#endif
