"use strict";
const $ = (i) => document.getElementById(i),
  KEY = "setuscan1";
let S = null,
  sel = 1,
  buf = null,
  lock = null,
  tick = 0,
  last = null;
const save = () => {
    try {
      localStorage.setItem(KEY, JSON.stringify(S));
    } catch (e) {}
  },
  opts = () => ({ fmin: S.lo, fmax: S.hi, tapped: S.dur <= 30 }),
  cmp = () => Setu.compare(S.R, { natural: 0.01 });
const good = (s) => S.R.filter((r) => r.span === s && r.a.ok);
function next() {
  const refs = good(1).length,
    done = S.R.filter((r) => r.a.ok && r.span !== 1).length,
    left = [];
  for (let s = 1; s <= S.n; s++) if (!good(s).length) left.push(s);
  if (!refs) return 1;
  if (!left.length) return refs < 2 || S.R.filter((r) => r.a.ok).at(-1).span !== 1 ? 1 : 0;
  return refs < 1 + Math.floor(done / 3) ? 1 : left[0];
}
function el(t, a, p, x) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", t);
  for (const k in a) e.setAttribute(k, a[k]);
  if (x != null) e.textContent = x;
  p && p.append(e);
  return e;
}
function bridge() {
  const g = $("bridge"),
    n = S ? S.n : 4,
    W = 720,
    s = W / n,
    c = S && S.R.length ? cmp() : null,
    st = {};
  g.replaceChildren();
  g.setAttribute("viewBox", `0 0 ${W} 118`);
  if (c && c.ready && c.valid) c.rows.forEach((r) => (st[r.span] = r));
  for (let i = 1; i <= n; i++) {
    const x = (i - 1) * s,
      r = st[i],
      m = S && good(i).length,
      col = r ? { different: "#ff8a7d", similar: "#7fd0b0", unclear: "#b9c5cb" }[r.status] : m ? "#dfe8ec" : "#54717f",
      q = el(
        "g",
        S
          ? {
              tabindex: 0,
              role: "button",
              "aria-label": `Span ${i}${r ? ", " + r.status : m ? ", measured" : ", not measured"}`,
              style: "cursor:pointer",
            }
          : {},
        g,
      );
    el("rect", { x, y: 0, width: s, height: 118, fill: "transparent" }, q);
    el("rect", { x: x + 3, y: 42, width: s - 6, height: 15, fill: col }, q);
    el("path", { d: `M${x + s * 0.06} 57v44M${x + s * 0.94} 57v44`, stroke: "#7d97a3", "stroke-width": 5 }, q);
    if (S && i === sel) el("path", { d: `M${x + s / 2 - 9} 22h18l-9 13z`, fill: "#f2b705" }, q);
    el("text", { x: x + s / 2, y: 82, fill: "#fff", "text-anchor": "middle", "font-size": n > 12 ? 17 : 22, "font-weight": 700 }, q, i);
    if (r && n <= 10)
      el(
        "text",
        { x: x + s / 2, y: 105, fill: col, "text-anchor": "middle", "font-size": 17 },
        q,
        (r.D >= 0 ? "+" : "") + (r.D * 100).toFixed(1) + "%",
      );
    if (S) {
      const f = () => {
        if (!buf) {
          sel = i;
          show();
        }
      };
      q.onclick = f;
      q.onkeydown = (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          f();
        }
      };
    }
  }
}
function curve(cv, pts, mark) {
  const w = cv.clientWidth,
    h = 150,
    d = devicePixelRatio || 1;
  if (!w || pts.length < 2) return;
  cv.width = w * d;
  cv.height = h * d;
  const g = cv.getContext("2d");
  g.scale(d, d);
  const xs = pts.map((p) => p[0]),
    ys = pts.map((p) => p[1]),
    x0 = xs[0],
    x1 = xs.at(-1),
    y0 = Math.min(...ys),
    y1 = Math.max(...ys),
    X = (x) => 6 + ((x - x0) / (x1 - x0 || 1)) * (w - 12),
    Y = (y) => h - 22 - ((y - y0) / (y1 - y0 || 1)) * (h - 34);
  if (mark) {
    g.strokeStyle = "#d59f00";
    g.lineWidth = 3;
    g.beginPath();
    g.moveTo(X(mark), 6);
    g.lineTo(X(mark), h - 20);
    g.stroke();
  }
  g.strokeStyle = "#17303d";
  g.lineWidth = 1.6;
  g.beginPath();
  pts.forEach((p, i) => g[i ? "lineTo" : "moveTo"](X(p[0]), Y(p[1])));
  g.stroke();
  if (mark) {
    g.fillStyle = "#4c616c";
    g.font = "13px sans-serif";
    g.fillText(x0.toFixed(1) + " Hz", 6, h - 4);
    g.textAlign = "right";
    g.fillText(x1.toFixed(0) + " Hz", w - 6, h - 4);
  }
}
function show() {
  $("setup").hidden = !!S;
  $("rec").hidden = !S;
  $("sim").hidden = !(S && S.sim);
  bridge();
  if (!S) {
    $("last").hidden = $("res").hidden = true;
    return;
  }
  const nx = next();
  $("rt").textContent = `Span ${sel}`;
  if (!buf)
    $("rs").textContent =
      nx === 0
        ? "Survey complete. You can still repeat any span."
        : sel === 1 && good(1).length
          ? "Repeat span 1 to check for temperature drift. Put the phone in the same place."
          : S.dur <= 30
            ? "Lay the phone flat at mid-span. After the countdown, tap the span gently every few seconds."
            : "Lay the phone flat at mid-span and step away. Passing traffic provides the vibration.";
  $("last").hidden = !last;
  if (last) {
    const a = last.a;
    $("lt").textContent = `Span ${last.span}: ${a.ok ? "good recording" : "record again"}`;
    $("lf").textContent = a.f ? a.f.toFixed(3) + " Hz" : "No pitch";
    $("lu").textContent = a.f ? `± ${a.u.toFixed(3)} Hz, ${a.T.toFixed(0)} s at ${a.fs.toFixed(0)} readings a second` : "";
    $("li").replaceChildren(
      ...a.issues.map((t) => {
        const p = document.createElement("p");
        p.className = "w";
        p.textContent = t;
        return p;
      }),
    );
    $("spec").hidden = !a.spec;
    if (a.spec) curve($("spec"), a.spec, a.f);
  }
  const c = cmp();
  $("res").hidden = !c.ready;
  if (c.ready) {
    const o = c.rows.filter((r) => r.status === "different"),
      un = c.rows.filter((r) => r.status === "unclear"),
      names = o.map((r) => r.span).join(", ");
    $("vt").textContent = !c.valid
      ? "This comparison is not reliable"
      : o.length
        ? `Inspect span ${names} first`
        : un.length
          ? "Not clear enough to rank"
          : "No span stands out";
    $("vd").textContent =
      (S.name ? S.name + ". " : "") +
      (!c.valid
        ? "Check the notes below before using these numbers."
        : o.length
          ? "Its pitch differs from the other spans by more than the measurement error. Repeat it once to confirm."
          : un.length
            ? "Some measurements are too uncertain. Record for longer."
            : "All measured spans agree within the measurement limits.");
    $("vw").replaceChildren(
      ...c.warnings.map((t) => {
        const p = document.createElement("p");
        p.className = "w";
        p.textContent = t;
        return p;
      }),
    );
    const T = $("tb");
    T.replaceChildren();
    const row = (v, h, k) => {
      const q = T.insertRow();
      v.forEach((x, i) => {
        const d = document.createElement(h);
        d.textContent = x;
        if (i === 4 && k) d.className = k;
        q.append(d);
      });
    };
    row(["Span", "Hz", "Difference", "Limit", "Result"], "th");
    for (const r of c.rows)
      row(
        [
          r.span,
          r.f.toFixed(2),
          (r.D >= 0 ? "+" : "") + (r.D * 100).toFixed(1) + "%",
          "±" + (r.limit * 100).toFixed(1) + "%",
          { different: "Inspect first", similar: "Similar", unclear: "Unclear" }[r.status],
        ],
        "td",
        r.status,
      );
    $("vn").textContent =
      (c.drift
        ? `Span ${c.drift.span} changed by ${(c.drift.size * 100).toFixed(1)}% between visits; ${c.drift.applied ? "this drift was removed" : "too small to correct"}. `
        : "") + `Assumed healthy scatter: ${(c.scatter * 100).toFixed(1)}%.`;
  }
}
function add(span, samples, time) {
  const a = Setu.analyse(samples, opts());
  a.spec = a.spec && a.spec.map((p) => [p[0], p[1]]);
  last = { span, time, a, raw: samples.length };
  S.R.push(last);
  save();
  const n = next();
  if (a.ok && n) sel = n;
  show();
}
const onM = (e) => {
  const a = e.accelerationIncludingGravity && e.accelerationIncludingGravity.x != null ? e.accelerationIncludingGravity : e.acceleration;
  if (a && a.x != null && buf && buf.on) buf.d.push([(e.timeStamp || performance.now()) / 1000, a.x, a.y, a.z]);
};
function end() {
  clearInterval(tick);
  removeEventListener("devicemotion", onM);
  lock && lock.release && lock.release().catch(() => {});
  lock = null;
  const b = buf;
  buf = null;
  $("clock").hidden = $("live").hidden = $("stop").hidden = true;
  $("go").hidden = $("imp").hidden = false;
  return b;
}
$("go").onclick = async () => {
  if (!isSecureContext) {
    $("rs").textContent = "Motion sensors need an https:// address. See the README.";
    return;
  }
  if (!("DeviceMotionEvent" in window)) {
    $("rs").textContent = "This device has no motion sensor access. Import a CSV instead.";
    return;
  }
  try {
    if (DeviceMotionEvent.requestPermission && (await DeviceMotionEvent.requestPermission()) !== "granted") throw 0;
  } catch (e) {
    $("rs").textContent = "Motion access was refused. Allow it in the browser settings and try again.";
    return;
  }
  try {
    lock = await navigator.wakeLock.request("screen");
  } catch (e) {}
  buf = { d: [], on: false, span: sel, t0: performance.now() + 5000 };
  addEventListener("devicemotion", onM);
  $("go").hidden = $("imp").hidden = true;
  $("clock").hidden = $("stop").hidden = $("live").hidden = false;
  $("rs").textContent =
    S.dur <= 30 ? "Recording starts after the countdown. Tap the span gently every few seconds." : "Step away from the phone.";
  tick = setInterval(() => {
    const t = (performance.now() - buf.t0) / 1000;
    buf.on = t >= 0;
    $("clock").textContent = t < 0 ? "Starts in " + Math.ceil(-t) : Math.max(0, Math.ceil(S.dur - t)) + " s left";
    if (t > 3 && !buf.d.length) {
      end();
      $("rs").textContent = "No sensor readings arrived. Try Chrome or Safari on a phone.";
      return;
    }
    const q = buf.d.slice(-300);
    if (q.length > 10) {
      const m = [1, 2, 3].map((i) => q.reduce((s, r) => s + r[i], 0) / q.length),
        n = Math.hypot(...m) || 1;
      curve(
        $("live"),
        q.map((r) => [r[0], (r[1] * m[0] + r[2] * m[1] + r[3] * m[2]) / n]),
      );
    }
    if (t >= S.dur) {
      const b = end();
      $("rs").textContent = "Analysing...";
      setTimeout(() => add(b.span, b.d, Date.now() / 1000), 30);
    }
  }, 200);
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden && buf) {
    end();
    $("rs").textContent = "Recording stopped because the app was hidden. Record this span again.";
  }
});
$("stop").onclick = () => {
  end();
  show();
};
$("csvb").onclick = () => $("csv").click();
$("csv").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  try {
    add(sel, Setu.parseCSV(await f.text()), f.lastModified / 1000);
  } catch (x) {
    $("rs").textContent = "Could not read that file. " + x.message;
  }
};
const make = (o) => ({
  name: $("name").value.trim(),
  n: Math.min(20, Math.max(4, +$("count").value || 4)),
  dur: +$("dur").value,
  lo: +$("lo").value || 1,
  hi: +$("hi").value || 25,
  R: [],
  ...o,
});
$("start").onclick = () => {
  S = make();
  sel = 1;
  last = null;
  save();
  show();
};
$("demo").onclick = () => {
  S = make({ name: "Simulated flyover", n: 6, sim: true, dur: 300 });
  last = null;
  const f = [3.52, 3.5, 3.51, 3.24, 3.49, 3.53];
  [1, 2, 3, 1, 4, 5, 6, 1].forEach((s, i) => {
    const smp = Setu.simulate({ f: f[s - 1] * (1 - (0.03 * i) / 7), T: 180, seed: 40 + i });
    last = { span: s, time: i * 300, a: Setu.analyse(smp, opts()), raw: smp.length };
    S.R.push(last);
  });
  sel = 4;
  save();
  show();
  $("res").scrollIntoView({ behavior: "smooth" });
};
$("new").onclick = () => {
  if (buf || (S && S.R.length && !S.sim && !confirm("Start again? Export first if you want to keep this survey."))) return;
  S = null;
  last = null;
  try {
    localStorage.removeItem(KEY);
  } catch (e) {}
  show();
};
$("undo").onclick = () => {
  S.R = S.R.filter((r) => r !== last);
  last = S.R.at(-1) || null;
  save();
  show();
};
$("print").onclick = () => print();
$("exp").onclick = () => {
  const u = URL.createObjectURL(
      new Blob(
        [JSON.stringify({ app: "SetuScan", simulated: !!S.sim, exported: new Date().toISOString(), survey: S, result: cmp() }, null, 1)],
        { type: "application/json" },
      ),
    ),
    a = document.createElement("a");
  a.href = u;
  a.download = "setuscan-survey.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(u), 2000);
};
try {
  S = JSON.parse(localStorage.getItem(KEY));
} catch (e) {}
if (S && S.R) {
  last = S.R.at(-1) || null;
  sel = next() || 1;
} else S = null;
show();
addEventListener("resize", () => {
  if (!buf) show();
});
if ("serviceWorker" in navigator && isSecureContext) navigator.serviceWorker.register("sw.js").catch(() => {});
