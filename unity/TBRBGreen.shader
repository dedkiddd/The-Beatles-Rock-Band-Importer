// What stands in a green screen: the game's sums for its little scenes, worked out in display colours. Only the green screens' own
// small camera sees these (TBRBGreen.cs). The numbers are moved by each scene's one looping clip.
Shader "TBRB/Green"
{
    Properties
    {
        [NoScaleOffset] _MainTex ("Picture", 2D) = "white" {}
        _Color ("Colour", Vector) = (1,1,1,1) _Tint ("Layer colour", Vector) = (1,1,1,1) _UV ("Picture turn and size", Vector) = (1,0,0,1) _Move ("Picture moved", Vector) = (0,0,0,0)
        _Ambient ("Ambient", Vector) = (1,1,1,0)
        _L0 ("", Vector) = (0,0,0,-1) _L1 ("", Vector) = (0,0,0,-1) _L2 ("", Vector) = (0,0,0,-1)          // place (or way), kind
        _C0 ("", Vector) = (0,0,0,1) _C1 ("", Vector) = (0,0,0,1) _C2 ("", Vector) = (0,0,0,1) _R0 ("", Vector) = (1,0,1,0) _R1 ("", Vector) = (1,0,0,0)      // colour; reach and where it starts to fade
        _A0 ("", Vector) = (1,0,0,0) _A1 ("", Vector) = (0,1,0,0) _A2 ("", Vector) = (0,0,1,0) _AV ("", Vector) = (0,0,0,0)
        _Bend ("Second shape", Float) = 0 _Cut ("Cut at", Float) = 0 _Prelit ("Own corner colours", Float) = 0 _Wrap ("Picture repeats", Float) = 1
        _Clock ("Seconds", Float) = 0 _Long ("Loop", Float) = 10 _Force ("Pull a frame", Vector) = (0,0,0,0) _Part ("Particles, lined up, stretched by", Vector) = (0,0,0,0)
        _Flip ("Filmed dancer: across, down, frames, a second", Vector) = (1,1,0,1)
        _Src ("", Float) = 5 _Dst ("", Float) = 10 _Op ("", Float) = 0 _ZWrite ("", Float) = 0 _ZTest ("", Float) = 4 _Cull ("", Float) = 0
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "IgnoreProjector"="True" }
        Pass
        {
            Blend [_Src] [_Dst] BlendOp [_Op] ZWrite [_ZWrite] ZTest [_ZTest] Cull [_Cull] ColorMask RGB
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #include "UnityCG.cginc"
            #include "TBRBDancer.cginc"
            sampler2D _MainTex; float4 _Color, _Tint, _UV, _Move, _Ambient, _L0, _L1, _L2, _C0, _C1, _C2, _R0, _R1, _A0, _A1, _A2, _AV, _Force, _Part, _Flip; float _Bend, _Cut, _Prelit, _Wrap, _Clock, _Long;
            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; float4 color : COLOR; float4 a : TEXCOORD1, b : TEXCOORD2, c : TEXCOORD3, d : TEXCOORD4, e : TEXCOORD5, f : TEXCOORD6; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float4 color : TEXCOORD1; };

            float3 Lamp(float3 p, float3 n, float4 L, float3 C, float2 R)
            {
                if (L.w < -.5) return 0;
                float3 to = L.xyz - p; float d = length(to); float3 way = L.w > .5 && L.w < 1.5 ? -L.xyz : to / max(d, 1e-5);
                return C * saturate(dot(n, way)) * (L.w > .5 && L.w < 1.5 ? 1 : saturate((R.x - d) / max(R.x - R.y, 1e-4)));
            }
            // a particle: a = born, lives (frames), size, grows by   b = place, angle   c = speed, turn a frame   normal = grows until, shrinks from, middle colour at
            v2f Bit(appdata v)
            {
                v2f o = (v2f)0; float age = _Clock - v.a.x; if (age < 0 && v.a.x + v.a.y / 30 > _Long) age += _Long;       // still there from the loop before
                age *= 30; float u = age / v.a.y; if (u < 0 || u >= 1) { o.pos = float4(0, 0, -10, 1); o.uv = 0; o.color = 0; return o; }
                float3 p = v.b.xyz + v.c.xyz * age + .5 * _Force.xyz * age * age, way = v.c.xyz + _Force.xyz * age; float g = v.normal.x, s = v.normal.y, m = v.normal.z;
                float size = (v.a.z + v.a.w * saturate((u - g) / max(s - g, 1e-5))) * (u < g ? u / g : 1) * (u > s ? (1 - u) / max(1 - s, 1e-5) : 1), turn = v.b.w + v.c.w * age, long_ = 1;
                if (_Part.y > .5)
                {
                    float2 w = (p.xy + way.xy) / max(p.z + way.z, .05) - p.xy / max(p.z, .05); turn = atan2(w.y, w.x);
                    long_ = 1 + length(way) * _Part.z / max(size, 1e-5);
                }
                float sn, cs; sincos(turn, sn, cs); float2 q = (v.uv - .5) * size * float2(long_, 1);
                p.xy += float2(q.x * cs - q.y * sn, q.x * sn + q.y * cs); o.pos = UnityWorldToClipPos(mul(unity_ObjectToWorld, float4(p, 1)).xyz); o.uv = float2(v.uv.x, 1 - v.uv.y);
                o.color = (u < m ? lerp(v.d, v.e, u / max(m, 1e-5)) : lerp(v.e, v.f, (u - m) / max(1 - m, 1e-5))) * _Color * float4(_Ambient.rgb, 1); return o;
            }
            v2f vert(appdata v)
            {
                if (_Part.x > .5) return Bit(v);
                v2f o; float3 w = mul(unity_ObjectToWorld, float4(lerp(v.vertex.xyz, v.a.xyz, _Bend), 1)).xyz; o.pos = UnityWorldToClipPos(w);
                float3 p = w - _WorldSpaceCameraPos, n = normalize(UnityObjectToWorldNormal(v.normal) + float3(0, 1e-6, 0));       // that camera is never turned
                float2 t = v.uv - .5; o.uv = float2(t.x * _UV.x + t.y * _UV.z, t.x * _UV.y + t.y * _UV.w) + .5 + _Move.xy;      // the game turns and sizes a picture round its middle
                o.color = _Prelit > .5 ? float4(v.color.rgb, v.color.a * _Color.a) : _Color * _Tint;
                o.color.rgb *= min(1, _Ambient.rgb + Lamp(p, n, _L0, _C0.rgb, _R0.xy) + Lamp(p, n, _L1, _C1.rgb, _R0.zw) + Lamp(p, n, _L2, _C2.rgb, _R1.xy));
                return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                float2 uv = _Wrap > .5 ? i.uv : saturate(i.uv); float4 c = (_Flip.z > .5 ? float4(.89, .859, .859, Dancer(_MainTex, i.uv, _Flip, _Time.y)) : tex2D(_MainTex, float2(uv.x, 1 - uv.y))) * i.color;
                clip(c.a - _Cut); c.rgb = saturate(c.r * _A0.rgb + c.g * _A1.rgb + c.b * _A2.rgb + _AV.rgb); c.a = saturate(c.a); return c;
            }
            ENDCG
        }
    }
}
