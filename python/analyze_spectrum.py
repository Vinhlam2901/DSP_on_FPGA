#!/usr/bin/env python3
import numpy as np
from scipy import signal

import plotstyle
import spec
from lab1_model import generate
from testcases import LAB1_CASES

import matplotlib.pyplot as plt


def band_power(f, pxx, lo, hi):
    sel = (f >= lo) & (f <= hi)
    return np.trapezoid(pxx[sel], f[sel]) if np.any(sel) else 0.0


def energy_bandwidth(x: np.ndarray, fraction: float = 0.99) -> float:
    spectrum = np.abs(np.fft.rfft(x.astype(float))) ** 2
    cumulative = np.cumsum(spectrum) / np.sum(spectrum)
    idx = int(np.searchsorted(cumulative, fraction))
    return idx * spec.FS / len(x)


def analyze_case(case) -> dict:
    sig = generate(case.cfg, case.n)
    s = sig["clean"].astype(float) / 2**23
    v = (sig["out"] - sig["clean"]).astype(float) / 2**23
    nperseg = min(1024, case.n)
    f, ps = signal.welch(s, spec.FS, nperseg=nperseg)
    _, pv = signal.welch(v, spec.FS, nperseg=nperseg)

    p_sig = np.mean(s**2)
    p_noise = np.mean(v**2)
    noise_pass = band_power(f, pv, 0, spec.FPASS)
    noise_stop = band_power(f, pv, spec.FSTOP, spec.FS / 2)
    sig_pass = band_power(f, ps, 0, spec.FPASS)

    if case.cfg.noise == "sine":
        as_req = 20 * np.log10(case.cfg.sine_noise_amp / spec.TARGET_NOISE_RESIDUAL)
    else:
        as_req = 10 * np.log10(noise_stop / noise_pass) + 10 if noise_pass > 0 else np.nan

    return {
        "case": case.name, "f": f, "ps": ps, "pv": pv,
        "B99_hz": energy_bandwidth(sig["clean"]),
        "snr_in_db": 10 * np.log10(p_sig / p_noise) if p_noise else np.inf,
        "snr_ideal_db": 10 * np.log10(sig_pass / noise_pass) if noise_pass else np.inf,
        "as_req_db": as_req,
        "sig_pass_fraction": sig_pass / band_power(f, ps, 0, spec.FS / 2),
        "noise_pass_fraction": noise_pass / band_power(f, pv, 0, spec.FS / 2),
    }


def plot_case(r: dict) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    eps = 1e-20
    ax.plot(r["f"] / 1e3, 10 * np.log10(r["ps"] + eps), color=plotstyle.SERIES[0], label="clean signal s[n]")
    ax.plot(r["f"] / 1e3, 10 * np.log10(r["pv"] + eps), color=plotstyle.SERIES[1], label="noise v[n]")
    for fx, txt in ((spec.FPASS, "fp"), (spec.FSTOP, "fsb")):
        ax.axvline(fx / 1e3, color=plotstyle.MASK, lw=1, ls="--")
        ax.text(fx / 1e3, ax.get_ylim()[1], f" {txt}", color=plotstyle.TEXT_2, va="top", fontsize=8)
    ax.set_xlim(0, spec.FS / 2e3)
    floor = np.max(10 * np.log10(r["ps"] + eps)) - 140
    ax.set_ylim(bottom=floor)
    ax.set_xlabel("frequency (kHz)")
    ax.set_ylabel("PSD (dB/Hz, re FS²)")
    ax.set_title(f"{r['case']}: Welch PSD", loc="left")
    ax.legend(loc="upper right")
    plotstyle.save(fig, spec.FIG_DIR / f"spectrum_{r['case']}.png")


def main() -> list[dict]:
    results = [analyze_case(c) for c in LAB1_CASES]
    print(f"Spec in spec.py: fp={spec.FPASS} Hz, fsb={spec.FSTOP} Hz, As={spec.AS_DB} dB\n")
    print(f"{'case':<18}{'B99 (Hz)':>10}{'sig<fp':>8}{'noise<fp':>10}{'SNR_in':>9}{'SNR_ideal':>11}{'max gain':>10}{'As_req':>9}")
    for r in results:
        plot_case(r)
        print(f"{r['case']:<18}{r['B99_hz']:>10.0f}{100 * r['sig_pass_fraction']:>7.1f}%"
              f"{100 * r['noise_pass_fraction']:>9.1f}%"
              f"{r['snr_in_db']:>8.1f}dB{r['snr_ideal_db']:>9.1f}dB"
              f"{r['snr_ideal_db'] - r['snr_in_db']:>8.1f}dB{r['as_req_db']:>7.1f}dB")
        if r["B99_hz"] > spec.FPASS:
            print(f"  ! 99 % of {r['case']} energy extends to {r['B99_hz']:.0f} Hz > fp: "
                  "the filter will change the waveform shape")
        if r["as_req_db"] > spec.AS_DB:
            print(f"  ! needs As >= {r['as_req_db']:.1f} dB, spec has {spec.AS_DB} dB")
    print("noise<fp: share of the noise power inside the passband (cannot be filtered);"
          " max gain = SNR_ideal - SNR_in, the best any low-pass at fp can do")
    print(f"\nFigures in {spec.FIG_DIR}")
    return results


if __name__ == "__main__":
    main()
