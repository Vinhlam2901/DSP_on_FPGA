#!/usr/bin/env python3
from dataclasses import dataclass, field

import numpy as np
from scipy import signal

import design_fir
import design_iir
import spec
from fixedpoint import max_int, min_int

N_GRID = 2 * spec.FREQ_RESOLUTION


@dataclass
class FirQuant:
    h_float: np.ndarray
    h_int: np.ndarray
    width: int
    frac: int
    acc_width: int
    metrics: dict
    float_metrics: dict

    @property
    def numtaps(self) -> int:
        return len(self.h_int)

    @property
    def h_real(self) -> np.ndarray:
        return self.h_int / 2.0**self.frac


def fir_acc_width(h_int: np.ndarray, w_in: int = spec.W_IN) -> int:
    worst = int(np.sum(np.abs(h_int))) * (1 << (w_in - 1))
    return worst.bit_length() + 1


def quantize_fir(h: np.ndarray, width: int = spec.W_COEF_FIR, frac: int = spec.F_COEF_FIR) -> FirQuant:
    h_int = np.round(h * 2.0**frac).astype(np.int64)
    if h_int.max() > max_int(width) or h_int.min() < min_int(width):
        raise OverflowError(f"FIR coefficient exceeds Q{width - frac}.{frac}")
    return FirQuant(h, h_int, width, frac, fir_acc_width(h_int),
                    design_fir.measure(h_int / 2.0**frac), design_fir.measure(h))


def fir_bit_sweep(h: np.ndarray, widths=range(10, 21)) -> list[tuple[int, float, float]]:
    rows = []
    for w in widths:
        q = quantize_fir(h, w, w - 1)
        rows.append((w, q.metrics["atten_db"], q.metrics["ripple_db"]))
    return rows


@dataclass
class IirQuant:
    sos_float: np.ndarray
    sos_scaled: np.ndarray
    b_int: np.ndarray
    a_int: np.ndarray
    width: int
    frac: int
    scale: np.ndarray
    section_peak: np.ndarray
    poles: np.ndarray
    metrics: dict
    float_metrics: dict
    notes: list = field(default_factory=list)

    @property
    def sections(self) -> int:
        return len(self.b_int)

    @property
    def sos_real(self) -> np.ndarray:
        ones = np.ones((self.sections, 1))
        return np.hstack([self.b_int, ones * 2**self.frac, self.a_int]) / 2.0**self.frac


def _peak(sos) -> float:
    _, h = signal.sosfreqz(sos, worN=N_GRID, fs=spec.FS)
    return float(np.max(np.abs(h)))


def linf_scale(sos: np.ndarray, margin: float = spec.IIR_SCALE_MARGIN) -> tuple[np.ndarray, np.ndarray]:
    scaled = sos.copy()
    scales = np.ones(len(sos))
    for k in range(len(sos)):
        peak = _peak(scaled[: k + 1])
        scales[k] = margin / peak
        scaled[k, :3] *= scales[k]
    return scaled, scales


def quantize_iir(sos: np.ndarray, width: int = spec.W_COEF_IIR, frac: int = spec.F_COEF_IIR,
                 margin: float = spec.IIR_SCALE_MARGIN) -> IirQuant:
    scaled, scales = linf_scale(sos, margin)
    b_int = np.round(scaled[:, :3] * 2.0**frac).astype(np.int64)
    a_int = np.round(scaled[:, 4:] * 2.0**frac).astype(np.int64)
    for name, arr in (("b", b_int), ("a", a_int)):
        if arr.max() > max_int(width) or arr.min() < min_int(width):
            raise OverflowError(f"IIR {name} coefficient exceeds Q{width - frac}.{frac}")
    q = IirQuant(sos, scaled, b_int, a_int, width, frac, scales, np.zeros(len(sos)),
                 np.array([]), {}, design_fir.measure(None, sos=sos))
    real = q.sos_real
    q.poles = design_iir.poles(real)
    q.section_peak = np.array([_peak(real[: k + 1]) for k in range(len(real))])
    q.metrics = design_fir.measure(None, sos=real)
    if np.max(np.abs(q.poles)) >= 1:
        q.notes.append("UNSTABLE: a quantised pole is on/outside the unit circle")
    if np.any(q.section_peak > 1.0 + 1e-3):
        q.notes.append("section output peak gain > 1 after quantisation (saturation possible)")
    return q


def l1_norms(sos_real: np.ndarray, n: int = 8000) -> np.ndarray:
    imp = np.zeros(n)
    imp[0] = 1.0
    return np.array([np.sum(np.abs(signal.sosfilt(sos_real[: k + 1], imp))) for k in range(len(sos_real))])


def iir_acc_width(b_int: np.ndarray, a_int: np.ndarray, w_state: int = spec.W_STATE_IIR) -> int:
    worst = max(int(np.sum(np.abs(b)) + np.sum(np.abs(a))) for b, a in zip(b_int, a_int))
    return (worst << (w_state - 1)).bit_length() + 1


def iir_bit_sweep(sos: np.ndarray, widths=range(10, 21)) -> list[tuple[int, float, float, float]]:
    rows = []
    for w in widths:
        try:
            q = quantize_iir(sos, w, w - 2)
            rows.append((w, q.metrics["atten_db"], q.metrics["ripple_db"], float(np.max(np.abs(q.poles)))))
        except OverflowError:
            rows.append((w, np.nan, np.nan, np.nan))
    return rows


def fir() -> FirQuant:
    return quantize_fir(design_fir.design().h)


def iir() -> IirQuant:
    return quantize_iir(design_iir.design().sos)


def plot(fq: FirQuant, iq: IirQuant, fir_sweep, iir_sweep) -> None:
    import plotstyle
    import matplotlib.pyplot as plt
    from design_fir import _draw_mask

    for name, fm, qm in (("fir", fq.float_metrics, fq.metrics), ("iir", iq.float_metrics, iq.metrics)):
        fig, ax = plt.subplots(figsize=(7.5, 3.2))
        for i, (m, lab) in enumerate(((fm, "float"), (qm, "quantised"))):
            ax.plot(m["w"] / 1e3, 20 * np.log10(np.maximum(np.abs(m["h"]), 1e-15)),
                    color=plotstyle.SERIES[i], label=lab, lw=1.6 if i else 2.4)
        _draw_mask(ax, plotstyle)
        ax.set_ylim(-120, 5)
        ax.set_xlim(0, spec.FS / 2e3)
        ax.set_xlabel("frequency (kHz)")
        ax.set_ylabel("|H| (dB)")
        width = fq.width if name == "fir" else iq.width
        ax.set_title(f"{name.upper()}: float vs {width}-bit coefficients", loc="left")
        ax.legend(loc="upper right")
        plotstyle.save(fig, spec.FIG_DIR / f"{name}_response_quant.png")

    fig, ax = plt.subplots(figsize=(7.5, 3.0))
    ax.plot([r[0] for r in fir_sweep], [r[1] for r in fir_sweep], marker="o", ms=4,
            color=plotstyle.SERIES[0], label="FIR Q1.(W-1)")
    ax.plot([r[0] for r in iir_sweep], [r[1] for r in iir_sweep], marker="s", ms=4,
            color=plotstyle.SERIES[1], label="IIR Q2.(W-2)")
    ax.axhline(spec.AS_DB, color=plotstyle.MASK, ls="--", lw=1, label=f"As = {spec.AS_DB:g} dB")
    ax.set_xlabel("coefficient width W (bits)")
    ax.set_ylabel("stopband attenuation (dB)")
    ax.set_title("Attenuation achieved vs coefficient width", loc="left")
    ax.legend(loc="lower right")
    plotstyle.save(fig, spec.FIG_DIR / "coef_width_sweep.png")

    fig, ax = plt.subplots(figsize=(4.2, 4.2))
    t = np.linspace(0, 2 * np.pi, 400)
    ax.plot(np.cos(t), np.sin(t), color=plotstyle.MASK, lw=1)
    p_float = design_iir.poles(iq.sos_float)
    ax.plot(p_float.real, p_float.imag, "x", color=plotstyle.SERIES[0], ms=9, mew=2, label="poles float")
    ax.plot(iq.poles.real, iq.poles.imag, "+", color=plotstyle.SERIES[1], ms=9, mew=1.6, label="poles quantised")
    ax.set_aspect("equal")
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-1.1, 1.1)
    ax.set_title(f"IIR poles, max |p| = {np.max(np.abs(iq.poles)):.5f}", loc="left")
    ax.legend(loc="lower left")
    plotstyle.save(fig, spec.FIG_DIR / "iir_poles.png")


def main():
    fq, iq = fir(), iir()
    fir_sweep = fir_bit_sweep(fq.h_float)
    iir_sweep = iir_bit_sweep(iq.sos_float)

    print(f"FIR: N={fq.numtaps}, Q{fq.width - fq.frac}.{fq.frac}, accumulator {fq.acc_width} bit")
    print(f"     attenuation float {fq.float_metrics['atten_db']:.2f} dB -> quantised {fq.metrics['atten_db']:.2f} dB")
    print(f"     ripple      float {fq.float_metrics['ripple_db']:.3f} dB -> quantised {fq.metrics['ripple_db']:.3f} dB")
    print(f"     symmetric: {np.array_equal(fq.h_int, fq.h_int[::-1])}, sum|h| = {np.sum(np.abs(fq.h_real)):.4f}, "
          f"DC gain = {fq.metrics['dc_gain']:.6f}")
    print("     width sweep (W, atten dB, ripple dB):",
          ", ".join(f"{w}:{a:.1f}/{r:.3f}" for w, a, r in fir_sweep))

    print(f"\nIIR: {iq.sections} biquads, Q{iq.width - iq.frac}.{iq.frac}, "
          f"state {spec.W_STATE_IIR} bit, accumulator {iir_acc_width(iq.b_int, iq.a_int)} bit")
    print(f"     attenuation float {iq.float_metrics['atten_db']:.2f} dB -> quantised {iq.metrics['atten_db']:.2f} dB")
    print(f"     ripple      float {iq.float_metrics['ripple_db']:.3f} dB -> quantised {iq.metrics['ripple_db']:.3f} dB")
    print(f"     max |pole| = {np.max(np.abs(iq.poles)):.6f}; section peak gains = "
          + ", ".join(f"{p:.4f}" for p in iq.section_peak))
    print("     L1 norm to each section output (worst-case gain incl. transients) = "
          + ", ".join(f"{v:.3f}" for v in l1_norms(iq.sos_real))
          + f"; FIR sum|h| = {np.sum(np.abs(fq.h_real)):.3f}")
    print("     width sweep (W, atten dB, max|p|):",
          ", ".join(f"{w}:{a:.1f}/{p:.4f}" for w, a, _, p in iir_sweep))
    for note in iq.notes:
        print("  !", note)
    plot(fq, iq, fir_sweep, iir_sweep)
    return fq, iq


if __name__ == "__main__":
    main()
