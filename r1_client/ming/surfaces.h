// WIC decodes the original CC0 JPEGs. Normal RGB and perceptual roughness
// share a linear array. A second array keeps the photographed colour values.
#include <wincodec.h>
static ID3D11ShaderResourceView *surfaceView[2];
static ID3D11ShaderResourceView *pavingView;
static ID3D11SamplerState *surfaceSampler;
static const wchar_t *surfaceName[]={
    L"rough_wood",
    L"worn_cracked_plaster",
    L"grey_roof_tiles",
    L"rock_wall_02",
    L"chinese_cedar_bark",
    L"forest_floor",
    L"rough_linen",
    L"brown_leather",
    L"rusty_metal_02",
    L"slate_floor",
    L"mossy_brick",
    L"leafy_grass",
    L"quatrefoil_jacquard_fabric"
};
enum { MAP_SIZE=1024, LAYERS=sizeof(surfaceName)/sizeof(*surfaceName), LEVELS=11 };

// Linear depth, exposed bedding, horizon visibility and mineral tint. Slabs
// live in separate slices so even the smallest mips cannot bleed together.
static int initPaving(void) {
    enum { W=256, H=128, COUNT=64, MIPS=9 };
    FILE *file=fopen("ming/paving.bin","rb");
    if(!file)return 0;
    UINT header[4];
    BYTE *data=malloc(4*W*H*COUNT);
    int valid=data && fread(header,sizeof header,1,file)==1 && header[0]==0x31564150u
           && header[1]==W && header[2]==H && header[3]==COUNT
           && fread(data,4*W*H,COUNT,file)==COUNT && fgetc(file)==EOF;
    fclose(file);
    if(!valid){free(data);return 0;}
    D3D11_TEXTURE2D_DESC t={0};
    t.Width=W; t.Height=H; t.ArraySize=COUNT; t.MipLevels=MIPS;
    t.Format=DXGI_FORMAT_R8G8B8A8_UNORM; t.SampleDesc.Count=1;
    t.BindFlags=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_RENDER_TARGET;
    t.MiscFlags=D3D11_RESOURCE_MISC_GENERATE_MIPS;
    ID3D11Texture2D *tex=NULL;
    int ok=SUCCEEDED(g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&tex)) &&
           SUCCEEDED(g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)tex,NULL,&pavingView));
    if(ok){
        for(UINT i=0;i<COUNT;i++)
            g_context->lpVtbl->UpdateSubresource(g_context,(ID3D11Resource*)tex,
                i*MIPS,NULL,data+4*W*H*i,4*W,0);
        g_context->lpVtbl->GenerateMips(g_context,pavingView);
        printf("Paving relief %u x %u x %u, %u mips\n",W,H,COUNT,MIPS);
    }
    DROP(tex);
    free(data);
    return ok;
}

static int readSurface(IWICImagingFactory *factory,UINT layer,const wchar_t *channel,BYTE* dst) {
    IWICBitmapDecoder *decoder=NULL;
    IWICBitmapFrameDecode *frame=NULL;
    IWICBitmapScaler *scaler=NULL;
    IWICFormatConverter *converter=NULL;
    wchar_t file[196];
    swprintf(file,196,L"ming/source/polyhaven/%ls_%ls_1k.jpg",surfaceName[layer],channel);
    HRESULT hr=factory->lpVtbl->CreateDecoderFromFilename(factory,file,NULL,GENERIC_READ,
                                                        WICDecodeMetadataCacheOnDemand,&decoder);
    if (SUCCEEDED(hr)) hr=decoder->lpVtbl->GetFrame(decoder,0,&frame);
    if (SUCCEEDED(hr)) hr=factory->lpVtbl->CreateBitmapScaler(factory,&scaler);
    if (SUCCEEDED(hr)) hr=scaler->lpVtbl->Initialize(scaler,(IWICBitmapSource*)frame,MAP_SIZE,MAP_SIZE,
                                                       WICBitmapInterpolationModeLinear);
    if (SUCCEEDED(hr)) hr=factory->lpVtbl->CreateFormatConverter(factory,&converter);
    if (SUCCEEDED(hr)) hr=converter->lpVtbl->Initialize(converter,(IWICBitmapSource*)scaler,
        &GUID_WICPixelFormat32bppRGBA,WICBitmapDitherTypeNone,NULL,0,WICBitmapPaletteTypeCustom);
    if (SUCCEEDED(hr)) hr=converter->lpVtbl->CopyPixels(converter,NULL,MAP_SIZE*4,MAP_SIZE*MAP_SIZE*4,dst);
    DROP(converter); DROP(scaler); DROP(frame); DROP(decoder);
    if (FAILED(hr)) printf("WIC %ls failed 0x%08lx\n",file,(unsigned long)hr);
    return SUCCEEDED(hr);
}

static int initSurfaces(void) {
    IWICImagingFactory *factory=NULL;
    HRESULT apartment=CoInitializeEx(NULL,COINIT_MULTITHREADED);
    ID3D11Texture2D *tex[2]={0};
    int ok=0;
    BYTE *pixels=malloc(MAP_SIZE*MAP_SIZE*4),*rough=malloc(MAP_SIZE*MAP_SIZE*4);
    if (!pixels || !rough || FAILED(CoCreateInstance(&CLSID_WICImagingFactory,NULL,CLSCTX_INPROC_SERVER,
                                        &IID_IWICImagingFactory,(void**)&factory))) goto done;
    D3D11_TEXTURE2D_DESC t={0};
    t.Width=t.Height=MAP_SIZE; t.ArraySize=LAYERS; t.MipLevels=LEVELS;
    t.SampleDesc.Count=1;
    t.BindFlags=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_RENDER_TARGET;
    t.MiscFlags=D3D11_RESOURCE_MISC_GENERATE_MIPS;
    // sRGB conversion applies to RGB only. The normal + roughness array is
    // linear, including when D3D generates its mip chain.
    float decode[256];
    for (int j=0;j<256;j++) decode[j]=linearChannel(j/255.f);
    for (UINT i=0;i<2;i++) {
        t.Format=i ? DXGI_FORMAT_R8G8B8A8_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM_SRGB;
        if (FAILED(g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&tex[i])) ||
            FAILED(g_device->lpVtbl->CreateShaderResourceView(g_device,(ID3D11Resource*)tex[i],NULL,&surfaceView[i]))) goto done;
    }
    for (UINT i=0;i<LAYERS;i++) {
        if (!readSurface(factory,i,L"diff",pixels)) goto done;
        // Store the layer's mean luminance for dyeing without blowing out dark fabrics.
        double sum=0;
        for (UINT k=0;k<MAP_SIZE*MAP_SIZE*4;k+=4)
            sum+=.2126*decode[pixels[k]]+.7152*decode[pixels[k+1]]+.0722*decode[pixels[k+2]];
        // Square root packing preserves dark slate in the 8-bit alpha channel.
        BYTE mean=(BYTE)round(255*sqrt(sum/(MAP_SIZE*MAP_SIZE)));
        for (UINT k=3;k<MAP_SIZE*MAP_SIZE*4;k+=4) pixels[k]=mean;
        g_context->lpVtbl->UpdateSubresource(g_context,(ID3D11Resource*)tex[0],i*LEVELS,NULL,pixels,4*MAP_SIZE,0);
        if (!readSurface(factory,i,L"nor_gl",pixels) || !readSurface(factory,i,L"rough",rough)) goto done;
        for (UINT k=0;k<MAP_SIZE*MAP_SIZE*4;k+=4) pixels[k+3]=rough[k];
        g_context->lpVtbl->UpdateSubresource(g_context,(ID3D11Resource*)tex[1],i*LEVELS,NULL,pixels,4*MAP_SIZE,0);
    }
    for (int i=0;i<2;i++) g_context->lpVtbl->GenerateMips(g_context,surfaceView[i]);
    D3D11_SAMPLER_DESC s={0};
    s.Filter=D3D11_FILTER_ANISOTROPIC; s.MaxAnisotropy=8;
    s.AddressU=s.AddressV=s.AddressW=D3D11_TEXTURE_ADDRESS_WRAP; s.MaxLOD=LEVELS-1;
    ok=SUCCEEDED(g_device->lpVtbl->CreateSamplerState(g_device,&s,&surfaceSampler));
    if (ok) printf("Loaded %d WIC material layers with mipmaps\n",LAYERS);
done:
    DROP(tex[0]);DROP(tex[1]);DROP(factory);
    if (SUCCEEDED(apartment)) CoUninitialize();
    free(pixels);free(rough);
    return ok;
}
