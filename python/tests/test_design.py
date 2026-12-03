import numpy as np

import design_fir
import design_iir
import quantize
import spec
from fixedpoint import max_int, min_int


def test_spec_consistency():
    assert spec.FS == 48_000
    assert spec.FCLK // spec.FS == spec.CLKS_PER_SAMPLE
    assert 0 < spec.FPASS < spec.FSTOP < spec.FS / 2
    assert spec.W_STATE_IIR <= 27, "IIR multiplier input must fit a 27x27 DSP"


def test_fir_float_meets_spec_and_is_linear_phase():
    d = design_fir.design()
    assert d.numtaps == (spec.FIR_NUMTAPS or d.min_numtaps)
    assert d.metrics["ripple_db"] <= spec.RP_DB
    assert d.metrics["atten_db"] >= spec.AS_DB
    assert d.metrics["pass_max_db"] <= 1e-9
    np.testing.assert_allclose(d.h, d.h[::-1], atol=1e-12)


def test_fir_minimum_is_really_minimal():
    d = design_fir.search(spec.FIR_METHOD)
    shorter = design_fir.remez_design(d.numtaps - 2)
    assert not design_fir.meets_spec(design_fir.measure(shorter))
    assert design_fir.design().numtaps >= d.numtaps


def test_fir_quantised():
    q = quantize.fir()
    assert np.array_equal(q.h_int, q.h_int[::-1])
    assert q.h_int.max() <= max_int(q.width) and q.h_int.min() >= min_int(q.width)
    assert q.metrics["atten_db"] >= spec.AS_DB
    assert q.metrics["ripple_db"] <= spec.RP_DB
    worst = int(np.sum(np.abs(q.h_int))) << (spec.W_IN - 1)
    assert worst < 2 ** (q.acc_width - 1)


def test_iir_float_meets_spec_and_is_stable():
    d = design_iir.design()
    assert d.metrics["ripple_db"] <= spec.RP_DB + 1e-6
    assert d.metrics["atten_db"] >= spec.AS_DB - 1e-6
    assert np.max(np.abs(design_iir.poles(d.sos))) < 1


def test_iir_quantised_stable_scaled_and_in_spec():
    q = quantize.iir()
    assert not q.notes, q.notes
    assert np.max(np.abs(q.poles)) < 1
    assert np.all(q.section_peak <= 1.0 + 1e-3)
    assert q.metrics["atten_db"] >= spec.AS_DB
    assert q.metrics["ripple_db"] <= spec.RP_DB + 1e-3
    for arr in (q.b_int, q.a_int):
        assert arr.max() <= max_int(q.width) and arr.min() >= min_int(q.width)
