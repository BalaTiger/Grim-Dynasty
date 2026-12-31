// PAV1. R = depth from the unbroken surface, G = exposed sand and
// mortar, B = baked horizon visibility, A = individual fragment tone.
Texture2DArray<float4> pavingMap:register(t13);
static const float slabDepth=.112;

struct Slab {
    float2 uv,rate;
    float layer,damage;
};

// Resolve in course coordinates. The two mirror bits belong to the slab,
// so the depth, bearing of a fracture and its shading always move together.
Slab slabAt(float2 p,float2 delta,float battle) {
    float row=p.y*1.82;
    // Accumulate small ray steps in tile space. Adding them directly to
    // coordinates around 30000 would quantize the risers into stripes.
    float2 key=float2(floor(row)+floor(frac(row)+delta.y*1.82),41.);
    float2 rate=float2(.78+.32*hash(key),1.82);
    float2 tile=p*rate+float2(hash(key.yx),0.);
    float2 local=frac(tile)+delta*rate;
    uint2 id=asuint(int2(floor(tile)+floor(local)));
    uint seed=id.x*0x9747b28du+id.y*0x96de1b17u;
    seed^=seed>>16; seed*=0x7feb352du; seed^=seed>>15;
    float wear=float(seed&1023u)/1024.;
    float pick=float((seed>>10)&4095u)/4096.;
    float2 flip=float2((seed&0x400000u)?1.:-1.,(seed&0x800000u)?1.:-1.);
    Slab s;
    s.rate=rate*flip;
    s.uv=.5+flip*(frac(local)-.5);
    // Do not use a per-pixel noise threshold to select the slice. In a
    // contested street the continuous impact field controls penetration.
    bool street=battle>.001;
    bool intact=wear<(street?.09:.71);
    bool spall=wear<(street?.32:.97);
    bool breach=wear<(street?.81:1.);
    s.layer=floor(intact?pick*8.:spall?8.+16.*pick:breach?24.+24.*pick:48.+16.*pick);
    s.damage=spall?1.:street?smoothstep(.24,.81,battle+.24*(wear-.65)):.78;
    return s;
}

// A ray may hit an adjacent course. Re-address it instead of clamping
// the original brick's edge or wrapping the texture back onto itself.
float4 slabRead(Slab s,float2 p,float2 offset,float battle,float level) {
    float2 uv=s.uv+s.rate*offset;
    [branch] if(any(abs(uv-.5)>.5)) {
        s=slabAt(p,offset,battle);
        uv=s.uv;
    }
    float4 t=pavingMap.SampleLevel(linearS,float3(uv,s.layer),level);
    float edge=min(min(uv.x,1.-uv.x)*2.,min(uv.y,1.-uv.y));
    float mortar=.025+.14*(1.-smoothstep(.002,.036,edge));
    return lerp(float4(mortar,0.,1.,.55),t,s.damage);
}

struct PavingHit {
    float2 offset,slope;
    float depth,soil,ao,tint,shadow;
};

PavingHit tracePaving(float2 p,float3 view,float battle,float coverage,float pixel) {
    PavingHit hit=(PavingHit)0;
    if(battle>0.) battle=max(.002,battle+.49*(noise(p*.61)-.5)+.17*(noise(p*1.68)-.5));
    Slab slab=slabAt(p,0.,battle);
    float lod=clamp(log2(max(1.,pixel*205.)),0.,7.);
    float visibility=coverage*(1.-smoothstep(.044,.139,pixel));
    float travel=slabDepth*visibility*smoothstep(.074,.28,view.y);
    float2 ray=-view.xz*(travel/max(.12,view.y));
    float4 top=slabRead(slab,p,0.,battle,lod);
    if(top.b==0. && top.r==0.) return hit; // no map in a source-only install
    float4 tap=top;
    float depth=top.r;
    [branch] if(travel>.001 && top.r>.001) {
        // Intersect the first front face, then bracket and refine it. The
        // original plane remains the upper bound for the entire ray.
        int steps=7+int(16.*(1.-saturate(view.y)));
        float lo=0.,hi=0.,a=top.r,b=0.;
        [loop] for(int j=1;j<=steps;j++) {
            hi=float(j)/steps;
            b=slabRead(slab,p,ray*hi,battle,lod).r-hi;
            if(b<=0.)break;
            lo=hi;
            a=b;
        }
        [loop] for(int k=0;k<4;k++) {
            float mid=.5*(lo+hi);
            float test=slabRead(slab,p,ray*mid,battle,lod).r-mid;
            if(test>0.){lo=mid;a=test;}
            else {hi=mid;b=test;}
        }
        depth=lerp(lo,hi,saturate(a/max(.00001,a-b)));
        hit.offset=ray*depth;
        tap=slabRead(slab,p,hit.offset,battle,lod);
    }
    hit.depth=depth*coverage;
    hit.soil=tap.g*coverage;
    hit.ao=(1.-tap.b)*coverage;
    hit.tint=(tap.a-.55)*coverage;
    [branch] if(visibility>.001) {
        // Filter on the projected footprint before differencing in world
        // units. Differentiating the displaced UV would bridge occlusion edges.
        float r=max(.0044,pixel*.71);
        float2 slope=0.;
        [loop] for(int j=0;j<4;j++) {
            float2 axis=j<2?float2(1,0):float2(0,1);
            if(j%2==1)axis=-axis;
            slope+=axis*slabRead(slab,p,hit.offset+r*axis,battle,lod).r;
        }
        slope*=.5*slabDepth*visibility/r;
        hit.slope=slope*min(1.,3.2/max(.01,length(slope)));
        // The two sides of a near-vertical hit can be different materials.
        // Shade the exposed side at the depth of the intersection.
        float side=smoothstep(1.25,3.2,length(slope));
        hit.soil*=1.-side;
        hit.ao=lerp(hit.ao,.15+.48*depth,side);
        hit.tint*=1.-side;
        // Contact shadows from the sun use the same surface as the view ray.
        // Do not sample the global shadow map under the unmoved terrain plane.
        [branch] if(depth>.085) {
            float block=0.;
            [loop] for(int i=1;i<=6;i++) {
                float rise=depth*(i/6.);
                float2 q=hit.offset+L.xz*(rise*slabDepth/L.y);
                float obstruction=depth-rise-slabRead(slab,p,q,battle,lod).r;
                block=max(block,smoothstep(.016,.071+.12*rise,obstruction));
            }
            hit.shadow=block*visibility;
        }
    }
    return hit;
}

// Keep fine hairline faults on pieces that still have a dressed face.
float hairline(float2 p,float battle,float stain,float grit,float thickness,inout float3 n) {
    float2 tile=course(p),id=floor(tile);
    float2 key=float2(hash(id+float2(9,47)),hash(id+float2(51,6)));
    float2 axis=step(.5,key)*2.-1.;
    float2 corner=(frac(tile)-.5)*axis+.5;
    float age=saturate(.18+.47*stain+.58*battle);
    float loss=saturate((age-hash(id+18.))*2.68);
    float jagged=.104*grit+.062*(noise(p*19.)-.5);
    float shift=.22+.52*frac(key.y*2.);
    float bend=.35+.67*key.x;
    float lineA=corner.x-shift+(corner.y-.5)*bend+jagged;
    float lineB=corner.x-shift-(corner.y-.5)*.53+jagged*.71;
    float crack=min(abs(lineA),abs(lineB)+saturate(.5-corner.y));
    float width=.025+.022*battle;
    float split=smoothstep(.24,.82,loss)*(1.-smoothstep(.001,width,crack))*(1.-thickness*.82);
    float2 lip=axis*sign(lineA)*split*.32;
    n=normalize(n-float3(lip.x,0,lip.y));
    return split;
}
