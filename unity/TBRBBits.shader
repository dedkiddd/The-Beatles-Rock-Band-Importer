// What floats in the air of a performance space: sparkles on a curtain, fog. Every particle's life is worked out beforehand (unity_green.py) and sits in one
// mesh, and this moves them by the clock, turned to whoever looks. No particle system, no script. Also the flowers that a lamp's little camera films.
Shader "TBRB/Bits"
{
    Properties
    {
        [NoScaleOffset] _MainTex ("Picture", 2D) = "white" {}
        _Color ("Colour", Vector) = (1,1,1,1) _Ambient ("Ambient", Vector) = (1,1,1,0) _Long ("Loop", Float) = 10 _Force ("Pull a frame", Vector) = (0,0,0,0)
        [Toggle(_AIR)] _Air ("The venue's film colours", Float) = 0 _Add ("Adds light", Float) = 0
        _GradeMul ("", Vector) = (1,1,1,0) _GradeAdd ("", Vector) = (0,0,0,0) _GradeMix ("", Vector) = (0,0,0,0)
        _Src ("", Float) = 5 _Dst ("", Float) = 10
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "IgnoreProjector"="True" "DisableBatching"="True" "ForceNoShadowCasting"="True" }
        Pass
        {
            Blend [_Src] [_Dst] ZWrite Off Cull Off ColorMask RGB
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #pragma shader_feature_local _AIR
            #include "UnityCG.cginc"
            #include "TBRBAir.cginc"
            sampler2D _MainTex; float4 _Color, _Ambient, _Force; float _Long, _Add;
            // a = born, lives (frames), size, grows by   b = place, angle   c = speed, turn a frame   normal = grows until, shrinks from, middle colour at
            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; float4 a : TEXCOORD1, b : TEXCOORD2, c : TEXCOORD3, d : TEXCOORD4, e : TEXCOORD5, f : TEXCOORD6; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float4 color : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                float now = frac(_Time.y / _Long) * _Long, age = now - v.a.x; if (age < 0 && v.a.x + v.a.y / 30 > _Long) age += _Long;       // still there from the loop before
                age *= 30; float u = age / v.a.y; if (u < 0 || u >= 1) { o.pos = float4(2, 2, 2, 1); return o; }
                float3 p = v.b.xyz + v.c.xyz * age + .5 * _Force.xyz * age * age; float g = v.normal.x, s = v.normal.y, m = v.normal.z;
                float size = (v.a.z + v.a.w * saturate((u - g) / max(s - g, 1e-5))) * (u < g ? u / g : 1) * (u > s ? (1 - u) / max(1 - s, 1e-5) : 1), sn, cs; sincos(v.b.w + v.c.w * age, sn, cs);
                size *= length(float3(unity_ObjectToWorld._m00, unity_ObjectToWorld._m10, unity_ObjectToWorld._m20)); float2 q = (v.uv - .5) * size; q = float2(q.x * cs - q.y * sn, q.x * sn + q.y * cs);
                // both eyes see it from the same side
            #if defined(USING_STEREO_MATRICES)
                float3 eye = (unity_StereoWorldSpaceCameraPos[0] + unity_StereoWorldSpaceCameraPos[1]) * .5;
            #else
                float3 eye = _WorldSpaceCameraPos;
            #endif
                float3 w = mul(unity_ObjectToWorld, float4(p, 1)).xyz, to = normalize(w - eye), right = normalize(cross(abs(to.y) > .98 ? UNITY_MATRIX_V[1].xyz : float3(0, 1, 0), to)), up = cross(to, right);
                o.pos = UnityWorldToClipPos(w + right * q.x + up * q.y); o.uv = v.uv;
                o.color = (u < m ? lerp(v.d, v.e, u / max(m, 1e-5)) : lerp(v.e, v.f, (u - m) / max(1 - m, 1e-5))) * _Color * float4(_Ambient.rgb, 1); return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                float4 c = saturate(tex2D(_MainTex, i.uv) * i.color); if (_Add > .5) { c.rgb *= c.a; c.a = 1; }       // the game fades display colours before it adds them
            #if defined(_AIR)
                c.rgb = _Add > .5 ? TBRBFilmGlow(c.rgb) : GammaToLinearSpace(TBRBFilm(c.rgb));
            #endif
                return c;
            }
            ENDCG
        }
    }
}
