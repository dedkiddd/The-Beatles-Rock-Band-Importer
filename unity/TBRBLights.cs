// The light on people. In the game every green screen and every look of a stage has its own lights for the Beatles (Vines: pink from one side,
// green from the other, changing as it goes), and this puts them on whoever is there, whatever avatar they wear. Three lights that only touch
// players: the strongest is a real one, the other two are "not important" ones, which cost next to nothing. No shadows.
// What you see on others goes by where YOU are and what's up for you, so it always fits the picture round them.
#if UDONSHARP
using UdonSharp;
using UnityEngine;
using VRC.SDKBase;

[UdonBehaviourSyncMode(BehaviourSyncMode.None)]
public class TBRBLights : UdonSharpBehaviour
{
    public TBRBGreen green;
    public TBRBPlaces places;
    public TBRBRoom room;                    // the studio's looks have their own too
    public int[] toneSet;
    public Light[] lamps;                    // three
    public Quaternion[] turns;               // three for each set
    public int[] first, rows;                // where each set's rows start, and how many
    public float[] seconds;                  // how long its loop is
    public int[] greenSet, placeSet;         // the set of each green screen; of each place's first look (-1 = the studio's)
    public float[] at;                       // the rows: when, the light from all around, and the three lamps
    public Color[] around, one, two, three;
    public int now = -1;
    int _row; float _next;

    void Start() { Turn(); }

    void Update()
    {
        if (Time.time < _next) return; _next = Time.time + .033f; int s = 0;
        if (places != null && places.now > 0 && placeSet[places.now] >= 0) s = placeSet[places.now] + places.look[places.now]; else if (green != null && green.shown > 0) s = greenSet[green.shown - 1]; else if (room != null && room.tone < toneSet.Length) s = toneSet[room.tone];
        if (s != now) { now = s; Turn(); } else if (rows[s] > 1) Paint();
    }
    void Turn() { if (now < 0) now = 0; for (int i = 0; i < 3; i++) lamps[i].transform.rotation = turns[now * 3 + i]; _row = 0; Paint(); }

    void Paint()
    {
        int a = first[now], n = rows[now], b; float u = 0;
        if (n > 1)
        {
            float t = (float)((Networking.GetServerTimeInSeconds() % seconds[now] + seconds[now]) % seconds[now]); if (at[a + _row] > t) _row = 0;
            while (_row < n - 1 && at[a + _row + 1] <= t) _row++; a += _row; b = _row < n - 1 ? a + 1 : a; if (b > a) u = Mathf.Clamp01((t - at[a]) / (at[b] - at[a]));
        }
        else b = a;
        Color all = Color.Lerp(around[a], around[b], u); RenderSettings.ambientLight = all; Put(0, Color.Lerp(one[a], one[b], u)); Put(1, Soft(all, Color.Lerp(two[a], two[b], u))); Put(2, Soft(all, Color.Lerp(three[a], three[b], u)));
    }
    void Put(int i, Color c) { bool on = c.maxColorComponent > .01f; if (lamps[i].enabled != on) lamps[i].enabled = on; if (on) lamps[i].color = c; }
    // The game adds its lights up as display colours, Unity as amounts of light. These two are added to the light from all around before a shader sees
    // either, so they carry what's missing between that light alone and the game's sum of both
    Color Soft(Color all, Color c) { if (c.maxColorComponent < .01f) return Color.black; Color x = ((all + c).linear - all.linear).gamma; x.a = 1; return x; }
}
#endif
