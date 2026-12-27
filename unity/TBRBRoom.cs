// Abbey Road's furniture. The game's file holds eleven band layouts for the room: this is the switch for them, the same for everybody.
// The pieces themselves are moved by the shader (TBRBSet, _MOVE), all at once by one number. Here only their invisible boxes and the two
// lamps the game moves along are put in place. And the room's looks: other colours for its lamps, or the whole picture recoloured (B&W...), from the game's file.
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
    [UdonSynced] public int tone;            // the look: 0 = as it always is
    public Vector4[] toneLamp;               // for every look, each moving lamp's colour. w = 1: it has one
    public Vector4[] toneAround;             // the light from all around, the same way
    public Vector4[] toneRows;               // twelve for each look: how it recolours the picture, for three kinds of things. The very first number of a look's twelve has w = 1 if it does
    public GameObject[] toneFaces;
    int _last = -1, _lastTone = -1, _idTone, _idToneOn, _idAround, _idRoom, _idAt, _idColor; Vector4[] _at, _color, _rows;

    void Start()
    {
        _idRoom = VRCShader.PropertyToID("_UdonTBRBRoom"); _idAt = VRCShader.PropertyToID("_UdonTBRBLampP"); _idColor = VRCShader.PropertyToID("_UdonTBRBLampC");
        _idTone = VRCShader.PropertyToID("_UdonTBRBTone"); _idToneOn = VRCShader.PropertyToID("_UdonTBRBToneOn"); _idAround = VRCShader.PropertyToID("_UdonTBRBToneAmb");
        _at = new Vector4[4]; _color = new Vector4[4]; _rows = new Vector4[12]; Show();
    }
    public override void OnDeserialization() { if (_at != null) Show(); }

    void Show()
    {
        if (mixers.Length == 2) { mixers[0].SetActive(desk == 0); mixers[1].SetActive(desk == 1); } for (int i = 0; i < deskFaces.Length; i++) deskFaces[i].SetActive(i == desk);
        if (_last == layout && _lastTone == tone) return;
        for (int i = 0; i < toneFaces.Length; i++) toneFaces[i].SetActive(i == tone);
        bool moved = _last != layout, empty = layout >= count, was = _last >= count || _last < 0; _last = layout;
        if (_lastTone != tone && toneRows.Length > 0)
        {
            for (int i = 0; i < 12; i++) _rows[i] = toneRows[tone * 12 + i];
            VRCShader.SetGlobalVectorArray(_idTone, _rows); VRCShader.SetGlobalFloat(_idToneOn, _rows[0].w); VRCShader.SetGlobalVector(_idAround, toneAround[tone]);
        }
        _lastTone = tone; if (!moved) { Lamps(); return; }
        if (empty || was) for (int i = 0; i < furniture.Length; i++) furniture[i].SetActive(!empty);
        for (int i = 0; i < solids.Length; i++)
        {
            solids[i].gameObject.SetActive(!empty); if (empty) continue;
            int k = layout * solids.Length + i; solids[i].localPosition = solidAt[k]; solids[i].localRotation = solidTurn[k];
        }
        if (!empty || was) { _lit = empty ? 0 : layout; Lamps(); }       // an empty room keeps the light it had
        for (int i = 0; i < numberFaces.Length; i++) numberFaces[i].SetActive(i == layout);
        for (int i = 0; i < favourites.Length; i++) { pickFaces[i].SetActive(favourites[i] != layout); pickedFaces[i].SetActive(favourites[i] == layout); }
    }
    int _lit;
    void Lamps()
    {
        for (int i = 0; i < lamps && i < 4; i++)
        {
            _at[i] = set.TransformPoint(lampAt[_lit * lamps + i]); Vector4 c = lampColor[_lit * lamps + i];
            if (toneLamp.Length > 0) { Vector4 t = toneLamp[tone * lamps + i]; if (t.w > .5f) { c.x = t.x; c.y = t.y; c.z = t.z; } } _color[i] = c;
        }
        VRCShader.SetGlobalVectorArray(_idAt, _at); VRCShader.SetGlobalVectorArray(_idColor, _color); VRCShader.SetGlobalFloat(_idRoom, _lit + 1);
    }
    void Pick(int to) { Networking.SetOwner(Networking.LocalPlayer, gameObject); layout = to; desk = to == late ? 1 : 0; RequestSerialization(); Show(); }
    public void SwapDesk() { Networking.SetOwner(Networking.LocalPlayer, gameObject); desk = 1 - desk; RequestSerialization(); Show(); }

    void Tone(int to) { Networking.SetOwner(Networking.LocalPlayer, gameObject); tone = to; RequestSerialization(); Show(); }
    public void NextTone() { Tone(tone >= toneFaces.Length - 1 ? 0 : tone + 1); }
    public void NoTone() { Tone(0); }
    public void Next() { Pick(layout >= count - 1 ? 0 : layout + 1); }
    public void Previous() { Pick(layout <= 0 || layout >= count ? count - 1 : layout - 1); }
    public void Pick0() { Pick(favourites[0]); }
    public void Pick1() { Pick(favourites[1]); }
    public void Pick2() { Pick(favourites[2]); }
    public void Pick3() { Pick(favourites[3]); }
    public void Pick4() { Pick(favourites[4]); }
}
#endif
