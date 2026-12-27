// The game's own camera work, live: it cuts between real shots of the place and the layout you're in. Just for who switches it on. On a screen it
// takes over your view (B goes back and forth, so you can still walk about); in a headset it's what your VRChat camera sees instead.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBDirector : UdonSharpBehaviour
{
    public Camera eye;
    public GameObject card;                  // shows its picture over everything
    public TBRBPlaces places;
    public TBRBRoom room;
    public KeyCode key = KeyCode.B;
    public int layouts = 11;
    public int[] from, count;                // the shots of each layout, then of each place
    public Vector3[] atA, atB; public Quaternion[] turnA, turnB; public float[] fovA, fovB, seconds;
    public GameObject[] onFaces, offFaces;
    public bool on, shown;
    int _shot = -1, _was1 = -1, _was2 = -1, _was3 = -1, _group = -1; float _t; bool _vr;

    void Start() { _vr = Networking.LocalPlayer != null && Networking.LocalPlayer.IsUserInVR(); Show(); }
    void Show()
    {
        bool now = on && (shown || _vr); eye.gameObject.SetActive(now); card.SetActive(now);
        for (int i = 0; i < onFaces.Length; i++) { onFaces[i].SetActive(on); offFaces[i].SetActive(!on); }
    }
    public void Switch() { on = !on; shown = on; _shot = -1; Show(); }
    public void Cut() { if (!on) { Switch(); return; } _shot = -1; }

    void Update()
    {
        if (!on) return; if (!_vr && Input.GetKeyDown(key)) { shown = !shown; _shot = -1; Show(); } if (!shown && !_vr) return;
        int g = places.now >= 0 ? layouts + places.now : room.layout; if (g >= layouts && places.now < 0) g = 0; if (count[g] == 0) g = 0;
        _t += Time.deltaTime; if (_shot < 0 || g != _group || _t >= seconds[_shot]) Pick(g);
        float u = _t / seconds[_shot]; u = u * u * (3 - 2 * u);
        eye.transform.SetPositionAndRotation(Vector3.Lerp(atA[_shot], atB[_shot], u), Quaternion.Slerp(turnA[_shot], turnB[_shot], u)); eye.fieldOfView = Mathf.Lerp(fovA[_shot], fovB[_shot], u);
    }
    void Pick(int g)
    {
        int n = from[g]; for (int i = 0; i < 12; i++) { n = from[g] + Random.Range(0, count[g]); if (n != _was1 && n != _was2 && n != _was3) break; }
        _was3 = _was2; _was2 = _was1; _was1 = n; _shot = n; _group = g; _t = 0;
    }
}
#endif
