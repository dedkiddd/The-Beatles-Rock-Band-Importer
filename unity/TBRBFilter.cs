// The game's colour filters, as buttons. Only the one who presses sees them (and what their camera records). F takes one off wherever you are,
// and so does holding jump for a moment, for those in a headset: with the kaleidoscope on you'd never find the button again. A sign by the buttons says so.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.Udon.Common;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBFilter : UdonSharpBehaviour
{
    public int now;                          // 0 = none
    public int count = 31;
    public Renderer screen;                  // the full-screen card, there only while a filter is on
    public Vector4[] red, green, blue, more, edge, kaleido;
    public Vector4[] bend;                   // these move: how far the picture bends, the ripple's size, how far its colours come apart
    public Texture[] ripple;
    public int[] how, to; public float[] seconds;       // 1 = there and back, 2 = hits, and dies away into another look
    public KeyCode key = KeyCode.F;
    public float hold = 1.5f;                // seconds
    public int[] favourites;
    public GameObject[] names, pick, picked, on, off;      // the buttons' faces, one panel after the other

    float _held = -1;

    void Start() { Show(); }
    public override void InputJump(bool value, UdonInputEventArgs args) { _held = value ? Time.time : -1; }
    void Update()
    {
        if (now == 0) return;
        if (Input.GetKeyDown(key) || _held >= 0 && Time.time - _held > hold) { _held = -1; Off(); return; }
        if (how[now - 1] > 0) Move();
    }
    void Move()
    {
        Material m = screen.sharedMaterial; int i = now - 1, o = to[i]; float t = Mathf.Repeat(Time.time / seconds[i], 1), u, c = 1;
        if (how[i] == 1) { u = 1 - Mathf.Abs(2 * t - 1); u = u * u * (3 - 2 * u); } else { u = t < .12f ? t / .12f : 1 - (t - .12f) / .88f; c = u; }
        Vector4 b = bend[i]; b.x *= u; b.w *= u; m.SetVector("_Bend", b); if (c < 1) { m.SetVector("_R", Vector4.Lerp(red[o], red[i], c)); m.SetVector("_G", Vector4.Lerp(green[o], green[i], c)); m.SetVector("_B", Vector4.Lerp(blue[o], blue[i], c)); }
    }
    void Show()
    {
        if (now > 0)
        {
            Material m = screen.sharedMaterial; int i = now - 1;
            m.SetVector("_R", red[i]); m.SetVector("_G", green[i]); m.SetVector("_B", blue[i]); m.SetVector("_More", more[i]); m.SetVector("_Edge", edge[i]); m.SetVector("_Kal", kaleido[i]);
            m.SetVector("_Bend", new Vector4(0, 1, 1, 0)); if (ripple[i] != null) m.SetTexture("_BendTex", ripple[i]);
        }
        screen.gameObject.SetActive(now > 0);
        for (int i = 0; i < names.Length; i++) names[i].SetActive(i % (count + 1) == now);
        for (int i = 0; i < pick.Length; i++) { bool mine = favourites[i % favourites.Length] == now; pick[i].SetActive(!mine); picked[i].SetActive(mine); }
        for (int i = 0; i < on.Length; i++) { on[i].SetActive(now > 0); off[i].SetActive(now == 0); }
    }
    void Put(int n) { now = n; Show(); }
    // a Quest can change colours but can't move the picture about, so there the kaleidoscopes and those that only ripple are passed over
    bool Can(int n)
    {
#if UNITY_ANDROID || UNITY_IOS
        return n == 0 || kaleido[n - 1].x < .5f && how[n - 1] == 0;
#else
        return true;
#endif
    }
    void Favourite(int i) { if (Can(favourites[i])) Put(now == favourites[i] ? 0 : favourites[i]); }        // the same one again takes it off

    public void Next() { int n = now; do n = n >= count ? 0 : n + 1; while (!Can(n)); Put(n); }
    public void Previous() { int n = now; do n = n <= 0 ? count : n - 1; while (!Can(n)); Put(n); }
    public void Off() { Put(0); }
    public void Pick0() { Favourite(0); }
    public void Pick1() { Favourite(1); }
    public void Pick2() { Favourite(2); }
    public void Pick3() { Favourite(3); }
    public void Pick4() { Favourite(4); }
    public void Pick5() { Favourite(5); }
    public void Pick6() { Favourite(6); }
    public void Pick7() { Favourite(7); }
}
#endif
