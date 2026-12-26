// One of a venue's buttons: tells TBRBShow what was pressed.
#if UDONSHARP
using UdonSharp;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBButton : UdonSharpBehaviour
{
    public UdonSharpBehaviour show;
    public string press;
    public override void Interact() { show.SendCustomEvent(press); }
}
#endif
