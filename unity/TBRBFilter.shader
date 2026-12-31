// The game's colour filters over the whole picture, players included: its colour matrix, posterizing, kaleidoscope, dark edges and grain,
// worked out in display colours like the game does. One full-screen draw while a filter is on, nothing at all while none is. TBRBFilter.cs
// fills in the numbers, which come from the game's own files (filters.json).
Shader "TBRB/Filter"
{
    Properties
    {
        _R ("Red", Vector) = (1,0,0,0) _G ("Green", Vector) = (0,1,0,0) _B ("Blue", Vector) = (0,0,1,0)
        _More ("Steps, below, grain, dark edges", Vector) = (0,0,0,0) _Edge ("Edge colour", Vector) = (0,0,0,0) _Kal ("Kaleidoscope: slices, size, turn, offset", Vector) = (0,.5,0,0)
        _Bend ("Ripple: how far, across, down. Colours apart", Vector) = (0,1,1,0) [NoScaleOffset] _BendTex ("Ripple", 2D) = "bump" {}
    }
    // Quest and phones: copying the screen is slow there and doesn't work for two eyes at once. The chip can hand over the colour that's already in a
    // pixel instead, which is all a colour change needs. What moves the picture about (the kaleidoscopes, ripples, colours coming apart) can't be done like that
    SubShader
    {
        Tags { "RenderType"="Overlay" "Queue"="Overlay+950" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
        Pass
        {
            ZTest Always ZWrite Off Cull Off
            CGPROGRAM
            #pragma only_renderers gles3 metal
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            float4 _R, _G, _B, _More, _Edge;
            float _VRChatMirrorMode; struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct v2f { float4 pos : SV_POSITION; float2 scr : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); bool skip = _VRChatMirrorMode > 0.5 || unity_OrthoParams.w > 0.5;
                o.pos = skip ? float4(2, 2, 2, 1) : float4(v.vertex.xy * 2, UNITY_NEAR_CLIP_VALUE, 1); o.scr = v.vertex.xy * 2; return o;
            }
            void frag(v2f i, inout half4 screen : SV_Target)
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i); float3 c = LinearToGammaSpace(saturate(screen.rgb)); float2 mid = 0;
            #if defined(USING_STEREO_MATRICES)
                float4x4 eye = UNITY_MATRIX_P; mid = -float2(eye._m02, eye._m12);
            #endif
                float2 cell = floor(i.pos.xy / 1.5); c += (frac(sin(dot(cell + floor(frac(_Time.y) * 24) * float2(37.3, 17.1), float2(12.9898, 78.233)) * .1) * 43758.5453) - .5) * _More.z * .12;
                if (_More.x > 1 && dot(c, float3(.299, .587, .114)) < _More.y) c = floor(c * _More.x + .5) / _More.x;
                float4 q = float4(c, 1); c = saturate(float3(dot(q, _R), dot(q, _G), dot(q, _B))); c = lerp(c, _Edge.rgb, saturate(dot(i.scr - mid, i.scr - mid) * .5 * _More.w));
                screen = half4(GammaToLinearSpace(saturate(c)), 1);
            }
            ENDCG
        }
    }
    SubShader
    {
        Tags { "RenderType"="Overlay" "Queue"="Overlay+950" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
        GrabPass { "_TBRBFiltered" }
        Pass
        {
            ZTest Always ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma exclude_renderers gles gles3 glcore vulkan metal
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            UNITY_DECLARE_SCREENSPACE_TEXTURE(_TBRBFiltered); float4 _R, _G, _B, _More, _Edge, _Kal, _Bend; sampler2D _BendTex; float _VRChatMirrorMode;
            struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float4 at : TEXCOORD0; float2 scr : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                bool skip = _VRChatMirrorMode > 0.5 || unity_OrthoParams.w > 0.5;      // a mirror's picture is seen through this anyway
                o.pos = skip ? float4(2, 2, 2, 1) : float4(v.vertex.xy * 2, UNITY_NEAR_CLIP_VALUE, 1); o.at = ComputeGrabScreenPos(o.pos); o.scr = v.vertex.xy * 2;
                return o;
            }
            float Fold(float q, float m) { q = fmod(fmod(q, 2 * m) + 2 * m, 2 * m); return q > m ? 2 * m - q : q; }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float2 uv = i.at.xy / i.at.w;
                // the middle of the picture. In a headset that's straight ahead, not the middle of each eye's screen, or the eyes would see two of it
                float2 mid = 0, size = float2(_ScreenParams.x / _ScreenParams.y, 1);
            #if defined(USING_STEREO_MATRICES)
                float4x4 eye = UNITY_MATRIX_P; mid = -float2(eye._m02, eye._m12); size = float2(1 / abs(eye._m00), 1 / abs(eye._m11));
            #endif
                float2 from = (i.scr - mid) * size / size.y;
                if (_Kal.x > 0.5)
                {
                    float wide = size.x / size.y, turn = radians(_Kal.z), part = UNITY_PI / _Kal.x; float2 p = from * .5;
                    float far = length(p) * 2 * _Kal.y + _Kal.w, a = Fold(atan2(p.x, p.y) - turn, part) + turn;
                    float2 to = float2(Fold(far * sin(a) / wide + .5, 1), Fold(far * cos(a) + .5, 1)) * 2 - 1; float4 g = ComputeGrabScreenPos(float4(clamp(to + mid, -.998, .998), 0, 1)); uv = g.xy / g.w;
                }
                float up = _ProjectionParams.x < 0 ? -1 : 1;                 // which way up the picture lies
                if (_Bend.x > 0) { float2 n = tex2Dlod(_BendTex, float4(from * size.y / size * .5 * _Bend.yz + .5, 0, 0)).rg * 2 - 1; uv += n * float2(1, up) * _Bend.x; }
                float3 c;
                if (_Bend.w > .0001)
                {
                    // red to the right, green up and to the left, blue down and to the left, as in the song
                    float2 far = _Bend.w * float2(1, size.x / size.y * up);
                    c = float3(UNITY_SAMPLE_SCREENSPACE_TEXTURE(_TBRBFiltered, saturate(uv - far * float2(1, 0))).r, UNITY_SAMPLE_SCREENSPACE_TEXTURE(_TBRBFiltered, saturate(uv - far * float2(-.5, .866))).g, UNITY_SAMPLE_SCREENSPACE_TEXTURE(_TBRBFiltered, saturate(uv - far * float2(-.5, -.866))).b);
                }
                else c = UNITY_SAMPLE_SCREENSPACE_TEXTURE(_TBRBFiltered, uv).rgb;
                c = LinearToGammaSpace(saturate(c));
                float2 cell = floor(i.pos.xy / 1.5); c += (frac(sin(dot(cell + floor(_Time.y * 24) * float2(37.3, 17.1), float2(12.9898, 78.233)) * .1) * 43758.5453) - .5) * _More.z * .12;
                if (_More.x > 1 && dot(c, float3(.299, .587, .114)) < _More.y) c = floor(c * _More.x + .5) / _More.x;
                float4 q = float4(c, 1); c = saturate(float3(dot(q, _R), dot(q, _G), dot(q, _B)));
                c = lerp(c, _Edge.rgb, saturate(dot(i.scr - mid, i.scr - mid) * .5 * _More.w));
                return float4(GammaToLinearSpace(saturate(c)), 1);
            }
            ENDCG
        }
    }
}
