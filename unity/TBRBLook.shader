// The game's film looks (colour film, black and white TV) over the whole picture, players included. The game gives each venue
// a colour matrix and an offset; this does that sum and nothing else. One full-screen draw while it's switched on, nothing at
// all while it's off, which is why it isn't Unity's post-processing: that costs time even with every effect turned off.
Shader "TBRB/Look"
{
    Properties { _R ("Red", Vector) = (1,0,0,0) _G ("Green", Vector) = (0,1,0,0) _B ("Blue", Vector) = (0,0,1,0) }
    SubShader
    {
        Tags { "RenderType"="Overlay" "Queue"="Overlay+900" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
        GrabPass { "_TBRBPicture" }
        Pass
        {
            ZTest Always ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            UNITY_DECLARE_SCREENSPACE_TEXTURE(_TBRBPicture); float4 _R, _G, _B; float _VRChatMirrorMode;
            struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float4 at : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                // a mirror's picture is seen through this anyway, and the crowd's film camera (flat view) wants none of it
                bool skip = _VRChatMirrorMode > 0.5 || unity_OrthoParams.w > 0.5;
                o.pos = skip ? float4(2, 2, 2, 1) : float4(v.vertex.xy * 2, UNITY_NEAR_CLIP_VALUE, 1); o.at = ComputeGrabScreenPos(o.pos);
                return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float4 c = float4(LinearToGammaSpace(saturate(UNITY_SAMPLE_SCREENSPACE_TEXTURE(_TBRBPicture, i.at.xy / i.at.w).rgb)), 1);
                return float4(GammaToLinearSpace(saturate(float3(dot(c, _R), dot(c, _G), dot(c, _B)))), 1);
            }
            ENDCG
        }
    }
}
