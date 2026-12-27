// The game's own camera work, live: it cuts between real shots of the place and the layout you're in. Just for who switches it on. On a screen it takes
// over your view until you press B or jump. Your own VRChat camera can have it too: put it in one of the camera boxes and its picture becomes this one,
// while you go on seeing with your own eyes. In a headset, switching it on does that wherever your camera is.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDK3.Rendering;
using VRC.SDKBase;
using VRC.Udon.Common;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBDirector : UdonSharpBehaviour
{
    public Camera eye;
    public GameObject card;                  // shows its picture over everything
    public Renderer face;                    // the card's
    public TBRBPlaces places;
    public TBRBRoom room;
    public KeyCode key = KeyCode.B;
    public Transform[] boxes;                // the camera boxes, and what shows that yours is in there
    public GameObject[] boxEmpty, boxFull;
    public float reach = .45f;
    public int layouts = 11;
    public int[] from, count;                // the shots of each layout, then of each place
    public Vector3[] atA, atB; public Quaternion[] turnA, turnB; public float[] fovA, fovB, seconds;
    public GameObject[] onFaces, offFaces;
    public bool on;
    public int inBox = -1;
    int _shot = -1, _was1 = -1, _was2 = -1, _was3 = -1, _group = -1; float _t, _next, _hint; bool _vr, _live;

    void Start() { _vr = Networking.LocalPlayer != null && Networking.LocalPlayer.IsUserInVR(); Show(); }
    void Show()
    {
        _live = on || inBox >= 0; eye.gameObject.SetActive(_live); card.SetActive(_live); face.sharedMaterial.SetFloat("_Only", on && !_vr ? 0 : 1);
        for (int i = 0; i < onFaces.Length; i++) { onFaces[i].SetActive(on); offFaces[i].SetActive(!on); }
        for (int i = 0; i < boxes.Length; i++) { boxFull[i].SetActive(i == inBox); boxEmpty[i].SetActive(i != inBox); }
    }
    public void Switch() { on = !on; _shot = -1; _hint = 7; Show(); }
    public void Cut() { if (!_live) { Switch(); return; } _shot = -1; }
    public void Leave() { if (!on || _vr) return; on = false; Show(); }
    public override void InputJump(bool value, UdonInputEventArgs args) { if (value) Leave(); }
    // whoever tries to walk or touch something is told how to get out
    public override void InputMoveVertical(float value, UdonInputEventArgs args) { if (Mathf.Abs(value) > .3f) _hint = Mathf.Max(_hint, 3); }
    public override void InputMoveHorizontal(float value, UdonInputEventArgs args) { if (Mathf.Abs(value) > .3f) _hint = Mathf.Max(_hint, 3); }
    public override void InputUse(bool value, UdonInputEventArgs args) { if (value) _hint = Mathf.Max(_hint, 3); }

    void Update()
    {
        if (Time.time > _next)
        {
            _next = Time.time + .2f; int at = -1; VRCCameraSettings mine = VRCCameraSettings.PhotoCamera;
            if (mine != null && mine.Active) { Vector3 p = mine.Position; for (int i = 0; i < boxes.Length; i++) if (boxes[i].gameObject.activeInHierarchy && Vector3.Distance(p, boxes[i].position) < reach) at = i; }
            if (at != inBox) { inBox = at; Show(); }
        }
        if (!_live) return; if (on && !_vr && Input.GetKeyDown(key)) { Leave(); if (!_live) return; }
        if (_hint > 0) _hint -= Time.deltaTime; face.sharedMaterial.SetFloat("_HintOn", on && !_vr ? Mathf.Clamp01(_hint * 2) : 0);
        int g = places.now >= 0 ? layouts + places.now : room.layout; if (g >= layouts && places.now < 0) g = 0; if (count[g] == 0) g = 0;
        _t += Time.deltaTime; if (_shot < 0 || g != _group || _t >= seconds[_shot]) Pick(g);
        float u = _t / seconds[_shot]; u = u * u * (3 - 2 * u);
        eye.transform.SetPositionAndRotation(Vector3.Lerp(atA[_shot], atB[_shot], u), Quaternion.Slerp(turnA[_shot], turnB[_shot], u)); eye.fieldOfView = Mathf.Lerp(fovA[_shot], fovB[_shot], u);
    }
    // something stands right in front of it: a shot made for another layout, or for a band that isn't there
    bool Blocked(int n) { return Physics.Raycast(atA[n], turnA[n] * Vector3.forward, 1, 1 | 1 << 11, QueryTriggerInteraction.Ignore) || Physics.Raycast(atB[n], turnB[n] * Vector3.forward, 1, 1 | 1 << 11, QueryTriggerInteraction.Ignore); }
    void Pick(int g)
    {
        int n = from[g]; for (int i = 0; i < 12; i++) { n = from[g] + Random.Range(0, count[g]); if (n != _was1 && n != _was2 && n != _was3 && (i > 8 || !Blocked(n))) break; }
        _was3 = _was2; _was2 = _was1; _was1 = n; _shot = n; _group = g; _t = 0;
    }
}
#endif
