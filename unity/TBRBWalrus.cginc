// The sums of the Walrus world. Plain maths, so the same file also compiles as GLSL for testing.
#ifndef TBRB_WALRUS_INCLUDED
#define TBRB_WALRUS_INCLUDED
#define WALRUS_PI 3.14159265

// ---- the film: where a corner of a layer lands in the fisheye picture (-1..1, the middle is straight ahead, 1 = `rim` degrees away)
// spin: degrees a second round `from`, warp: stretched from .x degrees so that .y ends at the rim, circle: two circles (size, seconds)
float3 WalrusTurn(float3 p, float3 from, float spin, float4 circle, float wild, float t)
{
    float a = fmod(spin * t, 360.0) * WALRUS_PI / 180.0, s = sin(a), c = cos(a);
    float2 q = p.xy - from.xy;
    p.xy = from.xy + float2(q.x * c - q.y * s, q.x * s + q.y * c);
    if (circle.y > 0.0)
    {
        float2 o = wild > 0.5 ? circle.zw : circle.xy;
        a = fmod(t / o.y, 1.0) * 2.0 * WALRUS_PI;
        p.xy += o.x * float2(sin(a), -cos(a));
    }
    return p;
}
float2 WalrusFisheye(float3 p, float2 warp, float rim)
{
    float3 d = normalize(p);
    float th = acos(clamp(d.z, -1.0, 1.0)) * 180.0 / WALRUS_PI, far = length(d.xy);
    if (warp.y > 0.0) { float s = max(0.0, (th - warp.x) / (warp.y - warp.x)); th += (rim - warp.y) * s * s; }
    return far > 1e-6 ? d.xy / far * th / rim : float2(0.0, 0.0);
}
float2 WalrusUV(float2 uv, float4 size, float2 slide, float yaw, float t)
{
    uv = uv * size.xy + size.zw + float2(fmod(slide.x * t, 1.0), fmod(slide.y * t, 1.0));
    float a = fmod(yaw * t, 360.0) * WALRUS_PI / 180.0, s = sin(a), c = cos(a);
    float2 h = uv - 0.5;
    return yaw != 0.0 ? float2(h.x * c - h.y * s, h.x * s + h.y * c) + 0.5 : uv;
}
// the dots turn over like coins, once a beat, and darken: x = how tall they are, y = how bright
float2 WalrusCoin(float beat, float t)
{
    float u = fmod(t / beat, 1.0);
    return float2(u < 0.16667 ? 1.0 : u < 0.33333 ? 0.75 : u < 0.5 ? 0.479 : u < 0.72917 ? 0.229 : 0.104, max(0.0, 1.0 - u / 0.8125));
}
// ---- the dome: which spot of the film to show in a direction. Behind you it's the same, mirrored
float2 WalrusSky(float3 d, float pan, float rim)
{
    float a = pan * WALRUS_PI / 180.0, s = sin(a), c = cos(a);
    d = float3(d.x * c - d.z * s, d.y, d.x * s + d.z * c);
    float far = length(d.xy), th = atan2(far, abs(d.z)) * 180.0 / WALRUS_PI;
    return (far > 1e-6 ? d.xy / far : float2(0.0, 0.0)) * th / rim * 0.5 + 0.5;
}

// ---- the board behind the buttons: the game's loading screen. 16 bands, lighter towards the ground, whose colour goes round in 10 seconds,
// and white stars that come and go. uv: 0..1, y up
#ifdef WALRUS_BOARD
float WalrusDice(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
float WalrusStar(float2 p)                                       // four long points and four short ones
{
    float2 q = abs(p), h = abs(float2(p.x + p.y, p.x - p.y)) * 0.7071;
    float a = max(0.0, 1.0 - q.x - q.y * 14.0) + max(0.0, 1.0 - q.y - q.x * 14.0), b = max(0.0, 0.5 - h.x - h.y * 12.0) + max(0.0, 0.5 - h.y - h.x * 12.0);
    return min(1.0, a + b + max(0.0, 1.0 - length(p) * 5.0));
}
float3 WalrusBoard(float2 uv, float t)
{
    float far = (length((uv - float2(0.42, 2.6)) * float2(0.8, 1.0)) - 1.6) * 15.0, soft = max(fwidth(far), 1e-4), n = floor(far);
    n += smoothstep(1.0 - soft, 1.0, far - n);
    float light = lerp(0.196, 0.784, clamp(n / 14.0, 0.0, 1.0)) * 1.32, u = fmod(t, 10.0);      // (1.32: the contrast the game puts over it)
    float3 purple = float3(0.333, 0.267, 0.608), navy = float3(0.059, 0.22, 0.384), teal = float3(0.169, 0.408, 0.38);
    float3 c = light * (u < 2.1 ? lerp(purple, navy, u / 2.1) : u < 7.4 ? lerp(navy, teal, (u - 2.1) / 5.3) : lerp(teal, purple, (u - 7.4) / 2.6));
    for (int i = 0; i < 3; i++)
    {
        float size = 6.0 + 4.0 * float(i); float2 g = uv * size + float(i) * 3.7, at = floor(g);
        float turn = t / (1.6 + 2.0 * WalrusDice(at + 5.0)) + WalrusDice(at + 9.0), life = frac(turn); float2 now = at + floor(turn) * 17.0;      // a new place every time
        float2 p = frac(g) - 0.25 - 0.5 * float2(WalrusDice(now), WalrusDice(now + 3.0));
        c += WalrusStar(p / (0.1 + 0.14 * WalrusDice(now + 7.0))) * sin(life * WALRUS_PI) * step(0.72, WalrusDice(now + 1.0)) * 0.7;
    }
    return clamp(c, 0.0, 1.0);
}
#endif

// ---- the picture effects on Quest and phones, which can't read the screen back. So the sky and the concrete take the effect's colours
// themselves as they're drawn. Same sums as WalrusLook; no grain and no mirror line, which a headset doesn't get on PC either
#ifdef WALRUS_QUEST
float _UdonWalrusOn; float4 _UdonWalrusR, _UdonWalrusG, _UdonWalrusB, _UdonWalrusN, _UdonWalrusK, _UdonWalrusL;
// the two colour strips (gradients.png), as straight pieces added up. Not a list to look things up in: phone chips are bad at those
float3 WalrusStrip(float l, float which)
{
    float x = clamp(l, 0.0, 1.0) * 8.0; float4 a = clamp(float4(x - 1.0, x - 2.0, x - 3.0, x - 4.0), 0.0, 1.0); float3 b = clamp(float3(x - 5.0, x - 6.0, x - 7.0), 0.0, 1.0);
    float3 blue = a.x * float3(0.0, 0.004, 0.008) + a.y * float3(0.0, 0.094, 0.125) + a.z * float3(0.0, 0.141, 0.192) + a.w * float3(0.039, 0.334, 0.424)
        + b.x * float3(0.255, 0.074, 0.188) + b.y * float3(0.294, -0.016, 0.063) + b.z * float3(0.247, 0.161, -0.098);
    float3 red = a.x * float3(0.008, 0.0, 0.0) + a.y * float3(0.121, 0.0, 0.0) + a.z * float3(0.196, 0.0, 0.0) + a.w * float3(0.424, 0.039, 0.063)
        + b.x * float3(0.184, 0.349, 0.235) + b.y * float3(0.067, 0.443, 0.29) + b.z * float3(-0.129, 0.051, 0.185);
    return which > 0.5 ? red : blue;
}
float3 WalrusGlow(float3 c) { return c * pow(max(dot(c, float3(0.299, 0.587, 0.114)), 1e-4), _UdonWalrusL.w); }
float3 WalrusColours(float3 c, float3 glow)                      // glow: WalrusGlow of what's round this spot, averaged
{
    c = min(c + glow * _UdonWalrusL.rgb, 1.0);
    float steps = max(_UdonWalrusK.x, 1.0); c = lerp(c, floor(c * steps + 0.5) / steps, step(1.001, _UdonWalrusK.x));      // (never shared by nothing, even when it isn't used)
    float l = clamp(dot(c, float3(0.299, 0.587, 0.114)), 0.0, 1.0);
    if (_UdonWalrusN.w > 0.001) c = lerp(c, WalrusStrip(l, 0.0), _UdonWalrusN.w);
    if (_UdonWalrusK.w > 0.001) c = lerp(c, WalrusStrip(l, 1.0), _UdonWalrusK.w);
    float4 v = float4(c, 1.0);
    return clamp(float3(dot(v, _UdonWalrusR), dot(v, _UdonWalrusG), dot(v, _UdonWalrusB)), 0.0, 1.0);
}
#endif

// ---- the picture effects. WALRUS_PIC(uv), WALRUS_STRIP(brightness, which) and WALRUS_NOISE(uv) read the pictures, all in display colours
#ifdef WALRUS_PIC
float WalrusFold(float x, float n) { x = abs(fmod(abs(x), 2.0 * n)); return x > n ? 2.0 * n - x : x; }
float2 WalrusKaleido(float2 uv, float turn, float wide)          // 2 slices: one mirror line through the middle, turned
{
    float2 p = (uv - 0.5) * float2(wide, 1.0);
    float a = turn * WALRUS_PI / 180.0, far = length(p), g = WalrusFold(atan2(p.x, p.y) - a, WALRUS_PI) + a;
    return float2(WalrusFold(far * sin(g) / wide + 0.5, 1.0), WalrusFold(far * cos(g) + 0.5, 1.0));
}
// R, G, B: the colour matrix, N = grain, its two sizes, purple strip   K = steps, mirror, its angle, orange strip   L = bloom colour, bloom curve
float3 WalrusLook(float2 uv, float wide, float4 R, float4 G, float4 B, float4 N, float4 K, float4 L, float still, float2 jitter)
{
    float2 at = K.y * still > 0.5 ? WalrusKaleido(uv, K.z, wide) : uv;
    float3 c = WALRUS_PIC(at), luma = float3(0.299, 0.587, 0.114);
    if (max(L.r, max(L.g, L.b)) > 0.001)
    {
        float3 sum = c * pow(max(dot(c, luma), 1e-4), L.w); float n = 1.0;
        for (int i = 0; i < 8; i++)
        {
            float a = float(i) * 0.7853982; float2 o = float2(cos(a) / wide, sin(a)) * (fmod(float(i), 2.0) < 0.5 ? 0.05 : 0.022);
            float3 h = WALRUS_PIC(clamp(at + o, 0.0, 1.0)); sum += h * pow(max(dot(h, luma), 1e-4), L.w); n += 1.0;
        }
        c = min(c + sum / n * L.rgb, 1.0);
    }
    c += (WALRUS_NOISE(uv * N.yz + jitter) + WALRUS_NOISE(uv * N.yz / 1.359 + jitter.yx) - 1.0) * N.x * 0.5 * still;
    if (K.x > 1.0) c = floor(c * K.x + 0.5) / K.x;
    float l = clamp(dot(c, luma), 0.0, 1.0);
    c = lerp(c, WALRUS_STRIP(l, 0.0), N.w); c = lerp(c, WALRUS_STRIP(l, 1.0), K.w);
    float4 v = float4(c, 1.0);
    return clamp(float3(dot(v, R), dot(v, G), dot(v, B)), 0.0, 1.0);
}
#endif
#endif
