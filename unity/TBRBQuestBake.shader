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
        _CapTex ("Matcap", 2D) = "white" {}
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

            sampler2D _MainTex, _EyeTex, _BumpMap, _SpecTex, _CapTex;
            samplerCUBE _Cube;
            // All colours come in as display (gamma) values, so they're plain vectors: a Color would be turned to linear
            float4 _Spec, _Spec2, _Rim, _Tint, _KeyCol, _FillCol, _KeyDir, _FillDir, _CubeAmbient, _Albedo, _Rect, _AmbCol, _SpecTint, _Spec2Tint;
            float _Mode, _Variation, _Power, _RimPower, _RimAlways, _Ambient, _Gain, _CubeAmount, _EyeAmount, _BumpScale, _Whole, _PowerMax, _Room, _Grey;

            float3 ToGame (float3 c)   { return LinearToGammaSpace(max(c, 0.0)); }
            float3 FromGame (float3 c) { return GammaToLinearSpace(max(c, 0.0)); }
            float3 EyeAt (float2 uv)   { float4 e = tex2D(_EyeTex, uv); return ToGame(e.rgb) * e.a; }
            float3 CubeAt (float3 d)   { return ToGame(texCUBE(_Cube, d).rgb); }

            #include "TBRBQuestBake.cginc"

            // Painted: Quest shows texture x lerp(1, matcap, mask). This finds the texture colour (a) and mask (m) that come closest to the game's own light
            // on this spot, over all the ways it can face you. So a button gets a button's shine and wool gets wool's, from one matcap
            void Paint (float3 albedo, float3 spec, float3 spec2, float power, out float3 a, out float m)
            {
                TBRBSurface s; s.variation = _Variation; s.albedo = albedo; s.specular = spec; s.power = power; s.specular2 = spec2; s.rim = _Rim.rgb; s.rimPower = _RimPower; s.rimAlways = _RimAlways;
                float3 V = float3(0, 0, 1), kd = normalize(_KeyDir.xyz * float3(-1, 1, 1)), fd = normalize(_FillDir.xyz * float3(-1, 1, 1)), sT = 0, sM = 0, sMM = 0, sMT = 0; float n = 0;
                [loop] for (int k = 0; k < 64; k++)
                {
                    float z = sqrt((k + 0.5) / 64.0), ang = k * 2.3999632, q = sqrt(1 - z * z); float3 N = float3(q * cos(ang), q * sin(ang), z);      // as much of each as you see of a ball
                    s.nDiffuse = N; s.nDetail = N; s.strand = normalize(float3(0, 1, 0) - N * N.y + float3(1e-4, 0, 0)); float3 d = 0, e = 0, r = 0;
                    TBRBLight(s, V, kd, _KeyCol.rgb, d, e, r); TBRBLight(s, V, fd, _FillCol.rgb, d, e, r);
                    float3 T = FromGame(saturate(TBRBCombine(s, _Ambient.xxx, 0, d, e, r))), M = tex2Dlod(_CapTex, float4(N.xy * 0.5 + 0.5, 0, 0)).rgb;
                    sT += T; sM += M; sMM += M * M; sMT += M * T; n += 1;
                }
                // the material's colour makes the texture up to _Room times brighter, which leaves space for bright cloth with a brighter shine. Try each amount of shine with the best colour that fits, and keep the closest, with the overall colour counting most
                float least = 1e9; a = 0; m = 0;
                [loop] for (int j = 0; j <= 20; j++)
                {
                    float q = j / 20.0; float3 w = (1 - q) + q * sM / n, ww = (1 - q) * (1 - q) + 2 * q * (1 - q) * sM / n + q * q * sMM / n, tw = ((1 - q) * sT + q * sMT) / n, t = sT / n;
                    float3 c = clamp((tw + 4 * t * w) / max(ww + 4 * w * w, 1e-5), 0, _Room), miss = c * w - t; float off = dot(c * c * ww - 2 * c * tw + 4 * miss * miss, 1);
                    if (off < least) { least = off; a = c; m = q; }
                }
            }

            float4 frag (v2f_img i) : SV_Target
            {
                float2 at = _Rect.xy + i.uv * _Rect.zw;     // a piece of a texture, for the sheet
                if (_Mode > 7.5)                        // 8: the painted colour, 9: its mask
                {
                    float4 t = tex2D(_MainTex, at), g = tex2D(_SpecTex, at); float3 sm = ToGame(g.rgb), a; float m;
                    Paint(ToGame(t.rgb) * _Tint.rgb, sm * _SpecTint.rgb, sm * _Spec2Tint.rgb, g.a * _PowerMax, a, m); return _Mode > 8.5 ? float4(m.xxx, 1) : float4(a / _Room, t.a);
                }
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
                // _Grey: how bright, without the hue. One matcap serves every colour on a piece, and blue shine times red cloth would be black
                if (_Grey > 0.5) { float3 l = float3(0.2126, 0.7152, 0.0722); return float4((dot(FromGame(TBRBQuestPixel(i.uv)), l) / (max(dot(FromGame(_Albedo.rgb), l), 0.0005) * _Gain)).xxx, 1); }
                if (_Whole > 0.5) return float4(FromGame(TBRBQuestPixel(i.uv)) / (max(FromGame(_Albedo.rgb), 0.0005) * _Gain), 1);
                return float4(FromGame(TBRBQuestPixel(i.uv)), 1);
            }
            ENDCG
        }
    }
}
