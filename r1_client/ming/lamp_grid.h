// World-aligned 16-unit cells. Each bit is a light ID in the current upload.
// Wrapping cell addresses is safe because the shader checks the 8-unit radius.
// The grid never drops a lamp when a cell has more than 12 contributors.
typedef struct { float x,y,z,power; } MingLantern;
enum { LAMP_CAPACITY=256, LAMP_GRID_SIZE=16, LAMP_MASK_WORDS=LAMP_CAPACITY/32 };
typedef struct {
    MingLantern sources[LAMP_CAPACITY];
    unsigned cells[LAMP_GRID_SIZE*LAMP_GRID_SIZE][LAMP_MASK_WORDS];
} MingLampGrid;

static void mingLightGrid(MingLampGrid *grid,const MingLantern *lamps,unsigned count) {
    memset(grid,0,sizeof *grid);
    for(unsigned i=0;i<count;i++) {
        MingLantern l=lamps[i];
        grid->sources[i]=l;
        int x0=(int)floorf((l.x-8.f)/16.f),x1=(int)floorf((l.x+8.f)/16.f);
        int z0=(int)floorf((l.z-8.f)/16.f),z1=(int)floorf((l.z+8.f)/16.f);
        for(int z=z0;z<=z1;z++)for(int x=x0;x<=x1;x++){
            unsigned cell=((unsigned)z&15u)*16u+((unsigned)x&15u);
            grid->cells[cell][i/32]|=1u<<(i%32);
        }
    }
}
