// Position-based cloth in world axes, rebased at the actor. Metres per unit
// = 0.70. Row zero is pinned to the animated surface. Boundary embroidery
// shares the displacements of the nearest particle with the actual hem.
typedef struct { float x,y,z; } Thread3;
typedef struct { Thread3 delta; float flexible; } ClothOffset;
typedef struct {
    Thread3 pos,prev,goal,oldGoal,rest,target;
    UINT vertex;
    float mobility;
} Particle;
typedef struct { UINT to,from; } Stitch;
typedef struct {
    UINT part,kind,h,w,copies;
    Particle *node;
    Stitch *stitch;
} ClothPanel;
static ClothPanel fabric[64];
static UINT panelCount,clothSize;
static ClothOffset *displacement;
static CharVertex *pattern;
#ifndef FABRIC_PROBE
static ID3D11Buffer* fabricGPU;
static ID3D11ShaderResourceView* fabricView;
#endif
static inline Thread3 plus3(Thread3 a,Thread3 b) { return (Thread3){a.x+b.x,a.y+b.y,a.z+b.z}; }
static inline Thread3 minus3(Thread3 a,Thread3 b) { return (Thread3){a.x-b.x,a.y-b.y,a.z-b.z}; }
static inline Thread3 times3(Thread3 a,float s) { return (Thread3){a.x*s,a.y*s,a.z*s}; }
static inline float dp3(Thread3 a,Thread3 b) { return a.x*b.x+a.y*b.y+a.z*b.z; }
static inline float mag3(Thread3 a) { return sqrtf(dp3(a,a)); }
static inline Thread3 mix3(Thread3 a,Thread3 b,float t) { return plus3(a,times3(minus3(b,a),t)); }
static inline Thread3 cap3(Thread3 a,float r) {
    float d=dp3(a,a);
    return d>r*r?times3(a,r/sqrtf(d)):a;
}
static Thread3 clothJoint(int j,Thread3 p) {
    const float *m=g_snapshot.bones[j];
    CharState s=g_snapshot.state;
#ifndef FABRIC_PROBE
    if(localSkin) s.x=s.y=s.z=0.f;
#endif
    return (Thread3){m[0]*p.x+m[1]*p.y+m[2]*p.z+(m[3]-s.x),
                     m[4]*p.x+m[5]*p.y+m[6]*p.z+(m[7]-s.y),
                     m[8]*p.x+m[9]*p.y+m[10]*p.z+(m[11]-s.z)};
}
static Thread3 targetFor(Particle *q) {
    CharVertex v=pattern[q->vertex];
    Thread3 p={0};
    for(int k=0;k<4;k++) if(v.bw[k]>0)
        p=plus3(p,times3(clothJoint(v.bi[k],q->rest),v.bw[k]));
    return p;
}
#include "self_contact.h"

static void releaseFabric(void) {
    for(UINT j=0;j<panelCount;j++) {
        free(fabric[j].node); free(fabric[j].stitch);
    }
    free(displacement); free(pattern);
    free(warp);free(bands);
#ifndef FABRIC_PROBE
    if(fabricView) fabricView->lpVtbl->Release(fabricView);
    if(fabricGPU) fabricGPU->lpVtbl->Release(fabricGPU);
#endif
}
static int loadFabric(CharVertex* source,UINT count) {
    FILE* f=fopen("ming/cloth.bin","rb");
    if(!f)return 0;
    UINT head[3];
    int ok=0;
    if(fread(head,4,3,f)!=3 || memcmp(head,"CL01",4) || head[1]!=count ||
       !head[2] || head[2]>64)goto done;
    panelCount=head[2];
    UINT nodes=0,rows=0;
    for(UINT j=0;j<panelCount;j++) {
        ClothPanel* p=fabric+j;
        UINT spec[5];
        if(fread(spec,4,5,f)!=5)goto done;
        p->part=spec[0]; p->kind=spec[1]; p->h=spec[2]; p->w=spec[3]; p->copies=spec[4];
        if(p->part<3 || p->part>5 || (p->kind!=1 && p->kind!=2) ||
           p->h<2 || p->h>128 || p->w<2 || p->w>128 || p->copies>count)goto done;
        nodes+=p->w*p->h;
        rows+=p->h-1;
        if(nodes>count)goto done;
        p->node=calloc(p->w*p->h,sizeof(Particle));
        p->stitch=calloc(p->copies+1,sizeof(Stitch));
        if(!p->node || !p->stitch)goto done;
        UINT lo=armorParts[p->part].base,hi=armorParts[p->part+1].base;
        for(UINT i=0;i<p->w*p->h;i++) {
            Particle* q=p->node+i;
            if(fread(&q->vertex,4,1,f)!=1 || q->vertex<lo || q->vertex>=hi)goto done;
            CharVertex v=source[q->vertex];
            q->rest=(Thread3){v.x,v.y,v.z};
            q->mobility=(float)(i/p->w)/(p->h-1);
        }
        if(fread(p->stitch,sizeof(Stitch),p->copies,f)!=p->copies)goto done;
        for(UINT i=0;i<p->copies;i++){
            Stitch s=p->stitch[i];
            if(s.to<lo||s.to>=hi||s.from<lo||s.from>=hi)goto done;
        }
    }
    clothSize=count;
    displacement=calloc(count,sizeof(ClothOffset));
    warp=calloc(nodes,sizeof *warp);
    bands=calloc(rows,sizeof *bands);
    if(!displacement || !warp || !bands)goto done;
#ifndef FABRIC_PROBE
    D3D11_BUFFER_DESC d={0};
    d.ByteWidth=count*sizeof(ClothOffset); d.StructureByteStride=sizeof(ClothOffset);
    d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    d.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    d.CPUAccessFlags=D3D11_CPU_ACCESS_WRITE; d.Usage=D3D11_USAGE_DYNAMIC;
    if(FAILED(g_device->lpVtbl->CreateBuffer(g_device,&d,NULL,&fabricGPU)))goto done;
    D3D11_SHADER_RESOURCE_VIEW_DESC desc={0};
    desc.ViewDimension=D3D11_SRV_DIMENSION_BUFFER; desc.Buffer.NumElements=count;
    if(FAILED(g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)fabricGPU,&desc,&fabricView)))goto done;
#endif
    pattern=source;
    ok=1;
done:
    fclose(f);return ok;
}

// The closer a node is to the belt, the more its target follows the pose.
// A soft bend link spans two edges. Diagonals resist bias shear.
static inline void linkCloth(Particle *a,Particle *b,float strength,float conform,float bend) {
    Thread3 d=minus3(b->pos,a->pos);
    float m=a->mobility+b->mobility;
    if(m<1.e-6f)return;
    float length=mag3(d);
    if(length<1.e-6f)return;
    float base=mag3(minus3(b->rest,a->rest));
    float goal=mag3(minus3(b->target,a->target));
    float rest=base+(goal-base)*conform;
    // A soft directional constraint resists inverting neighbouring cells,
    // leaving common translation (the swing of the whole fold) unconstrained.
    Thread3 shape=minus3(b->target,a->target);
    Thread3 fix=times3(d,strength*(length-rest)/(length*m));
    if(strength>.25f){
        // Preserve edge length but allow the warp to rotate freely away
        // from the shoulder. A stiff directional spring here froze the
        // baked pose even with very little attraction to the skin.
        float free=.5f*m;
        float weight=conform>.3f?.72f-.09f*free:bend+.31f*(1.f-free)*(1.f-free);
        fix=mix3(fix,times3(minus3(d,shape),strength/m),weight);
    }
    a->pos=plus3(a->pos,times3(fix,a->mobility));
    b->pos=minus3(b->pos,times3(fix,b->mobility));
}

typedef struct { Thread3 a,axis; float inv,r0,r1; } BodyCapsule;
static BodyCapsule collider[6],lastBody[6];
static void segment(int i,Thread3 a,Thread3 b,float ra,float rb) {
    Thread3 axis=minus3(b,a);
    collider[i]=(BodyCapsule){a,axis,1.f/fmaxf(dp3(axis,axis),.0001f),ra,rb};
}
static void fitBody(void) {
    // The same dispatch splints sit outside each torso's mantle.
    float z=armorChoice[1]==0?-.328f:-.478f;
    segment(5,clothJoint(17,(Thread3){-.108f,1.783f,z}),
              clothJoint(17,(Thread3){.198f,1.937f,z}),.082f,.082f);
    segment(0,clothJoint(2,(Thread3){0,1.36f,-.018f}),clothJoint(17,(Thread3){0,1.93f,-.046f}),.168f,.24f);
    for(int i=0;i<2;i++){
        float s=i?-1.f:1.f;
        Thread3 hip=clothJoint(18+i,(Thread3){s*.144f,1.364f,-.012f});
        Thread3 knee=clothJoint(27+i,(Thread3){s*.204f,.751f,-.065f});
        Thread3 foot=clothJoint(32+i,(Thread3){s*.264f,.139f,-.127f});
        // HM08's quadriceps sit forward of the femur. Fit the padded
        // trouser envelope in thigh space so it turns with a raised leg.
        Thread3 upper=clothJoint(18+i,(Thread3){s*.132f,1.316f,.015f});
        Thread3 lower=clothJoint(18+i,(Thread3){s*.201f,.771f,-.052f});
        segment(1+2*i,mix3(upper,hip,.12f),mix3(lower,knee,.12f),.155f,.120f);
        segment(2+2*i,knee,foot,.116f,.084f);
    }
}
static void repel(Particle* q){
    for(int i=0;i<6;i++) {
        BodyCapsule c=collider[i];
        float f=fminf(1.f,fmaxf(0,dp3(minus3(q->pos,c.a),c.axis)*c.inv));
        Thread3 p=plus3(c.a,times3(c.axis,f)),d=minus3(q->pos,p);
        float r=c.r0+(c.r1-c.r0)*f;
        if(dp3(d,d)<r*r)q->pos=plus3(p,times3(d,r/fmaxf(mag3(d),1.e-6f)));
    }
    q->pos.y=fmaxf(q->pos.y,.028f);
}

static void preparePanel(ClothPanel* p,Thread3 shift,int reset) {
    const int n=p->w*p->h;
    Particle *nodes=p->node;
    for(int i=0;i<n;i++){
        Particle *q=nodes+i;
        q->oldGoal=minus3(q->goal,shift);
        q->goal=targetFor(q);
        if(reset) {
            q->oldGoal=q->prev=q->pos=q->goal;
        } else {
            q->pos=minus3(q->pos,shift);
            q->prev=minus3(q->prev,shift);
        }
    }
}
static void predictPanel(ClothPanel *p,Thread3 flow,float phase,float t) {
    const int n=p->w*p->h,cape=p->kind==2;
    const int tie=cape && p->w==5, scrap=cape && p->part==3 && !tie;
    Particle *nodes=p->node;
    const float side=nodes[p->w/2].rest.x;
    const float seed=side*12.7f+p->h*.87f+p->part*2.1f;
    const float weight=tie?1.47f:scrap?1.31f:cape?(p->part==4?.77f:1.03f):.49f;
    const float drag=tie?.964f:scrap?.976f:cape?.978f:.957f;
    const float pull=tie?.0023f:scrap?.0012f:cape?.0024f:.020f;
    // A common pressure envelope, then travelling folds and independent
    // edge flutter. Integrate only the extra air forces, not the skin pose.
    const float gust=.62f+.30f*sinf(1.43f*phase)+.19f*sinf(2.51f*phase+.7f);
    float speed=mag3(flow);
    for(int i=0;i<n;i++) {
        Particle *q=nodes+i;
        Thread3 target=q->target=mix3(q->oldGoal,q->goal,t);
        float free=q->mobility;
        if(!free) {q->pos=q->prev=target;continue;}
        Thread3 velocity=cap3(minus3(q->pos,q->prev),.148f);
        q->prev=q->pos;
        float across=(float)(i%p->w)/(p->w-1)-.5f;
        float wave=sinf(phase*(4.4f+.13f*p->part)+seed-3.8f*free+across*2.45f);
        float ripple=sinf(phase*(10.2f+side*2.3f)-7.9f*free+across*5.8f-seed);
        float pressure=weight*(gust*11.f+.21f*speed)*(.3f+.7f*free);
        float flap=pressure*(.78f*wave+.45f*ripple*free);
        Thread3 force=plus3(times3(flow,weight),(Thread3){pressure*.71f+flap,
                      -14.01f+.27f*flap,pressure*.49f-.83f*flap});
        Thread3 next=plus3(q->pos,plus3(times3(velocity,drag),times3(force,1.f/14400.f)));
        float compliance=pull+(cape?.012f:.064f)*(1.f-free)*(1.f-free);
        q->pos=mix3(next,target,compliance);
    }
}
static void constrainPanel(ClothPanel *p,float t,int pass){
    const int w=p->w,n=w*p->h,cape=p->kind==2;
    const float conform=cape?.13f:.57f;
    const float bend=w==31?.30f:.12f;
    Particle *nodes=p->node;
    for(int i=0;i<n;i++) {
        int j=pass&1?n-1-i:i;
        int x=j%w,y=j/w;
        Particle* q=nodes+j;
        if(x)linkCloth(q,q-1,.89f,conform,bend);
        if(y)linkCloth(q,q-w,.96f,conform,bend);
        if(y && x)linkCloth(q,q-w-1,.41f,conform,bend);
        if(y && x<w-1)linkCloth(q,q-w+1,.41f,conform,bend);
        if(y>1)linkCloth(q,q-2*w,.29f,conform,bend);
        if(x>1)linkCloth(q,q-2,.26f,conform,bend);
    }
    for(int i=w;i<n;i++) {
        Particle *q=nodes+i;
        Thread3 goal=mix3(q->oldGoal,q->goal,t);
        float reach=(cape?(w==5?.19f:p->part==3?.32f:.69f):.224f)*q->mobility;
        q->pos=plus3(goal,cap3(minus3(q->pos,goal),reach));
        repel(q);
    }
}
static void publishPanel(ClothPanel *p){
    int w=p->w,n=w*p->h;
    Particle *nodes=p->node;
    for(int i=0;i<n;i++){
        Particle *q=nodes+i;
        if(i<w)q->pos=q->prev=q->goal;
        displacement[q->vertex]=(ClothOffset){minus3(q->pos,q->goal),1.f};
    }
    for(UINT i=0;i<p->copies;i++){
        Stitch s=p->stitch[i];
        displacement[s.to]=displacement[s.from];
    }
}

// Emit a small numeric check only during an offline motion capture.
static int measureFabric(void){
    float peak[3]={0};
    for(UINT i=0;i<panelCount;i++){
        ClothPanel *p=fabric+i;
        if(p->part!=3+armorChoice[1])continue;
        for(UINT j=0;j<p->w*p->h;j++){
            float d=mag3(displacement[p->node[j].vertex].delta);
            if(!isfinite(d))return 0;
            int group=j<p->w?0:p->kind;
            peak[group]=fmaxf(peak[group],d);
        }
    }
    printf("Cloth %.6f %.6f %.6f\n",peak[0],peak[1],peak[2]);
    return peak[0]==0;
}

static void updateFabric(double now,Thread3 origin,int single) {
    static int previous=-1;
    static double time,remaining;
    static Thread3 last,wind;
    int selected=3+(int)armorChoice[1];
    Thread3 shift=minus3(origin,last);
    double dt=now-time;
    int reset=selected!=previous || dt>.24 || dt<0 || dp3(shift,shift)>3.f;
    if(reset) {
        remaining=0; shift=(Thread3){0};wind=(Thread3){0};
        memset(displacement,0,clothSize*sizeof(ClothOffset));
        dt=1./60.;
    }
    if(single){reset=1;dt=1./60.;remaining=0;shift=(Thread3){0};}
    remaining+=fmin(dt,.0667);
    int steps=(int)(remaining*120.+.000001);
    if(steps || reset) {
        remaining-=steps/120.;

        Thread3 speed=times3(shift,120.f/(float)(steps?steps:1));
        wind=mix3(wind,cap3(speed,12.f),.26f);
        Thread3 flow=times3(wind,-3.7f);
        flow.y=mag3(wind)*1.73f;
        fitBody();
        BodyCapsule finalBody[6];
        memcpy(finalBody,collider,sizeof collider);
        if(reset)memcpy(lastBody,collider,sizeof collider);
        else for(int j=0;j<6;j++)lastBody[j].a=minus3(lastBody[j].a,shift);
        ClothPanel *active[64];
        int count=0;
        for(UINT i=0;i<panelCount;i++)if(fabric[i].part==selected){
            active[count++]=fabric+i;
            preparePanel(fabric+i,shift,reset);
        }
        // All cloth pieces must be in the same reference frame at each tick.
        for(int tick=1;tick<=steps;tick++){
            float t=(float)tick/steps;
            // Sweeping the body through the same substeps avoids a single
            // full-frame kick from a knee or the dispatch when changing course.
            for(int b=0;b<6;b++){
                BodyCapsule old=lastBody[b],next=finalBody[b];
                Thread3 a=mix3(old.a,next.a,t);
                segment(b,a,plus3(a,mix3(old.axis,next.axis,t)),next.r0,next.r1);
            }
            float phase=12.f+(float)(now-remaining)-(steps-tick)/120.f;
            for(int j=0;j<count;j++)predictPanel(active[j],flow,phase,t);
            for(int pass=0;pass<4;pass++){
                for(int j=0;j<count;j++)constrainPanel(active[j],t,pass);
                // The long robe overlaps four skirt panels. During a fast
                // turn resolve those layers before the last stretch pass.
                if(pass==3 || (selected==5 && pass==2 && mag3(wind)>3.f))
                    selfContact(selected);
            }
        }
        memcpy(lastBody,finalBody,sizeof lastBody);
        for(int j=0;j<count;j++)publishPanel(active[j]);
        last=origin;previous=selected;
#ifndef FABRIC_PROBE
        D3D11_MAPPED_SUBRESOURCE m;
        if(SUCCEEDED(g_context->lpVtbl->Map(g_context,(ID3D11Resource*)fabricGPU,0,D3D11_MAP_WRITE_DISCARD,0,&m))){
            memcpy(m.pData,displacement,clothSize*sizeof(ClothOffset));
            g_context->lpVtbl->Unmap(g_context,(ID3D11Resource*)fabricGPU,0);
        }
#endif
    }
    time=now;
#ifndef FABRIC_PROBE
    g_context->lpVtbl->VSSetShaderResources(g_context,5,1,&fabricView);
#endif
}
