#include "lighting.hlsli"
StructuredBuffer<float4x4> bones : register(t1);
StructuredBuffer<float4> fabricMotion : register(t5);
struct Vertex {
    uint id:SV_VertexID;
    float3 p:POSITION;
    float3 n:NORMAL;
    float2 packed:TEXCOORD0;
    uint4 joint:BLENDINDICES;
    float4 weight:BLENDWEIGHT;
};
struct Fragment {
    float4 pos:SV_Position;
    float3 p:TEXCOORD0;
    float3 n:TEXCOORD1;
    float3 rest:TEXCOORD2;
    float4 surface:COLOR0;
    float ao:TEXCOORD3;
    float4 local:TEXCOORD4;
    float3 bindN:TEXCOORD5;
    nointerpolation uint family:TEXCOORD6;
    float roughness:TEXCOORD7;
};
float4x4 skin(Vertex v) {
    // Rebase each joint before mixing, matching the cloth solver. Blending
    // absolute translations first amplifies tiny weight errors by world Z.
    precise float4x4 m=(float4x4)0;
    float3 actor=anchor.w>.5 ? 0. : float3(centre.x,centre.w,centre.y)-anchor.xyz;
    [unroll] for(int i=0;i<4;++i) {
        float4x4 joint=bones[v.joint[i]];
        joint[3].xyz-=actor;
        m+=v.weight[i]*joint;
    }
    return m;
}
// Short loose ends outside CL01. The wrap and the knots stay skinned.
// Weights use the same rest-space seams in the visible and shadow passes.
float3 accessory(Vertex v,float4x4 pose) {
    uint finish=(uint)round(frac(v.packed.y)*256.);
    float amount=0.,side=clamp((v.p.x+.042)*14.,-1.,1.);
    if(v.joint.x==29u && finish==27u && v.p.z<-.16)
        amount=.030*smoothstep(.0,.20,2.379-v.p.y); // linen below the nape
    if(v.joint.x==10u && finish<64u && v.p.x>.17 && v.p.z>.22)
        amount=.032*smoothstep(0.,.157,1.33-v.p.y); // tassel on the belt hook
    if((v.joint.x==18u || v.joint.x==19u) && finish==48u && v.p.z>.36)
        amount=.037*smoothstep(0.,.20,.70-v.p.y); // stole fringe
    [branch] if(amount>0.){
        float wave=sin(centre.z*(5.6+.48*side)-v.p.y*9.+side);
        float flutter=sin(8.3*centre.z+v.p.x*18.+v.p.y*12.);
        return mul(float4(amount*float3(.73*wave+.29*flutter,.18*wave*wave,.36*flutter),0),pose).xyz;
    }
    return 0;
}
float4 ArmorShadow(Vertex v):SV_Position {
    float4x4 pose=skin(v);
    float3 p=mul(float4(v.p,1),pose).xyz+fabricMotion[v.id].xyz+accessory(v,pose);
    p.y+=centre.w;
    return float4(shadowLocal(p),1);
}
Fragment VSMain(Vertex v) {
    Fragment o;
    float4x4 pose=skin(v);
    float4 offset=fabricMotion[v.id];
    float3 p=mul(float4(v.p,1),pose).xyz+offset.xyz+accessory(v,pose);
    p.y+=centre.w;
    o.p=p+float3(centre.x,0,centre.y);
    o.local=float4(toEyeSpace(p),offset.w);
    o.pos=cameraClip(o.local.xyz);
    o.n=mul(float4(v.n,0),pose).xyz;
    o.rest=v.p;
    o.bindN=v.n;
    o.ao=frac(v.packed.x)*(256./255.);
    uint finish=(uint)round(frac(v.packed.y)*256.);
    o.family=finish>>5;
    // Pigment and lip roughness both vary within a skin triangle.
    o.roughness=(finish&31u)/31.;
    // Close-woven head linen. The cloth on bone 29 with roughness above
    // .84 uses a finer pitch than coat linen. Keep GD14's material IDs.
    if (o.family==0u && v.joint.x==29u && o.roughness>.84)
        o.family=8u;
    // Hair does not use the fabric projection. Carry the strand direction
    // in its place, rotating it with the head for both brows and side locks.
    if (o.family==7u) {
        bool brow=abs(v.p.x)<.088 && v.p.y>2.354 && v.p.y<2.39 && v.p.z>.056;
        float side=v.p.x<0.?-1.:1.;
        float3 fibre=brow?float3(side,.16,-.27):float3(side*.087,-1.,.118);
        o.bindN=mul(float4(fibre,0.),pose).xyz;
    }
    uint2 rg_bm=(uint2)v.packed;
    o.surface=float4(rg_bm.x>>8,rg_bm.x&255u,rg_bm.y>>8,rg_bm.y&255u)/255.;
    return o;
}
SurfaceOutput PSMain(Fragment v) {
    float3 view=normalize(-v.local.xyz);
    float3 n=normalize(v.n+float3(.0001,0,0));
    float3 live=cross(ddy(v.local.xyz),ddx(v.local.xyz));
    if(dot(n,view)<0) n=-n;
    if(dot(live,view)<0)live=-live;
    if(v.local.w>.2 && dot(live,live)>1e-17)n=normalize(.36*n+.64*normalize(live));
    bool headLinen=v.family==8u;
    uint family=headLinen?0u:v.family;
    bool woven=family==0 || family==1;
    bool satin=family==1, leather=family==2;
    bool metalWork=family==3 || family==4;
    bool flesh=family==5;
    bool hair=family==7;
    float2 skinUV=v.rest.xy+float2(.62,-.24)*v.rest.z;
    float footprint=length(fwidth(skinUV));
    float close=1.-smoothstep(.00055,.0039,footprint);
    float coarse=noise(skinUV*146.);
    float pores=noise(skinUV*927.)-.5;
    float height=.00026*coarse+.00013*pores;
    float3 dpdx=ddx(v.local.xyz),dpdy=ddy(v.local.xyz);
    float3 su=cross(dpdy,n),sv=cross(n,dpdx);
    float det=dot(dpdx,su);
    float3 slope=su*ddx(height)+sv*ddy(height);
    float nominal=max(.15,v.roughness);
    float3 dye=fromSRGB(v.surface.rgb);
    float2 uv=float2(v.rest.x+.582*v.rest.z,v.rest.y-.34*v.rest.x+.083*v.rest.z);
    float detail=1.-saturate(length(fwidth(uv))*39.);
    float worn=noise(uv*29.)*.42+noise(uv*81.)*.19+noise(uv*9.)*.39;
    float grain=noise(uv*131.)-.5;
    float layer=metalWork?8.:leather?7.:satin?12.:6.;
    float3 weights=pow(abs(v.bindN),4.);
    weights/=max(.0001,weights.x+weights.y+weights.z);
    float scale=metalWork?1.37:leather?.88:satin?.94:.375;
    float strength=metalWork?.52:leather?.66:satin?.54:.92;
    float contrast=metalWork?.76:leather?.75:satin?.89:1.16;
    float3 nx=n,ny=n,nz=n,dx=dye,dy=dye,dz=dye;
    float3 proj=v.rest*float3(scale,-scale,scale);
    if (headLinen) {
        // Undo the bind-pose nod. Follow the wrap around both temples,
        // with the projection seam behind the knot, clear of the brow.
        float2 yz=v.rest.yz-float2(2.29,-.064);
        float h=dot(yz,float2(.99696,.07792));
        float z=dot(yz,float2(-.07792,.99696))-.020;
        float2 radial=normalize(float2(1.34*v.rest.x,z)+.000001);
        float a=atan2(radial.x*.93937-radial.y*.34290,
                      radial.y*.93937+radial.x*.34290);
        float bias=dot(radial,float2(.00585,.01416));
        proj.xy=1.48*float2(.129*a,bias-h);
        weights=float3(0,0,1);
        strength=.84;
        contrast=1.75;
    }
    float tint=leather?.22:.04;
    float3 roughMap;
    roughMap.x=microSurface(layer,proj.zy,v.local.xyz,strength,contrast,tint,dx,nx);
    roughMap.y=microSurface(layer,proj.xz,v.local.xyz,strength,contrast,tint,dy,ny);
    roughMap.z=microSurface(layer,proj.xy,v.local.xyz,strength,contrast,tint,dz,nz);
    float mapRough=dot(weights,roughMap);
    float rough=nominal;
    if(family<=4) {
        n=normalize(nx*weights.x+ny*weights.y+nz*weights.z);
        dye=dx*weights.x+dy*weights.y+dz*weights.z;
        rough+=(mapRough-(metalWork?.42:leather?.66:.72))*(metalWork?1.14:.60);
    }
    Surface s;
    s.ao=saturate(v.ao);
    s.metal=v.surface.a;
    s.sheen=woven?(satin?.72:.49):0.;
    s.f0=flesh?.028:leather?.038:woven?.032:.04;
    float hem=(1.-smoothstep(.20,.92,v.rest.y+.1*grain))*sky.a;
    float damp=sky.a*smoothstep(.29,.76,worn+.17*n.y);
    float wear=smoothstep(.57,.86,worn+.16*grain)*s.ao;
    // Broad, slot-specific colour wear is baked into GD14. Resolve smaller
    // breaks here, still in rest space so they stay attached to moving cloth.
    float rubbed=max(1.-smoothstep(.04,.24,abs(v.rest.y-.74)),
                     smoothstep(.19,.35,abs(v.rest.x))*(1.-smoothstep(.09,.41,abs(v.rest.y-1.6))));
    float grit=smoothstep(.52,.75,worn+.31*grain);
    float dirt=(1.-smoothstep(.05,.62,v.rest.y+.25*(worn-.5)))*(.35+.65*grit);
    if(metalWork) {
        // Oxide exposes a dielectric undercoat. Abrasions uncover denser
        // conductive highlights with a tighter lobe.
        float patina=smoothstep(.39,.82,(1.-s.ao)*.67+worn*.60+.13*grain);
        float2 cut=float2(uv.x-.46*uv.y,uv.y+.46*uv.x);
        float scratch=smoothstep(.64,.87,noise(cut*float2(20.,206.)+worn))*detail;
        scratch*=saturate(.49+rubbed*.66+.84*wear);
        patina*=1.-scratch;
        float3 edge=family==4?float3(.88,.54,.205):float3(.57,.63,.68);
        float3 polish=family==4?float3(.332,.19,.052):float3(.093,.108,.125);
        float forge=lerp(.66,1.19,smoothstep(.29,.70,worn+.19*grain));
        dye=lerp((polish+1.31*dye)*forge,edge,.26*wear+.57*scratch);
        float3 oxide=family==4?float3(.026,.060,.049):float3(.078,.037,.019);
        dye=lerp(dye,oxide,patina);
        dye=lerp(dye,float3(.075,.046,.028),.42*dirt);
        rough+=.24*patina-.12*wear-.08*scratch+.16*(worn-.48);
        s.metal=lerp(s.metal,1.,scratch)*(1.-patina)*(1.-.54*dirt);
        rough+=dirt*(.25-.19*sky.a);
    } else if(woven || leather) {
        float fibre=headLinen?0.:sin(uv.x*377.)*sin(uv.y*362.);
        float fade=smoothstep(.28,.72,worn+.074*grain);
        float polish=saturate(wear*(.29+.71*detail)+.52*grit*rubbed);
        dye*=1.+.85*(worn-.5)+(.40*grain+(woven?.19:0.)*fibre)*detail;
        dye*=woven?lerp(1.03,1.66,fade):lerp(.90,1.38,fade);
        float3 bare=leather?float3(.163,.085,.042):sqrt(dye)*float3(.50,.48,.45);
        dye=lerp(dye,bare,polish*(leather?.5:.27));
        float chalk=dirt*grit*(1.-.76*sky.a);
        dye=lerp(dye,float3(.156,.102,.065),.46*chalk);
        dye*=1.-.21*damp-.25*hem;
        rough+=.086*chalk+.056*grain*detail;
        s.sheen*=1.-.54*polish;
        s.sheen*=1.-.38*damp-.28*hem;
        rough+=.092*(worn-.5)-.069*damp-.092*hem-(leather?.16:.06)*polish;
    } else if(flesh) {
        // Broad colour comes from the painted HM08 vertices. Keep pore
        // normals in bind space and fade them before they become subpixel.
        float oil=1.-smoothstep(.012,.049,abs(v.rest.x));
        float blotch=coarse-.5;
        dye*=1.+blotch*float3(.153,.217,.193)+pores*.115*close;
        n=normalize(n-close*.68*sign(det)*slope/max(1.e-12,abs(det)));
        rough+=.19*blotch-.086*oil+.12*pores*close;
        s.ao=lerp(.21,1.,s.ao);
    } else if(hair) {
        float glint=noise(float2(uv.x*833.,uv.y*67.))-.5;
        dye*=1.+.59*glint*detail+.29*(worn-.5);
        rough+=.14*glint*detail;
        s.f0=.022;
    }
    s.base=clamp(dye,.001,.97);
    s.rough=filterRoughness(n,clamp(rough,.16,.98));
    float shade=visibility(v.p,saturate(dot(n,L)));
    float response;
    float3 color=shadePBR(s,n,view,v.p,shade,.84+.16*shade,response);
    if(flesh) {
        // Warm diffuse wrap on the terminator, strongest on thin ear rims.
        float ear=smoothstep(.097,.112,abs(v.rest.x));
        float wrap=saturate((dot(n,L)+.46)/1.46)-saturate(dot(n,L));
        color+=dye*float3(.44,.21,.105)*s.ao*(.19+wrap)*(.49+.51*shade);
        color+=ear*shade*float3(.13,.035,.019)*pow(saturate(dot(-view,L)),3.);
    } else if(hair) {
        float3 tangent=normalize(v.bindN+.00001);
        float3 halfV=normalize(view+L);
        float h=dot(tangent,halfV);
        float primary=exp2(-79.*(h-.074)*(h-.074));
        float secondary=exp2(-29.*(h+.183)*(h+.183));
        float3 fibre=primary*float3(.11,.11,.118)+secondary*float3(.062,.043,.029);
        color+=fibre*sunPower()*shade*s.ao*saturate(dot(n,L)+.12);
    }
    return writeSurface(color,v.p,n,s,response);
}
