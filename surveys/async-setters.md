# 调查：setter 中的 `await`

[English](async-setters.en.md)

**2026-12-02** · 关联：[语言规范](https://github.com/YYF233333/Petrichor/blob/main/docs/language-spec.zh.md) §4.4、§6.5

## 问题

GDScript 函数体里只要出现 `await`，该函数就成为协程；属性的 getter 和 setter 也不例外。

协程 getter 和 setter 是否该给出警告或报错，是 GDScript 尚未定下的设计问题。若不允许协程 setter，替代写法是在 setter 中同步存值，再调用一个不等待的辅助协程。

本调查在真实项目代码上回答四个问题：

1. 现有代码里有多少含 `await` 的 getter 和 setter？
2. 这些 setter 是在首次 `await` 之前还是之后给属性存值？
3. 在 `await` 之后才写属性的 setter，为什么要那样写？
4. 读取协程 getter 在运行时会得到什么？

Petrichor 允许协程 setter（§4.4），同时要求必须赋值的成员在首次 `await` 前完成存值（§6.5）。这两条规则由 [1643a12](https://github.com/YYF233333/Petrichor/commit/1643a1294dd1ec211c412ace165fbf2e4edc9095) 定下，本调查为它们提供依据。

## 语料

主要结果来自 corpus v2 的 199 个公开 Godot 4 仓库（不含合成测试仓库 Ring）。统计范围限于第一方 GDScript 代码，每个仓库最多抽取 20,000 行，共计 14,235 个文件、1,376,544 行。剔除 AI 生成的项目后还剩 185 个仓库，对应结果在 [`results-v2-human/`](async-setters/results-v2-human/)；早期 corpus v1 的结果在 [`results/`](async-setters/results/)，每次推送由 CI 自动复现。

下文的引擎源码行号对照 Godot `master` 的 [`277de86`](https://github.com/godotengine/godot/tree/277de86547d2db2477cf1c3bc4135c801bb064d0)，getter 运行时实测基于 Godot 4.7.2-stable（`ed1daf0`）构建。

## 方法

[`setters.py`](async-setters/setters.py) 复用 [`property-accessors/extract.py`](property-accessors/extract.py) 提取属性访问器（内联 `set(value):` 和具名 `set = f` 均包含在内），去掉字符串字面量和注释后筛出函数体含 `await` 的访问器。

对每个命中的 setter，脚本取源码顺序中的第一个 `await`，按缩进判断属性存值的位置：存值语句所在的块包住该 `await` 记为挂起前存值，只在 `await` 之后出现记为挂起后存值。给属性名或 `_属性名` 赋值都算存值，包括复合赋值、下标写入以及修改容器的方法调用。

根据存值位置，可以衡量针对协程 setter 的两项静态检查各自会报出哪些案例：

- 检查一：存在到达 `await` 前尚未给属性存值的路径；
- 检查二：`await` 之后仍有对属性的写入。

两项检查合计报出的 47 个 setter 均逐一人工阅读，分类标签记在 [`labels.tsv`](async-setters/labels.tsv)。协程 getter 的运行时表现由 [`getter_probe/`](async-setters/getter_probe/) 实测。

## 结果

### 计数

| 项 | 个数 |
|---|---|
| 含 `await` 的 getter | 0 |
| 含 `await` 的 setter | 186（分布在 25 个仓库，其中 149 个属于 `@export` 属性） |
| 只在首次 `await` 前存值 | 139（75%） |
| `await` 前存值、之后又写 | 4 |
| 只在 `await` 后存值 | 39 |
| 从不存值 | 4 |
| 检查一报出 | 43 |
| 检查二报出 | 43 |
| 两项检查合计报出 | 47 |

首次 `await` 等待的目标绝大多数是 `ready`（174 个），其余为等帧（4 个）、等其他信号（6 个）、等计时器（1 个）和等协程调用（1 个）。外层条件主要是 `not is_inside_tree()`（133 个）和 `not is_node_ready()`（28 个），另有判成员为空 11 个、其他条件 8 个、无条件直接挂起 5 个。逐条分类与源码链接见 [`results-v2/setters.tsv`](async-setters/results-v2/setters.tsv)，汇总计数见 [`results-v2/summary.txt`](async-setters/results-v2/summary.txt)。

最普遍的惯用写法是先存下属性值，若节点尚未就绪则等待 `ready`，随后再把值同步给子节点（[gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31)）：

```gdscript
@export var animation_scene: PackedScene:
	set(value):
		animation_scene = value

		if not is_inside_tree():
			await ready
		# 实例化场景，挂到子节点下
```

### 挂起后才写入的理由

两项检查报出的 47 个 setter 经人工阅读可分为七类：

| 标签 | 个数 | 写法 |
|---|---|---|
| `habit` | 32 | 就绪判断写在开头、存值写在后面；把存值挪到判断之前不改变行为 |
| `clamp` | 5 | 依赖其他属性或子节点把数值钳制到合法范围 |
| `validate` | 1 | 子节点存在对应动画时才存下动画名 |
| `delay` | 1 | 受击动画播完后才更新血量 |
| `reset` | 3 | 先存值，就绪后校验，不合法时复位 |
| `pulse` | 1 | 先置位，计时器结束后翻转回去 |
| `forward` | 4 | 只把值转发给子节点，自身属性保持默认值 |

32 个 `habit` 来自四个项目：`godot-port` 22 个、`deck_builder_tutorial` 8 个、`starship-olympics` 和 `godot-visual-effects` 各 1 个。其中 `deck_builder_tutorial` 的代码调用方都是先 `add_child` 再写属性（[hand.gd:12-14](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/ui/hand.gd#L12-L14)），运行时并不会挂起，开头的就绪判断只在场景加载导出属性时起作用（[card_ui.gd:81](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/card_ui/card_ui.gd#L81)）。

`clamp` 的一例是按 `options.size()` 钳制 `selected`（[OptionButtonEx.gd:44](https://github.com/unknown-horizons/godot-port/blob/fa0d5146162ae2e0bc8966a0254c6a2c4585dc54/Assets/UI/BasicControls/OptionButtonEx.gd#L44)）：场景实例化时按顺序逐个赋导出属性，若在 `ready` 前过早钳制，`options` 可能还是空的。其实 `clamp` 和 `validate` 都可以改成先存下原始值、等 `ready` 后再规整或回退；这样改写后检查一不再报错，但仍会被检查二报出。

### 挂起后写入的风险

在 `await` 之后写属性有两类潜在问题（以下情形均由阅读源码得出，未实际运行原项目验证）：

1. 挂起期间读到旧值。39 个只在挂起后存值的 setter 在调用返回后、协程恢复前读取该属性，拿到的都是旧值。`delay` 那一例会因此丢伤害：它在受击动画播完后才写回 `health`（[unit.gd:82](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/unit/unit.gd#L82)），而调用方写的是 `child.health -= 1`（[units.gd:69](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/battle/nodes/units/units.gd#L69)）；动画还没播完就再次受击时，第二次扣血读到旧的 `health`，等于少扣一点伤害。
2. 多次写入启动的协程交错，旧协程覆盖新值。`pulse` 的 setter 把属性置位后等 `lifetime` 秒再翻转（[mesh_streak.gd:36](https://github.com/catprisbrey/Cats-Godot4-Modular-Souls-like-Template/blob/d8bceffc5bf4afe585a3a926fd9aa60ebd26e001/utility%20scripts/mesh_streak.gd#L36)）：若计时未结束时又写一次 `true`，第一个计时器到点会提前把它关成 `false`，第二个计时器到点又把它翻回 `true` 并一直保持。`reset` 中也有一例在恢复后拿形参 `value` 做校验（[phantom_camera_2d.gd:1855](https://github.com/ramokz/phantom-camera/blob/21d3762492e2dc51b448f55438b89b3c19349f96/addons/phantom_camera/scripts/phantom_camera/phantom_camera_2d.gd#L1855)）：节点就绪前若先写入空路径、紧接着再写入有效路径，前一个协程恢复后会把属性清空，抹掉后写入的有效路径。

恢复后改读属性自身（不读形参 `value`，如 [gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31)），就能避开第二种覆盖问题。

### 引擎行为

直接给带 setter 的成员赋值时，GDScript 调用 setter 并丢弃返回值（[`gdscript_compiler.cpp:1364-1369`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364-L1369)）；经 `Object.set()` 动态写入时同样丢弃返回值（[`gdscript.cpp:1563-1567`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript.cpp#L1563-L1567)）。协程在首次挂起时向调用方返回 `GDScriptFunctionState`（[`gdscript_vm.cpp:2602-2655`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_vm.cpp#L2602-L2655)）。因此协程 setter 运行到第一个 `await` 时，赋值调用方就立刻往下执行，返回的 `GDScriptFunctionState` 被直接丢弃，setter 剩余部分随后像一个无人等待的协程那样异步跑完。

另外，在 setter 之外给本类属性赋值也会经过 setter（[`gdscript_compiler.cpp:1364`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364)）。这意味着如果把挂起后的逻辑拆进单独的辅助协程，该协程在恢复后写回属性时会再次走一遍 setter，无法像在 setter 内部那样直接改底层存储字段。

### 协程 getter

getter 一旦挂起，读取方会立刻拿到 `GDScriptFunctionState` 对象，拿不到 getter 的返回值。实测结果如下（[`output.txt`](async-setters/getter_probe/output.txt)）：

| 情形 | 结果 |
|---|---|
| 无类型属性，或经 `get("i")` 动态读取 | 得到 `GDScriptFunctionState`，不报错 |
| `int` 属性赋给 `var c: int` | `c` 装着 `GDScriptFunctionState`，不报错 |
| `int` 属性加 `1` | 得到对象 id 加 `1` |
| `Transform3D` 属性读取 `.origin` | 进程崩溃 |

目前 GDScript 分析器对 getter 中的 `await` 不作检查。

## 结论

- 协程 getter 在语料中零出现，运行时总是返回错误的值，带静态类型时还会破坏类型保证甚至导致崩溃；禁止它不影响真实代码。
- 协程 setter 在运行时行为明确：调用方在首次 `await` 处继续往下执行，setter 剩余部分作为未等待的协程异步完成。
- 186 个协程 setter 中有 139 个（75%）都在挂起前存好了新值，调用方继续执行时属性已经更新完毕。
- 其余 47 个（25%）会被检查一或检查二报出：
  - 32 个（`habit`）只是顺手把就绪判断写在了开头，把存值挪到判断之前即可消除；
  - 4 个（`forward`）只把值转发给子节点，本身不存状态；
  - 11 个确实有意在挂起后写属性，其中 `delay` 会在连续受击时丢伤害，`pulse` 和 `phantom-camera` 的 `reset` 在协程交错时会用旧协程覆盖新值。
- 若不允许协程 setter，全部 186 个案例（绝大多数是标准的 `@export` 配合 `await ready`）都得把挂起后的逻辑拆进另一个函数；而对原本就在 `await` 后写属性的案例来说，拆进另一个函数并不会消除延迟写入或交错覆盖的问题，恢复后的赋值还会再次经过 setter，使这两项检查无法将它与触发它的那次属性写入关联起来。
- 语料中还有一处调用方直接 `await` 了具名 setter 函数（[fog.gd:32](https://github.com/endlessm/threadbare/blob/9bfcd190fcf0e84c2d609c283b2e7f7c3e5ff3aa/scenes/game_elements/fx/fog/components/fog.gd#L32)），不允许协程 setter 时同样需要改写。

## 局限

- 存值位置只按源码顺序中的第一个 `await` 和缩进层级近似判断，未建完整控制流路径；含多个 `await` 的 3 个 setter 已人工核对，分类无误。
- 脚本只识别 setter 函数体内的直接赋值，经其他方法间接修改属性的写入未纳入统计。
- 每个仓库最多抽取 20,000 行代码，体量更大的仓库只覆盖了抽样文件（例如 `the-mirror` 中的 `seat_controller.gd` 未在抽样范围内）。
- “挂起后写入的风险”一节中的问题场景均由阅读代码得出，未运行验证。
- getter 运行时探针仅在 Windows 平台的一个构建版本上运行过。

## 复现

```
python fetch.py
python reproduce.py async-setters
python fetch.py v2 --jobs 4
python rerun.py v2 async-setters
python rerun.py v2 async-setters --human-only
```

运行 getter 探针需要一个 Godot 4.7 编辑器，情形名见 [`probe.gd`](async-setters/getter_probe/probe.gd)：

```
godot --headless --path surveys/async-setters/getter_probe --script probe.gd -- int_add
```
