// Offline regression, built with the same CPU solver as the D3D client.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef unsigned int UINT;
typedef struct {float x,y,z,nx,ny,nz,u,v; unsigned char bi[4];float bw[4];} CharVertex;
typedef struct {float x,y,z,yaw;int clip,frame,moving;} CharState;
static struct {CharState state;float bones[56][16];} g_snapshot;
static struct {UINT first,count,base;} armorParts[14];
static UINT armorChoice[6];
#define FABRIC_PROBE
#include "cloth.h"
// Two small patches with perpendicular warps. Each edge has crossed the
// other by .003 local units. Pin the first row and require restoration of
// the original side at the crossing, including through the row broad phase.
static int crossing(void){
    Particle patches[2][4]={0};
    WarpEdge edges[4];
    WarpRow rows[2];
    warp=edges; bands=rows; panelCount=2;
    for(int j=0;j<2;j++){
        fabric[j]=(ClothPanel){.part=3,.w=2,.h=2,.kind=1+j,.node=patches[j]};
        for(int k=0;k<4;k++){
            float along=(k/2-.5f)*.4f,offset=(k%2)*.085f;
            Particle *p=patches[j]+k;
            p->mobility=k>=2;
            p->pos=j?(Thread3){offset,along,.003f}:(Thread3){along,offset,-.003f};
            p->target=p->goal=p->prev=p->pos;
            p->prev.z=-p->pos.z;
        }
    }
    for(int i=0;i<5;i++)selfContact(3);
    int ok=contacts>0;
    for(int j=0;j<2;j++){
        for(int k=0;k<2;k++){
            Particle *p=patches[j]+k;
            if(mag3(minus3(p->pos,p->goal))!=0)ok=0;
        }
    }
    // At the central crossing both edges have equal interpolation weights.
    float gap=.5f*(patches[0][0].pos.z+patches[0][2].pos.z-
                    patches[1][0].pos.z-patches[1][2].pos.z);
    memset(fabric,0,sizeof fabric);
    contacts=0; panelCount=0; warp=NULL; bands=NULL;
    return ok && gap>clearance*.9f;
}

int main(int argc,char **argv){
    if(!crossing()){fprintf(stderr,"Cross-panel regression failed\\n");return 9;}
    if(argc!=5)return 1;
    armorChoice[1]=atoi(argv[1]);
    bypassContact=atoi(argv[2]);
    FILE *source=fopen("ming/armor.bin","rb");
    UINT header[3];
    if(!source || fread(header,4,3,source)!=3 || memcmp(header,"GD14",4) ||
       fread(armorParts,sizeof *armorParts,14,source)!=14)return 2;
    CharVertex *vertices=calloc(header[1],sizeof *vertices);
    if(!vertices || fread(vertices,sizeof *vertices,header[1],source)!=header[1])return 3;
    fclose(source);
    if(!loadFabric(vertices,header[1]))return 4;
    FILE *poses=fopen(argv[3],"rb"),*result=fopen(argv[4],"wb");
    if(!poses || !result)return 5;
    clock_t start=clock();
    int frames=0;
    while(fread(&g_snapshot,sizeof g_snapshot,1,poses)){
        CharState s=g_snapshot.state;
        updateFabric(frames/30.,(Thread3){s.x,s.y,s.z},0);
        for(UINT i=0;i<panelCount;i++)if(fabric[i].part==3+armorChoice[1]){
            ClothPanel *p=fabric+i;
            for(UINT j=0;j<p->w*p->h;j++){
                Particle *q=p->node+j;
                float d=mag3(minus3(q->pos,q->goal));
                if(!isfinite(d) || (j<p->w && d!=0) || d>1.4f)return 6;
                if(fwrite(bypassContact==2?&q->goal:&q->pos,sizeof(Thread3),1,result)!=1)return 7;
            }
        }
        frames++;
    }
    printf("garment %u, contacts %llu, %.3f ms/frame at 30 Hz\n",
        armorChoice[1],contacts,(clock()-start)*1000.0/CLOCKS_PER_SEC/frames);
    fclose(poses);fclose(result);
    releaseFabric();
    return frames>0 && (bypassContact || contacts)?0:8;
}
