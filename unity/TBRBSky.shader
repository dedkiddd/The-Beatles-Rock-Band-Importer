// The rooftop's particles without particle systems: every card works out for itself where it is.
// Sunbeams through the clouds come and go around the horizon, birds fly past and flap. The Cavern's smoke and dust drift in
// boxes, each puff somewhere else every time. One draw call each.
Shader "TBRB/Sky"
{
    Properties
    {
        _MainTex ("Picture", 2D) = "white" {} _Tint ("Colour", Vector) = (1,1,1,1)
        [Toggle(_BIRD)] _Bird ("Birds (five pictures side by side)", Float) = 0
        [Toggle(_PUFF)] _Puff ("Smoke in boxes", Float) = 0 _Tint2 ("Its other colour", Vector) = (1,1,1,1) _Tall ("Height for width", Float) = 1 _Wander ("Wanders this far, in metres", Float) = 0.14
        _Middle ("Beams stand around", Vector) = (0,0,0,0)
        [Toggle(_AIR)] _Air ("In the venue's film colours", Float) = 0
        [HideInInspector] _ColP0 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD0 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC0 ("", Vector) = (0,0,0,1)
        [HideInInspector] _ColP1 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD1 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC1 ("", Vector) = (0,0,0,1)
        [HideInInspector] _ColP2 ("", Vector) = (0,0,0,1) [HideInInspector] _ColD2 ("", Vector) = (0,-1,0,0) [HideInInspector] _ColC2 ("", Vector) = (0,0,0,1)
        [HideInInspector] _GradeMul ("", Vector) = (1,1,1,0) [HideInInspector] _GradeAdd ("", Vector) = (0,0,0,0) [HideInInspector] _GradeMix ("", Vector) = (0,0,0,0)
        [HideInInspector] _Dst ("", Float) = 1
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" "IgnoreProjector"="True" "DisableBatching"="True" }
        Pass
        {
            Tags { "LightMode"="ForwardBase" } Blend SrcAlpha [_Dst] ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma shader_feature_local _ _BIRD _PUFF
            #pragma shader_feature_local _AIR
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "TBRBAir.cginc"
            sampler2D _MainTex; float4 _Tint, _Tint2, _Middle; float _Tall, _Wander;
            struct appdata { float4 vertex : POSITION; float3 way : NORMAL; float2 uv : TEXCOORD0; float4 life : TEXCOORD1; UNITY_VERTEX_INPUT_INSTANCE_ID };      // life: size, seconds, when it starts, strength
            struct v2f { float4 pos : SV_POSITION; float3 uv : TEXCOORD0; float3 tint : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                float t = _Time.y / v.life.y + v.life.z, n = floor(t), f = t - n; float3 p = v.vertex.xyz; o.uv = float3(v.uv, v.life.w); o.tint = 1;
            #if defined(_BIRD)
                p += v.way * f * v.life.y; o.uv.z *= saturate(min(f, 1 - f) * 12);
            #elif defined(_PUFF)
                // way = half the box. A new place, size and colour each time round
                float4 h = frac(sin(n * float4(12.9898, 39.346, 73.156, 27.61) + v.life.z * float4(78.233, 11.135, 52.235, 94.673)) * 43758.5453);
                p += v.way * (h.xyz * 2 - 1) + _Wander * (sin(_Time.y * float3(0.43, 0.31, 0.37) + h.yzw * 6.28) + 0.35 * sin(_Time.y * float3(1.3, 1.7, 1.1) + h.zwx * 6.28)); v.life.x *= 0.7 + 0.6 * h.w; o.uv.z *= min(1, (1 - abs(2 * f - 1)) * 1.6); o.uv.x = h.x > 0.5 ? 1 - v.uv.x : v.uv.x; o.tint = lerp(1, _Tint2.rgb, h.w);
            #else
                float a = frac(sin(n * 12.9898 + v.life.z * 78.233) * 43758.5453) * UNITY_TWO_PI, s, c; sincos(a, s, c); float3 q = p - _Middle.xyz;      // the next one is somewhere else
                p = _Middle.xyz + float3(q.x * c + q.z * s, q.y, q.z * c - q.x * s); o.uv.z *= 1 - abs(2 * f - 1);
            #endif
                float3 w = mul(unity_ObjectToWorld, float4(p, 1)).xyz;
            #if defined(USING_STEREO_MATRICES)
                float3 eye = (unity_StereoWorldSpaceCameraPos[0] + unity_StereoWorldSpaceCameraPos[1]) * 0.5;
            #else
                float3 eye = _WorldSpaceCameraPos;
            #endif
                #if defined(USING_STEREO_MATRICES)
                float3 to = eye - w;                                       // each card turned to you: looking around doesn't move them
            #else
                float3 to = UNITY_MATRIX_V[2].xyz;                         // flat to the screen, as in the game
            #endif
                to.y = 0; to = normalize(to + float3(1e-4, 0, 0)); float3 right = float3(-to.z, 0, to.x);
                float2 k = (v.uv - 0.5) * v.life.x;
            #if defined(_PUFF)
                k.y *= _Tall; o.uv.z *= saturate((length(eye - w) - 0.4 * v.life.x) / max(0.5 * v.life.x, 0.05));      // gone before you're inside it
            #endif
            #if defined(_BIRD)
                if (dot(mul((float3x3)unity_ObjectToWorld, v.way), right) > 0) k.x = -k.x;                      // it looks to the left in the picture
                o.uv.x = (v.uv.x + floor(frac(_Time.y * 30 / 5.5 + v.life.z * 7) * 5)) / 5;
            #endif
                o.pos = UnityWorldToClipPos(w + right * k.x + float3(0, k.y, 0)); return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float4 c = tex2D(_MainTex, i.uv.xy) * _Tint; c.a *= i.uv.z;
            #if defined(_PUFF)
                return float4(TBRBFilmGlow(saturate(c.rgb * i.tint * c.a)), 1);            // light added to a dark room
            #endif
            #if defined(_AIR)
                #if defined(_BIRD)
                    c.rgb = TBRBFilm(saturate(c.rgb)); return float4(GammaToLinearSpace(c.rgb), c.a);
                #else
                    return float4(TBRBFilmGlowOver(saturate(c.rgb), 0.72), c.a);          // they shine on clouds
                #endif
            #endif
                return float4(GammaToLinearSpace(saturate(c.rgb)), c.a);
            }
            ENDCG
        }
    }
}
