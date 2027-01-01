// VRCFury copies every animation when he's uploaded, and its copies store each key in full. Unity can also keep them as small as an
// imported one, and that's most of what a Quest Ringo weighs. So right after VRCFury, this switches the small way on.
#if UNITY_EDITOR && VRC_SDK_VRCSDK3
using System.Collections.Generic; using System.Linq; using UnityEditor; using UnityEngine; using VRC.SDK3.Avatars.Components;

public class TBRBSmallMoves : VRC.SDKBase.Editor.BuildPipeline.IVRCSDKPreprocessAvatarCallback
{
    public int callbackOrder { get { return 9000; } }       // after everything that still changes animations
    public bool OnPreprocessAvatar(GameObject go) { try { if (Ours(go)) Run(go); } catch (System.Exception e) { Debug.LogWarning("[TBRB] the animations stay as big as they were: " + e.Message); } return true; }

    // only the Beatles. Anybody else's avatar in the project is left alone
    static bool Ours(GameObject go) { return go.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials).Any(m => m && AssetDatabase.GetAssetPath(m).Contains("TBRB Avatars/")); }

    public static int Run(GameObject go)
    {
        var d = go.GetComponent<VRCAvatarDescriptor>(); if (!d) return 0;
        var all = d.baseAnimationLayers.Concat(d.specialAnimationLayers).Select(x => x.animatorController).Concat(go.GetComponentsInChildren<Animator>(true).Select(a => a.runtimeAnimatorController)).Where(c => c);
        return Run(all.SelectMany(c => c.animationClips));
    }
    public static int Run(IEnumerable<AnimationClip> clips)
    {
        int n = 0;
        foreach (var c in clips.Where(c => c).Distinct())
        {
            string p = AssetDatabase.GetAssetPath(c); if (!p.Contains("com.vrcfury.temp") && !p.Contains("TBRB Avatars/") || p.EndsWith(".fbx")) continue;       // never a file of somebody else's
            var so = new SerializedObject(c); var q = so.FindProperty("m_UseHighQualityCurve"); if (q == null || !q.boolValue) continue;
            // the small way keeps one pose per frame of the clip: 30 a second left his stick tips up to 3 cm off in the middle of a fast swing
            if (c.isHumanMotion) so.FindProperty("m_SampleRate").floatValue = Mathf.Max(60, c.frameRate);
            q.boolValue = false; so.ApplyModifiedPropertiesWithoutUndo(); EditorUtility.SetDirty(c); n++;
        }
        if (n > 0) { AssetDatabase.SaveAssets(); Debug.Log("[TBRB] " + n + " animations made small for the upload"); }
        return n;
    }
}
#endif
