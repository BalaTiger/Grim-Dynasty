// Keep dressed stone in courses, with offset joints and variable block lengths.
// The colour, bevel and wet masks must agree on both sides of every joint.
float2 course(float2 p) {
    float row=p.y*1.82;
    float2 key=float2(floor(row),41.);
    return float2(p.x*(.78+.32*hash(key))+hash(key.yx),row);
}

#include "paving.hlsli"

// Each triangular cell shares its three samples with the cells around it.
// Work in world coordinates, but take derivatives before wrapping or hashing.
void groundSample(float2 id,float2 uv,float layer,float2 dx,float2 dy,
                  out float4 color,out float4 bump) {
    // Negative selects the organic mixture. The vertex of the stochastic
    // lattice owns the species, so neighbouring triangles always agree.
    if(layer<0.) layer=hash(id+float2(171,32))<.47?11.:5.;
    float2 offset=float2(hash(id),hash(id+float2(13,57)));
    float2 flip=step(.5,offset)*2.-1.;
    bool swap=layer!=9. && hash(id+37.)<.5;
    float3 coord=float3((swap?uv.yx:uv)*flip+offset,layer);
    dx=(swap?dx.yx:dx)*flip;
    dy=(swap?dy.yx:dy)*flip;
    color=swatch.SampleGrad(tiling,coord,dx,dy);
    bump=relief.SampleGrad(tiling,coord,dx,dy);
    // Undo the UV transform in tangent space, accounting for OpenGL green.
    float2 slope=(bump.xy-.5)*flip;
    bump.xy=.5+(swap?-slope.yx:slope);
}

float groundGrain(float layer,float2 worldUV,float period,float2 du,float2 dv,float3 pos,
                  inout float3 dye,inout float3 n) {
    float2 uv=worldUV/period,dx=du/period,dy=dv/period;
    float2 grid=float2(uv.x-.57735027*uv.y,1.15470054*uv.y)*1.37;
    float2 cell=floor(grid),f=frac(grid);
    float upper=step(1.,f.x+f.y);
    float3 weights=float3(abs(1.-f.x-f.y),abs(f.x-upper),abs(f.y-upper));
    float4 a,b,c,na,nb,nc;
    groundSample(cell+upper,uv,layer,dx,dy,a,na);
    groundSample(cell+float2(1.-upper,upper),uv,layer,dx,dy,b,nb);
    groundSample(cell+float2(upper,1.-upper),uv,layer,dx,dy,c,nc);
    // Narrow overlaps and favour intact grain at transitions. One weight set
    // keeps albedo, normal and roughness features registered to one another.
    weights=weights*weights*weights*(.73+saturate(2.*float3(luma(a.rgb),luma(b.rgb),luma(c.rgb))));
    weights/=dot(weights,1.);
    float4 color=a*weights.x+b*weights.y+c*weights.z;
    float4 bump=na*weights.x+nb*weights.y+nc*weights.z;
    return applyGrain(color,bump,dx,dy,pos,layer==9.?.35:.64,
                      layer<0.?.94:.70,layer<0.?.72:.34,dye,n);
}

// A road is cut into the same mineral bed as the surrounding slope. Broken
// margins collect litter. Water and fine silt settle in the wheel depressions.
struct Soil {
    float organic, gravel, damp, cliff;
};
Soil soilCover(float3 p,float dist,float edge,float rock,float bank,float fade,
               float sand,float ford,inout float3 pigment) {
    float2 q=p.xz;
    float2 warp=float2(noise(q*.24),noise(q*.29+31.))-.5;
    float drift=noise(q*.115+warp*.7);
    float stain=noise(q*.81+warp);
    float grit=noise(q*5.63);
    float deposit=.43*drift+.28*stain+.19*fade+.10*grit;
    float shoulder=1.-smoothstep(.32,1.94,abs(dist+1.15*(deposit-.5)));
    float lineDist=abs(dist+2.64+.28*warp.x+.13*(grit-.5));
    float wheel=(1.-smoothstep(.035,.33,lineDist))*smoothstep(.28,.76,stain+.23*drift);
    float rill=smoothstep(.48,.64,.6*deposit+.4*noise(q*float2(.39,.94)+.82*warp));
    float mud=saturate(.19+.72*bank+.55*wheel+.36*shoulder)*rill;
    float bare=smoothstep(.53,.69,deposit+shoulder*.074+.16*bank);
    Soil soil;
    soil.cliff=rock;
    soil.organic=saturate((1.-edge)*(.93-.74*bare)+shoulder*.32+.26*(1.-bare))
                *(1.-rock)*(1.-ford)*(1.-.71*sand)*(1.-.69*bank);
    soil.damp=saturate(mud+.19*bank+.3*wheel)*(1.-rock);
    soil.gravel=saturate((.14+.57*bank+.46*shoulder+.35*rock+.29*edge+.37*ford)
                *smoothstep(.42,.73,deposit+.23*(stain-.5)))*(1.-.73*wheel);
    float3 ochre=lerp(float3(.43,.295,.161),float3(.72,.59,.417),stain);
    float3 clay=lerp(ochre,float3(.47,.434,.356),bank);
    float bed=saturate(.63*bare+.23*shoulder+.29*wheel)*(1.-rock);
    pigment=lerp(pigment,clay,bed);
    pigment*=1.+.36*(drift-.5)+.26*(stain-.5)+.21*(grit-.5)-.13*wheel-.31*mud;
    return soil;
}

// On steep sides, use vertical projections instead of dragging the top
// projection over the edge. Take gradients before choosing the projection.
float wildGrain(Soil soil,float3 p,float3 pos,inout float3 dye,inout float3 n) {
    float3 base=n;
    float3 du=ddx(pos),dv=ddy(pos);
    float rough=groundGrain(3.,p.xz,3.73,du.xz,dv.xz,pos,dye,n);
    float vertical=soil.cliff*(1.-smoothstep(.38,.90,base.y));
    [branch] if(vertical>.001) {
        float3 a=1.,b=1.,na=base,nb=base;
        float ra=groundGrain(3.,p.zy,5.27,du.zy,dv.zy,pos,a,na);
        float rb=groundGrain(3.,p.xy,4.39,du.xy,dv.xy,pos,b,nb);
        float side=base.z*base.z/max(.001,dot(base.xz,base.xz));
        n=normalize(lerp(n,lerp(na,nb,side),vertical));
        dye=lerp(dye,lerp(a,b,side),vertical);
        rough=lerp(rough,lerp(ra,rb,side),vertical);
    }
    [branch] if(soil.organic>.005) {
        float3 leaves=1.,nl=base;
        float rl=groundGrain(-1.,p.xz,3.37,du.xz,dv.xz,pos,leaves,nl);
        float mask=saturate(soil.organic+(luma(leaves)-luma(dye))*
                            soil.organic*(1.-soil.organic)*.74);
        dye=lerp(dye,leaves,mask);
        n=normalize(lerp(n,nl,mask));
        rough=lerp(rough,rl,mask);
    }
    return lerp(rough,.46,soil.damp);
}

// A chipped pebble per occupied cell, with a dark contact rim and a bright
// lip. Random centres stay inside the cell, even for the largest pebbles.
void shingle(float2 q,float amount,float footprint,float grit,
             inout float3 pigment,inout float3 n) {
    float2 grid=float2(dot(q,float2(.8,.6)),dot(q,float2(-.6,.8)))*2.61;
    grid+=.76*float2(noise(q*1.23),noise(q*1.16+27.));
    float2 key=floor(grid);
    float size=hash(key+3.);
    float radius=.089+.235*size*size;
    float2 centre=.5+(float2(hash(key+41.),hash(key+73.))-.5)*(.87-2.*radius);
    float2 d=(frac(grid)-centre)/radius;
    float skew=hash(key+67.)-.5;
    d.y+=d.x*skew;
    d.x*=1.+abs(skew);
    float rim=max(length(d),1.21*max(abs(d.x),abs(d.y)))+.45*grit;
    float coverage=smoothstep(.0,.18,amount-.87*hash(key+29.))*(1.-smoothstep(.07,.19,footprint));
    float pebble=coverage*(1.-smoothstep(.62,1.,rim));
    pigment*=1.-.29*coverage*(1.-smoothstep(.91,1.34,rim));
    float3 face=lerp(float3(.32,.30,.26),float3(.79,.75,.64),hash(key+13.));
    pigment=lerp(pigment,face*(1.-.22*d.y+.21*grit),.87*pebble);
    n=normalize(n+float3(.8*d.x-.6*d.y,0,.6*d.x+.8*d.y)*.71*pebble);
}
