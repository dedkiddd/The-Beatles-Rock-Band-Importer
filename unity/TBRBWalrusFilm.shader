// One layer of a Walrus backdrop, drawn into the fisheye picture that TBRBWalrusSky shows round you. Only that picture's own camera sees it.
// The layers shine through each other in display colours, as in the game. That's what the picture is for: on the screen they'd mix as real light.
Shader "TBRB/Walrus Film"
{
    Properties
    {
        [NoScaleOffset] _MainTex ("Picture", 2D) = "white" {}
        _Layer ("Colour", Vector) = (1,1,1,1) _Size ("Picture size and place", Vector) = (1,1,0,0) _Slide ("Slides a second", Vector) = (0,0,0,0)
        _Yaw ("Picture turns, degrees a second", Float) = 0 _Spin ("Turns, degrees a second", Float) = 0 _From ("Turns about", Vector) = (0,0,0,0) _Circle ("Circles: size, seconds, twice", Vector) = (0,0,0,0)
        _Warp ("Stretched from, ends at", Vector) = (0,0,0,0) _Rim ("Degrees to the edge", Float) = 94 _FadeEnd ("Gone at (inches)", Float) = 1000 [Toggle] _Fades ("Fades in", Float) = 0 _Beat ("Dots turn over every", Float) = 0
        _Dst ("", Float) = 10
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "IgnoreProjector"="True" "DisableBatching"="True" }
        Pass
        {
            Blend SrcAlpha [_Dst] ZWrite Off ZTest Always Cull Off ColorMask RGB
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #include "UnityCG.cginc"
            #include "TBRBWalrus.cginc"
            sampler2D _MainTex; float4 _Layer, _Size, _Slide, _From, _Circle, _Warp; float _Yaw, _Spin, _Rim, _FadeEnd, _Fades, _Beat;
            float _UdonWalrusTime, _UdonWalrusFade, _UdonWalrusWild; float4 _UdonWalrusA0, _UdonWalrusA1, _UdonWalrusA2, _UdonWalrusAV;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; float4 light : TEXCOORD1; };      // light: colour, and how far away it was from the game's camera
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float4 color : TEXCOORD1; float tall : TEXCOORD2; };
            v2f vert(appdata v)
            {
                v2f o; bool live = _UdonWalrusA0.w > .5; float t = live ? _UdonWalrusTime : _Time.y;
                float3 p = WalrusTurn(v.vertex.xyz, _From.xyz, _Spin, _Circle, _UdonWalrusWild, t);
                o.pos = UnityWorldToClipPos(mul(unity_ObjectToWorld, float4(WalrusFisheye(p, _Warp.xy, _Rim), 5, 1)).xyz);
                o.uv = WalrusUV(v.uv, _Size, _Slide.xy, _Yaw, t); float2 k = _Beat > 0 ? WalrusCoin(_Beat, t) : float2(1, 1); o.tall = k.x;
                float gone = live && _Fades > .5 ? min(_FadeEnd, _UdonWalrusFade) : _FadeEnd;
                o.color = float4(_Layer.rgb * k.y * v.light.rgb, _Layer.a * saturate(1 - v.light.w / max(gone, 1))); return o;
            }
            float4 frag(v2f i) : SV_Target
            {
                float2 uv = i.uv; if (i.tall < .99) uv.y = floor(uv.y) + saturate((frac(uv.y) - .5) / i.tall + .5);
                float4 c = tex2Dgrad(_MainTex, float2(uv.x, 1 - uv.y), ddx(i.uv), ddy(i.uv)) * i.color;
                // the game's colour settings for these layers. Until the world runs, its blue ones
                if (_UdonWalrusA0.w > .5) c.rgb = c.r * _UdonWalrusA0.rgb + c.g * _UdonWalrusA1.rgb + c.b * _UdonWalrusA2.rgb + _UdonWalrusAV.rgb;
                else c.rgb = c.rgb * 3.11891 - dot(c.rgb, float3(1, 1, 1)) * .62378 - .12378;
                return saturate(c);
            }
            ENDCG
        }
    }
}
