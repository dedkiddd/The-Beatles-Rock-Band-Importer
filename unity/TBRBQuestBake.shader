// Draws the pictures that TBRBQuest.cs gives to VRChat's own Quest shaders. Only used in the editor, never on an avatar.
// The lighting is TBRBCore.cginc, the same maths as TBRB/Character, on a ball that faces you.
Shader "Hidden/TBRB/QuestBake"
{
    Properties
    {
        _MainTex ("Lens picture", 2D) = "white" {}
        _EyeTex ("Eye reflection", 2D) = "black" {}
        _Cube ("Reflection", Cube) = "black" {}
        _BumpMap ("Normal map", 2D) = "bump" {}
        _SpecTex ("Shine map", 2D) = "white" {}
    }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            CGPROGRAM
            #pragma target 3.0
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"
            #include "TBRBCore.cginc"

            sampler2D _MainTex, _EyeTex, _BumpMap, _SpecTex;
            samplerCUBE _Cube;
            // All colours come in as display (gamma) values, so they're plain vectors: a Color would be turned to linear
            float4 _Spec, _Spec2, _Rim, _Tint, _KeyCol, _FillCol, _KeyDir, _FillDir, _CubeAmbient, _Albedo, _Rect, _AmbCol;
            float _Mode, _Variation, _Power, _RimPower, _RimAlways, _Ambient, _Gain, _CubeAmount, _EyeAmount, _BumpScale, _Whole;

            float3 ToGame (float3 c)   { return LinearToGammaSpace(max(c, 0.0)); }
            float3 FromGame (float3 c) { return GammaToLinearSpace(max(c, 0.0)); }
            float3 EyeAt (float2 uv)   { float4 e = tex2D(_EyeTex, uv); return ToGame(e.rgb) * e.a; }
            float3 CubeAt (float3 d)   { return ToGame(texCUBE(_Cube, d).rgb); }

            #include "TBRBQuestBake.cginc"

            float4 frag (v2f_img i) : SV_Target
            {
                float2 at = _Rect.xy + i.uv * _Rect.zw;     // a piece of a texture, for the sheet
                if (_Mode > 6.5)                        // the shine alone, in real light
                {
                    return float4(max(FromGame(TBRBQuestPart(i.uv, 1)) - FromGame(TBRBQuestPart(i.uv, 0)), 0), 1);
                }
                if (_Mode > 5.5)                        // its shine map: how much of the brightest shine each spot gets. The power: display colours to real light
                {
                    float3 c = ToGame(tex2D(_SpecTex, at).rgb) * _Tint.rgb; return float4(pow(saturate(dot(c, float3(0.2126, 0.7152, 0.0722)) / _Gain), 1.5).xxx, 1);
                }
                if (_Mode > 4.5)                        // its normal map
                {
                    float3 n = UnpackNormal(tex2D(_BumpMap, at)); n.xy *= _BumpScale;
                    return float4(normalize(n) * 0.5 + 0.5, 1);
                }
                if (_Mode > 3.5)                        // its colour
                {
                    float4 t = tex2D(_MainTex, at);
                    return float4(t.rgb * FromGame(_Tint.rgb), t.a);
                }
                if (_Mode > 2.5)                        // see-through things, for Particles/Multiply: white = nothing there
                {
                    float4 t = tex2D(_MainTex, at);
                    // a lens gives back light with its shine, and multiplying can't add any: so it takes that much less away
                    return float4(lerp(float3(1, 1, 1), saturate(t.rgb * FromGame(_Tint.rgb) + FromGame(_Spec.rgb * 0.75)), saturate(t.a * _Tint.a)), 1);
                }
                // _Whole: Quest multiplies real light, the game display colours. Those only agree near white, so for strong shine on dark things this divides
                // real light by real light. _Gain is in real light then too
                if (_Whole > 0.5) return float4(FromGame(TBRBQuestPixel(i.uv)) / (max(FromGame(_Albedo.rgb), 0.0005) * _Gain), 1);
                return float4(FromGame(TBRBQuestPixel(i.uv)), 1);
            }
            ENDCG
        }
    }
}
