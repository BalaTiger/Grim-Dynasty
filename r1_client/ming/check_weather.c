// Exercise the exact live packet layout and transition code without a GPU.
#define main game_main
#include "../d3d_terrain.c"
#undef main

int main(void) {
    MingPalette dry={0x916860,0x495e7b,0xf58246,.68f,1.08f,0.f,0};
    MingPalette rain={0x906c66,0x4c607d,0xf18a51,.78f,1.19f,.46f,0};
    MingPalette cave={0x10161e,0x394254,0x757586,0.f,1.f,0.f,1};
    MingWeatherBlend state={0};
    float a[12],b[12],c[12],base[12];
    if(sizeof(CharSnapshot)!=3612||sizeof(LiveFrame)!=3640)return 1;
    sceneWeather(&state,&dry,1000,base);
    sceneWeather(&state,&dry,3601000,a);
    if(memcmp(a,base,sizeof a)||a[11]!=0||a[9]<=0)return 2;
    sceneWeather(&state,&rain,3602000,b);
    if(memcmp(a,b,sizeof a))return 3;
    sceneWeather(&state,&rain,3602450,b);
    if(fabsf(b[11]-.23f)>.00001f)return 4;
    sceneWeather(&state,&dry,3602450,c);
    if(memcmp(c,b,sizeof b))return 5;
    sceneWeather(&state,&dry,3603350,c);
    if(memcmp(c,base,sizeof c))return 6;
    sceneWeather(&state,&rain,3604000,a);
    for(int i=0;i<=900;i++){
        sceneWeather(&state,&rain,3604000+i,b);
        if(b[11]<a[11]||b[11]>rain.rain)return 7;
        memcpy(a,b,sizeof a);
    }
    sceneWeather(&state,&rain,9999000,b);
    if(memcmp(a,b,sizeof a)||b[11]!=rain.rain)return 8;
    sceneWeather(&state,&cave,9999001,a);
    if(a[11]||a[9])return 9;
    sceneWeather(&state,&rain,9999002,c);
    if(memcmp(b,c,sizeof b))return 10;
    puts("PASS: live layout, fixed wait, crossfade, reversal, interior cuts");
    return 0;
}
