// Layout matches textiles.py. The support rotation and cut are constant
// across each panel. UV and the wind clock are shared by light and eye.
uint textileBits(float3 rgb) {
    uint3 c=(uint3)round(rgb*255.);
    return c.r|(c.g<<8)|(c.b<<16);
}
float2 clothUV(uint bits){return float2(bits&31,(bits>>5)&15)/float2(30,15);}
float3 clothDye(uint i) {
    const uint palette[16]={0x99221e,0xb79463,0x234c69,0x78291f,0xc48c25,0x9f502e,0xe2cba1,0x30524a,
                            0xb6ae9c,0xb24823,0x631f19,0x903423,0x92714c,0xdfb27a,0xb26538,0xeadabd};
    uint c=palette[i&15];
    return float3(c>>16,(c>>8)&255,c&255)/255.;
}
float3 drapePosition(float3 p, uint kind, uint bits, out float3 smoothN) {
    float2 st=clothUV(bits);
    float u=st.x, t=st.y;
    float id=(bits>>9)&255;
    float a=(bits>>21)*.785398163;
    float2 span=float2(cos(a),sin(a)),front=float2(-span.y,span.x);
    float seed=frac(id*.618034+.13);
    float clock=centre.z;
    float gust=.62+.30*sin(1.43*clock)+.19*sin(2.51*clock+.7);
    float pulse=clock*(2.36+seed*1.49)-3.65*t+id*1.79;
    float swell=sin(pulse+.62*sin(.85*clock+id));
    smoothN=0;
    if(kind>=6) {
        // A span between spars or awning seams. Keep all four edges fixed.
        float bulge=16.*u*(1.-u)*t*(1.-t)*(.043*gust+.024*swell);
        if(kind==6)p.y+=bulge;
        else p.xz+=front*bulge;
    } else if(kind==4 && ((bits>>17)&15)==0) {
        float wave=sin(5.7*clock-9.4*t+id+u*.8);
        p.xz+=t*front*(.19*wave+.13*gust+.074*swell);
        p.y+=t*(.095*swell+.073*wave);
    } else if(kind>=4) {
        float reach=kind==4?.137:.041;
        float ripple=sin(clock*(6.3+seed*2.)-4.1*t+id);
        p.xz+=reach*t*float2(.88*gust+.47*swell, .48*gust+.54*ripple);
        p.y+=reach*.19*t*t*(1.+swell);
    } else {
        // Low-frequency gusts are shared. Fold wavelength, compliance,
        // twist and the delay down each free edge vary from hook to hook.
        float mass=.74+.46*frac(id*.313)+(kind==3?.19:0.);
        float spanWidth=kind==1?1.83:2.4;
        float drop=kind==3?2.27:3.54;
        float speed=1.65+seed*1.28;
        float run=u*(10.4+seed*4.8)-t*3.35+clock*speed+id*.653;
        float fine=23.4*u+5.3*t-1.52*speed*clock+id;
        float edge=sin(pulse*1.63+u*4.6);
        float billow=sin(3.14159*u);
        // Folds gather below the stitched header. They widen and travel
        // along the drop while the top row remains fixed at t == 0.
        float gather=17.*u+1.1*sin(6.*u+id)+id+.36*sin(pulse*.7);
        float release=4.*t*(1.-t);
        float pleat=.052*sin(gather)*release;
        float fold=.106*sin(run)+.036*sin(fine);
        float amp=.74*gust+.36*swell;
        float push=(.14+.19*billow)*amp+.122*t*edge;
        float2 air=float2(.38,.21)*mass*amp*t*t;
        float slack=sqrt(t)*(.91-.12*swell);
        p.xz+=air+front*(fold*slack+pleat+push*t*mass)
                  +span*((.5-u)*.105*slack+.057*t*swell);
        // The standard has a pole *behind its centre*, unlike a side flag.
        if(kind==2) {
            float clearance=.192+dot(air,front)+fold*slack+pleat+push*t*mass;
            p.xz+=front*max(0.,.19-clearance)*exp(-70.*(u-.5)*(u-.5));
        }
        p.y+=t*t*(.12*amp*amp+.054*(1.+edge)+.047*(u-.5)*swell)
            -.077*billow*t*(1.-t);
        // Smooth the lighting across the coarse triangles, while preserving
        // the geometric normal at deep permanent creases and torn edges.
        float slopeU=slack*(.106*(10.4+seed*4.8)*cos(run)+.8424*cos(fine))
                    +.052*release*cos(gather)*(17.+6.6*cos(6.*u+id))
                    +t*mass*(.597*cos(3.14159*u)*amp+.561*t*cos(pulse*1.63+u*4.6));
        float slopeT=slack*(-.355*cos(run)+.191*cos(fine))+fold+push*mass
                    +2.*t*dot(front,air)/max(t,.01);
        smoothN=float3(front.x-span.x*slopeU/spanWidth,slopeT/drop,front.y-span.y*slopeU/spanWidth);
    }
    return p;
}
float3 clothPattern(float3 dye,float2 st,float stamp,uint kind) {
    float age=floor(stamp/64.)/3.;
    float2 f=st*float2(4.6,8.2)+float2(stamp*.83,stamp*.47);
    float stains=.54*noise(f)+.28*noise(f*2.32)+.18*noise(f*6.25);
    float grit=noise(f*12.5);
    if(kind<=3) {
        // Even well-kept banners have seen sun and rain. Keep the two
        // heavily worn grades and the instance-specific wind seed intact.
        age=max(age,.235+.48*age);
        float gold=0.;
        float2 border=min(st,1.-st);
        float band=min(border.x,st.y*1.24);
        float aa=clamp(fwidth(band),.002,.034);
        float3 trim=(kind==1 && dye.g>.45)?float3(.28,.207,.18):float3(.83,.63,.335);
        if(kind==1) {
            // Dyed lozenge with a narrow inset thread stitched into the hem.
            float ring=abs(st.x-.5)+.94*abs(st.y-.431);
            float blur=clamp(fwidth(ring),.003,.041);
            gold=1.-smoothstep(.032-blur,.032+blur,abs(ring-.258));
            gold=max(gold,1.-smoothstep(.058-aa,.058+aa,band));
            gold+=.65*(1.-smoothstep(.003,.004+aa,abs(band-.073)));
        } else if(kind==2) {
            float field=abs(st.x-.5)+1.07*abs(st.y-.408);
            float blur=clamp(fwidth(field),.003,.04);
            gold=1.-smoothstep(.247-blur,.247+blur,field);
            float bandY=min(st.y,abs(st.y-.769)*2.);
            dye=lerp(dye,float3(.87,.77,.60),1.-smoothstep(.058-aa,.058+aa,bandY));
        } else gold=1.-smoothstep(.068-aa,.068+aa,st.y);
        float loss=smoothstep(.57,.82,stains+.19*grit)*age;
        dye=lerp(dye,trim,saturate(gold)*(1.-.81*loss));
        float spray=smoothstep(.49,.93,st.y+.37*(stains-.5));
        float runs=noise(f*float2(6.8,.7));
        // Broken pigment on the border and emblem, and a ragged tide mark
        // along the free edge. These stay in cloth space as the flag moves.
        float lightWear=1.-smoothstep(.38,.66,age);
        float rub=smoothstep(.54,.79,stains+.28*(grit-.35)+.13*(runs-.5));
        float hem=smoothstep(.81,1.,st.y+.19*(stains-.5)+.045*(grit-.5));
        dye=lerp(dye,float3(.46,.31,.195),lightWear*saturate(gold)*(.49*rub+.14*grit));
        dye=lerp(dye,float3(.64,.47,.345),lightWear*rub*.215);
        dye*=1.-lightWear*(.36*hem*(.5+.66*runs)+.18*rub);
        float grime=smoothstep(.35,.72,stains+.16*(runs-.5)+.19*spray);
        dye*=.99+.12*(grit-.5)-(.08+.27*age)*grime-.12*spray*age;
        dye=lerp(dye,float3(.51,.398,.303),(.07+.42*age)*spray*stains);
        dye=lerp(dye,float3(.62,.51,.384),age*.29*smoothstep(.39,.71,stains));
        dye*=.91+.15*frac(stamp*.287);
    } else dye*=.94+.13*stains-.12*age*st.y;
    return dye;
}
