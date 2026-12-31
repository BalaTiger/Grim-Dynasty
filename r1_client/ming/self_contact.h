// Narrow cloth strips have long thin cells. Treat the warp threads between
// adjacent rows as capsules, not isolated beads. Refit two levels of bounds
// each substep. Only compare panels belonging to the equipped torso.
typedef struct { Thread3 low,high; } Bounds3;
typedef struct {
    Particle *a,*b;
    Bounds3 bounds;
} WarpEdge;
typedef struct {
    Bounds3 bounds;
    int first,count;
} WarpRow;
static WarpEdge *warp;
static WarpRow *bands;
static int activeRows[64];
static const float clearance=.016f; // about 1 cm between cloth centrelines
#ifdef FABRIC_PROBE
static int bypassContact;
static unsigned long long contacts;
#endif

static inline Bounds3 combine3(Bounds3 a,Bounds3 b){
    return (Bounds3){{fminf(a.low.x,b.low.x),fminf(a.low.y,b.low.y),fminf(a.low.z,b.low.z)},
                     {fmaxf(a.high.x,b.high.x),fmaxf(a.high.y,b.high.y),fmaxf(a.high.z,b.high.z)}};
}
static inline Bounds3 boundEdge(Particle *a,Particle *b){
    return combine3((Bounds3){a->pos,a->pos},(Bounds3){b->pos,b->pos});
}
static inline int overlaps3(Bounds3 a,Bounds3 b){
    return a.low.y<=b.high.y+clearance && b.low.y<=a.high.y+clearance &&
           a.low.x<=b.high.x+clearance && b.low.x<=a.high.x+clearance &&
           a.low.z<=b.high.z+clearance && b.low.z<=a.high.z+clearance;
}
static inline float unitClamp(float x){ return fminf(1.f,fmaxf(0.f,x)); }

// Closest points of two finite segments, including parallel and tip contacts.
// Use the previous separation direction when fast-moving edges swap sides.
static inline void unthread(WarpEdge *a,WarpEdge *b){
    Particle *p=a->a,*q=a->b,*r=b->a,*s=b->b;
    Thread3 u=minus3(q->pos,p->pos),v=minus3(s->pos,r->pos),w=minus3(p->pos,r->pos);
    float uu=dp3(u,u),uv=dp3(u,v),vv=dp3(v,v),uw=dp3(u,w),vw=dp3(v,w);
    float determinant=uu*vv-uv*uv;
    if(uu<1.e-12f || vv<1.e-12f)return;
    float t=determinant>uu*vv*1.e-6f?unitClamp((uv*vw-vv*uw)/determinant):0;
    float h=unitClamp((vw+uv*t)/vv);
    t=unitClamp((uv*h-uw)/uu);
    Thread3 d=minus3(plus3(w,times3(u,t)),times3(v,h));
    float square=dp3(d,d);
    if(square>=clearance*clearance)return;
    float wp=p->mobility*(1-t),wq=q->mobility*t,wr=r->mobility*(1-h),ws=s->mobility*h;
    float denom=wp*(1-t)+wq*t+wr*(1-h)+ws*h;
    if(denom<.0001f)return;
    Thread3 prev=minus3(mix3(p->prev,q->prev,t),mix3(r->prev,s->prev,h));
    Thread3 dir=dp3(prev,d)<0 || square<1.e-12f?prev:d;
    if(dp3(dir,dir)<1.e-12f)
        dir=minus3(mix3(p->goal,q->goal,t),mix3(r->goal,s->goal,h));
    if(dp3(dir,dir)<1.e-12f)dir=(Thread3){0,0,1};
    dir=times3(dir,1.f/mag3(dir));
    float push=fminf(clearance-dp3(dir,d),.014f);
    // Slide along the edge. Remove part of the impact speed so a fold
    // opens without bouncing. Pinned rows have zero inverse mass.
    Thread3 correction=times3(dir,.78f*push/denom);
    Thread3 damp=times3(correction,.68f);
    p->pos=plus3(p->pos,times3(correction,wp));
    q->pos=plus3(q->pos,times3(correction,wq));
    r->pos=minus3(r->pos,times3(correction,wr));
    s->pos=minus3(s->pos,times3(correction,ws));
    p->prev=plus3(p->prev,times3(damp,wp));
    q->prev=plus3(q->prev,times3(damp,wq));
    r->prev=minus3(r->prev,times3(damp,wr));
    s->prev=minus3(s->prev,times3(damp,ws));
#ifdef FABRIC_PROBE
    contacts++;
#endif
}

// Anti-fold limit along the warp, weft and bias. A contact between neighbouring
// cells must not reverse the seam or compress its pitch to zero. Project the
// change of the edge vector back into a ball around its skinned target.
static inline void protectFold(Particle *a,Particle *b,float slack){
    Thread3 tangent=minus3(a->target,b->target);
    float size=dp3(tangent,tangent);
    Thread3 strain=minus3(minus3(a->pos,b->pos),tangent);
    float stretch=dp3(strain,strain);
    // Ragged free edges have short, oblique cells with no neighbours on
    // one side. Bound the local change more tightly across the final rows.
    float tip=unitClamp((fmaxf(a->mobility,b->mobility)-.8f)*5.f);
    float limit=(.059f-.034f*tip)*size*(slack<1.f?1.f-(1.f-slack)*tip:slack);
    float mass=a->mobility+b->mobility;
    if(stretch<=limit || size<1.e-10f || mass==0)return;
    Thread3 fix=times3(strain,(sqrtf(limit/stretch)-1.f)/mass);
    a->pos=plus3(a->pos,times3(fix,a->mobility));
    b->pos=minus3(b->pos,times3(fix,b->mobility));
}
static void unfold(ClothPanel *panel){
    int w=panel->w,n=w*panel->h;
    // Short single-layer pieces have no overlapping lower facing.
    float slack=panel->kind!=2?1.f:w<31?2.5f:.32f;
    for(int pass=0;pass<4;pass++){
        for(int j=w;j<n;j++){
            int idx=(pass&1)?w+n-1-j:j;
            Particle *p=panel->node+idx;
            protectFold(p,p-w,slack);
            if(idx%w){
                protectFold(p,p-1,slack);
                protectFold(p,p-w-1,slack);
                protectFold(p-1,p-w,slack);
            }
        }
    }
}
static void selfContact(UINT selected){
#ifdef FABRIC_PROBE
    if(bypassContact)return;
#endif
    int nr=0,ne=0;
    for(UINT i=0;i<panelCount;i++){
        ClothPanel *p=fabric+i;
        if(p->part!=selected)continue;
        activeRows[i]=nr;
        for(UINT j=0;j<p->h-1;j++){
            WarpRow *row=bands+nr++;
            row->first=ne;
            row->count=p->w;
            Particle *a=p->node+j*p->w;
            for(UINT k=0;k<p->w;k++,a++){
                WarpEdge *edge=warp+ne++;
                *edge=(WarpEdge){a,a+p->w,boundEdge(a,a+p->w)};
                row->bounds=k?combine3(row->bounds,edge->bounds):edge->bounds;
            }
        }
    }
    for(UINT i=0;i<panelCount;i++)if(fabric[i].part==selected){
        int first=activeRows[i];
        for(int j=first;j<first+(int)fabric[i].h-1;j++){
            WarpRow *a=bands+j;
            for(int k=0;k<=j;k++){
                WarpRow *b=bands+k;
                if(!overlaps3(a->bounds,b->bounds))continue;
                int local=k>=first && j-k<=1;
                for(int x=0;x<a->count;x++){
                    WarpEdge *e=warp+a->first+x;
                    if(!overlaps3(e->bounds,b->bounds))continue;
                    int end=j==k?x-2:b->count;
                    for(int y=0;y<end;y++){
                        if(local && abs(x-y)<=2)continue;
                        WarpEdge *f=warp+b->first+y;
                        if(overlaps3(e->bounds,f->bounds))unthread(e,f);
                    }
                }
            }
        }
    }
    for(UINT i=0;i<panelCount;i++)if(fabric[i].part==selected)unfold(fabric+i);
}
