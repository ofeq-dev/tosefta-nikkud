"""python -m tosefta_nikkud texts/<masekhet> [--out out]"""

import argparse
import collections
import os
import sys

from . import report
from .pipeline import run
from .texts import FormatError


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m tosefta_nikkud", description=__doc__)
    ap.add_argument("masekhet", nargs="+", help="masekhet folders, e.g. texts/rosh-hashanah")
    ap.add_argument("--out", default="out", help="output folder (default: out)")
    args = ap.parse_args(argv)
    status = 0
    for d in args.masekhet:
        try:
            result = run(d)
        except FormatError as e:
            print(f"error: {e}", file=sys.stderr)
            status = 1
            continue
        out_dir = os.path.join(args.out, result.name)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "pointed.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(result.output)
        with open(os.path.join(out_dir, "report.html"), "w", encoding="utf-8") as f:
            f.write(report.build(result))
        outs = result.outcomes
        flags = collections.Counter(r for o in outs for r in o.open_flags)
        print(
            f"{result.name}: {sum(1 for o in outs if o.pointed)}/{len(outs)} words pointed, "
            f"{sum(1 for o in outs if o.open_flags)} flagged, {result.vc_count} verse completions"
            f" -> {out_dir}/"
        )
        for p in result.correction_problems:
            print(f"  corrections.tsv {p}", file=sys.stderr)
    return status


if __name__ == "__main__":
    sys.exit(main())
