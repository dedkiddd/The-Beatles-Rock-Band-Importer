// Flames, sparks and fireworks: a picture with the particle's colour, added to what's behind it
Shader "Fox/Puff"
{
    Properties { _MainTex ("Picture", 2D) = "white" {} _Strength ("Strength", Range(0, 4)) = 1 [HideInInspector] _Dst ("", Float) = 1 }
    SubShader
    {
        Tags { "Queue"="Transparent+30" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Pass
        {
            Blend SrcAlpha [_Dst] ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            sampler2D _MainTex; float _Strength;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; float4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float4 c : COLOR; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v) { v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); o.pos = UnityObjectToClipPos(v.vertex); o.uv = v.uv; o.c = v.color; return o; }
            float4 frag(v2f i) : SV_Target { UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i); float4 t = tex2D(_MainTex, i.uv); return float4(GammaToLinearSpace(saturate(t.rgb * i.c.rgb)) * _Strength, t.a * i.c.a); }
            ENDCG
        }
    }
}
