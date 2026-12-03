#!/usr/bin/env python3
import json

import numpy as np

import quantize
import spec
from fixedpoint import to_unsigned, write_mem

HEADER = ""


def _lit(value: int, width: int) -> str:
    return f"-{width}'sd{-value}" if value < 0 else f"{width}'sd{value}"


def _flat(values, width: int) -> str:
    return "{" + ", ".join(f"{width}'h{to_unsigned(int(v), width):0{(width + 3) // 4}X}"
                           for v in reversed(list(values))) + "}"


def fir_svh(q) -> str:
    n, w = q.numtaps, q.width
    cases = "\n".join(f"      {i}: fir_coef = {_lit(int(v), w)};" for i, v in enumerate(q.h_int))
    return f"""{HEADER}`ifndef FIR_PARAMS_SVH
`define FIR_PARAMS_SVH
localparam int FIR_N_TAPS = {n};
localparam int FIR_W_IN   = {spec.W_IN};
localparam int FIR_W_COEF = {w};
localparam int FIR_F_COEF = {q.frac};
localparam int FIR_W_ACC  = {q.acc_width};
localparam int FIR_W_OUT  = {spec.W_OUT};
localparam int FIR_SYMMETRIC = {int(np.array_equal(q.h_int, q.h_int[::-1]))};

localparam logic [FIR_N_TAPS*FIR_W_COEF-1:0] FIR_COEF_FLAT =
  {_flat(q.h_int, w)};

function automatic logic signed [FIR_W_COEF-1:0] fir_coef(input int i);
  case (i)
{cases}
    default: fir_coef = '0;
  endcase
endfunction
`endif
"""


def iir_rows(q) -> list[list[int]]:
    return [[*map(int, b), *map(int, a)] for b, a in zip(q.b_int, q.a_int)]


def iir_svh(q) -> str:
    w = q.width
    rows = iir_rows(q)
    cases = "\n".join(f"      {k * 5 + j}: iir_coef = {_lit(v, w)};"
                      for k, row in enumerate(rows) for j, v in enumerate(row))
    return f"""{HEADER}`ifndef IIR_PARAMS_SVH
`define IIR_PARAMS_SVH
localparam int IIR_N_SECTIONS = {q.sections};
localparam int IIR_W_IN    = {spec.W_IN};
localparam int IIR_W_COEF  = {w};
localparam int IIR_F_COEF  = {q.frac};
localparam int IIR_GUARD   = {spec.IIR_GUARD_BITS};
localparam int IIR_W_STATE = {spec.W_STATE_IIR};
localparam int IIR_W_ACC   = {quantize.iir_acc_width(q.b_int, q.a_int)};
localparam int IIR_W_OUT   = {spec.W_OUT};

localparam logic [IIR_N_SECTIONS*5*IIR_W_COEF-1:0] IIR_COEF_FLAT =
  {_flat([v for row in rows for v in row], w)};

function automatic logic signed [IIR_W_COEF-1:0] iir_coef(input int k, input int j);
  case (k * 5 + j)
{cases}
    default: iir_coef = '0;
  endcase
endfunction
`endif
"""


def export(fq=None, iq=None, out_dir=spec.COEFF_DIR) -> dict:
    fq = fq or quantize.fir()
    iq = iq or quantize.iir()
    out_dir.mkdir(parents=True, exist_ok=True)
    write_mem(out_dir / "fir_coeffs.mem", fq.h_int, fq.width)
    (out_dir / "fir_params.svh").write_text(fir_svh(fq))
    write_mem(out_dir / "iir_coeffs.mem", [v for row in iir_rows(iq) for v in row], iq.width)
    (out_dir / "iir_params.svh").write_text(iir_svh(iq))
    info = {
        "spec": {"fs": spec.FS, "fpass": spec.FPASS, "fstop": spec.FSTOP,
                 "rp_db": spec.RP_DB, "as_db": spec.AS_DB},
        "fir": {"method": spec.FIR_METHOD, "numtaps": fq.numtaps, "width": fq.width, "frac": fq.frac,
                "acc_width": fq.acc_width, "h_float": fq.h_float.tolist(), "h_int": fq.h_int.tolist(),
                "ripple_db": fq.metrics["ripple_db"], "atten_db": fq.metrics["atten_db"]},
        "iir": {"prototype": spec.IIR_PROTOTYPE, "sections": iq.sections, "width": iq.width,
                "frac": iq.frac, "guard_bits": spec.IIR_GUARD_BITS, "state_width": spec.W_STATE_IIR,
                "acc_width": quantize.iir_acc_width(iq.b_int, iq.a_int),
                "sos_float": iq.sos_float.tolist(), "sos_scaled": iq.sos_scaled.tolist(),
                "b_int": iq.b_int.tolist(), "a_int": iq.a_int.tolist(),
                "max_pole": float(np.max(np.abs(iq.poles))),
                "ripple_db": iq.metrics["ripple_db"], "atten_db": iq.metrics["atten_db"]},
    }
    (out_dir / "coeffs.json").write_text(json.dumps(info, indent=2) + "\n")
    return info


def main() -> None:
    export()
    for f in sorted(spec.COEFF_DIR.iterdir()):
        print(f"wrote {f}")


if __name__ == "__main__":
    main()
