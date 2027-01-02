// The green screen itself: everything you'd see past the furniture. On a screen and in VRChat's cameras the picture is locked to the view,
// as in the game. In a headset that would be sickening, so there it's a still dome round the room, the picture going round it mirrored.
Shader "TBRB/Green Sky"
{
    Properties { [NoScaleOffset] _MainTex ("Picture", 2D) = "black" {} _Middle ("Middle of the dome, and how wide", Vector) = (-2, 1.6, -1, 9) [Toggle] _Dome ("Show the dome here too", Float) = 0
        [HideInInspector] _Film ("A film over it", Float) = 0 [HideInInspector] _FilmR ("", Vector) = (1,0,0,0) [HideInInspector] _FilmG ("", Vector) = (0,1,0,0) [HideInInspector] _FilmB ("", Vector) = (0,0,1,0) }
    SubShader
    {
        Tags { "Queue"="Geometry+480" "IgnoreProjector"="True" }          // after what stands in front of it, so nothing is painted twice
        Pass
        {
            Cull Off ZWrite Off ZTest LEqual
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            sampler2D _MainTex; float4 _Middle, _FilmR, _FilmG, _FilmB; float _Film, _Dome, _VRChatCameraMode, _VRChatMirrorMode;
            struct appdata { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float3 way : TEXCOORD0; float4 at : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };
            v2f vert(appdata v)
            {
                v2f o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(v2f, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.way = normalize(v.vertex.xyz); o.pos = UnityWorldToClipPos(_WorldSpaceCameraPos + o.way * _ProjectionParams.z * .5);      // always round whoever looks
            #if defined(UNITY_REVERSED_Z)
                o.pos.z = o.pos.w * 1e-6;
            #else
                o.pos.z = o.pos.w * .999999;
            #endif
                o.at = o.pos; return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
            #if defined(UNITY_STEREO_MULTIVIEW_ENABLED)
                unity_StereoEyeIndex = i.stereoTargetEyeIndex > 0.5 ? 1 : 0;       // a Quest: Unity chops .9999 to the wrong eye and -.0001 to garbage, which is static wherever a pixel asks where the eye is
            #endif
            #if defined(USING_STEREO_MATRICES)
                bool dome = true;
            #else
                bool dome = _VRChatMirrorMode > .5 && _VRChatMirrorMode < 1.5;
            #endif
                dome = (dome && _VRChatCameraMode < .5) || _Dome > .5; float2 uv; float2 scr = i.at.xy / i.at.w;
                if (!dome)
                {
                    float wide = _ScreenParams.x / _ScreenParams.y, k = wide / (16.0 / 9.0); uv = scr * (k > 1 ? float2(1, 1 / k) : float2(k, 1));       // fills any shape of picture
            #if UNITY_UV_STARTS_AT_TOP
                    if (_ProjectionParams.x < 0) uv.y = -uv.y;
            #endif
                    uv = uv * .5 + .5;
                }
                else
                {
                    // where the view meets a ball round the middle of the room
                    float3 d = normalize(i.way), o = _WorldSpaceCameraPos - _Middle.xyz; float b = dot(o, d), c = dot(o, o) - _Middle.w * _Middle.w; float3 p = o + d * (-b + sqrt(max(b * b - c, 0)));
                    float2 t = float2(atan2(p.x, p.z) / (UNITY_PI * 2) * 4, (asin(clamp(p.y / length(p), -1, 1)) / UNITY_PI * 180 + 12) / 51);     // four pictures round, 51 degrees tall
                    uv = abs(frac(t * .5) * 2 - 1);
                }
                float4 c = float4(tex2Dlod(_MainTex, float4(uv, 0, 0)).rgb, 1); if (_Film > .5) c.rgb = saturate(float3(dot(c, _FilmR), dot(c, _FilmG), dot(c, _FilmB)));
                return float4(GammaToLinearSpace(c.rgb), 1);
            }
            ENDCG
        }
    }
}
