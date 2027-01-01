// Soft lights that always face you: the glow round a stadium lamp, the same size in your view from anywhere, and (_FLASH)
// cameras going off in the crowd. One draw call for all of them.
// Each corner of a square knows its middle (POSITION), which corner it is (uv) and its size and turn (uv2).
Shader "TBRB/Flare"
{
    Properties
    {
        _MainTex ("Picture", 2D) = "white" {}
        _Pull ("Drawn this much closer, so it isn't cut by what it hangs on", Range(0.3, 1)) = 0.75
        [Toggle(_FLASH)] _Flash ("Flashes now and then", Float) = 0
        _Every ("Seconds between flashes", Float) = 3 _Lasts ("Seconds a flash lasts", Float) = 0.12
        [HideInInspector] _GradeMul ("", Vector) = (1,1,1,0) [HideInInspector] _GradeAdd ("", Vector) = (0,0,0,0) [HideInInspector] _GradeMix ("", Vector) = (0,0,0,0)
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent+20" "IgnoreProjector"="True" "DisableBatching"="True" }
        Pass
        {
            Blend One One ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma shader_feature_local _FLASH
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "TBRBAir.cginc"
            sampler2D _MainTex; float _Pull, _Every, _Lasts, _UdonTBRBDark;
            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; float2 more : TEXCOORD1; float4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 c : COLOR; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
            #if defined(USING_STEREO_MATRICES)
                float3 eye = (unity_StereoWorldSpaceCameraPos[0] + unity_StereoWorldSpaceCameraPos[1]) * 0.5;
            #else
                float3 eye = _WorldSpaceCameraPos;
            #endif
                float3 to = mul(unity_ObjectToWorld, v.vertex).xyz - eye; float far = max(length(to), 0.01); to /= far;
                float3 right = normalize(cross(float3(0, 1, 0), to) + float3(1e-4, 0, 0)), up = cross(to, right); float2 k = v.uv - 0.5; float bright = 1;
            #if !defined(_FLASH)
                if (v.more.y < 0) bright = 1 - _UdonTBRBDark;             // goes out with the lights
                if (v.more.y > 0) { float3 d = mul((float3x3)unity_ObjectToWorld, v.normal); bright = smoothstep(0.55, 0.97, dot(-to, normalize(d))); bright *= bright; }      // a spot's haze: only seen from in front of it
            #endif
            #if defined(_FLASH)
                float t = _Time.y / _Every + v.more.y, n = floor(t), s = frac(t) * _Every / _Lasts; bright = s < 1 ? 1 - s * s : 0;
                float a = TBRBRandom(n, v.more.y).x * 6.28, sn, cs; sincos(a, sn, cs); k = float2(k.x * cs - k.y * sn, k.x * sn + k.y * cs);
            #endif
                o.pos = bright <= 0 || unity_OrthoParams.w > 0.5 ? float4(2, 2, 2, 1) : UnityWorldToClipPos(eye + (to + (right * k.x + up * k.y) * v.more.x) * far * _Pull);
                o.uv = v.uv; o.c = v.color.rgb * bright;
                return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float4 c = tex2D(_MainTex, i.uv);
                return float4(TBRBFilmGlow(c.rgb * c.a * i.c), 1);
            }
            ENDCG
        }
    }
}
