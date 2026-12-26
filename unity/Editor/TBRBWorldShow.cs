// The part of a venue that needs VRChat's UdonSharp: the four buttons.
// Goes in an Editor folder. TBRBWorldBuilder calls it.
#if UDONSHARP
using System.Collections.Generic;
using System.Linq;
using UdonSharp;
using UdonSharpEditor;
using UnityEditor;
using UnityEngine;

[InitializeOnLoad]
public static class TBRBWorldShow
{
    static TBRBWorldShow()
    {
        TBRBWorldBuilder.After = Add;
        // the switches' numbers outlive Play mode, and would leave the lights off in the editor
        EditorApplication.playModeStateChanged += s => { if (s == PlayModeStateChange.EnteredEditMode) Reset(); };
    }
    public static void Reset() { foreach (var n in new[] { "_UdonTBRBDark", "_UdonTBRBMood", "_UdonTBRBFlat", "_UdonTBRBPlain" }) Shader.SetGlobalFloat(n, 0); }

    /// UdonSharp needs a program asset beside each script. True when both were already there and compiled
    public static bool Programs()
    {
        bool ready = true;
        foreach (var n in new[] { "TBRBShow", "TBRBButton" })
        {
            string cs = TBRBWorldBuilder.Home + "/" + n + ".cs", at = TBRBWorldBuilder.Home + "/" + n + ".asset"; if (AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(at)) continue;
            var a = ScriptableObject.CreateInstance<UdonSharpProgramAsset>(); a.sourceCsScript = AssetDatabase.LoadAssetAtPath<MonoScript>(cs); AssetDatabase.CreateAsset(a, at); ready = false;
        }
        if (!ready) { AssetDatabase.SaveAssets(); UdonSharpProgramAsset.CompileAllCsPrograms(true); }
        return ready;
    }

    static void Add(TBRBWorldBuilder.Built b)
    {
        // players take their view distance from this camera. VRChat's thumbnail tool leaves it drawing into the thumbnail
        if (b.main.targetTexture && b.main.targetTexture.name == "ThumbnailCapture") b.main.targetTexture = null;
        if (b.world != null)
        {
            var d = b.world.GetComponentsInChildren<Component>(true).FirstOrDefault(c => c && c.GetType().Name == "VRCSceneDescriptor"); var so = d ? new SerializedObject(d) : null; var r = so == null ? null : so.FindProperty("ReferenceCamera");
            if (r != null) { r.objectReferenceValue = b.main.gameObject; for (var n = so.FindProperty("NetworkIDs"); n != null; n = null) for (int i = n.arraySize - 1; i >= 0; i--) { var o = n.GetArrayElementAtIndex(i).FindPropertyRelative("gameObject"); if (o != null && !o.objectReferenceValue) n.DeleteArrayElementAtIndex(i); }
                so.ApplyModifiedPropertiesWithoutUndo(); } else TBRBWorldBuilder.Log("PROBLEM: no ReferenceCamera on the VRCWorld, so players get VRChat's own camera settings");
        }

        // ---- the switches
        Programs();
        var desk = new GameObject("Switches").transform; desk.SetParent(b.root, false); desk.localPosition = b.switches.HasValue ? b.switches.Value.position : TBRBWorldBuilder.For(b.man.venue).switches; desk.localRotation = b.switches.HasValue ? b.switches.Value.rotation : Quaternion.Euler(0, -90, 0); desk.localScale = Vector3.one * 1.5f;
        var show = desk.gameObject.AddUdonSharpComponent<TBRBShow>(); show.looks = b.looks; bool baked = b.man.filmed; show.inMaterials = baked; show.look = baked ? 0 : b.looks.Length; show.lookNames = new[] { "colour film", "black and white TV" }; show.film = b.film; show.filmPicture = b.film ? b.film.targetTexture : null;
        var pic = TBRBWorldBuilder.Asset(TBRBWorldBuilder.Home + "/Buttons.mat", "TBRB/Set"); pic.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(TBRBWorldBuilder.Home + "/TBRBButtons.png")); pic.SetFloat("_Lit", 0); pic.DisableKeyword("_LIT"); pic.SetFloat("_Cull", 0);
        var press = new[] { "NextLights", "NextMood", "NextLook", "NextClose" }; var made = new TBRBButton[4];
        bool dark = b.man.materials.Any(m => m.lights.Any(l => !l.dark.SequenceEqual(l.color)));      // Shea has only the one lighting
        for (int i = 0; i < 4; i++)
        {
            if (i == 0 && !dark) continue;
            float x = dark ? (i % 2 - .5f) * .44f : (i - 2) * .44f, y = dark ? (.5f - i / 2) * .24f : 0; var v = new List<Vector3> { new Vector3(-.2f, -.1f, 0), new Vector3(.2f, -.1f, 0), new Vector3(-.2f, .1f, 0), new Vector3(.2f, .1f, 0) }; float top = 1 - i * .25f;
            var uv = new List<Vector2> { new Vector2(0, top - .25f), new Vector2(1, top - .25f), new Vector2(0, top), new Vector2(1, top) };
            var g = TBRBWorldBuilder.Put(b.dir, desk, "Button " + press[i].Substring(4), v, uv, new List<int> { 0, 2, 1, 1, 2, 3 }, null, Enumerable.Repeat(new Color32(255, 255, 255, 255), 4).ToArray(), pic); g.transform.localPosition = new Vector3(x, y, 0);
            var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true;
            made[i] = g.AddUdonSharpComponent<TBRBButton>(); made[i].show = show; made[i].press = press[i]; UdonSharpEditorUtility.CopyProxyToUdon(made[i]);
        }
        show.lightsButton = made[0]; show.moodButton = made[1]; show.lookButton = made[2]; show.closeButton = made[3]; UdonSharpEditorUtility.CopyProxyToUdon(show);
        TBRBWorldBuilder.Log((dark ? 4 : 3) + " switches, " + b.looks.Length + " film looks" + (UdonSharpProgramAsset.AnyUdonSharpScriptHasError() ? "; PROBLEM: UdonSharp has a compile error" : ""));
    }
}
#endif
