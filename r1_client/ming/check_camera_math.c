// Windowless exercise of the production camera, picking rays and lamp grid.
// Build with the same flags/libraries as check_upload.c. Input: one X Z pair per line.
#define main game_main
#include "../d3d_terrain.c"
#undef main

static int testGrid(void) {
    MingLampGrid g;
    MingLantern sources[LAMP_CAPACITY];
    for (int i=0;i<LAMP_CAPACITY;i++) {
        // All 256 sources can cover the same pixel on a negative cell boundary.
        sources[i]=(MingLantern){29824.f+(i%7)-3,1.f,-33408.f+(i%5)-2,1};
    }
    mingLightGrid(&g,sources,LAMP_CAPACITY);
    for(int i=0;i<LAMP_CAPACITY;i++)for(int s=-1;s<=1;s++)for(int t=-1;t<=1;t++) {
        unsigned x=(unsigned)(int)floorf((sources[i].x+s*7.99f)/16.f)&15u;
        unsigned z=(unsigned)(int)floorf((sources[i].z+t*7.99f)/16.f)&15u;
        if(!(g.cells[16*z+x][i/32]&(1u<<(i%32))))return 0;
    }
    mingLightGrid(&g,sources,0);
    for(unsigned i=0;i<sizeof g;i++)if(((unsigned char*)&g)[i])return 0;
    return 1;
}

int main(void) {
    if(!testGrid())return 2;
    float x,z;
    int sites=0;
    while(scanf("%f%f",&x,&z)==2) {
        double error=0,ray=0;
        int n=0;
        for(int i=0;i<64;i++)for(int k=10;k<=50;k++) {
            float yaw=i*.1f;
            float pitch=pitchForDistance((float)k);
            float tx=x+.067f*(i%7),tz=z-.053f*(i%9),ty=19.12f+.08f*(i%8);
            mat4 m=buildViewProjectionAt(tx,tz,ty,(float)k,pitch,yaw,
                       48.f*.01745329252f,CAMERA_NEAR,CAMERA_FAR,1360.f,816.f);
            // Compare with the SAME camera translated to the origin. Test
            // stationary masonry, a moving focus and a near foreground edge.
            float v[3]={g_mingOrbit[0],g_mingOrbit[1],g_mingOrbit[2]};
            double y=(double)g_eyePos[1]-ty;
            double t=-y/g_eyeFwd[1];
            double dx=(g_eyePos[0]-tx)+t*g_eyeFwd[0];
            double dz=(g_eyePos[2]-tz)+t*g_eyeFwd[2];
            ray=fmax(ray,hypot(dx,dz));
            mat4 ref=buildViewProjectionAt(0,0,ty,(float)k,pitch,yaw,
                       48.f*.01745329252f,CAMERA_NEAR,CAMERA_FAR,1360.f,816.f);
            for(int j=0;j<3;j++){
                float a=(j-1)*2.25f-v[0],b=.15f*(j-1)-v[1],c=(1-j)*1.25f-v[2];
                float u=m.m[0]*a+m.m[1]*b+m.m[2]*c;
                float h=m.m[4]*a+m.m[5]*b+m.m[6]*c;
                float w=m.m[12]*a+m.m[13]*b+m.m[14]*c;
                float u0=ref.m[0]*a+ref.m[1]*b+ref.m[2]*c;
                float h0=ref.m[4]*a+ref.m[5]*b+ref.m[6]*c;
                float w0=ref.m[12]*a+ref.m[13]*b+ref.m[14]*c;
                if(!isfinite(w)||w<=1.f||w!=w0||u!=u0||h!=h0)return 3;
                if(j==1)error=fmax(error,hypot(680.*u/w,408.*h/w));
            }
            n++;
        }
        printf("%.0f %.0f %d %.9f %.9f\n",x,z,n,error,ray);
        if(error>.001||ray>.0001)return 4;
        sites++;
    }
    return sites?0:5;
}
