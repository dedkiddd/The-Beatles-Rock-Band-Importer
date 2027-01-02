// The Beatles: Rock Band character shader for Unity 2022.3 built-in / VRChat (PC).
// The lighting maths lives in TBRBCore.cginc. This file only feeds it Unity's lights.
Shader "TBRB/Character"
{
    Properties
    {
        [Enum(Clothes,0,Skin,1,Hair,2)] _Variation ("Shader Variation", Float) = 0
        [TBRBConsole] _Console ("Console Look", Float) = 0
        _Soften ("PS3 Softness", Range(0,2)) = 0.6
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull", Float) = 2

        [Header(Diffuse)]
        _MainTex ("Diffuse", 2D) = "white" {}
        _Color ("Colour", Color) = (1,1,1,1)
        [Toggle] _AlphaCut ("Alpha Cut", Float) = 0
        _Cutoff ("Alpha Threshold", Range(0,1)) = 0.5


        [Header(Fur made by the export)]
        [Toggle] _Fur ("Fur (needs the export's fur layers)", Float) = 0
        _FurShape ("Length, Curvature, Bunch Out, Falloff", Vector) = (2,2,1,0.5)
        _FurMotion ("Max Stretch, Max Slide, Gravity, Layers", Vector) = (1,1,1,8)
        _FurRoots ("Roots Tint", Color) = (1,1,1,1)
        _FurEnds ("Ends Tint", Color) = (1,1,1,1)

        [Header(Normals)]
        _BumpMap ("Normal Map", 2D) = "bump" {}
        _DeNormal ("De-Normal (flattens)", Range(0,1)) = 0
        _DetailMap ("Detail Normal Map", 2D) = "bump" {}
        _DetailTiling ("Detail Tiling", Float) = 1
        _DetailStrength ("Detail Strength", Float) = 0

        [Header(Specular)]
        _SpecMap ("Specular Map (alpha = power)", 2D) = "white" {}
        _SpecRGB ("Specular Colour", Color) = (0,0,0,1)
        _SpecPower ("Specular Power", Float) = 10
        _Spec2RGB ("Hair 2nd Highlight Colour", Color) = (0,0,0,1)

        [Header(Rim)]
        _RimRGB ("Rim Colour", Color) = (0.35,0.35,0.35,1)
        _RimPower ("Rim Power", Float) = 4
        [Toggle] _RimAlways ("Rim Always Show", Float) = 0

        [Header(Eyes)]
        _EyeTex ("Eye Reflection", 2D) = "black" {}
        _EyeReflect ("Eye Reflection Amount", Range(0,1)) = 0

        [Header(Reflection)]
        _Cube ("Reflection Cube Map", Cube) = "black" {}
        _CubeAmount ("Reflection Amount", Range(0,2)) = 0
        _CubeAmbient ("Reflection Minimum Light", Color) = (0.357,0.357,0.357,1)

        [Header(Blending)]
        [Enum(UnityEngine.Rendering.BlendMode)] _SrcBlend ("Source Blend", Float) = 1
        [Enum(UnityEngine.Rendering.BlendMode)] _DstBlend ("Destination Blend", Float) = 0
        [Toggle] _ZWrite ("Z Write", Float) = 1

        [Header(Lighting)]
        _Stage ("World Lights to Stage Lights", Range(0,1)) = 0
        _StageKey ("Stage Key Colour", Color) = (0.8157,0.7255,0.6235,1)
        _StageKeyDir ("Stage Key Direction", Vector) = (0.4147,0.2566,0.8730,0)
        _StageFill ("Stage Fill Colour", Color) = (0.4588,0.2863,0.6706,1)
        _StageFillDir ("Stage Fill Direction", Vector) = (-0.7179,0.2903,0.6328,0)
        _StageAmbient ("Stage Ambient", Color) = (0,0,0,1)
        _StageDim ("Stage Lights Follow World Brightness", Range(0,1)) = 1
        _MinLight ("Minimum Brightness", Range(0,1)) = 0.05
        _MaxLight ("Light Limit", Range(0.5,4)) = 1.5
    }

    CGINCLUDE
    #include "UnityCG.cginc"
    #include "Lighting.cginc"
    #include "AutoLight.cginc"
    #include "TBRBCore.cginc"

    sampler2D _MainTex, _BumpMap, _DetailMap, _SpecMap, _EyeTex;
    samplerCUBE _Cube;
    float4 _CubeAmbient;
    float _CubeAmount, _DstBlend, _Console, _Soften;
    float4 _MainTex_ST, _Color, _StageKeyDir, _StageFillDir;
    float4 _SpecRGB, _Spec2RGB, _RimRGB, _StageKey, _StageFill, _StageAmbient;
    float _Variation, _AlphaCut, _Cutoff, _DeNormal, _DetailTiling, _DetailStrength, _SpecPower;
    float4 _FurShape, _FurMotion, _FurRoots, _FurEnds;
    float _Fur, _RimPower, _RimAlways, _EyeReflect, _Stage, _StageDim, _MinLight, _MaxLight;

    struct appdata
    {
        float4 vertex : POSITION;
        float3 normal : NORMAL;
        float4 tangent : TANGENT;
        float2 uv : TEXCOORD0;
        float2 fur : TEXCOORD1;                 // which layer of fur: x = 0 innermost .. 1 outermost, y = number / layers
        UNITY_VERTEX_INPUT_INSTANCE_ID
    };

    // The game's fur, from its own shader: each layer sits further out along the normal, and gravity drags it down along
    // the surface, more so towards the tips. Lengths are inches. wn: world normal, size: how big the avatar is scaled
    float3 FurOffset (float3 wn, float2 layer, float size)
    {
        float f = layer.x, slide = _FurMotion.y * pow(max(f, 1e-5), _FurShape.y), stretch = _FurMotion.x * f, g = _FurMotion.z;
        float len = f > 0.0 ? _FurShape.x * pow(f, 1.0 - 0.7 * _FurShape.z) : _FurShape.x / _FurMotion.w;
        float3 down = wn * wn.y - float3(0, 1, 0);
        float3 o = wn * len + down * rsqrt(max(dot(down, down), 1e-6)) * min(slide, max(g * slide, 0.0));
        o.y -= max(-wn.y, 0.0) * min(stretch, max(g * stretch, 0.0));
        return o * 0.0254 * size;
    }

    // how much of a strand is left at this layer: the texture's alpha says how high it reaches
    float FurAlpha (float a, float2 layer)
    {
        float at = pow(layer.y, 1.0 + 2.0 * _FurShape.w);
        return layer.y > 0.0 ? saturate((a - at) / (1.0 - at)) * lerp(_FurRoots.a, _FurEnds.a, layer.x) : 1.0;
    }

    // Skinning scales the normals along with the avatar
    float FurSize (float3 n) { return length(mul((float3x3)unity_ObjectToWorld, n)); }

    #ifndef UNITY_PASS_SHADOWCASTER
    struct v2f
    {
        float4 pos : SV_POSITION;
        float4 uv : TEXCOORD0;                  // zw: fur layer
        float3 wpos : TEXCOORD1;
        float3 wnormal : TEXCOORD2;
        float4 wtangent : TEXCOORD3;
        float4 vlight : TEXCOORD4;
        UNITY_SHADOW_COORDS(5)
        UNITY_FOG_COORDS(6)
        UNITY_VERTEX_INPUT_INSTANCE_ID
        UNITY_VERTEX_OUTPUT_STEREO
    };

    v2f vert (appdata v)
    {
        v2f o;
        UNITY_INITIALIZE_OUTPUT(v2f, o);
        UNITY_SETUP_INSTANCE_ID(v);
        UNITY_TRANSFER_INSTANCE_ID(v, o);
        UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
        o.wpos = mul(unity_ObjectToWorld, v.vertex).xyz;
        o.wnormal = UnityObjectToWorldNormal(v.normal);
        if (_Fur > 0.5) { o.wpos += FurOffset(o.wnormal, v.fur, FurSize(v.normal)); v.vertex = mul(unity_WorldToObject, float4(o.wpos, 1)); }
        o.pos = UnityObjectToClipPos(v.vertex);
        o.uv = float4(TRANSFORM_TEX(v.uv, _MainTex), v.fur);
        o.wtangent = float4(UnityObjectToWorldDir(v.tangent.xyz), v.tangent.w * unity_WorldTransformParams.w);
        #if defined(VERTEXLIGHT_ON)
            float4 dx = unity_4LightPosX0 - o.wpos.x;
            float4 dy = unity_4LightPosY0 - o.wpos.y;
            float4 dz = unity_4LightPosZ0 - o.wpos.z;
            float4 d2 = max(dx * dx + dy * dy + dz * dz, 0.000001);
            float4 a = 1.0 / (1.0 + d2 * unity_4LightAtten0);
            float4 edge = saturate(1.0 - d2 * unity_4LightAtten0 / 25.0);
            o.vlight = a * edge * edge;
        #endif
        UNITY_TRANSFER_SHADOW(o, v.uv);
        UNITY_TRANSFER_FOG(o, o.pos);
        return o;
    }

    float3 ToGame (float3 c)   { return LinearToGammaSpace(max(c, 0.0)); }
    float3 FromGame (float3 c) { return GammaToLinearSpace(max(c, 0.0)); }
    float  Brightest (float3 c) { return max(c.r, max(c.g, c.b)); }
    float3 Limit (float3 c)    { return c * min(1.0, _MaxLight / max(Brightest(c), 0.0001)); }

    float3 ProbeDir (float3 d) { return dot(d, d) > 0.0000001 ? normalize(d) : float3(0, 1, 0); }

    float3 HeadPos ()
    {
        #if defined(USING_STEREO_MATRICES)
            return (unity_StereoWorldSpaceCameraPos[0] + unity_StereoWorldSpaceCameraPos[1]) * 0.5;
        #else
            return _WorldSpaceCameraPos;
        #endif
    }

    // The PS3 blends four neighbouring pixels over the finished picture. An avatar can't touch the whole
    // screen, so its textures are read slightly blurrier instead.
    float4 Tap (sampler2D t, float2 uv) { return tex2Dbias(t, float4(uv, 0, _Console * _Soften)); }

    // Xbox maps are Unity normal maps. PS3 maps are plain linear textures: x and y unpacked, z used raw.
    float3 ReadNormal (sampler2D t, float2 uv)
    {
        float4 c = Tap(t, uv);
        if (_Console > 0.5) return float3(c.xy * 2.0 - 1.0, c.z);
        float2 n = UnpackNormal(c).xy;
        return float3(n, TBRBNormalZ(n));
    }

    TBRBSurface Surface (v2f i, out float3 V, out float3 N, out float alpha)
    {
        float4 tex = Tap(_MainTex, i.uv.xy);
        alpha = _DstBlend < 0.5 ? 1.0 : tex.a * _Color.a;
        if (_Fur > 0.5) { alpha = FurAlpha(tex.a, i.uv.zw); clip(alpha - 0.02); }
        if (_AlphaCut > 0.5) clip(tex.a * _Color.a - _Cutoff);
        N = normalize(i.wnormal);
        float3 T = normalize(i.wtangent.xyz);
        float3 B = cross(N, T) * i.wtangent.w;
        V = normalize(_WorldSpaceCameraPos - i.wpos);
        float4 sm = Tap(_SpecMap, i.uv.xy);
        sm.rgb = ToGame(sm.rgb);

        TBRBSurface s;
        s.variation = _Variation;
        s.albedo = ToGame(tex.rgb) * ToGame(_Color.rgb);
        s.specular = sm.rgb * ToGame(_SpecRGB.rgb);
        s.power = sm.a * _SpecPower;
        s.specular2 = sm.rgb * ToGame(_Spec2RGB.rgb);
        s.rim = ToGame(_RimRGB.rgb);
        s.rimPower = _RimPower;
        s.rimAlways = _RimAlways;
        s.strand = B;
        float3 n = ReadNormal(_BumpMap, i.uv.xy);
        float3 d = ReadNormal(_DetailMap, i.uv.xy * _DetailTiling);
        TBRBNormals(s.variation, n.xy, n.z, d.xy, d.z, _DetailStrength, _DeNormal, T, B, N, s.nDiffuse, s.nDetail);
        if (_Fur > 0.5)                         // the game's fur is only softly lit: no shine, no rim, no normal map
        {
            s.variation = 0; s.specular = 0; s.specular2 = 0; s.rim = 0; s.nDiffuse = N; s.nDetail = N;
            s.albedo *= lerp(ToGame(_FurRoots.rgb), ToGame(_FurEnds.rgb), i.uv.z);
        }
        return s;
    }
    #endif
    ENDCG

    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" "VRCFallback"="Standard" }
        Cull [_Cull]

        Pass
        {
            Tags { "LightMode"="ForwardBase" }
            Blend [_SrcBlend] [_DstBlend]
            ZWrite [_ZWrite]
            CGPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fwdbase
            #pragma multi_compile_fog
            #pragma multi_compile_instancing

            float4 frag (v2f i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(UNITY_STEREO_MULTIVIEW_ENABLED)
                unity_StereoEyeIndex = i.stereoTargetEyeIndex > 0.5 ? 1 : 0;       // a Quest: Unity chops .9999 to the wrong eye and -.0001 to garbage, which is static wherever a pixel asks where the eye is
            #endif
                float3 V, N;
                float alpha;
                TBRBSurface s = Surface(i, V, N, alpha);
                float3 dif = 0, spe = 0, rim = 0;

                // The world's lights: sun, then the strongest direction in the light probes.
                UNITY_LIGHT_ATTENUATION(atten, i, i.wpos);
                float3 sun = Limit(ToGame(_LightColor0.rgb * atten));
                float3 sunDir = dot(_WorldSpaceLightPos0.xyz, _WorldSpaceLightPos0.xyz) > 0.0001
                    ? normalize(_WorldSpaceLightPos0.xyz) : float3(0, 1, 0);
                // Each colour of the probes has a direction of its own: warm light from one side and cool light from the other is common (Shea Stadium)
                float3 pr = ProbeDir(unity_SHAr.xyz), pg = ProbeDir(unity_SHAg.xyz), pb = ProbeDir(unity_SHAb.xyz);
                float3 hi = Limit(ToGame(float3(ShadeSH9(float4(pr, 1)).r, ShadeSH9(float4(pg, 1)).g, ShadeSH9(float4(pb, 1)).b)));
                float3 lo = min(hi, Limit(ToGame(float3(ShadeSH9(float4(-pr, 1)).r, ShadeSH9(float4(-pg, 1)).g, ShadeSH9(float4(-pb, 1)).b))));
                float world = 1.0 - _Stage;
                float bright = saturate(max(Brightest(sun), Brightest(hi)));

                if (world > 0.001)
                {
                    TBRBLight(s, V, sunDir, sun * world, dif, spe, rim);
                    float3 p = (hi - lo) * world;
                    TBRBLight(s, V, pr, float3(p.r, 0, 0), dif, spe, rim);
                    TBRBLight(s, V, pg, float3(0, p.g, 0), dif, spe, rim);
                    TBRBLight(s, V, pb, float3(0, 0, p.b), dif, spe, rim);
                    // and what those three leave out: a second light of the same colour from somewhere else
                    float3 all = Limit(ToGame(ShadeSH9(float4(s.nDiffuse, 1)))) * world;
                    dif = max(dif + all - lo * world - p * saturate(float3(dot(s.nDiffuse, pr), dot(s.nDiffuse, pg), dot(s.nDiffuse, pb))), 0);
                    for (int k = 0; k < 4; k++)
                    {
                        float3 to = float3(unity_4LightPosX0[k], unity_4LightPosY0[k], unity_4LightPosZ0[k]) - i.wpos;
                        float3 c = Limit(ToGame(unity_LightColor[k].rgb * i.vlight[k]));
                        TBRBFill(s, to / max(length(to), 0.0001), c * world, dif);
                    }
                }

                // The game's own stage lights for John, kept in front of him from wherever you look.
                float3 F = HeadPos() - unity_ObjectToWorld._m03_m13_m23;
                F.y = 0;
                F = dot(F, F) > 0.0001 ? normalize(F) : float3(0, 0, 1);
                float3 X = cross(float3(0, 1, 0), F);
                float3 kd = normalize(_StageKeyDir.xyz), fd = normalize(_StageFillDir.xyz);
                float dim = _Stage * lerp(1.0, max(bright, _MinLight), _StageDim);
                TBRBLight(s, V, X * kd.x + float3(0, kd.y, 0) + F * kd.z, ToGame(_StageKey.rgb) * dim, dif, spe, rim);
                TBRBLight(s, V, X * fd.x + float3(0, fd.y, 0) + F * fd.z, ToGame(_StageFill.rgb) * dim, dif, spe, rim);

                float3 amb = max(lo, _MinLight) * world + ToGame(_StageAmbient.rgb) * dim;
                float3 refl = 0;
                if (_CubeAmount > 0.001)
                {
                    float3 light = max(amb, ToGame(_CubeAmbient.rgb) * max(bright, _MinLight));
                    refl = ToGame(texCUBE(_Cube, reflect(-V, s.nDetail)).rgb) * light * _CubeAmount;
                }
                float3 col = TBRBCombine(s, amb, refl, dif, spe, rim);

                if (_EyeReflect > 0.001)
                {
                    float3 R = reflect(-V, N);
                    float3 up = normalize(float3(0, 1, 0) - V * V.y);
                    float3 rt = cross(V, up);
                    float4 e = tex2D(_EyeTex, float2(dot(R, rt), dot(R, up)) * 0.5 + 0.5);
                    col += ToGame(e.rgb) * e.a * _EyeReflect * lerp(1.0, max(bright, _MinLight), _StageDim);
                }

                float4 result = float4(FromGame(col), alpha);
                UNITY_APPLY_FOG(i.fogCoord, result);
                return result;
            }
            ENDCG
        }

        Pass
        {
            Tags { "LightMode"="ForwardAdd" }
            Blend [_SrcBlend] One
            ZWrite Off
            CGPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fwdadd_fullshadows
            #pragma multi_compile_fog
            #pragma multi_compile_instancing

            float4 frag (v2f i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(UNITY_STEREO_MULTIVIEW_ENABLED)
                unity_StereoEyeIndex = i.stereoTargetEyeIndex > 0.5 ? 1 : 0;       // a Quest: Unity chops .9999 to the wrong eye and -.0001 to garbage, which is static wherever a pixel asks where the eye is
            #endif
                float3 V, N;
                float alpha;
                TBRBSurface s = Surface(i, V, N, alpha);
                float3 dif = 0, spe = 0, rim = 0;
                UNITY_LIGHT_ATTENUATION(atten, i, i.wpos);
                float3 c = Limit(ToGame(_LightColor0.rgb * atten)) * (1.0 - _Stage);
                TBRBLight(s, V, normalize(UnityWorldSpaceLightDir(i.wpos)), c, dif, spe, rim);
                float4 result = float4(FromGame(TBRBCombine(s, float3(0, 0, 0), float3(0, 0, 0), dif, spe, rim)), alpha);
                UNITY_APPLY_FOG_COLOR(i.fogCoord, result, float4(0, 0, 0, 0));
                return result;
            }
            ENDCG
        }

        Pass
        {
            Tags { "LightMode"="ShadowCaster" }
            CGPROGRAM
            #pragma target 3.5
            #pragma vertex vs
            #pragma fragment fs
            #pragma multi_compile_shadowcaster
            #pragma multi_compile_instancing

            struct sv { V2F_SHADOW_CASTER; float4 uv : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };

            sv vs (appdata v)
            {
                sv o;
                UNITY_INITIALIZE_OUTPUT(sv, o);
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                if (_Fur > 0.5) v.vertex = mul(unity_WorldToObject, mul(unity_ObjectToWorld, v.vertex) + float4(FurOffset(UnityObjectToWorldNormal(v.normal), v.fur, FurSize(v.normal)), 0));
                TRANSFER_SHADOW_CASTER_NORMALOFFSET(o)
                o.uv = float4(TRANSFORM_TEX(v.uv, _MainTex), v.fur);
                return o;
            }

            float4 fs (sv i) : SV_Target
            {
                float a = tex2D(_MainTex, i.uv.xy).a;
                if (_Fur > 0.5) clip(FurAlpha(a, i.uv.zw) - 0.4);
                if (_AlphaCut > 0.5) clip(a * _Color.a - _Cutoff);
                SHADOW_CASTER_FRAGMENT(i)
            }
            ENDCG
        }
    }
    FallBack "Standard"
}
