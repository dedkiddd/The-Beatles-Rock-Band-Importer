// The 94 stage lights, each turned by the look that's on. Three kinds of mesh, one draw call each:
//   _CAN    the housings     _BEAM   the light in the air, a cone that fades     _FLARE   the glare when one points at you
Shader "Fox/Stage"
{
    Properties
    {
        _MainTex ("Picture", 2D) = "white" {} _Strength ("Strength", Range(0, 3)) = 1 _Size ("Glare size (metres)", Float) = 0.5
        [NoScaleOffset] _Now ("", 2D) = "black" {} [NoScaleOffset] _Table ("", 2D) = "black" {} _Row0 ("Look in the editor", Float) = 0 [HideInInspector] _Spots ("", Float) = 94
        [HideInInspector] _Src ("", Float) = 1 [HideInInspector] _Dst ("", Float) = 0 [HideInInspector] _ZWrite ("", Float) = 1 [HideInInspector] _Cull ("", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "IgnoreProjector"="True" "DisableBatching"="True" }
        Pass
        {
            Blend [_Src] [_Dst] ZWrite [_ZWrite] Cull [_Cull]
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma shader_feature_local _CAN _BEAM _FLARE
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "FoxLook.cginc"
            sampler2D _MainTex; float _Strength, _Size, _UdonFoxHaze;       // haze: 1 = somebody turned the beams off for himself
            // vertex: in the light's own space (it shines down -z). at = where it hangs, and which one. size = how long the beam is and its width at both ends
            struct appdata { float3 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; float4 at : TEXCOORD1; float4 size : TEXCOORD2; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 n : TEXCOORD1; float3 v : TEXCOORD2; float3 c : COLOR; UNITY_VERTEX_OUTPUT_STEREO };
            float3 Eye()
            {
            #if defined(USING_STEREO_MATRICES)
                return (unity_StereoWorldSpaceCameraPos[0] + unity_StereoWorldSpaceCameraPos[1]) * 0.5;
            #else
                return _WorldSpaceCameraPos;
            #endif
            }
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                int i = (int)(v.at.w + 0.5); float4 col = 0, q = float4(0, 0, 0, 1); if (v.at.w > -0.5) { col = FoxCell(i * 2); q = FoxCell(i * 2 + 1); } col *= 1 - _UdonFoxHouse.z;
                o.uv = v.uv; o.c = col.rgb; float3 w, n = FoxTurn(q, v.normal);
            #if defined(_BEAM)
                float r = lerp(v.size.y, v.size.z, v.vertex.z); w = v.at.xyz + FoxTurn(q, float3(v.vertex.xy * r, -v.vertex.z * v.size.x)); n = FoxTurn(q, v.normal);
                if (max(col.r, max(col.g, col.b)) < 0.004 || _UdonFoxHaze > 0.5) w = v.at.xyz;      // off: nothing to draw
            #elif defined(_FLARE)
                float3 way = FoxTurn(q, float3(0, 0, -1)), from = v.at.xyz + way * 0.22, to = Eye() - from; float far = length(to); to /= far; float face = dot(way, to);
                float3 x = normalize(cross(float3(0, 1, 0), to)), y = cross(to, x); float k = smoothstep(0.1, 0.95, face), big = _Size * (0.35 + 0.65 * k) * (v.size.w > 0.5 ? 1.5 : 1) * (1 + far * 0.02);
                w = from + to * 0.1 + (x * v.vertex.x + y * v.vertex.y) * big; if (col.a < 0.01) w = from; o.c = col.rgb * (0.12 + 0.88 * k * k);
            #else
                w = v.at.xyz + FoxTurn(q, v.vertex); o.c = col.rgb * saturate(-v.normal.z);          // the glass end glows
            #endif
                o.pos = UnityWorldToClipPos(w); o.n = n; o.v = _WorldSpaceCameraPos - w; return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(_BEAM)
                // measured in The Beatles: Rock Band, whose beams are the same: falls evenly from the middle to the edge, and from a seventh of the way down to the end
                float f = saturate(abs(dot(normalize(i.n), normalize(i.v)))), a = (1 - sqrt(max(1 - f * f, 0))) * smoothstep(0, 0.1, i.uv.y) * saturate(1 - (i.uv.y - 0.1) / 0.9); a *= smoothstep(0.3, 2.5, length(i.v));
                return float4(GammaToLinearSpace(saturate(i.c * a * _Strength)), 1);
            #elif defined(_FLARE)
                float4 g = tex2D(_MainTex, i.uv); return float4(GammaToLinearSpace(saturate(g.rgb * g.a * i.c * _Strength)), 1);      // the lamp's round shape is in its alpha
            #else
                float3 c = tex2D(_MainTex, i.uv).rgb * (0.16 + _UdonFoxHouse.y + 0.12 * saturate(normalize(i.n).y)) + i.c * 0.7; return float4(GammaToLinearSpace(saturate(c)), 1);
            #endif
            }
            ENDCG
        }
    }
}
