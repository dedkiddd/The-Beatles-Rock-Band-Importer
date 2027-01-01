// The Fox Theater's light show. The game's looks are rows of one small table on the graphics card: this only says which rows are on, and how far
// it is from one to the next. Nobody has to send anything for the automatic show: it goes by the server's clock, so everybody sees the same.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;
using VRC.SDK3.Rendering;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class FoxShow : UdonSharpBehaviour
{
    [Header("How fast the looks change (beats a minute)")] public float beatsPerMinute = 128;
    [Header("How many beats a look stays in the automatic show")] public int beatsPerLook = 16;
    [UdonSynced] public int look = -1;               // -1 = automatic
    [UdonSynced] public bool strobes;                // off until somebody asks: flashing lights can hurt people
    [UdonSynced] public bool houseLights;
    [UdonSynced] public int mood = 1;                // 0 easy, 1 into it, 2 pogo
    public int crowd;                                // just for you. 0 everywhere, 1 nobody in the pit, 2 nobody
    public bool noBeams;
    public RenderTexture now; public Texture2D table; public Material mix;
    public int[] first, count, calm, all;            // each look's rows. calm: the looks that don't flash
    public float[] hold, fade; public string[] names;
    public Color[] crowdColor, stageColor, bandColor; public Light crowdLight, stageLight, bandLight;       // what the lamps do to players
    public Camera film; public RenderTexture filmPicture; public GameObject[] closeUps; public Vector3[] closeAt; public GameObject[] crowdAll; public GameObject mirror;
    [HideInInspector] public int lookNow, partNow;      // for FoxExtra
    public MeshRenderer autoFace, nextFace, houseFace, strobeFace, moodFace, crowdFace, beamFace, mirrorFace; public UnityEngine.UI.Text title;
    int _live, _house, _mood, _crowd, _haze, _flat, _tick, _block, _shown = -2, _last = -1; float _h, _m = 1, _since; Vector4 _a, _b; MaterialPropertyBlock _p; bool _quest;

    void Start()
    {
#if UNITY_ANDROID || UNITY_IOS
        _quest = true;
#endif
        _live = VRCShader.PropertyToID("_UdonFoxLive"); _house = VRCShader.PropertyToID("_UdonFoxHouse"); _mood = VRCShader.PropertyToID("_UdonFoxMood"); _crowd = VRCShader.PropertyToID("_UdonFoxCrowd"); _haze = VRCShader.PropertyToID("_UdonFoxHaze"); _flat = VRCShader.PropertyToID("_UdonFoxFlat");
        _p = new MaterialPropertyBlock(); mix.SetTexture("_Table", table); if (film != null && filmPicture != null) film.targetTexture = filmPicture;       // VRChat's thumbnail tool takes every camera's picture away
        _h = houseLights ? 1 : 0; _m = mood; for (int i = 0; i < closeUps.Length; i++) closeUps[i].SetActive(false); VRCShader.SetGlobalFloat(_flat, _quest ? 1 : 0); Mine(); Faces(); Update();
    }

    int At(int[] from, int n) { n += 1000; int k = from.Length; int step = k > 8 ? 7 : 1; while (k % step == 0 && step > 1) step += 2; return from[((n % k) * step + n / k) % k]; }
    // which two rows a look is between, a number of beats after it began
    Vector4 Rows(int which, float beat)
    {
        int f = first[which], n = count[which]; if (n == 1) return new Vector4(f, f, 0, 0); float whole = 0; for (int i = 0; i < n; i++) whole += hold[f + i] + fade[f + i]; if (whole < 0.01f) return new Vector4(f, f, 0, 0);
        beat = Mathf.Repeat(beat, whole); for (int i = 0; i < n; i++)
        {
            int a = f + i, b = f + (i + 1) % n; if (beat < hold[a]) return new Vector4(a, a, 0, 0); beat -= hold[a]; if (beat < fade[a]) { float k = beat / fade[a]; return new Vector4(a, b, k * k * (3 - 2 * k), 0); } beat -= fade[a];
        }
        return new Vector4(f, f, 0, 0);
    }
    Color Mixed(Color[] c) { return Color.Lerp(Color.Lerp(c[(int)_a.x], c[(int)_a.y], _a.z), Color.Lerp(c[(int)_b.x], c[(int)_b.y], _b.z), _b.w); }

    void Update()
    {
        double beats = Networking.GetServerTimeInSeconds() * beatsPerMinute / 60.0; if (beats < 0) beats += 4294967.296 * beatsPerMinute / 60.0;
        int part = (int)(beats / beatsPerLook); float into = (float)(beats - (double)part * beatsPerLook); int is_, was; float over;
        if (look < 0) { int[] from = strobes ? all : calm; is_ = At(from, part); was = At(from, part - 1); over = into; _since = Time.time; _last = is_; }
        else { is_ = look % names.Length; was = _last < 0 ? is_ : _last; into = (float)(beats - System.Math.Floor(beats / 960.0) * 960.0); over = (Time.time - _since) * beatsPerMinute / 60; }
        lookNow = is_; partNow = part; _a = Rows(was, into + beatsPerLook); _b = Rows(is_, into); _b.w = Mathf.SmoothStep(0, 1, over / 2);
        mix.SetVector("_A", _a); mix.SetVector("_B", _b); VRCGraphics.Blit(table, now, mix); VRCShader.SetGlobalFloat(_live, 1);
        _h = Mathf.MoveTowards(_h, houseLights ? 1 : 0, Time.deltaTime * 0.7f); _m = Mathf.MoveTowards(_m, mood, Time.deltaTime * 0.6f); VRCShader.SetGlobalVector(_house, new Vector4(_h * 2.2f, _h * 0.42f, _h * 0.85f, 0)); VRCShader.SetGlobalFloat(_mood, _m + 1);
        float dim = 1 - _h * 0.6f; if (crowdLight != null) crowdLight.color = Mixed(crowdColor) * dim + Color.white * (_h * 0.6f); if (stageLight != null) stageLight.color = Mixed(stageColor) * dim; if (bandLight != null) bandLight.color = Mixed(bandColor) * dim + Color.white * (_h * 0.4f);
        if (_shown != is_ && title != null) { _shown = is_; title.text = names[is_]; }
        // the crowd's film is shot every other frame when there are frames to spare, and the real people are only looked at where you are
        _tick++; if (film != null) film.enabled = crowd < 2 && (_quest ? _tick % 3 == 0 : _tick % 2 == 0 || Time.smoothDeltaTime > 0.018f);
        if (_quest || closeUps.Length == 0) return; VRCPlayerApi me = Networking.LocalPlayer; Vector3 eye = me == null ? transform.position : me.GetPosition();
        for (int i = 0; i < 4; i++) { _block = (_block + 1) % closeUps.Length; bool near = crowd < 2 && (closeAt[_block] - eye).sqrMagnitude < 196; if (closeUps[_block].activeSelf != near) closeUps[_block].SetActive(near); }
    }

    // every button's mesh already shows one cell of the picture (own): this slides it to another
    void Face(MeshRenderer r, int own, int cell) { if (r == null) return; _p.Clear(); _p.SetVector("_MainTex_ST", new Vector4(1, 1, (cell % 4 - own % 4) * 0.25f, (own / 4 - cell / 4) * 0.125f)); r.SetPropertyBlock(_p); }
    void Faces() { Face(autoFace, 0, look < 0 ? 0 : 1); Face(houseFace, 3, houseLights ? 4 : 3); Face(strobeFace, 5, strobes ? 6 : 5); Face(moodFace, 8, 7 + mood); Face(crowdFace, 10, 10 + crowd); Face(beamFace, 13, noBeams ? 14 : 13); Face(mirrorFace, 15, mirror != null && mirror.activeSelf ? 16 : 15); }
    void Mine() { VRCShader.SetGlobalFloat(_crowd, crowd); VRCShader.SetGlobalFloat(_haze, noBeams ? 1 : 0); for (int i = 0; i < crowdAll.Length; i++) crowdAll[i].SetActive(crowd < 2); }
    void Share() { Networking.SetOwner(Networking.LocalPlayer, gameObject); RequestSerialization(); Faces(); }
    public override void OnDeserialization() { if (look >= 0) _since = Time.time; Faces(); }

    public void Auto() { look = look < 0 ? Mathf.Max(0, _last) : -1; _since = Time.time; Share(); }
    public void Next()
    {
        int[] from = strobes ? all : calm; int now_ = look < 0 ? _last : look, i = System.Array.IndexOf(from, now_); _last = now_; look = from[(i + 1) % from.Length]; _since = Time.time; Share();
    }
    public void House() { houseLights = !houseLights; Share(); }
    public void Strobes() { strobes = !strobes; if (!strobes && look >= 0 && System.Array.IndexOf(calm, look) < 0) look = calm[0]; Share(); }
    public void Mood() { mood = (mood + 1) % 3; Share(); }
    public void Crowd() { crowd = (crowd + 1) % 3; Mine(); Faces(); }
    public void Beams() { noBeams = !noBeams; Mine(); Faces(); }
    public void Mirror() { if (mirror != null) mirror.SetActive(!mirror.activeSelf); Faces(); }
}
#endif
