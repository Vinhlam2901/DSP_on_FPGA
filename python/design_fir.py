#!/usr/bin/env python3
from dataclasses import dataclass

import numpy as np
from scipy import signal

import spec

N_GRID = 2 * spec.FREQ_RESOLUTION


def ripple_deltas(rp_db: float, as_db: float) -> tuple[float, float]:
    g = 10 ** (rp_db / 20)
    return (g - 1) / (g + 1), 10 ** (-as_db / 20)


def measure(b, a=1.0, sos=None) -> dict:
    if sos is not None:
        w, h = signal.sosfreqz(sos, worN=N_GRID, fs=spec.FS)
    else:
        w, h = signal.freqz(b, a, worN=N_GRID, fs=spec.FS)
    mag = np.maximum(np.abs(h), 1e-15)
    db = 20 * np.log10(mag)
    pb, sb = w <= spec.FPASS, w >= spec.FSTOP
    return {
        "w": w, "h": h,
        "ripple_db": float(db[pb].max() - db[pb].min()),
        "pass_max_db": float(db[pb].max()),
        "pass_min_db": float(db[pb].min()),
        "atten_db": float(-db[sb].max()),
        "dc_gain": float(mag[0]),
    }


def meets_spec(m: dict, rp_db=spec.RP_DB, as_db=spec.AS_DB) -> bool:
    return m["ripple_db"] <= rp_db and m["atten_db"] >= as_db


def _odd(n: int) -> int:
    return n if n % 2 else n + 1


def kaiser_design(numtaps: int, beta: float) -> np.ndarray:
    cutoff = (spec.FPASS + spec.FSTOP) / 2
    return signal.firwin(numtaps, cutoff, window=("kaiser", beta), fs=spec.FS)


def remez_design(numtaps: int) -> np.ndarray:
    dp, ds = ripple_deltas(spec.RP_DB, spec.AS_DB)
    return signal.remez(numtaps, [0, spec.FPASS, spec.FSTOP, spec.FS / 2], [1, 0],
                        weight=[1, dp / ds], fs=spec.FS, maxiter=200)


@dataclass
class FirDesign:
    method: str
    numtaps: int
    h: np.ndarray
    estimate: int
    metrics: dict
    min_numtaps: int = 0


def search(method: str, max_taps: int = 401) -> FirDesign:
    width = (spec.FSTOP - spec.FPASS) / (spec.FS / 2)
    est, beta = signal.kaiserord(spec.AS_DB, width)
    if method == "remez":
        dp, ds = ripple_deltas(spec.RP_DB, spec.AS_DB)
        df = (spec.FSTOP - spec.FPASS) / spec.FS
        est = int(np.ceil((-20 * np.log10(np.sqrt(dp * ds)) - 13) / (14.6 * df) + 1))
        start = max(3, _odd(est) - 6)
        design = remez_design
    elif method == "kaiser":
        start = _odd(est)
        design = lambda n: kaiser_design(n, beta)
    else:
        raise ValueError(method)

    for n in range(_odd(start), max_taps + 1, 2):
        try:
            h = design(n)
        except ValueError:
            continue
        m = measure(h)
        if meets_spec(m):
            h = h / 10 ** (m["pass_max_db"] / 20)
            return FirDesign(method, n, h, est, measure(h), n)
    raise RuntimeError(f"{method}: spec not met with <= {max_taps} taps")


def fixed(method: str, numtaps: int) -> FirDesign:
    best = search(method)
    if numtaps < best.numtaps:
        raise ValueError(f"FIR_NUMTAPS={numtaps} < minimum {best.numtaps} for {method}")
    if method == "remez":
        h = remez_design(numtaps)
    else:
        width = (spec.FSTOP - spec.FPASS) / (spec.FS / 2)
        h = kaiser_design(numtaps, signal.kaiserord(spec.AS_DB, width)[1])
    m = measure(h)
    h = h / 10 ** (m["pass_max_db"] / 20)
    d = FirDesign(method, numtaps, h, best.estimate, measure(h), best.numtaps)
    if not meets_spec(d.metrics):
        raise RuntimeError(f"{method} with {numtaps} taps does not meet the spec")
    return d


def design() -> FirDesign:
    if spec.FIR_NUMTAPS:
        return fixed(spec.FIR_METHOD, spec.FIR_NUMTAPS)
    return search(spec.FIR_METHOD)


def plot(designs: list[FirDesign]) -> None:
    import plotstyle
    import matplotlib.pyplot as plt

    fig, (ax, axz) = plt.subplots(1, 2, figsize=(10, 3.4), gridspec_kw={"width_ratios": [2, 1]})
    for i, d in enumerate(designs):
        db = 20 * np.log10(np.maximum(np.abs(d.metrics["h"]), 1e-15))
        label = f"{d.method}, N={d.numtaps}"
        ax.plot(d.metrics["w"] / 1e3, db, color=plotstyle.SERIES[i], label=label)
        axz.plot(d.metrics["w"] / 1e3, db, color=plotstyle.SERIES[i], label=label)
    _draw_mask(ax, plotstyle)
    _draw_mask(axz, plotstyle)
    ax.set_ylim(-110, 5)
    ax.set_xlim(0, spec.FS / 2e3)
    ax.set_title("FIR magnitude response (float)", loc="left")
    axz.set_xlim(0, spec.FPASS * 1.25 / 1e3)
    axz.set_ylim(-spec.RP_DB * 2, spec.RP_DB)
    axz.set_title("passband detail", loc="left")
    for a in (ax, axz):
        a.set_xlabel("frequency (kHz)")
    ax.set_ylabel("|H| (dB)")
    ax.legend(loc="upper right")
    plotstyle.save(fig, spec.FIG_DIR / "fir_response_float.png")


def _draw_mask(ax, plotstyle) -> None:
    kw = dict(color=plotstyle.MASK, lw=1, ls="--")
    ax.plot([0, spec.FPASS / 1e3], [-spec.RP_DB] * 2, **kw)
    ax.plot([spec.FSTOP / 1e3, spec.FS / 2e3], [-spec.AS_DB] * 2, **kw, label="spec mask")


def main() -> FirDesign:
    designs = [search("remez"), search("kaiser")]
    print(f"{'method':<8}{'estimate':>9}{'numtaps':>9}{'ripple':>10}{'atten':>9}")
    for d in designs:
        print(f"{d.method:<8}{d.estimate:>9}{d.numtaps:>9}{d.metrics['ripple_db']:>8.3f}dB"
              f"{d.metrics['atten_db']:>7.1f}dB")
    chosen = design()
    print(f"\nselected: {chosen.method}, N = {chosen.numtaps} taps (minimum {chosen.min_numtaps}), "
          f"ripple {chosen.metrics['ripple_db']:.3f} dB, atten {chosen.metrics['atten_db']:.1f} dB, "
          f"group delay = {(chosen.numtaps - 1) / 2:g} samples "
          f"({(chosen.numtaps - 1) / 2 / spec.FS * 1e6:.1f} us)")
    plot(designs + ([chosen] if chosen.numtaps != chosen.min_numtaps else []))
    return chosen


if __name__ == "__main__":
    main()
