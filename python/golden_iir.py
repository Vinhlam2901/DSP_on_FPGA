#!/usr/bin/env python3
import numpy as np

import spec
from fixedpoint import max_int, min_int, round_shift, saturate, trunc_zero_shift


def iir_golden(x_int, b_int, a_int, frac: int = spec.F_COEF_IIR,
               guard: int = spec.IIR_GUARD_BITS, w_state: int = spec.W_STATE_IIR,
               w_out: int = spec.W_OUT, w_in: int = spec.W_IN, return_sections: bool = False):
    x = [int(v) for v in np.asarray(x_int, dtype=np.int64)]
    if x and (max(x) > max_int(w_in) or min(x) < min_int(w_in)):
        raise OverflowError(f"input exceeds {w_in} bits")
    lo, hi = min_int(w_state), max_int(w_state)
    stage_outputs = []
    u = [v << guard for v in x]
    for (b0, b1, b2), (a1, a2) in zip(np.asarray(b_int).tolist(), np.asarray(a_int).tolist()):
        u1 = u2 = y1 = y2 = 0
        y = []
        for un in u:
            acc = b0 * un + b1 * u1 + b2 * u2 - a1 * y1 - a2 * y2
            yn = trunc_zero_shift(acc, frac)
            yn = lo if yn < lo else hi if yn > hi else yn
            y.append(yn)
            u2, u1, y2, y1 = u1, un, y1, yn
        stage_outputs.append(np.array(y, dtype=np.int64))
        u = y
    out = np.array([saturate(round_shift(v, guard), w_out) for v in u], dtype=np.int64)
    return (out, stage_outputs) if return_sections else out


def zero_input_tail(b_int, a_int, n: int = 20000) -> np.ndarray:
    x = np.zeros(n, dtype=np.int64)
    x[0] = max_int(spec.W_IN)
    return iir_golden(x, b_int, a_int)


def main() -> None:
    import quantize
    q = quantize.iir()
    tail = zero_input_tail(q.b_int, q.a_int)
    nz = np.flatnonzero(tail)
    print(f"impulse response: last non-zero output at n = {nz[-1] if nz.size else 0}; "
          f"tail (last 1000) max |y| = {np.max(np.abs(tail[-1000:]))} LSB")


if __name__ == "__main__":
    main()
