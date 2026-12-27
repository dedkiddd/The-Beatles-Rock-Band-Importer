// The flower stage's hula girls: cards that show the filmed dancer in changing colours, added to what's behind them.
Shader "TBRB/Dancer"
{
    Properties
    {
        [NoScaleOffset] _MainTex ("Filmed dancer", 2D) = "black" {} _Flip ("Across, down, frames, a second", Vector) = (16,16,1,30)
        _One ("Colour, strength", Vector) = (1,1,1,.5) _Two ("The other colour, when", Vector) = (1,1,1,2) _Long ("Loop, seconds", Float) = 5
    }
    SubShader
    {
        Tags { "Queue"="Transparent-10" "IgnoreProjector"="True" }
        Pass
        {
            Blend One One ZWrite Off Cull Off ColorMask RGB
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "TBRBDancer.cginc"
            sampler2D _MainTex; float4 _Flip, _One, _Two; float _Long;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v) { v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); o.pos = UnityObjectToClipPos(v.vertex); o.uv = v.uv; return o; }
            float4 frag(v2f i) : SV_Target
            {
                float t = frac(_Time.y / _Long) * _Long, u = t < _Two.w ? t / _Two.w : 1 - (t - _Two.w) / (_Long - _Two.w);
                return float4(GammaToLinearSpace(lerp(_One.rgb, _Two.rgb, u) * .87 * _One.w) * Dancer(_MainTex, i.uv, _Flip, _Time.y), 0);
            }
            ENDCG
        }
    }
}
