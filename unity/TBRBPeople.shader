// The Beatles: Rock Band crowds and crews, moved on the graphics card: no animators, no bones, one draw call each.
// _Moves holds the game's animation (3 texels per bone, a row per frame), _Seats who sits where. Used four ways:
//   plain   a real girl, only drawn while the viewer is within _Near metres of her seat
//   _FILM   the 8 girls from 12 sides, for the small camera that films the cards' picture
//   _CARD   the card at every seat, showing the side you'd see. Steps aside for the real girl when you're close
//   _CREW   the cameramen: always real, lit by the stage
Shader "TBRB/People"
{
    Properties
    {
        _MainTex ("Picture", 2D) = "white" {} _Moves ("Movement", 2D) = "black" {} _Seats ("Seats", 2D) = "black" {} _Film ("Filmed girls", 2D) = "black" {}
        _Near ("Real people within (metres)", Range(0, 60)) = 5
        _Mood ("Mood: 0 calm, 1 into it, 2 screaming", Range(0, 2)) = 1
        _Girls ("Girls", Float) = 8
        _SeatLight ("Each seat has its own light", Range(0, 1)) = 0 _Behind ("Darker seen from behind, where no lamp is", Range(0, 1)) = 0
        _Ambient ("Ambient", Vector) = (0,0,0,0) _AmbientDark ("Ambient, lights off", Vector) = (0,0,0,0)
        _P0 ("Light 1 place or direction", Vector) = (0,-1,0,0) _C0 ("Light 1 colour, range", Vector) = (0,0,0,1) _K0 ("Light 1 colour, lights off", Vector) = (0,0,0,0)
        _P1 ("Light 2 place", Vector) = (0,1,0,0) _C1 ("Light 2 colour, range", Vector) = (0,0,0,1) _K1 ("Light 2 colour, lights off", Vector) = (0,0,0,0)
        _C2 ("Viewfinder light, range", Vector) = (0,0,0,1) _NearFall ("Viewfinder light fades from", Float) = 0
        [Toggle(_AIR)] _Air ("In the venue's air and film colours", Float) = 0
        [HideInInspector] _ColP0 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD0 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC0 ("", Vector) = (0,0,0,1)
        [HideInInspector] _ColP1 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD1 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC1 ("", Vector) = (0,0,0,1)
        [HideInInspector] _ColP2 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD2 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC2 ("", Vector) = (0,0,0,1)
        [HideInInspector] _GradeMul ("", Vector) = (1,1,1,0) [HideInInspector] _GradeAdd ("", Vector) = (0,0,0,0) [HideInInspector] _GradeMix ("", Vector) = (0,0,0,0)
        [HideInInspector] _A2C ("", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="TransparentCutout" "Queue"="Geometry+10" "IgnoreProjector"="True" "DisableBatching"="True" }
        Pass
        {
            Tags { "LightMode"="ForwardBase" }
            Cull Off AlphaToMask [_A2C]
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma exclude_renderers gles
            #pragma shader_feature_local _ _FILM _CARD _CREW
            #pragma shader_feature_local _AIR
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "TBRBAir.cginc"
            #define SIDES 12
            #define TILE float2(1.6, 2.4)
            #define FEET 0.06

            sampler2D _MainTex, _Film; Texture2D_float _Moves, _Seats;             // _float: a phone chip would round their numbers
            float4 _Ambient, _AmbientDark, _P0, _C0, _K0, _P1, _C1, _K1, _C2; float _Near, _Mood, _Girls, _NearFall, _SeatLight, _Behind;
            float _UdonTBRBDark, _UdonTBRBMood, _UdonTBRBFlat;             // the world's switches: 0 = as the material says

            struct appdata
            {
                float3 vertex : POSITION; float3 normal : NORMAL; float4 uv : TEXCOORD0;      // uv, who, first bone's column
                float4 bones : TEXCOORD1; float4 weights : TEXCOORD2; UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 light : TEXCOORD1; nointerpolation float3 tint : TEXCOORD2; float3 haze : TEXCOORD3; UNITY_VERTEX_OUTPUT_STEREO };

            float3x4 Bone(int x, int y) { return float3x4(_Moves.Load(int3(x, y, 0)), _Moves.Load(int3(x + 1, y, 0)), _Moves.Load(int3(x + 2, y, 0))); }
            void Pose(appdata v, int move, float phase, out float3 p, out float3 n)
            {
                float2 m = _Seats.Load(int3(move, 3, 0)).xy; float t = fmod(_Time.y * 30 + phase * m.y, m.y); int a = (int)t, b = a + 1; if (b >= (int)m.y) b = 0;
                p = 0; n = 0;
            #if defined(SHADER_API_MOBILE)
                [unroll] for (int i = 0; i < 3; i++)                       // Quest: the nearest frame, half the reading
                {
                    if (v.weights[i] < 0.004) continue; float3x4 M = Bone((int)(v.uv.w + 0.5) + 3 * (int)(v.bones[i] * 255 + 0.5), m.x + a);
                    p += v.weights[i] * mul(M, float4(v.vertex, 1)); n += v.weights[i] * mul((float3x3)M, v.normal);
                }
            #else
                [unroll] for (int i = 0; i < 3; i++)
                {
                    int x = (int)(v.uv.w + 0.5) + 3 * (int)(v.bones[i] * 255 + 0.5);
                    float3x4 M = Bone(x, m.x + a) * (1 - frac(t)) + Bone(x, m.x + b) * frac(t);
                    p += v.weights[i] * mul(M, float4(v.vertex, 1)); n += v.weights[i] * mul((float3x3)M, v.normal);
                }
            #endif
            }
            // which of the 3 moves a girl does in each mood, and a mood change that she slides through
            void Girl(appdata v, float girl, out float3 p, out float3 n)
            {
                float mood = clamp(_UdonTBRBMood > 0.5 ? _UdonTBRBMood - 1 : _Mood, 0, 2), low = min(floor(mood), 1), k = smoothstep(0, 1, saturate((mood - low) * 2 - girl / _Girls)), ph = frac(girl * 0.618);
                int one = (uint)(girl + 0.5) % 3; p = 0; n = 0; float3 q, w;
                [branch] if (k < 0.999) { Pose(v, low * 3 + one, ph, q, w); p += q * (1 - k); n += w * (1 - k); }
                [branch] if (k > 0.001) { Pose(v, low * 3 + 3 + one, ph, q, w); p += q * k; n += w * k; }
            }
            float3 Turn(float3 p, float a) { float s, c; sincos(a, s, c); return float3(p.x * c + p.z * s, p.y, p.z * c - p.x * s); }
            float3 Eye()
            {
            #if defined(USING_STEREO_MATRICES)
                return (unity_StereoWorldSpaceCameraPos[0] + unity_StereoWorldSpaceCameraPos[1]) * 0.5;       // both eyes agree on card or girl
            #else
                return _WorldSpaceCameraPos;
            #endif
            }
            float3 Lamp(float3 n, float3 at, float3 from, float3 c, float range, float fall)
            {
                float3 d = from - at; float l = length(d);
                return c * saturate(dot(n, d / max(l, 1e-4))) * saturate((range - l) / max(range - fall, 0.0254));
            }

            float3 Haze(float3 p)
            {
            #if defined(_AIR)
                return TBRBHaze(_WorldSpaceCameraPos, mul(unity_ObjectToWorld, float4(p, 1)).xyz);
            #else
                return 0;
            #endif
            }
            float3 Seen(float3 c, float3 haze)
            {
            #if defined(_AIR)
                return GammaToLinearSpace(TBRBFilm(saturate(c) + haze));
            #else
                return GammaToLinearSpace(saturate(c));
            #endif
            }

            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                uint who = (uint)(v.uv.z + 0.5); float3 p, n; o.uv = v.uv.xy; o.pos = float4(2, 2, 2, 1); o.tint = 1; o.light = 1; o.haze = 0;
            #if defined(_FILM)
                if (unity_OrthoParams.w < 0.5) return o;                   // only the film camera sees this
                uint girl = who % (uint)_Girls, side = who / (uint)_Girls;
                Girl(v, girl, p, n);
                float3 g = Turn(p, UNITY_PI - side * UNITY_TWO_PI / SIDES);
                o.pos = UnityObjectToClipPos(float4(clamp(g.x, -TILE.x * 0.49, TILE.x * 0.49) + (girl + 0.5) * TILE.x, clamp(g.y + FEET, 0.01, TILE.y - 0.01) + side * TILE.y, g.z, 1));
            #else
                float4 at = _Seats.Load(int3(who, 0, 0)), tint = _Seats.Load(int3(who, 1, 0)), more = _Seats.Load(int3(who, 2, 0));
                #if defined(_CREW)
                    Pose(v, 0, more.z, p, n); p = Turn(p, at.w) + at.xyz; n = normalize(Turn(n, at.w));
                    o.pos = UnityObjectToClipPos(float4(p, 1));
                    o.light = lerp(_Ambient.rgb, _AmbientDark.rgb, _UdonTBRBDark) + Lamp(n, p, _P0.xyz, lerp(_C0.rgb, _K0.rgb, _UdonTBRBDark), _C0.w, _P0.w)
                        + Lamp(n, p, _P1.xyz, lerp(_C1.rgb, _K1.rgb, _UdonTBRBDark), _C1.w, _P1.w) + Lamp(n, p, tint.xyz, _C2.rgb, _C2.w, _NearFall);
                    o.haze = Haze(p); return o;
                #else
                    float3 eye = mul(unity_WorldToObject, float4(Eye(), 1)).xyz - at.xyz; o.tint = tint.rgb; float seat = lerp(1, more.w, _SeatLight) * lerp(1 - _Behind, 1, smoothstep(-0.8, 0.4, dot(normalize(eye.xz + 1e-4), normalize(float2(-0.5 * at.x, -at.z)))));
                    bool real = more.z < 0.5 && _UdonTBRBFlat < 0.5 && length(eye - float3(0, 1.2, 0)) < _Near;
                    #if defined(_CARD)
                        if (real) return o; o.light = seat;
                        float3 to = normalize(float3(eye.x, 0, eye.z) + float3(1e-4, 0, 0)), l = Turn(to, -at.w); float a = atan2(l.x, l.z); if (more.y > 0.5) a = -a;
                        float side = round(a / UNITY_TWO_PI * SIDES); side -= SIDES * floor(side / SIDES);
                        float3 right = float3(-to.z, 0, to.x);             // to your right, facing her
                        p = at.xyz + (right * (v.uv.x - 0.5) * TILE.x + float3(0, v.uv.y * TILE.y - FEET, 0)) * tint.w;
                        o.pos = UnityObjectToClipPos(float4(p, 1));
                        o.haze = Haze(p);
                        o.uv = float2(more.x + (more.y > 0.5 ? 1 - v.uv.x : v.uv.x), side + v.uv.y) / float2(_Girls, SIDES);
                        return o;
                    #else
                        if (!real) return o;
                        Girl(v, more.x, p, n); if (more.y > 0.5) p.x = -p.x;
                        p = Turn(p, at.w) * tint.w + at.xyz; o.haze = Haze(p); o.pos = UnityObjectToClipPos(float4(p, 1));
                    #endif
                #endif
            #endif
            #if !defined(_CREW) && !defined(_CARD)
                o.light = lerp(_Ambient.rgb, _AmbientDark.rgb, _UdonTBRBDark) + saturate(dot(normalize(n), -_P0.xyz)) * lerp(_C0.rgb, _K0.rgb, _UdonTBRBDark);
                #if !defined(_FILM)
                    o.light *= seat;
                #endif
            #endif
                return o;
            }

            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(_CARD)
                float4 c = tex2D(_Film, i.uv);                             // alpha: 0 nobody, half = this part takes the seat's colour, 1 = it doesn't
                float a = saturate((c.a - 0.24) / max(fwidth(c.a), 0.02) + 0.5); clip(a - 0.04);
                return float4(Seen(c.rgb * i.light * lerp(1, i.tint, saturate(2 - 2 * c.a)), i.haze), a);
            #else
                float4 c = tex2D(_MainTex, i.uv); c.rgb = saturate(c.rgb * i.light);
                #if defined(_FILM)
                    return float4(c.rgb, 0.5 + 0.5 * c.a);
                #elif defined(_CREW)
                    return float4(Seen(c.rgb, i.haze), 1);
                #else
                    return float4(Seen(c.rgb * lerp(1, i.tint, 1 - c.a), i.haze), 1);
                #endif
            #endif
            }
            ENDCG
        }
    }
}
