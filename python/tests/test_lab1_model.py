import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import spec
from lab1_model import (WAVES, GenConfig, generate, lfsr_jump, lfsr_states,
                        lfsr_step, tuning_word)

HERE = Path(__file__).resolve().parent
RTL_FILES = ["generator_wave.sv", "lfsr_noise_gen.sv", "cla_adder.sv",
             "cla_adder_4bit.sv", "cla_adder_24bit.sv", "cla_adder_32bit.sv"]


def test_lfsr_jump_equals_repeated_steps():
    s = spec.LFSR_SEED
    ref = s
    for _ in range(256):
        ref = lfsr_step(ref)
    assert lfsr_jump(s, 256) == ref


def test_lfsr_never_zero_and_not_short_period():
    states = lfsr_states(5000, stride=1)
    assert np.all(states != 0)
    assert len(np.unique(states)) == 5000


def test_fs_spectral_peak_at_signal_frequency():
    x = generate(GenConfig(wave="sine", freq_hz=1000, amp_ctrl=3), 4800)["out"]
    spectrum = np.abs(np.fft.rfft(x))
    peak_hz = np.argmax(spectrum) * spec.FS / len(x)
    assert abs(peak_hz - 1000) <= spec.FS / len(x)


def test_lfsr_noise_scaled_to_quarter():
    sig = generate(GenConfig(wave="sine", amp_ctrl=3, noise="lfsr"), 4000)
    assert np.max(np.abs(sig["noise"])) <= 2**21
    assert np.max(np.abs(sig["noise"])) > 0.9 * 2**21


@pytest.fixture(scope="module")
def rtl_sim(tmp_path_factory):
    if shutil.which("iverilog") is None:
        pytest.skip("iverilog not installed")
    work = tmp_path_factory.mktemp("lab1")
    src = work / "00_src"
    src.mkdir()
    for rom in (spec.SINE_ROM, spec.ECG_ROM):
        shutil.copy(rom, src / rom.name)
    run = work / "run"
    run.mkdir()
    vvp = work / "tb.vvp"
    files = [str(spec.LAB1_RTL_DIR / f) for f in RTL_FILES] + [str(HERE / "tb_lab1_dump.sv")]
    subprocess.run(["iverilog", "-g2012", "-o", str(vvp), "-s", "tb_lab1_dump", *files],
                   check=True, capture_output=True, text=True)

    def simulate(cfg: GenConfig, n: int, stride: int, k0: int = 0) -> np.ndarray:
        out = run / "dump.txt"
        args = [f"+wave={WAVES[cfg.wave]}", f"+amp={cfg.amp_ctrl}", f"+duty={cfg.duty_ctrl}",
                f"+noise={int(cfg.noise == 'lfsr')}", f"+tw={tuning_word(cfg.freq_hz)}",
                f"+n={n}", f"+stride={stride}", f"+k0={k0}", f"+out={out}"]
        subprocess.run(["vvp", "-n", str(vvp), *args], cwd=run, check=True,
                       capture_output=True, text=True)
        return np.array([int(v) for v in out.read_text().split()], dtype=np.int64)

    return simulate


CASES = [GenConfig(wave=w, freq_hz=f, amp_ctrl=a, duty_ctrl=d, noise=nz)
         for w, f, a, d, nz in [
             ("sine", 1000, 3, 1, "none"), ("sine", 1000, 3, 1, "lfsr"),
             ("sine", 1000, 2, 1, "lfsr"), ("ecg", 1000, 1, 1, "lfsr"),
             ("sawtooth", 1000, 0, 1, "lfsr"),
             *[("square", 1000, 3, d, "lfsr") for d in range(4)],
             *[("triangle", 1000, 2, d, "none") for d in range(4)],
             ("triangle", 20000, 3, 0, "lfsr"),
         ]]


@pytest.mark.rtl
@pytest.mark.parametrize("cfg", CASES, ids=lambda c: f"{c.wave}-a{c.amp_ctrl}-d{c.duty_ctrl}-{c.noise}")
def test_matches_rtl_at_sample_rate(rtl_sim, cfg):
    n, stride, k0 = 48, spec.CLKS_PER_SAMPLE, 7
    rtl = rtl_sim(cfg, n, stride, k0)
    model = generate(cfg, n, stride, k0)["out"]
    mismatch = np.flatnonzero(rtl != model)
    assert mismatch.size == 0, f"first mismatch at n={mismatch[0]}: rtl={rtl[mismatch[0]]} model={model[mismatch[0]]}"


@pytest.mark.rtl
def test_matches_rtl_every_clock(rtl_sim):
    cfg = GenConfig(wave="triangle", freq_hz=20000, amp_ctrl=3, duty_ctrl=2, noise="lfsr")
    rtl = rtl_sim(cfg, 600, stride=1)
    model = generate(cfg, 600, stride=1)["out"]
    np.testing.assert_array_equal(rtl, model)
