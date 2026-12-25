"""python -m tosefta_nikkud texts/<masekhet> [--review] [--out out] [--site folder]"""

import argparse
import html
import os
import sys

from . import report, review
from .pipeline import run
from .texts import FormatError


def write(masekhet_dir, out):
    """Run the tool on one masekhet and write its two files. Returns (result, output folder)."""
    result = run(masekhet_dir)
    out_dir = os.path.join(out, result.name)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "pointed.txt"), "w", encoding="utf-8", newline="") as f:
        f.write(result.output)
    with open(os.path.join(out_dir, "report.html"), "w", encoding="utf-8") as f:
        f.write(report.build(result))
    return result, out_dir


def write_site(results, folder):
    """The review pages as a website: one page per masekhet, and a front page."""
    for result in results:
        os.makedirs(os.path.join(folder, result.name), exist_ok=True)
        with open(os.path.join(folder, result.name, "index.html"), "w", encoding="utf-8") as f:
            f.write(report.build(result))
    names = [html.escape(r.name) for r in results]
    if len(names) == 1:
        front = f'<meta http-equiv="refresh" content="0; url={names[0]}/">'
    else:
        front = "<ul>" + "".join(f'<li><a href="{n}/">{n.replace("-", " ").title()}</a></li>' for n in names) + "</ul>"
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Tosefta nikkud</title>{front}</html>\n')


def summary(result, out_dir):
    outs = result.outcomes
    left = sum(1 for it in result.items if any(outs[k].open_flags for k in it))
    print(
        f"{result.name}: {sum(1 for o in outs if o.pointed)}/{len(outs)} words pointed, "
        f"{sum(1 for o in outs if o.open_flags)} flagged ({left} places to review), "
        f"{result.vc_count} verse completions -> {out_dir}/"
    )
    for p in result.correction_problems:
        print(f"  corrections.tsv {p}", file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m tosefta_nikkud", description=__doc__)
    ap.add_argument("masekhet", nargs="+", help="masekhet folders, e.g. texts/rosh-hashanah")
    ap.add_argument("--out", default="out", help="output folder (default: out)")
    ap.add_argument("--review", action="store_true", help="open the review page and save answers as you go")
    ap.add_argument("--site", metavar="FOLDER", help="also write the review pages as a website")
    args = ap.parse_args(argv)
    if args.review and len(args.masekhet) > 1:
        ap.error("--review takes one masekhet at a time")
    status, results = 0, []
    for d in args.masekhet:
        try:
            result, out_dir = write(d, args.out)
            summary(result, out_dir)
            results.append(result)
        except FormatError as e:
            print(f"error: {e}", file=sys.stderr)
            status = 1
            continue
        if args.review:
            def rebuild(token):
                result, _ = write(d, args.out)
                return result, report.build(result, token)

            review.serve(d, rebuild)
            summary(*write(d, args.out))
    if args.site and not status:
        write_site(results, args.site)
    return status


if __name__ == "__main__":
    sys.exit(main())
