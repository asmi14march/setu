/* SetuScan analysis. No dependencies; runs in the browser and in Node. */
(function (root) {
  "use strict";
  const median = (a) => {
    const s = [...a].sort((x, y) => x - y),
      n = s.length;
    return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : NaN;
  };
  const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;
  const sd = (a) => {
    const m = mean(a);
    return Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / Math.max(1, a.length - 1));
  };

  function fft(re, im) {
    // in place, length must be a power of two
    const n = re.length;
    for (let i = 1, j = 0; i < n; i++) {
      let b = n >> 1;
      for (; j & b; b >>= 1) j ^= b;
      j ^= b;
      if (i < j) {
        [re[i], re[j]] = [re[j], re[i]];
        [im[i], im[j]] = [im[j], im[i]];
      }
    }
    for (let L = 2; L <= n; L <<= 1) {
      const a = (-2 * Math.PI) / L,
        cr = Math.cos(a),
        ci = Math.sin(a),
        h = L / 2;
      for (let i = 0; i < n; i += L) {
        let wr = 1,
          wi = 0;
        for (let k = i; k < i + h; k++) {
          const xr = re[k + h] * wr - im[k + h] * wi,
            xi = re[k + h] * wi + im[k + h] * wr;
          re[k + h] = re[k] - xr;
          im[k + h] = im[k] - xi;
          re[k] += xr;
          im[k] += xi;
          const t = wr * cr - wi * ci;
          wi = wr * ci + wi * cr;
          wr = t;
        }
      }
    }
  }

  function welch(x, fs, segSec) {
    // Hann window, 50% overlap, zero padded
    const L = Math.min(x.length, Math.max(32, Math.round(segSec * fs)));
    let N = 1;
    while (N < L * 4) N <<= 1;
    const P = new Float64Array(N / 2 + 1);
    let count = 0;
    for (let s = 0; s + L <= x.length; s += Math.max(1, L >> 1)) {
      const re = new Float64Array(N),
        im = new Float64Array(N);
      let m = 0;
      for (let i = 0; i < L; i++) m += x[s + i];
      m /= L;
      for (let i = 0; i < L; i++) re[i] = (x[s + i] - m) * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (L - 1)));
      fft(re, im);
      for (let k = 0; k <= N / 2; k++) P[k] += re[k] * re[k] + im[k] * im[k];
      count++;
    }
    for (let k = 0; k < P.length; k++) P[k] /= count || 1;
    return { P, df: fs / N, res: fs / L };
  }

  function findPeaks(w, fmin, fmax, keep = 6) {
    const { P, df, res } = w,
      a = Math.max(2, Math.ceil(fmin / df)),
      b = Math.min(P.length - 3, Math.floor(fmax / df)),
      hw = Math.max(1, Math.round(res / df)),
      out = [];
    for (let k = a; k <= b; k++) {
      let top = true;
      for (let j = Math.max(1, k - hw); j <= Math.min(P.length - 1, k + hw); j++)
        if (P[j] > P[k]) {
          top = false;
          break;
        }
      if (!top || !(P[k] > 0)) continue;
      const bg = [];
      for (let j = Math.max(1, Math.floor(k / 1.7)); j <= Math.min(P.length - 1, Math.ceil(k * 1.7)); j += Math.max(1, hw >> 1))
        if (Math.abs(j - k) > 2 * hw) bg.push(P[j]);
      if (bg.length < 4) continue;
      const l = Math.log(P[k - 1]),
        c = Math.log(P[k]),
        r = Math.log(P[k + 1]),
        q = l - 2 * c + r,
        d = q ? (0.5 * (l - r)) / q : 0;
      out.push({ f: (k + Math.max(-0.5, Math.min(0.5, d))) * df, snr: 10 * Math.log10(P[k] / median(bg)), power: P[k] });
    }
    // Strength counts, so a sharp but tiny ripple does not outrank the main vibration.
    const pm = Math.max(...out.map((p) => p.power), 1e-300);
    return out
      .map((p) => ({ ...p, score: p.snr + 5 * Math.log10(p.power / pm) }))
      .sort((x, y) => y.score - x.score)
      .slice(0, keep);
  }

  /* samples: [[t_seconds, x, y, z], ...] in m/s^2 */
  function analyse(samples, o = {}) {
    const fmin = o.fmin || 1,
      trim = o.trim ?? 1,
      issues = [],
      bad = (m) => ({ ok: false, issues: [m], peaks: [] });
    let s = samples
      .filter((r) => r.every(Number.isFinite))
      .sort((a, b) => a[0] - b[0])
      .filter((r, i, a) => !i || r[0] > a[i - 1][0]);
    if (s.length < 100) return bad("Too few sensor readings. Check that motion access is allowed.");
    const t0 = s[0][0] + trim,
      t1 = s[s.length - 1][0] - trim;
    s = s.filter((r) => r[0] >= t0 && r[0] <= t1);
    const T = s.length ? s[s.length - 1][0] - s[0][0] : 0;
    if (T < 15) return bad("Recording is too short. Use at least 20 seconds.");
    const dts = s.slice(1).map((r, i) => r[0] - s[i][0]),
      dt = median(dts),
      fs = Math.min(100, s.length / T);
    if (fs < 20) return bad("The phone sampled too slowly (" + fs.toFixed(0) + " readings a second).");
    const lost = dts.reduce((a, d) => a + (d > 5 * dt ? d : 0), 0) / T;
    if (lost > 0.05) issues.push("Readings dropped out. Keep the screen on and the app open.");
    const g = [1, 2, 3].map((i) => mean(s.map((r) => r[i]))),
      gn = Math.hypot(...g),
      hasG = gn > 5;
    const up = hasG ? g.map((v) => v / gn) : [0, 0, 1];
    if (hasG) {
      // tilt between start and end means the phone was moved
      const part = (p) => {
          const v = [1, 2, 3].map((i) => mean(p.map((r) => r[i]))),
            n = Math.hypot(...v);
          return v.map((q) => q / n);
        },
        m = Math.max(10, (s.length / 10) | 0);
      const A = part(s.slice(0, m)),
        B = part(s.slice(-m)),
        ang = (Math.acos(Math.min(1, A[0] * B[0] + A[1] * B[1] + A[2] * B[2])) * 180) / Math.PI;
      if (ang > 2) issues.push("The phone moved during the recording.");
    }
    const n = Math.floor(T * fs),
      x = new Float64Array(n);
    let j = 0;
    for (let i = 0; i < n; i++) {
      const t = s[0][0] + i / fs;
      while (j < s.length - 2 && s[j + 1][0] < t) j++;
      const v = (r) => r[1] * up[0] + r[2] * up[1] + r[3] * up[2],
        a = s[j],
        b = s[j + 1],
        q = Math.max(0, Math.min(1, (t - a[0]) / (b[0] - a[0])));
      x[i] = v(a) * (1 - q) + v(b) * q;
    }
    const m0 = mean(x),
      rms = Math.sqrt(mean(Array.from(x, (v) => (v - m0) ** 2)));
    const fmax = Math.min(o.fmax || 25, 0.42 * fs),
      w = welch(x, fs, Math.max(5, Math.min(30, T / 5)));
    const K = 6,
      L = Math.floor(n / K),
      blocks = Array.from({ length: K }, (_, k) => welch(x.subarray(k * L, (k + 1) * L), fs, Math.min(20, L / fs / 2)));
    // One jolt (a dropped bag, a footstep by the phone) should not dominate the record.
    const e = Array.from({ length: K * 4 }, (_, k) => {
      const p = x.subarray(Math.floor((k * n) / K / 4), Math.floor(((k + 1) * n) / K / 4)),
        mm = mean(p);
      return p.reduce((a, v) => a + (v - mm) ** 2, 0);
    });
    if (Math.max(...e) / e.reduce((a, b) => a + b, 0) > 0.6 && !o.tapped) issues.push("One jolt dominates the recording.");
    const peaks = findPeaks(w, fmin, fmax)
      .filter((p) => p.snr >= 6)
      .map((p) => {
        const fb = blocks
          .map((b) => {
            const lo = Math.floor((p.f * 0.9) / b.df),
              hi = Math.ceil((p.f * 1.1) / b.df);
            let k = lo;
            for (let i = lo; i <= hi; i++) if (b.P[i] > b.P[k]) k = i;
            return k > lo && k < hi ? k * b.df : NaN;
          })
          .filter(Number.isFinite);
        const floor = p.f * Math.sqrt(0.01 / (4 * Math.PI * p.f * T));
        return { ...p, seen: fb.length / K, u: fb.length >= 3 ? Math.max(floor, (1.3 * sd(fb)) / Math.sqrt(fb.length)) : p.f * 0.1 };
      })
      .filter((p) => p.seen >= 0.6);
    if (!peaks.length) issues.push("No steady pitch stood out. Record for longer or while traffic is passing.");
    const step = Math.max(1, Math.floor(fmax / w.df / 300)),
      spec = [];
    for (let k = Math.ceil((fmin * 0.6) / w.df); k * w.df <= fmax; k += step) {
      let v = 0;
      for (let i = k; i < k + step; i++) v = Math.max(v, w.P[i] || 0);
      spec.push([+(k * w.df).toFixed(3), +(10 * Math.log10(v + 1e-20)).toFixed(2)]);
    }
    return { ok: !issues.length, issues, peaks, f: peaks[0]?.f, u: peaks[0]?.u, T, fs, rms, spec };
  }

  /* readings: [{span, time_seconds, a: analyse() result}]; natural = expected healthy span-to-span scatter */
  function compare(readings, o = {}) {
    const natural = o.natural ?? 0.01,
      good = readings.filter((r) => r.a.ok && r.a.peaks.length),
      spans = [...new Set(good.map((r) => r.span))];
    if (spans.length < 4)
      return { ready: false, need: 4 - spans.length, message: "Measure at least 4 similar spans with good recordings." };
    // Pick the vibration mode shared by most spans, so mode 1 is never compared with mode 2.
    let best = null;
    for (const r of good)
      for (const p of r.a.peaks) {
        const hit = new Map();
        for (const q of good)
          for (const z of q.a.peaks) if (Math.abs(z.f / p.f - 1) < 0.15) hit.set(q.span, Math.max(hit.get(q.span) ?? -99, z.score));
        const score = hit.size * 100 + mean([...hit.values()]);
        if (!best || score > best.score) best = { f: p.f, score, n: hit.size };
      }
    const pts = good.map((r) => {
      const near = r.a.peaks.filter((p) => Math.abs(p.f / best.f - 1) < 0.15).sort((a, b) => b.score - a.score)[0],
        p = near || r.a.peaks[0];
      return { span: r.span, t: r.time, f: p.f, u: p.u, matched: !!near };
    });
    // Drift: the span measured most often is the reference, revisited through the survey.
    const by = {};
    pts.filter((p) => p.matched).forEach((p) => (by[p.span] ||= []).push(p));
    const ref = Object.values(by)
      .sort((a, b) => b.length - a.length)[0]
      .sort((a, b) => a.t - b.t);
    let drift = null;
    if (ref.length >= 2 && o.drift !== false) {
      const f0 = ref[0].f,
        size = (Math.max(...ref.map((p) => p.f)) - Math.min(...ref.map((p) => p.f))) / f0,
        noise = Math.sqrt(2) * median(ref.map((p) => p.u / p.f));
      drift = { span: ref[0].span, size, applied: size > 2 * noise };
      if (drift.applied) {
        const at = (t) => {
          if (t <= ref[0].t) return 1;
          for (let i = 1; i < ref.length; i++)
            if (t <= ref[i].t) {
              const q = (t - ref[i - 1].t) / (ref[i].t - ref[i - 1].t);
              return (ref[i - 1].f * (1 - q) + ref[i].f * q) / f0;
            }
          return ref[ref.length - 1].f / f0;
        };
        const add = median(ref.map((p) => p.u / p.f));
        pts.forEach((p) => {
          p.f /= at(p.t);
          p.u = Math.hypot(p.u, add * p.f);
        });
      }
    }
    const rows = spans.map((s) => {
      const q = pts.filter((p) => p.span === s),
        use = q.some((p) => p.matched) ? q.filter((p) => p.matched) : q,
        W = use.map((p) => 1 / p.u ** 2),
        sum = W.reduce((a, b) => a + b, 0),
        f = use.reduce((a, p, i) => a + p.f * W[i], 0) / sum;
      return {
        span: s,
        f,
        u: Math.max(1 / Math.sqrt(sum), use.length > 1 ? sd(use.map((p) => p.f)) / Math.sqrt(use.length) : 0),
        n: use.length,
        matched: q.some((p) => p.matched),
      };
    });
    const med = median(rows.map((r) => r.f));
    // Healthy "identical" spans still vary. Use the scatter seen in this survey if it exceeds the assumed value.
    const seen = 1.4826 * median(rows.map((r) => Math.abs(r.f / med - 1))) * Math.sqrt(rows.length / (rows.length - 1.5)),
      meas = median(rows.map((r) => r.u / r.f));
    const scatter = Math.max(natural, Math.sqrt(Math.max(0, seen ** 2 - meas ** 2))),
      um = 1.25 * Math.sqrt(mean(rows.map((r) => (r.u / r.f) ** 2 + scatter ** 2)) / rows.length);
    rows.forEach((r) => {
      r.D = r.f / med - 1;
      r.limit = 3 * Math.hypot(r.u / r.f, scatter, um);
      r.status = Math.abs(r.D) > r.limit ? "different" : r.limit > 0.06 ? "unclear" : "similar";
    });
    const odd = rows.filter((r) => r.status === "different").length,
      warnings = [];
    if (odd > rows.length / 3) warnings.push("Many spans differ. They may not be the same design, so this comparison may not be valid.");
    if (best.n < Math.ceil(rows.length * 0.6)) warnings.push("The spans do not share a clear common pitch. Do not rely on this ranking.");
    if (!drift) warnings.push("No repeat of a reference span, so slow temperature drift was not checked.");
    return {
      ready: true,
      rows: rows.sort((a, b) => Math.abs(b.D) / b.limit - Math.abs(a.D) / a.limit),
      median: med,
      scatter,
      mode: best.f,
      drift,
      warnings,
      valid: odd <= rows.length / 3 && best.n >= Math.ceil(rows.length * 0.6),
    };
  }

  function parseCSV(text) {
    // phyphox and similar: time, x, y, z
    const lines = text
        .replace(/^\uFEFF/, "")
        .trim()
        .split(/\r?\n/),
      semi = (lines[0].match(/;/g) || []).length,
      tab = (lines[0].match(/\t/g) || []).length,
      sep = semi ? ";" : tab ? "\t" : ",";
    const num = (v) =>
        Number(
          String(v)
            .replace(/"/g, "")
            .trim()
            .replace(sep === "," ? "" : ",", sep === "," ? "" : "."),
        ),
      head = lines[0].split(sep).map((h) => h.toLowerCase());
    const rows = lines
      .map((l) => l.split(sep).map(num))
      .filter((r) => r.length >= 4 && r.slice(0, 4).every(Number.isFinite))
      .map((r) => r.slice(0, 4));
    if (rows.length < 100) throw Error("Need columns: time, x, y, z.");
    const k = /\(ms\)|milli/.test(head[0]) || median(rows.slice(1).map((r, i) => r[0] - rows[i][0])) > 1 ? 1e-3 : 1;
    return rows.map((r) => [r[0] * k, r[1], r[2], r[3]]);
  }

  /* Simulated phone record of a lightly damped span under random traffic. For demo and tests only. */
  function simulate({ f = 3.5, T = 300, fs = 60, zeta = 0.012, amp = 0.025, noise = 0.012, seed = 1 } = {}) {
    let z = (seed * 2654435761) >>> 0;
    const u = () => {
        z = (z + 0x6d2b79f5) | 0;
        let t = Math.imul(z ^ (z >>> 15), 1 | z);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      },
      N = () => Math.sqrt(-2 * Math.log(u() + 1e-12)) * Math.cos(2 * Math.PI * u());
    const n = Math.round(T * fs),
      dt = 1 / fs,
      mode = (f, zt) => {
        const w = 2 * Math.PI * f,
          a = Math.exp(-zt * w * dt);
        return { a: 2 * a * Math.cos(w * Math.sqrt(1 - zt * zt) * dt), b: -a * a, p: 0, q: 0, x: [] };
      },
      M = [mode(f, zeta), mode(f * 1.9, zeta * 1.3), mode(2.1 + 0.3 * u(), 0.15)];
    let traffic = 0.5;
    for (let i = 0; i < n; i++) {
      if (u() < dt / 8) traffic = 0.3 + 1.7 * u();
      traffic += ((0.5 - traffic) * dt) / 4;
      for (const m of M) {
        const v = m.a * m.p + m.b * m.q + N() * traffic;
        m.q = m.p;
        m.p = v;
        m.x.push(v);
      }
    }
    const s = M.map((m) => sd(m.x)),
      out = [];
    for (let i = 0; i < n; i++) {
      if (u() < 0.005) continue;
      const v = amp * (M[0].x[i] / s[0] + (0.5 * M[1].x[i]) / s[1] + (0.5 * M[2].x[i]) / s[2]);
      out.push([i * dt + (u() - 0.5) * dt * 0.4, 0.15 + noise * N(), -0.1 + noise * N(), 9.8 + v + noise * N()]);
    }
    return out;
  }
  const api = { analyse, compare, parseCSV, simulate, welch, median };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Setu = api;
})(typeof self !== "undefined" ? self : this);
