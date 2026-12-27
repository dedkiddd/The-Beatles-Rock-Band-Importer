// The green screens. Which one is up is the same for everybody, and so is where it is in its loop. Seeing it is up to you.
// Only the chosen one exists: one small camera films it, and TBRBGreenSky shows that behind the furniture.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class TBRBGreen : UdonSharpBehaviour
{
    [UdonSynced] public int up;              // 0 = none
    public bool see = true;
    public GameObject[] scenes;
    public Animator[] clips;
    public float[] lengths;
    public GameObject sky, film;             // what shows it, and the camera
    public Renderer[] walls;                 // the game fades these out for a green screen
    public Renderer[] floors;                // these too, but you'd be standing on nothing in a headset, so there they stay
    public Renderer[] box;                   // the control room. Gone only for those down in the studio, whose view it would block
    public float boxEdge = -11f, stairs = .5f;       // on the stairs between the two you see the room, or you'd be climbing thin air
    public int[] first, count;               // the favourites: where each one's versions are in "order"
    public int[] order;
    public GameObject[] names, pick, picked, offFaces, seeFaces;      // the buttons' faces, one panel after the other
    public Vector4 middle = new Vector4(-2, 1.6f, -1, 9), boxMiddle;      // of the dome in a headset, and how wide: in the studio, and in the empty box far off to the side
    public float boxFrom = 500;
    bool _on, _far, _boxed = true, _vr, _climbs; int _last = -1; VRCPlayerApi _me;

    void Start() { sky.GetComponent<MeshRenderer>().sharedMaterial.SetVector("_Middle", middle); _me = Networking.LocalPlayer; _vr = _me != null && _me.IsUserInVR(); _last = -1; Show(); }
    public override void OnDeserialization() { Show(); }

    void Show()
    {
        bool on = up > 0 && see && !_climbs;
        for (int i = 0; i < scenes.Length; i++) { bool now = on && i == up - 1; if (scenes[i].activeSelf != now) scenes[i].SetActive(now); }
        if (on && (_last != up || !_on)) { float at = (float)((Networking.GetServerTimeInSeconds() % lengths[up - 1] + lengths[up - 1]) % lengths[up - 1]) / lengths[up - 1]; clips[up - 1].Play("Loop", 0, at); }
        if (on != _on || _last < 0)
        {
            sky.SetActive(on); film.SetActive(on); for (int i = 0; i < walls.Length; i++) walls[i].enabled = !on; for (int i = 0; i < floors.Length; i++) floors[i].enabled = !on || _vr;
        }
        _on = on; _last = up; Box();
        for (int i = 0; i < names.Length; i++) names[i].SetActive(i % (scenes.Length + 1) == up);
        for (int i = 0; i < pick.Length; i++) { bool mine = false; int f = i % first.Length; for (int k = 0; k < count[f]; k++) if (order[first[f] + k] == up) mine = true; pick[i].SetActive(!mine); picked[i].SetActive(mine); }
        for (int i = 0; i < offFaces.Length; i++) { offFaces[i].SetActive(up > 0 == (i % 2 == 0)); seeFaces[i].SetActive(see == (i % 2 == 0)); }
    }
    void Update()
    {
        if (up == 0 || !see || _me == null) return;
        Vector3 p = _me.GetPosition(); bool away = p.x > boxFrom; if (away != _far) { _far = away; sky.GetComponent<MeshRenderer>().sharedMaterial.SetVector("_Middle", away ? boxMiddle : middle); }
        bool c = !away && p.x > boxEdge && p.y > stairs && _me.IsPlayerGrounded() || !away && _climbs && p.x > boxEdge && p.y > .15f;
        if (c != _climbs) { _climbs = c; Show(); } else if (_on) Box();
    }
    void Box()
    {
        bool there = !_on || _me == null || _me.GetPosition().x < boxEdge; if (there == _boxed) return;
        _boxed = there; for (int i = 0; i < box.Length; i++) box[i].enabled = there;
    }
    void Put(int n) { Networking.SetOwner(Networking.LocalPlayer, gameObject); up = n; RequestSerialization(); Show(); }
    // the same button again goes to the next version of it
    void Favourite(int f) { int k = 0; for (int i = 0; i < count[f]; i++) if (order[first[f] + i] == up) k = i + 1; Put(order[first[f] + k % count[f]]); }

    public void Next() { Put(up >= scenes.Length ? 1 : up + 1); }
    public void Previous() { Put(up <= 1 ? scenes.Length : up - 1); }
    public void Off() { Put(0); }
    public void See() { see = !see; Show(); }
    public void Pick0() { Favourite(0); }
    public void Pick1() { Favourite(1); }
    public void Pick2() { Favourite(2); }
    public void Pick3() { Favourite(3); }
    public void Pick4() { Favourite(4); }
    public void Pick5() { Favourite(5); }
}
#endif
