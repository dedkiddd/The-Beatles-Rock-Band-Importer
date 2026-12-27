// One of the Walrus world's buttons: tells TBRBWalrus what was pressed.
#if UDONSHARP
using UdonSharp;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBWalrusButton : UdonSharpBehaviour
{
    public UdonSharpBehaviour show;
    public string press;
    public override void Interact() { show.SendCustomEvent(press); }
}
#endif
