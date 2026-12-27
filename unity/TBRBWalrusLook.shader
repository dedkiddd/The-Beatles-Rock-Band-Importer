// The song's picture effects over the whole view: film colours, grain, glow, posterizing, colour strips and the mirror line. One full-screen
// draw while they're on, nothing at all while they're off. Never on Quest or phones, where copying the screen breaks: there the sky and the
// concrete colour themselves (WalrusColours in TBRBWalrus.cginc). In a headset the mirror line and the grain are left out: each eye would see its own.
Shader "TBRB/Walrus Look"
{
    Properties
    {
        [NoScaleOffset] _Strips ("Colour strips", 2D) = "gray" {} [NoScaleOffset] _Noise ("Grain", 2D) = "gray" {}
        _R ("", Vector) = (1,0,0,0) _G ("", Vector) = (0,1,0,0) _B ("", Vector) = (0,0,1,0) _N ("", Vector) = (0,1,1,0) _K ("", Vector) = (0,0,0,0) _L ("", Vector) = (0,0,0,1) _Jitter ("", Vector) = (0,0,0,0)
    }
    SubShader
    {
        Tags { "Queue"="Overlay+900" "RenderType"="Overlay" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
        GrabPass { "_TBRBWalrusPicture" }
        Pass
        {
            ZTest Always ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            UNITY_DECLARE_SCREENSPACE_TEXTURE(_TBRBWalrusPicture); sampler2D _Strips, _Noise; float4 _R, _G, _B, _N, _K, _L, _Jitter; float _VRChatMirrorMode;
            float3 Picture(float2 uv)
            {
            #if UNITY_UV_STARTS_AT_TOP
                uv.y = 1 - uv.y;
            #endif
                return LinearToGammaSpace(saturate(UNITY_SAMPLE_SCREENSPACE_TEXTURE(_TBRBWalrusPicture, uv).rgb));
            }
            #define WALRUS_PIC(uv) Picture(uv)
            #define WALRUS_STRIP(l, w) tex2Dlod(_Strips, float4((l) * .996 + .002, (w) > .5 ? .75 : .25, 0, 0)).rgb
            #define WALRUS_NOISE(uv) tex2D(_Noise, uv).r
            #include "TBRBWalrus.cginc"
            struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 at : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                bool skip = _VRChatMirrorMode > .5 || unity_OrthoParams.w > .5;       // a mirror is seen through this anyway
                o.pos = skip ? float4(2, 2, 2, 1) : float4(v.vertex.xy * 2, UNITY_NEAR_CLIP_VALUE, 1); o.at = v.vertex.xy + .5; return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(USING_STEREO_MATRICES)
                float still = 0;
            #else
                float still = 1;
            #endif
                return float4(GammaToLinearSpace(WalrusLook(i.at, _ScreenParams.x / _ScreenParams.y, _R, _G, _B, _N, _K, _L, still, _Jitter.xy)), 1);
            }
            ENDCG
        }
    }
}
