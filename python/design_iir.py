#!/usr/bin/env python3
from dataclasses import dataclass

import numpy as np
from scipy import signal

import spec
from design_fir import measure

ORDER_FUNCS = {
    "butter": signal.buttord,
    "cheby1": signal.cheb1ord,
    "cheby2": signal.cheb2ord,
    "ellip": signal.ellipord,
}


@dataclass
class IirDesign:
    prototype: str
    order: int
    sos: np.ndarray
    metrics: dict


RP = spec.IIR_DESIGN_RP_DB
AS = spec.IIR_DESIGN_AS_DB


def min_order(prototype: str) -> tuple[int, float]:
    return ORDER_FUNCS[prototype](spec.FPASS, spec.FSTOP, RP, AS, fs=spec.FS)


def build(prototype: str) -> IirDesign:
    order, wn = min_order(prototype)
    kw = dict(output="sos", fs=spec.FS)
    if prototype == "butter":
        sos = signal.butter(order, wn, **kw)
    elif prototype == "cheby1":
        sos = signal.cheby1(order, RP, wn, **kw)
    elif prototype == "cheby2":
        sos = signal.cheby2(order, AS, wn, **kw)
    else:
        sos = signal.ellip(order, RP, AS, wn, **kw)
    return IirDesign(prototype, order, sos, measure(None, sos=sos))


def poles(sos: np.ndarray) -> np.ndarray:
    return np.concatenate([np.roots(row[3:]) for row in sos])


def design() -> IirDesign:
    return build(spec.IIR_PROTOTYPE)


def group_delay_samples(b, a, w_hz):
    _, gd = signal.group_delay((b, a), w=w_hz, fs=spec.FS)
    return gd


def plot(designs: list[IirDesign], fir_h: np.ndarray | None) -> None:
    import plotstyle
    import matplotlib.pyplot as plt
    from design_fir import _draw_mask

    chosen = next(d for d in designs if d.prototype == spec.IIR_PROTOTYPE)
    shown = [chosen] + [d for d in designs if d.prototype == "ellip" and d is not chosen]
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    for i, d in enumerate(shown):
        db = 20 * np.log10(np.maximum(np.abs(d.metrics["h"]), 1e-15))
        ax.plot(d.metrics["w"] / 1e3, db, color=plotstyle.SERIES[i], label=f"{d.prototype}, order {d.order}")
    _draw_mask(ax, plotstyle)
    ax.set_ylim(-110, 5)
    ax.set_xlim(0, spec.FS / 2e3)
    ax.set_xlabel("frequency (kHz)")
    ax.set_ylabel("|H| (dB)")
    ax.set_title("IIR magnitude response (float)", loc="left")
    ax.legend(loc="upper right")
    plotstyle.save(fig, spec.FIG_DIR / "iir_response_float.png")

    if fir_h is None:
        return
    w = np.linspace(10, spec.FPASS * 1.5, 400)
    b, a = signal.sos2tf(chosen.sos)
    fig, ax = plt.subplots(figsize=(7.5, 3.0))
    ax.plot(w / 1e3, group_delay_samples(fir_h, 1, w), color=plotstyle.SERIES[0], label=f"FIR N={len(fir_h)}")
    ax.plot(w / 1e3, group_delay_samples(b, a, w), color=plotstyle.SERIES[1], label=f"IIR {chosen.prototype} {chosen.order}")
    ax.axvline(spec.FPASS / 1e3, color=plotstyle.MASK, lw=1, ls="--")
    ax.set_xlabel("frequency (kHz)")
    ax.set_ylabel("group delay (samples)")
    ax.set_title("Group delay: constant for FIR (linear phase), varying for IIR", loc="left")
    ax.legend(loc="upper left")
    plotstyle.save(fig, spec.FIG_DIR / "fir_vs_iir_group_delay.png")


def main() -> IirDesign:
    from design_fir import design as fir_design

    designs = [build(p) for p in ORDER_FUNCS]
    print(f"{'prototype':<10}{'order':>6}{'biquads':>8}{'ripple':>10}{'atten':>9}{'max|p|':>9}")
    for d in designs:
        print(f"{d.prototype:<10}{d.order:>6}{len(d.sos):>8}{d.metrics['ripple_db']:>8.3f}dB"
              f"{d.metrics['atten_db']:>7.1f}dB{np.max(np.abs(poles(d.sos))):>9.4f}")
    chosen = next(d for d in designs if d.prototype == spec.IIR_PROTOTYPE)
    print(f"\nselected: {chosen.prototype}, order {chosen.order}, {len(chosen.sos)} biquads, "
          f"{5 * len(chosen.sos)} multiplies/sample")
    plot(designs, fir_design().h)
    return chosen


if __name__ == "__main__":
    main()
