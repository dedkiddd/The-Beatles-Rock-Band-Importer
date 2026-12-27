// I Am the Walrus. The song's own list of which backdrop shows when, and its picture effects, on one clock for everybody. Or one backdrop
// for as long as you like. For everybody: the show, the backdrop, the colour. Just for you: the effects, and the floor while the wall is away.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;
using VRC.SDK3.Rendering;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class TBRBWalrus : UdonSharpBehaviour
{
    [UdonSynced] public int pick = -1;       // -1 = the song's show, otherwise a backdrop
    [UdonSynced] public int colour;
    [UdonSynced] public double start;        // when the show began, server time
    public bool effects, floor;              // set for you when you arrive: see Start
    public float length = 254.3f;
    public float[] cues;                     // seconds, what shows (bits: clouds, waves, bullseye, stripes, dots, wall, 64 big circle, 128 fades in, 256 swings round)
    public int[] picks;                      // the same bits for each backdrop button
    public float[] keys;                     // seconds, which effect. In between, one turns into the next
    public float[] looks;                    // 24 numbers for each effect
    public float[] colours;                  // 12 for each colour
    public float swingFrom, swingTo, swingLong, fadeLong;
    public GameObject[] backdrops;
    public GameObject wall, ground, lookScreen;
    public Material look;
    public Camera film; public RenderTexture filmPicture;
    public AudioSource song;                 // empty: the song isn't part of this. Give it a clip of your own and it plays along
    // every button has a picture for each of its states, and only the right one is on. Picks: not chosen, chosen, for the show and then each backdrop
    public GameObject[] pickFaces, colourFaces, effectFaces, floorFaces;
    int _t, _fade, _wild, _pan, _a0, _a1, _a2, _av, _r, _g, _b, _n, _k, _l, _jit, _on, _qr, _qg, _qb, _qn, _qk, _ql, _bits = -1, _cue, _key; float _since; bool _fresh = true;

    // Quest and phones can't copy the screen, so there the effects are colours that the sky and the concrete put on themselves
    bool Phone()
    {
#if UNITY_ANDROID || UNITY_IOS
        return true;
#else
        return false;
#endif
    }

    void Start()
    {
        _on = VRCShader.PropertyToID("_UdonWalrusOn"); _qr = VRCShader.PropertyToID("_UdonWalrusR"); _qg = VRCShader.PropertyToID("_UdonWalrusG"); _qb = VRCShader.PropertyToID("_UdonWalrusB"); _qn = VRCShader.PropertyToID("_UdonWalrusN"); _qk = VRCShader.PropertyToID("_UdonWalrusK"); _ql = VRCShader.PropertyToID("_UdonWalrusL");
        if (film != null && filmPicture != null) film.targetTexture = filmPicture;       // VRChat's thumbnail tool points every camera at its own picture
        _t = VRCShader.PropertyToID("_UdonWalrusTime"); _fade = VRCShader.PropertyToID("_UdonWalrusFade"); _wild = VRCShader.PropertyToID("_UdonWalrusWild"); _pan = VRCShader.PropertyToID("_UdonWalrusPan");
        _a0 = VRCShader.PropertyToID("_UdonWalrusA0"); _a1 = VRCShader.PropertyToID("_UdonWalrusA1"); _a2 = VRCShader.PropertyToID("_UdonWalrusA2"); _av = VRCShader.PropertyToID("_UdonWalrusAV");
        _r = VRCShader.PropertyToID("_R"); _g = VRCShader.PropertyToID("_G"); _b = VRCShader.PropertyToID("_B"); _n = VRCShader.PropertyToID("_N"); _k = VRCShader.PropertyToID("_K"); _l = VRCShader.PropertyToID("_L"); _jit = VRCShader.PropertyToID("_Jitter");
        // in a headset the effects flash too much to spring on anybody, and standing on nothing is no fun
        VRCPlayerApi me = Networking.LocalPlayer; bool vr = me != null && me.IsUserInVR(); effects = !vr; floor = vr;
        if (start == 0 && Networking.IsOwner(gameObject)) { start = Networking.GetServerTimeInSeconds(); RequestSerialization(); }
        Faces();
    }
    public override void OnDeserialization() { _fresh = true; Faces(); }

    void Update()
    {
        double now = Networking.GetServerTimeInSeconds(); float t = 0; int bits;
        double clock = now % 3600; if (clock < 0) clock += 3600; VRCShader.SetGlobalFloat(_t, (float)clock);
        if (pick < 0)
        {
            double into = (now - start) % length; if (into < 0) into += length; t = (float)into;
            if (_cue * 2 >= cues.Length || t < cues[_cue * 2]) _cue = 0; while (_cue * 2 + 2 < cues.Length && t >= cues[_cue * 2 + 2]) _cue++;
            bits = (int)cues[_cue * 2 + 1]; _since = t - cues[_cue * 2];
        }
        else { bits = picks[pick]; _since += Time.deltaTime; }
        if (bits != _bits || _fresh) Put(bits);
        if ((bits & 128) != 0) VRCShader.SetGlobalFloat(_fade, 10 + 990 * Mathf.Clamp01(_since / fadeLong));
        if ((bits & 256) != 0) VRCShader.SetGlobalFloat(_pan, Mathf.Lerp(swingFrom, swingTo, _since / swingLong));
        Song(t); if (effects && lookScreen != null) Effects(t);
    }
    void Put(int bits)
    {
        if (_bits != bits && pick >= 0) _since = 0; _bits = bits; _fresh = false;
        for (int i = 0; i < backdrops.Length; i++) backdrops[i].SetActive((bits & (1 << i)) != 0);
        wall.SetActive((bits & 32) != 0); ground.SetActive((bits & 32) != 0 || floor);
        VRCShader.SetGlobalFloat(_wild, (bits & 64) != 0 ? 1 : 0); if ((bits & 128) == 0) VRCShader.SetGlobalFloat(_fade, 100000); if ((bits & 256) == 0) VRCShader.SetGlobalFloat(_pan, 0);
        int o = colour * 12; VRCShader.SetGlobalVector(_a0, new Vector4(colours[o], colours[o + 1], colours[o + 2], 1)); VRCShader.SetGlobalVector(_a1, new Vector4(colours[o + 3], colours[o + 4], colours[o + 5], 0));
        VRCShader.SetGlobalVector(_a2, new Vector4(colours[o + 6], colours[o + 7], colours[o + 8], 0)); VRCShader.SetGlobalVector(_av, new Vector4(colours[o + 9], colours[o + 10], colours[o + 11], 0));
        bool shown = effects && pick < 0, phone = Phone(); if (lookScreen != null) lookScreen.SetActive(shown && !phone); VRCShader.SetGlobalFloat(_on, shown && phone ? 1 : 0);
    }
    void Effects(float t)
    {
        if (pick >= 0) return;
        if (_key * 2 >= keys.Length || t < keys[_key * 2]) _key = 0; while (_key * 2 + 2 < keys.Length && t >= keys[_key * 2 + 2]) _key++;
        int a = (int)keys[_key * 2 + 1] * 24, b = a; float u = 0; if (_key * 2 + 2 < keys.Length) { b = (int)keys[_key * 2 + 3] * 24; u = Mathf.Clamp01((t - keys[_key * 2]) / Mathf.Max(.0001f, keys[_key * 2 + 2] - keys[_key * 2])); }
        if (Phone())
        {
            VRCShader.SetGlobalVector(_qr, Mix(a, b, u)); VRCShader.SetGlobalVector(_qg, Mix(a + 4, b + 4, u)); VRCShader.SetGlobalVector(_qb, Mix(a + 8, b + 8, u)); VRCShader.SetGlobalVector(_qn, Mix(a + 12, b + 12, u)); VRCShader.SetGlobalVector(_qk, Mix(a + 16, b + 16, u)); VRCShader.SetGlobalVector(_ql, Mix(a + 20, b + 20, u));
            return;
        }
        look.SetVector(_r, Mix(a, b, u)); look.SetVector(_g, Mix(a + 4, b + 4, u)); look.SetVector(_b, Mix(a + 8, b + 8, u)); look.SetVector(_n, Mix(a + 12, b + 12, u)); look.SetVector(_k, Mix(a + 16, b + 16, u)); look.SetVector(_l, Mix(a + 20, b + 20, u));
        look.SetVector(_jit, new Vector4(Random.value, Random.value, 0, 0));
    }
    Vector4 Mix(int a, int b, float u) { return Vector4.Lerp(new Vector4(looks[a], looks[a + 1], looks[a + 2], looks[a + 3]), new Vector4(looks[b], looks[b + 1], looks[b + 2], looks[b + 3]), u); }
    void Song(float t)
    {
        if (song == null || song.clip == null) return;
        if (pick >= 0 || t >= song.clip.length) { if (song.isPlaying) song.Stop(); return; }
        if (!song.isPlaying) { song.Play(); song.time = t; } else if (Mathf.Abs(song.time - t) > .25f) song.time = t;
    }
    void Faces()
    {
        for (int i = 0; i < pickFaces.Length; i++) pickFaces[i].SetActive((i / 2 == pick + 1) == (i % 2 == 1));
        Face(colourFaces, colour); Face(effectFaces, effects ? 0 : 1); Face(floorFaces, floor ? 0 : 1);
    }
    void Face(GameObject[] all, int on) { for (int i = 0; i < all.Length; i++) all[i].SetActive(i == on); }
    void Share() { Networking.SetOwner(Networking.LocalPlayer, gameObject); RequestSerialization(); _fresh = true; Faces(); }
    void Pick(int n) { pick = n; _since = 0; Share(); }

    public void Show() { start = Networking.GetServerTimeInSeconds(); Pick(-1); }
    public void Pick0() { Pick(0); }
    public void Pick1() { Pick(1); }
    public void Pick2() { Pick(2); }
    public void Pick3() { Pick(3); }
    public void Pick4() { Pick(4); }
    public void Pick5() { Pick(5); }
    public void NextColour() { colour = colour == 3 ? 0 : colour + 1; Share(); }
    public void Effect() { effects = !effects; _fresh = true; Faces(); }
    public void Floor() { floor = !floor; _fresh = true; Faces(); }
}
#endif
