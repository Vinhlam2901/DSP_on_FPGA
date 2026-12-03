#!/usr/bin/env python3
import argparse
from pathlib import Path

import numpy as np

import quantize
import spec
from gen_vectors import FS_MAX, audio_hf_vector, audio_vector, write_wav
from golden_fir import fir_golden
from golden_iir import iir_golden

FS = spec.FS


def note(f, dur, amp=1.0, harm=((1, 1.0), (2, 0.35), (3, 0.15), (4, 0.06)), decay=2.5, attack=0.008):
    t = np.arange(int(dur * FS)) / FS
    env = np.minimum(1, t / attack) * np.exp(-decay * t)
    rel = np.minimum(1, (dur - t) / 0.03)
    return amp * env * rel * sum(a * np.sin(2 * np.pi * f * k * t) for k, a in harm)


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def composed(seconds=32.0):
    beat = 60 / 100
    bar = 4 * beat
    chords = [(48, [60, 64, 67]), (43, [59, 62, 67]), (45, [60, 64, 69]), (41, [60, 65, 69])]
    melody = [
        [(76, 1), (74, 0.5), (72, 0.5), (74, 1), (76, 1)],
        [(79, 1.5), (76, 0.5), (74, 2)],
        [(72, 1), (76, 1), (81, 1), (79, 1)],
        [(77, 1.5), (76, 0.5), (74, 1), (72, 1)],
        [(76, 0.5), (79, 0.5), (84, 1), (81, 1), (79, 1)],
        [(79, 1), (81, 0.5), (79, 0.5), (76, 2)],
        [(74, 1), (76, 1), (72, 1), (69, 1)],
        [(72, 2), (74, 1), (72, 1)],
    ]
    n_bars = int(np.ceil(seconds / bar))
    out = np.zeros(int((n_bars * bar + 2) * FS))
    for b in range(n_bars):
        t0 = int(b * bar * FS)
        root, triad = chords[b % 4]
        out[t0:t0 + int(bar * FS)] += note(hz(root), bar, 0.55, decay=0.8)[: int(bar * FS)]
        for k in range(8):
            p = triad[k % 3] + (12 if k >= 4 else 0)
            s = t0 + int(k * beat / 2 * FS)
            x = note(hz(p), beat, 0.18, decay=4)
            out[s:s + len(x)] += x
        if b >= 2:
            s = t0
            for m, d in melody[(b - 2) % len(melody)]:
                x = note(hz(m), d * beat, 0.5, decay=1.8)
                out[s:s + len(x)] += x
                s += int(d * beat * FS)
    out = out[: int(seconds * FS)]
    fade = int(1.0 * FS)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


def from_wav(path, start, seconds):
    from scipy.io import wavfile
    from scipy import signal
    rate, data = wavfile.read(path)
    data = data.astype(np.float64)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if rate != FS:
        g = np.gcd(int(rate), FS)
        data = signal.resample_poly(data, FS // g, int(rate) // g)
    x = data[int(start * FS): int((start + seconds) * FS)]
    f = int(0.5 * FS)
    x[:f] *= np.linspace(0, 1, f)
    x[-f:] *= np.linspace(1, 0, f)
    return x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--wav", type=Path, help="bài hát dạng .wav (mặc định: nhạc tự soạn)")
    ap.add_argument("--start", type=float, default=0.0, help="giây bắt đầu cắt")
    ap.add_argument("--seconds", type=float, default=32.0)
    ap.add_argument("--noise", type=float, default=0.08, help="mức nhiễu LFSR (phần của toàn thang)")
    ap.add_argument("--name", default=None)
    a = ap.parse_args()

    music = from_wav(a.wav, a.start, a.seconds) if a.wav else composed(a.seconds)
    name = a.name or (a.wav.stem if a.wav else "demo_music")
    tmp = a.out / f"_{name}_src.wav"
    a.out.mkdir(parents=True, exist_ok=True)
    from scipy.io import wavfile
    wavfile.write(tmp, FS, (music / (np.max(np.abs(music)) or 1) * 32000).astype(np.int16))
    clean, noisy, _ = audio_vector(tmp, len(music) / FS, a.noise)
    tmp.unlink()
    hf_noisy, _ = audio_hf_vector(clean)

    fq, iq = quantize.fir(), quantize.iir()
    write_wav(a.out / f"{name}_clean.wav", clean)
    for tag, x in (("lfsr", noisy), ("hf", hf_noisy)):
        write_wav(a.out / f"{name}_{tag}_noisy.wav", x)
        write_wav(a.out / f"{name}_{tag}_fir_golden.wav", fir_golden(x, fq.h_int))
        write_wav(a.out / f"{name}_{tag}_iir_golden.wav", iir_golden(x, iq.b_int, iq.a_int))
    print(f"{name}: {len(clean) / FS:.1f} s -> {a.out}")


if __name__ == "__main__":
    main()
