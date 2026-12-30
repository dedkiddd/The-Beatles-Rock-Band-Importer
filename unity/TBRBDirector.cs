// The game's own camera work, live: it cuts between real shots of the place and the layout you're in. Just for who switches it on. On a screen it takes
// over your view until you press B or jump. Your own VRChat camera can have it too: put it in one of the camera boxes and its picture becomes this one,
// while you go on seeing with your own eyes. In a headset, switching it on does that wherever your camera is.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDK3.Rendering;
using VRC.SDKBase;
using VRC.Udon.Common;

// N next shot, M last shot, H hold, X zoom, G which shots, T aims at you. The buttons do the same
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
    public int[] kind;                       // of each shot: 1 wide, 2 close
    public GameObject[] faces; public int[] faceOf, faceAt;      // the pictures of the buttons: which setting (0 hold, 1 shots, 2 zoom, 3 aim), and when
    public bool on, hold, atYou; public int shots, zoom;
    public int inBox = -1;
    int _shot = -1, _was1 = -1, _was2 = -1, _was3 = -1, _group = -1; float _t, _next, _hint, _zoom = 1; bool _vr, _live, _snap; int[] _back = new int[16]; int _many;

    void Start() { _vr = Networking.LocalPlayer != null && Networking.LocalPlayer.IsUserInVR(); Show(); }
    void Show()
    {
        _live = on || inBox >= 0; eye.gameObject.SetActive(_live); card.SetActive(_live); face.sharedMaterial.SetFloat("_Only", on && !_vr ? 0 : 1);
        for (int i = 0; i < onFaces.Length; i++) { onFaces[i].SetActive(on); offFaces[i].SetActive(!on); }
        for (int i = 0; i < faces.Length; i++) { int w = faceOf[i]; faces[i].SetActive(faceAt[i] == (w == 0 ? (hold ? 0 : 1) : w == 1 ? shots : w == 2 ? zoom : atYou ? 1 : 0)); }
        for (int i = 0; i < boxes.Length; i++) { boxFull[i].SetActive(i == inBox); boxEmpty[i].SetActive(i != inBox); }
    }
    public void Switch() { on = !on; _shot = -1; _hint = 7; Show(); }
    public void Cut() { if (!_live) { Switch(); return; } _shot = -1; }
    public void Last() { if (!_live) { Switch(); return; } if (_many == 0) return; _many--; _shot = _back[_many]; _now = _shot; _t = 0; _snap = true; }
    public void Hold() { hold = !hold; Show(); }
    public void Shots() { shots = (shots + 1) % 3; if (_live && shots > 0 && _shot >= 0 && kind[_shot] != shots) _shot = -1; Show(); }
    public void Zoom() { zoom = (zoom + 1) % 3; Show(); }
    public void Aim() { atYou = !atYou; Show(); }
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
        if (on && !_vr && !Input.GetKey(KeyCode.LeftControl) && !Input.GetKey(KeyCode.RightControl))
        {
            if (Input.GetKeyDown(KeyCode.N)) Cut(); if (Input.GetKeyDown(KeyCode.M)) Last(); if (Input.GetKeyDown(KeyCode.H)) Hold();
            if (Input.GetKeyDown(KeyCode.X)) Zoom(); if (Input.GetKeyDown(KeyCode.G)) Shots(); if (Input.GetKeyDown(KeyCode.T)) Aim();
        }
        if (_hint > 0) _hint -= Time.deltaTime; face.sharedMaterial.SetFloat("_HintOn", on && !_vr ? Mathf.Clamp01(_hint * 2) : 0);
        int g = places.now >= 0 ? layouts + places.now : room.layout; if (g >= layouts && places.now < 0) g = 0; if (count[g] == 0) g = 0;
        _t += Time.deltaTime; if (g != _group) { _many = 0; _shot = -1; } if (_shot < 0 || (!hold && _t >= seconds[_shot])) Pick(g);
        float u = Mathf.Clamp01(_t / seconds[_shot]); u = u * u * (3 - 2 * u);
        Vector3 at_ = Vector3.Lerp(atA[_shot], atB[_shot], u); Quaternion turn = Quaternion.Slerp(turnA[_shot], turnB[_shot], u);
        // aimed at you: it stands where the game's shot stands, and turns after you softly
        if (atYou) { Vector3 to = Head() - Vector3.up * .25f - at_; if (to.magnitude > .3f) turn = Quaternion.LookRotation(to); }
        float soft = _snap ? 1 : 1 - Mathf.Exp(-5 * Time.deltaTime); if (atYou || _turning > 0) { _turning = atYou ? 1 : _turning - Time.deltaTime; turn = Quaternion.Slerp(eye.transform.rotation, turn, soft); }
        _zoom = Mathf.Lerp(_zoom, zoom == 0 ? 1 : zoom == 1 ? .65f : .4f, soft); _snap = false; eye.transform.SetPositionAndRotation(at_, turn); eye.fieldOfView = Mathf.Lerp(fovA[_shot], fovB[_shot], u) * _zoom;
    }
    float _turning;
    Vector3 Head() { VRCPlayerApi me = Networking.LocalPlayer; return me == null ? Vector3.zero : me.GetTrackingData(VRCPlayerApi.TrackingDataType.Head).position; }
    // something stands right in front of it: a shot made for another layout, or for a band that isn't there. Aimed at you, nothing may stand between
    bool Blocked(int n)
    {
        int solid = 1 | 1 << 11; if (atYou) return Physics.Linecast(atA[n], Head(), solid, QueryTriggerInteraction.Ignore);
        return Physics.Raycast(atA[n], turnA[n] * Vector3.forward, 1, solid, QueryTriggerInteraction.Ignore) || Physics.Raycast(atB[n], turnB[n] * Vector3.forward, 1, solid, QueryTriggerInteraction.Ignore);
    }
    void Pick(int g)
    {
        // a free shot of the kind that was asked for and not one of the last three. If there is none, what matters least goes first
        int n = -1; for (int ask = 0; ask < 4 && n < 0; ask++) { int seen = 0; for (int i = from[g]; i < from[g] + count[g]; i++) { if (ask < 3 && shots > 0 && kind[i] != shots) continue; if (ask < 2 && Blocked(i)) continue; if (ask < 1 && (i == _was1 || i == _was2 || i == _was3)) continue; seen++; if (Random.Range(0, seen) == 0) n = i; } }
        if (_was1 >= from[g] && _was1 < from[g] + count[g] && _group == g) { if (_many == _back.Length) { for (int i = 1; i < _many; i++) _back[i - 1] = _back[i]; _many--; } _back[_many] = _now; _many++; }
        _was3 = _was2; _was2 = _was1; _was1 = n; _shot = n; _now = n; _group = g; _t = 0; _snap = true;
    }
    int _now = -1;
}
#endif
