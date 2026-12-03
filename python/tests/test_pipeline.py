import json
import shutil
import subprocess

import numpy as np
import pytest

import compare_rtl
import export_coeffs
import folding
import gen_vectors
import quantize
import spec
from fixedpoint import read_mem, write_mem


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    out = tmp_path_factory.mktemp("coeffs")
    export_coeffs.export(out_dir=out)
    return out


def test_mem_roundtrip(tmp_path):
    vals = [0, 1, -1, 2**23 - 1, -(2**23), 12345, -54321]
    write_mem(tmp_path / "x.mem", vals, 24)
    assert read_mem(tmp_path / "x.mem", 24) == vals
    with pytest.raises(OverflowError):
        write_mem(tmp_path / "y.mem", [2**23], 24)


def test_coefficient_files_roundtrip(exported):
    fq, iq = quantize.fir(), quantize.iir()
    assert read_mem(exported / "fir_coeffs.mem", fq.width) == fq.h_int.tolist()
    flat = [int(v) for row in zip(iq.b_int, iq.a_int) for part in row for v in part]
    assert read_mem(exported / "iir_coeffs.mem", iq.width) == flat
    info = json.loads((exported / "coeffs.json").read_text())
    assert info["fir"]["h_int"] == fq.h_int.tolist()


@pytest.mark.rtl
def test_svh_headers_compile_and_match(exported, tmp_path):
    if shutil.which("iverilog") is None:
        pytest.skip("iverilog not installed")
    fq, iq = quantize.fir(), quantize.iir()
    tb = tmp_path / "tb.sv"
    tb.write_text(f"""
module tb;
  `include "{exported / 'fir_params.svh'}"
  `include "{exported / 'iir_params.svh'}"
  initial begin
    for (int i = 0; i < FIR_N_TAPS; i++)
      $display("F %0d %0d", fir_coef(i), $signed(FIR_COEF_FLAT[i*FIR_W_COEF +: FIR_W_COEF]));
    for (int k = 0; k < IIR_N_SECTIONS; k++)
      for (int j = 0; j < 5; j++)
        $display("I %0d %0d", iir_coef(k, j), $signed(IIR_COEF_FLAT[(k*5+j)*IIR_W_COEF +: IIR_W_COEF]));
  end
endmodule
""")
    subprocess.run(["iverilog", "-g2012", "-o", str(tmp_path / "tb.vvp"), str(tb)],
                   check=True, capture_output=True, text=True)
    out = subprocess.run(["vvp", "-n", str(tmp_path / "tb.vvp")], check=True,
                         capture_output=True, text=True).stdout.split("\n")
    fir_vals = [tuple(map(int, l.split()[1:])) for l in out if l.startswith("F ")]
    iir_vals = [tuple(map(int, l.split()[1:])) for l in out if l.startswith("I ")]
    assert [a for a, b in fir_vals] == [b for a, b in fir_vals] == fq.h_int.tolist()
    flat = [int(v) for row in zip(iq.b_int, iq.a_int) for part in row for v in part]
    assert [a for a, b in iir_vals] == [b for a, b in iir_vals] == flat


@pytest.fixture(scope="module")
def vectors(tmp_path_factory):
    out = tmp_path_factory.mktemp("vectors")
    return out, gen_vectors.build(out, seconds=0.2)


def test_manifest_lists_existing_files_of_right_length(vectors):
    out, manifest = vectors
    names = {v["name"] for v in manifest["vectors"]}
    assert {"impulse", "random_fs", "worst_case", "sine1k_sine10k", "sine1k_lfsr", "audio"} <= names
    for v in manifest["vectors"]:
        for key in ("in", "fir_exp", "iir_exp") + (("clean",) if v["clean"] else ()):
            assert len(read_mem(out / v[key], spec.W_IN)) == v["n"]
    assert (out / "audio" / "audio_noisy.wav").exists()


def test_worst_case_vector_hits_both_rails(vectors):
    out, _ = vectors
    y = read_mem(out / "worst_case_fir_exp.mem", spec.W_OUT)
    assert max(y) == 2**23 - 1 and min(y) == -(2**23)


def test_compare_detects_latency_and_single_bit_error():
    exp = np.random.default_rng(3).integers(-1000, 1000, 500)
    assert compare_rtl.align(exp, exp).status == "PASS"
    c = compare_rtl.align(exp, np.concatenate([[0, 0, 0], exp]))
    assert c.status == "PASS" and c.latency == 3
    bad = np.concatenate([[0, 0, 0], exp])
    bad[3 + 123] ^= 1
    c = compare_rtl.align(exp, bad)
    assert c.status == "FAIL" and c.latency == 3 and c.mismatches == 1 and c.first_mismatch == 123
    assert compare_rtl.align(exp, exp[:400]).status == "INCOMPLETE"


def test_compare_self_test_passes(vectors):
    out, _ = vectors
    assert compare_rtl.self_test(out) == 0


def test_folding_rows():
    rows = folding.fir_rows(21, spec.FCLK)
    one_mac = next(r for r in rows if r.F == 21)
    assert one_mac.mults == 1 and one_mac.feasible
    assert next(r for r in rows if r.F == 1).mults == 21
    big = folding.fir_rows(300, spec.FCLK)
    assert not next(r for r in big if r.F == 300).feasible
    assert folding.folded_delay(21, 0, 1, 0, 1) == 0


@pytest.fixture(scope="module")
def quality(vectors):
    import waveform_quality as wq
    out, manifest = vectors
    fq, iq = quantize.fir(), quantize.iir()
    fid = {v["name"]: wq.fidelity(v, fq, iq, out) for v in manifest["vectors"] if v["clean"]}
    return fid, wq.headroom(manifest, fq, iq, out)


def test_in_band_sine_is_undistorted_after_delay_compensation(quality):
    fid, _ = quality
    floor = 20 * np.log10(1 / (1 - 10 ** (-spec.RP_DB / 20)))
    for filt in ("fir", "iir"):
        assert fid["sine1k_sine10k"][filt]["sdr_shape_db"] > floor
        assert fid["sine1k_sine10k"][filt]["snr_total_db"] > floor
    assert fid["sine1k_sine10k"]["fir"]["delay"] == (quantize.fir().numtaps - 1) / 2
    assert fid["square1k_lfsr"]["iir"]["sdr_shape_db"] < fid["square1k_lfsr"]["fir"]["sdr_shape_db"] < 20


def test_fir_iir_tradeoff_on_demo_audio(quality):
    fid, _ = quality
    hf = fid["audio_hf"]
    for filt in ("fir", "iir"):
        assert hf[filt]["snr_total_db"] > hf["snr_in_db"] + 10
    assert hf["iir"]["snr_noise_db"] > hf["fir"]["snr_noise_db"] > 60
    assert hf["iir"]["sdr_shape_db"] < hf["fir"]["sdr_shape_db"]


def test_noise_metric_matches_compare_rtl(vectors, quality):
    out, manifest = vectors
    fid, _ = quality
    entry = next(v for v in manifest["vectors"] if v["name"] == "audio_hf")
    for filt in ("fir", "iir"):
        y = np.array(read_mem(out / entry[f"{filt}_exp"], spec.W_OUT), dtype=np.int64)
        q = compare_rtl.quality(entry, filt, y, out)
        assert abs(q["snr_out_db"] - fid["audio_hf"][filt]["snr_noise_db"]) < 1e-9


def test_fixed_point_headroom(quality):
    _, head = quality
    assert head["fir_acc_bound"] < head["fir_acc_limit"]
    assert head["fir_acc_max"] <= head["fir_acc_bound"]
    assert np.all(head["iir_sec_sat_real"][:-1] == 0)
    assert "square_fs" in head["iir_inner_sat"]


def test_full_scale_square_saturates_output(vectors):
    out, manifest = vectors
    v = next(v for v in manifest["vectors"] if v["name"] == "square_fs")
    assert v["fir_saturated"] > 0 and v["iir_saturated"] > 0
