// The Beatles: Rock Band venues, lit the way the game lights them.
// A material carries its own light list (four at most, like the game's Environs), so it needs no Unity lights, no
// shadows and no lightmaps: one pass, however many lamps the venue has. Light positions are world positions, filled in
// by TBRB > Worlds > Refresh Lights after a set is moved.
Shader "TBRB/Set"
{
    Properties
    {
        _MainTex ("Picture", 2D) = "white" {}
        [Normal] _BumpMap ("Normal map", 2D) = "bump" {}
        _SpecMap ("Shine map (power in alpha)", 2D) = "white" {}
        _GlowMap ("Glow map", 2D) = "black" {}
        [NoScaleOffset] _Cube ("Reflection", Cube) = "black" {}
        [Toggle(_REFLECT)] _Reflect ("Reflects", Float) = 0
        _ReflectAmount ("Reflection strength (the game: 1)", Range(0, 6)) = 2.5
        _Shine ("Shine colour", Color) = (0,0,0,1)
        _Power ("Shine power", Float) = 10
        _Rim ("Rim colour", Color) = (0,0,0,1)
        _RimPower ("Rim power", Float) = 4
        [Toggle] _RimAlways ("Rim always shows", Float) = 0
        _DeNormal ("Flatten normal map", Float) = 0
        [Toggle(_LIT)] _Lit ("Uses its lights", Float) = 1
        [Toggle(_PIXEL)] _Pixel ("Lit per pixel", Float) = 1
        [Toggle(_BUMP)] _Bump ("Has a normal map", Float) = 0
        _Ambient ("Ambient", Color) = (0,0,0,1)
        _Bright ("Brightness", Range(0, 2)) = 1
        [HideInInspector] _P0 ("", Vector) = (0,0,0,-1) [HideInInspector] _P1 ("", Vector) = (0,0,0,-1)
        [HideInInspector] _P2 ("", Vector) = (0,0,0,-1) [HideInInspector] _P3 ("", Vector) = (0,0,0,-1)
        [HideInInspector] _C0 ("", Vector) = (0,0,0,1) [HideInInspector] _C1 ("", Vector) = (0,0,0,1)
        [HideInInspector] _C2 ("", Vector) = (0,0,0,1) [HideInInspector] _C3 ("", Vector) = (0,0,0,1)
        [HideInInspector] _D0 ("", Vector) = (0,-1,0,0) [HideInInspector] _D1 ("", Vector) = (0,-1,0,0)
        [HideInInspector] _D2 ("", Vector) = (0,-1,0,0) [HideInInspector] _D3 ("", Vector) = (0,-1,0,0)
        // the same lights in the venue's dark look, faded to by the world's _UdonTBRBDark (0 = lights on)
        [HideInInspector] _AmbientDark ("", Vector) = (0,0,0,1) [HideInInspector] _DarkTint ("", Vector) = (1,1,1,1)
        [HideInInspector] _K0 ("", Vector) = (0,0,0,1) [HideInInspector] _K1 ("", Vector) = (0,0,0,1)
        [HideInInspector] _K2 ("", Vector) = (0,0,0,1) [HideInInspector] _K3 ("", Vector) = (0,0,0,1)
        _ProjTex ("Projected picture", 2D) = "white" {}
        [HideInInspector] _ProjX ("", Vector) = (1,0,0,1) [HideInInspector] _ProjY ("", Vector) = (0,0,1,1)
        [HideInInspector] _Src ("", Float) = 1 [HideInInspector] _Dst ("", Float) = 0
        [HideInInspector] _ZWrite ("", Float) = 1 [Enum(Off,0,Front,1,Back,2)] _Cull ("Cull", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" "IgnoreProjector"="True" }
        Pass
        {
            Tags { "LightMode"="ForwardBase" }
            Blend [_Src] [_Dst]
            ZWrite [_ZWrite]
            Cull [_Cull]
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma shader_feature_local _LIT
            #pragma shader_feature_local _PIXEL
            #pragma shader_feature_local _BUMP
            #pragma shader_feature_local _REFLECT
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "TBRBCore.cginc"

            sampler2D _MainTex, _BumpMap, _SpecMap, _GlowMap, _ProjTex; float4 _MainTex_ST; samplerCUBE _Cube;
            float4 _P0, _P1, _P2, _P3, _C0, _C1, _C2, _C3, _D0, _D1, _D2, _D3, _ProjX, _ProjY, _K0, _K1, _K2, _K3, _AmbientDark, _DarkTint; float _UdonTBRBDark;
            float4 _Shine, _Rim, _Ambient; float _Power, _RimPower, _RimAlways, _DeNormal, _Bright, _ReflectAmount;

            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float4 tangent : TANGENT; float2 uv : TEXCOORD0; float4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f
            {
                float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float4 color : COLOR; float3 wpos : TEXCOORD1; float3 n : TEXCOORD2;
            #if defined(_LIT) && defined(_BUMP) && defined(_PIXEL)
                float4 t : TEXCOORD3;
            #endif
            #if defined(_LIT) && !defined(_PIXEL)
                float3 diff : TEXCOORD4; float3 spec : TEXCOORD5; float3 rim : TEXCOORD6;
            #endif
                UNITY_VERTEX_OUTPUT_STEREO
            };

            // one of the game's lights: P = place and kind (-1 none, 0 / 2 point, 1 straight, 3 projected), C = colour and
            // range, D = direction and where it starts to fade. Projected: _ProjX/_ProjY = its axes, and the cone's two radii
            void One(TBRBSurface s, float3 p, float3 V, float4 P, float4 C, float4 D, bool pixel, inout float3 diff, inout float3 spec, inout float3 rim)
            {
                if (P.w < -0.5) return;
                float3 L = -D.xyz, col = C.rgb, to = P.xyz - p; float d = length(to);
                if (P.w < 0.5 || (P.w > 1.5 && P.w < 2.5)) L = to / max(d, 1e-4);
                if (P.w < 0.5 || P.w > 1.5) col *= saturate((C.w - d) / max(C.w - D.w, 0.0254));
                if (P.w > 2.5)
                {
                    float far = dot(-to, D.xyz); float r = max(lerp(_ProjX.w, _ProjY.w, far / C.w), 1e-3);
                    float2 uv = float2(dot(-to, _ProjX.xyz), dot(-to, _ProjY.xyz)) / r;
                    col *= pixel ? tex2Dlod(_ProjTex, float4(uv * 0.5 + 0.5, 0, 0)).rgb : 1.0;
                    col *= step(0.0, far) * step(max(abs(uv.x), abs(uv.y)), 1.0);
                    L = to / max(d, 1e-4);
                }
                TBRBLight(s, V, L, col, diff, spec, rim);
            }
            void All(TBRBSurface s, float3 p, float3 V, bool pixel, out float3 diff, out float3 spec, out float3 rim)
            {
                diff = 0; spec = 0; rim = 0;
                One(s, p, V, _P0, lerp(_C0, _K0, _UdonTBRBDark), _D0, pixel, diff, spec, rim); One(s, p, V, _P1, lerp(_C1, _K1, _UdonTBRBDark), _D1, pixel, diff, spec, rim);
                One(s, p, V, _P2, lerp(_C2, _K2, _UdonTBRBDark), _D2, pixel, diff, spec, rim); One(s, p, V, _P3, lerp(_C3, _K3, _UdonTBRBDark), _D3, pixel, diff, spec, rim);
            }
            TBRBSurface Surface(float3 n)
            {
                TBRBSurface s; UNITY_INITIALIZE_OUTPUT(TBRBSurface, s);
                s.albedo = 1; s.specular = _Shine.rgb; s.power = _Power; s.rim = _Rim.rgb; s.rimPower = _RimPower; s.rimAlways = _RimAlways;
                s.nDiffuse = s.nDetail = n; s.strand = float3(0, 1, 0); s.variation = 0;
                return s;
            }

            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.wpos = mul(unity_ObjectToWorld, v.vertex).xyz; o.pos = UnityWorldToClipPos(o.wpos);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex); o.color = v.color; o.n = UnityObjectToWorldNormal(v.normal);
            #if defined(_LIT) && defined(_BUMP) && defined(_PIXEL)
                o.t = float4(UnityObjectToWorldDir(v.tangent.xyz), v.tangent.w * unity_WorldTransformParams.w);
            #endif
            #if defined(_LIT) && !defined(_PIXEL)
                All(Surface(normalize(o.n)), o.wpos, normalize(_WorldSpaceCameraPos - o.wpos), false, o.diff, o.spec, o.rim);
            #endif
                return o;
            }

            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float4 c = tex2D(_MainTex, i.uv) * i.color;                    // every colour here is a display colour, as in the game
            #if defined(_LIT)
                float3 diff, spec, rim, refl = 0, amb = lerp(_Ambient.rgb, _AmbientDark.rgb, _UdonTBRBDark), N = normalize(i.n); float4 sm = tex2D(_SpecMap, i.uv);
                #if defined(_PIXEL)
                    float3 V = normalize(_WorldSpaceCameraPos - i.wpos);
                    #if defined(_BUMP)
                        float2 b = UnpackNormal(tex2D(_BumpMap, i.uv)).xy; float3 T = normalize(i.t.xyz), B = cross(N, T) * i.t.w, nd, ns;
                        TBRBNormals(0, b, TBRBNormalZ(b), 0, 0, 0, _DeNormal, T, B, N, nd, ns); N = nd;
                    #endif
                    TBRBSurface s = Surface(N); s.specular *= sm.rgb; s.power *= sm.a;
                    All(s, i.wpos, V, true, diff, spec, rim);
                    #if defined(_REFLECT)
                        refl = LinearToGammaSpace(texCUBE(_Cube, reflect(-V, N)).rgb) * amb * _ReflectAmount;       // the game's: the picture times the ambient light
                    #endif
                #else
                    TBRBSurface s = Surface(N); diff = i.diff; spec = i.spec * sm.rgb; rim = i.rim;
                #endif
                s.albedo = c.rgb;
                c.rgb = TBRBCombine(s, amb, refl, diff, spec, rim);
            #endif
                c.rgb *= lerp(1, _DarkTint.rgb, _UdonTBRBDark);
                c.rgb = saturate((c.rgb + tex2D(_GlowMap, i.uv).rgb) * _Bright);
                return float4(GammaToLinearSpace(c.rgb), c.a);
            }
            ENDCG
        }
    }
}
