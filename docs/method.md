# Method

## 1. Recording to vertical acceleration
The mean of the three axes is gravity, so it gives the vertical whatever way the phone lies. The projected signal is resampled
evenly. A recording is rejected if it is short, has gaps, tilts by more than 2°, or is dominated by one jolt.

## 2. Pitch and uncertainty (`identify.py`, `web/core.js`)
1. Welch spectrum: Hann window, 50% overlap, segments of one fifth of the recording (5 to 30 s), zero-padded four times.
2. Local maxima at least 6 dB above the median of the surrounding band, refined by a parabola through log power.
3. The recording is cut into 6 blocks. A peak must appear in at least 60% of them.
4. Uncertainty is 1.3 times the standard error of the block estimates, but never less than the limit for a mode with damping $\zeta = 1\%$:

$$u_{min} = f\sqrt{\frac{\zeta}{4\pi f T}}$$

`ssi.py` is an independent check. It builds a Hankel matrix of output covariances, takes its singular value decomposition, and keeps
poles that agree to 1% over model orders 4 to 30. It also returns damping.

## 3. Comparing spans (`compare.py`)
1. **Same mode.** Use the pitch that the most spans share within 15%.
2. **Drift.** The span visited most often is the reference. If its change exceeds the noise, interpolate it in time and divide it out.
3. **Healthy scatter.** Take the larger of 1% and the scatter seen in this survey, estimated from the median absolute deviation.
4. **Test.** For span $i$ with pitch $f_i$ and median $\tilde f$:

$$D_i = \frac{f_i}{\tilde f} - 1, \qquad \text{flag if } |D_i| > 3\sqrt{u_i^2 + s^2 + u_{med}^2}$$

A result is **unclear** if the limit exceeds 6%, and the survey is **not valid** if more than a third of the spans differ or fewer
than 60% share a pitch.

## 4. The virtual flyover
**Span (`fem.py`).** Forty Euler-Bernoulli beam elements with consistent mass on elastic bearings. Damage lowers $EI$ over any part of
the span. On rigid supports the first pitch must equal

$$f_1 = \frac{\pi}{2L^2}\sqrt{\frac{EI}{m}}$$

**Traffic (`traffic.py`).** Vehicles arrive at random. Each is a quarter-car (body, suspension, wheel, tyre) on an ISO 8608 rough road
and is coupled both ways to the first three bridge modes. The wheel can leave the road but cannot pull it.

**Phone (`virtual.py`).** 60 readings a second with noise, uneven timing, lost readings, limited resolution and a small tilt.

## Simplifications that make the simulation easier than reality
- Spans are straight, simply supported and vibrate only vertically. Real decks also twist and can be continuous.
- No neighbouring span shakes the one being measured.
- Damage changes stiffness only. Cracks that open and close, corrosion and foundation movement are not modelled.
- Temperature changes every span by the same factor.
- Vehicle values are representative assumptions, not measured Indian traffic.
