# 调查：迁移工具在 corpus v2 的游戏上留下了什么

**2026-11-29** · 关联：[迁移工具在三个游戏中留下了什么](tool-migration.md)、[迁移再转回的文件与原文差在哪里](round-trip.md)、[迁移工具的设计](https://github.com/YYF233333/Petrichor/blob/ec9a12a/docs/architecture.md#66-迁移工具)（Petrichor 0.3.0，提交 `ec9a12a` 的架构 §6.6）

迁移工具 `pet migrate` 的规则照 corpus v1 的三个游戏调过。
本文在 corpus v2 的全部 121 个游戏上运行 Petrichor 0.3.0 的迁移、构建和反向转换。
问题是：工具在没有为之调过的游戏上留下什么。
具体有四个：
- 有没有内部错误，即崩溃、超时、内部编译错误和反向转换的缺陷；
- 每百行留下多少错误，各因为什么；
- 迁移再转回的文件与原文差在哪里；
- 每一步用多长时间。

这是架构 §5 第 12 步所列 0.4 探针的一项。
文中的章节号（§）指上面所链提交的架构。
“0.3.1 的重跑”一节用 Petrichor `1bd40303` 重跑全部项目，与 0.3.0 比较。

## 素材

corpus v2 的[清单](../corpus/v2.json)中，`group` 为 `game` 的仓库有 121 个。
其中 `config_version=5` 的 Godot 4 项目共 125 个：
- 118 个仓库各一个，在仓库根或一个子目录中；
- `godot-2d-builder` 有四个，`godot-4-2d-visual-novel` 有两个；
- `godot-3-beginner-2d-platformer` 的三个子项目中只有一个是 Godot 4。

v1 的 12 个游戏也在其中，提交不变：
- 调过规则的三个，下文仍简称 FPS、deck 和 tanks；
- 其余 9 个在 v1 只跑过往返；
- 余下 109 个仓库的 113 个项目，工具从未见过。

Ring 在 v2 清单中的权重是 reference，本文照样计入。
它有 66 个脚本、105 个错误，对合计的影响可以忽略。

各项目的引擎版本取 `project.godot` 中 `config/features` 的最高版本：

| 版本 | 4.0 | 4.1 | 4.2 | 4.3 | 4.4 | 4.5 | 4.6 | 4.7 | 4.8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 项目 | 7 | 4 | 15 | 23 | 19 | 7 | 21 | 28 | 1 |

克隆只检出文本文件，没有图片、音频和模型。
不在仓库中的插件和 GDExtension 的二进制文件也没有。

## 方法

1. **插件。** Petrichor 0.3.0 的发布包 `petrichor-0.3.0-addon.zip`（tag `v0.3.0`，提交 `ec9a12a`）中的 `addons/petrichor`。`pet --version` 输出 `petrichor 0.3.0`。
2. **引擎。** Godot 4.7.2-stable 的官方编辑器 `Godot_v4.7.2-stable_win64_console.exe`（提交 `ed1daf0`）。
3. **运行。** [`round-trip/measure.py`](round-trip/measure.py) 以 `--group game --jobs 3` 运行一次，三个项目并行，进程优先级低于正常。
   - 每个项目复制一份，放入插件，用 Godot 导入一次。
   - 然后在新副本中依次运行 `pet migrate --allow-dirty`、`pet build` 和 `pet migrate --reverse --allow-dirty`。
   - `pet build` 降低每个没有编译错误的文件，内部编译错误在这一步出现。
   - 每一步单独计时。超过 1,200 秒即结束整个进程树，记作超时，之后的步骤跳过。
4. **正向报告代替预演。** 预演与真正的迁移走同一条路径，只是不写入（§6.6）。
   - 在 FPS、deck 和 godot-open-rts 上另跑了预演。三者的总计行、错误、提示和修复的各行都与正向报告相同。
5. **归类。** [`tool-migration/summarize.py`](tool-migration/summarize.py) 和 [`round-trip/summarize.py`](round-trip/summarize.py) 读这些报告，写入各自的 `results-v2/`。
   - 规则沿用 v1，只补了 0.3.0 报告的新措辞和 v2 最大的三种新报错（见“v1 未见的原因”）。
   - 每百行的分母是迁移的第一方文件的全部物理行，不受 v2 清单每个仓库 20,000 行的抽样上限。
6. **汇总。** [`migration-v2/games.py`](migration-v2/games.py) 把每个项目的引擎版本、两份结果和各步的退出码与用时合为一表。

## 结果

每个项目的数字在 [`migration-v2/results/games.tsv`](migration-v2/results/games.tsv)，含引擎版本、各步的退出码和秒数。
本表是各游戏引擎版本的出处。

### 内部错误

按以下几种找内部错误，结果在 [`internal.tsv`](migration-v2/results/internal.tsv)：
- `pet` 或它启动的 Godot 以 0、1、2 之外的退出码结束，或报告缺总计行；
- 超时；
- 报告中有“Internal compiler error”或“internal compiler error”；
- 反向转换的复核报出缺陷；
- 转回的文件与原文的差异不在已知改写之内。

结果：
- 迁移、构建和反向转换三步都以 0 或 1 结束，没有崩溃；
- 没有内部编译错误：120 个项目的构建都跑完，117 个以 1 结束，是因为留下了编译错误；
- 复核没有报出缺陷，120 个反向报告都是 `0 defect(s)`；
- 5 个项目的迁移超时，见下文；
- 另有差异的 17 个转回文件，逐个读过，都没有改变含义（见“往返”）。

**迁移超时。**
以下 5 个项目的迁移超过 1,200 秒，被结束，没有报告：

| 项目 | 脚本 | 导入（秒） |
|---|---:|---:|
| [Castlevania-Remnants-of-Darkness](https://github.com/GianImpr/Castlevania-Remnants-of-Darkness) | 871 | 15.5 |
| [wutw-public/wutw](https://github.com/max99x/wutw-public) | 860 | 26.5 |
| [Super-Mario-World-Remastered-Public](https://github.com/JHDev2006/Super-Mario-World-Remastered-Public) | 552 | 98.6 |
| [Freedom-Hunter](https://github.com/Freedom-Hunter/Freedom-Hunter) | 50 | 3.4 |
| [Microverse](https://github.com/KsanaDock/Microverse) | 30 | 454.7 |

脚本数是仓库中 `.gd` 文件的数目。
跑完的项目中最慢的迁移是 PVZ-Godot-Dream 的 877 秒（392 个脚本）和 threadbare 的 851 秒（224 个脚本）。
Microverse 不放插件时，导入 180 秒也没有结束，输出 4 万多行 TileSet 缺图块的错误。
所以它的超时很可能来自稀疏克隆缺图片，本文没有再核对。
其余 4 个的原因本文没有查明。

**导入的崩溃。**
125 个项目的导入都以 `3221225477`（`0xC0000005`）结束。
同一个项目不放插件时导入以 0 结束，所以崩溃只在载入本扩展时出现。
最小的复现是只有 `project.godot` 和插件的空项目：第一次 `--headless --import` 崩溃，第二次以 0 结束。
这是引擎的缺陷 godot#111048：扩展注册了类时，很快退出的编辑器在清理文档数据之后仍运行延后的回调（[issue](https://github.com/godotengine/godot/issues/111048)，修复 [PR #123658](https://github.com/godotengine/godot/pull/123658) 尚未合并）。
Petrichor 的待办已记有此事（[BACKLOG](https://github.com/YYF233333/Petrichor/blob/ec9a12a/BACKLOG.md)）。
导入本身已完成，之后的各步照常运行。

### 总体

| | 项目 | 迁移的脚本 | 第一方行数 | 留下的错误 | 每百行 | 各项目的中位数 |
|---|---:|---:|---:|---:|---:|---:|
| 调过规则的三个 | 3 | 415 | 29,513 | 2,583 | 8.8 | 2.4 |
| v1 的其余 9 个 | 9 | 693 | 61,142 | 2,490 | 4.1 | 3.2 |
| 工具未见过的 | 105 | 7,232 | 590,265 | 51,075 | 8.7 | 5.7 |
| **合计** | **117** | **8,340** | **680,920** | **56,148** | **8.2** | **5.7** |

表中只计迁移了脚本的项目。
超时的 5 个没有报告，另有 3 个项目的脚本都在 `addons/` 下，迁移 0 个。
工具共应用 67,352 个修复。

三个调过规则的游戏与 v1 最后一次测量（`194d609`）几乎相同：
- FPS 和 deck 仍是 11 个和 86 个错误；
- tanks 从 2,501 个降到 2,486 个，每百行 10.2 个。

tanks 一个游戏就占三者错误的 96%，所以三者合计的每百行高于各项目的中位数。

### 每百行的分布

117 个项目的每百行错误：
- 中位数 5.7，四分位数 2.85 和 8.45；
- 最少 0.8，最多 21.9。

| 每百行 | < 2 | 2–5 | 5–10 | 10–20 | ≥ 20 |
|---|---:|---:|---:|---:|---:|
| 项目 | 12 | 39 | 46 | 19 | 1 |

迁移了至少 20 个脚本的项目有 84 个，中位数 5.5。
其中最少的十个：

| 项目 | 引擎 | 脚本 | 行数 | 每百行 |
|---|---|---:|---:|---:|
| [tower-defense-godot4](https://github.com/quiver-dev/tower-defense-godot4) | 4.7 | 39 | 1,255 | 1.4 |
| [Resources-GDScript](https://github.com/Bitlytic/Resources-GDScript) | 4.3 | 46 | 1,534 | 1.5 |
| [godot-multiplayer](https://github.com/thegatesbrowser/godot-multiplayer) | 4.5 | 24 | 1,119 | 1.7 |
| [tower-defense-tutorial](https://github.com/quiver-dev/tower-defense-tutorial) | 4.1 | 30 | 1,049 | 1.7 |
| [godot-open-rpg](https://github.com/gdquest-demos/godot-open-rpg) | 4.7 | 42 | 2,803 | 1.8 |
| [deck_builder_tutorial](https://github.com/guladam/deck_builder_tutorial) | 4.3 | 116 | 4,701 | 1.8 |
| [top-down-action-rpg-template](https://github.com/noidexe/top-down-action-rpg-template) | 4.2 | 21 | 1,065 | 1.9 |
| [godot_open_star_fighter](https://github.com/teeeece/godot_open_star_fighter) | 4.0 | 39 | 2,361 | 1.9 |
| [comedot](https://github.com/InvadingOctopus/comedot) | 4.8 | 115 | 11,322 | 2.1 |
| [Strategy-GDScript](https://github.com/Bitlytic/Strategy-GDScript) | 4.2 | 26 | 699 | 2.1 |

最多的十个：

| 项目 | 引擎 | 脚本 | 行数 | 每百行 |
|---|---|---:|---:|---:|
| [yipiantian/Game](https://github.com/henjicc/yipiantian) | 4.7 | 131 | 24,001 | 21.9 |
| [sourceofmana](https://github.com/sourceofmana/sourceofmana) | 4.7 | 217 | 22,119 | 16.4 |
| [SonicWorldsNext](https://github.com/Techokami/SonicWorldsNext) | 4.3 | 100 | 9,323 | 16.2 |
| [youtd2](https://github.com/Praytic/youtd2) | 4.3 | 653 | 53,868 | 14.1 |
| [Godot-Roguelike-Tutorial](https://github.com/MateuSai/Godot-Roguelike-Tutorial) | 4.0 | 31 | 1,108 | 13.8 |
| [shotcaller-godot](https://github.com/spicylobstergames/shotcaller-godot) | 4.7 | 125 | 13,450 | 13.5 |
| [RhythiaRewrite](https://github.com/kermeow/RhythiaRewrite) | 4.2 | 75 | 4,088 | 13.4 |
| [Dororo](https://github.com/MelanTech/Dororo) | 4.4 | 28 | 1,499 | 13.4 |
| [starship-olympics/godot](https://github.com/notapixelstudio/starship-olympics) | 4.7 | 398 | 23,763 | 13.2 |
| [Godot-4-Tower-Defense-Template](https://github.com/ape1121/Godot-4-Tower-Defense-Template) | 4.3 | 21 | 905 | 12.2 |

yipiantian 的 5,247 个错误中，2,460 个是字典上的点号访问。

### 留下的错误按原因

括号中是结果文件 `cause` 列的值，原因的定义见 [v1](tool-migration.md#留下的错误按原因)。
“项目”一列是有这种错误的项目数。
例子取该原因中最大的模板的第一处。

| 原因 | 错误 | 占比 | 项目 | 例子 |
|---|---:|---:|---:|---|
| 从 `Variant` 转换（`variant`） | 11,564 | 20.6% | 109 | [Project-Heartbeat `Diagnostics.gd:74`](https://github.com/EIRTeam/Project-Heartbeat/blob/a9c1c0243bda1c010c958f9b636eb7f09d8b7e16/autoloads/Diagnostics.gd#L74) |
| 级联（`cascade`） | 9,430 | 16.8% | 80 | [youtd2 `action_build_tower.gd:53`](https://github.com/Praytic/youtd2/blob/d7532f35fe24d6f572348530f66f7a6421afe193/src/actions/action_build_tower.gd#L53) |
| 字典上的点号访问（`dictionary-member`） | 7,009 | 12.5% | 53 | [yipiantian `day_night.gd:257`](https://github.com/henjicc/yipiantian/blob/f816a91242d6bb607aeb80f1cd2c12507fee66b2/Game/atmosphere/day_night.gd#L257) |
| 没补上的 `.unwrap()`（`unwrap`） | 6,218 | 11.1% | 96 | [SonicWorldsNext `Hanger.gd:169`](https://github.com/Techokami/SonicWorldsNext/blob/d2e6212eac90327bd851188e8ef244e42da5cfd3/Scripts/Gimmicks/Hanger.gd#L169) |
| 静态类型缺少所访问的成员（`missing-member`） | 5,709 | 10.2% | 103 | [youtd2 `action_autocast.gd:27`](https://github.com/Praytic/youtd2/blob/d7532f35fe24d6f572348530f66f7a6421afe193/src/actions/action_autocast.gd#L27) |
| 未归类（`other`） | 5,159 | 9.2% | 105 | [starship-olympics `ArenaStyle.gd:5`](https://github.com/notapixelstudio/starship-olympics/blob/429667b873367e80c871a9a8f30f04b0b490e713/godot/combat/styles/ArenaStyle.gd#L5) |
| 经类名使用留在 GDScript 的类（`stays-gdscript`） | 2,388 | 4.3% | 27 | [sourceofmana `Stats.gd:8`](https://github.com/sourceofmana/sourceofmana/blob/50adcc7d30b5105fc8dbe4a2a2c2f1b5bbf30803/sources/actor/Stats.gd#L8) |
| 槽位：所试的类型通不过检查（`slot-unchecked`） | 1,921 | 3.4% | 76 | [tanks `abilities.gd:7`](https://github.com/P1X-in/tanks-of-freedom-ii/blob/dbe629ea05691599dde4fd65ab9a13b78a4ccfe1/scenes/abilities/abilities.gd#L7) |
| 本语言的规则（`rule`） | 1,656 | 2.9% | 81 | [Project-Heartbeat `MainMenu.gd:26`](https://github.com/EIRTeam/Project-Heartbeat/blob/a9c1c0243bda1c010c958f9b636eb7f09d8b7e16/menus/MainMenu.gd#L26) |
| 缺少的资源（`missing-resource`） | 1,655 | 2.9% | 65 | [starship-olympics `Minigame.gd:5`](https://github.com/notapixelstudio/starship-olympics/blob/429667b873367e80c871a9a8f30f04b0b490e713/godot/combat/minigames/Minigame.gd#L5) |
| 仓库中没有声明的名字（`undeclared`） | 1,345 | 2.4% | 22 | [starship-olympics `CPUShip.gd:47`](https://github.com/notapixelstudio/starship-olympics/blob/429667b873367e80c871a9a8f30f04b0b490e713/godot/actors/battlers/CPUShip.gd#L47) |
| 槽位：没有流入（`slot-no-inflow`） | 854 | 1.5% | 57 | [starship-olympics `Server.gd:69`](https://github.com/notapixelstudio/starship-olympics/blob/429667b873367e80c871a9a8f30f04b0b490e713/godot/Server.gd#L69) |
| 信号与函数的参数不符（`signature`） | 467 | 0.8% | 46 | [Genesis `analytics.gd:286`](https://github.com/judeudumullage/Genesis/blob/2afb86d90ff884955d4211e988994247f2c16ffc/scenes/analytics.gd#L286) |
| 其余九种 | 773 | 1.4% | | |
| **合计** | **56,148** | | | |

其余九种依次是 `null-literal`、`no-class-name`、`downcast`、`object-none`、`conversion`、`setter-parameter`、`setter-await`、`exported-scene` 和 `implicit-null`，分别为 326、148、110、96、58、14、10、8 和 3 个。
各项目的数目在 [`tool-migration/results-v2/causes.tsv`](tool-migration/results-v2/causes.tsv)。

迁移给没有 `class_name` 的类补上常量时，其后的行号后移。
所以结果文件中的行号是迁移后的行号，例子的链接已换成原文的行。

与 v1 相比（v1 的原因表是 `bbdd797` 的）：
- `variant` 和 `cascade` 仍是最大的两种，v1 合计 59%，这里 37%；
- `unwrap` 和 `missing-member` 在 v1 的三个游戏中不到 1% 和 3%，这里各占约一成，分布在八成以上的项目中；
- `no-class-name` 在 v1 是 tanks 的 339 个，这里只有 148 个。

### v1 未见的原因

v1 的规则只认得 v1 的报错文字。
直接套到 v2 上，`other` 占全部错误的 31.0%。
原因有两层：
- 0.3.0 改了撤回槽位的提示，如“as nothing flows into it”。认出新措辞后，`other` 降到 28.3%；
- v2 有 v1 没有的报错。本文给其中最大的三种补了规则，`other` 降到 9.2%。

补规则之前，每种按固定种子 `20261129` 从每个模板抽至多 50 处，读迁移后的那一行和报错。
抽样和读出的标签在 [`migration-v2/results/`](migration-v2/results/) 的 `samples-*.tsv`。

**字典上的点号访问（`dictionary-member`）。**
报错是 `Dictionary has no member "x"`，值的静态类型是 `Dictionary`。
53 个项目有这种错误，yipiantian 一个就有 2,460 个。
抽样的 50 处中：
- 32 处用点号读写字典的键，如 godot-tactical-rpg 的 `dict_entry.old`（[debug.gd:138](https://github.com/ramaureirac/godot-tactical-rpg/blob/cfe785e5b6f88fe8b24559616dfb9a3f8b433f6e/data/models/config/debug.gd#L138)）；
- 18 处读一个留在 GDScript 的类的 enum 值，如 PVZ-Godot-Dream 的 `CharacterRegistry.CharacterType`（[bullet_000_base.gd:11](https://github.com/hsk-dream/PVZ-Godot-Dream/blob/740691cf9b0ad02c7021efa4dae2ab5f86207585/scripts/bullet/bullet_000_base.gd#L11)）。

**经类名使用留在 GDScript 的类（`stays-gdscript`）。**
迁移的文件经类名用到一个留在 GDScript 的类。
报错有四种：
- `X (res://….gd) cannot be read`：用它作类型或调用它的静态函数，1,268 个；
- `X is a class of another language, which has no interfaces`，689 个；
- `X has no constant "y"`：读它的静态变量、静态函数或常量，243 个；
- `The autoload X (res://….gd) cannot be read`，188 个。

抽样的 200 处，X 都留在 GDScript，留下的原因（§6.6）是：
- 被另一个留下的文件经类名用到，138 处；
- 在留下的文件的继承树中，38 处；
- 在 `addons/` 下的插件中，13 处；
- 有 `@tool`，11 处。

例如 godot-open-rpg 的 `inventory.gd` 有 `@tool`，迁移的文件调用 `Inventory.restore()`（[ui_inventory.gd:14](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/ui/inventory/ui_inventory.gd#L14)）。

**仓库中没有声明的名字（`undeclared`）。**
报错是 `Unknown type "X"`、`Unknown base class "X"` 或 `Identifier "X" is not declared in the current scope`。
仓库的脚本、C# 文件和 `project.godot` 都没有声明 X。
抽样的 150 处中：
- 101 处是不在克隆中的插件、GDExtension 或引擎模块的类，如 Reia 的 GECS 插件的 `System`、godot-tiny-mmo 的 `SQLite`、voxelgame 的 `VoxelBuffer`；
- 35 处是原文本身没有声明的名字，如 starship-olympics 的旧脚本中的 `global` 和 `charge`；
- 14 处的来源本文没有查明，如 `_original_client` 的 `Identifier`。

godot-tactical-rpg 的 3 处另有来历：代码写的是 `TacticsControlsResource`，资源文件的头部仍记着改名前的 `TacticsControlResource`。
它们计入原文本身没有声明的名字。

**仍未归类的。**
`other` 中最大的模板都在 300 个上下：
- 场景为导出存的值与其类型不符，304 个和 242 个；
- `This preload loads this script again`，即 `preload` 成环，302 个；
- `%Name leads out of the scene, and no scene instances it`，301 个；
- `as only converts objects`，即对非对象的值用 `as`，254 个。

### 往返

| | 文件 |
|---|---:|
| 迁移的 | 8,340 |
| 未转回的 | 6,451 |
| 转回的 | 1,889 |
| 其中与原文相同 | 1,309 |
| 其中只差已知改写 | 563 |
| 其中另有差异 | 17 |

转回的比例是 22.6%，v1 的第二次运行是 29%。
转回的文件中，99% 与原文相同或只差已知改写。
每个项目的数字在 [`round-trip/results-v2/summary.tsv`](round-trip/results-v2/summary.tsv)。

未转回的原因：
- 迁移留下的编译错误，5,662 个；
- 所在继承树中有文件留下，695 个；
- 对留下文件的类级访问，92 个；
- 迁移写下了反向转换不能写回的写法，2 个。

最后一种在 v1 没有出现（[round-trip](round-trip.md#未转回的原因)）。
它的两个文件是：
- comedot 的 `cellData.get(coordinates)` 迁移成 `.unwrap_or(null)`，反向报 `GDScript has no T?? or Variant?` 和 `unwrap_or() of T? on more than a name` 尚未转换（[GridDictionary.gd:29](https://github.com/InvadingOctopus/comedot/blob/5a6cfce61eca87436b4ebcd635da6a86d228175e/Scripts/Data/GridDictionary.gd#L29)）；
- TowDownGame 的两个 `match` 每个分支都 `return`、没有 `_`，反向报“a match that returns on every path without _”尚未转换（[Utils.gd:127](https://github.com/SakuyaCN/TowDownGame/blob/898e2b0ad74583d97b914dd1fa5493e1d887b0d4/autoload/Utils.gd#L127)）。

反向转换留在 `.pet` 的文件面对转回的 GDScript 类，复核后共列出 3,856 个错误，分布在 77 个项目中。
这是 §6.6 写明的做法：不阻止写入，留给人修。
例如 deck 的 81 个中有 `Dictionary has no member "DMG_DEALT"`：留下的文件读 `modifier.gd` 的 enum 值，而它已转回 GDScript。

**另有差异的 17 个文件。**
逐个读过，含义都没有改变：
- 6 个只差指向留在本语言的文件的路径，如 `preload("../inventory_item_display.gd")` 转回 `….pet`。所指的文件留在 `.pet`，GDScript 照样加载它。§6.6 的已知改写没有列出这一种；
- 2 个把 `c.get_collider().apply_central_impulse(…)` 一类调用写成 `call("apply_central_impulse", …)`。这是 §6.6 对 `Object` 上按名调用的改写，GDScript 中同样按名分派；
- 3 个是 `[…] as Array[Rect2]` 和 `{…} as Dictionary[String, String]`，给外层无类型容器中的字面量写上类型。在 Godot 4.7.2 中试过：`const` 的这种内层数组本就带类型，两者相等；另一处的字典只被读取；
- 2 个是 threadbare 的 setter 中 `if animation_player:` 转回 `if is_node_ready() and is_instance_valid(animation_player):`。成员是 `@onready`，就绪前为 null，两种写法结果相同；
- 2 个是 `Callable(self, "f")` 写成 `self.f`，即改用方法本身，只是词法单元对齐不同；
- 2 个只多一对括号。

`round-trip/summarize.py` 另补了三种已知改写的模式，见“复现”。

### 用时

全部运行用时 2 小时 9 分钟，三个项目并行。
各步合计的秒数：

| 导入 | 迁移 | 构建 | 反向 | 合计 |
|---:|---:|---:|---:|---:|
| 1,239 | 13,531 | 3,765 | 3,762 | 22,296 |

迁移的中位数是 10.4 秒。
五个超时的项目各计 1,200 秒，占迁移合计的 44%。
跑完的项目中最慢的四个：

| 项目 | 脚本 | 迁移 | 构建 | 反向 |
|---|---:|---:|---:|---:|
| threadbare | 224 | 851 | 666 | 692 |
| SonicWorldsNext | 100 | 781 | 725 | 682 |
| PVZ-Godot-Dream | 392 | 877 | 203 | 267 |
| Super-Mario-Bros.-Remastered-Public | 370 | 765 | 269 | 290 |

脚本数相近的项目用时相差很大：youtd2 有 653 个脚本，迁移只用 465 秒。
tanks 的迁移用时 126 秒，v1 单独跑预演约 75 秒。
SonicWorldsNext 的三步都在 700 秒上下，构建和反向转换也要再打开项目。

## 结论

- 没有崩溃、内部编译错误或复核报出的缺陷。5 个项目的迁移超时，原因待查，其中 Freedom-Hunter 只有 50 个脚本。
- 2 个文件未转回，因为迁移写下了反向转换不能写回的写法。v1 没有这样的文件。
- 导入的崩溃是引擎的 godot#111048，只在载入扩展时出现，不影响结果。
- 117 个项目留下 56,148 个错误，每百行 8.2 个，各项目的中位数 5.7。工具未见过的项目中位数 5.7，调过规则的三个是 2.4。
- v1 的原因解释 72% 的错误。新出现的最大三种是字典上的点号访问、经类名使用留在 GDScript 的类和仓库中没有声明的名字，合计 19%。
- 1,889 个文件转回，99% 与原文相同或只差已知改写，另有差异的 17 个都没有改变含义。
- 迁移的用时差别很大，最慢的一步超过 800 秒。

## 0.3.1 的重跑（`1bd40303`，2026-11-30）

Petrichor 0.3.1 的迁移改写在 main 的 `1bd40303` 上齐备（[架构 §6.6](https://github.com/YYF233333/Petrichor/blob/1bd40303/docs/architecture.md#66-迁移工具)）。
本节用它在同样的 125 个项目上重跑，与上文的 0.3.0 比较。
本节只列计数。
验收按 owner 的裁定：持平的原因算通过（2026-12-01），改写暴露出的错误算挪动（2026-11-30）。

### 方法

1. **插件。** 由 `1bd40303` 构建打包的 `addons/petrichor`。版本号尚未改，`pet --version` 仍输出 `petrichor 0.3.0`。
2. **引擎。** 同上，Godot 4.7.2-stable（`ed1daf0`）。
3. **运行。** `round-trip/measure.py` 以 `--jobs auto --timeout 1200` 在新的工作目录中运行一次，进程优先级低于正常。
   - 0.3.0 中四步合计最慢的项目先起跑。
   - `--jobs auto` 按空闲内存决定同时运行几个项目，这次最多 10 个。
4. **归类。** 两个 `summarize.py` 写入各自的 `results-0.3.1/`，`games.py` 写入 [`migration-v2/results-0.3.1/`](migration-v2/results-0.3.1/)。
5. **比较。** [`migration-v2/compare.py`](migration-v2/compare.py) 对照 0.3.0 的结果，写入 [`migration-v2/compare-0.3.1/`](migration-v2/compare-0.3.1/)。
   - 一个位置是项目、`.pet` 文件和行号。行号减去迁移在其前补上的别名常量，常量取自 `added.tsv`。
   - 一个位置上若有别的原因的错误减少，该位置多出的错误都算挪动。改写暴露出的错误由此计为挪动（owner 2026-11-30 的裁定）。
   - 只多不少的位置列在 `new.tsv`，下文称“仅新”。

全部运行用时 1,761 秒，约 29 分钟。
起跑后的几分钟内，空闲内存一度降到 2.90 GB，此后不低于 5 GB。

### 合计

两次都有报告的 120 个项目：

| | 0.3.0 | 0.3.1 |
|---|---:|---:|
| 第一方行数 | 680,920 | 680,920 |
| 留下的错误 | 56,148 | 49,894 |
| 每百行 | 8.25 | 7.33 |
| 各项目每百行的中位数 | 5.7 | 4.9 |
| 在原位挪了原因的错误 | | 8,447 |

中位数取迁移了脚本的 117 个项目。
算上 0.3.0 超时的 4 个，重跑有 121 个项目迁移了脚本，留下 57,788 个错误，每百行 7.82。

0.3.0 超时、这次跑完的 4 个：

| 项目 | 脚本 | 行数 | 错误 | 每百行 | 迁移（秒） |
|---|---:|---:|---:|---:|---:|
| Microverse | 30 | 7,800 | 730 | 9.4 | 33 |
| Super-Mario-World-Remastered-Public | 507 | 26,557 | 3,698 | 13.9 | 303 |
| wutw-public/wutw | 353 | 20,073 | 3,159 | 15.7 | 288 |
| Freedom-Hunter | 48 | 3,294 | 307 | 9.3 | 20 |

每百行上升的项目有 5 个：

| 项目 | 每百行 | 错误 | 其中挪动 |
|---|---|---|---:|
| [Godot-2D-Action-Game](https://github.com/SakuyaCN/Godot-2D-Action-Game) | 5.35 → 5.51 | 170 → 175 | 27 |
| [godot-2d-builder/start-project-3](https://github.com/gdquest-demos/godot-2d-builder) | 7.33 → 7.60 | 106 → 110 | 52 |
| [godot-open-rts](https://github.com/lampe-games/godot-open-rts) | 12.00 → 12.06 | 835 → 839 | 365 |
| [museum-of-all-things](https://github.com/m4ym4y/museum-of-all-things) | 9.39 → 10.04 | 578 → 618 | 14 |
| [top-down-action-rpg-template](https://github.com/noidexe/top-down-action-rpg-template) | 1.88 → 2.07 | 20 → 22 | 0 |

- 前三个多出的主要是解包之后才看到的缺成员，如 Godot-2D-Action-Game 原文拼错的 `shiled_ui`。
- museum-of-all-things 的 `_grid`（`scenes/Hall.gd`）在 0.3.0 报“需要类型”。这次写成 `Node?`，40 多处 `_grid.set_cell_item()` 随之报 Node 没有这个方法。
- top-down-action-rpg-template 的 `dialog_box` 这次写了类型，于是它的 `show_dialog()` 和 `dialog_started` 报 Node 上没有。

### 留下的错误按原因

“挪入”是挪动的位置上多出的该原因错误，“挪出”是这些位置上少掉的。
“仅新”是只多不少的位置上该原因的错误。

| 原因 | 0.3.0 | 0.3.1 | 挪入 | 挪出 | 0.3.1 减挪入 | 仅新 |
|---|---:|---:|---:|---:|---:|---:|
| `variant` | 11,564 | 15,209 | 3,045 | 1 | 12,164 | 688 |
| `cascade` | 9,430 | 8,460 | 185 | 450 | 8,275 | 53 |
| `dictionary-member` | 7,009 | 2,471 | 0 | 3,077 | 2,471 | 3 |
| `unwrap` | 6,218 | 7 | 7 | 5,244 | 0 | 0 |
| `missing-member` | 5,709 | 11,145 | 4,996 | 20 | 6,149 | 562 |
| `other` | 5,159 | 4,036 | 165 | 35 | 3,871 | 62 |
| `stays-gdscript` | 2,388 | 2,388 | 0 | 0 | 2,388 | 5 |
| `slot-unchecked` | 1,921 | 1,482 | 10 | 34 | 1,472 | 30 |
| `rule` | 1,656 | 722 | 4 | 26 | 718 | 7 |
| `missing-resource` | 1,655 | 1,356 | 0 | 0 | 1,356 | 6 |
| `undeclared` | 1,345 | 1,345 | 0 | 0 | 1,345 | 1 |
| `slot-no-inflow` | 854 | 712 | 3 | 11 | 709 | 4 |
| `signature` | 467 | 209 | 0 | 7 | 209 | 0 |
| `null-literal` | 326 | 31 | 0 | 0 | 31 | 0 |
| `no-class-name` | 148 | 129 | 27 | 28 | 102 | 14 |
| `downcast` | 110 | 112 | 4 | 0 | 108 | 3 |
| `object-none` | 96 | 0 | 0 | 72 | 0 | 0 |
| `conversion` | 58 | 56 | 1 | 0 | 55 | 1 |
| `setter-parameter` | 14 | 3 | 0 | 0 | 3 | 1 |
| `setter-await` | 10 | 10 | 0 | 0 | 10 | 0 |
| `exported-scene` | 8 | 8 | 0 | 0 | 8 | 0 |
| `implicit-null` | 3 | 3 | 0 | 0 | 3 | 0 |
| **合计** | **56,148** | **49,894** | **8,447** | | | **1,440** |

各项目的数目在 [`compare-0.3.1/projects.tsv`](migration-v2/compare-0.3.1/projects.tsv)，各位置在 `moved.tsv` 和 `new.tsv`。

- 减去挪入后仍多于 0.3.0 的原因有两个：`variant` 多 600 个，`missing-member` 多 440 个。
- 两者的仅新错误是 688 个和 562 个。抽读其中 22 个：12 个是别处写上类型后暴露的，9 个是 `@parent`、`@owner` 或 `return None` 使行号偏移，1 个在修过的字面量旁。
- 持平的原因有五个：`stays-gdscript`、`undeclared`、`setter-await`、`exported-scene` 和 `implicit-null`。
- `downcast` 多 2 个，减去挪入后少 2 个。

### 内部错误

结果在 [`results-0.3.1/internal.tsv`](migration-v2/results-0.3.1/internal.tsv)：
- 0.3.0 的 5 个超时，4 个这次跑完了，没有超时；
- 没有内部编译错误：121 个构建以 1 结束，3 个以 0 结束；
- 复核没有报出缺陷，124 个反向报告都是 `0 defect(s)`；
- Castlevania-Remnants-of-Darkness 的迁移以引擎崩溃结束，见下文。

**Castlevania 的崩溃。**
迁移在 101 秒时以退出码 2 结束，报告缺总计行，构建和反向转换跳过。
`pet` 报无头编辑器以 -1 结束、没有结果，输出中是 Godot 的 `Program crashed with signal 11`。
原因在 Petrichor 的待办中（[BACKLOG](https://github.com/YYF233333/Petrichor/blob/7bb4c81a/BACKLOG.md)）：
- 稀疏克隆缺图片，引擎为它报约 19.6 万个错误；
- 编辑器的提示框为每个错误延后一次调用（`editor/gui/editor_toaster.cpp:154-157`，`ed1daf0`）；
- 消息队列满后，统计信息销毁消息而不释放其页，下一次清空时崩溃（`core/object/message_queue.cpp:347-440`）。

带全部文件的克隆不报这些错误。
0.3.0 的这个项目是超时。

**导入的崩溃。**
101 个项目的导入以 0 结束，24 个以 `3221225477`（`0xC0000005`）结束。
0.3.0 的 125 个都以后者结束（见上文 0.3.0 的“导入的崩溃”）。
本文没有查这次少了的原因。

### 往返

两次都有报告的 120 个项目：

| | 0.3.0 | 0.3.1 |
|---|---:|---:|
| 转回的 | 1,889 | 2,044 |
| 其中与原文相同 | 1,309 | 1,361 |
| 其中只差已知改写 | 563 | 672 |
| 其中另有差异 | 17 | 11 |
| 复核报出的缺陷 | 0 | 0 |
| 复核列出的错误 | 3,856 | 4,532 |

全部 125 个项目迁移 9,278 个文件，转回 2,163 个。
其中 1,449 个与原文相同，701 个只差已知改写，13 个另有差异。
每个项目的数字在 [`round-trip/results-0.3.1/summary.tsv`](round-trip/results-0.3.1/summary.tsv)。

**第一次归类。**
0.3.1 有四种改写，`round-trip/summarize.py` 起初认不出。
第一次归类时，120 个项目中另有差异的是 21 个：
- 比 0.3.0 新出 6 个，逐个读过，见下表；
- 少了 2 个，Project-Heartbeat 和 abyssal-walker 各 1 个。

| 文件 | 原文 → 转回 | 含义 |
|---|---|---|
| Godot-4-Tower-Defense-Template [`Data.gd:93`](https://github.com/ape1121/Godot-4-Tower-Defense-Template/blob/cfdbf5e9bf92c24561fc1ad39d8a1a390a3c5a27/Scenes/main/Data.gd#L93) | 常量字典中的 `{"name": "Damage"}` 写成 `{…} as Dictionary[String, String]` | 相同。常量只读，值不变，只有 `is_typed()` 一类反射不同 |
| OpMon [`Enumerations.gd:56`](https://github.com/OpMonTeam/OpMon/blob/9cea69106ab6b6f876cceceec31dfdd0f9988c62/Objects/Enumerations.gd#L56) | 常量 `TYPE_EFFECTIVENESS` 的内层数组写成 `[…] as Array[float]` | 相同。元素本都是浮点字面量 |
| GodotProjectZero [`enemy_texture.gd:37`](https://github.com/TinyTakinTeller/GodotProjectZero/blob/1ea0458cbe1b4f1bee9981491d7be6401adc3ac7/scenes/ui/screen/darkness_screen/enemy/enemy_texture/enemy_texture.gd#L37) | `_display_mode(1, 1, 0, 0)` 写成 `_display_mode(bool(1), …)` | 相同。参数写着 `bool`，GDScript 在此同样转换 |
| Legacy_SM63Redux [`wooden_platform.gd:10`](https://github.com/Redux-Team/Legacy_SM63Redux/blob/cde0b9e748d3c7c0827eff644120aae027dfb80c/classes/solid/wooden_platform/wooden_platform.gd#L10) | setter 中 `if safety_net == null:` 写成 `if not (is_node_ready() and is_instance_valid(safety_net)):` | 相同。成员是 `@onready`，就绪前两者都为真，就绪后相等 |
| opengs [`map_mode.gd:91`](https://github.com/Thomas-Holtvedt/opengs/blob/06838d963cac06b4d345baa6cfe1293a1a237e88/map/map_mode.gd#L91) | `var lookup: Color = d.get(k, null)` 和 `if lookup:` 写成 `var lookup = d.get(k)` 和 `if lookup != Color():` | 键存在时相同。键不存在时两者都报脚本错误，原文在 91 行，转回在 93 行 |
| Super-Mario-Bros.-Remastered-Public [`ChallengeModeHandler.gd:95`](https://github.com/JHDev2006/Super-Mario-Bros.-Remastered-Public/blob/7fe1ff7340ec7fd8ace6854faa0e620dd7dba05a/Scripts/Classes/Singletons/ChallengeModeHandler.gd#L95) | `var target` 写成 `var target: Array[Array]` | **不同**，是反向转换的缺陷 |

前五个是 0.3.1 的已知改写，只是词法单元的模式没有认出。
opengs 的 `Color?` 是值类型的 `T?`，GDScript 写不出，所以不写类型。

**SMB 的缺陷。**
`check_for_achievement()` 把三个常量之一赋给 `target`。
常量以 `:=` 声明，外层字面量没有类型，内层写成 `[…] as Array[int]`。
GDScript 把这样的常量读作无类型的 `Array`。
所以赋给 `Array[Array]` 时，Godot 4.7.2 报 `Trying to assign an array of type "Array" to a variable of type "Array[Array]"`（`modules/gdscript/gdscript_vm.cpp:1454`，`ed1daf0`）。
只有收齐全部红币时，这个函数才运行到这一行。
按同样的模式扫描全部转回的文件，只有这一处把这样的值赋给写了类型的位置。

Petrichor 在 `7bb4c81a` 中修了它：类的常量以带类型容器的字面量初始化时，转回时写上类型。
修复后单独重跑 SMB：
- 84 个文件转回，复核没有缺陷；
- `ChallengeModeHandler.gd` 运行无误；
- 它唯一的另有差异是 `summarize.py` 在重复的 `[0, 0, 0, 0]` 上对齐错位，含义不变。

**补上的模式。**
`round-trip/summarize.py` 随后认出这四种改写：
- 写了 `bool` 的位置上的 `bool(x)`；
- setter 中先判 `is_node_ready()` 的 `@onready` 成员的空值判断；
- 放进嵌套容器的字面量写成 `[…] as Array[T]` 或 `{…} as Dictionary[…]`；
- 值类型的 `T?` 不写类型（`optional-value-untyped`）。

重新归类后，120 个项目中另有差异的是 11 个，都是 0.3.0 已逐个读过的文件。
除上表的六个外，另有 7 个文件随之归入只差已知改写：
- 4 个在 0.3.0 已读过，是 threadbare 的两个 setter 和 godot-2d-builder 的两个 `as Array[Rect2]`；
- 3 个在 0.3.0 超时的 Microverse 和 SMW 中，读过，是放进嵌套容器的字面量。

全部 125 个项目中另多 2 个另有差异，在 0.3.0 超时的项目中：
- SMW 的 `sprite_test.gd` 只差指向 `.pet` 的路径，与 0.3.0 的 6 个同类；
- wutw 的 `assert(related_button)` 写成 `assert(is_instance_valid(related_button))`，是真值判断，只是对齐不同。

已提交的 `results-0.3.1` 出自 `1bd40303`，其中 SMB 的这个文件算作只差已知改写。
写下的类型是已知改写，`summarize.py` 看不出它在运行时失败。

### 用时

各步合计的秒数：

| 导入 | 迁移 | 构建 | 反向 | 合计 |
|---:|---:|---:|---:|---:|
| 2,211 | 4,619 | 2,042 | 2,373 | 11,245 |

迁移的中位数是 10.0 秒。
这次最多 10 个项目同时运行，0.3.0 是 3 个，所以各步的秒数不能直接比较。
最慢的一步是 Microverse 的导入，658 秒。
迁移最慢的是 PVZ-Godot-Dream 的 381 秒，其次是 starship-olympics 的 323 秒。

### 位置归属的局限

**补上的行，报告只给出一部分。**
`added.tsv` 只有别名常量，报告不给出另外三种补行：
- `@owner(T)` 和 `@parent(T)` 让整个文件下移一行；
- `return None` 让其后的行下移。

两种方法估计受影响的文件：
- 按报告的修复计数，25 个项目两次的补行不同。重跑最多多出 18 处 `@parent`、16 处 `@owner` 和 10 处 `return None`，所以至多约 44 个文件错开；
- 按错误比对，17 个文件的错误整体下移一行后吻合得更多。例如 SonicWorldsNext 的 `Hanger.gd` 下移后吻合 18 处，原位只吻合 1 处。

在这些文件中，挪动少算，仅新多算。

**位置只看一行。**
改写在别处补写了类型，错误在使用处冒出，这样的错误计入仅新。

**读过的 22 处仅新。**
按 `new.tsv` 中位置数从多到少取项目，每个项目取第一处和居中的一处，不是随机抽样：
- 12 处是别处补写了类型，错误在使用处冒出，如 museum-of-all-things 的 `_grid`；
- 9 处是行号错开一行，如 SonicWorldsNext 补了 `@parent(Node2D)` 的 `Hanger.gd`；
- 1 处是补上 `None` 的类型之后，下一行冒出 `This is not a constant expression`（PVZ-Godot-Dream 的 `sound_manager.gd:52`）。

## 局限

- **克隆只有文本文件。** 缺图片、音频、模型，也缺不在仓库中的插件和二进制文件。
  - 由此留下的错误计入 `missing-resource` 和 `undeclared`。
  - 缺图片的 TileSet 让有的项目打开得很慢，用时因此偏高。
- **一次运行。** 用时只量了一次，三个项目并行，机器上还有别的进程。
- **超时的 5 个项目没有结果。** 它们的错误和往返都不在合计中。
- **归类是机械的。** v2 只补到最大的三种新报错，其余新模板留在 `other`。
- **第一方插件不迁移。** 工具不迁移 `res://addons/` 下的插件（§6.6），所以它们不计入。
- **导入的输出没有保存。** 导入都以同一个退出码结束，从退出码看不出别的失败。

## 复现

本调查需要语料以外的两样输入，所以 `reproduce.py` 不运行它：
- Godot 4.7.2-stable 的官方编辑器（提交 `ed1daf0`）；
- Petrichor 0.3.0 的发布包 `petrichor-0.3.0-addon.zip` 中的 `addons/petrichor`。

```
python fetch.py v2
set CORPUS_MANIFEST=corpus/v2.json
python surveys/round-trip/measure.py <godot> <addons/petrichor> corpus/v2 --work work/v2-migration --jobs 3 --group game
python surveys/tool-migration/summarize.py corpus/v2 work/v2-migration/run 0.3.0 --suffix .forward.txt --out surveys/tool-migration/results-v2
python surveys/round-trip/summarize.py corpus/v2 work/v2-migration 0.3.0 --out surveys/round-trip/results-v2
python surveys/migration-v2/games.py corpus/v2 work/v2-migration
python surveys/migration-v2/sample.py corpus/v2 work/v2-migration --cause dictionary-member
```

`measure.py` 把副本放在 `work/v2-migration/imported/` 和 `run/`，git 忽略这个目录。
`sample.py` 对 `undeclared` 和 `stays-gdscript` 同样运行。它重抽同样的样本，`label` 一列是阅读的结果，重抽时为空。

本文对脚本的改动：
- `round-trip/measure.py` 加了 `--group`、构建一步、各步的计时和超时；
- `tool-migration/summarize.py` 读往返的正向报告，认出 0.3.0 的提示措辞和三种新原因，路径可以含空格；
- `round-trip/summarize.py` 读 0.3.0 以提示列出的拒绝原因，认出三种已知改写的新模式（`!x` 的真值判断、`Callable(self, "f")` 写成 `self.f`、对齐不同的写下的类型），并把指向 `.pet` 的路径命名为 `path-to-pet`。

这些改动只重新归类原来落入 `other` 的错误和差异块。
v1 已提交的结果中没有 `other`，所以不变。
在 v1 工作目录中现存的报告上核对过：
- `round-trip/summarize.py` 改动前后的输出相同；
- 现存的三份 v1 预演报告出自 `194d609`，已是新措辞。`tool-migration/summarize.py` 改动后把其中 417 个 `other` 的 414 个归入槽位的原因，其余输出相同。

**0.3.1 的重跑。**
插件换成由 Petrichor `1bd40303` 构建的 `addons/petrichor`：

```
set CORPUS_MANIFEST=corpus/v2.json
python surveys/round-trip/measure.py <godot> <addons/petrichor> corpus/v2 --work work/v2-0.3.1 --jobs auto --timeout 1200 --group game --before surveys/migration-v2/results/games.tsv
python surveys/tool-migration/summarize.py corpus/v2 work/v2-0.3.1/run 1bd4030 --suffix .forward.txt --out surveys/tool-migration/results-0.3.1
python surveys/round-trip/summarize.py corpus/v2 work/v2-0.3.1 1bd4030 --out surveys/round-trip/results-0.3.1
python surveys/migration-v2/games.py corpus/v2 work/v2-0.3.1 --results results-0.3.1 --out surveys/migration-v2/results-0.3.1
python surveys/migration-v2/compare.py surveys/migration-v2/results,surveys/tool-migration/results-v2 surveys/migration-v2/results-0.3.1,surveys/tool-migration/results-0.3.1 --out surveys/migration-v2/compare-0.3.1
```

重跑对脚本的改动：
- `round-trip/measure.py` 加了 `--jobs auto` 和 `--before`。`--before` 读一次较早运行的 `games.tsv`，慢的项目先起跑，并预留更多内存；
- `migration-v2/games.py` 加了 `--results` 和 `--out`，并列出迁移补上的别名常量（`added.tsv`）；
- `migration-v2/compare.py` 比较两次运行；
- `round-trip/summarize.py` 认出 0.3.1 的已知改写。

这次重跑时 `--before` 尚未加入，起跑的顺序由一个调用 `measure.py` 的脚本给出，与 `--before` 的相同。
所以这次的内存预留是旧的规则：每个项目在起跑后 60 秒内预留 1.5 GB。
