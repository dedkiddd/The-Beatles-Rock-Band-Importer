// What each pixel of a baked picture is. Plain maths, so it also compiles as GLSL for testing.
// _Mode 0: Shading. The game's light on a ball, to multiply the texture with.
// _Mode 1: Shine. Highlights, rim, cube map and eye reflection, to add to the texture.
// _Mode 2: Ramp. How the game's light falls off, left = facing away, right = facing the light.
#ifndef TBRB_QUEST_BAKE_INCLUDED
#define TBRB_QUEST_BAKE_INCLUDED

// The game grades its finished picture, each place its own way. _Print: a tint, and in w how much deeper the darks get. w = 0: nothing
float3 TBRBGrade (float3 c)
{
    if (_Print.w < 0.01) return clamp(c, 0.0, 1.0);
    c = pow(max(c * _Print.rgb, 0.0), _Print.www);
    return lerp(c, 0.8 + 0.2 * (1.0 - exp(-(c - 0.8) / 0.2)), step(0.8, c));      // bright things bend towards white, so a face keeps its colour
}

float3 TBRBQuestPart (float2 uv, float whole)
{
    if (_Mode > 1.5 && _Mode < 6.5) return TBRBDiffuse(_Variation, uv.x * 2.0 - 1.0);

    // x = right on your screen, y = up, z = towards you. Past the ball's edge it repeats the edge.
    float2 p = uv * 2.0 - 1.0;
    float r = length(p);
    if (r > 0.995) p *= 0.995 / r;
    float3 N = float3(p, sqrt(max(1.0 - dot(p, p), 0.0)));
    float3 V = float3(0.0, 0.0, 1.0);

    TBRBSurface s;
    s.variation = _Variation;
    s.albedo = float3(1.0, 1.0, 1.0);
    s.specular = _Spec.rgb;
    s.power = _Power;
    s.specular2 = _Spec2.rgb;
    s.rim = _Rim.rgb;
    s.rimPower = _RimPower;
    s.rimAlways = _RimAlways;
    s.nDiffuse = N;
    s.nDetail = N;
    s.strand = normalize(float3(0.0, 1.0, 0.0) - N * N.y);      // a matcap can't know the strands, so hair hangs straight down

    // TBRB/Character's stage directions have x to the LEFT of your screen
    float3 dif = float3(0.0, 0.0, 0.0), spe = float3(0.0, 0.0, 0.0), rim = float3(0.0, 0.0, 0.0);
    TBRBLight(s, V, normalize(_KeyDir.xyz * float3(-1.0, 1.0, 1.0)), _KeyCol.rgb, dif, spe, rim);
    TBRBLight(s, V, normalize(_FillDir.xyz * float3(-1.0, 1.0, 1.0)), _FillCol.rgb, dif, spe, rim);
    if (dot(_ThirdCol.rgb, float3(1.0, 1.0, 1.0)) > 0.0) TBRBLight(s, V, normalize(_ThirdDir.xyz * float3(-1.0, 1.0, 1.0)), _ThirdCol.rgb, dif, spe, rim);
    float3 amb = float3(1.0, 1.0, 1.0) * _Ambient + _AmbCol.rgb;

    // _Mode 7: only what the shine adds, on this colour in this light, as display colours with and without it. The shader file takes the difference
    if (_Mode > 6.5)
    {
        s.albedo = _Albedo.rgb;
        if (whole < 0.5) { spe = float3(0.0, 0.0, 0.0); rim = float3(0.0, 0.0, 0.0); }
        return clamp(TBRBCombine(s, amb, float3(0.0, 0.0, 0.0), dif, spe, rim), 0.0, 1.0);
    }
    if (_Mode < 0.5)
    {
        // shine is added in the game, but this picture multiplies, so it's divided by the usual colour of the texture.
        // It can't hold more than white, so it's stored _Gain times darker and the material's colour makes up for it
        s.albedo = _Albedo.rgb;
        if (whole > 0.5) return TBRBGrade(TBRBCombine(s, amb, float3(0.0, 0.0, 0.0), dif, spe, rim));      // the finished colour. The shader file divides it, in real light
        return clamp(TBRBCombine(s, amb, float3(0.0, 0.0, 0.0), dif, spe, rim) / (_Albedo.rgb * _Gain), 0.0, 1.0);
    }

    float3 R = 2.0 * N.z * N - V;
    float3 c = TBRBCombine(s, float3(0.0, 0.0, 0.0), float3(0.0, 0.0, 0.0), float3(0.0, 0.0, 0.0), spe, rim);
    if (_CubeAmount > 0.001) c += CubeAt(float3(R.x, R.y, -R.z)) * _CubeAmbient.rgb * _CubeAmount;
    if (_EyeAmount > 0.001) c += EyeAt(R.xy * 0.5 + 0.5) * _EyeAmount;
    return clamp(c, 0.0, 1.0);
}
float3 TBRBQuestPixel (float2 uv) { return TBRBQuestPart(uv, _Whole); }
#endif
