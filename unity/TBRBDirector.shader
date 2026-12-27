// The director camera's picture over the whole view: on a screen, and in VRChat's own camera for somebody in a headset. See TBRBDirector.cs
Shader "TBRB/Director"
{
    Properties { [NoScaleOffset] _MainTex ("Picture", 2D) = "black" {} }
    SubShader
    {
        Tags { "RenderType"="Overlay" "Queue"="Overlay+960" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
        Pass
        {
            ZTest Always ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            sampler2D _MainTex; float4 _MainTex_TexelSize; float _VRChatCameraMode, _VRChatMirrorMode;
            struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 at : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); bool skip = _VRChatMirrorMode > 0.5;
            #if defined(USING_STEREO_MATRICES)
                skip = skip || _VRChatCameraMode < 0.5;
            #endif
                o.at = v.vertex.xy * 2; o.pos = skip ? float4(2, 2, 2, 1) : float4(o.at, UNITY_NEAR_CLIP_VALUE, 1);
            #if UNITY_UV_STARTS_AT_TOP
                if (_ProjectionParams.x < 0) o.at.y = -o.at.y;        // Unity draws into pictures upside down
            #endif
                return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                float k = (_ScreenParams.x / _ScreenParams.y) / (_MainTex_TexelSize.z / _MainTex_TexelSize.w); float2 p = i.at * (k > 1 ? float2(k, 1) : float2(1, 1 / k));      // all of it, with black beside it
                return float4(max(abs(p.x), abs(p.y)) > 1 ? 0 : tex2D(_MainTex, p * .5 + .5).rgb, 1);
            }
            ENDCG
        }
    }
}
