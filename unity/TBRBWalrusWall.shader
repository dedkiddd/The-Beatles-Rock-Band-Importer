// The Walrus set's concrete. Its two lamps never change, so they're already in the corners' colours.
Shader "TBRB/Walrus Wall"
{
    Properties { [NoScaleOffset] _MainTex ("Picture", 2D) = "white" {} }
    SubShader
    {
        Tags { "Queue"="Geometry" "RenderType"="Opaque" "IgnoreProjector"="True" }
        Pass
        {
            Cull Back
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #define WALRUS_QUEST
            #include "TBRBWalrus.cginc"
            sampler2D _MainTex;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; float4 light : TEXCOORD1; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 light : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v) { v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); o.pos = UnityObjectToClipPos(v.vertex); o.uv = float2(v.uv.x, 1 - v.uv.y); o.light = v.light.rgb; return o; }
            float4 frag(v2f i) : SV_Target { float3 c = saturate(tex2D(_MainTex, i.uv).rgb * i.light); if (_UdonWalrusOn > .5) c = WalrusColours(c, WalrusGlow(c)); return float4(GammaToLinearSpace(c), 1); }
            ENDCG
        }
    }
}
