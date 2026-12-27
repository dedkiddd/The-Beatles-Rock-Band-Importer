// The beams of light over an open-air venue, and the game's film colours, worked out as each thing is drawn. No fog, no
// full-screen pass, no picture copied: a few sums a pixel. All in display colours.
#ifndef TBRB_AIR_INCLUDED
#define TBRB_AIR_INCLUDED

// up to three columns of lit haze: where the lamp hangs and how wide it starts, which way it shines and how fast it widens, colour and length
float4 _ColP0, _ColD0, _ColC0, _ColP1, _ColD1, _ColC1, _ColP2, _ColD2, _ColC2;
float4 _GradeMul, _GradeAdd, _GradeMix; float _UdonTBRBPlain, _UdonTBRBClear;

// (Abramowitz & Stegun 7.1.27, 0.0005 off at most. The usual one is sqrt(1 - exp(-..)): a phone chip's exp can come out a hair over 1, and
// the root of less than nothing is a pixel of garbage. All over the picture that looks like TV static)
float TBRBErf(float x)
{
    float a = min(abs(x), 4), d = 1 + a * (0.278393 + a * (0.230389 + a * (0.000972 + a * 0.078108))); d *= d; d *= d; float e = 1 - 1 / d; return x < 0 ? -e : e;
}

// the light one column puts between the eye and a point: a soft round column, thickest in the middle, added up along the way
float3 TBRBColumn(float3 eye, float3 way, float far, float4 P, float4 D, float4 C)
{
    if (C.w < 1.01) return 0;                      // this one isn't used
    float3 w = eye - P.xyz; float da = dot(way, D.xyz), wa = dot(w, D.xyz), A = max(1 - da * da, 0.2), B = dot(way, w) - da * wa, near = -B / A, q = sqrt(max(A, 0.2));
    // how far down the column we're looking: halfway along the part of the way that's inside it
    float r = (P.w + D.w * clamp(wa + da * near, 0, C.w)) / q, slope = abs(da) < 1e-4 ? 1e-4 : da; float2 ends = float2(-wa, C.w - wa) / slope;
    float from = max(max(near - r, 0), min(ends.x, ends.y)), to = min(min(near + r, far), max(ends.x, ends.y)), down = to > from ? (wa + da * 0.5 * (from + to)) / C.w : 0;
    float wide = max(P.w + D.w * saturate(down) * C.w, 0.01), k = q / wide, fade = smoothstep(0, 0.14, down) * saturate(1 - (down - 0.14) / 1.05), off = max(dot(w, w) - wa * wa - B * B / A, 0);
    return min(C.rgb * (fade * exp(-min(off / (wide * wide), 30)) * 0.5 * (TBRBErf((far - near) * k) - TBRBErf(-near * k))), 1);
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
