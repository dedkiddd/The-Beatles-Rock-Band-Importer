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
        [HideInInspector] _CornerReflect ("", Float) = 0 [HideInInspector] _Over ("", Float) = 0 [HideInInspector] _Drift ("", Vector) = (0,0,0,0)
        _ReflectAmount ("Reflection strength (the game: 1)", Range(0, 6)) = 2.5
        _Shine ("Shine colour", Color) = (0,0,0,1)
        _Power ("Shine power", Float) = 10
        _Rim ("Rim colour", Color) = (0,0,0,1)
        _RimPower ("Rim power", Float) = 4
        [Toggle] _RimAlways ("Rim always shows", Float) = 0
        _DeNormal ("Flatten normal map", Float) = 0
        [Toggle(_LIT)] _Lit ("Uses its lights", Float) = 1
        [Toggle(_PIXEL)] _Pixel ("Lit per pixel", Float) = 1
        [Toggle(_MIXED)] _Mixed ("Only its throwing lamps per pixel", Float) = 0
        _Bias ("Pulled forward (painted shadows on a floor)", Float) = 0
        [Toggle(_THIRD)] _Third ("A third lamp throws the picture", Float) = 0
        [Toggle(_BUMP)] _Bump ("Has a normal map", Float) = 0
        _Ambient ("Ambient", Color) = (0,0,0,1)
        _Bright ("Brightness", Range(0, 2)) = 1
        _GlowTint ("Glow colour, 1 in alpha = the map's alpha counts", Vector) = (1,1,1,0)
        [Toggle(_CUT)] _Cut ("Has holes", Float) = 0
        _CutAt ("Cut at", Range(0, 1)) = 0.5
        [Toggle(_SLIDE)] _Slide ("Picture slides (painted crowds)", Float) = 0
        [NoScaleOffset] _SlideTex ("Slide curves", 2D) = "black" {}
        _SlideTime ("Frames, seconds", Vector) = (20, 2, 0, 0)
        [Toggle(_MOVE)] _Move ("Pieces move (banners)", Float) = 0
        [NoScaleOffset] _MoveTex ("Movement", 2D) = "black" {}
        [HideInInspector] _MoveStill ("", Float) = 0
        [Toggle(_SPIN)] _Spin ("Goes round (tape reels, smoke)", Float) = 0 [HideInInspector] _SpinA ("", Vector) = (0,0,0,0) [HideInInspector] _SpinB ("", Vector) = (0,0,0,0) [HideInInspector] _SpinAxis ("", Vector) = (0,1,0,0)
        [Toggle(_LAMPS)] _Lamps ("Some of its lamps move with the room", Float) = 0 [HideInInspector] _LampIx ("", Vector) = (0,0,0,0) [HideInInspector] _ToneIx ("", Float) = 0
        [Toggle(_BAKED)] _Baked ("Lit by its light picture (second uv)", Float) = 0 [NoScaleOffset] _LightTex ("Light picture, half strength", 2D) = "gray" {} [NoScaleOffset] _LightDark ("The same, lights down", 2D) = "gray" {}
        [Toggle(_AIR)] _Air ("In the venue's air and film colours", Float) = 0
        [HideInInspector] _AirKind ("", Float) = 0
        [HideInInspector] _ColP0 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD0 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC0 ("", Vector) = (0,0,0,1)
        [HideInInspector] _ColP1 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD1 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC1 ("", Vector) = (0,0,0,1)
        [HideInInspector] _ColP2 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD2 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC2 ("", Vector) = (0,0,0,1)
        [HideInInspector] _GradeMul ("", Vector) = (1,1,1,0) [HideInInspector] _GradeAdd ("", Vector) = (0,0,0,0) [HideInInspector] _GradeMix ("", Vector) = (0,0,0,0) [HideInInspector] _A2C ("", Float) = 0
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
        [HideInInspector] _ProjX ("", Vector) = (1,0,0,1) [HideInInspector] _ProjY ("", Vector) = (0,0,1,1) [HideInInspector] _ProjX2 ("", Vector) = (1,0,0,1) [HideInInspector] _ProjY2 ("", Vector) = (0,0,1,1)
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
            ZWrite [_ZWrite] Offset [_Bias], [_Bias]
            Cull [_Cull]
            AlphaToMask [_A2C]
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma shader_feature_local _LIT
            #pragma shader_feature_local _PIXEL
            #pragma shader_feature_local _MIXED
            #pragma shader_feature_local _THIRD
            #pragma shader_feature_local _BUMP
            #pragma shader_feature_local _REFLECT
            #pragma shader_feature_local _CUT
            #pragma shader_feature_local _SLIDE
            #pragma shader_feature_local _MOVE
            #pragma shader_feature_local _SPIN
            #pragma shader_feature_local _LAMPS
            #pragma shader_feature_local _BAKED
            #pragma shader_feature_local _AIR
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "TBRBCore.cginc"
            #include "TBRBAir.cginc"

            sampler2D _MainTex, _BumpMap, _SpecMap, _GlowMap, _ProjTex, _LightTex, _LightDark; float4 _MainTex_ST; samplerCUBE _Cube;
            float4 _P0, _P1, _P2, _P3, _C0, _C1, _C2, _C3, _D0, _D1, _D2, _D3, _ProjX, _ProjY, _ProjX2, _ProjY2, _ProjX3, _ProjY3, _P4, _C4, _D4, _K0, _K1, _K2, _K3, _AmbientDark, _DarkTint; float _UdonTBRBDark;
            float4 _Shine, _Rim, _Ambient; float _Power, _RimPower, _RimAlways, _DeNormal, _Bright, _ReflectAmount, _CornerReflect, _Over, _CutAt, _AirKind; float4 _Drift, _GlowTint, _SlideTime, _MoveTex_TexelSize; sampler2D_float _SlideTex, _MoveTex;
            float4 _SpinA, _SpinB, _SpinAxis; float _MoveStill, _UdonTBRBRoom; float4 _LampIx, _UdonTBRBLampP[4], _UdonTBRBLampC[4]; float _ToneIx, _UdonTBRBToneOn; float4 _UdonTBRBToneAmb, _UdonTBRBTone[12];      // which layout the room is in, counted from 1 (0: nobody has said yet, so it's as it was built)

            // the studio's looks (TBRBRoom): another light from all around for what's in the room, and the finished picture recoloured. _ToneIx: 0 = never, 1 the room, 2 mics and stands, 3 the control room
            float3 Around() { float3 a = lerp(_Ambient.rgb, _AmbientDark.rgb, _UdonTBRBDark); return _UdonTBRBToneAmb.w > 0.5 && _ToneIx > 0.5 && _ToneIx < 1.5 ? _UdonTBRBToneAmb.rgb * lerp(1, a / max(_Ambient.rgb, 1e-3), _UdonTBRBDark) : a; }
            float3 Toned(float3 c)
            {
                if (_UdonTBRBToneOn < 0.5 || _ToneIx < 0.5) return c;
                int k = ((int)(_ToneIx - 0.5)) * 4; return saturate(c.r * _UdonTBRBTone[k].rgb + c.g * _UdonTBRBTone[k + 1].rgb + c.b * _UdonTBRBTone[k + 2].rgb + _UdonTBRBTone[k + 3].rgb);
            }

            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float4 tangent : TANGENT; float2 uv : TEXCOORD0; float2 which : TEXCOORD1; float4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f
            {
                float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float4 color : COLOR; float3 wpos : TEXCOORD1; float3 n : TEXCOORD2; float flick : TEXCOORD8;
            #if defined(_BAKED)
                float2 light : TEXCOORD7;
            #endif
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
            void One(TBRBSurface s, float3 p, float3 V, float4 P, float4 C, float4 D, int thrower, int how, inout float3 diff, inout float3 spec, inout float3 rim)
            {
                if (P.w < -0.5 || (how == 2 && P.w > 2.5) || (how == 3 && P.w < 2.5)) return; bool pixel = how == 1 || how == 3;
                float3 L = -D.xyz, col = C.rgb, to = P.xyz - p; float d = length(to);
                if (P.w < 0.5 || (P.w > 1.5 && P.w < 2.5)) L = to / max(d, 1e-4);
                if ((P.w < 0.5 || P.w > 1.5) && !(P.w > 2.5 && D.w >= C.w)) col *= saturate((C.w - d) / max(C.w - D.w, 0.0254));
                if (P.w > 2.5)
                {
                    float4 X = thrower == 0 ? _ProjX : thrower == 1 ? _ProjX2 : _ProjX3, Y = thrower == 0 ? _ProjY : thrower == 1 ? _ProjY2 : _ProjY3; float far = dot(-to, D.xyz); float r = max(lerp(X.w, Y.w, far / C.w), 1e-3);
                    float2 uv = float2(dot(-to, X.xyz), dot(-to, Y.xyz)) / r;
                    col *= pixel ? tex2Dlod(_ProjTex, float4(uv * 0.5 + 0.5, 0, 0)).rgb : 1.0;
                    col *= step(0.0, far) * step(max(abs(uv.x), abs(uv.y)), 1.0);
                    if (D.w < C.w) L = to / max(d, 1e-4);      // one that doesn't fade shines the same way everywhere, like the sun (measured on the Cavern's amps)
                }
                TBRBLight(s, V, L, col, diff, spec, rim);
            }
            // a lamp the game moves along with the furniture: where it is now comes from TBRBRoom
            void Moved(float which, inout float4 P, inout float4 C, float4 K)
            {
                float4 now = C; now.rgb = lerp(C.rgb, K.rgb, _UdonTBRBDark);
            #if defined(_LAMPS)
                if (which > 0.5 && _UdonTBRBRoom > 0.5) { float4 c = _UdonTBRBLampC[(int)(which - 0.5)]; P.xyz = _UdonTBRBLampP[(int)(which - 0.5)].xyz; now = float4(c.rgb * lerp(1, K.r / max(C.r, 1e-3), _UdonTBRBDark), c.w); }
            #endif
                C = now;
            }
            // how: 0 at the corners, 1 per pixel, 2 at the corners without those that throw a picture, 3 per pixel and only those
            void All(TBRBSurface s, float3 p, float3 V, int how, out float3 diff, out float3 spec, out float3 rim)
            {
                diff = 0; spec = 0; rim = 0; float4 P0 = _P0, P1 = _P1, P2 = _P2, P3 = _P3, C0 = _C0, C1 = _C1, C2 = _C2, C3 = _C3;
                Moved(_LampIx.x, P0, C0, _K0); Moved(_LampIx.y, P1, C1, _K1); Moved(_LampIx.z, P2, C2, _K2); Moved(_LampIx.w, P3, C3, _K3);
                int a = P0.w > 2.5 ? 1 : 0, b = a + (P1.w > 2.5 ? 1 : 0), c = b + (P2.w > 2.5 ? 1 : 0);
                One(s, p, V, P0, C0, _D0, 0, how, diff, spec, rim); One(s, p, V, P1, C1, _D1, a, how, diff, spec, rim);
                One(s, p, V, P2, C2, _D2, b, how, diff, spec, rim); One(s, p, V, P3, C3, _D3, c, how, diff, spec, rim);
            #if defined(_THIRD)
                One(s, p, V, _P4, _C4, _D4, 2, how, diff, spec, rim);
            #endif
            }
            TBRBSurface Surface(float3 n)
            {
                TBRBSurface s; UNITY_INITIALIZE_OUTPUT(TBRBSurface, s);
                s.albedo = 1; s.specular = _Shine.rgb; s.power = _Power; s.rim = _Rim.rgb; s.rimPower = _RimPower; s.rimAlways = _RimAlways;
                s.nDiffuse = s.nDetail = n; s.strand = float3(0, 1, 0); s.variation = 0;
                return s;
            }

            float3 Round(float3 p, float3 k, float s, float c) { return p * c + cross(k, p) * s + k * dot(k, p) * (1 - c); }
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
            #if defined(_SLIDE)
                // the game's own trick: the picture of a crowd slides up and down on its strip. Each strip follows one of ten curves
                float sf = frac(_Time.y / _SlideTime.y) * _SlideTime.x, sa = floor(sf), sr = (floor(v.which.x + 0.5) + 0.5) * _SlideTime.z;
                v.uv.y -= lerp(tex2Dlod(_SlideTex, float4((sa + 0.5) / _SlideTime.x, sr, 0, 0)).r, tex2Dlod(_SlideTex, float4((fmod(sa + 1, _SlideTime.x) + 0.5) / _SlideTime.x, sr, 0, 0)).r, sf - sa);
            #endif
            #if defined(_SPIN)
                // round the nearer of two middles, w = turns a second
                float3 sm = distance(v.vertex.xyz, _SpinA.xyz) < distance(v.vertex.xyz, _SpinB.xyz) ? _SpinA.xyz : _SpinB.xyz, sk = _SpinAxis.xyz; float ss, sc; sincos(frac(_Time.y * _SpinAxis.w) * UNITY_TWO_PI, ss, sc);
                v.vertex.xyz = sm + Round(v.vertex.xyz - sm, sk, ss, sc); v.normal = Round(v.normal, sk, ss, sc); v.tangent.xyz = Round(v.tangent.xyz, sk, ss, sc);
            #endif
            #if defined(_MOVE)
                float mh = _MoveTex_TexelSize.w, mf = _MoveStill > 0.5 ? (_UdonTBRBRoom > 0.5 ? floor(_UdonTBRBRoom + 0.5) : _MoveStill) - 1 : frac(_Time.y * 30 / mh) * mh, ma = floor(mf); float4 row[3];      // banners shake, a studio's furniture stands where its layout has it
                [unroll] for (int k = 0; k < 3; k++)
                {
                    float mx = (floor(v.which.y + 0.5) * 3 + k + 0.5) * _MoveTex_TexelSize.x;
                    row[k] = lerp(tex2Dlod(_MoveTex, float4(mx, (ma + 0.5) / mh, 0, 0)), tex2Dlod(_MoveTex, float4(mx, (fmod(ma + 1, mh) + 0.5) / mh, 0, 0)), mf - ma);
                }
                v.vertex.xyz = float3(dot(row[0], float4(v.vertex.xyz, 1)), dot(row[1], float4(v.vertex.xyz, 1)), dot(row[2], float4(v.vertex.xyz, 1)));
                v.normal = float3(dot(row[0].xyz, v.normal), dot(row[1].xyz, v.normal), dot(row[2].xyz, v.normal)); v.tangent.xyz = float3(dot(row[0].xyz, v.tangent.xyz), dot(row[1].xyz, v.tangent.xyz), dot(row[2].xyz, v.tangent.xyz));
            #endif
                o.wpos = mul(unity_ObjectToWorld, v.vertex).xyz; o.pos = UnityWorldToClipPos(o.wpos);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex) + frac(_Drift.xy * _Time.y); o.color = v.color; o.n = UnityObjectToWorldNormal(v.normal);
            #if defined(_BAKED)
                o.light = v.which;
            #endif
                // a dying tube, on the game's own beat: on at these frames of 56, dark at those between
                o.flick = 1;
                if (_Drift.z > 0.5) { float ft = frac(_Time.y * 30 / 56) * 56; o.flick = max(max(1 - ft, saturate(min((ft - 7) / 3, 11 - ft))), max(saturate(min(ft - 11, 13 - ft)), max(saturate(min((ft - 13) / 17, 31 - ft)), max(saturate(min((ft - 31) / 5, (40 - ft) / 4)), saturate(min((ft - 40) / 10, (70 - ft) / 20)))))); }
            #if defined(_LIT) && defined(_BUMP) && defined(_PIXEL)
                o.t = float4(UnityObjectToWorldDir(v.tangent.xyz), v.tangent.w * unity_WorldTransformParams.w);
            #endif
            #if defined(_LIT) && !defined(_PIXEL)
                #if defined(_MIXED)
                    const int how = 2;
                #else
                    const int how = 0;
                #endif
                All(Surface(normalize(o.n)), o.wpos, normalize(_WorldSpaceCameraPos - o.wpos), how, o.diff, o.spec, o.rim);
                o.diff = min(o.diff, 1 - Around());       // light worked out per corner stops at full, as in the game
            #endif
                return o;
            }

            // The game blends the picture's pixels as display colours. Venues built with _CornerReflect store it that way; blended in real light, its dark stripes get hard steps.
            float3 Mirror(float3 d) { float3 c = texCUBE(_Cube, d).rgb; return _CornerReflect > 0.5 ? c : LinearToGammaSpace(c); }

            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(UNITY_STEREO_MULTIVIEW_ENABLED)
                unity_StereoEyeIndex = i.stereoTargetEyeIndex > 0.5 ? 1 : 0;       // a Quest: Unity chops .9999 to the wrong eye and -.0001 to garbage, which is static wherever a pixel asks where the eye is
            #endif
                float4 c = tex2D(_MainTex, i.uv) * i.color;                    // every colour here is a display colour, as in the game
            #if defined(_CUT)
                c.a = saturate((c.a - _CutAt) / max(fwidth(c.a), 0.001) + 0.5); clip(c.a - 0.1);
            #endif
            #if defined(_LIT)
                float3 diff, spec, rim, refl = 0, amb = Around(), N = normalize(i.n); float4 sm = tex2D(_SpecMap, i.uv);
                #if defined(_PIXEL)
                    float3 V = normalize(_WorldSpaceCameraPos - i.wpos);
                    #if defined(_BUMP)
                        float2 b = UnpackNormal(tex2D(_BumpMap, i.uv)).xy; float3 T = normalize(i.t.xyz), B = cross(N, T) * i.t.w, nd, ns;
                        TBRBNormals(0, b, TBRBNormalZ(b), 0, 0, 0, _DeNormal, T, B, N, nd, ns); N = nd;
                    #endif
                    TBRBSurface s = Surface(N); s.specular *= sm.rgb; s.power *= sm.a;
                    All(s, i.wpos, V, 1, diff, spec, rim);
                    #if defined(_REFLECT)
                        refl = Mirror(reflect(-V, N)) * amb * _ReflectAmount;       // the game's: the picture times the ambient light
                    #endif
                #else
                    TBRBSurface s = Surface(N); diff = i.diff; spec = i.spec * sm.rgb; rim = i.rim;
                    #if defined(_MIXED)
                        float3 td, ts, tr; TBRBSurface st = s; st.specular *= sm.rgb; st.power *= sm.a; All(st, i.wpos, normalize(_WorldSpaceCameraPos - i.wpos), 3, td, ts, tr); diff += td; spec += ts; rim += tr;
                    #endif
                    #if defined(_REFLECT)
                        refl = Mirror(reflect(normalize(i.wpos - _WorldSpaceCameraPos), N)) * amb * _ReflectAmount * _CornerReflect;
                    #endif
                #endif
                s.albedo = c.rgb;
                c.rgb = TBRBCombine(s, amb, refl, diff, spec, rim);
            #endif
            #if defined(_BAKED)
                c.rgb *= lerp(tex2D(_LightTex, i.light).rgb, tex2D(_LightDark, i.light).rgb, _UdonTBRBDark) * 2;      // worked out beforehand, as a display colour: see unity_abc.py
            #endif
                c.rgb = Toned(c.rgb);
                c.rgb *= lerp(1, _DarkTint.rgb, _UdonTBRBDark);
                float4 glow = tex2D(_GlowMap, i.uv); c.rgb = saturate((c.rgb + glow.rgb * i.flick * _GlowTint.rgb * lerp(1, glow.a, _GlowTint.a)) * _Bright);
            #if defined(_AIR)
                if (_AirKind < 0.5) c.rgb = TBRBFilm(c.rgb + TBRBHaze(_WorldSpaceCameraPos, i.wpos));
                else if (_AirKind < 1.5) return float4(TBRBFilmGlowOver(c.rgb, _Over), c.a);
                else return float4(GammaToLinearSpace(TBRBFilm(TBRBHaze(_WorldSpaceCameraPos, i.wpos))), 1 - GammaToLinearSpace(c.rgb).g);      // painted shade: darkens towards the film's black
            #endif
                return float4(GammaToLinearSpace(c.rgb), TBRBOver(c.rgb, c.a, _Over));
            }
            ENDCG
        }
    }
}
