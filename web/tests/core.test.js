/* node web/tests/core.test.js        quick checks
   node web/tests/core.test.js full   Monte Carlo on simulated bridges */
const S = require("../core.js"),
  assert = require("assert"),
  rnd = (
    (s) => () =>
      (s = (s * 16807) % 2147483647) / 2147483647
  )(4242),
  gauss = () => Math.sqrt(-2 * Math.log(rnd())) * Math.cos(2 * Math.PI * rnd());
let a = S.analyse(S.simulate({ f: 3.5, seed: 3 }));
assert(a.ok, a.issues.join());
assert(Math.abs(a.f / 3.5 - 1) < 0.01, "pitch " + a.f);
assert(!S.analyse(S.simulate({ amp: 0, seed: 5 })).ok, "pure noise must be rejected");
let moved = S.simulate({ seed: 6 });
moved = moved.map((r, i) => (i < moved.length / 2 ? r : [r[0], r[1] + 1.5, r[2], r[3]]));
assert(S.analyse(moved).issues.some((x) => /moved/.test(x)));
assert(!S.analyse(S.simulate({ T: 10 })).ok);
const raw = S.simulate({ T: 40, seed: 8 });
assert.equal(S.parseCSV('"Time (s)","X","Y","Z"\n' + raw.map((r) => r.join(",")).join("\n")).length, raw.length);
assert.equal(
  S.parseCSV("Time;X;Y;Z\n" + raw.map((r) => r.map((v) => String(v).replace(".", ",")).join(";")).join("\n")).length,
  raw.length,
);
console.log("quick checks passed");

function survey({ loss = 0, spread = 0.005, drift = 0, T = 300, spans = 6, correct = true }) {
  const base = 2.8 + 1.7 * rnd(),
    order = [1, 2, 3, 1, 4, 5, 6, 1],
    f = {};
  for (let i = 1; i <= spans; i++) f[i] = base * (1 + spread * gauss());
  const hurt = 1 + Math.floor(rnd() * spans);
  if (loss) f[hurt] *= Math.sqrt(1 - loss);
  const R = order.map((s, i) => ({
    span: s,
    time: i * T,
    a: S.analyse(S.simulate({ f: f[s] * (1 + (drift * i) / 7), T, seed: 1 + Math.floor(rnd() * 1e9) })),
  }));
  const c = S.compare(R, { drift: correct });
  if (!c.ready) return { unusable: 1 };
  const flag = c.rows.filter((r) => r.status === "different").map((r) => r.span);
  return { hit: flag.includes(hurt) && loss > 0, wrong: flag.filter((s) => !(loss && s === hurt)).length > 0 };
}
if (process.argv[2] === "full") {
  const N = 60,
    run = (name, o) => {
      const r = Array.from({ length: N }, () => survey(o)),
        p = (k) => Math.round((100 * r.filter((x) => x[k]).length) / N) + "%";
      console.log(
        name.padEnd(46),
        "damaged span found",
        p("hit").padStart(4),
        "| wrong span flagged",
        p("wrong").padStart(4),
        "| unusable",
        p("unusable"),
      );
    };
  console.log("6 spans, 5 min each, " + N + " simulated surveys per row");
  for (const l of [0, 0.05, 0.1, 0.2]) run("stiffness loss " + l * 100 + "%", { loss: l });
  run("no damage, 6% drift, corrected", { drift: -0.06 });
  run("no damage, 6% drift, NOT corrected", { drift: -0.06, correct: false });
  run("15% loss, 6% drift, corrected", { loss: 0.15, drift: -0.06 });
  run("no damage, healthy spans vary 2%", { spread: 0.02 });
  run("15% loss, healthy spans vary 2%", { loss: 0.15, spread: 0.02 });
  run("30% loss, healthy spans vary 2%", { loss: 0.3, spread: 0.02 });
  run("15% loss, 1 min recordings", { loss: 0.15, T: 60 });
}
// Tabletop model: 30 s, a gentle tap about every 4 s, ring-down in between.
function taps(f, seed) {
  let q = seed,
    u = () => (q = (q * 16807) % 2147483647) / 2147483647;
  const fs = 60,
    out = [],
    hit = [];
  for (let t = 1; t < 30; t += 3 + 2 * u()) hit.push([t, 0.5 + u()]);
  for (let i = 0; i < 30 * fs; i++) {
    const t = i / fs;
    let v = 0;
    for (const [h, a] of hit) if (t > h) v += a * Math.exp(-0.02 * 2 * Math.PI * f * (t - h)) * Math.sin(2 * Math.PI * f * (t - h));
    out.push([t, 0.1 + 0.015 * (u() - 0.5), 0.015 * (u() - 0.5), 9.8 + v + 0.03 * (u() - 0.5)]);
  }
  return out;
}
{
  let found = 0,
    wrong = 0,
    bad = 0;
  const N = 100;
  for (let k = 0; k < N; k++) {
    const base = 6 + 10 * rnd(),
      hurt = 1 + Math.floor(rnd() * 4);
    const R = [1, 2, 3, 1, 4, 1].map((s, i) => ({
      span: s,
      time: i * 60,
      a: S.analyse(taps(base * (1 + (0.005 * (s - 2.5)) / 1.5) * (s === hurt ? 0.9 : 1), 1 + Math.floor(rnd() * 1e9)), { tapped: true }),
    }));
    const c = S.compare(R);
    if (!c.ready) {
      bad++;
      continue;
    }
    const fl = c.rows.filter((r) => r.status === "different").map((r) => r.span);
    if (fl.includes(hurt)) found++;
    if (fl.some((s) => s !== hurt)) wrong++;
  }
  console.log(`tapped 4-span model, one span 10% lower in pitch, ${N} runs: found ${found}, wrong span ${wrong}, unusable ${bad}`);
}
