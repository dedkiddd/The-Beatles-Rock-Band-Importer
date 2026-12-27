// A way from one place to another: a door you use or walk into, or a net under a drop. Only moves the player who touched it.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBWay : UdonSharpBehaviour
{
    public Transform to;
    public bool onTouch = true;
    float _last;

    public override void OnPlayerTriggerEnter(VRCPlayerApi player) { if (onTouch && player.isLocal) Go(); }
    public override void Interact() { Go(); }
    void Go()
    {
        if (to == null || Time.time - _last < 1) return; _last = Time.time;
        Networking.LocalPlayer.SetVelocity(Vector3.zero); Networking.LocalPlayer.TeleportTo(to.position, to.rotation);
    }
}
#endif
