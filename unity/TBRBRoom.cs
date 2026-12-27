// Abbey Road's furniture. The game's file holds eleven band layouts for the room: this is the switch for them, the same for everybody.
// The pieces themselves are moved by the shader (TBRBSet, _MOVE), all at once by one number. Here only their invisible boxes and the two
// lamps the game moves along are put in place.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;
using VRC.SDK3.Rendering;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class TBRBRoom : UdonSharpBehaviour
{
    [UdonSynced] public int layout = 1;      // counted from 0. The one past the last = nothing in the room
    [UdonSynced] public int desk;            // which mixer is in: 0 the old one, 1 the later one. A layout brings its own, the button swaps it
    public int count = 11;
    public GameObject[] furniture;           // not drawn at all while the room is empty
    public Transform[] solids;
    public Vector3[] solidAt;                // the first layout's for every box, then the second's...
    public Quaternion[] solidTurn;
    public int lamps;
    public Vector3[] lampAt;                 // in the same order, in the set's own space
    public Vector4[] lampColor;              // and how far each one reaches
    public Transform set;
    public GameObject[] mixers;              // the control room's desk: the old one, and the one for the 69 layout
    public int late = 2;
    public int[] favourites;                 // which layouts have a button of their own
    public GameObject[] numberFaces, pickFaces, pickedFaces, deskFaces;
    public UdonSharpBehaviour nextButton, previousButton;
    int _last = -1, _idRoom, _idAt, _idColor; Vector4[] _at, _color;

    void Start()
    {
        _idRoom = VRCShader.PropertyToID("_UdonTBRBRoom"); _idAt = VRCShader.PropertyToID("_UdonTBRBLampP"); _idColor = VRCShader.PropertyToID("_UdonTBRBLampC");
        _at = new Vector4[4]; _color = new Vector4[4]; Show();
    }
    public override void OnDeserialization() { if (_at != null) Show(); }

    void Show()
    {
        if (mixers.Length == 2) { mixers[0].SetActive(desk == 0); mixers[1].SetActive(desk == 1); } for (int i = 0; i < deskFaces.Length; i++) deskFaces[i].SetActive(i == desk);
        if (_last == layout) return;
        bool empty = layout >= count, was = _last >= count || _last < 0; _last = layout;
        if (empty || was) for (int i = 0; i < furniture.Length; i++) furniture[i].SetActive(!empty);
        for (int i = 0; i < solids.Length; i++)
        {
            solids[i].gameObject.SetActive(!empty); if (empty) continue;
            int k = layout * solids.Length + i; solids[i].localPosition = solidAt[k]; solids[i].localRotation = solidTurn[k];
        }
        // an empty room keeps the light it had
        if (!empty || was)
        {
            int now = empty ? 0 : layout;
            for (int i = 0; i < lamps && i < 4; i++) { _at[i] = set.TransformPoint(lampAt[now * lamps + i]); _color[i] = lampColor[now * lamps + i]; }
            VRCShader.SetGlobalVectorArray(_idAt, _at); VRCShader.SetGlobalVectorArray(_idColor, _color); VRCShader.SetGlobalFloat(_idRoom, now + 1);
        }
        for (int i = 0; i < numberFaces.Length; i++) numberFaces[i].SetActive(i == layout);
        for (int i = 0; i < favourites.Length; i++) { pickFaces[i].SetActive(favourites[i] != layout); pickedFaces[i].SetActive(favourites[i] == layout); }
    }
    void Pick(int to) { Networking.SetOwner(Networking.LocalPlayer, gameObject); layout = to; desk = to == late ? 1 : 0; RequestSerialization(); Show(); }
    public void SwapDesk() { Networking.SetOwner(Networking.LocalPlayer, gameObject); desk = 1 - desk; RequestSerialization(); Show(); }

    public void Next() { Pick(layout >= count - 1 ? 0 : layout + 1); }
    public void Previous() { Pick(layout <= 0 || layout >= count ? count - 1 : layout - 1); }
    public void Pick0() { Pick(favourites[0]); }
    public void Pick1() { Pick(favourites[1]); }
    public void Pick2() { Pick(favourites[2]); }
    public void Pick3() { Pick(favourites[3]); }
    public void Pick4() { Pick(favourites[4]); }
}
#endif
