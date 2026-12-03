from dataclasses import dataclass

import spec
from lab1_model import GenConfig


@dataclass(frozen=True)
class Lab1Case:
    name: str
    cfg: GenConfig
    n: int
    purpose: str


LAB1_CASES = (
    Lab1Case("sine1k_sine10k", GenConfig(wave="sine", noise="sine"), 4800,
             "Spec check: tone noise in the stopband (sim-only noise source)"),
    Lab1Case("sine1k_lfsr", GenConfig(wave="sine", noise="lfsr"), 4800,
             "Broadband LFSR noise from the real Lab 1 RTL"),
    Lab1Case("square1k_lfsr", GenConfig(wave="square", noise="lfsr"), 4800,
             "Harmonic distortion: odd harmonics above fp are removed"),
    Lab1Case("triangle1k_lfsr", GenConfig(wave="triangle", noise="lfsr"), 4800,
             "Triangle: harmonics fall as 1/k^2, mostly preserved"),
    Lab1Case("sawtooth1k_lfsr", GenConfig(wave="sawtooth", noise="lfsr"), 4800,
             "Sawtooth: all harmonics, edge rounding expected"),
    Lab1Case("ecg2hz_lfsr", GenConfig(wave="ecg", freq_hz=2, noise="lfsr"), spec.FS // 2,
             "ECG one beat (120 bpm): waveform features must survive"),
)


def by_name(name: str) -> Lab1Case:
    for case in LAB1_CASES:
        if case.name == name:
            return case
    raise KeyError(name)
