#!/usr/bin/env python3
"""Measure bugzip on a folder of real bug exports (kept OUTSIDE this repo).

  python3 tests/corpus_stats.py /path/to/exports [--out out/]

Writes, in --out (default out/, git-ignored because it holds real bug numbers):
  stats.json   one entry per ACI: input/output size, % saved, emails, blocks moved to files
  stats.png    distribution of % saved + output size vs input size
Needs matplotlib for the PNG (the JSON is written without it).
"""
import glob
import json
import os
import re
import statistics
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bugzip  # noqa: E402

# reference palette (dataviz skill): one series -> blue, text and guides in neutral inks
BLUE, TEXT, TEXT2, GRID, SURFACE = "#257de0", "#191919", "#666666", "#e6e6e6", "#ffffff"


def collect(folder):
    bugzip.OUT_DIR = tempfile.mkdtemp(prefix="bugzip-stats-")
    by_bug = {}
    for f in sorted(glob.glob(os.path.join(folder, "**", "*.md"), recursive=True)):
        src = open(f, encoding="utf-8", errors="replace").read()
        res = bugzip.compress(src)
        if res is None:
            continue
        bug = re.search(r"^# (ACI\d+)", res).group(1)
        if bug in by_bug:          # same bug exported in several folders
            continue
        ext_dir = os.path.join(bugzip.OUT_DIR, bug)
        by_bug[bug] = {
            "bug": bug,
            "file": os.path.relpath(f, folder),
            "in_chars": len(src),
            "out_chars": len(res),
            "in_lines": src.count("\n"),
            "out_lines": res.count("\n"),
            "emails": len(re.findall(r"^### Email \d+", src, re.M)),
            "moved_to_files": len(os.listdir(ext_dir)) if os.path.isdir(ext_dir) else 0,
            "saved_pct": round(100 * (1 - len(res) / max(len(src), 1)), 1),
        }
    return sorted(by_bug.values(), key=lambda r: r["bug"])


def summary(rows):
    saved = sorted(r["saved_pct"] for r in rows)
    q = statistics.quantiles(saved, n=4)
    tin, tout = sum(r["in_chars"] for r in rows), sum(r["out_chars"] for r in rows)
    return {
        "bugs": len(rows),
        "saved_pct_median": statistics.median(saved),
        "saved_pct_p25": round(q[0], 1),
        "saved_pct_p75": round(q[2], 1),
        "saved_pct_min": saved[0],
        "saved_pct_max": saved[-1],
        "total_in_chars": tin,
        "total_out_chars": tout,
        "total_saved_pct": round(100 * (1 - tout / tin), 1),
    }


def plot(rows, s, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2,
                         "axes.edgecolor": GRID, "figure.facecolor": SURFACE,
                         "axes.facecolor": SURFACE})
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"wspace": 0.25})
    fig.suptitle("bugzip on %d real bug exports: the median bug is %d%% shorter "
                 "(half of them between %d%% and %d%%)"
                 % (s["bugs"], round(s["saved_pct_median"]), round(s["saved_pct_p25"]),
                    round(s["saved_pct_p75"])), x=0.06, ha="left", fontsize=13, color=TEXT)

    # 1. distribution of % saved
    saved = [r["saved_pct"] for r in rows]
    bins = list(range(0, 101, 5))
    a1.hist(saved, bins=bins, color=BLUE, edgecolor=SURFACE, linewidth=2, zorder=2)
    a1.axvspan(s["saved_pct_p25"], s["saved_pct_p75"], color=GRID, alpha=0.5, zorder=1, lw=0)
    a1.axvline(s["saved_pct_median"], color=TEXT, lw=1.5, ls="--", zorder=3)
    top = a1.get_ylim()[1] * 1.12
    a1.set_ylim(0, top)
    a1.text(s["saved_pct_median"] - 1, top * 0.98, "median %d%%" % round(s["saved_pct_median"]),
            ha="right", va="top", color=TEXT, fontsize=10)
    a1.text(s["saved_pct_p75"] + 0.5, top * 0.98, "middle half\n%d-%d%%" % (
        round(s["saved_pct_p25"]), round(s["saved_pct_p75"])), ha="left", va="top",
        color=TEXT2, fontsize=9)
    a1.set_xlim(min(40, 5 * int(min(saved) // 5)), 100)
    a1.set_xlabel("% of characters removed")
    a1.set_ylabel("number of bugs")
    a1.set_title("How much shorter each bug gets", loc="left", color=TEXT, fontsize=11)
    a1.xaxis.set_major_formatter(FuncFormatter(lambda v, _: "%d%%" % v))

    # 2. output vs input size (log-log), with "kept x%" guides
    xin = [r["in_chars"] for r in rows]
    xout = [r["out_chars"] for r in rows]
    lo, hi = min(xin) * 0.8, max(xin) * 1.25
    ylo, yhi = min(xout) * 0.7, max(xout) * 4
    for keep, lbl in ((1, "same size"), (0.1, "10% kept"), (0.01, "1% kept")):
        a2.plot([lo, hi], [lo * keep, hi * keep], color=TEXT2, lw=0.8, ls=":", zorder=1)
        x = min(hi * 0.5, yhi * 0.5 / keep)       # label just right of the guide, near the top
        a2.text(x * 1.15, x * keep, lbl, ha="left", va="center", color=TEXT2, fontsize=8.5,
                bbox=dict(fc=SURFACE, ec="none", pad=1))
    a2.scatter(xin, xout, s=14, color=BLUE, alpha=0.55, edgecolors="none", zorder=2)
    a2.set_xscale("log")
    a2.set_yscale("log")
    a2.set_xlim(lo, hi)
    a2.set_ylim(ylo, yhi)
    a2.set_xlabel("export size (characters)")
    a2.set_ylabel("after bugzip (characters)")
    a2.set_title("Bigger bugs shrink more (each dot is a bug)", loc="left", color=TEXT, fontsize=11)
    fmt = FuncFormatter(lambda v, _: ("%dM" % (v / 1e6)) if v >= 1e6 else
                        ("%dk" % (v / 1e3)) if v >= 1e3 else "%d" % v)
    a2.xaxis.set_major_formatter(fmt)
    a2.yaxis.set_major_formatter(fmt)

    for a in (a1, a2):
        a.grid(True, color=GRID, lw=0.8, zorder=0)
        a.set_axisbelow(True)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)
    fig.text(0.06, 0.01, "Total: %s -> %s characters (%d%% removed). One entry per ACI; "
             "stack traces moved to /tmp count as removed." % (
                 "{:,}".format(s["total_in_chars"]), "{:,}".format(s["total_out_chars"]),
                 round(s["total_saved_pct"])), color=TEXT2, fontsize=9)
    fig.savefig(path, dpi=150, bbox_inches="tight")


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    out = "out"
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        del args[i:i + 2]
    os.makedirs(out, exist_ok=True)
    rows = collect(args[0])
    s = summary(rows)
    with open(os.path.join(out, "stats.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": s, "bugs": rows}, f, indent=1)
    print(json.dumps(s, indent=1))
    try:
        plot(rows, s, os.path.join(out, "stats.png"))
        print("wrote", os.path.join(out, "stats.json"), "and", os.path.join(out, "stats.png"))
    except ImportError:
        print("wrote", os.path.join(out, "stats.json"), "(no matplotlib: no PNG)")


if __name__ == "__main__":
    main()
