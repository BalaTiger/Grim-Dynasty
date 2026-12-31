# 模型和材质来源

## 人体

- [hm08.obj](hm08.obj) 来自 [MakeHuman 的 base.obj](https://github.com/makehumancommunity/makehuman/blob/master/makehuman/data/3dobjs/base.obj)。
- [adult.target](adult.target) 来自同一项目的 [asian-male-young.target](https://github.com/makehumancommunity/makehuman/blob/master/makehuman/data/targets/macrodetails/asian-male-young.target)。
- 这两个文件头部保留作者信息和 CC0 声明。[项目许可](https://static.makehumancommunity.org/about/license.html) 区分核心资产与软件代码。这里只使用数据，没有嵌入 MakeHuman 程序或插件。

[读取器](../anatomy.py) 读取 13,380 个体表顶点，应用成年男性形态，按辅助关节的中心定位肩、肘、腕、髋、膝、踝。[试衣人台](../tailoring.py) 将这些标记对齐到 R1 绑定姿态，头颈沿用原有的眼线、颅顶和面巾定位。Blender 用完整体表量取衣片截面、放出手套厚度，生成上衣、袖口、裤腿和护甲。人台单独保存在 [行装.blend](../行装.blend) 的“00 · HM08 试衣人台”集合中，默认隐藏。眼球、眉毛、鬓发和头饰仍由脚本生成。游戏只加载可见部件，完整人台和辅助关节盒不参与绘制。

## Poly Haven 材质

使用 [Poly Haven 的 CC0 资产许可](https://polyhaven.com/license)。下表顺序与 [D3D11 数组](../surfaces.h) 和 [Blender 材质](../blender_surface.py) 对应。每组在 polyhaven 子目录保留原始 1K JPG，包含颜色、OpenGL 法线和粗糙度。皮革原文件中的 albedo 改名为 diff。没有依赖运行时下载。

| 层 | 资产页 | 用途 |
| --- | --- | --- |
| 0 | [rough_wood](https://polyhaven.com/a/rough_wood) | 木柱与板材 |
| 1 | [worn_cracked_plaster](https://polyhaven.com/a/worn_cracked_plaster) | 斑驳墙灰 |
| 2 | [grey_roof_tiles](https://polyhaven.com/a/grey_roof_tiles) | 筒瓦与屋脊 |
| 3 | [rock_wall_02](https://polyhaven.com/a/rock_wall_02) | 庭石与石栏 |
| 4 | [chinese_cedar_bark](https://polyhaven.com/a/chinese_cedar_bark) | 树干、根与竹节 |
| 5 | [forest_floor](https://polyhaven.com/a/forest_floor) | 林地与裸土 |
| 6 | [rough_linen](https://polyhaven.com/a/rough_linen) | 麻布与旗帜 |
| 7 | [brown_leather](https://polyhaven.com/a/brown_leather) | 护腕与皮带 |
| 8 | [rusty_metal_02](https://polyhaven.com/a/rusty_metal_02) | 铁甲与铜件 |
| 9 | [slate_floor](https://polyhaven.com/a/slate_floor) | 铺地与石阶 |
| 10 | [mossy_brick](https://polyhaven.com/a/mossy_brick) | 砖墙与墙身 |
| 11 | [leafy_grass](https://polyhaven.com/a/leafy_grass) | 枝叶和草丛 |
| 12 | [quatrefoil_jacquard_fabric](https://polyhaven.com/a/quatrefoil_jacquard_fabric) | 织锦和绦带 |

下载文件地址遵循 `https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/{资产名}/{资产名}_{通道}_1k.jpg`。颜色、法线和粗糙度分别使用 `diff`（皮革为 `albedo`）、`nor_gl` 和 `rough`。使用时请保持贴图相对两个 Blender 文件的位置不变。
