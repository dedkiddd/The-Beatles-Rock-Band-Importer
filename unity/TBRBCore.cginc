// The Beatles: Rock Band character lighting, rebuilt from the game's own compiled Xbox 360 shaders
// (xbox_shaders, "standard" shader). Written as plain maths so it also compiles as GLSL for testing.
//   Variation 0 = None (clothes)   0x2000021037
//   Variation 1 = Skin             0x2041025035
//   Variation 2 = Hair             0x2081025037
// The PS3 version's shaders (ps3_shaders) do the same maths: run side by side they agree to 0.0000001.
// The game adds its lights in display (gamma) space, so every colour in here is a gamma colour.
#ifndef TBRB_CORE_INCLUDED
#define TBRB_CORE_INCLUDED

struct TBRBSurface
{
    float3 albedo;      // diffuse texture x material colour
    float3 specular;    // specular map x specular colour
    float  power;       // specular map alpha x specular power
    float3 specular2;   // hair's second highlight (specular map x specular2 colour)
    float3 rim;         // rim colour, as set in the material
    float  rimPower;
    float  rimAlways;   // rim_always_show
    float3 nDiffuse;    // the normal the diffuse light uses
    float3 nDetail;     // the normal shine, rim and fresnel use
    float3 strand;      // bitangent: the direction hair strands run in
    float  variation;
};

// Normal map Z. Xbox 360: 1 - x*x - y*y, with no square root.
// PS3: the map's blue channel as it is, never unpacked from 0..1, so slopes come out flatter.
float TBRBNormalZ(float2 n)
{
    return clamp(1.0 - dot(n, n), 0.0, 1.0);
}

// Skin is the odd one out: pores only go in the shine normal, the diffuse light stays smooth.
void TBRBNormals(float variation, float2 n, float nz, float2 d, float dz, float detail, float deNormal,
                 float3 T, float3 B, float3 N, out float3 nDiffuse, out float3 nDetail)
{
    float k = 1.0 - deNormal;
    float2 s = n + d * detail;
    float z = nz + dz * detail;
    if (variation > 0.5 && variation < 1.5)
    {
        nDiffuse = normalize(N * nz + (T * n.x + B * n.y) * k);
        nDetail  = normalize(N * z + T * s.x + B * s.y);
    }
    else
    {
        nDetail  = normalize(N * z + (T * s.x + B * s.y) * k);
        nDiffuse = nDetail;
    }
}

// Clothes are plain N.L. Skin and hair wrap the light round, red furthest and blue least.
float3 TBRBDiffuse(float variation, float ndl)
{
    if (variation < 0.5) return float3(1.0, 1.0, 1.0) * clamp(ndl, 0.0, 1.0);
    return clamp(ndl * float3(0.55, 0.60, 0.65) + float3(0.45, 0.40, 0.35), 0.0, 1.0);
}

// One full light: diffuse, shine and rim. The game runs three of these per character.
void TBRBLight(TBRBSurface s, float3 V, float3 L, float3 col,
               inout float3 diff, inout float3 spec, inout float3 rim)
{
    diff += TBRBDiffuse(s.variation, dot(s.nDiffuse, L)) * col;

    float  ndv = clamp(dot(s.nDetail, V), 0.0, 1.0);
    float  f = max(1.0 - ndv * ndv, 0.00001);
    float3 R = 2.0 * dot(s.nDetail, V) * s.nDetail - V;
    float  rdl = clamp(dot(R, L), 0.0, 1.0);
    float  p = max(s.power, 0.5);

    if (s.variation > 1.5)
    {
        float t = dot(R, s.strand);
        float sn = max(sqrt(clamp(1.0 - t * t, 0.0, 1.0)), 0.00001);
        spec += col * rdl * (s.specular * pow(sn, p) + s.specular2 * pow(sn, p * 0.075));
    }
    else
    {
        float ph = pow(max(rdl, 0.00001), p);
        if (s.variation > 0.5) ph *= f * f;
        spec += col * s.specular * ph;
    }

    float gate = s.rimAlways > 0.5 ? 1.0 : clamp(dot(-L, V), 0.0, 1.0);
    rim += col * gate * pow(f, max(s.rimPower, 0.5));
}

// Fill lights only add diffuse, as the game does with its lights 4 to 7.
void TBRBFill(TBRBSurface s, float3 L, float3 col, inout float3 diff)
{
    diff += TBRBDiffuse(s.variation, dot(s.nDiffuse, L)) * col;
}

// reflection = cube map x ambient light (variant 0x200002103f: drums). It sits under the rim multiply.
float3 TBRBCombine(TBRBSurface s, float3 ambient, float3 reflection, float3 diff, float3 spec, float3 rim)
{
    float3 lit = s.albedo * (diff + ambient) + reflection;
    float3 r = rim * s.rim * s.rim;
    if (s.variation < 0.5) return lit * (1.0 + 0.3 * r) + 0.7 * r + spec;
    if (s.variation < 1.5) return lit * (1.0 + r) + spec;
    return lit + r + spec;
}
#endif
