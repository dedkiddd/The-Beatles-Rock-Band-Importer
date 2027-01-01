// What the American Idiot stage has besides its lamps: the sign of lights (and its motor), the video screens, flames, sparks and fireworks.
// The automatic things go by the server's clock, like the light show, so nobody has to send anything for them
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;
using VRC.Udon.Common.Interfaces;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class FoxExtra : UdonSharpBehaviour
{
    [Header("Flames and fireworks by themselves during the automatic show")] public bool autoFire = true;
    public FoxShow show; public Transform sign; public float drop = 4.14f;
    [UdonSynced] public bool signUp;                                                                // it hangs over the band, or is pulled up under the roof
    [UdonSynced] public int signMode;                                                               // 0 = goes with the light look, 1 = off
    public int[] signCalm, signAll; public float[] anim, start, end;                                // which pattern goes with each look (without and with flashing ones), and where it is
    public ParticleSystem flames, chase, sparks, fireworks;
    public Camera film; public RenderTexture filmPicture; public Transform[] views; public float[] zoom; public bool screens = true;
    public MeshRenderer signFace, motorFace, screenFace;
    int _sign, _screen, _part = -1, _tick; float _up, _last = -99; MaterialPropertyBlock _p; bool _quest;

    void Start()
    {
#if UNITY_ANDROID || UNITY_IOS
        _quest = true; screens = false;
#endif
        _sign = VRCShader.PropertyToID("_UdonFoxSign"); _screen = VRCShader.PropertyToID("_UdonFoxScreen"); _p = new MaterialPropertyBlock(); _up = signUp ? 1 : 0;
        if (film != null) { film.targetTexture = filmPicture; film.enabled = false; } Faces();
    }
    void Update()
    {
        double now = Networking.GetServerTimeInSeconds(); if (now < 0) now += 4294967.296; int look = Mathf.Max(0, show.lookNow);
        int n = show.strobes ? signAll[look] : signCalm[look]; float a = start[n], long_ = Mathf.Max(1, end[n] - a); float t = (float)((now * 30) % long_); VRCShader.SetGlobalVector(_sign, new Vector4(anim[n], a + t, 1, signMode));
        _up = Mathf.MoveTowards(_up, signUp ? 1 : 0, Time.deltaTime / 5); sign.localPosition = Vector3.down * (drop * (1 - Mathf.SmoothStep(0, 1, _up)));      // 150 frames, as in the game

        // somebody films the band for the big screens, and cuts to another view every 8 seconds
        bool on = screens && !_quest; VRCShader.SetGlobalFloat(_screen, on ? 1 : 0); _tick++; if (film != null)
        {
            film.enabled = on && _tick % 2 == 0; int v = (int)(now / 8 % views.Length); float k = (float)(now / 8 % 1); film.transform.SetPositionAndRotation(views[v].position + views[v].right * ((k - 0.5f) * 0.8f), views[v].rotation); film.fieldOfView = zoom[v] * (1.06f - 0.12f * k);
        }
        if (show.look >= 0 || !autoFire) { _part = -1; return; } int part = show.partNow; if (_part < 0) { _part = part; return; } if (part == _part) return; _part = part;
        if (part % 32 == 0) fireworks.Play(true); else if (part % 8 == 4) chase.Play(true); else if (part % 8 == 0) flames.Play(true); else if (part % 8 == 2) sparks.Play(true);
    }
    void Face(MeshRenderer r, int own, int cell) { if (r == null) return; _p.Clear(); _p.SetVector("_MainTex_ST", new Vector4(1, 1, (cell % 4 - own % 4) * 0.25f, (own / 4 - cell / 4) * 0.125f)); r.SetPropertyBlock(_p); }
    void Faces() { Face(signFace, 23, 23 + signMode); Face(motorFace, 25, signUp ? 26 : 25); Face(screenFace, 27, screens ? 27 : 28); }
    void Share() { Networking.SetOwner(Networking.LocalPlayer, gameObject); RequestSerialization(); Faces(); }
    public override void OnDeserialization() { Faces(); }

    public void Sign() { signMode = 1 - signMode; Share(); }
    public void Motor() { signUp = !signUp; Share(); }
    public void Screens() { if (_quest) return; screens = !screens; Faces(); }
    bool Ready() { if (Time.time - _last < 1.5f) return false; _last = Time.time; return true; }      // no hammering the button
    public void Flames() { if (Ready()) SendCustomNetworkEvent(NetworkEventTarget.All, nameof(FireFlames)); }
    public void Sparks() { if (Ready()) SendCustomNetworkEvent(NetworkEventTarget.All, nameof(FireSparks)); }
    public void Fireworks() { if (Ready()) SendCustomNetworkEvent(NetworkEventTarget.All, nameof(FireWorks)); }
    public void FireFlames() { if (Random.value < 0.5f) flames.Play(true); else chase.Play(true); }
    public void FireSparks() { sparks.Play(true); }
    public void FireWorks() { fireworks.Play(true); }
}
#endif
