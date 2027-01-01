// One button: tells the show what was pressed, or takes you somewhere.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class FoxButton : UdonSharpBehaviour
{
    public UdonSharpBehaviour show; public string press; public Transform to;
    public override void Interact() { if (to != null) Networking.LocalPlayer.TeleportTo(to.position, to.rotation); else show.SendCustomEvent(press); }
}
#endif
