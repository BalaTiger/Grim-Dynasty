"""python -m ming.lookbook. Native D3D screenshots, no offline colour changes."""
from PIL import Image
from .capture import capture, out


def overview(gallery):
    sheet=Image.new('RGB',(1928,1160),(17,20,23))
    for index,name in enumerate(('京师','苏州府','宁远','嘉峪关')):
        with Image.open(gallery/(name+'.png')) as frame:
            frame.thumbnail((960,576), Image.Resampling.LANCZOS)
            sheet.paste(frame,(index%2*968,index//2*584))
    sheet.save(gallery/'四地.png')


def shoot():
    gallery=out/'late_ming'
    gallery.mkdir(exist_ok=True)
    for place,angle,armor in [('苏州竹岸',1.27,'000000'),('苏州民居檐下',-.22,'000000'),('京师配殿门前',2.87,'111111'),
                              ('京师',.31,'000000')]:
        frame=capture(place,MING_ARMOR=armor,MING_DETAIL=angle,MING_STREET=1,MING_STRIDE=None)
        frame.save(gallery/(('金水桥' if place=='京师' else place)+'.png'))
        print(place,'street',flush=True)
    for place in ('京师','苏州府','宁远','嘉峪关'):
        frame=capture(place,MING_ARMOR='000000',MING_DETAIL=None,MING_STRIDE=None)
        frame.save(gallery/(place+'.png'))
        print(place,flush=True)
    overview(gallery)
    for title,views in (
        ('行装', [('苏州府','000000',-.50,None),('宁远','111111',.74,None),
                 ('京师','220000',-.56,None)]),
        ('背面与跑姿', [('京师','000000',2.72,None),('苏州府','000000',.79,5),
                     ('宁远','021101',-.53,5)])):
        sheet=None
        for index,(place,armor,angle,stride) in enumerate(views):
            frame=capture(place,MING_ARMOR=armor,MING_DETAIL=angle,MING_STREET=None,MING_STRIDE=stride)
            x=frame.width//2
            portrait=frame.crop((x-300,0,x+300,frame.height))
            if sheet is None:
                sheet=Image.new('RGB',(1824,frame.height),(17,20,23))
            sheet.paste(portrait,(index*612,0))
        sheet.save(gallery/(title+'.png'))
        print(title,flush=True)


if __name__=='__main__':
    shoot()
