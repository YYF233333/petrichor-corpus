"""Migrate copies of corpus projects with Petrichor's `pet migrate`, build them with `pet build`,
then convert them back with `pet migrate --reverse`, and save the three reports.

    python measure.py GODOT PETRICHOR CORPUS [--work DIR] [--jobs N|auto] [--group G] [--timeout S]
                      [--before GAMES] [PROJECT ...]

GODOT, PETRICHOR and CORPUS are those of tool-migration/measure.py, whose preparation this reuses.
A PROJECT is the directory of a project.godot under CORPUS, such as Starter-Kit-FPS or
godot-demo-projects/2d/platformer; by default each Godot 4 project of the manifest, or of the
manifest's repositories of group G.

Each project is copied to WORK/imported/PROJECT (default work/round-trip), given the addon and
imported once; the import's exit code and seconds go to WORK/imported/PROJECT.import.tsv. Each run
copies that to WORK/run/PROJECT, migrates it, builds it, converts it back, and writes the reports to
WORK/run/PROJECT.forward.txt, .build.txt and .reverse.txt, and each step's exit code and seconds to
.steps.tsv. A step that takes longer than S seconds (default 1200) is killed and recorded as
"timeout". summarize.py compares the copy with the corpus. N projects run at once (default 1); with
auto, as many as the free memory allows (by_memory()). With GAMES, the games.tsv of an earlier run
(migration-v2/games.py), the projects that took longest there start first.
"""
import argparse
import csv
import ctypes
import os
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tool-migration"))
sys.path.insert(0, str(HERE.parent / "cross-branch-duplication"))
import gdcorpus as G  # noqa: E402
from measure import PET, ROOT, prepare, run  # noqa: E402

GB = 1 << 30
# With --jobs auto, a project starts while the free memory leaves RESERVE after what the running
# projects and itself count as not yet taken: FOOTPRINT, about a game's editor, for the first SETTLE
# seconds; for a game that took SLOW seconds or more in the run of --before, LARGE for the first SLOW
# seconds, as such a game grows for minutes. At most half as many run as the processors.
FOOTPRINT, LARGE, RESERVE = 1.5 * GB, 3 * GB, 4 * GB
SETTLE, SLOW = 60, 300
STEPS = ("import", "forward", "build", "reverse")


def free_memory():
    if sys.platform == "win32":
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in ("total", "free", "page", "free_page", "virtual", "free_virtual", "extended")]
        status = Status(ctypes.sizeof(Status))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return status.free
    return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")


def by_memory(measure_one, todo, slow=()):
    """The result of `measure_one` on each of `todo`, in order, each started as the memory allows
    and at least one at a time; those of `slow` count as large."""
    def size(project):
        return (LARGE, SLOW) if project in slow else (FOOTPRINT, SETTLE)

    most = max(1, (os.cpu_count() or 2) // 2)
    with ThreadPoolExecutor(most) as pool:
        running = []
        for project in todo:
            while True:
                while running and running[0][2].done():
                    yield running.pop(0)[2].result()
                now = time.monotonic()
                busy = [(p, t) for p, t, f in running if not f.done()]
                untaken = sum(size(p)[0] for p, t in busy if now - t < size(p)[1])
                if not busy or (len(busy) < most and free_memory() - untaken >= RESERVE + size(project)[0]):
                    break
                time.sleep(5)
            running.append((project, time.monotonic(), pool.submit(measure_one, project)))
        for _, _, future in running:
            yield future.result()


def projects(corpus, group=None):
    """The directories of the Godot 4 projects of the manifest's repositories, as CORPUS paths. With a
    group, the manifest's repositories of that group, whatever their weight."""
    repos = G.REPOS if group is None else [(r["name"], r["url"], r["commit"], r["group"])
                                           for r in G.MANIFEST_DATA["repos"] if r["group"] == group]
    found = []
    for name, _url, _commit, group in repos:
        repo = G.Repo(str(corpus), name, group)
        for root in sorted(repo.roots):
            settings = (root + "/" if root else "") + "project.godot"
            if settings in repo.fileset and re.search(r"(?m)^config_version\s*=\s*5\s*$", repo.read(settings)):
                found.append(name + ("/" + root if root else ""))
    return found


def measure(godot, build, corpus, work, project, timeout):
    start = time.monotonic()
    record = work / "imported" / f"{project}.import.tsv"
    copy = work / "run" / project
    try:
        imported, ran = prepare(godot, build, corpus, work / "imported", project, timeout)
        if ran:
            record.write_text(f"import\t{ran[0]}\t{ran[1]:.1f}\n", encoding="utf-8", newline="\n")
        if copy.exists():
            shutil.rmtree(copy)
        shutil.copytree(imported, copy)
    except OSError as e:
        return f"{project}\tnot run: {e}"
    steps = [record.read_text(encoding="utf-8") if record.exists() else "import\tunknown\t\n"]
    pet = copy / "addons" / "petrichor" / "bin" / PET
    lines = []
    for step, args in (("forward", ("migrate", "--allow-dirty")), ("build", ("build",)), ("reverse", ("migrate", "--reverse", "--allow-dirty"))):
        if steps[0].split("\t")[1] == "timeout" or (step != "forward" and forward != 0):
            steps.append(f"{step}\tskipped\t\n")
            continue
        code, seconds, out = run([pet, *args, "--godot", godot], copy, timeout)
        if step == "forward":
            forward = code
        Path(f"{copy}.{step}.txt").write_text(out, encoding="utf-8", newline="\n")
        steps.append(f"{step}\t{code}\t{seconds:.1f}\n")
        tail = out.rstrip().splitlines()
        lines.append(f"{step} exit {code}: {tail[-1] if tail else ''}")
    Path(f"{copy}.steps.tsv").write_text("".join(steps), encoding="utf-8", newline="\n")
    return f"{project}\t{time.monotonic() - start:.0f} s\t" + "\t".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("godot")
    ap.add_argument("petrichor", type=Path)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--work", type=Path, default=ROOT / "work" / "round-trip")
    ap.add_argument("--jobs", default="1")
    ap.add_argument("--group")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--before", type=Path)
    ap.add_argument("projects", nargs="*")
    args = ap.parse_intermixed_args()
    godot = str(Path(shutil.which(args.godot) or args.godot).resolve())
    work = args.work.resolve()
    todo = args.projects or projects(args.corpus, args.group)
    took = {}
    if args.before:
        with args.before.open(encoding="utf-8") as fh:
            took = {r["project"]: sum(float(r[s + "_seconds"] or 0) for s in STEPS) for r in csv.DictReader(fh, delimiter="\t")}
        todo.sort(key=lambda p: -took.get(p, 0))
    measure_one = lambda p: measure(godot, args.petrichor.resolve(), args.corpus.resolve(), work, p, args.timeout)  # noqa: E731
    if args.jobs == "auto":
        lines = by_memory(measure_one, todo, {p for p, s in took.items() if s >= SLOW})
    else:
        lines = ThreadPoolExecutor(int(args.jobs)).map(measure_one, todo)
    for line in lines:
        print(line, flush=True)


if __name__ == "__main__":
    main()
