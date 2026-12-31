// Static level pass. Colour and procedural surface type share one RGBA8 attribute.
#include "lighting.hlsli"
#include "textiles.hlsli"
struct In { float3 p:POSITION; float4 c:COLOR0; };
struct Out {
    float4 pos:SV_Position;
    float3 p:TEXCOORD0;
    float4 c:COLOR0;
    float ford:TEXCOORD1;
    float4 cover:TEXCOORD2;   // Jing-Tong, floodplain, woods, mountain
    float4 soil:TEXCOORD3;    // loess, sand, coast, paddy
    float2 hills:TEXCOORD4;   // southern slopes, grey cliff
    float3 delta:TEXCOORD5;   // field, salt, marsh
    float2 blade:TEXCOORD7;
    float4 town:TEXCOORD6;    // palace stone, ordinary stone, fort, stockade
    float battle:TEXCOORD8;   // severity at the four corners of a town cell
};
Texture2D<float4> ui:register(t3);

// Plain 31 is fine foliage. A nonzero high field on 31 identifies a
// supported textile. The depth and colour passes follow the same surface.
float3 landPosition(In v,out float3 fold) {
    fold=0;
    // Translate the anchor, then add wind displacement. At the northern
    // edge of the map small motions disappear if added to world Z first.
    precise float3 p=float3(v.p.x-centre.x,v.p.y,v.p.z-centre.y);
    uint layer=(uint)round(v.c.a*255.);
    [branch] if((layer&31u)==31u && layer>31u)
        return drapePosition(p,layer>>5,textileBits(v.c.rgb),fold);
    bool leaf=layer==39u || layer==40u;
    if (layer==31u || layer==34u || leaf) {
        float phase=.53*v.p.x+.35*v.p.z+centre.z*2.;
        float gust=.038*sin(phase)+.027*sin(2.37*phase+p.y*2.62);
        float t=leaf?((uint)round(v.c.r*255.)&7u)/7.:0.;
        float flex=smoothstep(.09,1.2,p.y);
        p.xz+=float2(gust,gust*.59)*flex*(layer==31u?1.:.18+.47*t);
        p.y+=.019*flex*t*t*sin(phase*2.2+2.9*p.y);
    }
    return p;
}
float4 Shadow(In v):SV_Position {
    float3 fold;
    return float4(shadowLocal(landPosition(v,fold)),1);
}
float4 coverMask(uint m) { return float4(m==9,m==10 || m==18,m==12,m==13 || m==15 || m==22); }
float4 soilMask(uint m) { return float4(m==14,m==16 || m==17,m==16,m==18); }
float2 hillMask(uint m) { return float2(m>=19 && m<=21,m==20); }
float3 deltaMask(uint m) { return float3(m==23,m==24,m==25); }
Out Land(In v) {
    Out o;
    float3 fold;
    o.p=toEyeSpace(landPosition(v,fold));
    o.pos=cameraClip(o.p);
    o.c=v.c;
    uint paint=(uint)round(v.c.a*255.);
    // Cloth reuses the ground-only cover and battle interpolators. Do
    // not decode pigment or wind bits as a soil mixture or town severity.
    [branch] if((paint&31u)==31u && paint>31u) {
        uint bits=textileBits(v.c.rgb);
        o.c=float4(clothDye(bits>>17),31./255.);
        o.blade=clothUV(bits);
        o.battle=(bits>>9)&255;
        o.cover=float4(fold,paint>>5);
        o.ford=0; o.soil=0; o.hills=0; o.delta=0; o.town=0;
        return o;
    }
    // A layer number is categorical. Expand it BEFORE interpolation so
    // grass to stone cannot cross unrelated layers (sand, salt, etc.).
    // Props occupy 32..40 below the first packed terrain blend (41).
    // 64 is reserved for outcrops. A blended ground vertex always has
    // a nonzero base in the low five bits.
    bool prop=(paint>=32u && paint<=40u) || paint==64u;
    uint m=prop?paint:paint&31u;
    o.c.a=(m>=30 ? m : min(m,9u))/255.;
    uint3 payload=(uint3)round(255.*v.c.rgb);
    uint layer=(payload.r&1u)|((payload.g&3u)<<1)|((payload.b&3u)<<3);
    o.blade=float2(-1,-1);
    if(paint==39u || paint==40u){
        o.blade=float2(payload.xy&7u)/7.;
        o.c.rgb=float3(payload&uint3(248,248,255))/255.;
        o.c.a=34./255.;
    }
    bool city=m>=26u && m<=29u;
    o.battle=city?(paint>>5)/7.:0.;
    float amount=(prop || city)?0.:(paint>>5)/7.;
    if(amount>0) o.c.rgb=float3(payload & uint3(254,252,252))/255.;
    float blend=layer==0 ? 0 : amount;
    o.cover=lerp(coverMask(m),coverMask(layer),blend);
    o.soil=lerp(soilMask(m),soilMask(layer),blend);
    o.hills=lerp(hillMask(m),hillMask(layer),blend);
    o.delta=lerp(deltaMask(m),deltaMask(layer),blend);
    o.town=float4(m==26,m==27,m==28,m==29);
    o.ford=layer==0 ? amount : 0.;
    return o;
}

// One observed terrain variant attenuates the new layer by four times
// the positive difference between material alpha and the opacity mask.
// Procedural relief replaces the source alpha map. Keep a soft component
// on shallow transitions so the two-unit terrain lattice stays invisible.
float layerCoverage(float mask,float detail) {
    float opacity=saturate(mask);
    float reliefAlpha=.25+.75*detail;
    float exposed=1.-saturate(4.*(reliefAlpha-opacity));
    return lerp(smoothstep(0.,1.,opacity),exposed,.68);
}
#include "ground.hlsli"
#include "foliage.hlsli"
SurfaceOutput Paint(Out v) {
    float3 p=absolutePoint(v.p);
    float3 n=normalize(cross(ddy(v.p),ddx(v.p)));
    if(dot(n,-v.p)<0) n=-n;
    float3 albedo=v.c.rgb;
    int mat=(int)round(v.c.a*255.);
    bool fabric=mat==31 && v.blade.x>=0.;
    uint style=fabric?(uint)round(v.cover.w):0;
    if(fabric && style<=3){
        float3 fold=v.cover.xyz;
        if(dot(fold,n)<0)fold=-fold;
        n=normalize(.29*n+.71*fold);
    }
    if (mat==9) {
        float2 horizontal=(v.c.gb*255.-128.)/127.;
        n=float3(horizontal.x,sqrt(saturate(1-dot(horizontal,horizontal))),horizontal.y);
    }
    // Fade only the occluder between the camera and the player's upper body.
    // This leaves the floor and the bridge intact when standing on the deck.
    float3 toEye=localEye()-float3(0,centre.w+1.36,0);
    float3 fromHead=v.p+toEye;
    float t=dot(fromHead,toEye)/dot(toEye,toEye);
    float gap=length(fromHead-t*toEye);
    if (t>.034 && t<1. && p.y>centre.w+.48) {
        // At street level a railing can cross the lens without covering the
        // actor. Taper the cutout to the camera so the rest stays opaque.
        // Only portrait/street views use the hard cutout. At the gameplay
        // zoom stop (10), the eye-to-head distance can be just below 10.
        if (dot(toEye,toEye)<81.) {
            // Keep low foreground steps and railing bases intact.
            float3 onRay=v.p/max(.001,1.-t);
            float3 delta=onRay+toEye;
            float height=max(abs(delta.y)-1.24,0.);
            float d=length(float3(delta.x,height,delta.z));
            if(gap<2.05 && p.y>centre.w+1.12) clip(d-.75);
        } else {
            // When orbiting through a roof the near plane can cross a
            // screen-filling face in a single key step. Fade its entire
            // footprint as it approaches the lens, not just the head ray.
            float lens=smoothstep(.64,.86,t);
            float cut=.88*(1-smoothstep(.89,2.05,gap));
            if(lens>=1.)discard;
            if(lens>0. || cut>0.)clip(hash(floor(v.pos.xy))-lerp(cut,1.,lens));
        }
    }
    float pavedArea=saturate(v.town.x+v.town.y);
    float2 du=ddx(v.p.xz),dv=ddy(v.p.xz);
    float footprint=sqrt(max(1.e-10,abs(du.x*dv.y-du.y*dv.x)));
    PavingHit hit=(PavingHit)0;
    [branch] if(mat==9 && pavedArea>.01) {
        hit=tracePaving(p.xz,normalize(-v.p),v.battle,pavedArea,footprint);
        p.xz+=hit.offset;
    }
    float2 uv = mat==9 || abs(n.y)>.55 ? p.xz : abs(n.x)>.7 ? p.zy : p.xy;
    if(mat==64)uv=p.xz+float2(.29,-.61)*p.y;
    if(fabric)uv=v.blade*(style<=3?float2(2.,3.48):style<=5?float2(.11,.48):float2(1.35,1.25))
                  +frac(v.battle*float2(.37,.813));
    float grain=noise(uv*5.4)*.12+noise(uv*1.3)*.13+noise(uv*.32)*.17;
    float thickness=min(1.,length(mat==9?abs(du)+abs(dv):fwidth(uv))*5);
    Soil soil=(Soil)0;
    float townArea=saturate(dot(v.town,1.));
    if(mat==9) {
        float fade=noise(p.xz*.64)*.66+noise(p.xz*3.1)*.34;
        float dist=(v.c.r*255.-100.)/18.;
        float edge=layerCoverage(.52-.21*dist,fade);
        float wet=1-smoothstep(-3.,4.,p.y);
        float tone=noise(p.xz*.094)*.62+fade*.38;
        float3 turf=lerp(float3(.28,.35,.17),float3(.79,.64,.29),tone);
        turf=lerp(turf,float3(.27,.42,.23),wet*.59);
        float3 dirt=float3(.75,.585,.368)*(.89+.19*tone);
        // Regions share the distance channel and height normals. The ground
        // cover, exposed rock and road paving respond independently.
        float3 plain=turf, pathBase=dirt;
        float3 meadow=lerp(float3(.18,.34,.19),float3(.65,.69,.30),tone);
        turf+=(meadow-plain)*v.cover.y;
        if(v.soil.w>0) turf+=meadow*(-.13+.12*sin(p.x*3.7+noise(p.xz*.13)))*v.soil.w;
        turf+=(lerp(float3(.19,.29,.12),float3(.66,.52,.22),tone)-plain)*v.cover.z;
        turf+=(lerp(float3(.15,.26,.19),float3(.63,.60,.36),tone)-plain)*v.cover.w;
        dirt+=(float3(.61,.54,.43)-pathBase)*(.8*v.cover.w);
        turf+=(lerp(float3(.42,.27,.12),float3(.88,.72,.41),tone)-plain)*v.soil.x;
        if(v.soil.y>0) {
            float3 sandTurf=lerp(float3(.46,.37,.22),float3(.93,.79,.52),tone)
                            +.03*sin(p.z*4+3*noise(p.xz*.28));
            turf+=(sandTurf-plain)*v.soil.y;
            turf+=(float3(.34,.47,.27)-sandTurf)*smoothstep(3,13,p.y)*v.soil.z;
            dirt+=(float3(.66,.47,.29)-pathBase)*v.soil.y;
        }
        turf+=(lerp(float3(.10,.29,.125),float3(.56,.67,.23),tone)-plain)*v.hills.x;
        dirt+=(float3(.70,.50,.34)-pathBase)*v.hills.x;
        // On the Liaodong road the tree-line and the edge of a reed bank
        // meander across biome cells. Blend continuously at the water table.
        float liao=smoothstep(22680.,22900.,p.x)*smoothstep(28200.,28750.,-p.z)
                  *(1-smoothstep(28580.,28920.,p.x));
        if(liao>0) {
            float low=1-smoothstep(1.6,6.4,p.y+noise(p.xz*.11)*.91);
            float meadow=noise(p.xz*.032)*.36+.64*tone;
            float3 bank=lerp(float3(.205,.28,.135),float3(.64,.64,.32),meadow);
            float3 woods=lerp(float3(.18,.25,.115),float3(.73,.61,.36),meadow);
            float3 trail=lerp(float3(.7,.557,.372),float3(.59,.435,.27),low);
            float wheel=1-smoothstep(.025,.31,abs(dist+2.53+.14*fade));
            turf=lerp(turf,lerp(woods,bank,low),liao);
            dirt=lerp(dirt,trail*(.94+.14*tone-.11*wheel),liao);
        }
        float jianzhou=smoothstep(28450.,28660.,p.x)*(1.-smoothstep(31950.,32280.,p.x))
                      *smoothstep(30620.,30950.,-p.z)*(1.-smoothstep(31800.,32050.,-p.z));
        if(jianzhou>0) {
            float leaf=noise(p.xz*.26)*.57+noise(p.xz*1.83)*.43;
            float bank=1.-smoothstep(1.,4.9,p.y+leaf);
            float moss=.5*tone+.5*noise(p.xz*.052);
            float3 forest=lerp(float3(.112,.23,.126),float3(.57,.565,.21),moss);
            forest=lerp(forest,float3(.61,.39,.118),smoothstep(.53,.8,leaf)*.51);
            float3 shingle=lerp(float3(.23,.315,.14),float3(.68,.635,.39),tone);
            turf=lerp(turf,lerp(forest,shingle,bank),jianzhou);
            float rut=1.-smoothstep(.035,.31,abs(dist+2.71+.19*fade));
            float3 track=lerp(float3(.54,.37,.198),float3(.78,.64,.406),tone);
            dirt=lerp(dirt,track*(1.-.14*rut-.12*bank),jianzhou);
        }
        // North of Shenyang, match the slope across the long NNE axis.
        float2 fromTown=p.xz-float2(28400.,-31340.);
        float along=dot(fromTown,float2(.5673,-.8235));
        float east=dot(fromTown,float2(.8235,.5673));
        float north=smoothstep(75.,230.,along)*(1.-smoothstep(2575.,2740.,along))
                   *(1.-smoothstep(280.,370.,abs(east)))*smoothstep(30.,124.,.83*along-east);
        if(north>0) {
            float trees=smoothstep(-41.,110.,east+21.*sin(along*.009)+14.*cos(along*.019));
            float swale=1.-smoothstep(1.55,5.2,p.y+fade);
            float pasture=noise(p.xz*.038)*.52+tone*.48;
            float furrow=sin(p.x*4.69+.57*sin(.19*p.z));
            float3 field=lerp(float3(.35,.36,.12),float3(.88,.699,.34),pasture);
            field*=1.+.063*furrow*(1.-swale);
            float3 treeline=lerp(float3(.128,.232,.106),float3(.64,.549,.238),tone);
            float3 reeds=lerp(float3(.19,.302,.151),float3(.586,.628,.34),pasture);
            turf=lerp(turf,lerp(lerp(field,treeline,trees),reeds,swale*.8),north);
            float wheel=1.-smoothstep(.04,.31,abs(dist+2.58+.17*fade));
            float3 road=lerp(float3(.59,.412,.23),float3(.816,.635,.412),tone);
            dirt=lerp(dirt,road*(1.-.13*wheel-.15*swale),north);
        }
        float peninsula=smoothstep(22700.,23000.,p.x)*(1.-smoothstep(26300.,26600.,p.x))
                       *smoothstep(22300.,22600.,-p.z)*(1.-smoothstep(27800.,28000.,-p.z));
        if(peninsula>0) {
            float sand=1.-smoothstep(1.86,5.7,p.y+.47*fade);
            float3 heath=lerp(float3(.205,.293,.143),float3(.74,.651,.29),tone);
            float3 beach=lerp(float3(.47,.395,.29),float3(.914,.823,.624),tone);
            turf=lerp(turf,lerp(heath,beach,sand),peninsula);
            float rut=1.-smoothstep(.04,.35,abs(dist+2.46+.19*fade));
            float3 track=lerp(float3(.56,.38,.22),float3(.815,.682,.47),tone);
            dirt=lerp(dirt,track*(1.-.135*rut)+sand*.059,peninsula);
        }
        float yalu=smoothstep(27800.,28100.,p.x)*(1.-smoothstep(31200.,31500.,p.x))
                  *smoothstep(26200.,26600.,-p.z)*(1.-smoothstep(29900.,30200.,-p.z));
        if(yalu>0.) {
            float gravel=1.-smoothstep(.68,4.5,p.y+.41*fade);
            float3 moss=lerp(float3(.157,.254,.124),float3(.58,.594,.28),tone);
            float3 shingle=lerp(float3(.401,.367,.294),float3(.85,.787,.651),tone);
            float needle=smoothstep(.42,.75,noise(p.xz*.29))*(1.-gravel);
            float3 bed=lerp(moss,shingle,gravel);
            turf=lerp(turf,lerp(bed,float3(.526,.351,.183),needle*.52),yalu);
            dirt=lerp(dirt,lerp(float3(.49,.34,.221),float3(.807,.637,.436),tone),yalu);
        }
        // Oat-coloured western meadow, mixed forest on the Yiwulü spine.
        float west=smoothstep(22350.,22680.,p.x)*(1.-smoothstep(24250.,24650.,p.x))
                  *smoothstep(29580.,29860.,-p.z)*(1.-smoothstep(31170.,31370.,-p.z));
        if(west>0.) {
            float woods=smoothstep(23316.,23730.,p.x+42.*fade);
            float grass=noise(p.xz*float2(.19,.068))*.36+tone*.64;
            float dry=smoothstep(1.28,4.61,p.y+.37*fade);
            float3 blades=lerp(float3(.283,.331,.136),float3(.876,.693,.329),grass);
            float3 litter=lerp(float3(.114,.216,.127),float3(.603,.526,.243),tone);
            float3 bed=lerp(float3(.54,.51,.349),lerp(blades,litter,woods),dry);
            turf=lerp(turf,bed,west);
            float rut=1.-smoothstep(.08,.41,abs(dist+2.38+.32*fade));
            float3 path=lerp(float3(.52,.332,.201),float3(.83,.636,.417),tone);
            dirt=lerp(dirt,path*(1.-.124*rut-.118*woods),west);
        }
        // Lower Liao. Salt blooms on pale mud; sedge grows in wet ribbons.
        float deltaWeight=dot(v.delta,float3(1,1,1));
        if(deltaWeight>0) {
            float fleck=noise(p.xz*float2(.28,.19));
            float rill=noise(p.xz*float2(.039,.12)+fleck*.47);
            float3 field=lerp(float3(.355,.347,.119),float3(.872,.724,.348),tone);
            float3 blended=field*v.delta.x;
            if(v.delta.y>0) {
                float bloom=smoothstep(.413,.694,rill*.64+tone*.36);
                float3 clay=lerp(float3(.416,.328,.23),float3(.819,.737,.584),tone);
                field=lerp(clay,float3(.907,.874,.769),bloom*.88);
                float red=smoothstep(.56,.713,noise(p.xz*.074)+.11*fade)*smoothstep(-29051.,-28937.,p.z);
                field=lerp(field,float3(.532,.151,.097),.72*red);
                blended+=field*v.delta.y;
            }
            if(v.delta.z>0) {
                float3 bog=lerp(float3(.188,.237,.11),float3(.51,.51,.245),tone);
                blended+=lerp(bog,float3(.747,.648,.282),.75*rill)*v.delta.z;
            }
            turf=turf*(1-deltaWeight)+blended;
            float rut=1.-smoothstep(.03,.36,abs(dist+2.58+.16*fade));
            float3 lane=lerp(float3(.458,.319,.193),float3(.837,.682,.45),tone)*(1.-.24*rut);
            dirt=lerp(dirt,lane,deltaWeight)+.075*v.delta.y;
        }
        // Haizhou. Willow mud, harvested strips and the drier orchard bench.
        // Feather the edge in road coordinates (haizhou.profile) to keep
        // the hillside continuous where it meets the Liaoyang and Gai roads.
        if(p.x>25950. && p.x<26900. && p.z>-29200. && p.z<-28200.) {
            float2 rel=p.xz-float2(26234.,-28960.);
            float station=dot(rel,float2(.881229,.47269));
            float offset=dot(rel,float2(-.47269,.881229));
            float weight=smoothstep(32.,130.,station)*smoothstep(37.,111.,592.35-station)
                        *smoothstep(-221.,-132.,offset)*smoothstep(0.,120.,450.-offset)
                        *smoothstep(26.,100.,station+offset*.75)
                        *smoothstep(0.,101.,540.-station-max(offset,0.)*.4);
            weight=smoothstep(.075,.58,weight);
            float dry=smoothstep(1.72,5.25,p.y+.67*fade);
            float bench=smoothstep(9.,15.,p.y+.87*fade);
            float3 bank=lerp(float3(.176,.259,.126),float3(.627,.653,.321),tone);
            float3 crop=lerp(float3(.415,.294,.147),float3(.893,.737,.347),tone);
            float furrow=sin(4.18879*(p.x-.45)+.31*fade)*.045;
            crop+=furrow*smoothstep(.37,.58,noise(floor(p.xz/float2(48.,60.))));
            float3 grove=lerp(float3(.22,.246,.124),float3(.714,.594,.328),tone);
            turf=lerp(turf,lerp(bank,lerp(crop,grove,bench),dry),weight);
            float rut=1.-smoothstep(.04,.34,abs(dist+2.59+.16*fade));
            float3 track=lerp(float3(.52,.359,.178),float3(.832,.678,.429),tone);
            dirt=lerp(dirt,track*(.89+.11*dry-.22*rut),weight);
        }
        // Qianshan. Mixed oak litter below the pine line, slate and
        // white gravel at the five fords. Fade into the Cao valley.
        if(p.x>26780. && p.x<29830. && p.z>-28700. && p.z<-26600.) {
            float spine=p.x<28018. ? -28680.+(p.x-26756.)*1.241 : -27114.-(p.x-28018.)*.24164;
            float qian=smoothstep(26780.,26945.,p.x)*(1.-smoothstep(29550.,29830.,p.x))
                      *smoothstep(-28700.,-28400.,p.z)*(1.-smoothstep(-26790.,-26600.,p.z))
                      *(1.-smoothstep(285.,500.,abs(p.z-spine)));
            float shingle=1.-smoothstep(1.75,6.7,p.y+.53*fade);
            float pine=smoothstep(10.,26.,p.y+noise(p.xz*.114)*6.);
            float leaf=smoothstep(.4,.75,noise(p.xz*.18)*.55+fade*.45);
            float3 fern=lerp(float3(.16,.232,.091),float3(.637,.625,.264),tone);
            float3 litter=lerp(fern,lerp(float3(.475,.268,.119),float3(.15,.237,.162),pine),.67*leaf);
            float3 stone=lerp(float3(.37,.371,.323),float3(.793,.764,.623),tone);
            turf=lerp(turf,lerp(litter,stone,shingle),qian);
            float rut=1.-smoothstep(.025,.29,abs(dist+2.62+.21*fade));
            float3 lane=lerp(float3(.49,.311,.157),float3(.793,.608,.371),tone);
            dirt=lerp(dirt,lerp(lane,stone,shingle*.72)*(1.-.19*rut),qian);
        }
        float3 earth=lerp(turf,dirt,edge*.94);
        float bands=sin(3*p.y+1.2*noise(p.xz*.21))*.055+.08*noise(p.xz*.67);
        float3 cliff=lerp(float3(.37,.285,.19),float3(.68,.52,.305),tone)+bands;
        cliff=lerp(cliff,lerp(float3(.22,.255,.265),float3(.64,.61,.53),tone)+bands,v.cover.w+v.hills.y);
        cliff=lerp(cliff,lerp(float3(.27,.26,.22),float3(.62,.6,.5),tone)+bands,max(yalu,max(north,max(liao,jianzhou))));
        cliff=lerp(cliff,lerp(float3(.28,.241,.193),float3(.653,.609,.492),tone)+bands,west);
        float rock=1-smoothstep(.69,.946,n.y+.06*(fade-.5));
        // For a planar 2-unit cell the corner-to-mean rise used by the
        // slope gate is |dh/dx| + |dh/dz|. Show the scree near that
        // threshold with shared vertex normals, including diagonal banks.
        float rise=(abs(n.x)+abs(n.z))/max(.1,n.y);
        float scarp=smoothstep(.41,.68,rise+.12*(fade-.5));
        rock=max(rock,scarp);
        cliff*=1.-scarp*(.12+.14*smoothstep(.36,.66,fade));
        earth=lerp(earth,cliff,rock);
        float rim=(1-smoothstep(-.46,.14,p.y+2.9*v.cover.x))*(1-edge);
        albedo=lerp(earth,float3(.32,.27,.17),rim)*(.75+grain+.13*fade);
        if(townArea<.999) {
            float bank=1.-smoothstep(1.65,4.6,p.y+.53*(fade-.5));
            soil=soilCover(p,dist,edge,rock,bank,fade,v.soil.y,v.ford,albedo);
            soil.organic*=1.-townArea;
            soil.damp*=1.-townArea;
            soil.cliff*=1.-townArea;
        }
        // The wear mask lives in world space. The same undercoat continues
        // under paving, courtyards and streets at every streaming origin.
        float paved=v.town.x+v.town.y;
        float packed=v.town.z+v.town.w;
        if(paved+packed>0) {
            float2 tile=course(p.xz);
            float2 border=min(frac(tile),1-frac(tile));
            float mortar=1-smoothstep(.014,.075,min(border.x,border.y));
            float3 stone=v.town.x*float3(.737,.702,.62)+v.town.y*float3(.565,.529,.475);
            float batch=hash(floor(tile));
            float wear=noise(p.xz*.127+fade*.58);
            stone*=.56+grain+.15*batch+.22*wear-.045*mortar*(1-thickness*.8);
            stone*=lerp(float3(.94,.98,1.04),float3(1.05,1.,.91),batch);
            float3 yard=v.town.z*float3(.588,.475,.337)+v.town.w*float3(.506,.471,.38);
            yard*=(.79+grain)*(.69+noise(p.xz*.17)*.35+noise(p.xz*3)*.21);
            float weight=saturate(paved+packed);
            float opacity=layerCoverage(weight,fade);
            albedo=lerp(albedo,(stone+yard)/max(.00001,weight),opacity);
        }
        if(v.ford>0.) {
            // Submerged ruts and pale cobbles under the shallow current.
            float streak=noise(p.xz*float2(.74,3.8)+float2(0.,centre.z*.33));
            float wash=smoothstep(.02,.79,v.ford+.34*(fade-.53));
            float3 shoal=lerp(float3(.21,.341,.262),float3(.29,.525,.458),streak);
            shoal+=.32*smoothstep(.73,.92,streak)*wash;
            albedo=lerp(albedo*(1.-.16*v.ford),shoal, .79*wash);
        }
    } else if(mat==64) {
        // Weather along the dip of the exposed bed, not the screen-space
        // triangle edges. The joint darkens in recesses and breaks up in soil.
        float wash=noise(p.xz*.39)+.31*noise(uv*1.16);
        float bed=p.y+.127*p.x+.71*wash+.23*noise(uv*2.63);
        float joint=abs(frac(.59*bed+.54*noise(uv*.18))-.5);
        float groove=(1.-smoothstep(.012,.061,joint))*(1.-thickness)*smoothstep(.3,.72,wash);
        albedo*=.56+.34*wash+.86*grain+.037*sin(4.2*bed)-.25*groove;
        float turf=smoothstep(.62,.92,wash)*smoothstep(.34,.95,n.y);
        albedo=lerp(albedo,float3(.31,.276,.159)*(.9+grain),turf*.82);
        soil.cliff=1.;
        soil.gravel=.26*turf;
    } else if(mat==1 || mat==3) {
        float2 brick=abs(n.y)>.55?float2(1.28,2.54):float2(2.52,6.35);
        float2 tile=uv*(mat==1?brick:float2(.31,4.65));
        tile.x+=.5*(floor(tile.y)%2);
        float2 border=min(frac(tile),1-frac(tile));
        float mortar=1-smoothstep(.014,.075,min(border.x,border.y));
        albedo*=.76+grain+.055*hash(floor(tile))-.074*mortar*(1-thickness*.8);
    } else if(mat==2) {
        float2 s = abs(n.z)>abs(n.x)?p.xz:p.zx;
        float2 tile=s*float2(3.76,2.84);
        float curl=cos(tile.x*6.283);
        float lap=smoothstep(.74,1.,frac(tile.y));
        float ridge=smoothstep(.35,1.,curl);
        float age=.67+.27*grain+.15*hash(floor(tile));
        albedo*=age+(.28*ridge-.27*lap+.13*sin(tile.x*6.283))*(1.-thickness);
        float offset=(1.-thickness)*sin(tile.x*6.283)*.28;
        n=normalize(n+(abs(n.z)>abs(n.x)?float3(offset,0,0):float3(0,0,offset)));
    } else if(mat==7) {
        float straw=hash(floor(float2(14.*p.x,1.63*p.z)));
        albedo*=.68+grain+.28*straw;
    } else if(mat==8) {
        float d=v.c.r*51.;
        float swell=noise(p.xz*float2(.26,.62)+centre.z*.10);
        float cap=.5+.5*sin(1.6*d+4.1*swell-centre.z*1.12);
        float froth=smoothstep(.72,.98,cap)*saturate(1.-d*.09)*(.4+.6*noise(p.xz*2.));
        float3 sea=lerp(float3(.305,.60,.57),float3(.09,.312,.401),smoothstep(0.,34.,d+4.*swell));
        float streak=smoothstep(.71,.93,noise(p.xz*float2(.55,3.2)+centre.z*.22));
        albedo=lerp(sea*(.86+.27*swell),float3(.87,.936,.863),saturate(froth+.44*streak));
    } else if(mat==4) {
        float ripples=noise(p.xz*float2(.7,3)+centre.z*.22);
        albedo=lerp(float3(.092,.163,.146),float3(.194,.267,.249),ripples);
        if(p.x>27800. && p.x<31500. && p.z>-30200. && p.z<-26200.)
            albedo=lerp(float3(.093,.271,.256),float3(.226,.461,.381),noise(p.xz*.07+centre.z*.04));
        albedo=lerp(albedo,float3(.54,.60,.59),smoothstep(.724,.968,ripples)*.13);
    } else {
        albedo*=.79+grain;
        if(mat==5 || mat==6) albedo*=(.69+noise(uv*.17)*.35+noise(uv*3)*.21);
    }
    // Weathered timber, plaster, tile, rock, cedar, forest floor, linen,
    // hide, iron, slate, mossy brick, leaves, jacquard. Keep the original
    // regional pigments and wet masks. Don't texture water or emissives.
    bool paleStone=mat==0 && (all(abs(v.c.rgb*255.-float3(182,174,156))<.51)
                             || all(abs(v.c.rgb*255.-float3(133,132,124))<.51));
    bool plaster=!paleStone && mat==0 && v.c.r>.43 && v.c.b>.36;
    float sheet=mat==32 || paleStone?3.:mat==9?(pavedArea>.48?9.:3.):
                mat==1?(abs(n.y)>.55?9.:10.):mat==2?2.:
                mat==33?4.:mat==34?11.:mat==5 || mat==6?5.:mat==31?6.:mat==7?5.:plaster?1.:0.;
    float2 sampleUV=mat==2 ? (abs(n.z)>abs(n.x)?p.xz:p.zx) : uv;
    float2 period=sheet==9.?3.6:sheet==10.?2.87:sheet==4.?1.21:sheet==11.?.86:
                  sheet==2.?2.66:sheet==0.?float2(1.41,2.37):2.92;
    if(abs(n.y)<.55)sampleUV.y=-sampleUV.y;
    if(mat==35)sampleUV=sampleUV.yx;
    if(mat==36){sheet=1.;period=.86;}
    if(mat==37){sheet=8.;period=1.22;}
    if(mat==38){sheet=6.;period=.78;}
    if(fabric){sampleUV=uv;period=1.13;}
    bool mapped=mat!=4 && mat!=8 && mat!=30;
    float3 geoN=n, detailRGB=1.;
    float roughness;
    [branch] if(mat==9 || mat==64) {
        [branch] if(pavedArea>.48) {
            roughness=groundGrain(9.,p.xz,period.x,du,dv,v.p,detailRGB,n);
            // Use a separate, finer mineral sample on fresh edges and
            // exposed aggregate. The filled bed must not inherit slate seams.
            float broken=smoothstep(.16,.53,hit.depth);
            [branch] if(broken>.001) {
                float3 dust=1.,crumb=geoN;
                float4 c,h;
                groundSample(float2(7,53),p.xz/.82,3.,du/.82,dv/.82,c,h);
                applyGrain(c,h,du/.82,dv/.82,v.p,.73,.89,.32,dust,crumb);
                detailRGB=lerp(detailRGB,dust,broken);
                n=normalize(lerp(n,crumb,broken));
            }
        }
        else roughness=wildGrain(soil,p,v.p,detailRGB,n);
    } else {
        roughness=microSurface(sheet,sampleUV/period,v.p,
                         !mapped?0:mat==36?.065:mat==37?.25:sheet==9.?.39:plaster?.23:sheet==0.?.46:.57,
                         !mapped?0:mat==36?.17:plaster?.46:sheet==0.?.59:.69,sheet==2.?.08:.34,detailRGB,n);
    }
    // Preserve the material's dry response even on unusually dark, smooth
    // scan tiles. Orientation and macro wear are based on the geometric plane.
    roughness=sheet==9.?.61+.62*(roughness-.125):sheet==0.?.63+.62*(roughness-.51):
              sheet==10.?.81+.46*(roughness-.98):sheet==11.?.63+.66*(roughness-.69):roughness;
    // Damp recesses, upward lips and exposed broken faces weather differently.
    // Keep the moss anchored as the camera, rain and sun move.
    float moss=0;
    if(mat==32 || mat==33 || mat==1 || plaster){
        float2 run=uv*float2(1.54,.92);
        float wetBand=1.-smoothstep(.23,1.32,p.y+.17*noise(run*3.));
        float colony=.53*noise(run)+.27*noise(run*3.31)+.2*noise(run*10.);
        float lip=saturate(n.y*.66+.31);
        float age=mat==32?.24:mat==33?.12:.0;
        moss=smoothstep(.65,.84,colony+.31*wetBand+age+.15*lip-.14);
        float pore=noise(uv*36.);
        albedo=lerp(albedo,float3(.195,.221,.111)*(.74+.46*pore+.43*lip),moss*.89);
        roughness=lerp(roughness,.924,moss);
    }
    if(mat==35 || mat==3 || mat==0 && !plaster && !paleStone){
        float2 timber=mat==35?uv.yx:uv;
        float split=noise(timber*float2(6.,.62));
        float fibre=noise(timber*float2(59.,2.6)+split*2.3);
        float flake=smoothstep(.46,.74,split*.73+.27*fibre);
        float crack=smoothstep(.67,.89,fibre)*smoothstep(.31,.76,split);
        float3 faded=float3(.354,.269,.201)*(.54+.59*fibre);
        albedo=lerp(albedo,faded,flake*.44)*(1.-.49*crack);
    }
    [branch] if(fabric){
        albedo=clothPattern(v.c.rgb,v.blade,round(v.battle),style);
        roughness=.84+.27*(roughness-.81);
    }
    if(mat==34 && v.blade.x>=0){
        float tip=v.blade.x,side=abs(v.blade.y);
        float veins=.5+.5*cos(74.*tip-7.*side+2.*grain);
        float midrib=1.-smoothstep(.02,.146,side);
        float aging=noise(p.xz*.58+p.y*.28);
        float edgeDry=smoothstep(.71,1.,max(tip,side))*smoothstep(.45,.69,aging);
        albedo*=.71+.41*tip+.21*aging+(.11*veins+.31*midrib)*(1.-thickness);
        albedo=lerp(albedo,float3(.53,.323,.112),.43*edgeDry);
    }
    if(mat==36 || mat==37){
        albedo*=.78+.22*noise(uv*4.);
        roughness=mat==36?.25+.26*(roughness-.87):.38+.78*(roughness-.42);
    }
    float3 view=normalize(-v.p);
    float radius=length(p.xz-centre.xy);
    float wetness=centre.w < -20. ? 0. : sky.a;
    // Anchor the broken light and damp patches to the landscape. Keep the
    // authored composition of the original stills, taken at wind time 12.
    float cloud=noise(p.xz*.059+float2(.684,-.192));
    float stain=noise(uv*.36+noise(uv*1.2)*.46);
    float grit=noise(uv*10.)-.5;
    float water=mat==4 || mat==8 ? 1. : 0.;
    float paving=mat==1 ? 1. : saturate(v.town.x+v.town.y);
    float pool=smoothstep(.35,.63,stain+.17*(cloud-.5)+.08*grit);
    float wet=max(water,wetness*lerp(.16,.99,pool)*saturate(geoN.y+.18));
    if(mat==9 || mat==64) {
        wet=max(wet,soil.damp*(.53+.47*wetness));
        float rubble=soil.gravel*(1.-townArea)*smoothstep(.68,.97,geoN.y);
        [branch] if(rubble>.005) shingle(p.xz,rubble,thickness*.2,grit,albedo,n);
    }
    wet*=lerp(1.23-.52*roughness,1.,water);
    float nl=saturate(dot(geoN,L));
    // Thin, upright cloth presents a steep depth gradient to the 3x3 PCF.
    float shade=visibility(fabric?p+.169*L:p,nl)*(1.-hit.shadow);
    // Bleached wood, faded lacquer and a dark tideline at the base of the walls.
    float stone=paving*(1.-water);
    albedo*=lerp(1.,float3(.64,.72,.79),stone);
    float fissure=0.;
    if(stone>.015) {
        float2 slab=mat==9?course(p.xz):uv*(abs(geoN.y)<=.55?float2(2.52,6.35):float2(1.28,2.54));
        slab+=.037*float2(grit,noise(uv*7.5)-.5)*(1.-thickness);
        if(mat!=9)slab.x+=frac(floor(slab.y)*.5);
        float2 joint=min(frac(slab),1.-frac(slab));
        float seam=min(joint.x,joint.y);
        float split=noise(uv*2.1)+.16*grit;
        float loss=(1.-smoothstep(.006,.039+.079*saturate(split-.49),seam))*(1.-.61*thickness);
        float fracture=1.-smoothstep(.0,.036,abs(split-.39));
        // Drop the bed between stones. Paired bevels turn the normals
        // away from the high point and catch broken edges in grazing light.
        float2 slope=(1.-smoothstep(.011,.064,joint))*sign(.5-frac(slab));
        float3 grad=abs(geoN.y)>.55?float3(slope.x,0,slope.y):
                    abs(geoN.x)>.7?float3(0,slope.y,slope.x):float3(slope,0);
        n=normalize(n-grad*stone*(.19+.12*split)*(1.-thickness));
        fissure=stone*saturate(loss+.37*fracture);
        float age=smoothstep(.35,.74,noise(p.xz*.186+.6*stain));
        float wear=.218*loss+.19*fracture*age+.22*age+.19*grit;
        albedo*=1.-stone*(wear-.087*hash(floor(slab)));
        float pores=noise(uv*35.)-.5;
        float lamina=noise(uv*float2(4.,19.)+stain*3.);
        float fleck=smoothstep(.63,.93,lamina+pores*.47);
        float detail=stone*(1.-thickness);
        albedo*=1.+detail*(.33*pores+.23*grit+.26*fleck);
        wet*=saturate(1.-wear*.69+detail*(.34*pores-.18*fleck));
    }
    [branch] if(mat==9 && townArea>.001) {
        float ash=0.;
        if(v.battle>0.) {
            float burn=noise(uv*.57+stain*.63)*.65+.35*noise(uv*3.11);
            ash=smoothstep(.33,.97,v.battle+.61*(burn-.5)+grit*.17);
            albedo*=lerp(float3(1,1,1),float3(.54,.461,.416),ash);
            roughness=lerp(roughness,.87,ash);
        }
        [branch] if(paving>.01) {
            float raw=smoothstep(.14,.46,hit.depth);
            float split=hairline(uv,v.battle,stain,grit,thickness,n)*paving*(1.-raw);
            float3 fresh=lerp(float3(.264,.28,.32),float3(.546,.516,.473),stain);
            float3 base=lerp(float3(.235,.149,.082),float3(.48,.38,.257),stain);
            float3 broken=lerp(fresh,base,hit.soil)*(.96-.31*ash+.18*grit);
            // Sample the exposed edge in a vertical plane to limit stretching.
            float side=smoothstep(.82,2.37,length(hit.slope));
            float h=hit.depth*slabDepth;
            float cut=noise(float2(uv.x+uv.y,h)*float2(31.,56.));
            broken*=1.+side*.43*(cut-.5);
            detailRGB=lerp(detailRGB,float3(1,1,1),.79*side);
            albedo=lerp(albedo,broken,raw);
            albedo*=max(.21,1.+.85*hit.tint)*(1.-.58*split);
            n=normalize(n+float3(hit.slope.x,0.,hit.slope.y));
            roughness=lerp(roughness,.72+.19*hit.soil,raw);
            fissure=saturate(fissure*(1.-raw)+.69*split+.25*side);
            wet=lerp(wet,wetness*(.49+.4*stain),raw);
        }
    }
    if(mat==0 || mat==1 || mat==3) {
        float drip=noise(uv*float2(4.1,.47))*noise(uv*float2(1.7,.43));
        albedo*=.76+.28*stain+.18*grit-.25*drip;
        albedo*=1.-.31*(1.-smoothstep(0.,1.9,p.y+stain-.48))*(1.-abs(n.y));
    }
    if(mat==3 || (mat==0 && v.c.r>v.c.g*1.17 && v.c.r<.55)) {
        float2 board=abs(geoN.y)>.55?uv.yx:uv;
        float knot=noise(board*float2(7.,1.6));
        float fibre=noise(board*float2(41.,3.2)+float2(2.6*knot,0));
        float patina=smoothstep(.56,.82,knot+.29*grit)*smoothstep(.22,.58,stain);
        albedo*=1.+(.33*(fibre-.5)+.17*(knot-.5))*(1.-thickness);
        albedo=lerp(albedo,float3(.36,.24,.15),patina*.62);
    }
    if(mat==0 && abs(geoN.y)<.35 && v.c.r>.43 && v.c.b>.36) {
        float lime=noise(uv*float2(1.34,.51)+grit*.079);
        float chip=smoothstep(.49,.6,1.-lime+.21*grit);
        float tide=1.-smoothstep(.18,1.53,p.y+grit*.29-.16*chip);
        float dust=noise(uv*52.)-.5;
        albedo*=1.-.27*tide-.13*chip+.08*grit+.22*dust*(1.-thickness);
    }
    if(mat==2) {
        float seam=smoothstep(.4,.68,stain+grit*.32);
        albedo*=.77+seam*.22;
        wet=max(wet,.46*wetness);
    }
    float red=saturate((albedo.r-max(albedo.g,albedo.b))*2.7);
    float chroma=.4+.34*red+.15*water+(mat==34?.31:0.)+.28*moss;
    if(mat==9)chroma+=.19*(1.-townArea);
    if(fabric)chroma=.84;
    float3 pigment=fromSRGB(lerp(luma(albedo).xxx,albedo,saturate(chroma)))*detailRGB;
    // Water in the pores darkens the base. A continuous layer levels the
    // normal and lowers roughness. Break up the sky in the broad puddles.
    wet=saturate(wet*(1.-.74*moss)*(1.-.56*fissure));
    float filmCover=max(water,smoothstep(.12,.77,wet));
    float2 wave=float2(grit,noise(uv*6.4+19.)-.5);
    n=normalize(lerp(n,geoN,.49*filmCover)+float3(wave.x,0,wave.y)*filmCover*(.085-.033*water));
    roughness=lerp(roughness,.182+.048*grit,.81*filmCover);
    if(water>0.)roughness=.155+.063*abs(grit);
    float2 toFeet=p.xz-centre.xy;
    float occlusion=.61*exp(-dot(toFeet,toFeet)*2.14)*saturate(1.-abs(p.y-centre.w));
    Surface s;
    s.metal=0.;
    if(mat==37){
        float tarnish=smoothstep(.46,.78,stain+.18*grit);
        s.metal=.94-.63*tarnish;
        pigment=lerp(float3(.57,.30,.10)*detailRGB,float3(.063,.071,.042),tarnish);
        roughness+=.23*tarnish;
    }
    s.base=clamp(pigment*(1.-.32*wet*(1.-water)),.0004,.98);
    s.ao=saturate((1.-occlusion)*(.87+.13*stain)*(1.-.53*fissure)*(1.-hit.ao));
    s.sheen=mat==31?.47:0.;
    s.f0=lerp(mat==34?.028:.04,.021,filmCover);
    s.rough=filterRoughness(n,clamp(roughness,.145,.99));
    float lightwell=lerp(.32,1.,smoothstep(.28,.74,cloud));
    float response;
    float skyMask=(.49+.51*shade)*(.82+.18*stain);
    p.y-=hit.depth*slabDepth;
    float3 color=shadePBR(s,n,view,p,shade*lightwell,skyMask,response);
    if(fabric)color+=s.base*(.055+.29*saturate(dot(-n,L)))*(.4+.6*shade);
    if(mat==34) {
        float through=saturate(dot(-view,L));
        float bladeLight=v.blade.x<0?.61:.33+.77*v.blade.x;
        float3 transmitted=s.base*float3(1.13,1.09,.71)*(.15+.63*through);
        color+=transmitted*(.36+.64*shade)*bladeLight;
    }
    // Faint transmitted light behind paper lattice. The two paper
    // swatches are separate from the timber, so the muntins stay dark.
    if((mat==0 || mat==38) && (all(abs(v.c.rgb*255.-float3(191,137,83))<.51)
                || all(abs(v.c.rgb*255.-float3(137,114,87))<.51))) {
        float glow=smoothstep(.15,.85,noise(uv*.438+.2*grit));
        float shadow=smoothstep(.32,.72,noise(uv*float2(.97,.373)+noise(uv*3.)*.118));
        float transmission=lerp(.46,1.05,shadow)*(.93+.12*noise(uv*43.));
        color+=float3(.171,.061,.017)*(.28+.72*glow)*(1.+.18*grit)*transmission;
    }
    if(mat==30) {
        float ribs=.79+.21*smoothstep(-.95,-.52,cos(p.y*93.));
        float facing=saturate(dot(n,view));
        float flame=pow(facing,3.)*(1.-.8*abs(n.y));
        float3 paper=v.c.g>.63?float3(1.53,.911,.374):float3(1.36,.39,.091);
        color=(paper*paper*(.51+1.13*flame)+float3(.68,.43,.12)*flame*flame)
              *ribs*(.91+.07*sin(centre.z*3.+p.x*4.)+.18*grit);
    }
    // Low mist sits in the valleys. Fade distant silhouettes smoothly
    // into the same sky as the clear colour, even when walking between tiles.
    float height=saturate(.72-(p.y-centre.w)*.041);
    float drift=noise(p.xz*.084+float2(.852,.312));
    float air=saturate(radius*.0089*sun.a*(.69+height*.56))*smoothstep(1.,17.,radius);
    float haze=saturate(air*(.57+.68*drift)+smoothstep(42.,82.,radius)*.54);
    float bank=smoothstep(.49,.85,drift)*height*wetness;
    haze=saturate(haze+bank*.195*smoothstep(2.,20.,radius));
    float groundFog=saturate((centre.w+3.5-p.y)*.24)*smoothstep(10.,47.,radius);
    if(centre.w < -20.) {
        // Cutaway interiors use a separate, below-tide floor. Mist in
        // unlit passages absorbs light instead of revealing an outdoor sky.
        color+=s.base*float3(.115,.173,.225)*(.84+.31*drift);
        color=lerp(color,float3(.004,.007,.011),smoothstep(11.,39.,radius)*.96);
    } else color=lerp(color,fog.rgb*(.87+.14*drift),min(.96,haze+.08*groundFog));
    if(diffuse.z==6.) color=(1.-hit.depth).xxx;
    return writeSurface(color,p,n,s,mat==30?0.:response*(1.-haze));
}

struct Quad { float4 p:SV_Position; float2 uv:TEXCOORD0; };
Quad Panel(uint id:SV_VertexID) {
    Quad v;
    v.uv=float2((id<<1)&2,id&2);
    v.p=float4(v.uv*float2(2,-2)+float2(-1,1),0,1);
    return v;
}
float4 Ink(Quad q):SV_Target { return ui.Sample(linearS,q.uv); }
cbuffer TitleConstants : register(b1) { float4 opacity; };
float4 Inscription(Quad q):SV_Target {
    float4 c=ui.Sample(linearS,q.uv);
    return float4(c.rgb,c.a*opacity.x);
}

// Low-frequency glare, contact shadows, film response and peripheral falloff.
// Read scene colour before UI compositing. Alpha is eye distance, not opacity.
Texture2D<float4> film:register(t4);
Texture2D<float4> materialBuffer:register(t9);
// Use the same normal and perceptual roughness as direct illumination.
// Replace a fraction of the analytical probe only if a visible hit exists.
float3 sceneReflection(float2 uv,float depth,float3 base,float4 packed) {
    float rough=packed.z;
    float trust=1.-smoothstep(.28,.56,rough);
    if(depth<=0 || depth>44. || trust<=0. || packed.w<.012)return base;
    float2 ndc=(uv-.5)*float2(2,-2);
    float3 x=mul(float4(1,0,0,0),transpose(wvp)).xyz;
    float3 y=mul(float4(0,1,0,0),transpose(wvp)).xyz;
    float3 z=mul(float4(0,0,0,1),transpose(wvp)).xyz;
    float3 ray=normalize(z+x*ndc.x/dot(x,x)+y*ndc.y/dot(y,y));
    float3 n=octDecode(packed.xy);
    float3 local=ray*depth+n*max(.021,depth*.002);
    float3 bounce=reflect(ray,n);
    float travel=.031;
    float previousGap=-1.;
    [loop] for(int j=0;j<16;j++) {
        float last=travel;
        travel=travel*1.32+.051;
        float3 target=local+travel*bounce;
        float divisor=dot(z,target);
        if(divisor<.13)break;
        float2 pos=float2(dot(x,target),dot(y,target))/divisor*float2(.5,-.5)+.5;
        if(any(pos<.002)||any(pos>.998))break;
        float4 hit=film.Load(int3(pos/diffuse.xy,0));
        float gap=length(target)-hit.w;
        if(hit.w>0. && gap>0. && previousGap<=0. && abs(hit.w-depth)>.024) {
            // Refine the crossing before applying the thickness rejection.
            float hi=travel;
            [unroll] for(int k=0;k<4;k++) {
                float t=(hi+last)*.5;
                float3 r=local+t*bounce;
                float2 u=float2(dot(x,r),dot(y,r))/max(.05,dot(z,r))*float2(.5,-.5)+.5;
                float4 tap=film.Load(int3(u/diffuse.xy,0));
                float dz=length(r)-tap.w;
                if(tap.w>0 && dz>0) {hi=t; pos=u; hit=tap; gap=dz;}
                else last=t;
            }
            float2 edge=min(pos,1.-pos);
            float confidence=saturate(min(edge.x,edge.y)*14.)*saturate(1.-travel*.045);
            confidence*=1.-smoothstep(.048,.105+travel*.068,gap);
            float2 radius=diffuse.xy*min(6.,rough*rough*travel*25.);
            float3 blur=0;
            [unroll] for(int i=0;i<4;i++) {
                float2 dir=float2((i&1)?1.:-1.,(i&2)?1.:-1.);
                float4 tap=film.SampleLevel(linearS,pos+radius*dir,0);
                blur+=abs(tap.w-hit.w)<.26+travel*.16?tap.rgb:hit.rgb;
            }
            float3 sampleColor=lerp(hit.rgb,.25*blur,.77);
            float3 delta=sampleColor-reflectedRadiance(bounce,rough,absolutePoint(local));
            return base+max(-.47*base,delta*packed.w*confidence*trust*.63);
        }
        previousGap=hit.w<=0.?-1.:gap;
    }
    return base;
}

float precipitation(float2 p,float time) {
    // Slightly different speeds on two depths prevent a scrolling grid.
    p.x+=.21*p.y;
    p.y-=time*287.;
    float2 cell=floor(p/float2(38,65));
    float2 q=frac(p/float2(38,65));
    float chance=hash(cell);
    float2 drop=(q-.17-.65*float2(hash(cell+23.),hash(cell+7.)))*float2(38,65);
    return smoothstep(.63,.96,chance)*saturate(1.-abs(drop.x))*saturate(1.-abs(drop.y)*.12);
}
// Estimate the tangent from a diagonal luminance stencil. Only blend along
// high-contrast edges. Keep the original centre depth for the reflection test.
float3 filterEdges(float2 uv,float3 source) {
    float2 d=diffuse.xy;
    float nw=luma(film.SampleLevel(linearS,uv-d,0).rgb);
    float se=luma(film.SampleLevel(linearS,uv+d,0).rgb);
    float ne=luma(film.SampleLevel(linearS,uv+float2(d.x,-d.y),0).rgb);
    float sw=luma(film.SampleLevel(linearS,uv+float2(-d.x,d.y),0).rgb);
    float mid=luma(source);
    float lo=min(mid,min(min(nw,se),min(ne,sw)));
    float hi=max(mid,max(max(nw,se),max(ne,sw)));
    if (hi-lo<max(.019,.19*hi)) return source;
    float2 dir=float2(sw+se-nw-ne,nw+sw-ne-se);
    float damp=.008+.036*(nw+ne+sw+se);
    dir=clamp(dir/(damp+min(abs(dir.x),abs(dir.y))),-5.,5.)*d;
    float3 inner=.5*(film.SampleLevel(linearS,uv+dir/6.,0).rgb+
                      film.SampleLevel(linearS,uv-dir/6.,0).rgb);
    float3 outer=.5*inner+.25*(film.SampleLevel(linearS,uv+.5*dir,0).rgb+
                                film.SampleLevel(linearS,uv-.5*dir,0).rgb);
    float check=luma(outer);
    return lerp(source,(check<lo||check>hi)?inner:outer,.80);
}

float4 Develop(Quad q):SV_Target {
    float4 c=film.Load(int3(q.p.xy,0));
    if(diffuse.z>.5)return float4(c.rgb,1.);
    c.rgb=filterEdges(q.uv,c.rgb);
    c.rgb=sceneReflection(q.uv,c.w,c.rgb,materialBuffer.Load(int3(q.p.xy,0)));
    float2 pixel=diffuse.xy;
    float3 glare=0;
    float obscured=0;
    [unroll] for(int i=0;i<8;i++) {
        float t=i*.78539816;
        float2 direction=float2(cos(t),sin(t));
        float4 tap=film.Load(int3(clamp(q.p.xy+direction*3.3,0,1./pixel-1.),0));
        float dz=tap.w>0?c.w-tap.w:0.;
        obscured+=smoothstep(.13,.54,dz)*(1.-smoothstep(1.3,3.5,dz));
        glare+=min(3.,max(tap.rgb-.94,0.));
        float3 farTap=film.SampleLevel(linearS,q.uv+direction*pixel*8.5,0).rgb;
        glare+=.52*min(3.,max(farTap-.94,0.));
    }
    float3 color=c.rgb*(1.-obscured*.051*saturate(1.33-c.w*.018))+glare*.031;
    float rainAmount=centre.w < -20. ? 0. : ground.w;
    if (rainAmount>0.) {
        float rain=precipitation(q.p.xy,centre.z)+precipitation(q.p.xy*.743+3.,centre.z*1.27);
        color+=rainAmount*rain*.044;
    }
    float2 edge=(q.uv-.5)*2.;
    // Preserve paper-light details at the rim of the frame.
    float corners=smoothstep(.21,1.93,dot(edge,edge));
    color*=1.-.29*corners;
    float grey=luma(color);
    color=lerp(grey.xxx,color,.88+.11*saturate(grey*3.));
    color*=lerp(float3(.86,.935,1.),float3(1.02,1.,.98),smoothstep(.026,.26,grey));
    // Resolve the FP16 radiance once. The swap chain is BGRA8 UNORM.
    color=color*(1.65*color+.165)/(color*(1.65*color+.64)+.23);
    color=toSRGB(color+float3(.00065,.0011,.0018));
    color+=(hash(floor(q.p.xy))-.5)/255.;
    return float4(saturate(color),1.);
}

#include "probe.hlsli"
