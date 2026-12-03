import numpy as np
import pytest
from scipy import signal

import quantize
import spec
from fixedpoint import max_int, min_int, round_shift, trunc_zero_shift
from golden_fir import fir_golden
from golden_iir import iir_golden, zero_input_tail

FS_MAX, FS_MIN = max_int(spec.W_IN), min_int(spec.W_IN)
RNG = np.random.default_rng(7)


def snr(ref, test):
    return 10 * np.log10(np.mean(ref**2) / np.mean((test - ref) ** 2))


def test_rounding_helpers():
    assert [round_shift(v, 2) for v in (5, 6, -5, -6, -7)] == [1, 2, -1, -1, -2]
    assert [trunc_zero_shift(v, 2) for v in (7, -7, -4, 3, -3)] == [1, -1, -1, 0, 0]


def test_fir_impulse_reproduces_coefficients():
    q = quantize.fir()
    x = np.zeros(q.numtaps + 3, dtype=np.int64)
    x[0] = 1 << (spec.W_IN - 2)
    y = fir_golden(x, q.h_int)
    np.testing.assert_array_equal(y[: q.numtaps], q.h_int << (spec.W_IN - 2 - q.frac))
    assert np.all(y[q.numtaps:] == 0)


def test_fir_matches_float_with_quantised_coefficients():
    q = quantize.fir()
    x = RNG.integers(FS_MIN // 2, FS_MAX // 2, 5000)
    ref = signal.lfilter(q.h_real, 1, x.astype(float))
    assert snr(ref, fir_golden(x, q.h_int).astype(float)) > 120


def test_fir_saturates_instead_of_wrapping():
    q = quantize.fir()
    pattern = np.where(q.h_int[::-1] >= 0, FS_MAX, FS_MIN)
    y = fir_golden(np.tile(pattern, 3), q.h_int)
    assert y[q.numtaps - 1] == FS_MAX
    y = fir_golden(np.tile(-pattern - 1, 3), q.h_int)
    assert y[q.numtaps - 1] == FS_MIN


def test_fir_python_int_fallback_equals_numpy_path():
    q = quantize.fir()
    x = RNG.integers(FS_MIN, FS_MAX, 300)
    fast = fir_golden(x, q.h_int)
    slow = fir_golden(x, q.h_int << 40, frac=q.frac + 40)
    np.testing.assert_array_equal(fast, slow)


def test_iir_matches_float_with_quantised_coefficients():
    q = quantize.iir()
    x = RNG.integers(FS_MIN // 2, FS_MAX // 2, 5000)
    ref = signal.sosfilt(q.sos_real, x.astype(float))
    assert snr(ref, iir_golden(x, q.b_int, q.a_int).astype(float)) > 95


def test_iir_no_zero_input_limit_cycle():
    q = quantize.iir()
    tail = zero_input_tail(q.b_int, q.a_int, 5000)
    assert np.all(tail[1000:] == 0)


@pytest.mark.parametrize("f_hz", [100, 600, 1200, 1600, 2000])
def test_iir_full_scale_tone_only_clips_in_start_up_transient(f_hz):
    q = quantize.iir()
    n = np.arange(4800)
    x = np.round(FS_MAX * np.sin(2 * np.pi * f_hz * n / spec.FS)).astype(np.int64)
    _, stages = iir_golden(x, q.b_int, q.a_int, return_sections=True)
    lim = max_int(spec.W_STATE_IIR)
    assert all(np.max(np.abs(s)) < lim for s in stages[:-1])
    assert np.max(np.abs(stages[-1][200:])) < lim
