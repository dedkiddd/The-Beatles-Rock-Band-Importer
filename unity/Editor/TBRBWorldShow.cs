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
        foreach (var n in new[] { "TBRBShow", "TBRBButton", "TBRBWay" })
        {
            string cs = TBRBWorldBuilder.Home + "/" + n + ".cs", at = TBRBWorldBuilder.Home + "/" + n + ".asset"; if (AssetDatabase.LoadAssetAtPath<UdonSharpProgramAsset>(at)) continue;
            var a = ScriptableObject.CreateInstance<UdonSharpProgramAsset>(); a.sourceCsScript = AssetDatabase.LoadAssetAtPath<MonoScript>(cs); AssetDatabase.CreateAsset(a, at); ready = false;
        }
        if (!ready) { AssetDatabase.SaveAssets(); UdonSharpProgramAsset.CompileAllCsPrograms(true); }
        return ready;
    }

    public static TBRBWay Way(Transform home, string name, Vector3 at, Vector3 size, Transform to, string text, bool touch)
    {
        var g = new GameObject(name); g.transform.SetParent(home, false); g.transform.localPosition = at; var c = g.AddComponent<BoxCollider>(); c.size = size; c.isTrigger = true;
        var w = g.AddUdonSharpComponent<TBRBWay>(); w.to = to; w.onTouch = touch; try { UdonSharpEditorUtility.CopyProxyToUdon(w); } catch (System.InvalidOperationException) { TBRBWorldBuilder.Log("PROBLEM: " + name + " isn't ready yet. Build once more"); return w; } var u = UdonSharpEditorUtility.GetBackingUdonBehaviour(w); u.InteractionText = text; EditorUtility.SetDirty(u); return w;
    }
    // Rooftop: the street is for landing on, the yards behind and across send you back up. What the two doors lead to is up to the scene they're in: 'Inside', if there is one
    static void Ways(TBRBWorldBuilder.Built b)
    {
        var home = new GameObject("Ways").transform; home.SetParent(b.root, false); var up = new GameObject("Back on the roof").transform; up.SetParent(home, false); up.localPosition = new Vector3(3.4f, .1f, -1.2f);
        Way(home, "Yards behind", new Vector3(0, TBRBWorldBuilder.Road + 1, -84), new Vector3(340, 2.4f, 173), up, "", true); Way(home, "Yards across", new Vector3(0, TBRBWorldBuilder.Road + 1, 95), new Vector3(340, 2.4f, 150), up, "", true);
        Way(home, "Net", new Vector3(0, TBRBWorldBuilder.Road - 2.4f, 0), new Vector3(420, 1.6f, 420), up, "", true);
        var inside = b.root.gameObject.scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Inside"); if (!inside) return;
        Way(home, "Front door", new Vector3(3.45f, TBRBWorldBuilder.Road + 2.6f, 5.05f), new Vector3(1.5f, 3, 1), inside.transform, "Into Apple", true);
        Way(home, "Hut door", new Vector3(5.1f, 1, -4.45f), new Vector3(.5f, 2.2f, .9f), inside.transform, "Down to Apple", true);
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
        if (!Programs()) TBRBWorldBuilder.Log("first time here: Unity is still compiling the switches. If some are missing, build once more");
        var desk = new GameObject("Switches").transform; desk.SetParent(b.root, false); desk.localPosition = b.switches.HasValue ? b.switches.Value.position : TBRBWorldBuilder.For(b.man.venue).switches; desk.localRotation = b.switches.HasValue ? b.switches.Value.rotation : Quaternion.Euler(0, b.man.venue == "rooftop" ? 90 : -90, 0); desk.localScale = Vector3.one * (b.man.venue == "rooftop" ? .62f : 1.5f);        // beside the hut's door, small, where the band sees them
        var show = desk.gameObject.AddUdonSharpComponent<TBRBShow>(); show.looks = b.looks; if (b.man.crowds != null && b.man.crowds.Length > 0) show.mood = Mathf.RoundToInt(b.man.crowds[0].mood); if (b.man.venue == "rooftop") show.claps = 15; bool baked = b.man.filmed; show.inMaterials = baked; show.look = baked ? 0 : b.looks.Length; show.lookNames = new[] { "colour film", "black and white TV" }; show.film = b.film; show.filmPicture = b.film ? b.film.targetTexture : null;
        var pic = TBRBWorldBuilder.Asset(TBRBWorldBuilder.Home + "/Buttons.mat", "TBRB/Set"); pic.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(TBRBWorldBuilder.Home + "/TBRBButtons.png")); pic.SetFloat("_Lit", 0); pic.DisableKeyword("_LIT"); pic.SetFloat("_Cull", 0);
        var press = new[] { "NextLights", "NextMood", "NextLook", "NextClose" }; var made = new TBRBButton[4];
        bool dark = b.man.materials.Any(m => m.lights.Any(l => !l.dark.SequenceEqual(l.color)));      // Shea has only the one lighting
        for (int i = 0; i < 4; i++)
        {
            if (i == 0 && !dark || i != 2 && (b.man.crowds == null || b.man.crowds.Length == 0)) continue;             // no crowd, no crowd buttons
            float x = dark ? (i % 2 - .5f) * .44f : (i - 2) * .44f, y = dark ? (.5f - i / 2) * .24f : 0; var v = new List<Vector3> { new Vector3(-.2f, -.1f, 0), new Vector3(.2f, -.1f, 0), new Vector3(-.2f, .1f, 0), new Vector3(.2f, .1f, 0) }; float top = 1 - i * .25f;
            var uv = new List<Vector2> { new Vector2(0, top - .25f), new Vector2(1, top - .25f), new Vector2(0, top), new Vector2(1, top) };
            var g = TBRBWorldBuilder.Put(b.dir, desk, "Button " + press[i].Substring(4), v, uv, new List<int> { 0, 2, 1, 1, 2, 3 }, null, Enumerable.Repeat(new Color32(255, 255, 255, 255), 4).ToArray(), pic); g.transform.localPosition = new Vector3(x, y, 0);
            var box = g.AddComponent<BoxCollider>(); box.size = new Vector3(.4f, .2f, .05f); box.isTrigger = true;
            made[i] = g.AddUdonSharpComponent<TBRBButton>(); made[i].show = show; made[i].press = press[i]; UdonSharpEditorUtility.CopyProxyToUdon(made[i]);
        }
        show.lightsButton = made[0]; show.moodButton = made[1]; show.lookButton = made[2]; show.closeButton = made[3]; UdonSharpEditorUtility.CopyProxyToUdon(show);
        if (b.man.venue == "rooftop") Ways(b);
        TBRBWorldBuilder.Log(made.Count(m => m) + " switches, " + b.looks.Length + " film looks" + (UdonSharpProgramAsset.AnyUdonSharpScriptHasError() ? "; PROBLEM: UdonSharp has a compile error" : ""));
    }
}
#endif
