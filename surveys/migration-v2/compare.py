"""Compare a rerun of the v2 migration survey with an earlier run: errors per 100 lines, errors by
cause, internal errors and the round trip, project by project and in total.

    python compare.py BEFORE AFTER [--out DIR]

BEFORE and AFTER each name a run as RESULTS,ERRORS: RESULTS the directory games.py wrote (games.tsv,
internal.tsv, added.tsv), ERRORS the directory tool-migration/summarize.py wrote (errors-*.tsv),
such as results,../tool-migration/results-v2 for Petrichor 0.3.0. Writes to DIR (default
compare/ beside this script):
- projects.tsv: per project and in total, each run's lines, errors, errors per 100 lines, internal
  errors and round trip, with the errors moved between causes; the total's internal errors are
  those of every project of the run;
- causes.tsv: per cause, each run's errors, those moved into the cause from another at the same
  site and those moved out of it, and the rerun's errors that did not move there;
- moved.tsv: each site where errors moved, with the causes before and after;
- new.tsv: each site that has more errors and lost none, for reading: a rewrite that fixes a
  declaration may uncover errors at its uses, as deck_builder_tutorial's ICONS (scenes/map/map_room.gd:8,
  38-39), which are not moved by this rule.

An error moved where its site lost an error of another cause, as when a rewrite fixes one error
and uncovers those after it (the owner's ruling of 2026-11-30): each error of a cause that the site
has more of came out where those of the causes it has fewer of went. A site is a project, a file
and a line of the original. The reports give lines of
the .pet files written; a line there is the original's less the lines that the migration added
above it to name classes without a class_name, which added.tsv lists. Lines that other fixes add,
as `@owner(T)` or `@parent(T)` before the class or `return None` at a function's end, are not in
the reports, so a file where the two runs add different ones of those compares by shifted lines.
Projects that only one run reports (a timeout in the other) are listed apart and not counted.
"""
import argparse
import collections
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROUND_TRIP = ["converted_back", "identical", "known_only", "other_differences", "reverse_defects", "reverse_errors"]
NOT_ERRORS = {"skipped", "not run"}


def rows(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


class Run:
    def __init__(self, spec):
        results, errors = spec.split(",", 1)
        self.games = {r["project"]: r for r in rows(os.path.join(results, "games.tsv"))}
        self.internal = collections.Counter(r["project"] for r in rows(os.path.join(results, "internal.tsv")) if r["kind"] not in NOT_ERRORS)
        self.added = collections.defaultdict(list)
        for r in rows(os.path.join(results, "added.tsv")):
            self.added[r["project"], r["file"]].append((int(r["line"]), int(r["lines"])))
        self.errors = {}
        for project, game in self.games.items():
            path = os.path.join(errors, f"errors-{project.replace('/', '-')}.tsv")
            if game["errors"] and os.path.exists(path):
                self.errors[project] = [(r["file"], self.original(project, r["file"], int(r["line"])), r["cause"]) for r in rows(path)]

    def original(self, project, file, line):
        """The line of the original that a line of the .pet file stands for."""
        shift = 0
        for at, count in sorted(self.added.get((project, file), [])):
            if line >= at + count:
                shift += count
            elif line >= at:
                return at - shift
        return line - shift


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--out", default=os.path.join(HERE, "compare"))
    args = ap.parse_args()
    before, after = Run(args.before), Run(args.after)
    os.makedirs(args.out, exist_ok=True)
    both = sorted(set(before.errors) & set(after.errors))
    causes = collections.defaultdict(collections.Counter)  # cause -> before, after, moved_in, moved_out
    moved_rows, new_rows, project_rows = [], [], []
    totals = collections.Counter()
    for project in both:
        sites = collections.defaultdict(lambda: (collections.Counter(), collections.Counter()))
        for run, i in ((before, 0), (after, 1)):
            for file, line, cause in run.errors[project]:
                sites[file, line][i][cause] += 1
                causes[cause]["before" if i == 0 else "after"] += 1
        moved = 0
        for (file, line), (was, now) in sorted(sites.items()):
            gained = {c: now[c] - was[c] for c in now if now[c] > was[c]}
            lost = {c: was[c] - now[c] for c in was if was[c] > now[c]}
            if gained and not lost:
                new_rows.append((project, file, line, sum(gained.values()), " ".join(f"{c}×{n}" for c, n in sorted(gained.items()))))
            if not gained or not lost:
                continue
            # Each error that the site gained came out where its earlier one went.
            moved += sum(gained.values())
            for c, n in gained.items():
                causes[c]["moved_in"] += n
            for c, n in lost.items():
                causes[c]["moved_out"] += n
            moved_rows.append((project, file, line, sum(gained.values()), " ".join(f"{c}×{n}" for c, n in sorted(lost.items())), " ".join(f"{c}×{n}" for c, n in sorted(gained.items()))))
        b, a = before.games[project], after.games[project]
        row = [project]
        for run, game in ((before, b), (after, a)):
            lines, errors = int(game["lines"] or 0), int(game["errors"] or 0)
            row += [lines, errors, f"{100 * errors / lines:.2f}" if lines else "", run.internal[project], *(game[k] for k in ROUND_TRIP)]
        row.append(moved)
        project_rows.append(row)
        for prefix, game in (("before_", b), ("after_", a)):
            totals[prefix + "lines"] += int(game["lines"] or 0)
            totals[prefix + "errors"] += int(game["errors"] or 0)
            for k in ROUND_TRIP:
                totals[prefix + k] += int(game[k] or 0)
        totals["moved"] += moved
    # Internal errors in every project, a timeout among them.
    totals["before_internal"], totals["after_internal"] = sum(before.internal.values()), sum(after.internal.values())
    total = ["total"]
    for prefix in ("before_", "after_"):
        lines, errors = totals[prefix + "lines"], totals[prefix + "errors"]
        total += [lines, errors, f"{100 * errors / lines:.2f}" if lines else "", totals[prefix + "internal"], *(totals[prefix + k] for k in ROUND_TRIP)]
    total.append(totals["moved"])
    head = ["project"] + [f"{side}_{k}" for side in ("before", "after") for k in ["lines", "errors", "errors_per_100_lines", "internal", *ROUND_TRIP]] + ["moved"]
    write(os.path.join(args.out, "projects.tsv"), head, project_rows + [total])
    write(os.path.join(args.out, "causes.tsv"), ["cause", "before", "after", "moved_in", "moved_out", "after_not_moved_in"],
          [(c, n["before"], n["after"], n["moved_in"], n["moved_out"], n["after"] - n["moved_in"])
           for c, n in sorted(causes.items(), key=lambda kv: (-kv[1]["before"], kv[0]))])
    write(os.path.join(args.out, "moved.tsv"), ["project", "file", "line", "errors", "before", "after"], moved_rows)
    write(os.path.join(args.out, "new.tsv"), ["project", "file", "line", "errors", "after"], new_rows)
    only = sorted(set(before.errors) ^ set(after.errors))
    print(f"{len(both)} project(s) in both runs; {len(only)} in one only" + (f": {' '.join(only)}" if 0 < len(only) <= 10 else ""))
    print("\t".join(map(str, head)))
    print("\t".join(map(str, total)))


def write(path, head, body):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter="\t", lineterminator="\n")
        out.writerow(head)
        out.writerows(body)


if __name__ == "__main__":
    main()
