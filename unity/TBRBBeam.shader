// A stage lamp's beam: a cone that is brightest through its middle and fades along its length. An estimate of the game's
// look (its own beams are drawn facing the camera), using the game's sizes and colour.
Shader "TBRB/Beam"
{
    Properties { _Tint ("Colour, strength in alpha (display colour)", Vector) = (0.45, 0.45, 0.45, 0.4) _Soft ("Softness", Range(0.5, 6)) = 2.5 _Measured ("Shaped as measured in the game", Float) = 0 _Fog ("Smoke in it", 2D) = "gray" {} [HideInInspector] _GradeMul ("", Vector) = (1,1,1,0) [HideInInspector] _GradeAdd ("", Vector) = (0,0,0,0) [HideInInspector] _GradeMix ("", Vector) = (0,0,0,0) }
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
            #include "TBRBAir.cginc"
            sampler2D _Fog; float4 _Tint; float _Measured, _Soft, _UdonTBRBDark;
            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; float4 color : COLOR; float4 lamp : TEXCOORD1; float4 way : TEXCOORD2; UNITY_VERTEX_INPUT_INSTANCE_ID };      // the smoky kind: where the lamp hangs and its width, which way it shines (as long as the beam) and how fast it widens
            struct v2f { float4 pos : SV_POSITION; float3 n : TEXCOORD0; float3 v : TEXCOORD1; float along : TEXCOORD2; nointerpolation float4 lamp : TEXCOORD3; nointerpolation float4 way : TEXCOORD4; float3 c : COLOR; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                float3 w = mul(unity_ObjectToWorld, v.vertex).xyz; o.pos = UnityWorldToClipPos(w); o.n = UnityObjectToWorldNormal(v.normal); o.v = _WorldSpaceCameraPos - w; o.along = v.uv.y; o.c = v.color.rgb * 1.4 * (1 - _UdonTBRBDark * v.color.a);       // alpha 0: a lamp that stays on
                float k = length(unity_ObjectToWorld._m00_m10_m20); o.lamp = float4(mul(unity_ObjectToWorld, float4(v.lamp.xyz, 1)).xyz, v.lamp.w * k); o.way = float4(mul((float3x3)unity_ObjectToWorld, v.way.xyz), v.way.w); return o;
            }
            // The Cavern's, measured across the beams in two of the game's pictures: a soft round beam that fans out from the lamp, and the
            // smoke in it decides where it's bright and how far it reaches, so its edges are never straight
            float Smoky(v2f i)
            {
                float3 eye = _WorldSpaceCameraPos, way = -normalize(i.v), w = eye - i.lamp.xyz; float len = length(i.way.xyz); float3 D = i.way.xyz / len;
                float wa = dot(w, D), here = (i.lamp.w + i.way.w * max(wa, 0)) * 2.1; bool inside = wa > 0 && wa < len && dot(w, w) - wa * wa < here * here;
                if (dot(i.n, i.v) < 0 && !inside) return 0;              // the front of the cone draws it, the back only when you stand in it
                float da = dot(way, D), A = max(1 - da * da, 0.02), B = dot(way, w) - da * wa, near = -B / A, al = wa + da * near, off = max(dot(w, w) - wa * wa - B * B / A, 0);
                float3 c = eye + way * near; float s = i.lamp.y * 7;
                float n1 = tex2Dlod(_Fog, float4(float2(c.x + c.z, c.y) * 0.33 + _Time.y * float2(0.02, -0.008) + s, 0, 1)).r, n2 = tex2Dlod(_Fog, float4(float2(c.x - c.z, c.y) * 0.23 + _Time.y * float2(-0.012, 0.006) + s * 0.7, 0, 1)).r;
                float wide = 0.72 * (i.lamp.w + i.way.w * max(al, 0)) * (0.95 + 0.3 * n1); al /= len;
                // thinner for whoever stands in it, so the stage isn't a wall of fog
                float thin = smoothstep(0.25, 1, sqrt(max(dot(w, w) - wa * wa, 0)) / here); thin = lerp(0.3, 1, max(thin, 1 - smoothstep(-0.2, 0.4, wa) * smoothstep(0.5, -0.2, wa - len)));
                return thin * step(0, al) * exp(-off / (wide * wide)) * sqrt(smoothstep(0, 0.12, al)) * smoothstep(1, 0.38, al) * (0.55 + 0.95 * n2) * 0.5 * (1 + TBRBErf(near * sqrt(A) / wide));
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(UNITY_STEREO_MULTIVIEW_ENABLED)
                unity_StereoEyeIndex = i.stereoTargetEyeIndex > 0.5 ? 1 : 0;       // a Quest: Unity chops .9999 to the wrong eye and -.0001 to garbage, which is static wherever a pixel asks where the eye is
            #endif
                float f = saturate(dot(normalize(i.n), normalize(i.v)));
                float a = pow(f, _Soft) * saturate(i.along / 0.1) * pow(saturate(1 - i.along), 1.5);
                // as measured in the game: brightness falls evenly from the middle to the edge, and from a seventh of the way down to the end
                if (_Measured > 0.5) a = (1 - sqrt(max(1 - f * f, 0))) * smoothstep(0, 0.14, i.along) * saturate(1 - (i.along - 0.14) / 1.05);
                if (_Measured > 1.5) a = Smoky(i);
                return float4(TBRBFilmGlow(min(_Tint.rgb * _Tint.a * i.c * a, 1)), 1);
            }
            ENDCG
        }
    }
}
