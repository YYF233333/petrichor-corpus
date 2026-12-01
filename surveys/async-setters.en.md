# Survey: `await` in property setters

[中文](async-setters.md)

**2026-12-02** · Related: [Petrichor spec](https://github.com/YYF233333/Petrichor/blob/main/docs/language-spec.zh.md) §4.4, §6.5; [godot-proposals#15822](https://github.com/godotengine/godot-proposals/issues/15822)

## Question

A GDScript function whose body contains `await` is a coroutine. Property setters and getters can be coroutines too.

godot-proposals#15822 proposes a warning in 4.x and an error in 5.x for coroutine getters and setters. For setters, it suggests this instead: store the value synchronously, then call a coroutine without awaiting it.

This survey answers four questions:

1. How many getters and setters in real code contain `await`?
2. Do these setters store the property's value before or after their first `await`?
3. When a setter writes the property after an `await`, is there a reason to write it there?
4. What does reading a coroutine getter return at run time?

Petrichor lets a setter be a coroutine (§4.4). A member that must be assigned has to be stored before the `await` (§6.5). Both rules come from [1643a12](https://github.com/YYF233333/Petrichor/commit/1643a1294dd1ec211c412ace165fbf2e4edc9095), and this survey is part of their evidence.

## Corpus

- The main results come from corpus v2: 199 repositories, without the reference repository Ring.
- Only first-party code counts, at most 20,000 lines per repository: 14,235 files and 1,376,544 lines.
- The human-written subset covers 185 of these repositories. Its results are in [`results-v2-human/`](async-setters/results-v2-human/).
- The results on corpus v1 are in [`results/`](async-setters/results/). CI reproduces them on every push.
- Engine source citations refer to Godot master at [`277de86`](https://github.com/godotengine/godot/tree/277de86547d2db2477cf1c3bc4135c801bb064d0).
- The run-time probe used a build of Godot 4.7.2-stable (`ed1daf0`).

## Method

- [`setters.py`](async-setters/setters.py) finds property accessors with [`property-accessors/extract.py`](property-accessors/extract.py). Both inline `set(value):` and named `set = f` accessors count.
- An accessor counts when its body contains `await` once strings and comments are removed.
- For each setter, the script takes the first `await` in source order and locates the store by indentation:
  - a store whose block encloses that `await` counts as before;
  - a store found only after that `await` counts as after.
- A store is an assignment to the property's name or to `_name`. Compound assignments, indexed assignments and mutating container calls count.
- The store position tells which setters each of two checks would report:
  - Check 1: some path reaches an `await` before any store.
  - Check 2: some store comes after an `await`.
- All 47 setters that either check reports were read by hand. Their labels are in [`labels.tsv`](async-setters/labels.tsv).
- The run-time behavior of coroutine getters was measured with [`getter_probe/`](async-setters/getter_probe/).

## Results

### Counts

| Item | Count |
|---|---|
| Getters containing `await` | 0 |
| Setters containing `await` | 186, in 25 repositories; 149 of them on exported properties |
| Stored before the first `await` only | 139 (75%) |
| Stored before, written again after an `await` | 4 |
| Stored after the `await` only | 39 |
| Never stored | 4 |
| Reported by check 1 | 43 |
| Reported by check 2 | 43 |
| Reported by either check | 47 |

- The first `await` mostly waits for `ready`: 174 setters. Of the rest, 4 wait for a frame, 6 for another signal, 1 for a timer and 1 for a coroutine call.
- The condition around it is mostly `not is_inside_tree()` (133) or `not is_node_ready()` (28). 11 test a member for null, 8 test something else, and 5 have no condition.
- [`results-v2/setters.tsv`](async-setters/results-v2/setters.tsv) classifies each setter and links to it. [`results-v2/summary.txt`](async-setters/results-v2/summary.txt) has the counts.

The common pattern stores the value first. If the node is not ready yet, it waits for `ready`. Then it applies the value to child nodes ([gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31)).

```gdscript
@export var animation_scene: PackedScene:
	set(value):
		animation_scene = value

		if not is_inside_tree():
			await ready
		# instantiate the scene and add it under a child node
```

### Why some setters write after suspending

Reading the 47 setters that either check reports gives seven groups:

| Label | Count | What the setter does |
|---|---|---|
| habit | 32 | The guard comes first and the store after it. Moving the store above the guard changes nothing |
| clamp | 5 | Normalizes the value against other properties or a child node |
| validate | 1 | Stores an animation name only if a child node has that animation |
| delay | 1 | Stores the health only after the hit animation finishes |
| reset | 3 | Stores first, validates once ready, and resets the property if validation fails |
| pulse | 1 | Sets the property, then flips it back when a timer runs out |
| forward | 4 | Passes the value to a child node; the property keeps its default |

- The 32 habit cases come from four projects: 22 from godot-port, 8 from deck_builder_tutorial, and 1 each from starship-olympics and godot-visual-effects.
- In deck_builder_tutorial, every caller adds the node to the tree before it writes the property ([hand.gd:12-14](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/ui/hand.gd#L12-L14)). So these setters never suspend at run time. The guard only matters for an exported value stored in a scene ([card_ui.gd:81](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/card_ui/card_ui.gd#L81)).
- One clamp case limits `selected` to `options.size()` ([OptionButtonEx.gd:44](https://github.com/unknown-horizons/godot-port/blob/fa0d5146162ae2e0bc8966a0254c6a2c4585dc54/Assets/UI/BasicControls/OptionButtonEx.gd#L44)). A scene loads its exported values one by one, so clamping too early may compare against an `options` that is still empty.
- Storing the raw value first and normalizing it later gives the same effect for clamp and validate. Written that way, check 2 reports the setter but check 1 no longer does.

### Risks of writing after suspending

Writing the property after an `await` can produce an unexpected value in two ways. These cases come from reading the code; they were not run.

- If a setter stores only after suspending, a read between the write and the resumption sees the old value. All 39 such setters behave this way.
- In the delay case, this loses damage. The setter stores the health only after the hit animation ([unit.gd:82](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/unit/unit.gd#L82)). The caller writes `child.health -= 1` ([units.gd:69](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/battle/nodes/units/units.gd#L69)). A second hit before the animation ends reads the old health, so one point of damage is lost.
- When two writes start two coroutines that interleave, the earlier one can overwrite the newer value:
  - The pulse setter sets the property, waits `lifetime` seconds and flips it ([mesh_streak.gd:36](https://github.com/catprisbrey/Cats-Godot4-Modular-Souls-like-Template/blob/d8bceffc5bf4afe585a3a926fd9aa60ebd26e001/utility%20scripts/mesh_streak.gd#L36)). Suppose `true` is written again while the timer runs. The first timer flips it to `false` early, and the second flips it back to `true` for good.
  - One reset case validates the parameter `value` after resuming ([phantom_camera_2d.gd:1855](https://github.com/ramokz/phantom-camera/blob/21d3762492e2dc51b448f55438b89b3c19349f96/addons/phantom_camera/scripts/phantom_camera/phantom_camera_2d.gd#L1855)). Suppose an empty path and then a valid path are written before the node is ready. The first coroutine resumes and clears the property, erasing the valid path.
- A setter that reads the property, not the parameter, after resuming avoids the second case, as in [gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31).

### Engine behavior

- Assigning to a member with a setter calls the setter and discards its return value ([`gdscript_compiler.cpp:1364-1369`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364-L1369)).
- A write by name discards it too ([`gdscript.cpp:1563-1567`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript.cpp#L1563-L1567)).
- A coroutine returns a `GDScriptFunctionState` at its first suspension ([`gdscript_vm.cpp:2602-2655`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_vm.cpp#L2602-L2655)).
- So the write continues once a coroutine setter first suspends, and the `GDScriptFunctionState` never reaches it. The rest of the setter runs later, like a coroutine that nobody awaits.
- Assigning to a member of the same class outside its setter also calls the setter ([`gdscript_compiler.cpp:1364`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364)). So when a separate coroutine writes the property after suspending, it goes through the setter again as an independent write.

### Coroutine getters

When a getter suspends, the reader gets the `GDScriptFunctionState` at once instead of the getter's return value. Measured results ([`output.txt`](async-setters/getter_probe/output.txt)):

| Case | Result |
|---|---|
| Untyped property, or `get("i")` by name | A `GDScriptFunctionState`, no error |
| `int` property assigned to `var c: int` | `c` holds a `GDScriptFunctionState`, no error |
| `int` property plus 1 | The object's id plus 1 |
| `Transform3D` property, reading `.origin` | The process crashes |

The GDScript analyzer does not check for `await` in getters.

## Conclusions

- Coroutine getters do not occur in the corpus. At run time they always yield a wrong value, and a typed one breaks the type guarantee. Forbidding them affects no real code.
- Coroutine setters have a definite meaning. The write continues at the first suspension, and the rest runs like a coroutine nobody awaits.
- Of 186 coroutine setters, 139 (75%) store only before suspending. When the write continues, the property already holds the new value.
- The two path-based checks report 47 setters (25%):
  - 32 are a habit; moving the store above the guard fixes them;
  - 4 only pass the value to a child node;
  - 11 have a reason to write after suspending. The delay case loses damage, and the pulse case and the phantom-camera reset can let an interleaved coroutine overwrite a newer value.
- If coroutine setters were forbidden, all 186 would move the part after the suspension into another function. There, writing the property goes through the setter, so neither check could connect it to the write that started it.
- One caller also awaits a named setter directly ([fog.gd:32](https://github.com/endlessm/threadbare/blob/9bfcd190fcf0e84c2d609c283b2e7f7c3e5ff3aa/scenes/game_elements/fx/fog/components/fog.gd#L32)). It would need a rewrite under a ban as well.

## Limits

- The store position comes from the first `await` in source order, judged by indentation, not by paths. The 3 setters with several `await`s were read by hand and are classified correctly.
- Only direct assignments in the setter body count. Writes through other methods are not seen.
- At most 20,000 lines per repository count. Large repositories count only the sampled files; for example, the-mirror's `seat_controller.gd` is not among them.
- The risk cases come from reading the code; they were not run.
- The probe ran on one build, on Windows.

## Reproducing

```
python fetch.py
python reproduce.py async-setters
python fetch.py v2 --jobs 4
python rerun.py v2 async-setters
python rerun.py v2 async-setters --human-only
```

The getter probe needs a Godot 4.7 editor. [`probe.gd`](async-setters/getter_probe/probe.gd) lists the case names:

```
godot --headless --path surveys/async-setters/getter_probe --script probe.gd -- int_add
```
