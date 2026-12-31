// Come Together: everybody and everything in the room turns to black ink and paper, whatever avatar they wear, and the backdrop keeps its colours.
// It repaints what's been drawn so far just before the green screen (TBRBGreenSky) goes in behind it. Only drawn while that screen is up.
// See-through parts of an avatar are drawn later, so those keep their colours. TBRBGreen.cs fills in the numbers, which come from the game's files.
Shader "TBRB/Ink"
{
    Properties
    {
        _InkR ("Ink", Vector) = (1,0,0,0) _InkG ("", Vector) = (0,1,0,0) _InkB ("", Vector) = (0,0,1,0)
        _FilmR ("The film over it", Vector) = (1,0,0,0) _FilmG ("", Vector) = (0,1,0,0) _FilmB ("", Vector) = (0,0,1,0)
    }
    // Quest and phones: copying the screen is slow there and doesn't work for two eyes at once. The chip can hand over the colour that's already in a
    // pixel instead, which is all a colour change needs.
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry+475" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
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
            float4 _InkR, _InkG, _InkB, _FilmR, _FilmG, _FilmB;
            float _VRChatMirrorMode; struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct v2f { float4 pos : SV_POSITION; float2 scr : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); bool skip = _VRChatMirrorMode > 0.5 || unity_OrthoParams.w > 0.5;
                o.pos = skip ? float4(2, 2, 2, 1) : float4(v.vertex.xy * 2, UNITY_NEAR_CLIP_VALUE, 1); o.scr = v.vertex.xy * 2; return o;
            }
            void frag(v2f i, inout half4 screen : SV_Target)
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i); float4 c = float4(LinearToGammaSpace(max(0, screen.rgb)), 1);
                c.rgb = saturate(float3(dot(c, _InkR), dot(c, _InkG), dot(c, _InkB))); c.rgb = saturate(float3(dot(c, _FilmR), dot(c, _FilmG), dot(c, _FilmB))); screen = half4(GammaToLinearSpace(c.rgb), 1);
            }
            ENDCG
        }
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry+475" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
        GrabPass { "_TBRBInked" }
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
            UNITY_DECLARE_SCREENSPACE_TEXTURE(_TBRBInked); float4 _InkR, _InkG, _InkB, _FilmR, _FilmG, _FilmB; float _VRChatMirrorMode;
            struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float4 at : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos = _VRChatMirrorMode > .5 || unity_OrthoParams.w > .5 ? float4(2, 2, 2, 1) : float4(v.vertex.xy * 2, UNITY_NEAR_CLIP_VALUE, 1); o.at = ComputeGrabScreenPos(o.pos); return o;      // a mirror's picture is seen through this anyway
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float4 c = float4(LinearToGammaSpace(max(0, UNITY_SAMPLE_SCREENSPACE_TEXTURE(_TBRBInked, i.at.xy / i.at.w).rgb)), 1);
                c.rgb = saturate(float3(dot(c, _InkR), dot(c, _InkG), dot(c, _InkB))); c.rgb = saturate(float3(dot(c, _FilmR), dot(c, _FilmG), dot(c, _FilmB)));
                return float4(GammaToLinearSpace(c.rgb), 1);
            }
            ENDCG
        }
    }
}
