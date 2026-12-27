// The Walrus backdrop all round you: the fisheye picture (TBRBWalrusFilm) in front, the same mirrored behind. It stands still, as far away as
// anything can be, so it's calm in a headset too.
Shader "TBRB/Walrus Sky"
{
    Properties { [NoScaleOffset] _MainTex ("Film", 2D) = "black" {} _Rim ("Degrees to the edge", Float) = 94 }
    SubShader
    {
        Tags { "Queue"="Geometry+400" "IgnoreProjector"="True" "DisableBatching"="True" }
        Pass
        {
            Cull Off ZWrite Off ZTest LEqual
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #define WALRUS_QUEST
            #include "TBRBWalrus.cginc"
            sampler2D _MainTex; float _Rim, _UdonWalrusPan;
            struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float3 way : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.way = v.vertex.xyz; o.pos = unity_OrthoParams.w > .5 ? float4(2, 2, 2, 1) : UnityWorldToClipPos(_WorldSpaceCameraPos + normalize(v.vertex.xyz) * _ProjectionParams.z * .5);
            #if defined(UNITY_REVERSED_Z)
                o.pos.z = o.pos.w * 1e-6;
            #else
                o.pos.z = o.pos.w * .999999;
            #endif
                return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float2 at = WalrusSky(normalize(i.way), _UdonWalrusPan, _Rim); float3 c = tex2Dlod(_MainTex, float4(at, 0, 0)).rgb;
                if (_UdonWalrusOn > .5)                                     // Quest and phones: the song's picture effects (TBRBWalrus.cs)
                {
                    float3 g = WalrusGlow(c);
                    if (dot(_UdonWalrusL.rgb, 1) > .001) g = (g + WalrusGlow(tex2Dlod(_MainTex, float4(at + float2(.012, .004), 0, 0)).rgb) + WalrusGlow(tex2Dlod(_MainTex, float4(at + float2(-.004, .012), 0, 0)).rgb)
                        + WalrusGlow(tex2Dlod(_MainTex, float4(at + float2(-.012, -.004), 0, 0)).rgb) + WalrusGlow(tex2Dlod(_MainTex, float4(at + float2(.004, -.012), 0, 0)).rgb)) * .2;
                    c = WalrusColours(c, g);
                }
                return float4(GammaToLinearSpace(c), 1);
            }
            ENDCG
        }
    }
}
