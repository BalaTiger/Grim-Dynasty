// Windowless test of the production D3D11 terrain receiver. Run only via
// ming.check_stream --uploads, which supplies an isolated session directory.
#define main game_main
#include "../d3d_terrain.c"
#undef main

static LARGE_INTEGER frequency;
static double nowMs(void) {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return 1000.0*t.QuadPart/frequency.QuadPart;
}

// check_stream.py supplies a fresh isolated cwd. Never modify live shaders.
static int shaderCacheTest(void) {
    if(!CreateDirectoryA("ming",NULL))return 0;
    FILE *source=fopen("ming/test.hlsl","wb");
    if(!source)return 0;
    fputs("#include \"value.hlsli\"\nfloat4 Test():SV_Target {return VALUE;}\n",source);
    fclose(source);
    for(int i=0;i<4;i++) {
        if(i==0 || i==2) {
            FILE *include=fopen("ming/value.hlsli","wb");
            if(!include)return 0;
            fprintf(include,"#define VALUE %d.0\n",i);
            fclose(include);
        }
        if(i==3) {
            FILE *bad=fopen("ming/cache/test.hlsl.Test.ps_5_0.cso","r+b");
            if(!bad)return 0;
            fseek(bad,sizeof(ShaderRecord),SEEK_SET);
            fputc(0,bad);
            fclose(bad);
        }
        ID3DBlob *shader=NULL;
        if(!compileShader("ming/test.hlsl","Test","ps_5_0",&shader))return 0;
        shader->lpVtbl->Release(shader);
        if(cachedShaders!=(i>0) || compiledShaders!=i+1-cachedShaders)return 0;
    }
    return 1;
}

static int measure(void) {
    if(!shaderCacheTest())return 15;
    // All roots must be repeatable across overlapping plates, and pavement
    // and roads must suppress ground cover even when a corner is grassy.
    PlantList a={0},b={0};
    LandPoint p={0,1,0,255,128,128,12},q=p,r=p;
    q.z=2; r.x=2;
    plantTriangle(&a,p,q,r);
    plantTriangle(&b,p,q,r);
    if(!a.count || a.count!=b.count || memcmp(a.data,b.data,a.count*sizeof(Sprout)))return 13;
    p.mat=26;
    plantTriangle(&a,p,q,r);
    p.mat=9; p.r=q.r=r.r=100;
    plantTriangle(&a,p,q,r);
    if(a.count!=b.count)return 14;
    free(a.data);free(b.data);
    for (int i=0;i<21;i++) {
        char path[32];
        sprintf(path,"patch%d.bin",i%4);
        UINT expected[2];
        FILE* f=fopen(path,"rb");
        if (!f) return 3;
        size_t n=fread(expected,sizeof(UINT),2,f);
        fclose(f);
        if (n!=2) return 4;
        if (!i) {
            if (!CopyFileA(path,"scene.bin",TRUE)) return 5;
            receiveMing(SCENE_FILE);
            if (!landBuffer) return 6;
            puts("bytes,blocking_ms,dispatch_ms,adopt_ms,front_ms");
            continue;
        }
        double sample[2]={0},adopt=0;
        // Alternate the order to distribute the effects of file and device caches.
        for (int j=0;j<2;j++) {
            int async=(i+j)%2;
            if (!CopyFileA(path,"scene.bin",TRUE)) return 7;
            // Force the synchronous path used on first launch for comparison.
            capturing=!async;
            double t=nowMs();
            receiveMing(SCENE_FILE);
            sample[async]=nowMs()-t;
            if (async) {
                if (!sceneLoader) return 8;
                // Only the probe waits. The game draws the previous buffer here.
                while (InterlockedCompareExchange(&loadState,SCENE_BUSY,SCENE_BUSY)==SCENE_BUSY) {
                    if (nowMs()-t>5000) return 9;
                    Sleep(1);
                }
                if (loadState!=SCENE_READY || !prepared.buffer) return 10;
                t=nowMs();
                receiveMing(SCENE_FILE);
                adopt=nowMs()-t;
            }
            if (landCount!=expected[0] || pickCount!=expected[1] || !pickFaces ||
                !plants.count || plants.data==prepared.plants.data) return 11;
            Sleep(16);
        }
        printf("%u,%.3f,%.3f,%.3f,%.3f\n",landCount*16,sample[0],sample[1],adopt,sample[1]+adopt);
    }
    // Leave an upload in flight to test the normal renderer shutdown path.
    capturing=FALSE;
    if (!CopyFileA("patch0.bin","scene.bin",TRUE)) return 12;
    receiveMing(SCENE_FILE);
    return 0;
}

int main(void) {
    if (!GetCurrentDirectoryW(DRIVER_PYTHON_PATH_CAP,driver.dir)) return 1;
    QueryPerformanceFrequency(&frequency);
    D3D_FEATURE_LEVEL feature;
    if (FAILED(D3D11CreateDevice(NULL,D3D_DRIVER_TYPE_HARDWARE,NULL,0,NULL,0,
            D3D11_SDK_VERSION,&g_device,&feature,&g_context))) return 2;
    int result=measure();
    releaseMing();
    g_context->lpVtbl->Release(g_context);
    g_device->lpVtbl->Release(g_device);
    return result;
}
