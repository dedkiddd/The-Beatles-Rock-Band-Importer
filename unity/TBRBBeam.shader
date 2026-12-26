// A stage lamp's beam: a cone that is brightest through its middle and fades along its length. An estimate of the game's
// look (its own beams are drawn facing the camera), using the game's sizes and colour.
Shader "TBRB/Beam"
{
    Properties { _Tint ("Colour, strength in alpha (display colour)", Vector) = (0.45, 0.45, 0.45, 0.4) _Soft ("Softness", Range(0.5, 6)) = 2.5 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent+10" "IgnoreProjector"="True" }
        Pass
        {
            Blend One One ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            float4 _Tint; float _Soft, _UdonTBRBDark;
            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; float4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float3 n : TEXCOORD0; float3 v : TEXCOORD1; float along : TEXCOORD2; float3 c : COLOR; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                float3 w = mul(unity_ObjectToWorld, v.vertex).xyz; o.pos = UnityWorldToClipPos(w); o.n = UnityObjectToWorldNormal(v.normal); o.v = _WorldSpaceCameraPos - w; o.along = v.uv.y; o.c = v.color.rgb * 1.4 * (1 - _UdonTBRBDark);
                return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float a = pow(saturate(dot(normalize(i.n), normalize(i.v))), _Soft) * saturate(i.along / 0.1) * pow(saturate(1 - i.along), 1.5);
                return float4(GammaToLinearSpace(_Tint.rgb * _Tint.a * i.c * a), 1);
            }
            ENDCG
        }
    }
}
