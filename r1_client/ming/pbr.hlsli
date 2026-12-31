// Shared linear HDR shading for the static and skinned passes.
Texture2D<float2> integratedBRDF : register(t8);
SamplerState linearS : register(s3);
static const float INV_PI=.318309886;
float3 fromSRGB(float3 c) {
    c=max(c,0.);
    return lerp(c/12.92,pow((c+.055)/1.055,2.4),step(.04045,c));
}
float3 toSRGB(float3 c) {
    c=saturate(c);
    return lerp(12.92*c,1.055*pow(c,1./2.4)-.055,step(.0031308,c));
}
float fifth(float t) { float q=t*t; return q*q*t; }
float2 octSign(float2 xy) { return step(0.,xy)*2.-1.; }
float2 octEncode(float3 v) {
    v/=max(1.e-6,dot(abs(v),1.));
    float2 p=v.z<0?(1.-abs(v.yx))*octSign(v.xy):v.xy;
    return p*.5+.5;
}
float3 octDecode(float2 xy) {
    xy=xy*2.-1.;
    float3 v=float3(xy,1.-abs(xy.x)-abs(xy.y));
    if(v.z<0) v.xy=(1.-abs(v.yx))*octSign(v.xy);
    return normalize(v);
}
struct Surface {
    float3 base;
    float metal;
    float rough;
    float ao;
    float f0;
    float sheen;
};
struct SurfaceOutput {
    float4 hdr : SV_Target0; // scene radiance and eye distance
    float4 response : SV_Target1; // oct normal, perceptual roughness, reflected fraction
};

float3 fresnelSchlick(float3 f0,float vh) {
    return f0+(1.-f0)*fifth(1.-saturate(vh));
}

// Correlated Smith visibility G/(4*NoL*NoV), with a GGX NDF. The finite
// angular size of emitters broadens the lobe at short range.
float3 directBRDF(Surface s,float3 f0,float3 n,float3 view,float3 light,float spread) {
    float nl=saturate(dot(n,light));
    if(nl<=0.)return 0.;
    float nv=clamp(dot(n,view),.001,1.);
    float3 h=normalize(light+view);
    float nh=saturate(dot(n,h)), vh=saturate(dot(view,h));
    float a=s.rough*s.rough;
    float a2=min(1.,a*a+spread);
    float den=(1.-nh*nh)+nh*nh*a2;
    float D=INV_PI*a2/max(1.e-9,den*den);
    float gv=nl*sqrt(a2+(1.-a2)*nv*nv);
    float gl=nv*sqrt(a2+(1.-a2)*nl*nl);
    float vis=.5/max(gv+gl,1.e-5);
    float3 F=fresnelSchlick(f0,vh);
    float3 kd=(1.-F)*(1.-s.metal);
    float3 scatter=s.base*kd*INV_PI;
    // Charlie distribution for the pile above a woven substrate, with
    // Ashikhmin visibility. Reserve a little energy from the diffuse lobe.
    if(s.sheen>0.) {
        float invR=1./max(.2,s.rough*s.rough);
        float fuzz=(2.+invR)*.5*INV_PI*pow(saturate(1.-nh*nh),.5*invR);
        float textileVis=.25/max(.001,nl+nv-nl*nv);
        float3 thread=sqrt(s.base)*s.sheen;
        scatter=scatter*(1.-.14*s.sheen)+thread*fuzz*textileVis;
    }
    return nl*(scatter+D*vis*F);
}
// Analytic distant illumination. Broader lobes approach the hemisphere
// average. The smaller directional emitters are handled only by directBRDF.
float3 skyTint() {
    return lerp(1.,sky.rgb/max(.025,luma(sky.rgb)),.54);
}
float3 environment(float3 r,float rough) {
    float blur=rough*rough;
    float h=smoothstep(-.035-blur*.7,.18+blur*.84,r.y);
    float3 upper=skyTint()*(.47+.44*saturate(r.y));
    float3 lower=float3(.047,.042,.039)+sky.rgb*.16;
    float3 dome=lerp(lower,upper,h);
    float sunSide=saturate(dot(r.xz,L.xz)*.77+.36);
    float rim=exp2(-abs(r.y-.16)*(11.-7.*blur));
    dome+=rim*(.54+.46*sunSide)*(1.-.75*blur)*(.09+fog.rgb*1.1+.18*sun.rgb);
    return lerp(dome,.25*skyTint(),blur*.63);
}
cbuffer CaptureConstants:register(b3) { float4 capturePoint; };
TextureCube<float4> localProbe:register(t10);
TextureCube<float4> oldProbe:register(t12);
float3 reflectedRadiance(float3 r,float rough,float3 p) {
    float3 distant=environment(r,rough);
    float3 offset=p-float3(centre.x,centre.w+1.8,centre.y);
    float nearWeight=1.-smoothstep(2.,17.,length(offset));
    // Blend out outside the local volume. Direct GGX lights stay separate.
    float3 local=localProbe.SampleLevel(linearS,r,rough*6.).rgb;
    if(capturePoint.w<1.) {
        float3 before=oldProbe.SampleLevel(linearS,r,rough*6.).rgb;
        local=lerp(before,local,smoothstep(0.,1.,capturePoint.w));
    }
    return lerp(distant,local,.83*nearWeight);
}
float3 sunPower() {
    return 1.76*lerp(1.,sun.rgb/max(.19,luma(sun.rgb)),.63);
}
float3 lampRadiance(Surface s,float3 f0,float3 n,float3 view,float3 p) {
    float3 sum=0;
    int2 grid=int2(floor(p.xz/16.))&15;
    uint first=2u*(grid.x+16*grid.y);
    [loop] for(uint j=0;j<8;j++) {
        uint bits=lampMask[first+j/4][j%4];
        if(orbit.w<.5)bits=j==0?4095u:0u;
        [loop] while(bits!=0u) {
            uint i=j*32u+firstbitlow(bits);
            bits&=bits-1u;
            float4 source=lamps[i];
            float3 d=source.xyz-p;
            float d2=dot(d,d);
            if(d2<64. && source.w>0.) {
                float3 dir=d*rsqrt(max(d2,.00001));
                float falloff=saturate(1.-d2*d2/4096.);
                float scale=source.w*falloff*falloff/(.24+d2);
                sum+=directBRDF(s,f0,n,view,dir,.052/(.22+d2))*scale;
            }
        }
    }
    return sum*amber*(centre.w < -20. ? 23. : 6.2);
}
float filterRoughness(float3 n,float rough) {
    float3 nx=ddx(n),ny=ddy(n);
    float a=rough*rough;
    // Screen-space normal variance suppresses sparkles on fine threads.
    float width=min(.035,.064*(dot(nx,nx)+dot(ny,ny)));
    return clamp(sqrt(sqrt(a*a+width)),.145,.99);
}
float3 shadePBR(Surface s,float3 n,float3 view,float3 p,float sunMask,float skyMask,
                out float response) {
    float nv=clamp(dot(n,view),.001,1.);
    float3 f0=lerp(s.f0.xxx,s.base,s.metal);
    if(centre.w < -20.) {
        sunMask=0.;
        skyMask*=.56;
    }
    float3 direct=directBRDF(s,f0,n,view,L,.0019)*sunPower()*sunMask;
    direct+=lampRadiance(s,f0,n,view,p);
    float3 down=float3(.103,.092,.082)+.074*skyTint();
    float3 ambient=lerp(down,.49*skyTint(),saturate(.47+.53*n.y))*skyMask;
    float3 kd=(1.-f0)*(1.-s.metal);
    float3 bounce=kd*s.base*ambient*s.ao;
    float grazing=(1.-nv)*(1.-nv);
    bounce+=s.sheen*(.085+.89*grazing)*sqrt(s.base)*ambient*s.ao*.86;
    float2 dfg=integratedBRDF.SampleLevel(linearS,float2(nv,s.rough),0);
    float3 weight=(f0*dfg.x+dfg.y)*saturate(s.ao+(1.-s.ao)*(1.-s.rough)*.36);
    weight*=skyMask;
    float3 r=reflect(-view,n);
    response=luma(weight);
    return bounce+reflectedRadiance(r,s.rough,p)*weight+direct;
}
SurfaceOutput writeSurface(float3 color,float3 p,float3 n,Surface s,float response) {
    int mode=(int)diffuse.z;
    if(mode==1)color=toSRGB(s.base);
    if(mode==2)color=s.rough.xxx;
    if(mode==3)color=s.metal.xxx;
    if(mode==4)color=n*.5+.5;
    if(mode==5)color=s.ao.xxx;
    SurfaceOutput output;
    output.hdr=float4(max(color,0.),length(eye.xyz-p));
    output.response=float4(octEncode(n),s.rough,response);
    return output;
}
