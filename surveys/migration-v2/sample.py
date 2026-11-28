"""Draw the sites of the largest templates of a cause for reading, at most 50 per template.

    python sample.py CORPUS WORK [--cause C] [--templates N] [--seed S] [--out FILE]

CORPUS is the corpus clone, WORK the work directory of round-trip/measure.py, whose forward reports
give each error's message. The errors come from tool-migration/results-v2/errors-*.tsv. Writes, per
site, the template, the project, the file and line, a link at the pinned commit, the source line
and the message, with an empty label column for the reading (default results/samples-C.tsv beside this script).
"""
import argparse
import collections
import csv
import difflib
import glob
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cross-branch-duplication"))
import gdcorpus as G  # noqa: E402

DIAGNOSTIC = re.compile(r"^(?P<path>[^:]+\.pet):(?P<line>\d+):\d+: error: (?P<msg>.*)$")


def original_line(original, migrated, line):
    """The line of the original that a line of the migrated file comes from. The lines that the tool adds,
    as constants that name classes, shift the rest."""
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, original, migrated, autojunk=False).get_opcodes():
        if j1 < line <= j2:
            return i1 + min(line - j1, i2 - i1) if tag != "insert" else i1
    return line


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("work")
    ap.add_argument("--cause", default="other")
    ap.add_argument("--templates", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--out")
    args = ap.parse_args()
    args.out = args.out or os.path.join(HERE, "results", f"samples-{args.cause}.tsv")
    summary = os.path.join(HERE, "..", "tool-migration", "results-v2", "summary.tsv")
    with open(summary, encoding="utf-8", newline="") as fh:
        projects = {row["game"].replace("/", "-"): row["game"] for row in csv.DictReader(fh, delimiter="\t")}
    sites = collections.defaultdict(list)
    for path in sorted(glob.glob(os.path.join(HERE, "..", "tool-migration", "results-v2", "errors-*.tsv"))):
        project = projects[os.path.basename(path)[len("errors-"):-len(".tsv")]]
        with open(path, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                if row["cause"] == args.cause:
                    sites[row["template"]].append((project, row["file"], row["line"]))
    largest = sorted(sites, key=lambda t: (-len(sites[t]), t))[:args.templates]
    rng = random.Random(args.seed)
    messages = {}
    rows = []
    for t in largest:
        drawn = sorted(rng.sample(sites[t], min(50, len(sites[t]))))
        for project, file, line in drawn:
            if project not in messages:
                messages[project] = collections.defaultdict(list)
                with open(os.path.join(args.work, "run", project + ".forward.txt"), encoding="utf-8") as fh:
                    for m in filter(None, map(DIAGNOSTIC.match, fh.read().splitlines())):
                        messages[project][m["path"], m["line"]].append(m["msg"])
            name, _, root = project.partition("/")
            meta = G.REPO_METADATA[name]
            gd = (root + "/" if root else "") + file[:-len(".pet")] + ".gd"
            original = open(os.path.join(args.corpus, name, gd), encoding="utf-8", errors="replace").read().split("\n")
            pet = os.path.join(args.work, "run", project, file)
            migrated = open(pet if os.path.exists(pet) else pet[:-len(".pet")] + ".gd", encoding="utf-8", errors="replace").read().split("\n")
            at = original_line(original, migrated, int(line))
            link = f"{meta['url'].removesuffix('.git')}/blob/{meta['commit']}/{gd}#L{at}".replace(" ", "%20")
            rows.append((len(sites[t]), t, project, file, line, link, migrated[int(line) - 1].strip(), " | ".join(messages[project][file, line])))
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter="\t", lineterminator="\n")
        out.writerow(["template_errors", "template", "project", "file", "line", "link", "source", "messages", "label"])
        out.writerows(row + ("",) for row in rows)
    print(len(largest), "templates,", len(rows), "sites, seed", args.seed)


if __name__ == "__main__":
    main()
