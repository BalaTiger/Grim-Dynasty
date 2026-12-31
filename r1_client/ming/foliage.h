// Renderer-only detail. Never insert these blades into picking or navigation.
// The worker constructs the roots from the same triangles that will be drawn.
typedef struct { float x,y,z; BYTE r,g,b,kind; float dx,dy,dz,fade; } Sprout;
typedef struct { Sprout *data; UINT count,capacity; } PlantList;
typedef struct { float x,y,z; BYTE r,g,b,mat; } LandPoint;
_Static_assert(sizeof(Sprout)==32 && sizeof(LandPoint)==16,"Ming instance/scene layout");
static PlantList plants;
static ID3D11Buffer *leafStream,*leafIndices;
static ID3D11InputLayout *leafLayout;
static ID3D11VertexShader *leafVS,*leafDepth;
enum { CLUMP_BLADES=12, VISIBLE_CLUMPS=49152 };
static UINT farPlants;

static unsigned plantHash(unsigned n) {
    n^=n>>16; n*=0x7feb352du; n^=n>>15; n*=0x846ca68bu;
    return n^(n>>16);
}
static float plantRand(unsigned n) { return (plantHash(n)>>8)*(1.f/16777216.f); }
static float plantSaturate(float x) { return fmaxf(0,fminf(1,x)); }

static void addSprout(PlantList *list,Sprout s) {
    if (list->count==list->capacity) {
        UINT n=list->capacity?2*list->capacity:4096;
        if(n>262144)return;
        Sprout *p=realloc(list->data,n*sizeof(*p));
        if(!p)return;
        list->data=p;
        list->capacity=n;
    }
    list->data[list->count++]=s;
}
static BOOL grassy(LandPoint v) {
    unsigned m=v.mat&31;
    // Skip dunes, salt, tilled ground, flagged fords, roofs and paving.
    if(m<9 || m>=26 || m==16 || m==17 || m==18 || m==23 || m==24)return FALSE;
    if(v.mat>=41 && !(v.r&1) && !(v.g&3) && !(v.b&3))return FALSE;
    return TRUE;
}
static void plantTriangle(PlantList *out,LandPoint a,LandPoint b,LandPoint c) {
    if(a.mat==39 && (a.r&7)==0 && ((a.g&7)==1 || (a.g&7)==2)){
        addSprout(out,(Sprout){a.x,a.y,a.z,a.r&248,a.g&248,a.b,a.g&7,
                              c.x-a.x,c.y-a.y,c.z-a.z,1});
        return;
    }
    if(!grassy(a) || !grassy(b) || !grassy(c))return;
    // A large rise denotes a bare rock face. Don't seed across the water line.
    if(fmaxf(fabsf(a.y-b.y),fmaxf(fabsf(a.y-c.y),fabsf(b.y-c.y)))>1.42f)return;
    unsigned key=(unsigned)(int)a.x*73856093u ^ (unsigned)(int)a.z*19349663u ^
                 (b.x==a.x?0x71c58ed1u:0x5a38f951u);
    float lush=.50f+.27f*sinf(a.x*.39f+a.z*.17f)+.23f*cosf(a.z*.61f-a.x*.21f);
    for(unsigned i=0;i<6;i++) {
        unsigned h=key+11*i;
        float u=plantRand(h),v=plantRand(h+1);
        if(u+v>1){u=1-u;v=1-v;}
        float w=1-u-v;
        float gap=(a.r*w+b.r*u+c.r*v-100.f)/18.f;
        if(gap<.36f || plantRand(h+2)>(.21f+.86f*lush)*plantSaturate((gap-.36f)*.78f))continue;
        float y=a.y*w+b.y*u+c.y*v;
        if(y<.035f)continue;
        float x=a.x+(b.x-a.x)*u+(c.x-a.x)*v,z=a.z+(b.z-a.z)*u+(c.z-a.z)*v;
        float dry=plantSaturate(.59f-.55f*lush+.41f*plantRand(h+3)+.24f*sinf(z*.63f+x*.21f));
        float height=(.21f+.54f*lush)*(.48f+.96f*plantRand(h+4));
        addSprout(out,(Sprout){x,y-.041f,z,(BYTE)(57+112*dry),(BYTE)(83+58*dry),
                        (BYTE)(34+34*dry),0,plantRand(h+5),height,0,1});
    }
}

static void collectPlants(PlantList *out,const BYTE *data,UINT vertices) {
    out->count=0;
    for(UINT i=0;i+2<vertices;i+=3){
        const BYTE *p=data+16*i;
        if(p[15]!=39 && (p[15]&31)<9)continue;
        LandPoint t[3];
        memcpy(t,p,sizeof(t));
        plantTriangle(out,t[0],t[1],t[2]);
    }
}

static BOOL initPlantBuffers(void) {
    // Three pairs of vertices and one tip. Adjacent triangles reuse the
    // curved centreline evaluation in the hardware vertex cache.
    unsigned short indices[CLUMP_BLADES*15];
    for(int i=0;i<CLUMP_BLADES;i++)
        for(int j=0;j<5;j++){
            int base=7*i+j,k=15*i+3*j;
            indices[k]=base+(j&1); indices[k+1]=base+1-(j&1); indices[k+2]=base+2;
        }
    D3D11_BUFFER_DESC b={0};
    b.Usage=D3D11_USAGE_IMMUTABLE; b.BindFlags=D3D11_BIND_INDEX_BUFFER;
    b.ByteWidth=sizeof(indices);
    D3D11_SUBRESOURCE_DATA init={indices,0,0};
    if(FAILED(g_device->lpVtbl->CreateBuffer(g_device,&b,&init,&leafIndices)))return FALSE;
    b.Usage=D3D11_USAGE_DYNAMIC; b.BindFlags=D3D11_BIND_VERTEX_BUFFER;
    b.CPUAccessFlags=D3D11_CPU_ACCESS_WRITE; b.ByteWidth=VISIBLE_CLUMPS*sizeof(Sprout);
    return SUCCEEDED(g_device->lpVtbl->CreateBuffer(g_device,&b,NULL,&leafStream));
}

static UINT streamPlants(float x,float z) {
    farPlants=0;
    if(!plants.count)return 0;
    D3D11_MAPPED_SUBRESOURCE mapped;
    if(FAILED(g_context->lpVtbl->Map(g_context,(ID3D11Resource*)leafStream,0,
                                      D3D11_MAP_WRITE_DISCARD,0,&mapped)))return 0;
    Sprout *dst=mapped.pData;
    UINT n=0;
    float tanX=g_frameW*.5f/g_frameFocal,tanY=g_frameH*.5f/g_frameFocal;
    for(UINT i=0;i<plants.count && n<VISIBLE_CLUMPS;i++){
        Sprout s=plants.data[i];
        float dx=x-s.x,dz=z-s.z,d2=dx*dx+dz*dz;
        // Keep the overlap wider than a streaming step. Crown silhouettes
        // persist in the distance while the understory fades into the soil.
        float end=s.kind?72.f:39.f;
        if(d2>=end*end)continue;
        // Conservative margins include off-camera shadow casters. Cull
        // before expanding either pass and always give the near ring priority.
        float u=s.x-g_eyePos[0],v=s.y-g_eyePos[1],w=s.z-g_eyePos[2];
        float depth=u*g_eyeFwd[0]+v*g_eyeFwd[1]+w*g_eyeFwd[2];
        float margin=s.kind?18.f:3.f;
        if(depth < -margin ||
           fabsf(u*g_eyeRight[0]+v*g_eyeRight[1]+w*g_eyeRight[2])>depth*tanX+margin ||
           fabsf(u*g_eyeUp[0]+v*g_eyeUp[1]+w*g_eyeUp[2])>depth*tanY+margin)continue;
        s.fade=plantSaturate((end-sqrtf(d2))*(s.kind?.064f:.091f));
        // Match the end of the extra blades' continuous fade in bladeVertex.
        // View depth alone used to drop seven blades at once during a zoom.
        if(d2>=32.f*32.f) {
            if(n+farPlants<VISIBLE_CLUMPS)dst[VISIBLE_CLUMPS-1-farPlants++]=s;
        } else dst[n++]=s;
    }
    if(n+farPlants>VISIBLE_CLUMPS)farPlants=VISIBLE_CLUMPS-n;
    g_context->lpVtbl->Unmap(g_context,(ID3D11Resource*)leafStream,0);
    return n;
}

static void drawPlants(UINT n,ID3D11VertexShader *vs) {
    if(!n && !farPlants)return;
    UINT stride=sizeof(Sprout),offset=0;
    g_context->lpVtbl->IASetInputLayout(g_context,leafLayout);
    g_context->lpVtbl->IASetVertexBuffers(g_context,0,1,&leafStream,&stride,&offset);
    g_context->lpVtbl->IASetIndexBuffer(g_context,leafIndices,DXGI_FORMAT_R16_UINT,0);
    g_context->lpVtbl->VSSetShader(g_context,vs,NULL,0);
    if(n)g_context->lpVtbl->DrawIndexedInstanced(g_context,15*CLUMP_BLADES,n,0,0,0);
    if(farPlants)g_context->lpVtbl->DrawIndexedInstanced(g_context,15*5,farPlants,0,0,
                                                        VISIBLE_CLUMPS-farPlants);
}
