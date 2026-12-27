// The Walrus world's board: letters, buttons and hills from a picture, in front of the game's loading screen sky, which lives (WalrusBoard).
Shader "TBRB/Walrus Board"
{
    Properties { [NoScaleOffset] _MainTex ("Letters, buttons, hills", 2D) = "black" {} }
    SubShader
    {
        Tags { "Queue"="Geometry" "RenderType"="Opaque" "IgnoreProjector"="True" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #define WALRUS_BOARD
            #include "TBRBWalrus.cginc"
            sampler2D _MainTex;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v) { v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); o.pos = UnityObjectToClipPos(v.vertex); o.uv = v.uv; return o; }
            float4 frag(v2f i) : SV_Target { float4 c = tex2D(_MainTex, i.uv); return float4(GammaToLinearSpace(lerp(WalrusBoard(i.uv, _Time.y), c.rgb, c.a)), 1); }
            ENDCG
        }
    }
}
