// GD14 stores one concatenated vertex/index buffer and local u16 indices per piece.
typedef struct { UINT first,count,base; } ArmorPart;
static ArmorPart armorParts[14];
static const UINT armorOffset[7]={0,3,6,8,10,12,14};
static unsigned armorChoice[6];
#include "cloth.h"

static void equipArmor(const char *code) {
    if (!code || strlen(code)!=6) return;
    for (int i=0;i<6;++i)
        if ((UINT)(code[i]-'0')>=armorOffset[i+1]-armorOffset[i]) return;
    for (int i=0;i<6;++i) armorChoice[i]=code[i]-'0';
}

static int loadArmor(UINT *verts,UINT *indices) {
    FILE *f=fopen("ming/armor.bin","rb");
    if (!f) return 0;
    char tag[4];
    CharVertex *vb=NULL;
    unsigned short *ib=NULL;
    UINT *absolute=NULL; // Same vertex address as the structured displacement buffer.
    int ok=0;
    if (fread(tag,1,4,f)!=4 || memcmp(tag,"GD14",4) ||
        fread(verts,4,1,f)!=1 || !*verts || *verts>14*65536 ||
        fread(indices,4,1,f)!=1 || !*indices || *indices>6000000 ||
        fread(armorParts,sizeof(ArmorPart),14,f)!=14) goto done;
    vb=malloc(*verts*sizeof *vb);
    ib=malloc(*indices*sizeof *ib);
    absolute=malloc(*indices*sizeof *absolute);
    if (!absolute || !vb || !ib || fread(vb,sizeof *vb,*verts,f)!=*verts ||
        fread(ib,sizeof *ib,*indices,f)!=*indices) goto done;
    for (UINT i=0;i<14;i++) {
        ArmorPart a=armorParts[i];
        UINT end=i==13?*verts:armorParts[i+1].base;
        if (a.first>=*indices || !a.count || a.count%3 || a.count>*indices-a.first ||
            a.base>=end || end>*verts) goto done;
        if(a.first!=(i?armorParts[i-1].first+armorParts[i-1].count:0) ||
           (i==13 && a.first+a.count!=*indices))goto done;
        for (UINT j=0;j<a.count;j++) {
            if (ib[a.first+j]>=end-a.base) goto done;
            absolute[a.first+j]=a.base+ib[a.first+j];
        }
    }
    for (UINT i=0;i<*verts;i++)
        for (int k=0;k<4;k++) if (vb[i].bi[k]>=56) goto done;
    D3D11_BUFFER_DESC d={0};
    d.Usage=D3D11_USAGE_IMMUTABLE;
    d.ByteWidth=*verts*sizeof *vb; d.BindFlags=D3D11_BIND_VERTEX_BUFFER;
    D3D11_SUBRESOURCE_DATA data={vb,0,0};
    if (FAILED(g_device->lpVtbl->CreateBuffer(g_device,&d,&data,&g_charVB))) goto done;
    d.ByteWidth=*indices*sizeof *absolute; d.BindFlags=D3D11_BIND_INDEX_BUFFER;
    data.pSysMem=absolute;
    if (FAILED(g_device->lpVtbl->CreateBuffer(g_device,&d,&data,&g_charIB))) goto done;
    if(!loadFabric(vb,*verts))goto done;
    vb=NULL; // retained by the fabric solver
    equipArmor(getenv("MING_ARMOR"));
    ok=1;
done:
    fclose(f); free(vb); free(ib); free(absolute);
    return ok;
}

static void drawArmor(ID3D11VertexShader *vs,ID3D11PixelShader *ps) {
    UINT stride=CHAR_STRIDE,zero=0;
    g_context->lpVtbl->IASetInputLayout(g_context,g_charLayout);
    g_context->lpVtbl->IASetVertexBuffers(g_context,0,1,&g_charVB,&stride,&zero);
    g_context->lpVtbl->IASetIndexBuffer(g_context,g_charIB,DXGI_FORMAT_R32_UINT,0);
    g_context->lpVtbl->VSSetShader(g_context,vs,NULL,0);
    g_context->lpVtbl->VSSetShaderResources(g_context,1,1,&g_boneSRV);
    g_context->lpVtbl->PSSetShader(g_context,ps,NULL,0);
    for (int i=0;i<6;i++) {
        ArmorPart a=armorParts[armorOffset[i]+armorChoice[i]];
        g_context->lpVtbl->DrawIndexed(g_context,a.count,a.first,0);
    }
}
