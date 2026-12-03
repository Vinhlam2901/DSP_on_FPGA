#!/usr/bin/env python3
from pathlib import Path

PY_DIR = Path(__file__).resolve().parent
LAB2_DIR = PY_DIR.parent
LAB1_RTL_DIR = LAB2_DIR / "00_src"
SINE_ROM = LAB1_RTL_DIR / "sine_real_1024_24bit.mem"
ECG_ROM = LAB1_RTL_DIR / "ecg_real_1024_24bit.mem"

COEFF_DIR = LAB2_DIR / "00_src" / "coeffs"
VECTOR_DIR = LAB2_DIR / "01_tb" / "vectors"
FIG_DIR = LAB2_DIR / "python" / "output" / "figures"
DOCS_DIR = LAB2_DIR / "python" / "output"

FCLK = 12_288_000
CLKS_PER_SAMPLE = 256
FS = FCLK // CLKS_PER_SAMPLE
FCLK_BOARD = 50_000_000

PHASE_BITS = 32
PHASE_WIDTH = 10
TW_PER_HZ = 350
LFSR_SEED = 0xACE1_2B5F
LFSR_TAPS = (31, 21, 1, 0)
NOISE_SHIFT = 2

W_IN = 24
W_OUT = 24

W_COEF_FIR = 18
F_COEF_FIR = 17

W_COEF_IIR = 18
F_COEF_IIR = 16
IIR_GUARD_BITS = 3
W_STATE_IIR = W_IN + IIR_GUARD_BITS
IIR_SCALE_MARGIN = 0.995

FILTER_TYPE = "lowpass"
FPASS = 2_000
FSTOP = 4_000
RP_DB = 0.5
AS_DB = 60.0
FIR_METHOD = "remez"
FIR_NUMTAPS = 64
IIR_PROTOTYPE = "ellip"
IIR_DESIGN_RP_DB = 0.45
IIR_DESIGN_AS_DB = 65.0

F_SIGNAL = 1_000
F_SINE_NOISE = 10_000
SINE_NOISE_AMP = 0.3
TARGET_NOISE_RESIDUAL = 0.003
DEFAULT_AMP_CTRL = 0b10
FREQ_RESOLUTION = 4096


def full_scale(width: int) -> int:
    return (1 << (width - 1)) - 1


def summary() -> str:
    rows = [
        ("FCLK (filter domain)", f"{FCLK/1e6:.3f} MHz"),
        ("Clocks per sample", f"{CLKS_PER_SAMPLE}"),
        ("FS", f"{FS} Hz"),
        ("Passband edge fp", f"{FPASS} Hz"),
        ("Stopband edge fsb", f"{FSTOP} Hz"),
        ("Passband ripple Rp", f"{RP_DB} dB"),
        ("Stopband attenuation As", f"{AS_DB} dB"),
        ("Input / output width", f"{W_IN} / {W_OUT} bit"),
        ("FIR coefficient", f"Q{W_COEF_FIR - F_COEF_FIR}.{F_COEF_FIR} ({W_COEF_FIR} bit)"),
        ("IIR coefficient", f"Q{W_COEF_IIR - F_COEF_IIR}.{F_COEF_IIR} ({W_COEF_IIR} bit)"),
        ("IIR state width", f"{W_STATE_IIR} bit ({IIR_GUARD_BITS} guard bits, round toward zero)"),
        ("FIR method / IIR prototype", f"{FIR_METHOD} / {IIR_PROTOTYPE}"),
        ("FIR taps", f"{FIR_NUMTAPS if FIR_NUMTAPS else 'minimum'}"),
    ]
    width = max(len(r[0]) for r in rows)
    return "\n".join(f"{name:<{width}}  {value}" for name, value in rows)


if __name__ == "__main__":
    print(summary())
