// The beams of light over an open-air venue, and the game's film colours, worked out as each thing is drawn. No fog, no
// full-screen pass, no picture copied: a few sums a pixel. All in display colours.
#ifndef TBRB_AIR_INCLUDED
#define TBRB_AIR_INCLUDED

// up to three columns of lit haze: where the lamp hangs and how wide it starts, which way it shines and how fast it widens, colour and length
float4 _ColP0, _ColD0, _ColC0, _ColP1, _ColD1, _ColC1, _ColP2, _ColD2, _ColC2;
float4 _GradeMul, _GradeAdd; float _UdonTBRBPlain;

float TBRBErf(float x) { float a = x * x; return sign(x) * sqrt(1 - exp(-a * (1.2732 + 0.14 * a) / (1 + 0.14 * a))); }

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
    float3 way = p - eye; float far = max(length(way), 0.001); way /= far;
    return TBRBColumn(eye, way, far, _ColP0, _ColD0, _ColC0) + TBRBColumn(eye, way, far, _ColP1, _ColD1, _ColC1) + TBRBColumn(eye, way, far, _ColP2, _ColD2, _ColC2);
}
// the film's colours come after the haze, and nothing is cut off before them: that's why bulbs are white in a beam and warm outside it
float3 TBRBFilm(float3 c) { return saturate(c * lerp(_GradeMul.rgb, 1, _UdonTBRBPlain) + _GradeAdd.rgb * (1 - _UdonTBRBPlain)); }
// for what only adds light on top. The game adds display colours, Unity adds real light, so this is what makes the same step up from the film's black
float3 TBRBFilmGlow(float3 c)
{
    float3 low = _GradeAdd.rgb * (1 - _UdonTBRBPlain); return GammaToLinearSpace(saturate(low + c * lerp(_GradeMul.rgb, 1, _UdonTBRBPlain))) - GammaToLinearSpace(low);
}
#endif
