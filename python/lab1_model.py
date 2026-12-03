#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

import spec
from fixedpoint import read_mem

W = 24
MASK_W = (1 << W) - 1
SIGN_W = 1 << (W - 1)
MAX_POS = SIGN_W - 1
MAX_NEG = -SIGN_W
MASK32 = (1 << 32) - 1

WAVES = {"sine": 0b000, "square": 0b001, "triangle": 0b010, "sawtooth": 0b011, "ecg": 0b100}
NOISES = ("none", "lfsr", "sine")


@dataclass(frozen=True)
class GenConfig:
    wave: str = "sine"
    freq_hz: int = spec.F_SIGNAL
    amp_ctrl: int = spec.DEFAULT_AMP_CTRL
    duty_ctrl: int = 0b01
    noise: str = "none"
    sine_noise_hz: int = spec.F_SINE_NOISE
    sine_noise_amp: float = spec.SINE_NOISE_AMP

    def __post_init__(self):
        if self.wave not in WAVES:
            raise ValueError(f"wave must be one of {list(WAVES)}")
        if self.noise not in NOISES:
            raise ValueError(f"noise must be one of {NOISES}")
        if not 0 <= self.amp_ctrl <= 3 or not 0 <= self.duty_ctrl <= 3:
            raise ValueError("amp_ctrl and duty_ctrl are 2-bit fields")


def tuning_word(freq_hz: int) -> int:
    return (int(freq_hz) * spec.TW_PER_HZ) & MASK32


def true_frequency(tw: int) -> float:
    return tw * spec.FCLK / 2**32


@lru_cache(maxsize=None)
def _rom(name: str) -> np.ndarray:
    path = spec.SINE_ROM if name == "sine" else spec.ECG_ROM
    values = np.array(read_mem(path, W), dtype=np.int64)
    if values.size != 1 << spec.PHASE_WIDTH:
        raise ValueError(f"{path}: expected {1 << spec.PHASE_WIDTH} entries")
    return values


def _wrap(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.int64) & MASK_W
    return np.where(x & SIGN_W, x - (1 << W), x)


def amp_scale(x: np.ndarray, sel: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.int64)
    if sel == 0b00:
        return x >> 2
    if sel == 0b01:
        return x >> 1
    if sel == 0b10:
        return _wrap((x >> 1) + (x >> 2))
    return x


def _sine(phase):
    return _rom("sine")[phase >> (32 - spec.PHASE_WIDTH)]


def _ecg(phase):
    return _rom("ecg")[phase >> (32 - spec.PHASE_WIDTH)]


def _square(phase, duty):
    if duty == 0b00:
        hi = (phase >> 30) == 0
    elif duty == 0b01:
        hi = (phase >> 31) == 0
    elif duty == 0b10:
        hi = (phase >> 30) != 0b11
    else:
        hi = phase < 0xFD70_A3D7
    return np.where(hi, MAX_POS, MAX_NEG).astype(np.int64)


def _sawtooth(phase):
    return _wrap(((phase >> 8) & MASK_W) ^ SIGN_W)


_TRI_PEAK = {0b00: 0x4000_0000, 0b01: 0x8000_0000, 0b10: 0xC000_0000, 0b11: 0xFFFF_FF00}
_INV_3X2_30 = 22369621


def _triangle(phase, duty):
    phase = phase.astype(object)
    peak = _TRI_PEAK[duty]
    out = np.empty(phase.shape, dtype=np.int64)
    for i, p in enumerate(phase):
        rising = p < peak
        delta = p if rising else (p - peak) & MASK32
        mul = delta * _INV_3X2_30
        if duty == 0b00:
            ramp = (delta >> 6) & MASK_W if rising else (mul >> 32) & MASK_W
        elif duty == 0b01:
            ramp = (delta >> 7) & MASK_W
        elif duty == 0b10:
            ramp = (mul >> 32) & MASK_W if rising else (delta >> 6) & MASK_W
        else:
            ramp = (delta >> 8) & MASK_W if rising else (delta & 0xFF) << 16
        unsigned = ramp if rising else MASK_W - ramp
        out[i] = unsigned ^ SIGN_W
    return _wrap(out)


_TAP_MASK = sum(1 << t for t in spec.LFSR_TAPS)


def lfsr_step(state: int) -> int:
    fb = (state & _TAP_MASK).bit_count() & 1
    return ((state << 1) & MASK32) | fb


@lru_cache(maxsize=None)
def _jump_images(steps: int) -> tuple[int, ...]:
    images = []
    for bit in range(32):
        s = 1 << bit
        for _ in range(steps):
            s = lfsr_step(s)
        images.append(s)
    return tuple(images)


def lfsr_jump(state: int, steps: int) -> int:
    out = 0
    for bit, image in enumerate(_jump_images(steps)):
        if state >> bit & 1:
            out ^= image
    return out


def lfsr_states(n: int, stride: int, k0: int = 0, seed: int = spec.LFSR_SEED) -> np.ndarray:
    state = seed
    for _ in range(k0):
        state = lfsr_step(state)
    out = np.empty(n, dtype=np.int64)
    for i in range(n):
        out[i] = state
        state = lfsr_jump(state, stride)
    return out


def lfsr_noise_signed(states: np.ndarray) -> np.ndarray:
    return _wrap(states >> 8)


def generate(cfg: GenConfig, n: int, stride: int = spec.CLKS_PER_SAMPLE, k0: int = 0) -> dict:
    k = k0 + stride * np.arange(n, dtype=np.uint64)
    tw = tuning_word(cfg.freq_hz)
    phase = (k * np.uint64(tw)) & np.uint64(MASK32)

    if cfg.wave == "sine":
        raw = _sine(phase)
    elif cfg.wave == "ecg":
        raw = _ecg(phase)
    elif cfg.wave == "square":
        raw = _square(phase, cfg.duty_ctrl)
    elif cfg.wave == "sawtooth":
        raw = _sawtooth(phase)
    else:
        raw = _triangle(phase, cfg.duty_ctrl)
    clean = amp_scale(raw, cfg.amp_ctrl)

    if cfg.noise == "none":
        noise = np.zeros(n, dtype=np.int64)
    elif cfg.noise == "lfsr":
        noise = amp_scale(lfsr_noise_signed(lfsr_states(n, stride, k0)), cfg.amp_ctrl) >> spec.NOISE_SHIFT
    else:
        phase_n = (k * np.uint64(tuning_word(cfg.sine_noise_hz))) & np.uint64(MASK32)
        raw_n = np.round(cfg.sine_noise_amp * _sine(phase_n)).astype(np.int64)
        noise = amp_scale(raw_n, cfg.amp_ctrl)

    if cfg.noise == "none":
        out = clean.copy()
    else:
        total = _wrap(clean + noise)
        ovf = ((clean < 0) == (noise < 0)) & ((total < 0) != (clean < 0))
        out = np.where(ovf, np.where(clean < 0, MAX_NEG, MAX_POS), total)
    return {"clean": clean, "noise": noise, "out": out.astype(np.int64)}


def main() -> None:
    import plotstyle
    import matplotlib.pyplot as plt

    ap = argparse.ArgumentParser(description="Bit-true Python model of LAB1/rtl/generator_wave.sv + lfsr_noise_gen.sv.")
    ap.add_argument("--samples", type=int, default=192)
    args = ap.parse_args()

    fig, axes = plt.subplots(5, 1, figsize=(8, 9), sharex=True)
    t_ms = np.arange(args.samples) / spec.FS * 1e3
    for ax, wave in zip(axes, WAVES):
        sig = generate(GenConfig(wave=wave, noise="lfsr"), args.samples)
        ax.plot(t_ms, sig["out"] / 2**23, color=plotstyle.SERIES[1], lw=1, label="noisy (o_wave_out)")
        ax.plot(t_ms, sig["clean"] / 2**23, color=plotstyle.SERIES[0], label="clean")
        ax.set_title(f"{wave}, {spec.F_SIGNAL} Hz, amp 75 %, LFSR noise", loc="left")
        ax.set_ylabel("x / FS")
    axes[0].legend(loc="upper right", ncol=2)
    axes[-1].set_xlabel("time (ms) at Fs = 48 kHz")
    plotstyle.save(fig, spec.FIG_DIR / "lab1_waveforms.png")
    print(f"tuning word {tuning_word(spec.F_SIGNAL)} -> {true_frequency(tuning_word(spec.F_SIGNAL)):.3f} Hz")
    print(f"wrote {spec.FIG_DIR / 'lab1_waveforms.png'}")


if __name__ == "__main__":
    main()
