"""Heatmap of macOS vs Linux results from the fma-table.

usage: python make_heatmap.py TABLE_DIR

Reads TABLE_DIR/fma-table.csv and TABLE_DIR/fma-table.md, writes
TABLE_DIR/fma-heatmap.png and .svg, and prints the same grid as markdown.
"""
import csv, math, re, sys
from collections import Counter, defaultdict
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OTHERS = ["linux-64", "linux-aarch64", "windows-64", "windows-arm64"]
BUILDS = ["setup-python", "miniconda"]
GROUPS = {
    "complex": ["complex div", "complex div (near DBL_MAX)", "float / complex", "complex mul",
                "complex mul (#11055)", "complex square", "complex pow", "complex add (control)"],
    "cmath": ["cmath.log", "cmath.tanh", "cmath.acos", "cmath.atanh"],
    "math": ["math.lgamma", "math.gamma", "math.log", "math.hypot (control)", "math.fsum (control)"],
}
ORDER = [op for ops in GROUPS.values() for op in ops]
GREY, DIFF, ERR = "#e6e6e6", "#f4a261", "#c1121f"
COLOR = {"same": GREY, "diff": DIFF, "err": ERR}
EMOJI = {"same": "⬜", "diff": "🟧", "err": "🟥"}
LEGEND = {"same": "same as Linux", "diff": "differs from Linux", "err": "error on Linux, value on macOS"}
BT = chr(96)


def parse(s):
    if s in ("not available", "missing", ""): return None
    try:
        return complex(s) if (s.endswith("j") or s.startswith("(")) else float(s)
    except ValueError:
        return s


def differs(a, b):
    pa, pb = parse(a), parse(b)
    if isinstance(pa, str) or isinstance(pb, str): return a != b
    if isinstance(pa, complex) or isinstance(pb, complex):
        pa, pb = complex(pa), complex(pb)
        return (pa.real, pa.imag, math.copysign(1, pa.real), math.copysign(1, pa.imag)) != \
               (pb.real, pb.imag, math.copysign(1, pb.real), math.copysign(1, pb.imag))
    return a != b


def is_error(s): return isinstance(parse(s), str)


def g(x, n=2):
    if x == 0: return "-0" if math.copysign(1, x) < 0 else "0"
    return f"{x:.{n}g}" if abs(x) >= 1e-3 else f"{x:.{n-1}e}"


def common_prefix_len(a, b):
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    return i


def show_pair(lin, mac):
    """Short Linux and macOS values: only the part that differs when one part does."""
    pl, pm = parse(lin), parse(mac)
    if isinstance(pl, str) or isinstance(pm, str): return lin, mac
    if isinstance(pl, complex) or isinstance(pm, complex):
        pl, pm = complex(pl), complex(pm)
        same_re = pl.real == pm.real
        same_im = pl.imag == pm.imag and math.copysign(1, pl.imag) == math.copysign(1, pm.imag)
        if same_re and not same_im:
            f = lambda v: ("+" if math.copysign(1, v) > 0 else "-") + g(abs(v)) + "j"
            return f(pl.imag), f(pm.imag)
        if same_im and not same_re:
            return g(pl.real), g(pm.real)
        if g(pl.real) == g(pm.real) and g(pl.imag) == g(pm.imag):
            return lin, mac
        fc = lambda z: f"({g(z.real)}{'+' if math.copysign(1, z.imag) > 0 else '-'}{g(abs(z.imag))}j)"
        return fc(pl), fc(pm)
    # floats: keep enough digits to show where they differ
    if lin != mac and common_prefix_len(lin, mac) >= 6:
        return lin, mac
    return g(pl, 4), g(pm, 4)


# ---- load
D = sys.argv[1].rstrip("/") + "/"
rows = list(csv.DictReader(open(D + "fma-table.csv")))
md = open(D + "fma-table.md").read()
compiler, win_missing = {}, set()
for line in md.split("## Builds", 1)[1].splitlines():
    c = [x.strip(" " + BT) for x in line.strip().strip("|").split("|")]
    if len(c) < 4: continue
    if c[2] == "macos-26" and c[3] == "ok":
        compiler[(c[0], c[1])] = "Clang " + re.search(r"Clang (\d+\.\d+)", line).group(1)
    if c[0] == "miniconda" and c[2].startswith("windows") and c[3] != "ok": win_missing.add(c[2])

versions = sorted({r["Python version"] for r in rows}, key=lambda v: tuple(map(int, v.split("."))))
seen = []
for r in rows:
    if (r["Math op"], r["input"]) not in seen: seen.append((r["Math op"], r["input"]))
cases = sorted(seen, key=lambda c: (ORDER.index(c[0]), seen.index(c)))

cell = {}
for r in rows:
    # Linux stands for all non-macOS platforms, so they must agree
    avail = [r["result-" + p] for p in OTHERS if r["result-" + p] not in ("not available", "missing")]
    assert len(set(avail)) <= 1, r
    lin, mac = r["result-linux-64"], r["result-macos-26"]
    kind = "same" if not differs(mac, lin) else ("err" if is_error(lin) != is_error(mac) else "diff")
    cell[(r["Python build"], r["Python version"]) + (r["Math op"], r["input"])] = (kind, lin, mac)
kinds = ["same", "diff"] + (["err"] if any(v[0] == "err" for v in cell.values()) else [])


def diff_cells(c):
    return frozenset((b, v) for b in BUILDS for v in versions if cell[(b, v) + c][0] != "same")


def ranges(vs):
    idx = [versions.index(v) for v in vs]
    if len(idx) > 2 and idx == list(range(idx[0], idx[-1] + 1)): return f"{vs[0]}\u2013{vs[-1]}"
    return ", ".join(vs[:-1]) + " and " + vs[-1] if len(vs) > 1 else vs[0]


# the most common set of differing cells; rows that deviate from it get a short note
usual = Counter(diff_cells(c) for c in cases if diff_cells(c)).most_common(1)[0][0]


def right_lines(c):
    """Plain Linux/macOS values for a row, plus where they apply when that is unusual."""
    pairs = defaultdict(lambda: defaultdict(list))
    for b in BUILDS:
        for v in versions:
            kind, lin, mac = cell[(b, v) + c]
            if kind != "same":
                pairs[show_pair(lin, mac)][b].append(v)
    out = []
    for (l, m), byb in pairs.items():
        oneline = f"Linux: {l},  macOS: {m}"
        line = oneline if len(oneline) <= 44 else f"Linux: {l}\nmacOS: {m}"
        if len(pairs) > 1:
            line = "; ".join(f"{b} {ranges(vs)}" for b, vs in byb.items()) + ":\n" + line
        out.append(line)
    diff = diff_cells(c)
    if len(pairs) == 1 and len(diff) < len(BUILDS) * len(versions) and diff != usual:
        extra_same = [v for v in versions if all((b, v) not in diff for b in BUILDS)
                      and any((b, v) in usual for b in BUILDS)]
        if diff <= usual and extra_same == [versions[-1]]:
            out.append("not " + ranges(extra_same))
        else:
            parts = [f"{b} {ranges([v for v in versions if (b, v) in diff])}"
                     for b in BUILDS if any((b, v) in diff for v in versions)]
            out.append("only " + " and ".join(parts))
    return out


rl = {c: right_lines(c) for c in cases}

# ---- figure
W = 16.4
left, cw, ch = 3.55, 0.74, 0.58
x0 = {"setup-python": left, "miniconda": left + 5 * cw + 0.25}
xr = x0["miniconda"] + 5 * cw + 0.3
def rh_of(c): return max(ch, 0.25 * sum(x.count("\n") + 1 for x in rl[c]) + 0.14)

H = 2.5 + sum(rh_of(c) for c in cases) + 0.36 * 3 + 1.3
fig = plt.figure(figsize=(W, H), dpi=150)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
def box(x, y, w, h, fc): ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec="white", lw=1.5))

ax.text(0.25, 0.42, "macOS vs Linux: complex and math results", fontsize=17, weight="bold")

for b in BUILDS:
    ax.text(x0[b] + 2.5 * cw, 1.0, b, ha="center", fontsize=14, weight="bold")
    for j, v in enumerate(versions):
        x = x0[b] + j * cw
        ax.text(x + cw / 2, 1.36, compiler[(b, v)], ha="center", va="center", fontsize=8.5, color="#333")
        ax.text(x + cw / 2, 1.72, v, ha="center", va="center", fontsize=11)
ax.text(x0["setup-python"] - 0.1, 1.36, "macOS compiler", ha="right", va="center", fontsize=9.5, color="#333")

y = 2.05; prev = None
for c in cases:
    grp = next(gp for gp, ops in GROUPS.items() if c[0] in ops)
    if grp != prev:
        if prev: y += 0.08
        ax.text(0.25, y + 0.2, grp, fontsize=12, weight="bold", color="#333")
        ax.plot([0.25, W - 0.2], [y + 0.32, y + 0.32], color="#999", lw=0.8)
        y += 0.38; prev = grp
    rh = rh_of(c)
    ax.text(0.35, y + rh * 0.36, c[0], fontsize=10.5, va="center")
    ax.text(0.35, y + rh * 0.74, c[1], fontsize=8.5, va="center", color="#444", family="monospace")
    for b in BUILDS:
        for j, v in enumerate(versions):
            box(x0[b] + j * cw, y, cw, rh, COLOR[cell[(b, v) + c][0]])
    if rl[c]:
        ax.text(xr, y + rh / 2, "\n".join(rl[c]), fontsize=10, va="center", family="monospace", linespacing=1.25)
    y += rh

y += 0.35
lx = 0.25
for k in kinds:
    ax.add_patch(Rectangle((lx, y), 0.42, 0.3, fc=COLOR[k], ec="#999", lw=0.6))
    ax.text(lx + 0.52, y + 0.15, LEGEND[k], va="center", fontsize=11)
    lx += 0.52 + 0.105 * len(LEGEND[k]) + 0.45
y += 0.55
if win_missing:
    ax.text(0.25, y, "miniconda has no Windows results.", fontsize=10, color="#333")
for ext in ("png", "svg"):
    fig.savefig(D + "fma-heatmap." + ext)

# ---- markdown: the same grid, one emoji per cell
out = ["## macOS vs Linux results", "",
       "Each row of squares is Python " + " ".join(versions) + ".", "",
       "| case | setup-python | miniconda | values |", "|---|---|---|---|"]
for c in cases:
    s = ["".join(EMOJI[cell[(b, v) + c][0]] for v in versions) for b in BUILDS]
    vals = "<br>".join(x.replace("\n", "<br>") for x in rl[c]) or "same on all"
    out.append(f"| {c[0]}<br>{BT}{c[1]}{BT} | {s[0]} | {s[1]} | {vals} |")
out += ["", "  ".join(f"{EMOJI[k]} {LEGEND[k]}" for k in kinds), "",
        "macOS compilers: " + "; ".join(f"{b} " + ", ".join(f"{v} {compiler[(b, v)]}" for v in versions)
                                        for b in BUILDS) + "."]
if win_missing: out += ["", "miniconda has no Windows results."]
print("\n".join(out) + "\n")
