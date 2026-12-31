"""Survey the same height samples that the player walks on."""
from functools import lru_cache
from PIL import Image, ImageDraw
from . import jingtong as j

@lru_cache(1)
def relief():
    # Half-resolution colour ramp, contour lines and northwest hill shading.
    im=Image.new('RGBA',(321,157))
    px=im.load()
    levels=[(-5,(94,143,132)),(0,(170,184,134)),(6,(190,183,127)),
            (12,(174,157,102)),(18,(159,128,84)),(26,(169,132,93)),(35,(206,178,127))]
    for a in range(24,298):
        for b in range(1,156):
            x,z=2*a,2*b-157
            opacity=j.weight(x,z)
            if opacity<=0:continue
            h=j.elevation(x,z)
            dx=(j.elevation(x+2,z)-j.elevation(x-2,z))*.25
            dz=(j.elevation(x,z+2)-j.elevation(x,z-2))*.25
            light=.93+.31*(dx+dz+.25)/(1+dx*dx+dz*dz)**.5
            if h//4!=(h-dx*.6-dz*.6)//4:light*=.94
            for (p,c),(q,d) in zip(levels,levels[1:]):
                if h<q:break
            t=max(0,min(1,(h-p)/(q-p)))
            color=tuple(max(0,min(255,round((u+t*(v-u))*light))) for u,v in zip(c,d))
            px[a,b]=(*color,round(224*opacity))
    return im

def survey(im,point,scale):
    if scale<.27:return
    left,top=point(j.X,j.Z-157)
    w,h=round(642*scale),round(314*scale)
    if left+w<0 or left>im.width or top+h<0 or top>im.height:return
    bg=relief().resize((w,h),Image.Resampling.BICUBIC)
    im.paste(bg,(left,top),bg)
    def at(x,z):return point(j.X+x,j.Z+z)
    d=ImageDraw.Draw(im)
    channel=[]
    for sign in (-1,1):
        for z in range(-148,149,2):
            v=z*sign
            x,r=j.stream(v)
            channel.append(at(x+sign*r*j.smooth((152-abs(v))/16),v))
    d.polygon(channel,fill='#588b85',outline='#386661')
    for i,line in reversed(list(enumerate(j.ROUTES))):
        pts=[at(x,z) for x,z,_ in line]
        if i==0:pts=[at(0,0)]+pts+[at(640,8)]
        width=max(2,round(scale*(5 if not i else 3)))
        d.line(pts,fill='#825632' if not i else '#685b36',width=width+2,joint='curve')
        d.line(pts,fill='#ffda86' if not i else '#f6ebc8',width=width,joint='curve')
    for z in j.BRIDGES:
        d.line((at(432,z),at(464,z)),fill='#513923',width=max(4,round(8*scale)))
        for x in range(433,464,3):
            d.line((at(x,z-3),at(x,z+3)),fill='#e1be86',width=max(1,round(scale)))
    for a in (-1,1):
        d.line((at(320+3*a,-30),at(320+3*a,30)),fill='#533f31',width=max(1,round(2*scale)))
    if scale>1.2:
        from .atlas import label
        for x,z,txt in ((126,-77,'古槐坡'),(365,64,'南堤纤道'),(447,-67,'河汊'),
                        (386,7,'水碾沟'),(451,-50,'北木桥'),(473,79,'南堤桥')):
            label(d,*at(x,z),txt,17,'#284d42','book','mm','#f2dfae')
