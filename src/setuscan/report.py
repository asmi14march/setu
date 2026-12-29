"""One-page HTML report with no external files."""
from __future__ import annotations

from html import escape

from .compare import SurveyResult

LABEL = {"different": "Inspect first", "similar": "Similar", "unclear": "Unclear"}
COLOUR = {"different": "#c2410c", "similar": "#0a3ba8", "unclear": "#5a6a8c"}


def _bridge(result: SurveyResult) -> str:
    rows = sorted(result.spans, key=lambda s: str(s.span).zfill(6))
    w, parts = 900 / len(rows), []
    for i, s in enumerate(rows):
        x, c = i * w, COLOUR[s.status]
        parts.append(f'<rect x="{x+3:.1f}" y="20" width="{w-6:.1f}" height="16" fill="{c}"/>'
                     f'<path d="M{x+w*.08:.1f} 36v46M{x+w*.92:.1f} 36v46" stroke="#9db2dc" stroke-width="6"/>'
                     f'<text x="{x+w/2:.1f}" y="62" text-anchor="middle" font-size="18" font-weight="700">{escape(str(s.span))}</text>'
                     f'<text x="{x+w/2:.1f}" y="84" text-anchor="middle" font-size="15" fill="{c}">{s.difference:+.1%}</text>')
    return f'<svg viewBox="0 0 900 95" role="img" aria-label="Spans coloured by result">{"".join(parts)}</svg>'


def html(result: SurveyResult, name: str = "Bridge survey") -> str:
    flagged = ", ".join(escape(str(s)) for s in result.flagged)
    title = ("This comparison is not reliable" if not result.valid else f"Inspect span {flagged} first" if flagged
             else "Not clear enough to rank" if any(s.status == "unclear" for s in result.spans) else "No span stands out")
    rows = "".join(f"<tr><td>{escape(str(s.span))}</td><td>{s.f:.3f} ± {s.u:.3f}</td><td>{s.difference:+.1%}</td><td>± {s.limit:.1%}</td>"
                   f'<td style="color:{COLOUR[s.status]};font-weight:700">{LABEL[s.status]}</td></tr>' for s in result.spans)
    notes = "".join(f"<li>{escape(w)}</li>" for w in result.warnings)
    drift = "" if result.drift is None else f"<p>Reference span changed by {result.drift:.1%}; {'removed' if result.drift_removed else 'too small to correct'}.</p>"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(name)}</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;color:#0b1f4d;max-width:900px;margin:40px auto;padding:0 20px}}h1{{color:#0a3ba8}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}td,th{{text-align:left;padding:8px;border-bottom:1px solid #c9d3e8}}</style>
<p>{escape(name)}</p><h1>{title}</h1>{_bridge(result)}<table><tr><th>Span</th><th>Pitch (Hz)</th><th>Difference</th><th>Limit</th><th>Result</th></tr>{rows}</table>
{drift}<ul>{notes}</ul><p><b>This ranks spans for inspection. It cannot show that a bridge is safe.</b> It can miss cracks, corrosion, foundation
faults and damage shared by every span.</p></html>"""
