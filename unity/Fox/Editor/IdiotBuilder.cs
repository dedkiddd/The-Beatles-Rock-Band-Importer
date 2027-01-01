// What the American Idiot stage has that the Fox Theater hasn't: the sign of lights, video screens, flames, sparks, fireworks, and its own field to walk in
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
#if UDONSHARP
using UdonSharp;
using UdonSharpEditor;
#endif

public static partial class FoxBuilder
{
    /// nobody where the runway and the ramps are, a path from the sound tower to the runway, and some room round the buttons
    static bool Stands(Vector4 p) { float x = Mathf.Abs(p.x); return !(x < 1.9f && p.z < 17.6f) && !(x < 8 && p.z < 12) && !(x < 1.1f) && !(x < 5 && p.z > 35.5f); }

    // ---------------------------------------------------------------- the sign and the screens wear their own shader
    static Material SignMaterial(string name, bool screen)
    {
        var m = Asset(name, "Fox/Sign"); string at = Made + "/sign.asset"; var t = AssetDatabase.LoadAssetAtPath<Texture2D>(at);
        if (!t || name == "Sign") { var raw = File.ReadAllBytes(Full(Game + "/sign.bytes")); t = new Texture2D(1001, 8, TextureFormat.RGBAFloat, false, true) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp, name = "sign" }; t.LoadRawTextureData(raw); t.Apply(false, false); if (AssetDatabase.LoadAssetAtPath<Texture2D>(at)) { EditorUtility.CopySerialized(t, AssetDatabase.LoadAssetAtPath<Texture2D>(at)); t = AssetDatabase.LoadAssetAtPath<Texture2D>(at); } else AssetDatabase.CreateAsset(t, at); }
        foreach (var f in new[] { "sign_waves.png", "sign_rainbow.png" }) { var ti = (TextureImporter)AssetImporter.GetAtPath(Game + "/Textures/" + f); if (ti.filterMode != FilterMode.Point || ti.mipmapEnabled || ti.textureCompression != TextureImporterCompression.Uncompressed) { ti.filterMode = FilterMode.Point; ti.mipmapEnabled = false; ti.streamingMipmaps = false; ti.textureCompression = TextureImporterCompression.Uncompressed; var an = ti.GetPlatformTextureSettings("Android"); an.overridden = true; an.format = TextureImporterFormat.RGBA32; ti.SetPlatformTextureSettings(an); ti.SaveAndReimport(); } }
        m.SetTexture("_Sign", t); m.SetTexture("_Waves", Tex("sign_waves.png")); m.SetTexture("_Rainbow", Tex("sign_rainbow.png")); var w = man.sign.waves; for (int i = 0; i < 4; i++) m.SetVector("_W" + i, new Vector4(w[i].x, w[i].y, w[i].turn, w[i].alpha)); m.SetVector("_Which", new Vector4(w[0].wave, w[1].wave, w[2].wave, w[3].wave)); On(m, "_Screen", "_SCREEN", screen); m.SetFloat("_Strength", screen ? 1 : 1.5f); EditorUtility.SetDirty(m); return m;
    }
    static Transform signHome; static Material screenMat;
    /// true: this piece isn't part of the still set
    static bool Show(string name, Renderer r)
    {
        if (name.StartsWith("Rainbow") || name.StartsWith("Greendaysign"))
        {
            if (!signHome) { signHome = new GameObject("Sign").transform; signHome.SetParent(r.transform.parent.parent, false); }
            r.transform.SetParent(signHome, true); if (name.StartsWith("Rainbow")) r.sharedMaterial = SignMaterial("Sign", false); return true;
        }
        if (name == "Videoscreen_Stage") { screenMat = SignMaterial("Screens", true); r.sharedMaterial = screenMat; return true; }
        if (name == "JumboTron_Screen" || name.StartsWith("Videoscreen_Stage_Tile")) { r.gameObject.SetActive(false); return true; }      // dark glass and a grid: the screens' shader has both
        return false;
    }

    // ---------------------------------------------------------------- what you walk on and bump into
    static void Field(Transform root)
    {
        var home = new GameObject("Walls and ramps (invisible)").transform; home.SetParent(root, false);
        Action<string, Vector3, Vector3> box = (n, at, size) => { var g = new GameObject(n); g.transform.SetParent(home, false); g.transform.localPosition = at; g.AddComponent<BoxCollider>().size = size; };
        var m = Asset("Ramp", "Fox/Set"); On(m, "_Lit", "_LIT", true); m.SetTexture("_MainTex", Tex("Stagetop_Base_Diff.png")); m.SetVector("_L0", new Vector4(Array.IndexOf(looks.lamps, "StageMainL"), Array.IndexOf(looks.lamps, "StageMainR"), -1, -1)); m.SetFloat("_L1", -1); m.SetVector("_Ambient", new Vector4(.1f, .09f, .1f, 0)); m.SetVector("_Floor", new Vector4(.3f, .26f, .24f, 0)); EditorUtility.SetDirty(m);
        Action<string, Vector3, Quaternion, Vector3> seen = (n, at, turn, size) => { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = n; g.transform.SetParent(home, false); g.transform.localPosition = at; g.transform.localRotation = turn; g.transform.localScale = size; Plain(g.GetComponent<MeshRenderer>()).sharedMaterial = m; };
        foreach (int s in new[] { -1, 1 })
        {
            Vector3 a = new Vector3(s * 2.1f, 1.53f, 10.75f), b = new Vector3(s * 6.3f, 3, 10.75f); var turn = Quaternion.LookRotation(b - a, Vector3.up); seen("Ramp to the stage", (a + b) / 2 - turn * Vector3.up * .1f, turn, new Vector3(1.5f, .2f, (b - a).magnitude)); seen("Ramp landing", new Vector3(s * 6.8f, 2.9f, 10.6f), Quaternion.identity, new Vector3(1.05f, .2f, 1.8f));
            box("End of the field", new Vector3(s * 62, 15, 32), new Vector3(1, 50, 110)); box("Beside the stage", new Vector3(s * 19.9f, 9, -2), new Vector3(.6f, 16, 11));
        }
        box("Behind the stage", new Vector3(0, 10, -4.6f), new Vector3(42, 24, .6f)); box("Front of the field", new Vector3(0, 15, -22), new Vector3(126, 50, 1)); box("Back of the field", new Vector3(0, 15, 86), new Vector3(126, 50, 1)); box("Under it all", new Vector3(0, .9f, 32), new Vector3(126, 1, 110));
        { Vector3 a = new Vector3(0, 2.98f, 5.9f), b = new Vector3(0, 3.82f, 4.35f); var g = new GameObject("Up to the drums"); g.transform.SetParent(home, false); var turn = Quaternion.LookRotation(b - a, Vector3.up); g.transform.localRotation = turn; g.transform.localPosition = (a + b) / 2 - turn * Vector3.up * .1f; g.AddComponent<BoxCollider>().size = new Vector3(3, .2f, (b - a).magnitude); }
        box("Tower railing", new Vector3(0, 7.6f, 43.1f), new Vector3(6, 1.1f, .1f));
    }

#if UDONSHARP
    // ---------------------------------------------------------------- flames, sparks, fireworks
    static ParticleSystem Puffs(Transform parent, string name, Vector3 at, Material mat, float lasts, float life0, float life1, float speed0, float speed1, float size0, float size1, int rate, float wide, float gravity, Color a, Color b, float grow, float delay, int most)
    {
        var p = new GameObject(name).AddComponent<ParticleSystem>(); p.transform.SetParent(parent, false); p.transform.localPosition = at; p.transform.localRotation = Quaternion.Euler(-90, 0, 0); p.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
        var m = p.main; m.duration = lasts; m.loop = false; m.playOnAwake = false; m.startDelay = delay; m.startLifetime = new ParticleSystem.MinMaxCurve(life0, life1); m.startSpeed = new ParticleSystem.MinMaxCurve(speed0, speed1); m.startSize = new ParticleSystem.MinMaxCurve(size0, size1); m.startRotation = new ParticleSystem.MinMaxCurve(0, 6.28f); m.gravityModifier = gravity; m.maxParticles = most; m.simulationSpace = ParticleSystemSimulationSpace.World; m.scalingMode = ParticleSystemScalingMode.Hierarchy;
        var e = p.emission; e.rateOverTime = rate; var s = p.shape; s.enabled = true; s.shapeType = ParticleSystemShapeType.Cone; s.angle = wide; s.radius = .04f;
        var c = p.colorOverLifetime; c.enabled = true; var g = new Gradient(); g.SetKeys(new[] { new GradientColorKey(a, 0), new GradientColorKey(b, .6f), new GradientColorKey(b * .5f, 1) }, new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, .08f), new GradientAlphaKey(.7f, .6f), new GradientAlphaKey(0, 1) }); c.color = g;
        var z = p.sizeOverLifetime; z.enabled = true; z.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.Linear(0, grow < 1 ? 1 : 1 / grow, 1, grow < 1 ? grow : 1)); var r = p.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = mat; Plain(r); r.maxParticleSize = 5; return p;
    }
    static ParticleSystem Group(Transform parent, string name) { var p = new GameObject(name).AddComponent<ParticleSystem>(); p.transform.SetParent(parent, false); p.Stop(); var m = p.main; m.duration = .1f; m.loop = false; m.playOnAwake = false; m.maxParticles = 1; var e = p.emission; e.enabled = false; p.GetComponent<ParticleSystemRenderer>().enabled = false; return p; }
    static Material Puff(string name, string tex, float strength) { var m = Asset(name, "Fox/Puff"); m.SetTexture("_MainTex", Tex(tex)); m.SetFloat("_Strength", strength); EditorUtility.SetDirty(m); return m; }

    static void Idiot(Transform root, FoxShow show, Func<string, int, float, float, float, float, MeshRenderer> quad, Func<string, string, int, float, float, string, Transform, MeshRenderer> button, Action<UdonSharpBehaviour> aim, Transform[] go, float[] xs)
    {
        var x = new GameObject("Sign, screens and fire").AddUdonSharpComponent<FoxExtra>(); x.transform.SetParent(root, false); x.show = show; x.sign = signHome; x.drop = man.sign.drop; signHome.localPosition = Vector3.down * x.drop;          // the game keeps it up under the roof
        // which of the sign's patterns goes with a light look: one in its colour. The pulsing and jumping ones only come along with the strobes
        var ps = man.sign.patterns; x.anim = ps.Select(p => (float)p.anim).ToArray(); x.start = ps.Select(p => p.start).ToArray(); x.end = ps.Select(p => p.end).ToArray(); string[][] words = { new[] { "Rainbow", "patriot", "rainbow" }, new[] { "Violet", "purple", "violet", "pink" }, new[] { "Yellow", "orange", "yellow" }, new[] { "Red", "red", "warm" }, new[] { "Green", "green" }, new[] { "Blue", "blue", "cool" }, new[] { "White", "white", "strobe", "flash" } };
        Func<int, bool, int> pick = (i, flash) => { string n = looks.looks[i].name.ToLower(); var w = words.FirstOrDefault(k => k.Skip(1).Any(n.Contains)) ?? words[0]; var ok = Enumerable.Range(0, ps.Length).Where(k => ps[k].name.EndsWith("_" + w[0]) && (flash || ps[k].anim == 0 || ps[k].anim == 3)).ToArray(); return ok[i % ok.Length]; };
        x.signCalm = Enumerable.Range(0, looks.looks.Length).Select(i => pick(i, false)).ToArray(); x.signAll = Enumerable.Range(0, looks.looks.Length).Select(i => pick(i, true)).ToArray();

        // ---- fire
        var fire = new GameObject("Flames, sparks and fireworks").transform; fire.SetParent(root, false); Material flame = Puff("Flame", "fx_flame.png", 1.3f), glow = Puff("Glow", "fx_glow.png", 1.6f); Color hot = new Color(1, .93f, .7f), red = new Color(1, .45f, .12f);
        float[] front = { -19, -17.2f, -13.4f, -11.8f, -9.4f, -7.05f, 7.2f, 9.5f, 11.8f, 13.6f, 17.5f, 19 }; Func<float, float> high = q => Mathf.Abs(q) < 8 ? 3.35f : Mathf.Abs(q) < 10 ? 3.95f : 4.45f; x.flames = Group(fire, "Flames, all at once"); x.chase = Group(fire, "Flames, one after another");
        foreach (float q in front)
        {
            Puffs(x.flames.transform, "Flame", new Vector3(q, high(q), 9.54f), flame, .7f, .45f, .8f, 6, 9, 1.1f, 1.9f, 42, 5, -.1f, hot, red, 2.2f, 0, 40);
            Puffs(x.chase.transform, "Flame", new Vector3(q, high(q), 9.54f), flame, .45f, .45f, .8f, 6, 9, 1.1f, 1.9f, 42, 5, -.1f, hot, red, 2.2f, (19 - Mathf.Abs(q)) * .14f, 30);
        }
        x.sparks = Group(fire, "Sparks"); foreach (var q in new[] { new Vector3(-3, 4.9f, 2.75f), new Vector3(-4.3f, 4.9f, 2.75f), new Vector3(-5.6f, 4.9f, 2.75f), new Vector3(2.95f, 5.25f, 4.12f), new Vector3(4.3f, 5.25f, 4.12f), new Vector3(5.6f, 5.25f, 4.12f), new Vector3(-2, 3.4f, 5.25f), new Vector3(2, 3.4f, 5.25f) })
        {
            var p = Puffs(x.sparks.transform, "Spark fountain", q, glow, 3, .5f, 1.1f, 5, 8.5f, .05f, .11f, 130, 9, .9f, new Color(1, .97f, .85f), new Color(1, .75f, .35f), .3f, 0, 150); var r = p.GetComponent<ParticleSystemRenderer>(); r.renderMode = ParticleSystemRenderMode.Stretch; r.velocityScale = .05f; r.lengthScale = 1;
        }
        // rockets from behind the stage, that burst over its roof
        x.fireworks = Group(fire, "Fireworks"); var tones = new[] { new Color(1, .25f, .2f), new Color(1, .95f, .85f), new Color(.35f, 1, .4f), new Color(.4f, .6f, 1), new Color(1, .25f, .2f), new Color(1, .8f, .3f), new Color(.35f, 1, .4f) };
        for (int i = 0; i < tones.Length; i++)
        {
            float q = (i - 3) * 11; var up = Puffs(x.fireworks.transform, "Rocket", new Vector3(q, 3, -34 - 5 * (i % 2)), glow, 6, 1.25f, 1.6f, 30, 34, .35f, .45f, 0, 5, .5f, tones[1], tones[5], 1, i * .35f, 6); var e = up.emission; e.rateOverTime = 0; e.SetBursts(new[] { new ParticleSystem.Burst(0, 1), new ParticleSystem.Burst(2.4f, 1), new ParticleSystem.Burst(4.6f, 1) });
            var burst = Puffs(up.transform, "Burst", Vector3.zero, glow, .2f, 1.2f, 2.1f, 9, 15, .35f, .6f, 0, 0, .35f, Color.Lerp(tones[i], Color.white, .5f), tones[i], .4f, 0, 420); var be = burst.emission; be.rateOverTime = 0; be.SetBursts(new[] { new ParticleSystem.Burst(0, 130) }); var bs = burst.shape; bs.shapeType = ParticleSystemShapeType.Sphere; bs.radius = .3f; var drag = burst.limitVelocityOverLifetime; drag.enabled = true; drag.limit = 3; drag.dampen = .05f;
            var sub = up.subEmitters; sub.enabled = true; sub.AddSubEmitter(burst, ParticleSystemSubEmitterType.Death, ParticleSystemSubEmitterProperties.InheritNothing);
        }

        // ---- the big screens: somebody films the band
        var rt = Save(new RenderTexture(384, 512, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { name = "screens", antiAliasing = 1, useMipMap = false }, Made + "/screens.renderTexture"); var cam = new GameObject("Camera for the screens").AddComponent<Camera>(); cam.transform.SetParent(root, false); cam.nearClipPlane = .1f; cam.farClipPlane = 250; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.black; cam.allowHDR = false; cam.allowMSAA = false; cam.targetTexture = rt; cam.depth = -40; cam.enabled = false; cam.useOcclusionCulling = false; cam.cullingMask = LayerMask.GetMask("Default", "Player", "MirrorReflection", "Pickup", "Interactive", "Environment", "Walkthrough");
        x.film = cam; x.filmPicture = rt; if (screenMat) { screenMat.SetTexture("_Film", rt); EditorUtility.SetDirty(screenMat); } var v = new GameObject("Where it stands").transform; v.SetParent(root, false); Func<string, Vector3, Vector3, Transform> stand = (n, at, to) => { var t = new GameObject(n).transform; t.SetParent(v, false); t.localPosition = at; t.localRotation = Quaternion.LookRotation(to - at); return t; };
        x.views = new[] { stand("Front", new Vector3(.4f, 4.5f, 15.5f), new Vector3(0, 4.6f, 6)), stand("Left", new Vector3(-6.3f, 4.2f, 10.4f), new Vector3(.8f, 4.5f, 6)), stand("Far", new Vector3(0, 9, 42), new Vector3(0, 6.5f, 4)), stand("Right", new Vector3(6.3f, 4.2f, 10.4f), new Vector3(-.8f, 4.5f, 6)) }; x.zoom = new float[] { 42, 46, 24, 46 };

        // ---- buttons
        float a = .98f, b = .57f, c = -.1f, d = -.77f;
        quad("For everybody", 20, xs[0], 1.28f, .74f, .3f); show.autoFace = button("Auto show", "Auto", 0, xs[0], a, "The show changes by itself", null); show.nextFace = button("Next look", "Next", 2, xs[1], a, "Another look", null); show.houseFace = button("Field lights", "House", 3, xs[2], a, "Light the field", null); show.strobeFace = button("Strobes", "Strobes", 5, xs[3], a, "Flashing lights on or off", null); show.moodFace = button("Mood", "Mood", 8, xs[4], a, "What the crowd does", null);
        aim(x); x.signFace = button("Sign", "Sign", 23, xs[0], b, "The sign of lights", null); x.motorFace = button("Sign motor", "Motor", 25, xs[1], b, "Raise or lower the sign", null); button("Flames", "Flames", 29, xs[2], b, "Flames", null); button("Sparks", "Sparks", 30, xs[3], b, "Sparks", null); button("Fireworks", "Fireworks", 31, xs[4], b, "Fireworks", null);
        quad("Just for you", 21, xs[0], .22f, .74f, .3f); x.screenFace = button("Screens", "Screens", 27, xs[3], c, "Live camera on the big screens", null); aim(show);
        show.crowdFace = button("Crowd", "Crowd", 10, xs[0], c, "Where the crowd stands", null); show.beamFace = button("Beams", "Beams", 13, xs[1], c, "Light beams", null); show.mirrorFace = button("Mirror", "Mirror", 15, xs[2], c, "Mirror", null);
        quad("Go to", 22, xs[0], -.45f, .74f, .3f); button("To the stage", "", 17, xs[0], d, "Go to the stage", go[0]); button("To the runway", "", 18, xs[1], d, "Go to the end of the runway", go[1]); button("To the sound tower", "", 19, xs[2], d, "Go up the sound tower", go[2]);
        UdonSharpEditorUtility.CopyProxyToUdon(x); Log(ps.Length + " patterns for the sign, " + fire.GetComponentsInChildren<ParticleSystem>().Length + " particle systems");
    }
#endif
}
