// The game's colour filters, as buttons. Only the one who presses sees them (and what their camera records).
#if UDONSHARP
using UdonSharp;
using UnityEngine;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBFilter : UdonSharpBehaviour
{
    public int now;                          // 0 = none
    public int count = 31;
    public Renderer screen;                  // the full-screen card, there only while a filter is on
    public Vector4[] red, green, blue, more, edge, kaleido;
    public int[] favourites;
    public GameObject[] names, pick, picked, on, off;      // the buttons' faces, one panel after the other

    void Start() { Show(); }
    void Show()
    {
        if (now > 0)
        {
            Material m = screen.sharedMaterial; int i = now - 1;
            m.SetVector("_R", red[i]); m.SetVector("_G", green[i]); m.SetVector("_B", blue[i]); m.SetVector("_More", more[i]); m.SetVector("_Edge", edge[i]); m.SetVector("_Kal", kaleido[i]);
        }
        screen.gameObject.SetActive(now > 0);
        for (int i = 0; i < names.Length; i++) names[i].SetActive(i % (count + 1) == now);
        for (int i = 0; i < pick.Length; i++) { bool mine = favourites[i % favourites.Length] == now; pick[i].SetActive(!mine); picked[i].SetActive(mine); }
        for (int i = 0; i < on.Length; i++) { on[i].SetActive(now > 0); off[i].SetActive(now == 0); }
    }
    void Put(int n) { now = n; Show(); }
    void Favourite(int i) { Put(now == favourites[i] ? 0 : favourites[i]); }        // the same one again takes it off

    public void Next() { Put(now >= count ? 0 : now + 1); }
    public void Previous() { Put(now <= 0 ? count : now - 1); }
    public void Off() { Put(0); }
    public void Pick0() { Favourite(0); }
    public void Pick1() { Favourite(1); }
    public void Pick2() { Favourite(2); }
    public void Pick3() { Favourite(3); }
    public void Pick4() { Favourite(4); }
    public void Pick5() { Favourite(5); }
}
#endif
