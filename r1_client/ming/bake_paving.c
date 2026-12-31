// Offline, deterministic linear material array for paving.hlsli. No client-side bake.
// Units in the fracture field are slab widths (the long side is two widths).
#include <math.h>
#include <stdio.h>
#include <stdint.h>

enum { W=256, H=128, COUNT=64 };
static float depth[H][W];
static uint8_t pixels[H][W][4];
static float sat(float x) { return fminf(1,fmaxf(0,x)); }
static float mix(float a,float b,float t) { return a+(b-a)*t; }
static float ramp(float a,float b,float x) {
    float t=sat((x-a)/(b-a));
    return t*t*(3-2*t);
}
static uint8_t pack(float x) { return (uint8_t)(sat(x)*255+.5f); }
static float rnd(int x,int y,uint32_t s) {
    uint32_t h=(uint32_t)x*0x9747b28du+(uint32_t)y*0x96de1b17u+s*0x1b873593u;
    h^=h>>16; h*=0x7feb352du; h^=h>>15; h*=0x846ca68bu; h^=h>>16;
    return (h>>8)*(1.f/16777216);
}
static float noise(float x,float y,uint32_t s) {
    int i=(int)floorf(x),j=(int)floorf(y);
    float u=ramp(0,1,x-i),v=ramp(0,1,y-j);
    return mix(mix(rnd(i,j,s),rnd(i+1,j,s),u),mix(rnd(i,j+1,s),rnd(i+1,j+1,s),u),v);
}

typedef struct { float edge,u,v,tint,lift; } Shard;
static Shard fracture(float x,float y,uint32_t seed) {
    int i=(int)floorf(x),j=(int)floorf(y);
    float a=100,b=100;
    Shard cell={0};
    for(int z=j-1;z<=j+1;z++)for(int k=i-1;k<=i+1;k++){
        float u=x-k-.07f-.86f*rnd(k,z,seed);
        float v=y-z-.07f-.86f*rnd(k,z,seed+1);
        float d=u*u+v*v;
        if(d<a){
            b=a; a=d;
            cell=(Shard){0,u,v,rnd(k,z,seed+2),rnd(k,z,seed+3)};
        }else if(d<b)b=d;
    }
    cell.edge=.5f*(sqrtf(b)-sqrtf(a));
    return cell;
}

static void slab(int slice) {
    uint32_t seed=257*(slice+1);
    // Intact, spalled, broken across several pieces, and shattered to bedding.
    int kind=(slice>=8)+(slice>=24)+(slice>=48);
    float cx=kind==1?0:1.88f*rnd(1,0,seed);
    float cy=kind==1?0:rnd(2,0,seed);
    float radius=kind==1?.18f+.28f*rnd(3,0,seed):kind==2?.39f+.39f*rnd(4,0,seed):.79f+.54f*rnd(5,1,seed);
    float scale=2.2f+2.4f*rnd(6,0,seed);
    float tilt=rnd(8,0,seed)-.5f;
    for(int j=0;j<H;j++)for(int i=0;i<W;i++){
        float x=(i+.5f)/H,y=(j+.5f)/H;
        float fine=noise(x*85,y*85,seed)-.5f;
        float chip=noise(x*31,y*31,seed+2)-.5f;
        float vein=noise(x*9,y*9,seed+3)-.5f;
        float scuff=noise(x*2.9f,y*2.9f,seed+7)-.5f;
        float wear=.054f*vein+.025f*chip+.014f*fine;
        float edge=fminf(fminf(x,2-x),fminf(y,1-y));
        float joint=edge-.009f+wear*(kind?.47f:.25f);
        float mortar=1-ramp(-.006f,.024f,joint);
        float d=.026f+.018f*scuff+.013f*vein+.007f*fine+.014f*tilt*(x-1);
        float tone=.55f+.14f*scuff+.08f*chip+.054f*fine;
        float sand=0;
        if(kind){
            // Warp the stone before splitting it. Each surviving fragment
            // retains a planar tilt and an independently chipped perimeter.
            float u=x+.104f*scuff+wear;
            float v=y+.126f*(noise(x*4,y*4,seed+1)-.5f)-.83f*wear;
            Shard s=fracture(u*scale,v*scale,seed+13);
            float dx=u-cx,dy=v-cy;
            float range=sqrtf(dx*dx+dy*dy)+.13f*vein+.043f*chip;
            float fault=1-ramp(radius-.11f,radius+.21f,range);
            float broken=1-ramp(radius-.26f,radius+.044f,range+.29f*(s.tint-.5f));
            float bevel=1-ramp(.008f,.096f,s.edge+.019f*chip);
            float crack=1-ramp(.008f,.036f,s.edge);
            float tiltD=.19f*s.u*(s.tint-.5f)+.24f*s.v*(s.lift-.5f);
            float drop=.073f+.35f*s.lift+1.44f*tiltD+.045f*chip;
            float gone=ramp(.45f,.53f,s.lift+(kind==3?.14f:0));
            // The cavity is a separate layer. Loose, angular aggregate stands
            // proud of the earth, but does not share the slate's mortar lines.
            Shard g=fracture(u*9.f,v*9.f,seed+23);
            float pebble=ramp(.012f,.185f,g.edge)*ramp(.39f,.7f,g.tint+.14f*vein);
            float bed=.745f+.18f*scuff+.13f*vein+.064f*chip+.031f*fine-.175f*g.lift*pebble;
            float recess=broken*gone;
            sand=recess*(1-.71f*pebble);
            d+=fault*(.098f*bevel+.24f*crack+.04f*s.lift);
            d+=broken*drop;
            d=mix(fminf(d,bed),bed,recess);
            tone+=fault*((s.tint-.5f)*.33f+.13f*bevel-.25f*crack);
            tone=mix(tone,.47f+.24f*chip+.28f*fine+pebble*(g.lift-.15f)*.65f,recess);
        }
        d=fmaxf(d,.165f*mortar);
        depth[j][i]=sat(d);
        pixels[j][i][0]=pack(d);
        pixels[j][i][1]=pack(sand);
        pixels[j][i][3]=pack(tone);
    }
    // Bake ambient visibility over eight horizons. Sample on a geometric
    // progression to preserve both the contact edge and broader occlusion.
    for(int j=0;j<H;j++)for(int i=0;i<W;i++){
        float blocked=0;
        for(int k=0;k<8;k++){
            const int dx[]={1,1,0,-1,-1,-1,0,1},dy[]={0,1,1,1,0,-1,-1,-1};
            float horizon=0;
            for(int r=1;r<=32;r*=2){
                int u=i+dx[k]*r,v=j+dy[k]*r;
                if(u<0 || u>=W || v<0 || v>=H)break;
                float rise=depth[j][i]-depth[v][u]-.012f;
                float slope=rise*(.112f/.55f)*H/(r*(k%2?1.4142f:1));
                horizon=fmaxf(horizon,slope);
            }
            blocked+=horizon/sqrtf(1+horizon*horizon);
        }
        pixels[j][i][2]=pack(1-.92f*blocked/8);
    }
}

int main(int argc,char **argv) {
    if(argc!=2){fprintf(stderr,"usage: bake_paving output.bin\n");return 2;}
    FILE *out=fopen(argv[1],"wb");
    if(!out)return 1;
    uint32_t header[]={0x31564150u,W,H,COUNT}; // PAV1
    if(fwrite(header,sizeof header,1,out)!=1)return 1;
    for(int i=0;i<COUNT;i++){
        slab(i);
        if(fwrite(pixels,sizeof pixels,1,out)!=1)return 1;
    }
    return fclose(out)!=0;
}
