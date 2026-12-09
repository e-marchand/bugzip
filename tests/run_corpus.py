#!/usr/bin/env python3
"""Run bugzip over a folder of real bug exports (kept OUTSIDE this repo) and report
crashes, files not recognized, compression ratio and slowest files.

  python3 tests/run_corpus.py /path/to/exports [--out DIR]   (--out: also write results)
"""
import glob
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bugzip  # noqa: E402


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    out = None
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        del args[i:i + 2]
        os.makedirs(out, exist_ok=True)
    files = sorted({os.path.realpath(f) for f in glob.glob(os.path.join(args[0], "**", "*.md"), recursive=True)})
    fails, skipped, rows = [], [], []
    for f in files:
        src = open(f, encoding="utf-8", errors="replace").read()
        t = time.time()
        try:
            res = bugzip.compress(src)
        except Exception as e:  # noqa: BLE001
            fails.append((f, repr(e)))
            continue
        dt = time.time() - t
        if res is None:
            skipped.append(f)
            continue
        rows.append((len(res) / max(len(src), 1), len(src), len(res), dt, f))
        if out:
            with open(os.path.join(out, os.path.basename(f)), "w", encoding="utf-8") as fh:
                fh.write(res)
    print("files %d  crashes %d  not-a-bug %d" % (len(files), len(fails), len(skipped)))
    for f, e in fails[:20]:
        print("CRASH", f, e)
    for f in skipped[:10]:
        print("SKIP ", f)
    if rows:
        tin, tout = sum(r[1] for r in rows), sum(r[2] for r in rows)
        print("total %d -> %d chars (%d%%), median ratio %d%%" % (
            tin, tout, 100 * tout // tin, 100 * statistics.median(r[0] for r in rows)))
        print("least compressed:")
        for r in sorted(rows)[-5:]:
            print("  %3d%% %8d -> %6d  %s" % (100 * r[0], r[1], r[2], r[4]))
        print("slowest:")
        for r in sorted(rows, key=lambda r: -r[3])[:3]:
            print("  %.2fs %8d chars  %s" % (r[3], r[1], r[4]))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
