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
