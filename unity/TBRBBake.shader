// Used by TBRBQuest.cs only while it makes a Quest avatar: draws a TBRB/Character material's textures into an atlas, and the
// game's reflections into matcaps. Nothing on an avatar uses this.
Shader "Hidden/TBRB/Bake"
{
    Properties
    {
        _MainTex ("", 2D) = "white" {}
        _Color ("", Color) = (1,1,1,1)
        _BumpMap ("", 2D) = "bump" {}
        _DetailMap ("", 2D) = "bump" {}
        _SpecMap ("", 2D) = "white" {}
        _EyeTex ("", 2D) = "black" {}
        _Cube ("", Cube) = "black" {}
        _SpecRGB ("", Color) = (0,0,0,1)
        _Spec2RGB ("", Color) = (0,0,0,1)
        _FurRoots ("", Color) = (1,1,1,1)
        _FurEnds ("", Color) = (1,1,1,1)
    }
    CGINCLUDE
    #include "UnityCG.cginc"
    sampler2D _MainTex, _BumpMap, _DetailMap, _SpecMap, _EyeTex; samplerCUBE _Cube;
    float4 _Color, _SpecRGB, _Spec2RGB, _Tint, _FurRoots, _FurEnds, _FurShape;
    float _Console, _Variation, _DetailTiling, _DetailStrength, _DeNormal, _Shade, _Plain, _Mirror, _Hue, _Fur, _Gain;
    struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };
    v2f vert (float4 v : POSITION, float2 uv : TEXCOORD0) { v2f o; o.pos = UnityObjectToClipPos(v); o.uv = uv; return o; }
    float3 G (float3 c) { return LinearToGammaSpace(max(c, 0)); }
    float3 L (float3 c) { return GammaToLinearSpace(max(c, 0)); }
    float3 Bump (sampler2D t, float2 uv)
    {
        float4 c = tex2D(t, uv); if (_Console > .5) return float3(c.xy * 2 - 1, c.z);
        float2 n = UnpackNormal(c).xy; return float3(n, saturate(1 - dot(n, n)));
    }
    float3 Normal (float2 uv)
    {
        float3 n = Bump(_BumpMap, uv), d = Bump(_DetailMap, uv * _DetailTiling) * _DetailStrength;
        if (_Variation > .5 && _Variation < 1.5) d *= .35;                      // pores only show in the shine in the game
        return normalize(float3((n.xy + d.xy) * (1 - _DeNormal), max(n.z + d.z, .05)));
    }
    // The game's shine on hair is so sharp that every strand has a line of its own: bright down its middle, nothing in the grooves.
    // A matcap is soft, so those lines go in here
    float Strands (float2 uv)
    {
        if (_Variation < 1.5) return 1;
        float3 n = Bump(_BumpMap, uv); float across = abs(n.x) / max(length(n), .05); return 5 * lerp(.12, 2.3, pow(saturate(1 - across * 2.4), 2.5));       // times 5 so the matcap needn't go past white, HairShine measures around it
    }
    // The game adds its shine to the finished colour as you see it (gamma). Toon Standard adds it in linear light, where the same
    // amount shows less on something bright. So this is the difference it makes on this very spot
    float3 Shine (float2 uv)
    {
        float3 a = G(tex2D(_MainTex, uv).rgb * _Color.rgb), c = G(tex2D(_SpecMap, uv).rgb) * saturate(G(_SpecRGB.rgb) + (_Variation > 1.5 ? .6 * G(_Spec2RGB.rgb) : 0)) * max(_Gain, 1) + _Mirror;
        return (L(saturate(a + c)) - L(a)) * Strands(uv);
    }
    ENDCG
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass { CGPROGRAM                                                        // 0: colour
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target
            {
                float4 t = tex2D(_MainTex, i.uv); float3 c = t.rgb * _Color.rgb;
                // fur: the alpha says how high the strand on this spot reaches. Where it's short you look down at the dark roots
                if (_Fur > .5) { float high = pow(saturate(t.a), 1 / (1 + 2 * _FurShape.w)); c = L(G(c) * lerp(G(_FurRoots.rgb), G(_FurEnds.rgb), high) * lerp(.72, 1.04, high)); }
                if (_Shade > 0)                                                 // the bright look has no normal map: its folds are painted in
                {
                    float3 n = Normal(i.uv), to = normalize(float3(.25, .5, .83)); float4 s = tex2D(_SpecMap, i.uv);
                    float shade = clamp(dot(n, to) / to.z, .45, 1.3), shine = pow(saturate(dot(reflect(float3(0, 0, -1), n), to)), 12);
                    c = L(saturate(G(c) * lerp(1, shade, _Shade) + G(s.rgb) * G(_SpecRGB.rgb) * (shine * .35 + (_Gain > 1 ? .75 : 0)) * _Shade));
                }
                return float4(c, 1);
            } ENDCG }
        Pass { CGPROGRAM                                                        // 1: normal map
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target { return _Plain > .5 ? float4(.5, .5, 1, 1) : float4(Normal(i.uv) * .5 + .5, 1); } ENDCG }
        Pass { CGPROGRAM                                                        // 2: how much shine
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target
            {
                if (_Plain > .5) return _Tint;
                float3 d = Shine(i.uv); if (_Hue > .5) return float4(LinearToGammaSpace(d), 1); float v = saturate(dot(d, .3333)); return float4(v, v, v, 1);
            } ENDCG }
        Pass { CGPROGRAM                                                        // 3: a ball with the reflection cube map round it
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target
            {
                float2 p = i.uv * 2 - 1; p *= min(1, .995 / max(length(p), 1e-4)); float3 n = float3(p, sqrt(saturate(1 - dot(p, p))));
                float3 r = reflect(float3(0, 0, -1), n); return float4(texCUBE(_Cube, float3(-r.x, r.y, r.z)).rgb * _Tint.rgb, 1);
            } ENDCG }
        Pass { CGPROGRAM                                                        // 4: the same with the eyes' reflection
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target
            {
                float2 p = i.uv * 2 - 1; p *= min(1, .995 / max(length(p), 1e-4)); float3 n = float3(p, sqrt(saturate(1 - dot(p, p))));
                float4 e = tex2D(_EyeTex, reflect(float3(0, 0, -1), n).xy * .5 + .5); return float4(L(G(e.rgb) * e.a), 1);
            } ENDCG }
        Pass { CGPROGRAM                                                        // 5: alpha only, to cut with
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target { float a = tex2D(_MainTex, i.uv).a; return float4(a, a, a, a); } ENDCG }
        Pass { CGPROGRAM                                                        // 6: the shine itself and how sharp it is, to average
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target { float4 s = tex2D(_SpecMap, i.uv); return float4(G(s.rgb) * saturate(G(_SpecRGB.rgb) + (_Variation > 1.5 ? .6 * G(_Spec2RGB.rgb) : 0)), s.a); } ENDCG }
        Pass { ZWrite On ZTest LEqual Cull Back CGPROGRAM                       // 7: which way his hair faces, seen from the camera
            #pragma vertex vn
            #pragma fragment frag
            struct a2 { float4 v : POSITION; float3 n : NORMAL; float4 t : TANGENT; float2 uv : TEXCOORD0; };
            struct v2 { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 n : TEXCOORD1; float4 t : TEXCOORD2; };
            v2 vn (a2 v) { v2 o; o.pos = UnityObjectToClipPos(v.v); o.uv = v.uv; o.n = UnityObjectToWorldNormal(v.n); o.t = float4(UnityObjectToWorldDir(v.t.xyz), v.t.w * unity_WorldTransformParams.w); return o; }
            float4 frag (v2 i) : SV_Target
            {
                float3 n = Normal(i.uv), N = normalize(i.n), T = normalize(i.t.xyz), B = cross(N, T) * i.t.w;
                return float4(normalize(mul((float3x3)UNITY_MATRIX_V, normalize(T * n.x + B * n.y + N * n.z))) * .5 + .5, 1);
            } ENDCG }
        Pass { ZWrite On ZTest LEqual Cull Back CGPROGRAM                       // 8: his hair's colour, solid
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target { return float4(tex2D(_MainTex, i.uv).rgb * _Color.rgb, 1); } ENDCG }
        Pass { ZWrite On ZTest LEqual Cull Back CGPROGRAM                       // 9: pass 2, solid
            #pragma vertex vert
            #pragma fragment frag
            float4 frag (v2f i) : SV_Target
            { float v = saturate(dot(Shine(i.uv), .3333)); return float4(v, v, v, 1);
            } ENDCG }
    }
}
