// The driver resolves named areas. This code only eases the cut between two
// outdoor art presets. Neither camera movement nor elapsed time picks a preset.
typedef struct {
    MingPalette target;
    float start[12],end[12];
    ULONGLONG changed;
} MingWeatherBlend;

static void weatherValues(const MingPalette *p,float values[12]) {
    unsigned colors[3]={p->fog,p->sky,p->sun};
    for(int j=0;j<9;j++)
        values[j]=((colors[j/3]>>(16-8*(j%3)))&255)/255.f;
    values[9]=p->wet;
    values[10]=p->mist;
    values[11]=p->rain;
}

static void weatherSample(const MingWeatherBlend *s,ULONGLONG now,float out[12]) {
    if(!s->changed || now-s->changed>=900) {
        memcpy(out,s->end,sizeof s->end);
        return;
    }
    float t=(now-s->changed)/900.f;
    t=t*t*(3.f-2.f*t);
    for(int i=0;i<12;i++)out[i]=s->start[i]+(s->end[i]-s->start[i])*t;
}

static void sceneWeather(MingWeatherBlend *s,const MingPalette *p,ULONGLONG now,float out[12]) {
    if(memcmp(&s->target,p,sizeof *p)) {
        // Keep the displayed color if the player turns back during a fade.
        // A cut to or from a separate interior must never inherit rain.
        int fade=s->target.mist>0.f && !s->target.indoor && !p->indoor;
        if(fade)weatherSample(s,now,s->start);
        s->target=*p;
        weatherValues(p,s->end);
        s->changed=fade?now:0;
    }
    weatherSample(s,now,out);
}

static void mingWeather(TerrainConstants *c,const MingPalette *p,ULONGLONG now) {
    static MingWeatherBlend state;
    float values[12];
    sceneWeather(&state,p,now,values);
    for(int j=0;j<3;j++) {
        c->fogParams[j]=values[j];
        c->skyAmbientColor[j]=values[3+j];
        c->lightColor[j]=values[6+j];
    }
    c->skyAmbientColor[3]=values[9];
    c->lightColor[3]=values[10];
    c->groundAmbientColor[3]=values[11];
    c->diffuseColor[0]=1.f/g_width;
    c->diffuseColor[1]=1.f/g_height;
}
