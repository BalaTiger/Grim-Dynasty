"""Read-only study of the installed terrain shaders, independent of the game.
Run from r1_client with a path to Shaders.arc. Prints metadata, no bytecode.
"""
from ctypes import (WinDLL, WINFUNCTYPE, POINTER, c_void_p, c_size_t, c_ulong,
                    c_char_p, c_long, byref, cast, string_at)
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import runpy
import struct


def disassemble(blob):
    api=WinDLL("d3dcompiler_47.dll").D3DDisassemble
    api.argtypes=[c_char_p,c_size_t,c_ulong,c_char_p,POINTER(c_void_p)]
    api.restype=c_long
    out=c_void_p()
    if api(blob,len(blob),0,None,byref(out))<0:
        raise ValueError('D3DDisassemble rejected DXBC')
    table=cast(out,POINTER(POINTER(c_void_p)))[0]
    try:
        ptr=WINFUNCTYPE(c_void_p,c_void_p)(table[3])(out)
        count=WINFUNCTYPE(c_size_t,c_void_p)(table[4])(out)
        return string_at(ptr,count).decode('ascii',errors='replace')
    finally:
        WINFUNCTYPE(c_ulong,c_void_p)(table[2])(out)


def programs(data):
    for match in re.finditer(b'DXBC',data):
        start=match.start()
        if start+32>len(data):continue
        size,parts=struct.unpack_from('<II',data,start+24)
        if start+size>len(data) or size<32+4*parts:continue
        yield start,disassemble(data[start:start+size])


def inspect(archive):
    reader=runpy.run_path(str(Path(__file__).parents[1]/'native'/'extract-arc.py'))
    arc=reader['Arc'](archive)
    rows=[]
    for index,entry in arc.entries():
        if entry.lower().split('/')[-1] not in {
            'terrainhighquality.ssh','terrainhighqualityparallaxglow.ssh','terrainpatchsnow.ssh'}:continue
        data=arc.read(index)
        count=0
        pixels=[]
        for offset,asm in programs(data):
            count+=1
            if not re.search(r'^ps_[0-9]_[0-9]',asm,re.M):continue
            bindings=dict(re.findall(
                r'^// (\w+) +texture +float4 +2d +(t\d+) +1',asm,re.M))
            row={'offset':offset,'opacity':bindings.get('opacitySampler')}
            # This particular compiler variant allows a short data-flow
            # check. Other variants may use a complement or other registers.
            if all(bindings.get(name+'Sampler')==f't{i}' for i,name in enumerate(('base','bump','opacity'))):
                instructions=[s.strip() for s in asm.splitlines() if s and not s.startswith('//')]
                # Ignore earlier scratch writes and include the typed
                # sample_indexable(texture2d)(...) opcodes in the final chain.
                writes=[s for s in instructions if re.match(r'^\S+ (?:r[01]\.\w*w|o0\.w),',s)][-5:]
                if len(writes)==5 and 'r1.xyzw,' in writes[0] and 't0.xyzw,' in writes[0] and (
                        'r0.w,' in writes[1] and 't2.xyzw,' in writes[1]) and writes[2:]==[
                        'add r0.w, -r0.w, r1.w','mul_sat r0.w, r0.w, l(4.000000)','mov o0.w, r0.w']:
                    row['alpha']='saturate(4 * (base.a - opacity.a))'
                    row['complement_rgb']=('add r1.x, -r0.w, l(1.000000)' in instructions and
                                             'mul o0.xyz, r0.xyzx, r1.xxxx' in instructions)
            pixels.append(row)
        rows.append(dict(entry=entry,sha256=sha256(data).hexdigest(),dxbc=count,
                         with_mask=sum(r['opacity'] is not None for r in pixels),pixels=pixels))
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    args=parser.parse_args()
    print(json.dumps(inspect(args.archive),indent=2))
