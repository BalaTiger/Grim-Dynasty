// A local HDR radiance probe for off-screen reflections. Use an additional
// index list over Land, keeping broad, nearby occluders and emissive faces.
// Position is fixed through all six faces, even when the subject moves.
enum { PROBE_SIDE=64, PROBE_LEVELS=7 };
static ID3D11VertexShader* probeVS;
static ID3D11PixelShader *probePS,*convolvePS;
static ID3D11Buffer *probeCB,*probeIndices;
static UINT probeCount;
static ID3D11DepthStencilView *probeDepth;
static ID3D11ShaderResourceView *probeRaw,*probeFiltered,*probeHistory;
static ID3D11Texture2D *probeTexture,*historyTexture;
static float probeUpdated=-1.f;
static ID3D11RenderTargetView *probeFace[6],*filteredFace[PROBE_LEVELS][6];
static int probeReady,probeNext=6;
static float probePos[4];

static void dropProbe(void) {
    DROP(probeVS); DROP(probePS); DROP(convolvePS);
    DROP(probeCB); DROP(probeIndices); DROP(probeDepth);
    DROP(probeRaw); DROP(probeFiltered); DROP(probeHistory);
    DROP(probeTexture); DROP(historyTexture);
    for(int f=0;f<6;f++) {
        DROP(probeFace[f]);
        for(int m=0;m<PROBE_LEVELS;m++)DROP(filteredFace[m][f]);
    }
}
static int makeCube(int raw) {
    ID3D11Texture2D* tex=NULL;
    D3D11_TEXTURE2D_DESC t={0};
    t.Width=t.Height=PROBE_SIDE; t.ArraySize=6; t.MipLevels=PROBE_LEVELS;
    t.SampleDesc.Count=1; t.Format=DXGI_FORMAT_R16G16B16A16_FLOAT;
    t.BindFlags=D3D11_BIND_RENDER_TARGET|D3D11_BIND_SHADER_RESOURCE;
    t.MiscFlags=D3D11_RESOURCE_MISC_TEXTURECUBE|(raw?D3D11_RESOURCE_MISC_GENERATE_MIPS:0);
    HRESULT hr=g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&tex);
    D3D11_SHADER_RESOURCE_VIEW_DESC view={0};
    view.Format=t.Format; view.ViewDimension=D3D11_SRV_DIMENSION_TEXTURECUBE;
    view.TextureCube.MipLevels=PROBE_LEVELS;
    if(SUCCEEDED(hr))hr=g_device->lpVtbl->CreateShaderResourceView(g_device,
        (ID3D11Resource*)tex,&view,raw?&probeRaw:&probeFiltered);
    D3D11_RENDER_TARGET_VIEW_DESC rt={0};
    rt.Format=t.Format; rt.ViewDimension=D3D11_RTV_DIMENSION_TEXTURE2DARRAY;
    rt.Texture2DArray.ArraySize=1;
    for(int m=0;m<(raw?1:PROBE_LEVELS);m++)for(int f=0;f<6;f++){
        rt.Texture2DArray.MipSlice=m;
        rt.Texture2DArray.FirstArraySlice=f;
        if(SUCCEEDED(hr))hr=g_device->lpVtbl->CreateRenderTargetView(g_device,
            (ID3D11Resource*)tex,&rt,raw?&probeFace[f]:&filteredFace[m][f]);
    }
    if(!raw && SUCCEEDED(hr)){
        probeTexture=tex;
        tex=NULL;
        t.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        hr=g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&historyTexture);
        if(SUCCEEDED(hr))hr=g_device->lpVtbl->CreateShaderResourceView(g_device,
            (ID3D11Resource*)historyTexture,&view,&probeHistory);
    }
    DROP(tex);
    return SUCCEEDED(hr);
}
static int initProbe(void) {
    if(!makeCube(1) || !makeCube(0))return 0;
    D3D11_BUFFER_DESC b={0};
    b.ByteWidth=16;b.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
    if(FAILED(g_device->lpVtbl->CreateBuffer(g_device,&b,NULL,&probeCB)))return 0;
    ID3D11Texture2D *tex=NULL;
    D3D11_TEXTURE2D_DESC t={0};
    t.Width=t.Height=PROBE_SIDE; t.MipLevels=t.ArraySize=t.SampleDesc.Count=1;
    t.Format=DXGI_FORMAT_D32_FLOAT; t.BindFlags=D3D11_BIND_DEPTH_STENCIL;
    HRESULT hr=g_device->lpVtbl->CreateTexture2D(g_device,&t,NULL,&tex);
    if(SUCCEEDED(hr))hr=g_device->lpVtbl->CreateDepthStencilView(g_device,(ID3D11Resource*)tex,NULL,&probeDepth);
    DROP(tex);
    return SUCCEEDED(hr);
}
static ID3D11Buffer* makeProbeIndices(const unsigned char* data,UINT count,UINT *num) {
    *num=0;
    UINT *indices=malloc(count*sizeof(UINT));
    if(!indices)return NULL;
    UINT used=0;
    for(UINT i=0;i+2<count;i+=3){
        const unsigned char* tri=data+16*i;
        unsigned mat=tri[15];
        if(mat!=30 && mat!=38){
            float p[3],q[3],r[3];
            memcpy(p,tri,12);memcpy(q,tri+16,12);memcpy(r,tri+32,12);
            for(int j=0;j<3;j++){q[j]-=p[j];r[j]-=p[j];}
            float x=q[1]*r[2]-r[1]*q[2],y=q[2]*r[0]-r[2]*q[0],z=q[0]*r[1]-r[0]*q[1];
            if(x*x+y*y+z*z<.0016f)continue;
        }
        for(UINT j=0;j<3;j++)indices[used++]=i+j;
    }
    ID3D11Buffer *buffer=NULL;
    D3D11_BUFFER_DESC b={0};
    b.ByteWidth=used*sizeof(UINT);b.BindFlags=D3D11_BIND_INDEX_BUFFER;
    b.Usage=D3D11_USAGE_IMMUTABLE;
    D3D11_SUBRESOURCE_DATA init={indices,0,0};
    if(used && SUCCEEDED(g_device->lpVtbl->CreateBuffer(g_device,&b,&init,&buffer)))*num=used;
    free(indices);
    return buffer;
}
// Input layout, land buffer, sunlight depth and terrain constants are bound
// by the caller. The regular passes set their own targets and viewport next.
static void updateProbe(float x,float y,float z,float now) {
    if(probeNext==6) {
        float a=x-probePos[0],b=y+1.8f-probePos[1],c=z-probePos[2];
        if(probeReady && a*a+b*b+c*c<9.f)return;
        probePos[0]=x;probePos[1]=y+1.8f;probePos[2]=z;
        probeNext=0;
    }
    ID3D11ShaderResourceView *none=NULL;
    const float zero[4]={0};
    D3D11_VIEWPORT rect={0,0,PROBE_SIDE,PROBE_SIDE,0,1};
    g_context->lpVtbl->VSSetConstantBuffers(g_context,3,1,&probeCB);
    g_context->lpVtbl->PSSetConstantBuffers(g_context,3,1,&probeCB);
    g_context->lpVtbl->RSSetViewports(g_context,1,&rect);
    g_context->lpVtbl->VSSetShader(g_context,probeVS,NULL,0);
    g_context->lpVtbl->PSSetShader(g_context,probePS,NULL,0);
    g_context->lpVtbl->IASetIndexBuffer(g_context,probeIndices,DXGI_FORMAT_R32_UINT,0);
    // First use populates all directions. Later refreshes amortize one
    // direction per frame and keep the last completed cube until ready.
    int end=probeReady?probeNext+1:6;
    for(;probeNext<end;probeNext++) {
        probePos[3]=(float)probeNext;
        g_context->lpVtbl->UpdateSubresource(g_context,(ID3D11Resource*)probeCB,0,NULL,probePos,0,0);
        g_context->lpVtbl->OMSetRenderTargets(g_context,1,&probeFace[probeNext],probeDepth);
        g_context->lpVtbl->ClearRenderTargetView(g_context,probeFace[probeNext],zero);
        g_context->lpVtbl->ClearDepthStencilView(g_context,probeDepth,D3D11_CLEAR_DEPTH,1,0);
        if(probeIndices)g_context->lpVtbl->DrawIndexed(g_context,probeCount,0,0);
        else g_context->lpVtbl->Draw(g_context,landCount,0);
    }
    if(probeNext<6)return;
    g_context->lpVtbl->OMSetRenderTargets(g_context,0,NULL,NULL);
    g_context->lpVtbl->GenerateMips(g_context,probeRaw);
    g_context->lpVtbl->PSSetShaderResources(g_context,10,1,&none);
    g_context->lpVtbl->PSSetShaderResources(g_context,12,1,&none);
    if(probeReady) {
        g_context->lpVtbl->CopyResource(g_context,(ID3D11Resource*)historyTexture,(ID3D11Resource*)probeTexture);
        probeUpdated=now;
    }
    g_context->lpVtbl->PSSetShaderResources(g_context,11,1,&probeRaw);
    g_context->lpVtbl->IASetInputLayout(g_context,NULL);
    g_context->lpVtbl->VSSetShader(g_context,panelVS,NULL,0);
    g_context->lpVtbl->PSSetShader(g_context,convolvePS,NULL,0);
    for(int m=0;m<PROBE_LEVELS;m++){
        rect.Width=rect.Height=(float)(PROBE_SIDE>>m);
        g_context->lpVtbl->RSSetViewports(g_context,1,&rect);
        for(int f=0;f<6;f++){
            probePos[3]=(float)(m*8+f);
            g_context->lpVtbl->UpdateSubresource(g_context,(ID3D11Resource*)probeCB,0,NULL,probePos,0,0);
            g_context->lpVtbl->OMSetRenderTargets(g_context,1,&filteredFace[m][f],NULL);
            g_context->lpVtbl->Draw(g_context,3,0);
        }
    }
    g_context->lpVtbl->PSSetShaderResources(g_context,11,1,&none);
    g_context->lpVtbl->IASetInputLayout(g_context,landLayout);
    if(!probeReady && capturing)printf("Local HDR probe %u/%u indices, 6 faces, %u filtered levels\n",probeCount,landCount,PROBE_LEVELS);
    probeReady=1;
}
static void bindProbe(float now) {
    float age=now-probeUpdated;
    float weights[4]={0,0,0,age>=0 && age<.22f?age/.22f:1.f};
    g_context->lpVtbl->UpdateSubresource(g_context,(ID3D11Resource*)probeCB,0,NULL,weights,0,0);
    g_context->lpVtbl->PSSetConstantBuffers(g_context,3,1,&probeCB);
    ID3D11ShaderResourceView *history=weights[3]<1.f?probeHistory:probeFiltered;
    g_context->lpVtbl->PSSetShaderResources(g_context,12,1,&history);
}
