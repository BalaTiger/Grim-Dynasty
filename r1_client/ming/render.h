// Compiled only for GrimDynasty.exe. The test client keeps its original level.
static ID3D11VertexShader *landVS, *shadowVS, *panelVS;
static ID3D11PixelShader *landPS, *panelPS, *titlePS;
static ID3D11InputLayout *landLayout;
static ID3D11DepthStencilView *sunDepth;
static ID3D11ShaderResourceView *sunView, *panelView, *titleView;
static ID3D11BlendState *titleBlend;
static ID3D11Buffer *titleParams;
static ULONGLONG titleTime;
static UINT titleW, titleH;
static ID3D11SamplerState *panelSampler;
static ID3D11Buffer *landBuffer;
static UINT landCount, pickCount, panelW, panelH;
static float *pickFaces;
static D3D11_VIEWPORT panelRect;
static BOOL capturing;
static unsigned pbrView;
enum MingCamera { MAP_CAMERA, PORTRAIT_CAMERA, STREET_CAMERA };
static enum MingCamera mingCamera;
#include "weather.h"

static ID3D11VertexShader *actorShadow;
static ID3D11PixelShader *resolvePS;
static ID3D11RenderTargetView *filmTarget;
static ID3D11ShaderResourceView *filmView, *materialView;
static ID3D11RenderTargetView *materialTarget;
static ID3D11Buffer *lanternCB;
#include "lamp_grid.h"

// One producer and one consumer. D3D11 device resource creation is thread
// safe; the immediate context and the active scene stay on the render thread.
typedef struct {float x,y,z;} MingHill;
#include "foliage.h"
typedef struct {
    ID3D11Buffer *buffer,*reflectionIndices;
    PlantList plants;
    UINT reflectionCount;
    float *faces;
    UINT vertices, picks, hillCount;
    MingHill hills[128*128];
    MingLantern lamps[LAMP_CAPACITY];
    unsigned lampCount;
} MingUpload;
static MingUpload prepared;
static PTP_WORK sceneLoader;
enum { SCENE_EMPTY, SCENE_BUSY, SCENE_READY };
static volatile LONG loadState;

#define DROP(o) do { if (o) (o)->lpVtbl->Release(o); (o)=NULL; } while(0)
#include "brdf.h"
#include "probe.h"
#include "surfaces.h"
static void releaseMing(void) {
    releaseFabric();
    DROP(brdfView); DROP(materialTarget); DROP(materialView);
    DROP(surfaceView[0]); DROP(surfaceView[1]); DROP(surfaceSampler); DROP(pavingView);
    if (sceneLoader) {
        WaitForThreadpoolWorkCallbacks(sceneLoader,TRUE);
        CloseThreadpoolWork(sceneLoader);
        sceneLoader=NULL;
    }
    dropProbe();
    free(plants.data); free(prepared.plants.data);
    DROP(leafStream); DROP(leafIndices); DROP(leafVS); DROP(leafDepth); DROP(leafLayout);
    DROP(prepared.reflectionIndices); DROP(prepared.buffer); free(prepared.faces);
    DROP(actorShadow); DROP(resolvePS); DROP(filmTarget); DROP(filmView); DROP(lanternCB);
    DROP(landVS); DROP(shadowVS); DROP(panelVS); DROP(landPS); DROP(panelPS);
    DROP(landLayout); DROP(sunDepth); DROP(sunView); DROP(panelView);
    DROP(titleView); DROP(titleBlend); DROP(titlePS); DROP(titleParams);
    DROP(panelSampler); DROP(landBuffer); free(pickFaces);
}

static int mingShader(const char* name, ID3D11VertexShader** vs, ID3D11PixelShader** ps) {
    ID3DBlob* b=NULL;
    const char *file=vs==&actorShadow?"ming/armor.hlsl":"ming/landscape.hlsl";
    if (!compileShader(file,name,vs?"vs_5_0":"ps_5_0",&b)) return 0;
    void* data=b->lpVtbl->GetBufferPointer(b);
    size_t size=b->lpVtbl->GetBufferSize(b);
    HRESULT hr=vs?g_device->lpVtbl->CreateVertexShader(g_device,data,size,NULL,vs)
                 :g_device->lpVtbl->CreatePixelShader(g_device,data,size,NULL,ps);
    if (vs==&landVS && SUCCEEDED(hr)) {
        D3D11_INPUT_ELEMENT_DESC e[]={
            {"POSITION",0,DXGI_FORMAT_R32G32B32_FLOAT,0,0,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"COLOR",0,DXGI_FORMAT_R8G8B8A8_UNORM,0,12,D3D11_INPUT_PER_VERTEX_DATA,0}};
        hr=g_device->lpVtbl->CreateInputLayout(g_device,e,2,data,size,&landLayout);
    }
    if (vs==&leafVS && SUCCEEDED(hr)) {
        D3D11_INPUT_ELEMENT_DESC e[]={
            {"POSITION",0,DXGI_FORMAT_R32G32B32_FLOAT,0,0,D3D11_INPUT_PER_INSTANCE_DATA,1},
            {"COLOR",0,DXGI_FORMAT_R8G8B8A8_UNORM,0,12,D3D11_INPUT_PER_INSTANCE_DATA,1},
            {"TEXCOORD",0,DXGI_FORMAT_R32G32B32A32_FLOAT,0,16,D3D11_INPUT_PER_INSTANCE_DATA,1}};
        hr=g_device->lpVtbl->CreateInputLayout(g_device,e,3,data,size,&leafLayout);
    }
    DROP(b);
    return SUCCEEDED(hr);
}

static int initMing(void) {
    if (!initSurfaces() || !initBRDF() || !initProbe()) return 0;
    if (!initPaving()) printf("Paving relief unavailable, keeping flat courses\n");
    if(capturing && getenv("MING_PBR_VIEW")) {
        unsigned view=(unsigned)atoi(getenv("MING_PBR_VIEW"));
        if(view<=6) pbrView=view; // 6 is the capture-only paving height view
    }
    if (!mingShader("Land",&landVS,NULL) || !mingShader("Shadow",&shadowVS,NULL)
        || !mingShader("Leaves",&leafVS,NULL) || !mingShader("LeafShadow",&leafDepth,NULL)
        || !initPlantBuffers()
        || !mingShader("ArmorShadow",&actorShadow,NULL) || !mingShader("Develop",NULL,&resolvePS)
        || !mingShader("ProbeVS",&probeVS,NULL) || !mingShader("ProbePS",NULL,&probePS)
        || !mingShader("ConvolveProbe",NULL,&convolvePS)
        || !mingShader("Panel",&panelVS,NULL) || !mingShader("Paint",NULL,&landPS)
        || !mingShader("Ink",NULL,&panelPS) || !mingShader("Inscription",NULL,&titlePS)) return 0;
    D3D11_BLEND_DESC alpha={0};
    D3D11_RENDER_TARGET_BLEND_DESC *rt=&alpha.RenderTarget[0];
    rt->BlendEnable=TRUE;
    rt->SrcBlend=D3D11_BLEND_SRC_ALPHA; rt->DestBlend=D3D11_BLEND_INV_SRC_ALPHA;
    rt->BlendOp=rt->BlendOpAlpha=D3D11_BLEND_OP_ADD;
    rt->SrcBlendAlpha=D3D11_BLEND_ONE; rt->DestBlendAlpha=D3D11_BLEND_INV_SRC_ALPHA;
    rt->RenderTargetWriteMask=D3D11_COLOR_WRITE_ENABLE_ALL;
    if (FAILED(g_device->lpVtbl->CreateBlendState(g_device,&alpha,&titleBlend))) return 0;
    D3D11_BUFFER_DESC params={0};
    params.ByteWidth=16; params.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
    if (FAILED(g_device->lpVtbl->CreateBuffer(g_device,&params,NULL,&titleParams))) return 0;
    params.ByteWidth=sizeof(MingLampGrid);
    if (FAILED(g_device->lpVtbl->CreateBuffer(g_device,&params,NULL,&lanternCB))) return 0;
    D3D11_SAMPLER_DESC s={0};
    s.Filter=D3D11_FILTER_MIN_MAG_MIP_LINEAR;
    s.AddressU=s.AddressV=s.AddressW=D3D11_TEXTURE_ADDRESS_CLAMP;
    s.MaxLOD=D3D11_FLOAT32_MAX;
    if (FAILED(g_device->lpVtbl->CreateSamplerState(g_device,&s,&panelSampler))) return 0;
    D3D11_TEXTURE2D_DESC t={0};
    t.Width=t.Height=2048; t.MipLevels=t.ArraySize=t.SampleDesc.Count=1;
    t.Format=DXGI_FORMAT_R32_TYPELESS;
    t.BindFlags=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_DEPTH_STENCIL;
    ID3D11Texture2D* tex=NULL;
    if (FAILED(g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&tex))) return 0;
    D3D11_DEPTH_STENCIL_VIEW_DESC d={0};
    d.Format=DXGI_FORMAT_D32_FLOAT; d.ViewDimension=D3D11_DSV_DIMENSION_TEXTURE2D;
    D3D11_SHADER_RESOURCE_VIEW_DESC r={0};
    r.Format=DXGI_FORMAT_R32_FLOAT; r.ViewDimension=D3D11_SRV_DIMENSION_TEXTURE2D;
    r.Texture2D.MipLevels=1;
    HRESULT hr=g_device->lpVtbl->CreateDepthStencilView(g_device,(ID3D11Resource*)tex,&d,&sunDepth);
    if (SUCCEEDED(hr)) hr=g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)tex,&r,&sunView);
    DROP(tex);
    if (FAILED(hr)) return 0;
    t.Width=g_width; t.Height=g_height;
    t.Format=DXGI_FORMAT_R16G16B16A16_FLOAT;
    t.BindFlags=D3D11_BIND_RENDER_TARGET|D3D11_BIND_SHADER_RESOURCE;
    hr=g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&tex);
    if (SUCCEEDED(hr)) hr=g_device->lpVtbl->CreateRenderTargetView(g_device,(ID3D11Resource*)tex,NULL,&filmTarget);
    if (SUCCEEDED(hr)) hr=g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)tex,NULL,&filmView);
    DROP(tex);
    if (FAILED(hr)) return 0;
    t.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
    hr=g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&tex);
    if (SUCCEEDED(hr)) hr=g_device->lpVtbl->CreateRenderTargetView(g_device,(ID3D11Resource*)tex,NULL,&materialTarget);
    if (SUCCEEDED(hr)) hr=g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)tex,NULL,&materialView);
    DROP(tex);
    return SUCCEEDED(hr);
}

// The render mesh includes steep faces absent from the picking mesh. Retain
// one copy per terrain grid point for line-of-sight tests as the camera turns.
static MingHill mingHills[128*128];
static UINT mingHillCount;
static void mingCollectHills(MingUpload* out, const unsigned char* vertices, UINT count) {
    unsigned char seen[128*128]={0};
    out->hillCount=out->lampCount=0;
    for (UINT i=0;i<count;i++) {
        const unsigned char* p=vertices+16*i;
        unsigned material=p[15]&31;
        // One small cap triangle marks the centre of each luminous globe.
        if (material==30 && i%3==0 && p[12]==255 && out->lampCount<LAMP_CAPACITY) {
            MingLantern *lamp=&out->lamps[out->lampCount++];
            memcpy(lamp,p,12);
            lamp->power=1.f;
        }
        if (material<10 || material>25) continue;
        MingHill point;
        memcpy(&point,p,sizeof(point));
        // Each patch contains 105 x 106 samples on the same two-unit grid.
        UINT idx=((((unsigned)(int)point.x>>1)&127)<<7)|(((unsigned)(int)point.z>>1)&127);
        if (!seen[idx]) out->hills[out->hillCount++]=point;
        seen[idx]=1;
    }
}

static float mingClearPitch(float x,float y,float z,float yaw,float dist,float pitch) {
    static float raised;
    static ULONGLONG last;
    float sx=sinf(yaw),sz=cosf(yaw);
    float base=tanf(pitch*.01745329252f),slope=base;
    for (UINT i=0;i<mingHillCount;i++) {
        MingHill p=mingHills[i];
        if (p.y<y+1) continue;
        float a=p.x-x,b=p.z-z;
        float forward=a*sx+b*sz,side=fabsf(a*sz-b*sx);
        if (forward<1 || forward>dist+5 || side>=9) continue;
        float k=fminf(1.f,(9-side)*.2f)*fminf(1.f,(dist+5-forward)*.2f);
        float grade=(p.y-y+3.f)/fmaxf(5.f,forward-2.f);
        slope=fmaxf(slope,base+(grade-base)*k);
    }
    ULONGLONG now=GetTickCount64();
    float dt=fminf(1.f,(now-last)*.001f);
    last=now;
    float target=fminf(73.f,atanf(slope)*57.29577951f)-pitch;
    raised=fmaxf(target,raised*expf(-dt*3.f));
    return pitch+raised;
}

// Rename before opening so a producer can atomically publish the next revision.
enum { SCENE_FILE, PANEL_FILE, TITLE_FILE };
static void readMingFile(int kind) {
    BOOL panel=kind!=SCENE_FILE;
    const wchar_t* file=kind==TITLE_FILE?L"title.bin":(panel?L"overlay.bin":L"scene.bin");
    wchar_t src[DRIVER_PYTHON_PATH_CAP],dst[DRIVER_PYTHON_PATH_CAP];
    if (!driverPath(src,file) ||
        GetFileAttributesW(src)==INVALID_FILE_ATTRIBUTES ||
        !driverPath(dst,panel?L"loading.bin":L"loading_scene.bin") ||
        !MoveFileExW(src,dst,MOVEFILE_REPLACE_EXISTING)) return;
    FILE* f=_wfopen(dst,L"rb");
    if (!f) return;
    UINT h[2]={0};
    void* data=NULL;
    float* faces=NULL;
    ID3D11Texture2D* tex=NULL;
    ID3D11ShaderResourceView* srv=NULL;
    ID3D11Buffer* buffer=NULL;
    if (fread(h,sizeof(UINT),2,f)!=2 || !h[0] || !h[1]) goto done;
    if (panel ? (h[0]>4096 || h[1]>4096) : (h[0]>4000000 || h[1]>180000)) goto done;
    UINT bytes=panel?h[0]*h[1]*4:h[0]*16;
    data=malloc(bytes);
    if (!data || fread(data,1,bytes,f)!=bytes) goto done;
    D3D11_SUBRESOURCE_DATA sub={data,h[0]*4,0};
    if (panel) {
        D3D11_TEXTURE2D_DESC t={0};
        t.Width=h[0]; t.Height=h[1]; t.MipLevels=t.ArraySize=t.SampleDesc.Count=1;
        t.Format=DXGI_FORMAT_R8G8B8A8_UNORM; t.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        if (FAILED(g_device->lpVtbl->CreateTexture2D(g_device,&t,&sub,&tex))) goto done;
        if (FAILED(g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)tex,NULL,&srv))) goto done;
        if (kind==TITLE_FILE) {
            DROP(titleView); titleView=srv;
            titleW=h[0]; titleH=h[1]; titleTime=GetTickCount64();
        } else {
            DROP(panelView); panelView=srv;
            panelW=h[0]; panelH=h[1];
        }
    } else {
        faces=malloc(h[1]*36);
        if (!faces || fread(faces,36,h[1],f)!=h[1]) goto done;
        D3D11_BUFFER_DESC desc={0};
        desc.ByteWidth=bytes; desc.BindFlags=D3D11_BIND_VERTEX_BUFFER;
        desc.Usage=D3D11_USAGE_IMMUTABLE;
        if (FAILED(g_device->lpVtbl->CreateBuffer(g_device,&desc,&sub,&buffer))) goto done;
        prepared.buffer=buffer; prepared.vertices=h[0];
        prepared.reflectionIndices=makeProbeIndices(data,h[0],&prepared.reflectionCount);
        prepared.faces=faces; faces=NULL; prepared.picks=h[1];
        collectPlants(&prepared.plants,data,h[0]);
        mingCollectHills(&prepared,data,prepared.vertices);
    }
done:
    free(faces); free(data); DROP(tex);
    fclose(f); DeleteFileW(dst);
}

static void CALLBACK loadMingScene(PTP_CALLBACK_INSTANCE instance,void* context,PTP_WORK work) {
    readMingFile(SCENE_FILE);
    InterlockedExchange(&loadState,SCENE_READY);
}

static void adoptMingScene(void) {
    // Keep the previous scene on a partial read or failed allocation. The
    // collision triangles, occlusion samples and vertices advance together.
    if (!prepared.buffer) return;
    DROP(landBuffer); free(pickFaces);
    landBuffer=prepared.buffer; prepared.buffer=NULL;
    PlantList old=plants; plants=prepared.plants; prepared.plants=old;
    DROP(probeIndices);
    probeIndices=prepared.reflectionIndices; prepared.reflectionIndices=NULL;
    probeCount=prepared.reflectionCount;
    probeNext=6;
    pickFaces=prepared.faces; prepared.faces=NULL;
    landCount=prepared.vertices; pickCount=prepared.picks;
    // Upload once with the terrain. Turning or zooming must never change
    // which lights contribute to a stationary wall, bridge or character.
    // The windowless upload benchmark has no pixel-shader resources.
    if(lanternCB) {
        MingLampGrid grid;
        mingLightGrid(&grid,prepared.lamps,prepared.lampCount);
        g_context->lpVtbl->UpdateSubresource(g_context,(ID3D11Resource*)lanternCB,0,NULL,&grid,0,0);
    }
    mingHillCount=prepared.hillCount;
    memcpy(mingHills,prepared.hills,mingHillCount*sizeof(MingHill));
}

static void receiveMing(int kind) {
    if (kind!=SCENE_FILE) {
        readMingFile(kind);
        return;
    }
    LONG state=InterlockedCompareExchange(&loadState,SCENE_EMPTY,SCENE_READY);
    if (state==SCENE_BUSY) return;
    if (state==SCENE_READY) adoptMingScene();
    // Startup and the hidden one-frame renderer need the first scene now.
    if (!landBuffer || capturing) {
        readMingFile(kind);
        adoptMingScene();
        return;
    }
    wchar_t src[DRIVER_PYTHON_PATH_CAP];
    if (!driverPath(src,L"scene.bin") || GetFileAttributesW(src)==INVALID_FILE_ATTRIBUTES) return;
    if (!sceneLoader) sceneLoader=CreateThreadpoolWork(loadMingScene,NULL,NULL);
    if (!sceneLoader) {
        readMingFile(kind);
        adoptMingScene();
        return;
    }
    InterlockedExchange(&loadState,SCENE_BUSY);
    SubmitThreadpoolWork(sceneLoader);
}

// Intersect the camera ray with the same walkable triangles supplied to Recast.
// The first hit is the deck when the road beneath it is occluded.
static int pickMing(float dx,float dy,float dz,float* x,float* z) {
    float t=CAMERA_FAR;
    for (UINT i=0;i<pickCount;++i) {
        const float* p=pickFaces+i*9;
        float a=p[3]-p[0],b=p[4]-p[1],c=p[5]-p[2];
        float d=p[6]-p[0],e=p[7]-p[1],f=p[8]-p[2];
        float h=dy*f-dz*e,j=dz*d-dx*f,k=dx*e-dy*d;
        float det=a*h+b*j+c*k;
        if (fabsf(det)<1e-6f) continue;
        float u=g_eyePos[0]-p[0],v=g_eyePos[1]-p[1],w=g_eyePos[2]-p[2];
        float alpha=(u*h+v*j+w*k)/det;
        if (alpha<0 || alpha>1) continue;
        float r=v*c-w*b,s=w*a-u*c,q=u*b-v*a;
        float beta=(dx*r+dy*s+dz*q)/det;
        if (beta<0 || alpha+beta>1) continue;
        float ray=(d*r+e*s+f*q)/det;
        if (ray>0 && ray<t) t=ray;
    }
    if (t>=CAMERA_FAR) return 0;
    *x=g_eyePos[0]+dx*t; *z=g_eyePos[2]+dz*t;
    return 1;
}

static BOOL mapInput(HWND wnd,UINT msg,WPARAM wp,LPARAM lp) {
    if (msg==WM_KEYDOWN && (wp=='M' || (wp==VK_ESCAPE && panelW>500))) {
        if (!(lp & (1L<<30))) writeInput(0,0,3);
        g_dragging=0; ReleaseCapture(); return TRUE;
    }
    if (panelW<=500 && msg==WM_KEYDOWN && wp==VK_F8) {
        if (!(lp & (1L<<30))) pbrView=(pbrView+1)%6;
        return TRUE;
    }
    if (panelW<=500 && msg==WM_KEYDOWN && (wp==VK_F6 || wp==VK_F7)) {
        enum MingCamera next=wp==VK_F6?PORTRAIT_CAMERA:STREET_CAMERA;
        if (!(lp & (1L<<30))) mingCamera=mingCamera==next?MAP_CAMERA:next;
        return TRUE;
    }
    if (msg==WM_MOUSEWHEEL && panelW<=500) mingCamera=MAP_CAMERA;
    if (panelW<=500 && msg==WM_KEYDOWN && wp>='1' && wp<='9') {
        if (!(lp & (1L<<30))) {
            if (wp<='6') {
                int k=(int)wp-'1';
                armorChoice[k]=(armorChoice[k]+1)%(armorOffset[k+1]-armorOffset[k]);
            } else equipArmor(wp=='7'?"000000":wp=='8'?"111111":"220000");
        }
        return TRUE;
    }
    if (panelW<=500) return FALSE;
    if (msg==WM_KEYDOWN && wp==VK_HOME) {
        writeInput(0,0,8); return TRUE;
    }
    if (msg==WM_LBUTTONDOWN || msg==WM_MOUSEWHEEL) {
        POINT pt={(short)LOWORD(lp),(short)HIWORD(lp)};
        if (msg==WM_MOUSEWHEEL) ScreenToClient(wnd,&pt);
        float x=(pt.x-panelRect.TopLeftX)*panelW/panelRect.Width;
        float y=(pt.y-panelRect.TopLeftY)*panelH/panelRect.Height;
        if (x>=0 && x<panelW && y>=0 && y<panelH)
            writeInput(x,y,msg==WM_LBUTTONDOWN?4:((short)HIWORD(wp)>0?5:6));
        return TRUE;
    }
    return msg==WM_MOUSEMOVE;
}

#define CTX(fn,...) g_context->lpVtbl->fn(g_context,__VA_ARGS__)
static void drawMing(D3D11_VIEWPORT* screen,BOOL hero,const float *skyColor, Thread3 root,float now) {
    receiveMing(PANEL_FILE); receiveMing(TITLE_FILE);
    if (!landBuffer) return;
    CTX(PSSetConstantBuffers,2,1,&lanternCB);
    CTX(PSSetShaderResources,6,2,surfaceView);
    CTX(PSSetShaderResources,8,1,&brdfView);
    CTX(PSSetSamplers,3,1,&panelSampler);
    CTX(PSSetSamplers,6,1,&surfaceSampler);
    UINT stride=16, offset=0;
    CTX(IASetInputLayout,landLayout);
    CTX(IASetVertexBuffers,0,1,&landBuffer,&stride,&offset);
    CTX(VSSetConstantBuffers,0,1,&g_cb);
    CTX(PSSetConstantBuffers,0,1,&g_cb);
    D3D11_VIEWPORT sun={0,0,2048,2048,0,1};
    ID3D11ShaderResourceView* none=NULL;
    CTX(PSSetShaderResources,2,1,&none);
    CTX(OMSetRenderTargets,0,NULL,sunDepth);
    CTX(ClearDepthStencilView,sunDepth,D3D11_CLEAR_DEPTH,1,0);
    CTX(RSSetViewports,1,&sun);
    CTX(VSSetShader,shadowVS,NULL,0);
    CTX(PSSetShader,NULL,NULL,0);
    CTX(Draw,landCount,0);
    UINT plantCount=streamPlants(root.x,root.z);
    if(capturing && !getenv("MING_MOTION"))printf("Visible sprays %u near, %u far of %u\n",
                                                  plantCount,farPlants,plants.count);
    drawPlants(plantCount,leafDepth);
    if (hero) drawArmor(actorShadow,NULL);
    CTX(IASetInputLayout,landLayout);
    CTX(IASetVertexBuffers,0,1,&landBuffer,&stride,&offset);
    CTX(OMSetRenderTargets,0,NULL,NULL);
    CTX(PSSetShaderResources,2,1,&sunView);
    updateProbe(root.x,root.y,root.z,now);
    bindProbe(now);
    ID3D11RenderTargetView *targets[2]={filmTarget,materialTarget};
    const float zero[4]={0};
    CTX(OMSetRenderTargets,2,targets,g_dsv);
    CTX(ClearRenderTargetView,filmTarget,pbrView?zero:skyColor);
    CTX(ClearRenderTargetView,materialTarget,zero);
    CTX(RSSetViewports,1,screen);
    CTX(VSSetShader,landVS,NULL,0);
    CTX(PSSetShader,landPS,NULL,0);
    CTX(PSSetShaderResources,10,1,&probeFiltered);
    CTX(PSSetShaderResources,13,1,&pavingView);
    CTX(Draw,landCount,0);
    drawPlants(plantCount,leafVS);
    if (hero) drawArmor(g_charVS,g_charPS);
    // Resolve light, depth and fog before UI. Unbind the SRV before the next frame.
    CTX(OMSetRenderTargets,1,&g_rtv,NULL);
    CTX(IASetInputLayout,NULL);
    CTX(VSSetShader,panelVS,NULL,0);
    CTX(PSSetShader,resolvePS,NULL,0);
    CTX(PSSetSamplers,3,1,&panelSampler);
    CTX(PSSetShaderResources,4,1,&filmView);
    CTX(PSSetShaderResources,9,1,&materialView);
    CTX(Draw,3,0);
    CTX(PSSetShaderResources,4,1,&none);
    CTX(PSSetShaderResources,9,1,&none);
}

static void drawPanel(void) {
    if (!panelView) return;
    BOOL atlas=panelW>500;
    float scale=atlas?fminf((float)g_width/panelW,(float)g_height/panelH):
        fminf(1.6f,fmaxf(.8f,g_height/1080.f));
    float w=panelW*scale,h=panelH*scale;
    panelRect=(D3D11_VIEWPORT){atlas?(g_width-w)/2:18,atlas?(g_height-h)/2:18,w,h,0,1};
    if (atlas) {
        const float bg[4]={.06f,.12f,.11f,1};
        CTX(ClearRenderTargetView,g_rtv,bg);
    }
    CTX(OMSetRenderTargets,1,&g_rtv,NULL);
    CTX(RSSetViewports,1,&panelRect);
    CTX(VSSetShader,panelVS,NULL,0);
    CTX(PSSetShader,panelPS,NULL,0);
    CTX(IASetInputLayout,NULL);
    CTX(PSSetSamplers,3,1,&panelSampler);
    CTX(PSSetShaderResources,3,1,&panelView);
    CTX(Draw,3,0);
    if (atlas || mingCamera!=MAP_CAMERA || !titleView) return;
    float age=capturing?1.f:(float)(GetTickCount64()-titleTime)*.001f;
    if (age>=4.f) return;
    float fade=fminf(1.f,fminf(age/.32f,(4.f-age)/1.15f));
    float params[4]={fade*fade*(3-2*fade),0,0,0};
    scale=fminf(scale,g_width*.72f/titleW);
    float tw=titleW*scale,th=titleH*scale;
    D3D11_VIEWPORT area={(g_width-tw)*.5f,g_height*.215f-th*.5f-5*age*scale,tw,th,0,1};
    CTX(RSSetViewports,1,&area);
    CTX(UpdateSubresource,(ID3D11Resource*)titleParams,0,NULL,params,0,0);
    CTX(PSSetConstantBuffers,1,1,&titleParams);
    CTX(PSSetShader,titlePS,NULL,0);
    CTX(PSSetShaderResources,3,1,&titleView);
    CTX(OMSetBlendState,titleBlend,NULL,0xffffffff);
    CTX(Draw,3,0);
    CTX(OMSetBlendState,NULL,NULL,0xffffffff);
}
#undef CTX
#undef DROP
