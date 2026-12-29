# SetuScan

**Lay a phone on each span of a flyover. SetuScan tells an engineer which span to inspect first.**

Every bridge span vibrates at its own pitch, and losing stiffness lowers it. Similar spans should share a pitch, so SetuScan
compares neighbours instead of needing old records. *Setu* means bridge.

> **Status: early prototype, tested only in simulation.** It has not been validated on a real bridge or by a structural engineer.
> It ranks spans for inspection and must never be used to call a bridge safe.

![Vibration, spectrum and pitch from the virtual bridge](docs/figures/example.png)

## What is here

| Part | What it does |
|---|---|
| [`web/`](web) | Phone app: records, analyses and ranks on the phone, with no server |
| [`identify.py`](src/setuscan/identify.py), [`ssi.py`](src/setuscan/ssi.py) | Two independent ways to find the pitch: spectrum and subspace |
| [`compare.py`](src/setuscan/compare.py) | Mode matching, drift removal and the statistical test |
| [`fem.py`](src/setuscan/fem.py), [`traffic.py`](src/setuscan/traffic.py) | Finite-element span with vehicles driving over a rough road |
| [`experiments/`](experiments) | Reproduces every number in [`docs/results.md`](docs/results.md) |
| [`tests/`](tests) | Checks against beam theory, and that the app and Python agree |

## Quick start

    pip install -e ".[dev]"
    setuscan demo demo_survey                                   # simulated recordings; span 4 is weakened
    setuscan survey demo_survey/survey.csv --report report.html

Phone app: motion sensors need an `https://` address. Push this repo, set **Settings > Pages > Source** to *GitHub Actions*, and
open the link on a phone. On a computer, run `python -m http.server -d web` and choose **Try with simulated data**.

## What the simulation shows

100 virtual surveys per case, 6 spans, 5 minutes per recording. Full tables with intervals: [`docs/results.md`](docs/results.md).

![Detection against stiffness loss](docs/figures/detection.png)

**Works:** with healthy spans varying by 1%, it flags a 20% stiffness loss in 95% of surveys and a 10% loss in 52%.

**Does not work:**
- Damage near a support is almost invisible: a 30% loss over the end fifth of a span was never flagged.
- A 5% stiffness loss is missed in at least 94% of surveys.
- If healthy spans vary by 2%, a 10% loss is flagged only 13% of the time, and 7% of healthy flyovers raise a false alarm.

**So the key open question is how much healthy spans really vary.** Measuring that on real flyovers is the next step.

## How it works

    phone on span -> vertical acceleration -> pitch ± error -> same mode -> remove drift -> compare with median -> rank

The maths and the simplifications are in [`docs/method.md`](docs/method.md). To measure safely, read
[`docs/field-protocol.md`](docs/field-protocol.md).

## Development

    pytest                              # 33 tests, a few seconds
    ruff check .
    node web/tests/core.test.js
    python experiments/run.py           # about 10 minutes on 2 cores
    python experiments/report.py

`web/core.js` and `identify.py` + `compare.py` implement the same method. `tests/test_parity.py` fails if they drift apart, so
change both together.

## Related work

Phone-based bridge sensing and span comparison are both published ideas. This project combines them into a first-visit check.
- [Crowdsourcing bridge dynamic monitoring with smartphone vehicle trips](https://pmc.ncbi.nlm.nih.gov/articles/PMC10955948/), 2022
- [App4SHM, a smartphone application for structural health monitoring](https://pmc.ncbi.nlm.nih.gov/articles/PMC9655388/), 2022
- [Bridge frequencies from stationary and drive-by phones](https://www.mdpi.com/2412-3811/9/12/218), 2024
- [Z24 bridge: temperature against damage](https://arxiv.org/pdf/2209.05134), 2022

MIT licence.
