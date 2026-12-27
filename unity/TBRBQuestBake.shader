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

            sampler2D _MainTex, _EyeTex, _BumpMap;
            samplerCUBE _Cube;
            // All colours come in as display (gamma) values, so they're plain vectors: a Color would be turned to linear
            float4 _Spec, _Spec2, _Rim, _Tint, _KeyCol, _FillCol, _KeyDir, _FillDir, _CubeAmbient, _Albedo, _Rect, _AmbCol;
            float _Mode, _Variation, _Power, _RimPower, _RimAlways, _Ambient, _Gain, _CubeAmount, _EyeAmount, _BumpScale;

            float3 ToGame (float3 c)   { return LinearToGammaSpace(max(c, 0.0)); }
            float3 FromGame (float3 c) { return GammaToLinearSpace(max(c, 0.0)); }
            float3 EyeAt (float2 uv)   { float4 e = tex2D(_EyeTex, uv); return ToGame(e.rgb) * e.a; }
            float3 CubeAt (float3 d)   { return ToGame(texCUBE(_Cube, d).rgb); }

            #include "TBRBQuestBake.cginc"

            float4 frag (v2f_img i) : SV_Target
            {
                float2 at = _Rect.xy + i.uv * _Rect.zw;     // a piece of a texture, for the sheet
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
                    return float4(lerp(float3(1, 1, 1), t.rgb * FromGame(_Tint.rgb), saturate(t.a * _Tint.a)), 1);
                }
                return float4(FromGame(TBRBQuestPixel(i.uv)), 1);
            }
            ENDCG
        }
    }
}
