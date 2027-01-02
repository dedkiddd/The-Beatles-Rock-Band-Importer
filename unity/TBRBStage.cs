// A stage only the cast can walk onto, for performances. Starts open to all. The wall is there for everybody else only, so the cast walks right
// through it. Who isn't in the cast and is on the stage when it closes (or gets there some other way) is put back in the hall.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDK3.StringLoading;
using VRC.SDKBase;
using VRC.Udon.Common.Interfaces;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class TBRBStage : UdonSharpBehaviour
{
    [Header("The cast: their names in VRChat, one in each box. Only they can close and open the stage")]
    public string[] cast = new string[0];
    [Header("Or a text file on the web with a name on each line: change that, and the world needn't be uploaded again. May stay empty")]
    public VRCUrl castList = VRCUrl.Empty;
    [UdonSynced] public bool closed;
    public GameObject wall;
    public Transform hall;                        // where the others are put
    public Vector3 from, to;                      // the stage, in the world
    public GameObject[] closedFaces, openFaces;
    bool _cast; float _next; string[] _more = new string[0];

    void Start()
    {
        Who(); Show(); if (castList != null && castList.Get() != "") VRCStringDownloader.LoadUrl(castList, (IUdonEventReceiver)this);
    }
    public override void OnStringLoadSuccess(IVRCStringDownload got) { _more = got.Result.Replace("\r", "").Split('\n'); Who(); Show(); }
    public override void OnStringLoadError(IVRCStringDownload got) { Debug.Log("[TBRB] the cast list didn't load: " + got.Error); }
    public override void OnDeserialization() { Show(); }

    void Who() { var me = Networking.LocalPlayer; _cast = me == null || me.isInstanceOwner || In(cast, me.displayName) || In(_more, me.displayName); }
    bool In(string[] names, string me)
    {
        me = me.Trim().ToLower(); for (int i = 0; i < names.Length; i++) if (names[i] != null && names[i].Trim().ToLower() == me) return true; return false;
    }
    // nobody's name is in it yet: then whoever has been here longest can
    bool May() { return _cast || cast.Length == 0 && _more.Length == 0 && Networking.LocalPlayer.isMaster; }
    void Show()
    {
        wall.SetActive(closed && !_cast); for (int i = 0; i < closedFaces.Length; i++) { closedFaces[i].SetActive(closed); openFaces[i].SetActive(!closed); }
    }
    public void Toggle() { if (!May()) return; Networking.SetOwner(Networking.LocalPlayer, gameObject); closed = !closed; RequestSerialization(); Show(); }
    void Update()
    {
        if (!closed || _cast || Time.time < _next) return; _next = Time.time + .3f; var me = Networking.LocalPlayer; if (me == null) return;
        var p = me.GetPosition(); if (p.x > from.x && p.x < to.x && p.y > from.y && p.y < to.y && p.z > from.z && p.z < to.z) me.TeleportTo(hall.position, hall.rotation);
    }
}
#endif
