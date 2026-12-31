// A venue's switches. For everybody: stage lights, the crowd's mood, the amps and mics. Just for you: the film look, the close-up
// crowd, the whole crowd, the smoke. Most are a number the shaders read; what's hidden isn't drawn at all, so it saves frames.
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
    [UdonSynced] public int gear;            // 0 the amps and mics are out, 1 put away
    public bool noCrowd, noSmoke;
    public GameObject[] people, props, smoke;                 // what those three hide
    // every button has a picture for each of its states, and only the right one is on
    public GameObject[] lightsFaces, moodFaces, gearFaces, crowdFaces, closeFaces, lookFaces, smokeFaces;
    public float claps;                      // 0 = the crowd button goes through the three moods. Otherwise they stand calmly, the button makes them clap, and after this many seconds they stop
    public int look;                         // which of the looks below, one past the end = none
    public bool cardsOnly;
    public GameObject[] closeUps = new GameObject[0];         // the real girls. A Quest never draws them
    public bool inMaterials;                 // the film colours are part of the set's materials (Shea): look 0 = on, 1 = off
    public GameObject[] looks;
    public string[] lookNames;
    public Camera film;
    public RenderTexture filmPicture;
    public UdonSharpBehaviour lightsButton, moodButton, lookButton, closeButton, gearButton, crowdButton, smokeButton;
    int _shot; float _dark, _mood = 1, _until; int _idDark, _idMood, _idFlat, _idPlain, _idClear; bool _shoot;

    void Start()
    {
#if UNITY_ANDROID || UNITY_IOS
        cardsOnly = true;                    // the real girls are three hundred thousand triangles: too much for a Quest
        Quest();
#endif
        // VRChat's thumbnail tool points every camera in the scene at its own picture, this one included
        if (film != null && filmPicture != null) film.targetTexture = filmPicture;
        _idDark = VRCShader.PropertyToID("_UdonTBRBDark"); _idMood = VRCShader.PropertyToID("_UdonTBRBMood"); _idFlat = VRCShader.PropertyToID("_UdonTBRBFlat"); _idPlain = VRCShader.PropertyToID("_UdonTBRBPlain"); _idClear = VRCShader.PropertyToID("_UdonTBRBClear");
        _dark = lights; _mood = mood; Tell(); Names(); Looks(); Hide(people, noCrowd); Hide(smoke, noSmoke);
    }
    void Update()
    {
        // the crowd's film is shot every other frame when there are frames to spare
#if UNITY_ANDROID || UNITY_IOS
        if (film != null) film.enabled = !noCrowd && ++_shot % 3 == 0;             // 24 pictures a second is plenty for them
#else
        if (film != null) { _shoot = !_shoot; film.enabled = !noCrowd && (_shoot || Time.smoothDeltaTime > 0.018f); }
#endif
        if (_dark == lights && _mood == mood) return;
        _dark = Mathf.MoveTowards(_dark, lights, Time.deltaTime * 1.5f); _mood = Mathf.MoveTowards(_mood, mood, Time.deltaTime * 0.6f); Tell();
    }
    void Tell() { VRCShader.SetGlobalFloat(_idDark, _dark); VRCShader.SetGlobalFloat(_idMood, _mood + 1); VRCShader.SetGlobalFloat(_idFlat, cardsOnly ? 1 : 0); VRCShader.SetGlobalFloat(_idPlain, inMaterials && look > 0 ? 1 : 0); VRCShader.SetGlobalFloat(_idClear, noSmoke ? 1 : 0); }
    void Looks() { for (int i = 0; i < looks.Length; i++) looks[i].SetActive(i == look); }
    void Quest()
    {
#if UNITY_ANDROID || UNITY_IOS
        Hide(closeUps, true);
#endif
    }
    void Hide(GameObject[] all, bool away) { if (all != null) for (int i = 0; i < all.Length; i++) if (all[i] != null) all[i].SetActive(!away); }
    void Face(GameObject[] all, int on) { if (all != null) for (int i = 0; i < all.Length; i++) if (all[i] != null) all[i].SetActive(i == on); }
    void Names()
    {
        Hide(props, gear == 1);
        Face(lightsFaces, lights); Face(moodFaces, mood); Face(gearFaces, gear); Face(crowdFaces, noCrowd ? 1 : 0); Face(closeFaces, cardsOnly ? 1 : 0); Face(lookFaces, look); Face(smokeFaces, noSmoke ? 1 : 0);
        if (gearButton != null) gearButton.InteractionText = gear == 0 ? "Amps and mics: put away" : "Amps and mics: bring back";
        if (crowdButton != null) crowdButton.InteractionText = noCrowd ? "Crowd: show" : "Crowd: hide (saves frames)";
        if (smokeButton != null) smokeButton.InteractionText = noSmoke ? "Smoke and beams: on" : "Smoke and beams: off";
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
    public void NextClose()
    {
#if UNITY_ANDROID || UNITY_IOS
        return;
#else
        cardsOnly = !cardsOnly; Tell(); Names();
#endif
    }
    public void NextGear() { gear = 1 - gear; Share(); }
    public void NextCrowd() { noCrowd = !noCrowd; Hide(people, noCrowd); Quest(); Names(); }
    public void NextSmoke() { noSmoke = !noSmoke; Hide(smoke, noSmoke); Tell(); Names(); }
}
#endif
