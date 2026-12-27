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
    [System.NonSerialized] public int shown; // what you see of it right now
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
    public float boxFrom = 50;               // up here hang the empty box and the performance spaces
    public Material skyLook, inkLook;        // Come Together: the film over the picture, and the ink everybody turns into
    public GameObject ink;
    public Vector4[] inkRows;                // six for each screen: ink, then film. The very first has w = -99 if it has none
    bool _inked, _on, _far, _boxed = true, _vr, _climbs; int _last = -1; VRCPlayerApi _me;

    void Start() { _me = Networking.LocalPlayer; _vr = _me != null && _me.IsUserInVR(); _last = -1; Show(); }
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
        if (on && (_last != up || !_on))
        {
            int k = (up - 1) * 6; _inked = inkRows[k].w > -90; skyLook.SetFloat("_Film", _inked ? 1 : 0);
            if (_inked)
            {
                inkLook.SetVector("_InkR", inkRows[k]); inkLook.SetVector("_InkG", inkRows[k + 1]); inkLook.SetVector("_InkB", inkRows[k + 2]); inkLook.SetVector("_FilmR", inkRows[k + 3]); inkLook.SetVector("_FilmG", inkRows[k + 4]); inkLook.SetVector("_FilmB", inkRows[k + 5]);
                skyLook.SetVector("_FilmR", inkRows[k + 3]); skyLook.SetVector("_FilmG", inkRows[k + 4]); skyLook.SetVector("_FilmB", inkRows[k + 5]);
            }
        }
        _on = on; _last = up; shown = on ? up : 0; Box(); Ink();
        for (int i = 0; i < names.Length; i++) names[i].SetActive(i % (scenes.Length + 1) == up);
        for (int i = 0; i < pick.Length; i++) { bool mine = false; int f = i % first.Length; for (int k = 0; k < count[f]; k++) if (order[first[f] + k] == up) mine = true; pick[i].SetActive(!mine); picked[i].SetActive(mine); }
        for (int i = 0; i < offFaces.Length; i++) { offFaces[i].SetActive(up > 0 == (i % 2 == 0)); seeFaces[i].SetActive(see == (i % 2 == 0)); }
    }
    void Update()
    {
        if (_me == null) return;
        Vector3 p = _me.GetPosition(); bool away = p.y > boxFrom; if (away != _far) { _far = away; Box(); }
        if (up == 0 || !see) return;
        bool c = !away && p.x > boxEdge && p.y > stairs && _me.IsPlayerGrounded() || !away && _climbs && p.x > boxEdge && p.y > .15f;
        if (c != _climbs) { _climbs = c; Show(); } else if (_on) Box();
    }
    void Box()
    {
        bool there = !_far && (!_on || _me == null || _me.GetPosition().x < boxEdge); if (there == _boxed) return;
        _boxed = there; for (int i = 0; i < box.Length; i++) box[i].enabled = there; Ink();
    }
    // up in the control room it would only be white walls all round you, so there you stay in colour
    void Ink() { bool now = _on && _inked && !_boxed; if (ink.activeSelf != now) ink.SetActive(now); }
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
    public void Pick6() { Favourite(6); }
}
#endif
