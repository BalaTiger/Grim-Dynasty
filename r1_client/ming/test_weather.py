"""Coverage of the same named scene boundaries used by the HUD."""
from collections import Counter
from unittest import TestCase
from . import liao, weather
from .regions import PATHS, Wild, locate
from .runtime import VIEWS
from .world import PLACES


class SceneWeather(TestCase):
    def test_every_named_road_section_and_town(self):
        areas=list(PLACES.values())
        for key,road in PATHS.items():
            for i,(name,kind) in enumerate(road.zones):
                if key in liao.SIDES:kind=liao.SIDES[key][i]
                areas.append(Wild(name,kind,(*key,i),road))
        counts=Counter(weather.profile(area) for area in areas)
        self.assertEqual(sum(counts.values()),len(PLACES)+sum(len(r.zones) for r in PATHS.values()))
        self.assertNotIn(weather.INDOOR,counts)
        for name,packet in weather.PACKETS.items():
            self.assertEqual(len(packet),28)
            fog,sky,sun,wet,mist,rain,indoor=weather.PACKET.unpack(packet)
            self.assertTrue(0<=wet<=1 and 0<=rain<=1 and mist>0)
            self.assertEqual(bool(indoor),name==weather.INDOOR)
            if indoor:self.assertEqual((wet,rain),(0.,0.))

    def test_lighting_follows_the_area(self):
        for name,preset in [('京师','京畿暮色'),('嘉峪关','河西晴沙'),('苏州府','江南烟雨'),
                            ('开原','辽北寒阴'),('镇江堡','战地烟尘'),('崖州','南海湿晴')]:
            x,z=PLACES[name].xy
            for dx,dz in ((0,0),(25,20),(-32,-10),(18,-30)):
                self.assertEqual(weather.profile(locate(x+dx,z+dz)),preset)
        for name in ('古槐寺','古槐坡北崖'):
            self.assertEqual(weather.profile(locate(*VIEWS[name])),'古槐薄雨')

    def test_damp_walls_can_have_clear_skies(self):
        damp=weather.PALETTES[weather.profile(PLACES['夷陵州'])]
        self.assertGreater(damp[3],.6)
        self.assertEqual(damp[5],0)
        self.assertGreater(weather.PALETTES[weather.profile(PLACES['苏州府'])][5],0)
