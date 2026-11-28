"""Migrate copies of corpus projects with Petrichor's `pet migrate`, build them with `pet build`,
then convert them back with `pet migrate --reverse`, and save the three reports.

    python measure.py GODOT PETRICHOR CORPUS [--work DIR] [--jobs N] [--group G] [--timeout S] [PROJECT ...]

GODOT, PETRICHOR and CORPUS are those of tool-migration/measure.py, whose preparation this reuses.
A PROJECT is the directory of a project.godot under CORPUS, such as Starter-Kit-FPS or
godot-demo-projects/2d/platformer; by default each Godot 4 project of the manifest, or of the
manifest's repositories of group G.

Each project is copied to WORK/imported/PROJECT (default work/round-trip), given the addon and
imported once; the import's exit code and seconds go to WORK/imported/PROJECT.import.tsv. Each run
copies that to WORK/run/PROJECT, migrates it, builds it, converts it back, and writes the reports to
WORK/run/PROJECT.forward.txt, .build.txt and .reverse.txt, and each step's exit code and seconds to
.steps.tsv. A step that takes longer than S seconds (default 1200) is killed and recorded as
"timeout". summarize.py compares the copy with the corpus.
"""
import argparse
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
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--group")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("projects", nargs="*")
    args = ap.parse_intermixed_args()
    godot = str(Path(shutil.which(args.godot) or args.godot).resolve())
    work = args.work.resolve()
    todo = args.projects or projects(args.corpus, args.group)
    with ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda p: measure(godot, args.petrichor.resolve(), args.corpus.resolve(), work, p, args.timeout), todo):
            print(line, flush=True)


if __name__ == "__main__":
    main()
