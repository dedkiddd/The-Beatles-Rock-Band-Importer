// A mirror's buttons: off, low, mid, high. Just for the one who presses. It starts off, and it rests while you're too far away to use it,
// since a mirror draws the whole room again.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBMirror : UdonSharpBehaviour
{
    public int now;                          // 0 = off, 1 low, 2 mid, 3 high
    public GameObject[] mirrors;             // low, mid, high
    public GameObject[] pick, picked;        // off, low, mid, high
    public Transform middle;
    public float reach = 9;
    bool _near = true; float _next;

    void Start() { Show(); }
    void Show()
    {
        for (int i = 0; i < mirrors.Length; i++) if (mirrors[i] != null) mirrors[i].SetActive(_near && now == i + 1);
        for (int i = 0; i < pick.Length; i++) { pick[i].SetActive(now != i); picked[i].SetActive(now == i); }
    }
    void Update()
    {
        if (now == 0 || Time.time < _next || Networking.LocalPlayer == null) return; _next = Time.time + .4f;
        bool near = Vector3.Distance(Networking.LocalPlayer.GetPosition(), middle.position) < reach; if (near != _near) { _near = near; Show(); }
    }
    void Put(int n) { now = n; _near = true; Show(); }

    public void Off() { Put(0); }
    public void Low() { Put(1); }
    public void Mid() { Put(2); }
    public void High() { Put(3); }
}
#endif
