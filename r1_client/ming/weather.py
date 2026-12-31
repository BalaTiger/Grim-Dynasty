"""Fixed art direction for named scenes. Selection never samples the camera or a clock."""
from struct import Struct
from . import liao
from .world import Place, geo

# Fog, skylight and sunlight in sRGB, then material wetness, haze and rain.
# A damp surface does not necessarily imply falling rain.
PALETTES = {
    '京畿暮色': (0x916860, 0x495e7b, 0xf58246, .68, 1.08, 0.),
    '古槐薄雨': (0x906c66, 0x4c607d, 0xf18a51, .78, 1.19, .46),
    '河西晴沙': (0xbc8f60, 0x715244, 0xff9d49, .02, 1.24, 0.),
    '北地秋晴': (0xa28764, 0x666053, 0xf0bb72, .22, .92, 0.),
    '关隘斜阳': (0x8e7760, 0x665755, 0xe3a867, .18, .99, 0.),
    '辽北寒阴': (0x718099, 0x4d597d, 0xc3c4e4, .46, 1.21, 0.),
    '林海冷雾': (0x587576, 0x3c6366, 0x96c1af, .79, 1.48, 0.),
    '战地烟尘': (0x866960, 0x58586a, 0xe48a54, .28, 1.39, 0.),
    '辽海潮雾': (0x698887, 0x446c78, 0xc6d4bb, .91, 1.26, 0.),
    '江南烟雨': (0x70918d, 0x356169, 0xa1cebc, .98, 1.48, .83),
    '江岸雨后': (0x829078, 0x526957, 0xd6bb83, .74, 1.31, 0.),
    '金陵晚照': (0x90796a, 0x515e63, 0xf0a769, .62, 1.20, 0.),
    '峡谷山岚': (0x7e7894, 0x5d527a, 0xd49ea9, .82, 1.56, 0.),
    '南岭山雨': (0x707989, 0x485970, 0xb2bccb, .96, 1.53, .69),
    '滇岭晴云': (0x908298, 0x65537a, 0xf2b493, .52, 1.17, 0.),
    '南海湿晴': (0x7b9995, 0x456457, 0xf4b474, .58, 1.12, 0.),
    '闽海阴雨': (0x6f8793, 0x416377, 0xf7b898, .89, 1.29, .54),
    '硐内幽暗': (0x10161e, 0x394254, 0x757586, 0., 1., 0.),
}
INDOOR='硐内幽暗'
# One payload after the pose in a live Ming session. Replays keep the old pose layout.
PACKET=Struct('<3I3fI')
PACKETS={name:PACKET.pack(*values,int(name==INDOOR)) for name,values in PALETTES.items()}

# Explicit scenes take priority over district defaults.
SCENES={
    '京师':'京畿暮色', '通州':'京畿暮色', '南京':'金陵晚照',
    '古槐坡':'古槐薄雨', '古槐寺':'古槐薄雨',
    '开原':'辽北寒阴', '赫图阿拉':'林海冷雾',
    '旅顺南埠':'辽海潮雾', '旅顺口':'辽海潮雾', '觉华岛':'辽海潮雾',
    '嘉峪关':'河西晴沙', '剑门关':'峡谷山岚', '苏州府':'江南烟雨',
    '杭州府':'江南烟雨', '崖州':'南海湿晴', '夷陵州':'江岸雨后',
    '桂林府':'峡谷山岚', '镇远府':'江岸雨后', '大理府':'滇岭晴云',
    '云南府':'滇岭晴云', '昆阳州':'江岸雨后','安顺府':'峡谷山岚',
    '梧州府':'江岸雨后', '厦门':'南海湿晴', '月港':'闽海阴雨',
    '成都府':'江岸雨后', '重庆府':'峡谷山岚',
}


def profile(area):
    if area.name in SCENES:
        return SCENES[area.name]
    if isinstance(area, Place):
        if liao.ALL_TOWNS.get(area.name,('',))[0].startswith(liao.MARCH):
            return '战地烟尘'
        lon,lat=geo(*area.xy)
        if lon<106 and lat>36:return '河西晴沙'
        if area.region=='辽东':return '辽海潮雾' if lat<40 else '辽北寒阴'
        if area.region=='福建':return '闽海阴雨'
        if area.region=='广东':return '南海湿晴'
        if area.region=='云南':return '滇岭晴云' if lat>23.5 else '南岭山雨'
        if area.region=='广西':return '峡谷山岚' if lat>24.0 else '南岭山雨'
        if area.region=='贵州':return '南岭山雨'
        if area.kind=='hill':return '峡谷山岚'
        if area.kind=='garden':return '江南烟雨' if lon>118 else '江岸雨后'
        return '关隘斜阳' if area.kind=='fort' else '北地秋晴'

    # Road alignment and title boundaries come from regions.locate. Use a
    # fixed section anchor, even on a winding road spanning several climates.
    road=area.road
    kind=area.kind
    if road:
        if area.control==liao.MARCH:return '战地烟尘'
        if (road.a,road.b)==('京师','通州'):return '京畿暮色'
        if len(area.key)==3 and isinstance(area.key[2],int):
            i=area.key[2]
            kind=road.zones[i][1]
            t=(i+.5)/len(road.zones)
        else:t=.5
        lon,lat=geo(*road.point(t))
        if lon<106 and lat>36:return '河西晴沙'
        if any(word in area.name for word in ('港','海岸','船坞','渔庄','潮沟','苇荡','船料场')):
            return '辽海潮雾' if lat>35 else '江岸雨后'
        if any(word in area.name for word in ('深林','林海','密林','山寺','悬栈','石窟','绝壁')):
            return '林海冷雾' if lat>38 else '峡谷山岚'
        if lat>39 and lon>119:return '林海冷雾' if lon>124.5 else '辽北寒阴'
        if lat<23.5 and lon>108:return '南海湿晴'
        if lat<28 and lon>117:return '闽海阴雨'
        if 23.5<lat<27 and lon<104.5:return '滇岭晴云'
        if lat<27 and lon<109:return '南岭山雨' if lat<24 or lat>25.5 else '峡谷山岚'
        if kind=='水乡' and lon>118:return '江南烟雨'
    return {'沙碛':'河西晴沙','山岭':'峡谷山岚','辽野':'辽北寒阴',
            '水乡':'江岸雨后','河谷':'江岸雨后'}.get(kind,'北地秋晴')
