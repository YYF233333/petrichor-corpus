# 调查：setter 中的 await

[English](async-setters.en.md)

**2026-12-02** · 关联：[语言规范](https://github.com/YYF233333/Petrichor/blob/main/docs/language-spec.zh.md) §4.4、§6.5；[godot-proposals#15822](https://github.com/godotengine/godot-proposals/issues/15822)

## 问题

GDScript 的函数体含 `await` 时，这个函数就是协程。属性的 setter 和 getter 也可以是协程。

godot-proposals#15822 提议：协程 getter 和 setter 在 4.x 给出警告，在 5.x 报错。它给 setter 的替代写法是：setter 同步存值，再调用一个不被等待的协程。

本调查回答四个问题：

1. 真实代码中有多少 getter 和 setter 含 `await`？
2. 这些 setter 在第一个 `await` 之前还是之后存下属性的值？
3. 在 `await` 之后写入属性的 setter，有没有写在那里的理由？
4. 协程 getter 在运行时得到什么？

Petrichor 允许 setter 是协程（§4.4）。必须赋值的成员要在 `await` 之前存值（§6.5）。两条都由 [1643a12](https://github.com/YYF233333/Petrichor/commit/1643a1294dd1ec211c412ace165fbf2e4edc9095) 定下，本调查为它们提供依据。

## 语料

- 主要结果来自 corpus v2：199 个仓库，不含参照仓库 Ring。
- 只计第一方代码，每仓库最多 20,000 行，共 14,235 个文件、1,376,544 行。
- 人写子集是其中的 185 个仓库，结果在 [`results-v2-human/`](async-setters/results-v2-human/)。
- corpus v1 的结果在 [`results/`](async-setters/results/)，CI 每次推送时复现它。
- 引擎源码对照 Godot master 的 [`277de86`](https://github.com/godotengine/godot/tree/277de86547d2db2477cf1c3bc4135c801bb064d0)。
- 运行时探针用的是由 Godot 4.7.2-stable（`ed1daf0`）编出的构建。

## 方法

- [`setters.py`](async-setters/setters.py) 复用 [`property-accessors/extract.py`](property-accessors/extract.py) 找出属性的访问器。内联的 `set(value):` 和具名的 `set = f` 都算。
- 访问器体去掉字符串和注释后含 `await`，就计入。
- 对每个 setter，取源码顺序中的第一个 `await`，按缩进判断存值的位置：
  - 存值语句所在的块包住这个 `await`，算作之前存值；
  - 存值语句只在这个 `await` 之后，算作之后存值。
- 存值指给属性名或 `_属性名` 赋值，含复合赋值、下标赋值和修改容器的方法调用。
- 由存值位置得出两项检查各会报出哪些 setter：
  - 检查一：有路径到达 `await` 时还没存值；
  - 检查二：有存值发生在某个 `await` 之后。
- 两项检查报出的 47 个 setter 全部经阅读，标签在 [`labels.tsv`](async-setters/labels.tsv)。
- 协程 getter 的运行时行为由 [`getter_probe/`](async-setters/getter_probe/) 实测。

## 结果

### 计数

| 项 | 个数 |
|---|---|
| 含 `await` 的 getter | 0 |
| 含 `await` 的 setter | 186，分布在 25 个仓库，其中 149 个属于导出属性 |
| 只在第一个 `await` 之前存值 | 139（75%） |
| 之前存值，`await` 之后又写 | 4 |
| 只在 `await` 之后存值 | 39 |
| 从不存值 | 4 |
| 检查一报出 | 43 |
| 检查二报出 | 43 |
| 两项检查合计报出 | 47 |

- 第一个 `await` 等的大多是 `ready`，共 174 个。其余等帧 4 个，等别的信号 6 个，等计时器和协程调用各 1 个。
- 包住它的条件以 `not is_inside_tree()`（133）和 `not is_node_ready()`（28）为主。判断成员为空的 11 个，其他条件 8 个，无条件 5 个。
- 每个 setter 的分类见 [`results-v2/setters.tsv`](async-setters/results-v2/setters.tsv)，计数见 [`results-v2/summary.txt`](async-setters/results-v2/summary.txt)。

主流写法是：先存值；节点还没就绪时等 `ready`；再把值同步到子节点（[gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31)）。

```gdscript
@export var animation_scene: PackedScene:
	set(value):
		animation_scene = value

		if not is_inside_tree():
			await ready
		# 实例化场景，挂到子节点下
```

### 挂起后才写入的理由

两项检查报出的 47 个按阅读分为七类：

| 标签 | 个数 | 写法 |
|---|---|---|
| habit | 32 | 防护写在开头，存值在它之后。把存值挪到防护之前，行为不变 |
| clamp | 5 | 按其他属性或子节点规整数值 |
| validate | 1 | 子节点有这段动画才存下名字 |
| delay | 1 | 受击动画播完才存血量 |
| reset | 3 | 先存值，就绪后校验，不合要求时复位 |
| pulse | 1 | 先置位，计时器到后翻转 |
| forward | 4 | 值只交给子节点，属性保持默认值 |

- habit 出自四个项目：godot-port 22 个，deck_builder_tutorial 8 个，starship-olympics 和 godot-visual-effects 各 1 个。
- deck_builder_tutorial 的调用方都先 `add_child` 再写属性，所以这些 setter 运行时不会挂起（[hand.gd:12-14](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/ui/hand.gd#L12-L14)）。防护只在场景存了导出值时起作用（[card_ui.gd:81](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/card_ui/card_ui.gd#L81)）。
- clamp 的一例是 `selected` 按 `options.size()` 钳制（[OptionButtonEx.gd:44](https://github.com/unknown-horizons/godot-port/blob/fa0d5146162ae2e0bc8966a0254c6a2c4585dc54/Assets/UI/BasicControls/OptionButtonEx.gd#L44)）。场景依次载入导出值，过早钳制可能对着还空着的 `options` 进行。
- 存原值在前、规整在后，也能做到 clamp 和 validate 的效果。这样写由检查二报出，不再由检查一报出。

### 挂起后写入的风险

挂起后写入属性，有两种情形会得出意外的值。以下情形由阅读得出，未运行验证。

- 只在挂起后存值时，写入处之后、恢复之前读到的是旧值。39 个这样的 setter 都是如此。
- delay 一例由此少扣血量。它在受击动画播完后才存血量（[unit.gd:82](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/unit/unit.gd#L82)）。调用方写 `child.health -= 1`（[units.gd:69](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/battle/nodes/units/units.gd#L69)）。动画播完前再次受击时，第二次读到旧值，少扣一次。
- 两次写入启动的协程交错执行时，先启动的那个可能在后面覆盖新值：
  - pulse 的 setter 置位后等 `lifetime` 秒再翻转（[mesh_streak.gd:36](https://github.com/catprisbrey/Cats-Godot4-Modular-Souls-like-Template/blob/d8bceffc5bf4afe585a3a926fd9aa60ebd26e001/utility%20scripts/mesh_streak.gd#L36)）。计时中再写一次 `true`，第一个计时器到时把它翻成 `false`，第二个到时又翻回 `true`，之后一直保持。
  - reset 的一例在恢复后按参数 `value` 校验（[phantom_camera_2d.gd:1855](https://github.com/ramokz/phantom-camera/blob/21d3762492e2dc51b448f55438b89b3c19349f96/addons/phantom_camera/scripts/phantom_camera/phantom_camera_2d.gd#L1855)）。就绪前先写空路径、再写有效路径时，前一次恢复后把属性置空，盖掉后一次写入的路径。
- 恢复后读属性本身、不读参数的写法不受第二种情形影响，如 [gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31)。

### 引擎行为

- 给带 setter 的成员赋值时，GDScript 调用 setter 并丢弃返回值（[`gdscript_compiler.cpp:1364-1369`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364-L1369)）。
- 按名写入时同样丢弃返回值（[`gdscript.cpp:1563-1567`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript.cpp#L1563-L1567)）。
- 协程在第一处挂起时返回 `GDScriptFunctionState`（[`gdscript_vm.cpp:2602-2655`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_vm.cpp#L2602-L2655)）。
- 所以协程 setter 运行到第一处挂起时，写入处就接着执行，`GDScriptFunctionState` 不会流到写入处。其余部分之后执行，如同一个不被等待的协程。
- 在 setter 之外给本类的成员赋值也会调用 setter（[`gdscript_compiler.cpp:1364`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364)）。所以另一个协程在挂起后写入属性时，会再走一次 setter，成为一次独立的写入。

### 协程 getter

getter 挂起时，读属性的一方立即得到 `GDScriptFunctionState`，而不是 getter 的返回值。实测结果如下（[`output.txt`](async-setters/getter_probe/output.txt)）：

| 情形 | 结果 |
|---|---|
| 无类型属性，或按名 `get("i")` | 得到 `GDScriptFunctionState`，不报错 |
| `int` 属性赋给 `var c: int` | `c` 装着 `GDScriptFunctionState`，不报错 |
| `int` 属性加 1 | 得到对象 id 加 1 |
| `Transform3D` 属性读 `.origin` | 进程崩溃 |

GDScript 的分析器对 getter 中的 `await` 不作检查。

## 结论

- 协程 getter 在语料中没有出现。它在运行时总得到错误的值，带类型时还破坏类型保证。禁止它不影响真实代码。
- 协程 setter 有确定的含义：写入处在第一处挂起时继续，其余部分如同不被等待的协程。
- 186 个协程 setter 中，139 个（75%）只在挂起前存值。写入处继续时，属性已是新值。
- 两项按路径的检查共报出 47 个（25%）：
  - 32 个是习惯写法，把存值挪到防护之前即可；
  - 4 个只把值交给子节点；
  - 11 个有写在挂起后的理由。其中 delay 会少扣血量，pulse 和 phantom-camera 的 reset 会被交错的协程覆盖新值。
- 禁止协程 setter 时，186 个都要把挂起后的部分拆成另一个函数。拆出的函数中，写入属性要经过 setter，两项检查便无法把它与引起它的那次写入联系起来。
- 另有一处调用方直接等待具名 setter（[fog.gd:32](https://github.com/endlessm/threadbare/blob/9bfcd190fcf0e84c2d609c283b2e7f7c3e5ff3aa/scenes/game_elements/fx/fog/components/fog.gd#L32)），禁止后它也要改写。

## 局限

- 存值位置只看源码顺序中的第一个 `await`，按缩进判断，不分路径。含多个 `await` 的 3 个 setter 经阅读，分类无误。
- 只看 setter 体内的直接赋值，看不到经其他方法的写入。
- 每仓库最多计 20,000 行。大仓库只计抽中的文件，例如 the-mirror 的 `seat_controller.gd` 不在其中。
- 风险情形由阅读得出，未运行验证。
- 探针只在 Windows 的一个构建上运行过。

## 复现

```
python fetch.py
python reproduce.py async-setters
python fetch.py v2 --jobs 4
python rerun.py v2 async-setters
python rerun.py v2 async-setters --human-only
```

getter 探针需要一个 Godot 4.7 编辑器，情形名见 [`probe.gd`](async-setters/getter_probe/probe.gd)：

```
godot --headless --path surveys/async-setters/getter_probe --script probe.gd -- int_add
```
