"""Combine fma_probe.py JSON files into one Markdown + CSV table.

Usage: python make_table.py RESULTS_DIR OUT_BASENAME
Writes OUT_BASENAME.md and OUT_BASENAME.csv.
"""
import csv
import glob
import json
import os
import sys

from fma_probe import CASES

PLATFORMS = ["macos-26", "macos-15", "linux-64", "linux-aarch64", "windows-64", "windows-arm64"]
PROVIDERS = ["setup-python", "miniconda"]
VERSIONS = ["3.11", "3.12", "3.13", "3.14", "3.15"]


def main():
    results_dir, out_base = sys.argv[1:3]
    builds = {}  # (provider, requested version, platform) -> probe JSON
    for path in sorted(glob.glob(os.path.join(results_dir, "*.json"))):
        with open(path) as fh:
            data = json.load(fh)
        m = data["meta"]
        builds[(m["provider"], m["requested_python"], m["platform"])] = data

    def cell(provider, version, plat, i):
        data = builds.get((provider, version, plat))
        if data is None:
            return "missing"
        if data["meta"]["status"] != "ok":
            return "not available"
        return data["results"][i]["result"]

    header = ["Python build", "Python version", "Math op", "input"] + ["result-" + p for p in PLATFORMS]
    rows = []
    for provider in PROVIDERS:
        for version in VERSIONS:
            for i, (op, inp, _) in enumerate(CASES):
                cells = [cell(provider, version, p, i) for p in PLATFORMS]
                rows.append([provider, version, op, inp] + cells)

    build_header = ["Python build", "Python version", "platform", "status", "actual version", "sys.version", "machine"]
    build_rows = []
    for (provider, version, plat), data in sorted(builds.items()):
        m = data["meta"]
        build_rows.append([provider, version, plat, m["status"], m.get("python_version", ""),
                           m.get("sys_version", ""), m.get("machine", "")])

    def md_table(head, body):
        lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        for r in body:
            lines.append("| " + " | ".join("`" + c + "`" if c else "" for c in r) + " |")
        return "\n".join(lines)

    md = ("# FMA-sensitive CPython math ops across platforms\n\n"
          + md_table(header, rows)
          + "\n\n## Builds\n\n" + md_table(build_header, build_rows) + "\n")
    with open(out_base + ".md", "w") as fh:
        fh.write(md)
    with open(out_base + ".csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    print(md)


if __name__ == "__main__":
    main()
