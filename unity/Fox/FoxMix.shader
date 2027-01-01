// Two looks at once, each between two of its moments: (row, row, how far) and how far the second look has taken over
Shader "Hidden/Fox/Mix"
{
    Properties { _Table ("", 2D) = "black" {} _Spots ("", Float) = 94 _A ("", Vector) = (0,0,0,0) _B ("", Vector) = (0,0,0,0) }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #include "UnityCG.cginc"
            Texture2D_float _Table; float4 _Table_TexelSize, _A, _B; float _Spots;
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };
            v2f vert(appdata_img v) { v2f o; o.pos = UnityObjectToClipPos(v.vertex); o.uv = v.texcoord; return o; }
            float4 Cell(int x, float y) { return _Table.Load(int3(x, (int)(y + 0.5), 0)); }
            // a turn can be written down in two ways: take the one that's nearer, or the light goes the long way round
            float4 Mixed(int x, float a, float b, float k, bool turn) { float4 p = Cell(x, a), q = Cell(x, b); if (turn && dot(p, q) < 0) q = -q; p = lerp(p, q, k); return turn ? normalize(p) : p; }
            float4 frag(v2f i) : SV_Target
            {
                int x = (int)(i.uv.x * _Table_TexelSize.z); bool turn = x < (int)(_Spots * 2 + 0.5) && (x & 1) == 1;
                float4 a = Mixed(x, _A.x, _A.y, _A.z, turn), b = Mixed(x, _B.x, _B.y, _B.z, turn); if (turn && dot(a, b) < 0) b = -b;
                a = lerp(a, b, _B.w); return turn ? normalize(a) : a;
            }
            ENDCG
        }
    }
}
