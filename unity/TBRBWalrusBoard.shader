// The board behind the Walrus world's buttons: the sky of the game's loading screens, alive (WalrusBoard in TBRBWalrus.cginc).
// Take the tick off Sky for the plain dark board of the other worlds.
Shader "TBRB/Walrus Board"
{
    Properties { [Toggle] _Sky ("Sky", Float) = 1 _Wide ("Width / height", Float) = 1 }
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
            float _Sky, _Wide;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v) { v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); o.pos = UnityObjectToClipPos(v.vertex); o.uv = float2((v.uv.x - .5) * _Wide + .5, v.uv.y); return o; }
            float4 frag(v2f i) : SV_Target { return float4(GammaToLinearSpace(_Sky > .5 ? WalrusBoard(i.uv, _Time.y) : float3(.051, .043, .071)), 1); }
            ENDCG
        }
    }
}
