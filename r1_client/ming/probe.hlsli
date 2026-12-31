// Capture simplified local scenery without recursively lighting the probe.
// Input layout is identical to Land. Cube ordering follows D3D11's six slices.
TextureCube<float4> captureCube:register(t11);
struct ProbeVertex {
    float4 clip:SV_Position;
    float3 offset:TEXCOORD0;
    float4 tint:COLOR0;
};
ProbeVertex ProbeVS(In v) {
    ProbeVertex o;
    float3 p=v.p-capturePoint.xyz;
    uint face=(uint)capturePoint.w;
    float3 d=face==0?float3(-p.z,p.y,p.x):face==1?float3(p.z,p.y,-p.x):
             face==2?float3(p.x,-p.z,p.y):face==3?float3(p.x,p.z,-p.y):
             face==4?float3(p.x,p.y,p.z):float3(-p.x,p.y,-p.z);
    o.clip=float4(d.xy,(d.z-.12)*(52./51.88),d.z);
    o.offset=p;
    o.tint=v.c;
    // Collapse terrain IDs before interpolation. The coverage bits carry
    // biome, ford or siege data, never a prop or a light source.
    uint layer=(uint)round(255.*v.c.a)&31u;
    if(layer==31u && round(255.*v.c.a)>31.)
        o.tint=float4(clothDye(textileBits(v.c.rgb)>>17),31./255.);
    if(layer>=9u && layer<=29u)o.tint.a=9./255.;
    return o;
}
float4 ProbePS(ProbeVertex v):SV_Target {
    float3 p=v.offset+capturePoint.xyz;
    float3 n=normalize(cross(ddy(v.offset),ddx(v.offset)));
    if(dot(n,v.offset)>0.) n=-n;
    int code=(int)round(v.tint.a*255.);
    float3 albedo=fromSRGB(v.tint.rgb);
    if(code==9)albedo=float3(.116,.105,.096);
    if(code==4 || code==8)albedo=float3(.031,.067,.058);
    float cosL=saturate(dot(n,L));
    float3 sunPos=lampSpace(p);
    int2 pixel=int2((sunPos.xy*float2(.5,-.5)+.5)*2048.);
    float light=sunPos.z-.001<=depthMap.Load(int3(clamp(pixel,0,2047),0))?1.:.11;
    float3 ambient=skyTint()*(.22+.14*n.y);
    float3 radiance=albedo*(ambient+sunPower()*cosL*light*INV_PI);
    if(code==30)radiance=amber*5.;
    if(code==38)radiance+=amber*.16;
    float fade=smoothstep(15.,52.,length(v.offset));
    return float4(lerp(radiance,fog.rgb,fade),1.);
}
float3 cubeDirection(uint side,float2 uv) {
    float2 q=uv*float2(2.,-2.)+float2(-1.,1.);
    return normalize(side==0?float3(1.,q.y,-q.x):side==1?float3(-1.,q.y,q.x):
                     side==2?float3(q.x,1.,-q.y):side==3?float3(q.x,-1.,q.y):
                     side==4?float3(q,1.):float3(-q.x,q.y,-1.));
}
float3 probeTap(float3 dir,float level) {
    float4 scene=captureCube.SampleLevel(linearS,dir,level);
    // Coverage is the fraction of geometry seen through the sky.
    return scene.rgb+(1.-saturate(scene.a))*environment(dir,0.);
}
float4 ConvolveProbe(Quad q):SV_Target {
    uint target=(uint)capturePoint.w;
    float3 n=cubeDirection(target&7,q.uv);
    uint mip=target>>3;
    if(mip==0)return float4(probeTap(n,0.),1.);
    float rough=mip/6.;
    float alpha=rough*rough,a2=alpha*alpha;
    float3 axis=abs(n.y)<.97?float3(0,1,0):float3(0,0,1);
    float3 t=normalize(cross(axis,n)),b=cross(n,t);
    float4 accum=0;
    // Fibonacci sequence on GGX half vectors, V=N. Select a source mip
    // by the solid angle represented by each sample to suppress fireflies.
    [loop] for(int i=0;i<64;i++){
        float u=(i+.5)/64.;
        float phi=2.39996323*i;
        float cos2=(1.-u)/(1.-u+a2*u);
        float nl=2.*cos2-1.;
        if(nl<=0.)break;
        float3 h=sqrt(cos2)*n+sqrt(saturate(1.-cos2))*(cos(phi)*t+sin(phi)*b);
        float3 dir=reflect(-n,h);
        float den=1.-cos2+a2*cos2;
        float level=.5*log2(max(1.,384.*den*den/a2));
        accum+=float4(probeTap(dir,level),1.)*nl;
    }
    return float4(accum.rgb/accum.w,1.);
}
