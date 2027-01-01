// The sign of lights over the American Idiot stage, playing the game's own 24 patterns, and the video screens.
//   the game paints two layers on the lights: a colour (or the rainbow) that can slide, and dark waves over it that slide, turn or jump
Shader "Fox/Sign"
{
    Properties
    {
        [NoScaleOffset] _Sign ("Animations", 2D) = "white" {} [NoScaleOffset] _Waves ("Waves", 2D) = "black" {} [NoScaleOffset] _Rainbow ("Rainbow", 2D) = "white" {} [NoScaleOffset] _Film ("What the camera sees", 2D) = "black" {}
        _W0 ("Waves 1: x, y, turn, strength", Vector) = (1,1,0,0.45) _W1 ("2", Vector) = (1,1,0,0.45) _W2 ("3", Vector) = (1,1,0,0.45) _W3 ("4", Vector) = (1,1,0,0.45) _Which ("Which waves each has", Vector) = (0,0,0,0)
        [Toggle(_SCREEN)] _Screen ("A video screen", Float) = 0 _Dots ("Dots across and up", Vector) = (96,128,0,0) _Strength ("Strength", Range(0, 2)) = 1
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma shader_feature_local _SCREEN
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            Texture2D_float _Sign; Texture2D _Waves; sampler2D _Rainbow, _Film; float4 _W0, _W1, _W2, _W3, _Which, _Dots, _UdonFoxSign; float _Strength, _UdonFoxScreen;      // sign: which animation, its frame, 1 = somebody plays it, 1 = off
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v) { v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); o.pos = UnityObjectToClipPos(v.vertex); o.uv = v.uv; return o; }
            float3 Pattern(float2 uv)
            {
                float4 s = _UdonFoxSign.z > 0.5 ? _UdonFoxSign : float4(3, 30, 1, 0); if (s.w > 0.5) return 0.03; int a = (int)(s.x + 0.5), f = (int)s.y;
                float4 c = _Sign.Load(int3(f, a * 2, 0)), at = _Sign.Load(int3(f, a * 2 + 1, 0)), w = a == 0 ? _W0 : a == 1 ? _W1 : a == 2 ? _W2 : _W3; float n = a == 0 ? _Which.x : a == 1 ? _Which.y : a == 2 ? _Which.z : _Which.w;
                float3 col = c.rgb; if (c.a > 0.5) col *= tex2Dlod(_Rainbow, float4(frac(uv.x + at.x), 0.5, 0, 0)).rgb; col = saturate(col * 2);          // the game doubles this layer
                float2 p = (uv - 0.5) * w.xy; float sn, cs; sincos(radians(w.z), sn, cs); p = float2(p.x * cs - p.y * sn, p.x * sn + p.y * cs) + 0.5 + at.yz; p = frac(p) * 32;
                float dark = _Waves.Load(int3((int)p.x + (int)(n + 0.5) * 32, (int)p.y, 0)).r; return lerp(col, 0.15, dark * w.w);
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(_SCREEN)
                float2 d = i.uv * _Dots.xy; float3 c; if (_UdonFoxScreen > 0.5) c = tex2D(_Film, i.uv).rgb * 1.15; else c = GammaToLinearSpace(Pattern((floor(d / 4) * 4 + 2) / _Dots.xy) * 0.7);
                float2 e = abs(frac(d) - 0.5); float dot_ = 1 - 0.75 * smoothstep(0.3, 0.46, max(e.x, e.y)); dot_ = lerp(dot_, 0.72, saturate(max(fwidth(d.x), fwidth(d.y)) * 1.6)); return float4(c * dot_ * _Strength, 1);
            #else
                return float4(GammaToLinearSpace(Pattern(i.uv)) * _Strength, 1);
            #endif
            }
            ENDCG
        }
    }
}
