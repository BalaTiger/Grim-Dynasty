// Named scene lighting is shared by terrain, clothing and vegetation.
cbuffer TerrainConstants : register(b0) {
    float4x4 world;
    float4x4 wvp;
    float4 orbit, normalPad[3];
    float4 eye, anchor, sun, ground, sky, diffuse, fog, centre;
};
cbuffer Lanterns : register(b2) {
    float4 lamps[256];
    uint4 lampMask[512];
};

// Match buildViewProjectionAt in d3d_terrain.c. At the temple, projecting
// world Z (~-26150) directly loses more depth than separates a paper window
// from its wooden backing. Translate first and derive Z and W from the same
// eye-space depth. Keep this order in every pass sharing the main depth buffer.
float4 cameraClip(float3 relative) {
    precise float4 clipPos=mul(float4(relative,0.),wvp);
    const float nearPlane=1.,farPlane=400.;
    clipPos.z=(clipPos.w-nearPlane)*(farPlane/(farPlane-nearPlane));
    return clipPos;
}

Texture2D<float> depthMap:register(t2);
static const float3 amber=float3(1.,.305,.072);
static const float3 L=normalize(float3(-.72,1,.46));
float luma(float3 c) { return dot(c,float3(.2126,.7152,.0722)); }
// Slice order matches surfaces.h. Position derivatives must be camera relative.
// Using a rest-space projection keeps the weave attached to the animated garment.
Texture2DArray<float4> swatch:register(t6);
Texture2DArray<float4> relief:register(t7);
SamplerState tiling:register(s6);
float applyGrain(float4 c,float4 b,float2 du,float2 dv,float3 pos,
                 float strength,float contrast,float hue,inout float3 dye,inout float3 n) {
    float3 dx=cross(ddy(pos),n),dy=cross(n,ddx(pos));
    float3 tangent=dx*du.x+dy*dv.x;
    float3 bitangent=dx*du.y+dy*dv.y;
    float gain=rsqrt(max(1.e-19,max(dot(tangent,tangent),dot(bitangent,bitangent))));
    // Green is OpenGL +Y. The image V coordinate increases downwards here.
    float3 ts=b.rgb*2.-1.;
    n=normalize(n*max(.32,ts.z)+gain*strength*(tangent*ts.x-bitangent*ts.y));
    float3 value=lerp(luma(c.rgb).xxx,c.rgb,hue)/max(.0004,c.a*c.a);
    dye*=clamp(1.+contrast*(value-1.),.19,2.62);
    // A shortened filtered normal is a footprint covering multiple slopes.
    float variance=saturate(1.-dot(ts,ts));
    return sqrt(saturate(b.a*b.a+.28*strength*strength*variance));
}
float microSurface(float layer,float2 uv,float3 pos,float strength,float contrast,float hue,
                   inout float3 dye,inout float3 n) {
    float2 du=ddx(uv),dv=ddy(uv);
    float3 coord=float3(uv,layer);
    return applyGrain(swatch.SampleGrad(tiling,coord,du,dv),relief.SampleGrad(tiling,coord,du,dv),
                      du,dv,pos,strength,contrast,hue,dye,n);
}

// Moving surfaces use the same player-relative vertex for depth and colour.
float3 shadowLocal(float3 p) {
    return float3((p.xz+float2(.72,-.46)*p.y)/95.,.5-p.y/120.);
}
float3 lampSpace(float3 p) {
    return shadowLocal(float3(p.x-centre.x,p.y,p.z-centre.y));
}
float3 localEye() {
    // Older clients pass an identity normal matrix in this register.
    return orbit.w>.5 ? orbit.xyz : float3(eye.x-centre.x,eye.y,eye.z-centre.y);
}
float3 toEyeSpace(float3 local) {
    return local-localEye();
}
float3 absolutePoint(float3 relative) {
    precise float3 local=relative+localEye();
    return local+float3(centre.x,0,centre.y);
}
float visibility(float3 p,float nl) {
    float3 s=lampSpace(p);
    float2 pixel=(s.xy*float2(.5,-.5)+.5)*2048.-.5;
    float2 f=frac(pixel);
    float z=s.z-.00048-.00104*(1.-nl);
    float shade=0;
    [unroll] for (int i=-1;i<=2;++i)
        [unroll] for (int j=-1;j<=2;++j) {
            float2 w=saturate(2.-abs(float2(i,j)-f));
            float d=depthMap.Load(int3(clamp(int2(floor(pixel))+int2(i,j),0,2047),0));
            shade+=z<=d ? w.x*w.y : 0;
        }
    return shade/9.;
}
#include "pbr.hlsli"

float hash(float2 p) {
    float3 q=frac(float3(p.xyx)*float3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return frac((q.x+q.y)*q.z);
}
float noise(float2 p) {
    float2 f=frac(p); p=floor(p); f=f*f*(3-2*f);
    return lerp(lerp(hash(p),hash(p+float2(1,0)),f.x),
                lerp(hash(p+float2(0,1)),hash(p+1),f.x),f.y);
}
