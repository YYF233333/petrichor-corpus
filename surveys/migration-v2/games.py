"""Join the per-project results of a round-trip/measure.py run on the games of a manifest.

    python games.py CORPUS WORK [--group G] [--results NAME] [--out DIR]

CORPUS is the corpus clone, WORK the work directory of round-trip/measure.py. Reads the results that
tool-migration/summarize.py and round-trip/summarize.py wrote to their NAME/ (default results-v2).
Writes to DIR (default results/ beside this script):
- games.tsv: per project, the engine version, the migration's counts, the round trip's counts and
  each step's exit code and seconds;
- internal.tsv: each internal error found in the reports: an exit code other than 0, 1 and 2, a
  timeout, a report without its totals line, an internal compiler error, or a defect of the reverse;
- added.tsv: the constants that the forward report says the migration added to a file to name
  classes without a class_name, by the line they start at and how many lines they take, which
  compare.py takes out to find an error's line in the original.
"""
import argparse
import csv
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cross-branch-duplication"))
import gdcorpus as G  # noqa: E402

# Under its own name, as round-trip/measure.py imports tool-migration/measure.py as measure.
_spec = importlib.util.spec_from_file_location("round_trip_measure", os.path.join(HERE, "..", "round-trip", "measure.py"))
_round_trip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_round_trip)
projects = _round_trip.projects

STEPS = ["import", "forward", "build", "reverse"]
TOTALS = {"forward": "petrichor migrate: ", "build": "petrichor build: ", "reverse": "petrichor migrate --reverse: "}
INTERNAL = re.compile(r"[Ii]nternal compiler error")
REVERSE = re.compile(r" (\d+) defect\(s\), (\d+) error\(s\)")
ADDED = re.compile(r"^(?P<file>\S+\.pet):(?P<line>\d+):\d+: hint: Added (?P<constants>.*) to name classes without a class_name in types\.$")


def table(path, key):
    with open(path, encoding="utf-8", newline="") as fh:
        return {row[key]: row for row in csv.DictReader(fh, delimiter="\t")}


def engine(settings):
    features = re.search(r"(?m)^config/features\s*=\s*PackedStringArray\(([^)]*)\)", settings)
    versions = re.findall(r'"(\d+(?:\.\d+)+)"', features[1]) if features else []
    return max(versions, key=lambda v: tuple(map(int, v.split("."))), default="")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("work")
    ap.add_argument("--group", default="game")
    ap.add_argument("--results", default="results-v2")
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    migration = table(os.path.join(HERE, "..", "tool-migration", args.results, "summary.tsv"), "game")
    trip = table(os.path.join(HERE, "..", "round-trip", args.results, "summary.tsv"), "project")
    run = os.path.join(args.work, "run")
    rows, internal, added = [], [], []
    for project in projects(args.corpus, args.group):
        name = project.split("/")[0]
        steps, reverse = {}, ("", "")
        path = os.path.join(run, project + ".steps.tsv")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                steps = {step: (code, seconds) for step, code, seconds in (line.rstrip("\n").split("\t") for line in fh)}
        for step in STEPS[1:]:
            code = steps.get(step, ("not run", ""))[0]
            if code in ("skipped", "not run"):
                internal.append((project, step, code, ""))
                continue
            if code not in ("0", "1", "2"):
                internal.append((project, step, "timeout" if code == "timeout" else "exit " + code, ""))
            with open(os.path.join(run, f"{project}.{step}.txt"), encoding="utf-8") as fh:
                report = fh.read().splitlines()
            if not any(line.startswith(TOTALS[step]) for line in report):
                internal.append((project, step, "no totals line", report[-1] if report else ""))
            internal += [(project, step, "internal compiler error", line) for line in report if INTERNAL.search(line)]
            if step == "forward":
                # A line before the constants, each on its own (Petrichor's migration.cpp, Aliases::added()).
                added += [(project, m["file"], m["line"], m["constants"].count("const ") + 1) for m in map(ADDED.match, report) if m]
            if step == "reverse":
                reverse = next((m.groups() for m in map(REVERSE.search, report) if m), ("", ""))
                if reverse[0] not in ("", "0"):
                    internal.append((project, step, f"{reverse[0]} defect(s)", ""))
        m, t = migration.get(project, {}), trip.get(project, {})
        rows.append((project, name, G.REPO_METADATA[name]["commit"][:7],
                     engine(open(os.path.join(args.corpus, project, "project.godot"), encoding="utf-8", errors="replace").read()),
                     m.get("scripts", ""), m.get("lines", ""), m.get("errors", ""), m.get("errors_per_100_lines", ""), m.get("fixes", ""),
                     t.get("converted_back", ""), t.get("identical", ""), t.get("known_only", ""), t.get("other", ""), *reverse,
                     *(v for step in STEPS for v in steps.get(step, ("", "")))))
    with open(os.path.join(args.out, "games.tsv"), "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter="\t", lineterminator="\n")
        out.writerow(["project", "repository", "commit", "engine", "scripts", "lines", "errors", "errors_per_100_lines", "fixes",
                      "converted_back", "identical", "known_only", "other_differences", "reverse_defects", "reverse_errors",
                      *(f"{step}_{v}" for step in STEPS for v in ("exit", "seconds"))])
        out.writerows(rows)
    with open(os.path.join(args.out, "internal.tsv"), "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter="\t", lineterminator="\n")
        out.writerow(["project", "step", "kind", "line"])
        out.writerows(internal)
    with open(os.path.join(args.out, "added.tsv"), "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter="\t", lineterminator="\n")
        out.writerow(["project", "file", "line", "lines"])
        out.writerows(added)
    print(len(rows), "projects,", len(internal), "internal error rows")


if __name__ == "__main__":
    main()
