// The filmed dancer: one picture full of little outlines, each holding how far every spot is from her edge (tbrb_clip_importer/unity_dancer.py).
// Sharp at any size, and it slides from one frame to the next. 1 inside her, 0 outside. uv: from the top left. flip: across, down, frames, frames a second
#ifndef TBRB_DANCER
#define TBRB_DANCER
float Dancer(sampler2D sheet, float2 uv, float4 flip, float seconds)
{
    float f = frac(seconds * flip.w / flip.z) * flip.z, a = floor(f), b = a + 1 >= flip.z ? 0 : a + 1; float2 in_ = clamp(uv, .006, .994);
    float2 A = (float2(fmod(a, flip.x), floor(a / flip.x)) + in_) / flip.xy, B = (float2(fmod(b, flip.x), floor(b / flip.x)) + in_) / flip.xy;
    float d = lerp(tex2Dlod(sheet, float4(A.x, 1 - A.y, 0, 0)).r, tex2Dlod(sheet, float4(B.x, 1 - B.y, 0, 0)).r, f - a), soft = clamp(length(float2(ddx(uv.y), ddy(uv.y))) * 5, .01, .3);
    return all(uv > 0) && all(uv < 1) ? smoothstep(.5 - soft, .5 + soft, d) : 0;
}
#endif
