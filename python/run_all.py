#!/usr/bin/env python3
import argparse
import sys
import time
from pathlib import Path

import analyze_spectrum
import compare_rtl
import design_fir
import design_iir
import export_coeffs
import folding
import gen_vectors
import golden_fir
import golden_iir
import lab1_model
import quantize
import spec
import waveform_quality


def step(title, fn, *args):
    print(f"\n=== {title} " + "=" * max(0, 60 - len(title)))
    t0 = time.time()
    result = fn(*args)
    print(f"--- {title}: {time.time() - t0:.1f} s")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the whole pre-RTL pipeline in order; stop at the first failing step.")
    ap.add_argument("--wav", type=Path)
    ap.add_argument("--seconds", type=float, default=1.0)
    args = ap.parse_args()
    sys.argv = sys.argv[:1]

    step("spec", lambda: print(spec.summary()))
    step("Lab 1 model", lab1_model.main)
    step("spectrum analysis", analyze_spectrum.main)
    step("FIR design", design_fir.main)
    step("IIR design", design_iir.main)
    fq, iq = step("quantisation", quantize.main)
    if iq.notes:
        print("IIR quantisation problems:", iq.notes)
        return 1
    step("golden FIR", golden_fir.main)
    step("golden IIR", golden_iir.main)
    step("export coefficients", export_coeffs.main)
    step("test vectors", gen_vectors.build, spec.VECTOR_DIR, args.wav, args.seconds)
    step("waveform quality / headroom", waveform_quality.main)
    step("folding table", folding.main)
    rc = step("compare_rtl self-test", compare_rtl.self_test, spec.VECTOR_DIR)
    print("\nOK" if rc == 0 else "\nSELF-TEST FAILED")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
