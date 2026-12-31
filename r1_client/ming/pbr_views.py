"""Capture the actual F8 channels of the D3D renderer on one stationary pose."""
from PIL import Image
from .capture import capture,out


def shoot():
    gallery=out/'late_ming'
    gallery.mkdir(exist_ok=True)
    # Column order matches the F8 cycle. A neutral gap preserves edge pixels.
    sheet=Image.new('RGB',(6*444-8,645),(20,22,24))
    for mode in range(6):
        frame=capture('宁远',MING_ARMOR='111111',MING_DETAIL=.74,
                      MING_STREET=None,MING_STRIDE=None,MING_PBR_VIEW=mode)
        frame=frame.crop((462,42,898,687))
        if mode in (2,3,5):
            r,g,b=frame.split()
            assert r.tobytes()==g.tobytes()==b.tobytes()
            assert r.getextrema()[1]-r.getextrema()[0]>80
        sheet.paste(frame,(mode*444,0))
        print('PBR view',mode,frame.getextrema(),flush=True)
    sheet.save(gallery/'PBR材质通道.png')


if __name__=='__main__':
    shoot()
