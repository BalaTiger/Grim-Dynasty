// Offline orthographic visibility test for the client's actual float32 triangle packets.
// Two oblique views per window. Compare the two closest distinct paint codes,
// not internal faces that cannot reach the camera. No changes to game assets.
#include <stdlib.h>
#include <stdint.h>
#include <math.h>
#include <string.h>
typedef struct { float x,y,z; uint32_t paint; } Vertex;
typedef struct { double top,next; int a,b; } Pixel;
typedef struct { int a,b; float gap; } Hit;
enum { SIZE=512, SCALE=4 };
static int paint(const Vertex *p) {
    uint32_t m=p->paint>>24;
    if (m>=41 && (m&31)!=31 && m!=64) return (int)(m&31)<<24;
    return p->paint;
}
__declspec(dllexport) int visible(const Vertex *v,int n,int cx,int cz,float sx,float sz,
                                  Hit *out,int *degenerate) {
    Pixel *buf=calloc(SIZE*SIZE,sizeof(Pixel));
    if (!buf) return -1;
    int flat=0;
    for (int i=0;i<n;i+=3) {
        const Vertex *p=v+i;
        unsigned m=p->paint>>24;
        // Wind-driven surfaces must be checked in the moving renderer.
        if ((m&31)==31 || m==39 || m==40 || m==34) continue;
        double x[3],y[3];
        for(int k=0;k<3;k++){
            x[k]=((double)p[k].x-cx-sx*(double)p[k].y)*SCALE+SIZE/2-.5;
            y[k]=((double)p[k].z-cz-sz*(double)p[k].y)*SCALE+SIZE/2-.5;
        }
        double u=x[1]-x[0],b=y[1]-y[0],c=x[2]-x[0],d=y[2]-y[0];
        double det=u*d-b*c;
        if(fabs(det)<1.e-11) { flat++;continue; }
        int l=(int)ceil(fmax(0,fmin(x[0],fmin(x[1],x[2]))));
        int r=(int)floor(fmin(SIZE-1,fmax(x[0],fmax(x[1],x[2]))));
        if(l>r)continue;
        int t=(int)ceil(fmax(0,fmin(y[0],fmin(y[1],y[2]))));
        int h=(int)floor(fmin(SIZE-1,fmax(y[0],fmax(y[1],y[2]))));
        if(t>h)continue;
        for(int j=t;j<=h;j++) for(int k=l;k<=r;k++){
            double a=((k-x[0])*d-(j-y[0])*c)/det;
            double e=((j-y[0])*u-(k-x[0])*b)/det;
            if (a<.00001 || e<.00001 || a+e>.99999)continue;
            double val=p[0].y+(p[1].y-p[0].y)*a+(p[2].y-p[0].y)*e+1000.;
            Pixel *q=&buf[j*SIZE+k];
            if(val>q->top) {
                if(!q->top || paint(v+q->a)!=paint(p)){
                    q->next=q->top; q->b=q->a;
                }
                q->top=val; q->a=i;
            } else if(val>q->next && paint(v+q->a)!=paint(p)){
                q->next=val; q->b=i;
            }
        }
    }
    int hits=0;
    for(int k=0;k<SIZE*SIZE;k++) {
        Pixel *q=buf+k;
        if(q->next && q->top-q->next<.002)
            out[hits++]=(Hit){q->a,q->b,(float)(q->top-q->next)};
    }
    free(buf);
    *degenerate=flat;
    return hits;
}
