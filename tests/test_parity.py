"""The phone app (JavaScript) and this package must give the same answers."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from setuscan import Reading, analyse, compare
from setuscan.traffic import Traffic, deck_acceleration
from setuscan.virtual import Damage, Flyover, Phone, visit_order

WEB = Path(__file__).parents[1] / "web"
SCRIPT = """
const S=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0));
const R=d.map(r=>({span:r.span,time:r.time,a:S.analyse(r.rows)}));
console.log(JSON.stringify({a:R.map(r=>r.a.peaks.map(p=>[p.f,p.u])),c:S.compare(R)}));"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_javascript_and_python_agree():
    rng = np.random.default_rng(21)
    spans = Flyover(fault=2, damage=(Damage(0.25),)).build(rng)
    recs = [(s, i * 120.0, Phone().record(deck_acceleration(spans[s], 120, Traffic(), rng), 240.0, rng)) for i, s in enumerate(visit_order(6))]
    data = [{"span": s, "time": t, "rows": np.c_[r.t, r.xyz].tolist()} for s, t, r in recs]
    run = subprocess.run(["node", "-e", SCRIPT, str(WEB / "core.js")], input=json.dumps(data), capture_output=True, text=True, check=True)
    js = json.loads(run.stdout)
    py = [analyse(r) for _, _, r in recs]
    for a, b in zip(py, js["a"]):
        assert [p.f for p in a.peaks] == pytest.approx([v[0] for v in b], rel=1e-3)
        assert [p.u for p in a.peaks] == pytest.approx([v[1] for v in b], rel=0.05)
    result = compare([Reading(s, t, a) for (s, t, _), a in zip(recs, py)])
    theirs = {r["span"]: r for r in js["c"]["rows"]}
    for s in result.spans:
        assert s.f == pytest.approx(theirs[s.span]["f"], rel=1e-3)
        assert s.limit == pytest.approx(theirs[s.span]["limit"], rel=0.05)
        assert s.status == theirs[s.span]["status"]
