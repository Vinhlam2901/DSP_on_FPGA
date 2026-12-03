#!/usr/bin/env python3
import argparse
import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import spec
from fixedpoint import read_mem

FILTERS = ("fir", "iir")
ARCHS = ("baseline", "folded")


@dataclass
class Comparison:
    status: str
    latency: int
    compared: int
    mismatches: int
    first_mismatch: int | None
    max_abs_err: int
    exp_at_first: int | None = None
    rtl_at_first: int | None = None


def align(exp: np.ndarray, rtl: np.ndarray, latency="auto", max_lag: int = 64) -> Comparison:
    lags = range(0, max_lag + 1) if latency == "auto" else [int(latency)]
    best = None
    for lag in lags:
        if lag >= len(rtl):
            break
        r = rtl[lag:]
        n = min(len(exp), len(r))
        diff = exp[:n] != r[:n]
        bad = int(np.sum(diff))
        if best is None or bad < best[1]:
            best = (lag, bad, n, diff)
        if bad == 0 and n > 0:
            break
    if best is None:
        return Comparison("INCOMPLETE", 0, 0, 0, None, 0)
    lag, bad, n, diff = best
    first = int(np.argmax(diff)) if bad else None
    err = int(np.max(np.abs(exp[:n] - rtl[lag:lag + n]))) if n else 0
    status = "FAIL" if bad else ("INCOMPLETE" if n < len(exp) else "PASS")
    c = Comparison(status, lag, n, bad, first, err)
    if first is not None:
        c.exp_at_first, c.rtl_at_first = int(exp[first]), int(rtl[lag + first])
    return c


def snr_db(reference: np.ndarray, test: np.ndarray) -> float:
    ref = reference.astype(float)
    err = test.astype(float) - ref
    p_err = np.mean(err**2)
    return float("inf") if p_err == 0 else float(10 * np.log10(np.mean(ref**2) / p_err))


def quality(entry: dict, filt: str, y: np.ndarray, vec_dir: Path) -> dict:
    if not entry.get("clean"):
        return {}
    import quantize
    from golden_fir import fir_golden
    from golden_iir import iir_golden

    clean = np.array(read_mem(vec_dir / entry["clean"], spec.W_IN), dtype=np.int64)
    x = np.array(read_mem(vec_dir / entry["in"], spec.W_IN), dtype=np.int64)
    if filt == "fir":
        ref = fir_golden(clean, quantize.fir().h_int)
    else:
        q = quantize.iir()
        ref = iir_golden(clean, q.b_int, q.a_int)
    n = min(len(ref), len(y))
    skip = min(n // 10, 2000)
    return {"snr_in_db": snr_db(clean[skip:n], x[skip:n]),
            "snr_out_db": snr_db(ref[skip:n], y[skip:n]), "clean": clean, "x": x, "ref": ref}


def plot(entry: dict, filt: str, arch: str, y: np.ndarray, q: dict, out_dir: Path) -> None:
    import plotstyle
    import matplotlib.pyplot as plt

    x = q.get("x")
    if x is None:
        x = np.array(read_mem(spec.VECTOR_DIR / entry["in"], spec.W_IN))
    n = min(len(x), len(y))
    start = min(n // 4, 2000)
    span = min(n - start, int(5e-3 * spec.FS) if entry["kind"] != "lab1" or "ecg" not in entry["name"]
               else n - start)
    t = (np.arange(start, start + span)) / spec.FS * 1e3
    fig, (ax, axf) = plt.subplots(2, 1, figsize=(8, 5.6))
    ax.plot(t, x[start:start + span] / 2**23, color=plotstyle.SERIES[1], lw=1, label="input (noisy)")
    ax.plot(t, y[start:start + span] / 2**23, color=plotstyle.SERIES[0], label=f"{filt.upper()} {arch} RTL")
    if "clean" in q:
        ax.plot(t, q["clean"][start:start + span] / 2**23, color=plotstyle.SERIES[2], lw=1.2, label="clean (no delay)")
    ax.set_xlabel("time (ms)")
    ax.set_ylabel("x / FS")
    ax.set_title(f"{entry['name']}: waveform", loc="left")
    ax.legend(loc="upper right", ncol=3)

    win = np.hanning(n)
    for i, (sig, lab) in enumerate(((x[:n], "input"), (y[:n], "output"))):
        spec_db = 20 * np.log10(np.abs(np.fft.rfft(sig * win)) / (np.sum(win) / 2) / 2**23 + 1e-12)
        f = np.fft.rfftfreq(n, 1 / spec.FS) / 1e3
        axf.plot(f, spec_db, color=plotstyle.SERIES[1 - i], lw=1, label=lab)
    for fx in (spec.FPASS, spec.FSTOP):
        axf.axvline(fx / 1e3, color=plotstyle.MASK, ls="--", lw=1)
    axf.set_ylim(-160, 5)
    axf.set_xlim(0, spec.FS / 2e3)
    axf.set_xlabel("frequency (kHz)")
    axf.set_ylabel("dBFS")
    axf.set_title("spectrum (Hann window)", loc="left")
    axf.legend(loc="upper right")
    fig.tight_layout()
    plotstyle.save(fig, out_dir / f"sim_{entry['name']}_{filt}_{arch}.png")


def batch(vec_dir: Path, rtl_dir: Path, filters, archs, plots: bool, report: Path | None,
          max_lag: int) -> int:
    manifest = json.loads((vec_dir / "manifest.json").read_text())
    rows, failures = [], 0
    for entry in manifest["vectors"]:
        for filt in filters:
            exp = np.array(read_mem(vec_dir / entry[f"{filt}_exp"], spec.W_OUT), dtype=np.int64)
            for arch in archs:
                path = rtl_dir / f"{entry['name']}_{filt}_{arch}_out.mem"
                if not path.exists():
                    rows.append((entry["name"], filt, arch, "MISSING", "", "", "", ""))
                    continue
                rtl = np.array(read_mem(path, spec.W_OUT), dtype=np.int64)
                c = align(exp, rtl, "auto", max_lag)
                failures += c.status != "PASS"
                y = rtl[c.latency:c.latency + len(exp)]
                qv = quality(entry, filt, y, vec_dir)
                snr_in = f"{qv['snr_in_db']:.1f}" if qv else ""
                snr_out = f"{qv['snr_out_db']:.1f}" if qv else ""
                detail = (f"first @ {c.first_mismatch}: exp {c.exp_at_first} rtl {c.rtl_at_first}"
                          if c.first_mismatch is not None else "")
                rows.append((entry["name"], filt, arch, c.status, str(c.latency),
                             f"{c.mismatches}/{c.compared}", f"{snr_in} -> {snr_out}" if qv else "", detail))
                if plots:
                    plot(entry, filt, arch, y, qv, spec.FIG_DIR)

    header = ("vector", "filter", "arch", "status", "lag", "mismatch", "SNR in->out (dB)", "detail")
    table = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    table += ["| " + " | ".join(r) + " |" for r in rows]
    text = "\n".join(table)
    print(text)
    if report:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(f"# RTL vs golden\n\nGenerated by `python/compare_rtl.py`.\n\n{text}\n")
    missing = sum(r[3] == "MISSING" for r in rows)
    print(f"\n{len(rows) - missing - failures} PASS, {failures} FAIL/INCOMPLETE, {missing} missing")
    return 1 if failures else 0


def self_test(vec_dir: Path) -> int:
    manifest = json.loads((vec_dir / "manifest.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="rtl_out_"))
    try:
        for entry in manifest["vectors"]:
            for filt in FILTERS:
                lines = (vec_dir / entry[f"{filt}_exp"]).read_text()
                for arch, lat in (("baseline", 2), ("folded", 5)):
                    (tmp / f"{entry['name']}_{filt}_{arch}_out.mem").write_text("000000\n" * lat + lines)
        return batch(vec_dir, tmp, FILTERS, ARCHS, False, None, 64)
    finally:
        shutil.rmtree(tmp)


def main() -> int:
    ap = argparse.ArgumentParser(description="Compare RTL simulation output with the golden model.")
    ap.add_argument("--exp", type=Path)
    ap.add_argument("--rtl", type=Path)
    ap.add_argument("--latency", default="auto")
    ap.add_argument("--max-lag", type=int, default=64)
    ap.add_argument("--batch", action="store_true")
    ap.add_argument("--vec-dir", type=Path, default=spec.VECTOR_DIR)
    ap.add_argument("--rtl-dir", type=Path, default=spec.LAB2_DIR / "01_tb" / "out")
    ap.add_argument("--filters", nargs="+", default=list(FILTERS), choices=FILTERS)
    ap.add_argument("--archs", nargs="+", default=list(ARCHS), choices=ARCHS)
    ap.add_argument("--plots", action="store_true")
    ap.add_argument("--report", type=Path, default=spec.DOCS_DIR / "sim_results.md")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test(args.vec_dir)
    if args.batch:
        return batch(args.vec_dir, args.rtl_dir, args.filters, args.archs, args.plots,
                     args.report, args.max_lag)
    if not (args.exp and args.rtl):
        ap.error("give --exp and --rtl, or --batch")
    exp = np.array(read_mem(args.exp, spec.W_OUT), dtype=np.int64)
    rtl = np.array(read_mem(args.rtl, spec.W_OUT), dtype=np.int64)
    c = align(exp, rtl, args.latency, args.max_lag)
    print(f"{c.status}: latency {c.latency} samples, {c.mismatches}/{c.compared} mismatches, "
          f"max |err| {c.max_abs_err} LSB")
    if c.first_mismatch is not None:
        print(f"first mismatch at n={c.first_mismatch}: expected {c.exp_at_first}, rtl {c.rtl_at_first}")
    return 0 if c.status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
