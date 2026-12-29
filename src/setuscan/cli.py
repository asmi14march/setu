"""Command line: setuscan analyse | survey | demo"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .compare import Reading, compare
from .identify import analyse
from .recording import load_csv, save_csv
from .report import LABEL, html


def _show(result):
    print(f"{'span':>6} {'pitch Hz':>9} {'diff':>7} {'limit':>7}  result")
    for s in result.spans:
        print(f"{s.span!s:>6} {s.f:9.3f} {s.difference:+7.1%} {s.limit:7.1%}  {LABEL[s.status]}")
    for w in result.warnings:
        print("note:", w)


def _survey(manifest: Path, tapped=False):
    readings = []
    with manifest.open(newline="", encoding="utf-8-sig") as fh:
        for i, row in enumerate(csv.DictReader(fh)):
            a = analyse(load_csv(manifest.parent / row["file"]), tapped=tapped)
            if not a.ok:
                print(f"skipped {row['file']}: {'; '.join(a.issues)}", file=sys.stderr)
            readings.append(Reading(row["span"], float(row.get("time_s") or i * 600), a))
    return compare(readings)


def _demo(folder: Path, seed: int):
    from .fem import Damage
    from .traffic import Traffic, deck_acceleration
    from .virtual import Flyover, Phone, visit_order
    rng = np.random.default_rng(seed)
    spans = Flyover(fault=4, damage=(Damage(0.25),)).build(rng)
    folder.mkdir(parents=True, exist_ok=True)
    lines = ["file,span,time_s"]
    for i, s in enumerate(visit_order(6)):
        name = f"visit{i + 1:02d}_span{s}.csv"
        save_csv(Phone().record(deck_acceleration(spans[s], 180, Traffic(), rng), 240.0, rng), folder / name)
        lines.append(f"{name},{s},{i * 300}")
    (folder / "survey.csv").write_text("\n".join(lines) + "\n")
    print(f"Wrote {len(lines) - 1} SIMULATED recordings to {folder}. Span 4 has 25% less stiffness.")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="setuscan", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyse", help="find the pitch in one CSV recording")
    a.add_argument("file", type=Path)
    s = sub.add_parser("survey", help="compare spans listed in a CSV with columns file, span, time_s")
    s.add_argument("manifest", type=Path)
    s.add_argument("--report", type=Path, help="write an HTML report")
    s.add_argument("--json", type=Path, help="write the full result")
    for q in (a, s):
        q.add_argument("--tapped", action="store_true", help="the span was tapped by hand (tabletop model)")
    d = sub.add_parser("demo", help="write a simulated survey to try")
    d.add_argument("folder", type=Path)
    d.add_argument("--seed", type=int, default=1)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            _demo(args.folder, args.seed)
        elif args.cmd == "analyse":
            r = analyse(load_csv(args.file), tapped=args.tapped)
            for q in r.peaks:
                print(f"{q.f:8.3f} Hz ± {q.u:.3f}   {q.snr:.0f} dB")
            for i in r.issues:
                print("problem:", i)
            return 0 if r.ok else 1
        else:
            r = _survey(args.manifest, args.tapped)
            _show(r)
            if args.report:
                args.report.write_text(html(r, args.manifest.parent.resolve().name), encoding="utf-8")
            if args.json:
                args.json.write_text(json.dumps(asdict(r), indent=1))
    except (OSError, ValueError, KeyError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
