// The theatre, lit the way the game lights it (see TBRB/Set): each material names up to five lamps, and what they do now comes from the look that's on
Shader "Fox/Set"
{
    Properties
    {
        _MainTex ("Picture", 2D) = "white" {} [Normal] _BumpMap ("Normal map", 2D) = "bump" {} _SpecMap ("Shine map (power in alpha)", 2D) = "white" {} _GlowMap ("Glow map", 2D) = "black" {}
        _Shine ("Shine colour", Vector) = (0,0,0,1) _Power ("Shine power", Float) = 10 _Rim ("Rim colour", Vector) = (0,0,0,1) _RimPower ("Rim power", Float) = 4 _RimAlways ("Rim always shows", Float) = 0 _DeNormal ("Flatten normal map", Float) = 0
        _Bright ("Brightness", Range(0, 4)) = 1 _Ambient ("Light from all around", Vector) = (0,0,0,0) _GlowTint ("Glow colour", Vector) = (1,1,1,0)
        _Floor ("Light on floors, so you see where you walk", Vector) = (0,0,0,0) _Gap ("Opening: half width, from z, half width, from z", Vector) = (0,0,0,999) _Grey ("Colour taken out of the picture, and how bright it is then", Vector) = (0,1,0,0)
        [Toggle(_LIT)] _Lit ("Uses the lamps", Float) = 1 [Toggle(_BUMP)] _Bump ("Has a normal map", Float) = 0 [Toggle(_CUT)] _Cut ("Has holes", Float) = 0 _CutAt ("Cut at", Range(0, 1)) = 0.5
        [HideInInspector] _L0 ("Lamps", Vector) = (-1,-1,-1,-1) [HideInInspector] _L1 ("Fifth lamp", Float) = -1
        [NoScaleOffset] _Spot ("The floor spots' picture", 2D) = "white" {} [NoScaleOffset] _Now ("", 2D) = "black" {} [NoScaleOffset] _Table ("", 2D) = "black" {} _Row0 ("Look in the editor", Float) = 0 [HideInInspector] _Spots ("", Float) = 94
        [HideInInspector] _Src ("", Float) = 1 [HideInInspector] _Dst ("", Float) = 0 [HideInInspector] _ZWrite ("", Float) = 1 [HideInInspector] _Bias ("", Float) = 0 [HideInInspector] _Kind ("", Float) = 0 [Enum(Off,0,Front,1,Back,2)] _Cull ("Cull", Float) = 2 [HideInInspector] _A2C ("", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" "IgnoreProjector"="True" }
        Pass
        {
            Tags { "LightMode"="ForwardBase" } Blend [_Src] [_Dst] ZWrite [_ZWrite] Offset [_Bias], [_Bias] Cull [_Cull] AlphaToMask [_A2C]
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma shader_feature_local _LIT
            #pragma shader_feature_local _BUMP
            #pragma shader_feature_local _CUT
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "FoxCore.cginc"
            #include "FoxLook.cginc"
            #if defined(SHADER_API_MOBILE)
                #define CORNER 1          // Quest and phones: light worked out at the corners
            #else
                #define CORNER 0
            #endif
            sampler2D _MainTex, _BumpMap, _SpecMap, _GlowMap, _Spot; float4 _MainTex_ST, _Shine, _Rim, _Ambient, _GlowTint, _L0, _Floor, _Gap, _Grey; float _Power, _RimPower, _RimAlways, _DeNormal, _Bright, _L1, _CutAt, _Kind;
            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float4 tangent : TANGENT; float2 uv : TEXCOORD0; float4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f
            {
                float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float4 color : COLOR; float3 wpos : TEXCOORD1; float3 n : TEXCOORD2;
            #if defined(_LIT) && CORNER
                float3 diff : TEXCOORD4; float3 spec : TEXCOORD5; float3 rim : TEXCOORD6;
            #elif defined(_LIT) && defined(_BUMP)
                float4 t : TEXCOORD3;
            #endif
                UNITY_VERTEX_OUTPUT_STEREO
            };
            TBRBSurface Surface(float3 n)
            {
                TBRBSurface s; UNITY_INITIALIZE_OUTPUT(TBRBSurface, s); s.albedo = 1; s.specular = _Shine.rgb; s.power = _Power; s.rim = _Rim.rgb; s.rimPower = _RimPower; s.rimAlways = _RimAlways; s.nDiffuse = s.nDetail = n; s.strand = float3(0, 1, 0); return s;
            }
            void One(TBRBSurface s, float3 p, float3 V, float which, inout float3 diff, inout float3 spec, inout float3 rim)
            {
                if (which < -0.5) return; float4 P, C, D; FoxLamp((int)(which + 0.5), P, C, D); float3 to = P.xyz - p, L = -D.xyz, col = C.rgb; float d = length(to);
                if (C.w < 0.5 || C.w > 1.5) { L = to / max(d, 1e-4); col *= saturate(1 - d / max(P.w, 0.01)); col *= 1 + _UdonFoxHouse.x; }
                if (C.w > 2.5)
                {
                    // a round spot on the floor, from the game's picture of one. It doesn't fade on its way
                    float along = dot(-to, D.xyz), r = lerp(0.1, D.w, along / P.w); float3 x = normalize(cross(D.xyz, float3(0, 0.01, 1))), y = cross(x, D.xyz); float2 uv = float2(dot(-to, x), dot(-to, y)) / max(r, 1e-3);
                    col = C.rgb * (1 - _UdonFoxHouse.z) * step(0, along) * step(max(abs(uv.x), abs(uv.y)), 1);
                #if !CORNER
                    col *= tex2Dlod(_Spot, float4(uv * 0.5 + 0.5, 0, 0)).rgb;
                #else
                    col = 0;
                #endif
                }
                TBRBLight(s, V, L, col, diff, spec, rim);
            }
            void All(TBRBSurface s, float3 p, float3 V, out float3 diff, out float3 spec, out float3 rim)
            {
                diff = spec = rim = 0; One(s, p, V, _L0.x, diff, spec, rim); One(s, p, V, _L0.y, diff, spec, rim);
                [branch] if (_L0.z > -0.5) { One(s, p, V, _L0.z, diff, spec, rim); One(s, p, V, _L0.w, diff, spec, rim); One(s, p, V, _L1, diff, spec, rim); }
            }
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.wpos = mul(unity_ObjectToWorld, v.vertex).xyz; o.pos = UnityWorldToClipPos(o.wpos); o.uv = TRANSFORM_TEX(v.uv, _MainTex); o.color = v.color; o.n = UnityObjectToWorldNormal(v.normal);
            #if defined(_LIT) && CORNER
                All(Surface(normalize(o.n)), o.wpos, normalize(_WorldSpaceCameraPos - o.wpos), o.diff, o.spec, o.rim);
            #elif defined(_LIT) && defined(_BUMP)
                o.t = float4(UnityObjectToWorldDir(v.tangent.xyz), v.tangent.w * unity_WorldTransformParams.w);
            #endif
                return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i); float4 c = tex2D(_MainTex, i.uv) * i.color; if (_Grey.x > 0) c.rgb = lerp(c.rgb, max(c.r, max(c.g, c.b)) * _Grey.y, _Grey.x);      // every colour here is a display colour, as in the game
            #if defined(_CUT)
                clip(abs(i.wpos.x) - (i.wpos.z > _Gap.w ? _Gap.z : i.wpos.z > _Gap.y ? _Gap.x : 0)); c.a = saturate((c.a - _CutAt) / max(fwidth(c.a), 0.001) + 0.5); clip(c.a - 0.1);
            #endif
            #if defined(_LIT)
                float3 diff, spec, rim, N = normalize(i.n); float4 sm = tex2D(_SpecMap, i.uv);
                #if CORNER
                    diff = i.diff; spec = i.spec * sm.rgb; rim = i.rim; TBRBSurface s = Surface(N);
                #else
                    float3 V = normalize(_WorldSpaceCameraPos - i.wpos);
                    #if defined(_BUMP)
                        float2 b = UnpackNormal(tex2D(_BumpMap, i.uv)).xy; float3 T = normalize(i.t.xyz), B = cross(N, T) * i.t.w, nd, ns; TBRBNormals(0, b, TBRBNormalZ(b), 0, 0, 0, _DeNormal, T, B, N, nd, ns); N = nd;
                    #endif
                    TBRBSurface s = Surface(N); s.specular *= sm.rgb; s.power *= sm.a; All(s, i.wpos, V, diff, spec, rim);
                #endif
                s.albedo = c.rgb; c.rgb = TBRBCombine(s, _Ambient.rgb + _UdonFoxHouse.y * float3(1, 0.86, 0.7) + _Floor.rgb * saturate(i.n.y), 0, diff, spec, rim);
                c.rgb += _Floor.rgb * 0.45 * smoothstep(0.7, 0.95, N.y);                        // some floors are painted black: these get a little anyway
            #endif
                float4 glow = tex2D(_GlowMap, i.uv); c.rgb = saturate((c.rgb + glow.rgb * _GlowTint.rgb * lerp(1, glow.a, _GlowTint.a)) * _Bright);
                if (_Kind > 1.5) return float4(GammaToLinearSpace(c.rgb), 1);                                  // painted shade: multiplies
                return float4(GammaToLinearSpace(c.rgb), c.a);
            }
            ENDCG
        }
    }
}
