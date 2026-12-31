# 大明舆图 · 天启七年

[靠泊核查表](preview/pilotage.html) · [苏州府弯道平面图](preview/pilot-turn.png) · [各埠实机对照](preview/pilot-compare.jpg)

[城防尺度与水路说明](城防与水系.md) · [苏州府和崖州实机前后对照](preview/water-compare.jpg) · [水巷与城门](preview/water-gates.jpg) · [逐城数据](preview/waterways.json)

[城镇风貌与依据](城镇风貌.md) · [473 处布局对照](preview/city-review.html) · [上一版街区改造](preview/cities-compare.jpg) · [二十处街景](preview/cities-gallery.jpg) · [同步环视](preview/cities-orbit.mp4)

[固定场景天气](固定场景天气.md) · [八处实机画面](preview/fixed-weather.jpg)

[全图复查与镜头测试](镜头频闪复查.md) · [开原屋顶遮挡修复对照](preview/camera-kaiyuan.mp4) · [十二处角色平移、旋转和缩放](preview/camera-tour.mp4)

[全图深度与频闪检查](全图深度检查.md) · [开原装备移动对照](preview/depth-compare.mp4) · [十二处实机移动回放](preview/depth-tour.mp4)

[远景引导与可进入的旧硐](眺望与旧硐.md) · [古槐坡前后对照、硐内与其他区域实机](preview/vistas.html) · [西侧绕行路线](preview/ridge-compare.html)

[旗幡与行装检查记录](旗幡与行装.md) · [京师三旗和三套衣装实机对照，支持半速与逐帧查看](preview/drape-compare.html)

[城镇地砖的高度与破损](地砖断面.md) · [九组近景与游戏视角对比，含高度、法线及环境遮挡](preview/paving-compare.html)

[野外地表与城镇战损](野外地表与战损.md) · [18 组野外、街道与院落实机对照](preview/field-compare.html)

[首屏加载与植被、地表改动](首屏与植被.md) · [五组同机位实机对照](preview/compare.html)

**驿卒头带**　[原侧脸](preview/late_ming/views/扎巾调整前-侧脸.png) · [现侧脸](preview/late_ming/views/侧脸-夜行.png) · [另一侧](preview/late_ming/views/扎巾侧面.png) · [后脑系结](preview/late_ming/views/扎巾系结.png)

头带按一条布建模，从前额到两鬓贴着发际，往后逐渐束窄，两边向内折。Blender 按布面弧长展开织纹，客户端按头部绑定姿势沿周向投影，二者共用亚麻纹理。当前只有绑定在头骨 29 上、粗糙度高于 0.84 的平纹布使用这种细织纹。头带和布尾随头部运动。要复拍侧面和后脑，在 `review_views.py` 命令末尾加 `-- --courier --wrap`。

**关宁驿卒 · 默认轻甲**　[面部试渲](preview/late_ming/views/面部-夜行.png) · [侧脸](preview/late_ming/views/侧脸-夜行.png) · [公文夹板](preview/late_ming/views/侧后-夜行.png) · [选角机位试渲](preview/late_ming/views/选角-夜行.png) · [宁远默认视距](preview/late_ming/views/宁远-驿卒.png) · [京师跑动录像](preview/late_ming/关宁驿卒-游玩.mp4) · [正面实机](preview/late_ming/views/关宁-前.png) · [侧后实机](preview/late_ming/views/关宁-近景.png) · [布料测试](近景与自碰撞.md)

主键区 **7、8、9** 依次切换关宁驿卒、戍边和司天。三套共用[公文夹板和右手腰刀](preview/late_ming/views/三装-持刀与文书.png)。刀跟随右手武器挂点，待机、跑步、转向和停步都保持握持。现有六个护甲槽沿用原编号，暂用同一把刀展示握姿。下方有箬笠或背刀的图为早期版本。

三套的 HM08 面部在颧骨下方收窄。按新脸型重算[戍边面甲](preview/late_ming/views/面部-戍边.png)和[司天面巾](preview/late_ming/views/面部-司天.png)的内衬、包边和系带。运行 [review_views.py](review_views.py) 时在末尾加 `-- --face` 即可复拍三套正侧脸，`-- --trim` 可复拍衣襟、侧后和同尺度持刀对照。

**客户端持刀近景**　[驿卒](preview/late_ming/views/关宁-持刀.png) · [戍边](preview/late_ming/views/戍边-持刀.png) · [司天](preview/late_ming/views/司天-持刀.png) · [司天急转录像](preview/late_ming/披风急转.mp4)

轻甲在 HM08 表面局部加密鼻翼、人中和口唇，按原始坐标绘制肤色。LipMask 单独控制唇部的粗糙度。鼻梁和上下唇的受光参考 [Aiello_VP 发布的游戏近照](https://www.3dmgame.com/news/202611/3959086.html)。在 r1_client 下用 Blender 打开行装文件运行 [review_views.py](review_views.py)，在参数末尾加 `-- --courier --face` 可复拍正侧脸。

背具取材于[明代急递铺的夹板和包袱](https://news.hndaily.cn/h5/html5/2023-03/13/content_58477_15895370.htm)。使用布袱裹件、木板压护和麻绳捆扎。斜背方式、火速签、铃的位置和系带颜色是造型设计。

从 `r1_client` 打开 **GrimDynasty.exe**，初始位置在京师。旧的 `d3d_terrain2.exe` 仍然进入 R1 寻路测试场。两个程序共用骨架动画、常规相机和移动寻路。大明客户端使用独立的角色网格与场景渲染管线。新入口需要同目录里的 `ming_nav.exe`、`ming`、原有 Python 文件、着色器和本地角色资源。

[面罩与发肤](preview/late_ming/面罩与发肤近景.png) · [侧面对照](preview/late_ming/面罩侧面近景.png) · [衣装细部](preview/late_ming/衣装细部近景.png) · [客户端实机](preview/late_ming/行装实机近景.png)

[面部裁片](portrait.py) 在 HM08 体表上量取截面，生成共用内衬和戍边的分片护面。[行装生成器](blender_armor.py) 在导出前检查绑定姿态的内衬与人体相交情况及表面间距。脸部颜色由顶点属性 Complexion 写入 GD14 色值，皮肤微表面和发束高光在 [角色着色器](armor.hlsl) 中计算。前三张图使用 Blender 静态正交镜头，实机图采用 D3D11 客户端截图。发束随头骨运动，衣摆和披风使用布料模拟。

[人体与着装对照](preview/late_ming/人体与着装对照.png) 在相同的 R1 绑定姿态下展示 HM08 试衣人台、夜行和戍边改版前后的正面、侧面。金色点位是肩、髋、膝关节，侧面青线是同一具人台的投影。图中肩线外宽包含披肩和护甲。人台只用于 Blender 制作，游戏保持 6 个装备槽与原有 56 骨骼动画。见[人体来源和使用方式](source/README.md)。下方早期截图和录像保留作版本记录。

[PBR 材质与反射](PBR材质与反射.md) 包含同机位实机对照、F8 材质通道和 Blender 导出说明。

[近景与自碰撞](近景与自碰撞.md) 收录行装、民居与竹岸的同机位对照，另有跑动、掉头录像和布面穿插检查结果。

[暮色与行装](暮色与行装.md) 记录这一版的光照、区域色调、装备数量和 Blender 导出流程。[预览目录](preview/late_ming) 内有新版实机截图和[衣摆与披风运动回放](preview/late_ming/披风与衣摆.mp4)。下文的旧路线图保留供认路使用。

| 操作 | 效果 |
| --- | --- |
| 左键点地、按住拖动 | 寻路并移动。点桥面上桥，沿岸步行可从留有纤道的桥洞侧面通过，河槽不可走 |
| Q、E 和滚轮 | 旋转、拉近或拉远镜头 |
| F6、F7 | F6 查看人物近景，F7 切换到接近人眼高度的街景。Q、E 环绕，滚轮回到常规视角 |
| F8 | 在正常画面、底色、粗糙度、金属度、世界空间法线、材质遮蔽之间循环。舆图打开时无效 |
| 主键区 1 到 6 | 依次切换头、胸、肩、手、腿、脚的外观 |
| 主键区 7、8、9 | 换成夜行、戍边、司天 |
| M | 打开或关闭舆图。进入舆图会停止当前路线 |
| 舆图左下角的当前地名和“定位” | 放大脚下的地图，查看周围野外地名、城门和路标。角色留在原地 |
| 舆图内点图标 | 选中最近的据点。密集地区先把鼠标移到目标附近滚轮放大 |
| 右侧要地按钮 | 只移动舆图视野，查看城址和直线距离，角色留在原地 |
| Home 或“重置全图” | 回到全国视图 |
| F12、Alt+F4 | 在客户端目录保存 `ming_frame.bin`、退出 |

## 建议踏勘路线

1. 在京师广场先点远处石桥后的空地，再点桥中央石板。前一次沿岸通过，后一次沿桥头坡道上桥。往两侧点地可见角色绕过配殿。
2. 在初始视角下从京师向右走。点[东门](preview/京师东门外.png)另一边的地面可从券洞穿过。要上城，走到门内南侧，点[台阶](preview/京师登城阶.png)上方的墙顶。沿四角巡行后可从南门内侧下城。出城沿驿路东行，会依次看到“朝阳门外”“八里庄”“通惠河西岸”和“通州”。抵近通州时有民居挡住中线，点北侧巷道绕行即可。用 M 看位置，金色圆圈表示玩家，红色圆圈表示选中的地点。
3. 到通州后，从南侧出城沿城外环道转到东北侧，沿[关宁驿路](关宁驿路.md)经过蓟州、永平府、山海关、宁远至锦州。放大舆图，金色是官道，浅色是支路，红点标出需折返的尽头。
4. 江南可从南京转无锡、苏州，再看杭州、武昌和济南。京师的司礼监、无锡和苏州的东林士人、齐党、楚党与浙党是叙事关联。各地会馆、书肆等为剧情选点，不表示党派拥有当地军政管辖权。
5. 由锦州继续东行，查看[辽东驿路](辽东驿路.md)。可直达大凌河，或先走小凌河堤。沿途经广宁、牛庄、辽阳到沈阳。
6. 从沈阳向东进入[建州山路](建州山路.md)，经抚顺、萨尔浒至赫图阿拉。在松岭石峡可由鹰崖栈上层往返两侧林道，下层仍通官道。
7. 从沈阳沿东北方向的[辽北驿路](辽北驿路.md)经铁岭到开原。西路走河滩粮屯，东路可翻越桦谷和松岗，懿路堡门与清河壁门均可穿门或登墙。
8. 在辽阳南门外向西南走[辽南海防道](辽南海防道.md)。经海州卫、盖州、复州、金州卫到旅顺口。出旅顺南门，沿岸边小道可上补给栈桥。
9. 在辽阳南门外沿环道往东，进辽阳东畴，走[东八站](东八站.md)经连山关、通远堡、凤凰城到镇江堡。叆河分汊处可登虎山旧墙，或经西汊筏寨下到东江芦营。出镇江堡南门到鸭绿江渡。
10. 由锦州南门沿城外东侧环路到北面，进入锦北屯田。沿[义州边道](义州边道.md)经泥河边市和义州，过大凌河夹汊，翻牵马岭到广宁。可接大凌河旧路返回锦州。
11. 在大凌河南门外向东南进凌南屯田，走[右屯粮道](右屯粮道.md)至右屯卫。转东越盐堤、苇荡和三岔河浮桥到牛庄。可从牛庄经广宁返回大凌河。
12. 从牛庄南门沿城外环道向东，见到**牛庄东汊**后顺河走[牛海驿道](牛海驿道.md)。从西柳分水廊可绕访两岸水村，从屯仓石券可往分田桩地。沿官坡穿海西旧堡门到海州卫，南可往盖州，东北可回辽阳。
13. 从海州卫南门沿环道转东南，见到**海州东甸**后循[千山横道](千山横道.md)到析木城。过分水岭，沿偏岭河五涉下岫岩。再经哨子河和鸡冠山隘到凤凰城，可转东八站经通远堡、连山关、辽阳绕回海州卫。
14. [宁锦营防与京北驿路](宁锦与京北.md)有两个入口。宁远南门沿环道向东北到首山东麓，过塔山、杏山、松山后从西滩或东侧浮桥进锦州。京师南门沿外环转东北，认准**东直郊野**，顺温榆河、白河上溯至密云，穿石匣和卧虎关墙到古北口。
15. [喜峰滦河道](喜峰滦河道.md)从喜峰口南门绕向东南，穿喜峰券关或上墙往东山空楼。过三屯营、孤竹山到永平府。出府城向西南，过漆河后可以走石梯子渡的舟桥，也可以从北汀马渡过浅滩到滦州。

琼州府、儋州、万州、崖州、觉华岛与皮岛隔海，目前从京师步行无法到达。没有传送门、舆图快行或船运。

[全国总图](preview/atlas.png) · [辽东局部](preview/liaodong.png) · [地点与路线数据](preview/world.json) · [Blender 场景及构件](残明场景.blend) · [Blender 角色与护甲](行装.blend)

## 通过地名、路标和高差认路

在京师按 M，再点左下角“定位”，可打开[京通驿路详图](preview/jingtong.png)。金色是官道，浅色是山径和纤道。两城中心相距 640 个世界单位。左上角“东西进度”按两城之间的东西位置计算，从通州返程则反向计量，支路上的数值不能当作实际累计里程。

| 地段 | 可选走法 |
| --- | --- |
| 朝阳门外 | 界碑处分岔。往南绕土岗、过[驿亭](preview/岗南驿路.png)，或往北走[古槐坡](preview/古槐坡.png)上烽台旁的高路。经[古槐寺](preview/古槐寺.png)前庭和残塔也能下到八里庄。 |
| 八里庄 | 经过山亭下坡，点[关门](preview/八里庄.png)对侧地面穿过门洞，点城头可绕到坡道上关墙。 |
| 河汊西岸 | 选北路经过牌坊和[北木桥](preview/北木桥.png)，或走[南堤纤道](preview/南堤纤道.png)过南桥。过桥前还可沿[水碾沟](preview/水碾沟.png)在南北两条路之间换道。 |
| 芦湾旧埠 | 南桥西头下到[粮栈和码头](preview/芦湾旧埠.png)，沿原路返回。粮船是场景物件，不能乘船或传送。 |

这段关卡以游戏可读性为目标，夸大了京东土岗的高差。古槐寺、河汊和旧埠是原创探索地点。详见[地形分析和验证](京通关卡.md)。其余 548 段陆路也采用地表起伏、河床、陡坡剔除和曲折路线。[关宁驿路](关宁驿路.md)的 11 段、[辽东驿路](辽东驿路.md)含小凌河绕行的 7 段、[建州山路](建州山路.md)的 3 段、[辽北驿路](辽北驿路.md)的 2 段、[辽南海防道](辽南海防道.md)的 5 段、[东八站](东八站.md)的 4 段、[义州边道](义州边道.md)的 2 段、[右屯粮道](右屯粮道.md)的 2 段、[牛海驿道](牛海驿道.md)的 1 段、[千山横道](千山横道.md)的 3 段、[京北驿路](宁锦与京北.md)的 2 段和[喜峰滦河道](喜峰滦河道.md)的 2 段均由人工编排，另外 504 段按地理分区和固定种子生成。

[区域判定](regions.py)参考了 [Grim Dawn 编辑器教程 1.13.2 节的 Name Layer](https://forums.crateentertainment.com/t/script-learning-world-editor-tools-v/32638)。每次进入区域时，地名会在画面上方浮现并在约四秒内淡出。停在原地、加载相邻地形块或关闭舆图不会重新触发。城内街区向各方向延伸 46 单位，通常把外侧环道也归入城镇范围，离城和驿路分段边界有少量重叠。城外先检测道路走廊，再检测河岸和郊野。路网共划分 2,301 个有独立名称的路段，主要线路手工命名，其余按地貌组合。地名及地标落点用于关卡辨识，未经逐项史地考证。

[地标分布](crossings.py)覆盖 549 段陆路，共有 13,869 处路边标记，其中 4,109 处标作“碑”。其余包括[水车与水田](preview/无锡稻田0.png)、驿亭、烽台、炮垒、粮仓、盐场、鱼架、山寺、窑场、井亭等。短途或沿河道路会根据空间挪动标记。地形分块只取出当前范围内的标记，坐标固定。

城内有 20 座跨水桥和 9 座军用跨街楼，另有 428 处分层结构。其中两京、36 座卫城和 17 处后金据点的城墙或寨墙已经合围。[宁远城门](preview/宁远城门.png)下层可进出城，上层连着四面城墙。城外没有上墙坡道，需先进门再从[城内](preview/宁远南城内.png)登阶。野外另有 247 处[山地栈道](preview/剑门栈道.png)、45 处[关门](preview/卧虎关墙近景.png)、40 座跨道石券和 41 座[过街长廊](preview/江南廊桥.png)。

[狭窄通路检查](狭窄通路.md)记录了[京师东配殿与登城阶之间的夹道](preview/京师殿阶夹道.png)、牌坊与亭下通道、院落和山路的碰撞与可见边界。[地表混合与城防](地表与城防.md)记录了原版地表材质的 REA 分析、[京师城外环道](preview/京师城外环道.png)与各地城门的改动。[分块加载](分块加载.md)记录了跑动时的停顿原因、后台构建与主线程切换耗时，以及复测方法。

## 地图范围与比例

以工作区内基础战役 `.tooling/map-extract/world001.map` 的地表区域外接范围为基准。测量脚本只读文件头的区域表，过滤地下城、副本、菜单、嵌套目录，检查记录长度、数据偏移和两组水平尺寸。基准的选择以及每格 8 单位的换算属于工程假设。[R1 格距证据](../../docs/reverse-client/r1-terrain-five-closed-20261113.json)说明默认格距为 8，各地图实例仍有单独设置格距的可能。没有用实际跑图时间标定，也没有推算可步行面积相等。

| 本机可复测样本 | 顶层 Region 数量 | X 边界（格） | 默认比例下东西跨度 |
| --- | ---: | ---: | ---: |
| world001 | 365 | −6784 至 1600 | 67,072 |
| world001_gdx1 | 508 | −6784 至 1248 | 64,256 |
| world001_gdx2 | 644 | −6976 至 1248 | 65,792 |

新地图从东经 97.40° 到 125.60°，北纬 18.05° 到 43.15°。东西 **67,072**，南北约 **70,234** 个 R1 世界单位。采用固定经纬步长，东西缩放系数 0.85，X 朝东，Z 朝南。城址对齐 2 单位网格。地形边界依据晚明两京十三布政司、河西走廊和辽东战区手绘。后金一侧也纳入可玩世界。色块显示可探索范围，不能解读为同一政权的国界。

## 内容与取舍

- [城址表](places.txt)有 473 个地点，覆盖两京、十三布政司、辽东各府州和一批卫所、岛屿、关隘。城址以今地近似定位，部分同名州用地域前缀区分。边界、河道、岛形和西南土州位置经过概化。未逐县穷举或逐年核订全部羁縻、土司辖境。
- [世界定义](world.py)提供 175 段指定驿路和 374 段连通支道。主干按选定的历史节点连接，支道按相邻距离和陆地通行检查生成。549 段陆路包含海南岛内道路，467 个大陆地点组成一个连通分量。5 条海路仅保留在设计资料中，生成路网和验收时均排除。全国图上河道为示意线，交叉处留有高于水面的堤道。京通段的河汊另设两座有独立桥面的木桥。
- [城镇规划](city_design.py)结合地形、水系、驿路和城市职能，使用 40 类场景安排[街区](city_blocks.py)与[地标](city_art.py)，保留两京和辽东的专门布置。场景共用建筑构件，房屋内部没有单独建图。势力标记可供剧情使用，未实装党争、战争模拟或关卡战斗。
- 为了使灰瓦屋顶、墙体、坡道和桥下净空统一适配 R1 的角色尺寸，采用自制参数化模型。Blender 文件内有一组人物与建筑比例校样、九组场景、十二件基础单体、七种双层结构和改造前的十一种沿路地标。新增的野外关卡和新增的两军营寨、河市、关防、建州山城与村寨、辽北旧堡与关市、辽南渔村与船只、东八站运材场与鸭绿江筏寨、义州沿线的毡帐与勒勒车、右屯粮道的盐灶与缆系浮桥、牛海驿道的柳渠磨坊和改栅敌台、千山横道的三石棚、密檐金塔与破券台、宁锦沿线的火器车、京北的箭窗楼、喜峰口的五眼敌台和滦河船棚等模型由 Python 在游戏内生成，未烘焙进该文件。游戏直接读取同源生成代码，修改 blend 文件不会自动回写运行时。没有引入第三方建筑包。
- [场景生成](scene.py)在角色附近生成地形、驿路、植被与建筑。Recast 每体素 0.25 单位，单块上限 512 体素，导航半径取 56，渲染范围另向外扩展。后台以 24 单位为步长更新重叠场景，跨块时保留路线。点击射线取最近的可行走三角形，驱动用路线高度判断桥上或桥下，并复用 R1 建筑轮廓绕行。贴近人物的遮挡物会淡出。
- [场景渲染](render.h)与[材质程序](landscape.hlsl)使用 D3D11 阴影深度图、瓦面、砖石、木板、水光和远雾。角色使用 [14 件 Blender 部件](行装.blend)、[独立蒙皮着色器](armor.hlsl)和现有 56 骨骼动画。运行还需 `ming/armor.bin`、`ming/cloth.bin` 及 `ming/source/polyhaven` 下的 39 张贴图，见[来源与用途](source/README.md)。

## 复现和检查

本机使用 Python 3.14、Pillow 12.2、Windows 中文字体、Zig 0.17.1 和现有 Recast 源码。Blender 5.0.1 用于制作或重新导出场景和行装，游玩时无需启动。以下命令从 `r1_client` 执行。编译脚本支持 `-Zig` 指定可执行文件和 `-Recast` 指定包含 Recast 子目录的源码根目录。

```powershell
.\ming\build.ps1
python -m ming.measure
python -m ming.terrain_study
python -m ming.atlas
python -m ming.verify --all
python -m ming.check_layers --all
python -m ming.check_liaonan
python -m ming.check_wild --liaonan
python -m ming.check_forks --liaonan
python -m ming.check_yalu
python -m ming.check_wild --yalu
python -m ming.check_forks --yalu
python -m ming.check_yizhou
python -m ming.check_wild --yizhou
python -m ming.check_forks --yizhou
python -m ming.check_xifeng
python -m ming.check_wild --xifeng
python -m ming.check_wild --xifeng --return
python -m ming.check_forks --xifeng
python -m ming.capture 喜峰券关近景 东山空楼 鹰嘴栈近景 漆湾柳庄 滦河桥心 北汀马渡
python -m ming.check_beilu
python -m ming.check_wild --ningjin
python -m ming.check_wild --jibei
python -m ming.check_forks --beilu
python -m ming.capture 凌水桥心 卧虎关墙近景 二十四眼楼
python -m ming.check_qianshan
python -m ming.check_wild --qianshan
python -m ming.check_wild --qianshan-loop
python -m ming.check_forks --qianshan
python -m ming.capture 姑嫂石棚 分水岭关近景 偏岭回头弯 哨河西村 陉北断墙
python -m ming.check_haizhou
python -m ming.check_wild --haizhou
python -m ming.check_wild --haizhou-loop
python -m ming.check_forks --haizhou
python -m ming.capture 柳岸纤村 西柳分水廊近景 明屯旧垄 卫田折坡 断墙屯所 海西旧堡门近景
python -m ming.check_youtun
python -m ming.check_wild --youtun
python -m ming.check_wild --youtun-loop
python -m ming.check_forks --youtun
python -m ming.capture 右屯 煎盐灶 东海堡墙近景 苇箔村 三岔河浮桥 牛庄接运仓
python -m ming.capture 锦北炮垒 喀喇沁牧营 察哈尔使帐 牵马岭栈近景 科尔沁骑哨 盘岭边门近景
python -m ming.capture 摩天岭关近景 红松运材廊近景 草河筏庄 西汊筏寨 东江芦营 鸭绿江渡
python -m unittest ming.test_clearance ming.test_paint ming.test_stream test_click_paths
python -m ming.audit_clearance --all
python -m ming.capture 京师殿阶夹道 京师殿东 通惠河牌坊 柳下渔村
python -m ming.capture 京师城外环道 京师东门外 京师东南角 京师登城阶 宁远南城内
python -m ming.capture 京师 南京 苏州府 宁远 锦州 沈阳 嘉峪关
python -m ming.capture 朝阳门 朝阳门外 八里庄 通惠河西岸 运河柳岸 宁远城门 红螺隘 剑门栈道 江南廊桥
python -m ming.capture 土岗岔路 古槐坡 坡上回望 古槐寺 岗南驿路 北木桥 水碾沟 芦湾旧埠 南堤纤道
& 'D:\Blender\blender.exe' --background --factory-startup --python-exit-code 1 --python ming/blender_armor.py
& 'D:\Blender\blender.exe' --background --factory-startup --python-exit-code 1 --python ming/blender_scene.py
```

`verify --all` 检查疆域宽度、所有地点的落地位置、大陆路网连通性、陆路采样、逐城构建 Recast、南向出口与中轴或沿岸通行。对每座分层桥还检查上桥路线和跨桥查询。驱动测试执行京师穿桥、上下桥、绕楼，核实舆图选点、旧直达按钮和旧快捷键事件都无法改变角色位置，随后在同一会话连续步行至通州。检查范围不包括把全国每一段道路逐步跑完，或对所有城镇做人工美术验收。

`check_layers --all` 逐处检查通行面。城防部分核对门洞净空、城外进门后才能上墙、内侧各阶梯双向通行及四面城头连通。野外部分检验两端坡脚、登顶和下穿。`verify` 另用角色驱动逐帧检查七类代表结构，在京师从一侧南门阶梯上城，跨地形块巡行一圈，再从另一侧下城。

## 原版证据与当前实现的区别

本机的 `Engine.dll` 与项目旧记录中的二进制版本不同。本次对当前 x64 文件使用 REA 6.5.0 和 Ghidra 12.1.4 静态分析了 `GAME::World::Update`（`0x18021D8C0`）。该函数接收球形范围和世界视锥列表。其中一个分支根据球心的 X、Z 与半径形成水平查询框，再遍历候选集合，调用同一个处理函数。另一分支直接遍历多个条目。当前模块也导出了 `World::AreRegionsConnected`、`GetLoadedRegionsInFrustum`、`SetRegionLoaded` 和 `UnloadExtraRegions`。

- 本次文件 SHA-256 为 `b0881e4e2f7bc689871cca2310adb589b35731972412561fe59d05b1cf20b63c`。本机 [REA 原始记录](../../.tooling/ming-world-evidence/world-update.json)中 `normalized_result` 的第 109–119、183–209 行记录了上述分支。证据编号为 `ev_e3d0cf823c47bc7d5f07cbf9bfcaa2b3e4b8fec0648fb5e0047e345310416cfa`。
- [旧版 World::Load 记录](../../docs/reverse-client/r1-world-load-and-nav-publication/07-WorldLoadNavPublication-0x18021a4f0-procedure_pseudo_code.json)显示一个 World 下构造多个带坐标、包围盒及 ID 的 Region。旧版地址不能套用到当前模块。
- 本项目的 [World.stream](runtime.py) 按角色绝对坐标切换重叠窗口，窗口更新只替换地形、碰撞和导航数据。角色位置与已有路线保留在同一驱动中。窗口大小、后台预取条件、导航重建方案由本项目确定。未验证与原版的加载距离、驻留策略、线程调度逐项一致。只有隐藏的截图和动作回放模式可指定起始城镇。

本次回归中，京师经岗南和北木桥至通州跨过 30 次窗口替换。由南堤、旧埠及古槐寺折返京师又替换了 36 次。测试会在模拟跑得比后台任务快时等待下一块就绪，不能由此推断实机帧率或加载耗时。

## 史地及造型依据

两京和十三布政司的范围参照[《中国大百科全书》两京十三布政使司](https://szzy.7lue.cn/read/fd49474ea4b458f2d0c9cc879fd1d534/925c5f8445420dc3726c42524ed64240.md)及[《中国历史地图集》明代分图目录](https://www.dituji.com/lsdt/zglsdtj/mingchao/)。[明代行政区划表](https://zh.wikipedia.org/wiki/明朝行政區劃)用于交叉检查府州名称。落点和线条由本项目另行绘制。

选择天启七年宁锦之战前后，参照[中国人民大学清史研究所的战事梳理](https://iqh.ruc.edu.cn/old/qszx/qsjt/73ca5e1df33e498ab0767fc08963e947.htm)。党派选点参考[苏州图书馆关于晚明士人与东林党争的资料](https://www.szlib.com/DR/SuzhouForums/Content/655)。

关城、八角殿、园池和水榭的造型分别参考[宁远卫城](https://wlj.nanjing.gov.cn/ztzl/mcq/syjj/201710/t20171026_794970.html)、[辽宁省文旅厅的沈阳故宫介绍](https://whly.ln.gov.cn/whly/wlzt/lnww/zdwwbhdw/22CDEEBC4BD44E5D8B262F5E5FCD3FF6/index.shtml)和[苏州市园林局的艺圃资料](https://ylj.suzhou.gov.cn/szsylj/sjyc/201905/40478a4c651f48088b8888dd8d9141f0.shtml)。
