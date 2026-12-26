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

        [Toggle] _Fur ("Fur (needs the export's fur layers)", Float) = 0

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
    float _Fur, _RimPower, _RimAlways, _EyeReflect, _Stage, _StageDim, _MinLight, _MaxLight;

    struct appdata
    {
        float4 vertex : POSITION;
        float3 normal : NORMAL;
        float4 tangent : TANGENT;
        float2 uv : TEXCOORD0;
        float2 fur : TEXCOORD1;                 // x: how far up the strands this layer is, 0 = skin
        UNITY_VERTEX_INPUT_INSTANCE_ID
    };

    // a strand reaches as high as the texture's alpha says
    void Strands (float a, float height) { if (_Fur > 0.5 && height > 0.001) clip(a - height - 0.05); }

    #ifndef UNITY_PASS_SHADOWCASTER
    struct v2f
    {
        float4 pos : SV_POSITION;
        float3 uv : TEXCOORD0;                  // z: fur height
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
        o.pos = UnityObjectToClipPos(v.vertex);
        o.uv = float3(TRANSFORM_TEX(v.uv, _MainTex), v.fur.x);
        o.wpos = mul(unity_ObjectToWorld, v.vertex).xyz;
        o.wnormal = UnityObjectToWorldNormal(v.normal);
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
        Strands(tex.a, i.uv.z);
        alpha = _DstBlend < 0.5 ? 1.0 : tex.a * _Color.a;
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
                float3 V, N;
                float alpha;
                TBRBSurface s = Surface(i, V, N, alpha);
                float3 dif = 0, spe = 0, rim = 0;

                // The world's lights: sun, then the strongest direction in the light probes.
                UNITY_LIGHT_ATTENUATION(atten, i, i.wpos);
                float3 sun = Limit(ToGame(_LightColor0.rgb * atten));
                float3 sunDir = dot(_WorldSpaceLightPos0.xyz, _WorldSpaceLightPos0.xyz) > 0.0001
                    ? normalize(_WorldSpaceLightPos0.xyz) : float3(0, 1, 0);
                float3 probe = unity_SHAr.xyz + unity_SHAg.xyz + unity_SHAb.xyz;
                float3 probeDir = dot(probe, probe) > 0.000001 ? normalize(probe) : float3(0, 1, 0);
                float3 hi = Limit(ToGame(ShadeSH9(float4(probeDir, 1))));
                float3 lo = min(hi, Limit(ToGame(ShadeSH9(float4(-probeDir, 1)))));
                float world = 1.0 - _Stage;
                float bright = saturate(max(Brightest(sun), Brightest(hi)));

                if (world > 0.001)
                {
                    TBRBLight(s, V, sunDir, sun * world, dif, spe, rim);
                    TBRBLight(s, V, probeDir, (hi - lo) * world, dif, spe, rim);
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

            struct sv { V2F_SHADOW_CASTER; float3 uv : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };

            sv vs (appdata v)
            {
                sv o;
                UNITY_INITIALIZE_OUTPUT(sv, o);
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                TRANSFER_SHADOW_CASTER_NORMALOFFSET(o)
                o.uv = float3(TRANSFORM_TEX(v.uv, _MainTex), v.fur.x);
                return o;
            }

            float4 fs (sv i) : SV_Target
            {
                float a = tex2D(_MainTex, i.uv.xy).a;
                Strands(a, i.uv.z);
                if (_AlphaCut > 0.5) clip(a * _Color.a - _Cutoff);
                SHADOW_CASTER_FRAGMENT(i)
            }
            ENDCG
        }
    }
    FallBack "Standard"
}
