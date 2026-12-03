#!/usr/bin/env python3
import numpy as np

import spec
from fixedpoint import max_int, min_int


def fir_golden(x_int, h_int, frac: int = spec.F_COEF_FIR, w_out: int = spec.W_OUT,
               w_in: int = spec.W_IN) -> np.ndarray:
    x = np.asarray(x_int, dtype=np.int64)
    h = np.asarray(h_int, dtype=np.int64)
    if x.size and (x.max() > max_int(w_in) or x.min() < min_int(w_in)):
        raise OverflowError(f"input exceeds {w_in} bits")
    worst = int(np.sum(np.abs(h))) << (w_in - 1)
    if worst.bit_length() >= 62:
        acc = np.array([sum(int(h[k]) * int(x[n - k]) for k in range(len(h)) if n - k >= 0)
                        for n in range(len(x))], dtype=object)
        y = [(int(a) + (1 << (frac - 1))) >> frac for a in acc]
        return np.clip(np.array(y, dtype=np.int64), min_int(w_out), max_int(w_out))
    acc = np.convolve(x, h)[: len(x)]
    y = (acc + (1 << (frac - 1))) >> frac
    return np.clip(y, min_int(w_out), max_int(w_out))


def main() -> None:
    import quantize
    q = quantize.fir()
    impulse = np.zeros(q.numtaps + 4, dtype=np.int64)
    impulse[0] = 1 << (spec.W_IN - 2)
    y = fir_golden(impulse, q.h_int)
    print("impulse response (0.5 FS) == h_int << (W_IN-2-F) ?",
          np.array_equal(y[: q.numtaps], q.h_int << (spec.W_IN - 2 - q.frac)))


if __name__ == "__main__":
    main()
