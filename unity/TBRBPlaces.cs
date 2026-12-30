// The places you can go from Abbey Road's back room: the empty box and the game's performance spaces. Only the one you're in is there at all,
// the studio included, so the others cost nothing. Each space has looks (curtain patterns, pictures thrown by its lamp), the same for everybody.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class TBRBPlaces : UdonSharpBehaviour
{
    [UdonSynced] public int[] look;          // one for each place
    public Vector3[] middle;                 // of each place, on its floor
    public GameObject[] place;
    public GameObject[] home;                // the studio's own things
    public float reach = 45;
    public Material dome;                    // the green screens' dome in a headset stands round the place you're in
    public Vector4 homeDome = new Vector4(-2, 1.6f, -1, 9);
    public int[] looks;                      // how many each place has
    [UdonSynced] public bool[] noMics;       // the mics put away, for each place
    public GameObject[] mics;                // empty where there are none
    public GameObject[] micsOut, micsAway;   // their button's two faces
    public GameObject[] things;  public int[] thingPlace, thingLook;       // what's only there in one look
    public GameObject[] faces;   public int[] facePlace, faceLook;         // the look button's faces
    // the lamp that throws the picture: the materials it shines on, and where among their lamps it is
    public Material[] lit;       public int[] litPlace, litSlot;
    public int[] lampFrom;                   // where each place's lamps start below, -1 = none
    public bool[] sided;                     // these get the picture from three lamps, and other colours on their two ordinary ones
    public bool[] dry;                       // these get no picture from the lamps: the game paints it on them, or leaves them dark
    public Vector4[] dots;                   // those colours and ranges, two for each look
    public Vector4[] lampP, lampC, lampD, lampX, lampY; public Texture[] lampTex;
    public int now = -1;
    float _next; VRCPlayerApi _me; int[] _was;

    void Start() { _me = Networking.LocalPlayer; _was = new int[place.Length]; for (int i = 0; i < _was.Length; i++) _was[i] = -1; Look(); Go(-1, true); }
    public override void OnDeserialization() { if (_was != null) Look(); }

    void Update()
    {
        if (Time.time < _next || _me == null) return; _next = Time.time + .1f; Vector3 p = _me.GetPosition(); int at = -1;
        for (int i = 0; i < middle.Length; i++) if (Mathf.Abs(p.y - middle[i].y) < reach) at = i;
        if (at != now) Go(at, false);
    }
    void Go(int to, bool first)
    {
        if (first || now < 0 != to < 0) for (int i = 0; i < home.Length; i++) home[i].SetActive(to < 0);
        for (int i = 0; i < place.Length; i++) if (first || i == now || i == to) place[i].SetActive(i == to);
        now = to; Vector4 d = homeDome; if (to >= 0) { d = middle[to]; d.y += 1.6f; d.w = homeDome.w; } dome.SetVector("_Middle", d);
    }
    void Look()
    {
        for (int i = 0; i < things.Length; i++) things[i].SetActive(look[thingPlace[i]] == thingLook[i]);
        for (int i = 0; i < faces.Length; i++) faces[i].SetActive(look[facePlace[i]] == faceLook[i]);
        for (int i = 0; i < lit.Length; i++)
        {
            int p = litPlace[i], n = lampFrom[p] + look[p], k = n * 3; if (_was[p] == look[p]) continue; string s = litSlot[i].ToString(); Material m = lit[i]; bool no = dry[i] && look[p] > 0; Vector4 off = new Vector4(0, 0, 0, -1);
            m.SetVector("_P" + s, no ? off : lampP[k]); m.SetVector("_C" + s, lampC[k]); m.SetVector("_K" + s, lampC[k]); m.SetVector("_D" + s, lampD[k]); m.SetVector("_ProjX", lampX[k]); m.SetVector("_ProjY", lampY[k]); m.SetTexture("_ProjTex", lampTex[k]);
            if (!sided[i]) continue;
            m.SetVector("_P3", no ? off : lampP[k + 1]); m.SetVector("_C3", lampC[k + 1]); m.SetVector("_K3", lampC[k + 1]); m.SetVector("_D3", lampD[k + 1]); m.SetVector("_ProjX2", lampX[k + 1]); m.SetVector("_ProjY2", lampY[k + 1]);
            m.SetVector("_P4", no ? off : lampP[k + 2]); m.SetVector("_C4", lampC[k + 2]); m.SetVector("_D4", lampD[k + 2]); m.SetVector("_ProjX3", lampX[k + 2]); m.SetVector("_ProjY3", lampY[k + 2]);
            Vector4 a = dots[n * 2], b = dots[n * 2 + 1]; if (no) { a = new Vector4(a.x * .5f, a.y * .5f, a.z * .5f, a.w); b = new Vector4(b.x * .5f, b.y * .5f, b.z * .5f, b.w); }      // measured in a video: they stay darker than the band's own things
            m.SetVector("_C1", a); m.SetVector("_K1", a); m.SetVector("_C2", b); m.SetVector("_K2", b);
        }
        for (int i = 0; i < mics.Length; i++) if (mics[i] != null) { mics[i].SetActive(!noMics[i]); micsOut[i].SetActive(!noMics[i]); micsAway[i].SetActive(noMics[i]); }
        for (int i = 0; i < _was.Length; i++) _was[i] = look[i];
    }
    void Turn(int p) { Networking.SetOwner(Networking.LocalPlayer, gameObject); look[p] = look[p] >= looks[p] - 1 ? 0 : look[p] + 1; RequestSerialization(); Look(); }

    void Mics(int p) { Networking.SetOwner(Networking.LocalPlayer, gameObject); noMics[p] = !noMics[p]; RequestSerialization(); Look(); }

    public void Look0() { Turn(0); }
    public void Look1() { Turn(1); }
    public void Look2() { Turn(2); }
    public void Look3() { Turn(3); }
    public void Look4() { Turn(4); }
    public void Look5() { Turn(5); }
    public void Look6() { Turn(6); }
    public void Mics0() { Mics(0); }
    public void Mics1() { Mics(1); }
    public void Mics2() { Mics(2); }
    public void Mics3() { Mics(3); }
    public void Mics4() { Mics(4); }
    public void Mics5() { Mics(5); }
    public void Mics6() { Mics(6); }
}
#endif
