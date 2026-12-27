// A button that brings a venue's panel to where you are, and sends it back. Only for whoever pressed it: the panel's red buttons
// still work for everybody from wherever it hangs.
#if UDONSHARP
using UdonSharp;
using UnityEngine;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBMove : UdonSharpBehaviour
{
    public Transform panel, spot;            // what moves, and where to. Both hang on the set
    public GameObject[] faces;               // at home, up here
    bool _here; Vector3 _at, _size; Quaternion _turn;

    void Start() { _at = panel.localPosition; _turn = panel.localRotation; _size = panel.localScale; }
    public override void Interact()
    {
        _here = !_here; panel.localPosition = _here ? spot.localPosition : _at; panel.localRotation = _here ? spot.localRotation : _turn; panel.localScale = _here ? spot.localScale : _size;
        faces[0].SetActive(!_here); faces[1].SetActive(_here);
    }
}
#endif
