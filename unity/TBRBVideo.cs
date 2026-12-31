// The video player's button, for everybody. While it's off the player isn't there at all, so it costs nothing. ProTV finds its place again by itself when it comes back.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class TBRBVideo : UdonSharpBehaviour
{
    [UdonSynced] public bool on;
    public GameObject player;
    public GameObject[] onFaces, offFaces;

    void Start() { Show(); }
    public override void OnDeserialization() { Show(); }
    void Show()
    {
        if (player != null && player.activeSelf != on) player.SetActive(on);
        for (int i = 0; i < onFaces.Length; i++) { onFaces[i].SetActive(on); offFaces[i].SetActive(!on); }
    }
    public void Toggle() { Networking.SetOwner(Networking.LocalPlayer, gameObject); on = !on; RequestSerialization(); Show(); }
}
#endif
