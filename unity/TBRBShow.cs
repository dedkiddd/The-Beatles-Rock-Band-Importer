// A venue's switches: stage lights and crowd mood for everybody, the film look and the close-up crowd just for you.
// Everything is a number the shaders read, so a change costs nothing.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;
using VRC.SDK3.Rendering;

[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
public class TBRBShow : UdonSharpBehaviour
{
    [UdonSynced] public int lights;          // 0 bright, 1 dark
    [UdonSynced] public int mood = 1;        // 0 calm, 1 into it, 2 screaming
    public float claps;                      // 0 = the crowd button goes through the three moods. Otherwise they stand calmly, the button makes them clap, and after this many seconds they stop
    public int look;                         // which of the looks below, one past the end = none
    public bool cardsOnly;
    public bool inMaterials;                 // the film colours are part of the set's materials (Shea): look 0 = on, 1 = off
    public GameObject[] looks;
    public string[] lookNames;
    public Camera film;
    public RenderTexture filmPicture;
    public UdonSharpBehaviour lightsButton, moodButton, lookButton, closeButton;
    float _dark, _mood = 1, _until; int _idDark, _idMood, _idFlat, _idPlain; bool _shoot;

    void Start()
    {
        // VRChat's thumbnail tool points every camera in the scene at its own picture, this one included
        if (film != null && filmPicture != null) film.targetTexture = filmPicture;
        _idDark = VRCShader.PropertyToID("_UdonTBRBDark"); _idMood = VRCShader.PropertyToID("_UdonTBRBMood"); _idFlat = VRCShader.PropertyToID("_UdonTBRBFlat"); _idPlain = VRCShader.PropertyToID("_UdonTBRBPlain");
        _dark = lights; _mood = mood; Tell(); Names(); Looks();
    }
    void Update()
    {
        // the crowd's film is shot every other frame when there are frames to spare
        if (film != null) { _shoot = !_shoot; film.enabled = _shoot || Time.smoothDeltaTime > 0.018f; }
        if (_dark == lights && _mood == mood) return;
        _dark = Mathf.MoveTowards(_dark, lights, Time.deltaTime * 1.5f); _mood = Mathf.MoveTowards(_mood, mood, Time.deltaTime * 0.6f); Tell();
    }
    void Tell() { VRCShader.SetGlobalFloat(_idDark, _dark); VRCShader.SetGlobalFloat(_idMood, _mood + 1); VRCShader.SetGlobalFloat(_idFlat, cardsOnly ? 1 : 0); VRCShader.SetGlobalFloat(_idPlain, inMaterials && look > 0 ? 1 : 0); }
    void Looks() { for (int i = 0; i < looks.Length; i++) looks[i].SetActive(i == look); }
    void Names()
    {
        if (lightsButton != null) lightsButton.InteractionText = lights == 0 ? "Lights: bright" : "Lights: dark";
        if (moodButton != null) moodButton.InteractionText = claps > 0 ? (mood == 0 ? "Crowd: clap" : "Crowd: clapping") : mood == 0 ? "Crowd: calm" : mood == 1 ? "Crowd: into it" : "Crowd: screaming";
        if (lookButton != null) lookButton.InteractionText = inMaterials ? (look == 0 ? "Picture: the game's film" : "Picture: plain") : look < looks.Length ? "Picture: " + lookNames[look] : "Picture: plain";
        if (closeButton != null) closeButton.InteractionText = cardsOnly ? "Close-up crowd: cards" : "Close-up crowd: 3D";
    }
    void Share() { Networking.SetOwner(Networking.LocalPlayer, gameObject); RequestSerialization(); Names(); }
    public override void OnDeserialization() { Names(); }

    public void NextLights() { lights = 1 - lights; Share(); }
    public void NextMood()
    {
        if (claps > 0) { mood = 1 - mood; if (mood == 1) { _until = Time.time + claps; SendCustomEventDelayedSeconds(nameof(Settle), claps + 0.1f); } } else mood = mood == 2 ? 0 : mood + 1;
        Share();
    }
    public void Settle() { if (claps <= 0 || mood == 0 || Time.time < _until || !Networking.IsOwner(gameObject)) return; mood = 0; Share(); }
    public void NextLook() { look = inMaterials ? 1 - look : look >= looks.Length ? 0 : look + 1; Looks(); Tell(); Names(); }
    public void NextClose() { cardsOnly = !cardsOnly; Tell(); Names(); }
}
#endif
