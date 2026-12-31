"""Physical material defaults shared by the two Blender generators and GD14."""
from enum import IntEnum


class Finish(IntEnum):
    CLOTH=0
    SATIN=1
    LEATHER=2
    STEEL=3
    COPPER=4
    SKIN=5
    POLISHED=6
    HAIR=7

    @property
    def layer(self):
        return (6,12,7,8,8,None,None,None)[self.value]


def linear(value):
    return value/12.92 if value<=.04045 else ((value+.055)/1.055)**2.4


def srgb8(value):
    c=max(0.,min(1.,value))
    return round(255*(12.92*c if c<=.0031308 else 1.055*c**(1/2.4)-.055))


def swatch(rgb):
    return tuple(linear((rgb>>k & 255)/255) for k in (16,8,0))+(1.,)


def packed_blue(blue,metallic,finish,roughness):
    # One lossless 24-bit payload in the second FP32 texture coordinate.
    # Preserve GD14's integer B/M pair, AO remains in the first coordinate.
    meta=(Finish(finish).value<<5)|max(1,round(31*roughness))
    return blue*256+round(255*metallic)+meta/256
