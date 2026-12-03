#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

import quantize
import spec
from fixedpoint import max_int, min_int, write_mem
from golden_fir import fir_golden
from golden_iir import iir_golden
from lab1_model import generate, lfsr_noise_signed, lfsr_states
from testcases import LAB1_CASES

FS_MAX = max_int(spec.W_IN)
FS_MIN = min_int(spec.W_IN)
SEED = 2026


def synthetic(h_int: np.ndarray) -> list[tuple[str, np.ndarray, str]]:
    rng = np.random.default_rng(SEED)
    half = 1 << (spec.W_IN - 2)
    impulse = np.zeros(256, dtype=np.int64)
    impulse[0] = half
    step = np.full(512, half, dtype=np.int64)
    step[:8] = 0

    pattern = np.where(h_int[::-1] >= 0, FS_MAX, FS_MIN).astype(np.int64)
    worst = np.concatenate([np.zeros(8, np.int64), np.tile(pattern, 4),
                            np.tile(np.where(pattern == FS_MAX, FS_MIN, FS_MAX), 4),
                            np.zeros(64, np.int64)])

    extremes = np.concatenate([np.full(64, FS_MIN), np.full(64, FS_MAX),
                               np.tile([FS_MAX, FS_MIN], 64), np.zeros(64)]).astype(np.int64)
    random_fs = rng.integers(FS_MIN, FS_MAX + 1, 4096, dtype=np.int64)

    t = np.arange(spec.FS // 4) / spec.FS
    chirp = np.round(0.5 * FS_MAX * signal.chirp(t, 20, t[-1], spec.FS / 2 * 0.95,
                                                 method="logarithmic")).astype(np.int64)
    period = spec.FS // 1000
    square_fs = np.tile(np.r_[np.full(period // 2, FS_MAX), np.full(period - period // 2, FS_MIN)],
                        4800 // period).astype(np.int64)
    return [
        ("impulse", impulse, "0.5 FS impulse: output = h_int << (W_IN-2-F) for FIR"),
        ("step", step, "0.5 FS step: DC gain / settling"),
        ("worst_case", worst, "sign(h)*FS pattern: forces positive and negative output saturation"),
        ("extremes", extremes, "constant MIN/MAX and alternating +-FS (Nyquist)"),
        ("random_fs", random_fs, f"uniform full-scale random, seed {SEED}"),
        ("chirp", chirp, "0.5 FS log chirp 20 Hz -> 22.8 kHz (time-domain frequency response)"),
        ("square_fs", square_fs, "full-scale 1 kHz square, no noise: Gibbs overshoot -> output saturation"),
    ]


def _synthetic_music(seconds: float) -> np.ndarray:
    notes = [261.63, 329.63, 392.00, 523.25, 392.00, 329.63, 261.63, 196.00]
    seg = int(seconds * spec.FS / len(notes))
    t = np.arange(seg) / spec.FS
    env = np.minimum(1, t / 0.01) * np.exp(-3 * t)
    parts = [env * sum(a * np.sin(2 * np.pi * f * k * t) for k, a in ((1, 1), (2, 0.4), (3, 0.2)))
             for f in notes]
    return np.concatenate(parts)


def load_audio(path: Path | None, seconds: float) -> tuple[np.ndarray, str]:
    if path is None:
        return _synthetic_music(seconds), "synthetic melody"
    rate, data = wavfile.read(path)
    data = data.astype(np.float64)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if rate != spec.FS:
        g = np.gcd(int(rate), spec.FS)
        data = signal.resample_poly(data, spec.FS // g, int(rate) // g)
    return data[: int(seconds * spec.FS)], path.name


def audio_vector(path: Path | None, seconds: float, noise_level: float):
    music, source = load_audio(path, seconds)
    peak = np.max(np.abs(music)) or 1.0
    clean = np.round(music / peak * 0.5 * FS_MAX).astype(np.int64)
    noise = lfsr_noise_signed(lfsr_states(len(clean), spec.CLKS_PER_SAMPLE))
    noise = np.round(noise * (noise_level / 1.0)).astype(np.int64)
    noisy = np.clip(clean + noise, FS_MIN, FS_MAX)
    return clean, noisy, f"{source}, 0.5 FS + LFSR noise {noise_level:g} FS"


def audio_hf_vector(clean: np.ndarray, tone_hz: float = 10_000, tone_level: float = 0.1,
                    hiss_level: float = 0.1, hiss_from_hz: float = 9_000):
    n = len(clean)
    t = np.arange(n) / spec.FS
    tone = tone_level * FS_MAX * np.sin(2 * np.pi * tone_hz * t)
    white = lfsr_noise_signed(lfsr_states(n, spec.CLKS_PER_SAMPLE, k0=12345)).astype(float)
    sos = signal.butter(8, hiss_from_hz, "highpass", fs=spec.FS, output="sos")
    hiss = signal.sosfilt(sos, white)
    hiss *= hiss_level * FS_MAX / (np.max(np.abs(hiss)) or 1.0)
    noisy = np.clip(np.round(clean + tone + hiss), FS_MIN, FS_MAX).astype(np.int64)
    return noisy, (f"audio + {tone_hz / 1000:g} kHz tone {tone_level:g} FS + hiss > {hiss_from_hz / 1000:g} kHz "
                   f"{hiss_level:g} FS (demo: all noise in the stopband)")


def write_wav(path: Path, x: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, spec.FS, (np.asarray(x) >> (spec.W_IN - 16)).astype(np.int16))


def build(out_dir: Path = spec.VECTOR_DIR, wav: Path | None = None, seconds: float = 1.0,
          audio_noise: float = 0.08, include_audio: bool = True) -> dict:
    fq, iq = quantize.fir(), quantize.iir()
    vectors = []

    def add(name, x, desc, kind, clean=None):
        x = np.asarray(x, dtype=np.int64)
        y_fir = fir_golden(x, fq.h_int)
        y_iir = iir_golden(x, iq.b_int, iq.a_int)
        write_mem(out_dir / f"{name}_in.mem", x, spec.W_IN)
        write_mem(out_dir / f"{name}_fir_exp.mem", y_fir, spec.W_OUT)
        write_mem(out_dir / f"{name}_iir_exp.mem", y_iir, spec.W_OUT)
        entry = {"name": name, "kind": kind, "description": desc, "n": int(len(x)),
                 "sim_clocks": int(len(x) * spec.CLKS_PER_SAMPLE),
                 "in": f"{name}_in.mem", "fir_exp": f"{name}_fir_exp.mem",
                 "iir_exp": f"{name}_iir_exp.mem", "clean": None,
                 "fir_saturated": int(np.sum(np.abs(y_fir) >= FS_MAX)),
                 "iir_saturated": int(np.sum(np.abs(y_iir) >= FS_MAX))}
        if clean is not None:
            write_mem(out_dir / f"{name}_clean.mem", clean, spec.W_IN)
            entry["clean"] = f"{name}_clean.mem"
        vectors.append(entry)
        return y_fir, y_iir

    for name, x, desc in synthetic(fq.h_int):
        add(name, x, desc, "synthetic")
    for case in LAB1_CASES:
        sig = generate(case.cfg, case.n)
        add(case.name, sig["out"], case.purpose, "lab1", clean=sig["clean"])
    if include_audio:
        clean, noisy, desc = audio_vector(wav, seconds, audio_noise)
        y_fir, y_iir = add("audio", noisy, desc, "audio", clean=clean)
        adir = out_dir / "audio"
        write_wav(adir / "audio_clean.wav", clean)
        write_wav(adir / "audio_noisy.wav", noisy)
        write_wav(adir / "audio_fir_golden.wav", y_fir)
        write_wav(adir / "audio_iir_golden.wav", y_iir)
        noisy_hf, desc_hf = audio_hf_vector(clean)
        y_fir, y_iir = add("audio_hf", noisy_hf, desc_hf, "audio", clean=clean)
        write_wav(adir / "audio_hf_noisy.wav", noisy_hf)
        write_wav(adir / "audio_hf_fir_golden.wav", y_fir)
        write_wav(adir / "audio_hf_iir_golden.wav", y_iir)

    manifest = {
        "generated_by": "LAB2/python/gen_vectors.py",
        "fs": spec.FS, "w_in": spec.W_IN, "w_out": spec.W_OUT,
        "clks_per_sample": spec.CLKS_PER_SAMPLE,
        "format": "$readmemh, one two's-complement hex word per line",
        "rtl_output_name": "{name}_{filter}_{arch}_out.mem  (filter: fir|iir, arch: baseline|folded)",
        "fir_numtaps": fq.numtaps, "iir_sections": iq.sections,
        "vectors": vectors,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate testbench vectors and golden outputs")
    ap.add_argument("--wav", type=Path, help="audio file for the audio vector (default: synthetic melody)")
    ap.add_argument("--seconds", type=float, default=1.0, help="audio length (sim time grows linearly)")
    ap.add_argument("--audio-noise", type=float, default=0.08, help="LFSR noise amplitude (fraction of FS)")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--out", type=Path, default=spec.VECTOR_DIR)
    args = ap.parse_args()
    m = build(args.out, args.wav, args.seconds, args.audio_noise, not args.no_audio)
    print(f"{'vector':<18}{'samples':>8}{'sim clk':>10}{'FIR sat':>9}{'IIR sat':>9}")
    for v in m["vectors"]:
        print(f"{v['name']:<18}{v['n']:>8}{v['sim_clocks']:>10}{v['fir_saturated']:>9}{v['iir_saturated']:>9}")
    print(f"\nwrote {len(m['vectors'])} vectors to {args.out}")


if __name__ == "__main__":
    main()
