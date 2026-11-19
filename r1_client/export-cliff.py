import struct, os, math
# Paths are resolved relative to this file, and the extracted game data is looked up through
# the R1_SOURCE environment variable when it is set. The extracted meshes and animations are
# not part of this repository: they come from the shipped game files and are produced by the
# extraction steps described in docs/reverse-client. Point R1_SOURCE at that directory.
BASE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.environ.get('R1_SOURCE', BASE)
p=os.path.join(BASE,'assets','mesh','cliff03.msh')
d=open(p,'rb').read()
mn=struct.unpack_from('<3f',d,28); mx=struct.unpack_from('<3f',d,40)
vstart=80; nv=694; s=56
t5=39012
pl=struct.unpack_from('<I',d,t5+4)[0]
faces=struct.unpack_from('<I',d,t5+8)[0]
seg=d[t5+8:t5+8+pl]
idx=struct.unpack_from('<%dH'%(faces*3),seg,0)

# 顶点: 位置在 +12, 法线在 +0
verts=[]
for i in range(nv):
    o=vstart+i*s
    nx,ny,nz=struct.unpack_from('<3f',d,o+0)
    px,py,pz=struct.unpack_from('<3f',d,o+12)
    u,v=struct.unpack_from('<2f',d,o+48)
    verts.append((px,py,pz,nx,ny,nz,u,v))
print("顶点 %d, 面 %d" % (len(verts),faces))
print("位置范围 x[%.2f,%.2f] y[%.2f,%.2f] z[%.2f,%.2f]" % (
    min(v[0] for v in verts),max(v[0] for v in verts),
    min(v[1] for v in verts),max(v[1] for v in verts),
    min(v[2] for v in verts),max(v[2] for v in verts)))
print("UV 范围 u[%.3f,%.3f] v[%.3f,%.3f]" % (
    min(v[6] for v in verts),max(v[6] for v in verts),
    min(v[7] for v in verts),max(v[7] for v in verts)))
print()
# 导出为简单二进制: [u32 nv][u32 ntri][nv * (8 float)][ntri * 3 u16]
out=os.path.join(BASE,'obstacle_mesh.bin')
with open(out,'wb') as f:
    f.write(struct.pack('<II', nv, faces))
    for v in verts:
        f.write(struct.pack('<8f', *v))
    for t in idx:
        f.write(struct.pack('<H', t))
print("已写 %s  %d 字节" % (os.path.basename(out), os.path.getsize(out)))
