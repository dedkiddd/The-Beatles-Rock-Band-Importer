// The beams of light over an open-air venue, and the game's film colours, worked out as each thing is drawn. No fog, no
// full-screen pass, no picture copied: a few sums a pixel. All in display colours.
#ifndef TBRB_AIR_INCLUDED
#define TBRB_AIR_INCLUDED

// up to three columns of lit haze: where the lamp hangs and how wide it starts, which way it shines and how fast it widens, colour and length
float4 _ColP0, _ColD0, _ColC0, _ColP1, _ColD1, _ColC1, _ColP2, _ColD2, _ColC2;
float4 _GradeMul, _GradeAdd, _GradeMix; float _UdonTBRBPlain, _UdonTBRBClear;

// Random numbers from whole-number sums. The usual frac(sin(x) * 43758) is worked out slightly differently in the two passes a Quest's chip makes over
// every triangle (first to sort it into tiles, then to draw it), so the cards jumped about between them and flickered like a badly tuned TV
#if !defined(SHADER_API_GLES)
float4 TBRBRandom(float a, float b)
{
    uint4 v = uint4(asuint(a), asuint(b), asuint(a) ^ 0x9E3779B9u, asuint(b) ^ 0x7F4A7C15u); v = v * 1664525u + 1013904223u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z; v ^= v >> 16; v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    return float4(v >> 8) / 16777216.0;
}
#endif
#if defined(SHADER_API_MOBILE)
float TBRBErf(float x) { x *= 1.3; return x / sqrt(1 + x * x); }        // near enough, and never the root of something just below zero, which leaves broken pixels
#else
float TBRBErf(float x) { float a = x * x; return sign(x) * sqrt(max(1 - exp(-a * (1.2732 + 0.14 * a) / (1 + 0.14 * a)), 0)); }
#endif

// the light one column puts between the eye and a point: a soft round column, thickest in the middle, added up along the way
float3 TBRBColumn(float3 eye, float3 way, float far, float4 P, float4 D, float4 C)
{
    float3 w = eye - P.xyz; float da = dot(way, D.xyz), wa = dot(w, D.xyz), A = max(1 - da * da, 0.2), B = dot(way, w) - da * wa, near = -B / A, q = sqrt(A);
    // how far down the column we're looking: halfway along the part of the way that's inside it
    float r = (P.w + D.w * clamp(wa + da * near, 0, C.w)) / q, slope = abs(da) < 1e-4 ? 1e-4 : da; float2 ends = float2(-wa, C.w - wa) / slope;
    float from = max(max(near - r, 0), min(ends.x, ends.y)), to = min(min(near + r, far), max(ends.x, ends.y)), down = to > from ? (wa + da * 0.5 * (from + to)) / C.w : 0;
    float wide = P.w + D.w * saturate(down) * C.w, k = q / wide, fade = smoothstep(0, 0.14, down) * saturate(1 - (down - 0.14) / 1.05), off = max(dot(w, w) - wa * wa - B * B / A, 0);
    return min(C.rgb * (fade * exp(-off / (wide * wide)) * 0.5 * (TBRBErf((far - near) * k) - TBRBErf(-near * k))), 1);
}
float3 TBRBHaze(float3 eye, float3 p)
{
    if (_ColC0.w + _ColC1.w + _ColC2.w < 4 || _UdonTBRBClear > 0.5) return 0;                    // no beams here, or switched off
    float3 way = p - eye; float far = max(length(way), 0.001); way /= far;
    return TBRBColumn(eye, way, far, _ColP0, _ColD0, _ColC0) + TBRBColumn(eye, way, far, _ColP1, _ColD1, _ColC1) + TBRBColumn(eye, way, far, _ColP2, _ColD2, _ColC2);
}
// the film's colours come after the haze, and nothing is cut off before them: that's why bulbs are white in a beam and warm outside it
// the game's colour matrix: each colour x its own share, a share of all three together (a little greyer), and an offset
float3 TBRBGrade(float3 c) { return c * lerp(_GradeMul.rgb, 1, _UdonTBRBPlain) + dot(c, 1) * _GradeMix.rgb * (1 - _UdonTBRBPlain); }
float3 TBRBFilm(float3 c) { return saturate(TBRBGrade(c) + _GradeAdd.rgb * (1 - _UdonTBRBPlain)); }
// The same, over something bright: the sun behind clouds. 'over' is how bright, as a display value. 0 = over the film's black
float3 TBRBFilmGlowOver(float3 c, float over)
{
    float3 low = max(_GradeAdd.rgb * (1 - _UdonTBRBPlain), over); return GammaToLinearSpace(low + TBRBGrade(c)) - GammaToLinearSpace(low);
}
// how see-through something bright has to be in real light to look as see-through as in the game, which mixes display colours
float TBRBOver(float3 c, float a, float over)
{
    float s = dot(c, float3(0.3, 0.59, 0.11)), d = min(over, s - 0.05); if (over <= 0 || d <= 0) return a;
    float3 l = GammaToLinearSpace(float3(lerp(d, s, a), d, s)); return saturate((l.x - l.y) / (l.z - l.y));
}
// for what only adds light on top. The game adds display colours, Unity adds real light, so this is what makes the same step up from the film's black
float3 TBRBFilmGlow(float3 c)
{
    float3 low = _GradeAdd.rgb * (1 - _UdonTBRBPlain); return GammaToLinearSpace(saturate(low + TBRBGrade(c))) - GammaToLinearSpace(low);
}
#endif
