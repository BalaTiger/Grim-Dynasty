// Integrate GGX for the environment split sum. The two coefficients multiply
// F0 and F90 respectively. Render-time direct light uses the same Smith term.
#include <math.h>

static ID3D11ShaderResourceView *brdfView;
static float linearChannel(float v) {
    return v<=.04045f ? v/12.92f : powf((v+.055f)/1.055f,2.4f);
}
static int initBRDF(void) {
    enum { SIDE=96, SAMPLES=256 };
    unsigned short *data=malloc(SIDE*SIDE*2*sizeof(*data));
    if (!data) return 0;
    float hx[SAMPLES],hz[SAMPLES];
    for (int y=0;y<SIDE;y++) {
        float rough=(y+.5f)/SIDE, a2=rough*rough*rough*rough;
        for (unsigned i=0;i<SAMPLES;i++) {
            unsigned rev=0;
            for (unsigned bit=1;bit<SAMPLES;bit<<=1) rev=(rev<<1)|!!(i&bit);
            float u=(rev+.5f)/SAMPLES;
            float cos2=(1-u)/(1-u+a2*u);
            hx[i]=sqrtf(fmaxf(0,1-cos2))*cosf(6.283185307f*i/SAMPLES);
            hz[i]=sqrtf(cos2);
        }
        for (int x=0;x<SIDE;x++) {
            float nv=(x+.5f)/SIDE, vx=sqrtf(1-nv*nv);
            float gv=sqrtf(a2+(1-a2)*nv*nv);
            float scale=0,bias=0;
            for (int i=0;i<SAMPLES;i++) {
                float vh=vx*hx[i]+nv*hz[i], nl=2*vh*hz[i]-nv;
                if (nl<=0) continue;
                float gl=sqrtf(a2+(1-a2)*nl*nl);
                float weight=2*nl*vh/(hz[i]*(nl*gv+nv*gl));
                float t=1-vh, f=t*t*t*t*t;
                scale+=(1-f)*weight;
                bias+=f*weight;
            }
            unsigned j=2*(y*SIDE+x);
            data[j]=(unsigned short)roundf(65535*fminf(1,scale/SAMPLES));
            data[j+1]=(unsigned short)roundf(65535*fminf(1,bias/SAMPLES));
        }
    }
    D3D11_TEXTURE2D_DESC d={0};
    d.Width=d.Height=SIDE; d.MipLevels=d.SampleDesc.Count=d.ArraySize=1;
    d.Format=DXGI_FORMAT_R16G16_UNORM;
    d.Usage=D3D11_USAGE_IMMUTABLE; d.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    D3D11_SUBRESOURCE_DATA initial={data,SIDE*4,0};
    ID3D11Texture2D* tex=NULL;
    HRESULT hr=g_device->lpVtbl->CreateTexture2D(g_device,&d,&initial,&tex);
    free(data);
    if(SUCCEEDED(hr)) hr=g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)tex,NULL,&brdfView);
    DROP(tex);
    return SUCCEEDED(hr);
}
