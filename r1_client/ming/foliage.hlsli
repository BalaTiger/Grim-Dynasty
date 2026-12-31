// One per-instance record describes a tuft or the spine of a woody shoot.
// Both passes evaluate the same blade at the same time, including foot contact.
struct Shoot { float3 p:POSITION; float4 c:COLOR0; float4 axis:TEXCOORD0; };

float3 bladeVertex(Shoot s,uint index,out float2 uv,out float3 tint) {
    uint blade=index/7u, k=index%7u;
    float t=(k/2u)/3.;
    float side=k==6u?0.:(k&1u?1.:-1.);
    float seed=hash(s.p.xz+s.p.y*float2(.73,.15));
    float2 rnd=frac(float2(seed*23.13,seed*9.38)+blade*float2(.618034,.388529));
    float phase=dot(s.p.xz,float2(.53,.35))+centre.z*2.;
    float gust=.62*sin(phase)+.38*sin(phase*2.37+s.p.y*2.62);
    float fade=s.axis.w;
    precise float3 root=float3(s.p.x-centre.x,s.p.y,s.p.z-centre.y);
    if(blade>=5u)fade*=1.-smoothstep(21.,32.,length(root.xz));
    precise float3 p;
    float width;
    float2 along;
    float bend;
    if(s.c.a<.5/255.) {
        // The quadratic centreline bends away from an anchored root. Wind
        // is coherent across a patch and individual tips flutter out of phase.
        float angle=seed*6.283185+blade*2.39996+.96*rnd.y;
        sincos(angle,along.y,along.x);
        float h=s.axis.y*(.69+.56*rnd.x)*fade;
        float lean=.19+.87*rnd.y;
        p=root+float3(along.x,0,along.y)*(.10*rnd.y+lean*h*t*t);
        p.xz+=h*t*float2(.51,.32)*(s.axis.x-.44);
        p.y+=h*t*(1.47-(.41+.39*rnd.y)*t);
        float2 feet=s.p.xz-centre.xy;
        float push=saturate(1.-dot(feet,feet)*.74)*saturate(1.-abs(s.p.y-centre.w));
        p.xz+=feet*push*h*t*t;
        p.y-=push*h*.45*t*t;
        width=(.015+.047*h)*(.71+.42*rnd.x)*(1.-.67*t)*fade;
        bend=h*.33;
        tint=s.c.rgb*(.60+.42*t+.29*rnd.x);
    } else {
        bool pine=s.c.a>1.5/255.;
        float3 axis=s.axis.xyz;
        float len=length(axis);
        float2 forward=axis.xz*rsqrt(max(1.e-6,dot(axis.xz,axis.xz)));
        // Distribute even the first five (distant LOD) over the full shoot.
        float node=((blade*5u)%12u+.26+.43*rnd.x)/12.;
        float angle=(blade&1u?1.:-1.)*(1.33-.67*node+.74*rnd.y);
        float co,si;
        sincos(angle,si,co);
        along=forward*co+float2(-forward.y,forward.x)*si;
        float h=min(len*(.39+.36*rnd.x),pine?.63:.49)*(1.-.37*node)*fade;
        p=root+node*axis;
        p.xz+=float2(.038,.022)*gust*(.18+.47*node);
        p.xz+=along*h*t;
        p.y+=h*t*((pine?.44:.66)+1.26*(rnd.y-.5)-t*(pine?.32:.72));
        width=h*(pine?.098:.211)*(.20+.96*sin(t*3.14159));
        bend=.051*len;
        tint=s.c.rgb*(.68+.32*node+.29*rnd.y+.16*t);
    }
    float2 across=float2(-along.y,along.x);
    p.xz+=across*width*side+float2(1,.59)*bend*t*t*gust;
    p.y+=side*width*(rnd.x-.5)*1.49+sin(phase*2.2+seed*42.)*bend*.24*t*t;
    uv=float2(t,side);
    return p;
}
Out Leaves(Shoot s,uint index:SV_VertexID) {
    Out v=(Out)0;
    float3 color;
    float3 p=bladeVertex(s,index,v.blade,color);
    v.p=toEyeSpace(p);
    v.pos=cameraClip(v.p);
    v.c=float4(color,34./255.);
    return v;
}
float4 LeafShadow(Shoot s,uint index:SV_VertexID):SV_Position {
    float2 uv;
    float3 color;
    return float4(shadowLocal(bladeVertex(s,index,uv,color)),1.);
}
