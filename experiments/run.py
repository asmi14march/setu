"""Reproduce every number in docs/results.md.   python experiments/run.py [--surveys 100] [--quick]"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

from setuscan import analyse
from setuscan.fem import Damage, Span, modes
from setuscan.ssi import identify
from setuscan.traffic import Traffic, deck_acceleration
from setuscan.virtual import Flyover, Phone, survey

OUT = Path(__file__).parents[1] / "results"


def wilson(k: int, n: int) -> tuple[float, float]:
    """95% interval for a proportion."""
    if n == 0:
        return 0.0, 1.0
    z, p = 1.96, k / n
    mid, half = p + z * z / (2 * n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return float(max(0, (mid - half) / (1 + z * z / n))), float(min(1, (mid + half) / (1 + z * z / n)))


def _survey_batch(job):
    case, seed, n = job
    fly, kw = case["flyover"], case.get("survey", {})
    count = {"found": 0, "wrong": 0, "invalid": 0}
    for i in range(n):
        rng = np.random.default_rng([seed, i])
        broken = bool(fly.damage) or fly.bearing_loss > 0
        this = replace(fly, fault=int(rng.integers(1, fly.spans + 1)) if broken else None)
        try:
            r = survey(this, rng, **kw)
        except ValueError:  # fewer than 4 usable spans
            count["invalid"] += 1
            continue
        if not r.valid:
            count["invalid"] += 1
            continue
        count["found"] += this.fault in r.flagged
        count["wrong"] += any(s != this.fault for s in r.flagged)
    return {"label": case["label"], "n": n, **count, "found_ci": wilson(count["found"], n), "wrong_ci": wilson(count["wrong"], n)}


def _pitch_batch(job):
    minutes, seed, n = job
    err = {"spectrum": [], "subspace": []}
    missed = {"spectrum": 0, "subspace": 0}
    cover = 0
    for i in range(n):
        rng = np.random.default_rng([seed, i])
        span = Span(stiffness=2.8e10 * rng.uniform(0.6, 1.5), damping=rng.uniform(0.008, 0.02))
        true = modes(span).f[0]
        rec = Phone().record(deck_acceleration(span, minutes * 60, Traffic(), rng), 240.0, rng)
        a, m = analyse(rec), identify(rec)
        for name, f in (("spectrum", a.f if a.ok else np.nan), ("subspace", m[0].f if m else np.nan)):
            if np.isfinite(f) and abs(f / true - 1) < 0.15:
                err[name].append(f / true - 1)
            else:
                missed[name] += 1
        cover += a.ok and abs(a.f - true) < 2 * a.u
    return {"minutes": minutes, "n": n, "covered_by_2u": cover / n,
            **{k: {"rms_error": float(np.sqrt(np.mean(np.square(v)))), "bias": float(np.mean(v)), "missed": missed[k]} for k, v in err.items()}}


def cases():
    whole = {loss: (Damage(loss),) if loss else () for loss in (0, 0.05, 0.10, 0.15, 0.20, 0.30)}
    grid = [{"label": {"loss": loss, "scatter": sc}, "flyover": Flyover(scatter=sc, damage=d)} for sc in (0.005, 0.01, 0.02) for loss, d in whole.items()]
    kinds = {
        "Whole span, 20% loss": {"damage": (Damage(0.2),)},
        "Middle fifth, 30% loss": {"damage": (Damage(0.3, 0.4, 0.6),)},
        "Middle tenth, 30% loss": {"damage": (Damage(0.3, 0.45, 0.55),)},
        "Fifth beside a support, 30% loss": {"damage": (Damage(0.3, 0.0, 0.2),)},
        "Bearings 50% softer": {"bearing_loss": 0.5},
        "Bearings 90% softer": {"bearing_loss": 0.9},
    }
    base = modes(Span()).f[0]
    types = []
    for name, kw in kinds.items():
        hurt = Span(damage=kw.get("damage", ()), bearing=Span().bearing * (1 - kw.get("bearing_loss", 0)))
        types.append({"label": {"type": name, "pitch_change": float(modes(hurt).f[0] / base - 1)}, "flyover": Flyover(scatter=0.01, **kw)})
    hurt, ref = (Damage(0.2),), {}
    conditions = {
        "Baseline": ref,
        "1 minute per span": {"minutes": 1.0},
        "2 minutes per span": {"minutes": 2.0},
        "Light traffic, 4 vehicles a minute": {"traffic": Traffic(per_minute=4)},
        "Heavy traffic, 40 a minute": {"traffic": Traffic(per_minute=40)},
        "Rough road, class C": {"traffic": Traffic(roughness=256e-6)},
        "Noisy phone, 4 times the noise": {"phone": Phone(noise=0.048)},
        "5% pitch drift, corrected": {"drift": -0.05},
        "5% pitch drift, not corrected": {"drift": -0.05, "correct_drift": False},
    }
    cond = [{"label": {"condition": name, "damaged": bool(d)}, "flyover": Flyover(scatter=0.01, damage=d), "survey": kw}
            for name, kw in conditions.items() for d in (hurt, ())]
    return {"grid": grid, "types": types, "conditions": cond}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--surveys", type=int, default=100)
    p.add_argument("--quick", action="store_true", help="8 surveys per case, to check that everything runs")
    a = p.parse_args()
    n, start, res = 8 if a.quick else a.surveys, time.time(), {}
    deck_acceleration(Span(), 5, Traffic(), np.random.default_rng(0))  # compile once before starting workers
    with ProcessPoolExecutor() as pool:
        res["pitch"] = list(pool.map(_pitch_batch, [(m, 100 + i, 2 * n) for i, m in enumerate((1, 2, 5, 10))]))
        for k, (name, group) in enumerate(cases().items()):
            res[name] = list(pool.map(_survey_batch, [(c, 1000 * (k + 1) + i, n) for i, c in enumerate(group)]))
            print(f"{name}: {len(group)} cases, {time.time() - start:.0f} s", flush=True)
    res["surveys_per_case"] = n
    OUT.mkdir(exist_ok=True)
    (OUT / ("quick.json" if a.quick else "results.json")).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
