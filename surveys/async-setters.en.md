# Survey: `await` in property setters

[中文](async-setters.md)

**2026-12-02** · Related: [Petrichor spec](https://github.com/YYF233333/Petrichor/blob/main/docs/language-spec.zh.md) §4.4, §6.5

## Question

In GDScript, any function whose body contains `await` becomes a coroutine, including property getters and setters.

Whether coroutine getters and setters should produce a warning or an error is an open design question for GDScript. If coroutine setters are disallowed, a setter has to update the property synchronously and call a separate coroutine without awaiting it.

This survey answers four questions on real-world GDScript projects:

1. How often do getters and setters contain `await`?
2. Do coroutine setters assign the property before or after their first `await`?
3. When a setter writes to the property after `await`, why is it written that way?
4. What does reading a coroutine getter produce at runtime?

Petrichor allows coroutine setters (§4.4) and requires any member subject to definite assignment to be assigned before the first `await` (§6.5). Both rules were set in [1643a12](https://github.com/YYF233333/Petrichor/commit/1643a1294dd1ec211c412ace165fbf2e4edc9095), with this survey as part of the evidence.

## Corpus

The main results come from corpus v2: 199 public Godot 4 repositories (excluding Ring, a synthetic test project). Only first-party GDScript files are included, capped at 20,000 lines per repository, totaling 14,235 files and 1,376,544 lines. Filtering out AI-generated projects leaves 185 repositories, reported separately in [`results-v2-human/`](async-setters/results-v2-human/); earlier corpus v1 numbers live in [`results/`](async-setters/results/) and are reproduced in CI on every push.

Engine source links below refer to Godot `master` at [`277de86`](https://github.com/godotengine/godot/tree/277de86547d2db2477cf1c3bc4135c801bb064d0), and runtime getter tests were run on Godot 4.7.2-stable (`ed1daf0`).

## Method

[`setters.py`](async-setters/setters.py) reuses [`property-accessors/extract.py`](property-accessors/extract.py) to extract both inline `set(value):` blocks and named `set = f` accessors, keeping those whose body still contains `await` once strings and comments are stripped.

For each matching setter, the script takes the first `await` in source order and locates where the property is assigned based on indentation: an assignment in a block enclosing that `await` is treated as pre-`await`, while one appearing only after it is treated as post-`await`. Writes to either `prop` or `_prop` qualify, including compound assignments, subscript writes, and mutating container calls.

From the assignment position, we check which setters two static rules on coroutine setters would flag:

- Check 1: a path can reach `await` before assigning to the property.
- Check 2: the setter writes to the property after an `await`.

All 47 setters flagged by either check were inspected by hand and categorized in [`labels.tsv`](async-setters/labels.tsv). Runtime behavior for coroutine getters was tested separately with [`getter_probe/`](async-setters/getter_probe/).

## Results

### Counts

| Item | Count |
|---|---|
| Getters containing `await` | 0 |
| Setters containing `await` | 186 across 25 repositories (149 on `@export` properties) |
| Assigned before the first `await` only | 139 (75%) |
| Assigned before, and written again after `await` | 4 |
| Assigned after `await` only | 39 |
| Never assigned | 4 |
| Flagged by Check 1 | 43 |
| Flagged by Check 2 | 43 |
| Flagged by either check | 47 |

The first `await` waits for `ready` in 174 of the 186 setters; the remaining 12 wait for a frame (4), another signal (6), a timer (1), or a coroutine call (1). Its surrounding check is usually `not is_inside_tree()` (133) or `not is_node_ready()` (28), alongside 11 `null` checks on a member, 8 other conditions, and 5 unconditional `await`s. Individual classifications and source links are in [`results-v2/setters.tsv`](async-setters/results-v2/setters.tsv), with totals in [`results-v2/summary.txt`](async-setters/results-v2/summary.txt).

The standard pattern updates the property upfront, waits for `ready` if the node has not entered the tree yet, and then pushes the change to child nodes ([gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31)):

```gdscript
@export var animation_scene: PackedScene:
	set(value):
		animation_scene = value

		if not is_inside_tree():
			await ready
		# instantiate the scene and add it under a child node
```

### Why some setters write after suspending

Manual inspection of the 47 flagged setters groups them into seven patterns:

| Label | Count | What the setter does |
|---|---|---|
| `habit` | 32 | Puts the readiness check above the assignment; moving the assignment first changes nothing |
| `clamp` | 5 | Clamps or normalizes the value against other properties or a child node |
| `validate` | 1 | Stores an animation name only if a child node has that animation |
| `delay` | 1 | Updates `health` only after a hit animation finishes |
| `reset` | 3 | Assigns first, validates once ready, and resets the property if validation fails |
| `pulse` | 1 | Sets the property, then flips it back when a timer expires |
| `forward` | 4 | Passes the value to a child node while leaving the property at its default |

The 32 `habit` cases come from four projects: `godot-port` (22), `deck_builder_tutorial` (8), `starship-olympics` (1), and `godot-visual-effects` (1). In `deck_builder_tutorial`, script callers always call `add_child` before setting the property ([hand.gd:12-14](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/ui/hand.gd#L12-L14)), so those setters never suspend during gameplay; the check only matters when deserializing an `@export` value from a scene ([card_ui.gd:81](https://github.com/guladam/deck_builder_tutorial/blob/91b408bc660e9b7389892dd4242a4d76e5bc9e77/scenes/card_ui/card_ui.gd#L81)).

In one `clamp` case, `selected` is bounded by `options.size()` ([OptionButtonEx.gd:44](https://github.com/unknown-horizons/godot-port/blob/fa0d5146162ae2e0bc8966a0254c6a2c4585dc54/Assets/UI/BasicControls/OptionButtonEx.gd#L44)); because scenes apply `@export` values one at a time, clamping before `ready` can run while `options` is still empty. Both `clamp` and `validate` behave the same if they assign the raw value first and normalize it after `ready`, which satisfies Check 1 while still triggering Check 2.

### Risks of writing after suspending

Writing to the property after an `await` can produce unexpected state in two ways (both identified from reading the code rather than running the projects):

1. Stale reads while suspended. In all 39 setters that assign only after `await`, reading the property before the coroutine resumes returns the previous value. In the `delay` setter, this loses damage: `health` is written only after the hit animation finishes ([unit.gd:82](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/unit/unit.gd#L82)), while the caller updates it via `child.health -= 1` ([units.gd:69](https://github.com/theshaggydev/unto-deepest-depths-prototype/blob/3874905de2a1e0c71ac2334f12fbf3b3f71896a8/src/battle/nodes/units/units.gd#L69)). A second hit before the animation ends reads the unupdated `health` and drops one point of damage.
2. Interleaved coroutines overwriting a newer value. The `pulse` setter sets the property, waits `lifetime` seconds, and flips it ([mesh_streak.gd:36](https://github.com/catprisbrey/Cats-Godot4-Modular-Souls-like-Template/blob/d8bceffc5bf4afe585a3a926fd9aa60ebd26e001/utility%20scripts/mesh_streak.gd#L36)); if `true` is assigned again before the first timer finishes, the first timer flips it to `false` early and the second flips it back to `true` permanently. Similarly, one `reset` setter validates its `value` parameter after resuming ([phantom_camera_2d.gd:1855](https://github.com/ramokz/phantom-camera/blob/21d3762492e2dc51b448f55438b89b3c19349f96/addons/phantom_camera/scripts/phantom_camera/phantom_camera_2d.gd#L1855)): if an empty path and then a valid path are written before `ready`, the earlier coroutine resumes and clears the property, wiping out the valid path.

Reading the property itself instead of the `value` parameter after resuming avoids the second bug, as in [gamepiece.gd:31](https://github.com/gdquest-demos/godot-open-rpg/blob/d59f2f71bc046ac53239a4e590861269e7100a36/src/field/gamepieces/gamepiece.gd#L31).

### Engine behavior

Direct assignment to a property with a setter calls the setter and discards its return value ([`gdscript_compiler.cpp:1364-1369`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364-L1369)), and dynamic assignment via `Object.set()` discards it too ([`gdscript.cpp:1563-1567`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript.cpp#L1563-L1567)). Because a coroutine returns a `GDScriptFunctionState` at its first suspension point ([`gdscript_vm.cpp:2602-2655`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_vm.cpp#L2602-L2655)), the caller resumes as soon as a coroutine setter hits its first `await`, the `GDScriptFunctionState` is discarded, and the rest of the setter finishes asynchronously like an unawaited coroutine.

Assigning to a property of the same class from outside its own setter also dispatches through the setter ([`gdscript_compiler.cpp:1364`](https://github.com/godotengine/godot/blob/277de86547d2db2477cf1c3bc4135c801bb064d0/modules/gdscript/gdscript_compiler.cpp#L1364)). So if post-`await` work is moved into a separate helper coroutine that updates the property after resuming, that write re-enters the setter as a new assignment rather than writing the backing storage directly.

### Coroutine getters

When a getter suspends, the caller immediately receives the `GDScriptFunctionState` object instead of the getter's return value. Measured results ([`output.txt`](async-setters/getter_probe/output.txt)):

| Case | Result |
|---|---|
| Untyped property, or dynamic `get("i")` | Returns `GDScriptFunctionState`, no error |
| `int` property assigned to `var c: int` | `c` holds a `GDScriptFunctionState`, no error |
| `int` property `+ 1` | Evaluates to the object ID `+ 1` |
| `Transform3D` property, reading `.origin` | Process crashes |

The GDScript analyzer currently does not check for `await` inside getters.

## Conclusions

- Coroutine getters do not occur anywhere in the corpus. At runtime they always yield a `GDScriptFunctionState` instead of the property value, breaking static type guarantees and crashing on struct-like access; disallowing them affects no real-world code.
- Coroutine setters already have predictable runtime behavior: control returns to the caller at the first `await`, and the rest of the body finishes asynchronously.
- Out of 186 coroutine setters, 139 (75%) update the property before suspending, so the property already holds the new value when the caller continues.
- The remaining 47 setters (25%) are flagged by Check 1 or Check 2:
  - 32 (`habit`) simply place the readiness check at the top; moving the assignment above the check fixes them;
  - 4 (`forward`) delegate directly to a child node without storing state;
  - 11 have a deliberate reason to write after suspending—among them, `delay` loses damage on rapid hits, while `pulse` and the `phantom-camera` `reset` can let an earlier coroutine overwrite a newer value.
- If coroutine setters are disallowed, all 186 setters—mostly standard `@export` + `await ready` code—have to move their post-`await` logic into another function. Where that function writes back to the property after resuming, the stale-read and interleaving risks remain, the write re-enters the setter, and neither static check can tie it back to the assignment that started it.
- One caller in the corpus also `await`s a named setter directly ([fog.gd:32](https://github.com/endlessm/threadbare/blob/9bfcd190fcf0e84c2d609c283b2e7f7c3e5ff3aa/scenes/game_elements/fx/fog/components/fog.gd#L32)), which would also need rewriting if coroutine setters were disallowed.

## Limitations

- Assignment position is judged relative to the first `await` in source order using indentation rather than a full control-flow graph. All 3 setters containing multiple `await`s were checked by hand and are classified accurately.
- Only direct assignments inside the setter body are tracked; indirect writes through helper methods are not detected.
- Sampling is capped at 20,000 lines per repository, so larger projects are only partially covered (for example, `seat_controller.gd` in `the-mirror` fell outside the sample).
- The failure scenarios under *Risks of writing after suspending* come from reading the source code and were not executed.
- The getter probe was run on a single Windows build.

## Reproducing

```
python fetch.py
python reproduce.py async-setters
python fetch.py v2 --jobs 4
python rerun.py v2 async-setters
python rerun.py v2 async-setters --human-only
```

Running the getter probe requires a Godot 4.7 editor ([`probe.gd`](async-setters/getter_probe/probe.gd) lists the case names):

```
godot --headless --path surveys/async-setters/getter_probe --script probe.gd -- int_add
```
