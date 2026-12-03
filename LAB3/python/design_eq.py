"""Thiết kế 2 LPF, lượng tử Q1.17, xuất hệ số, tham số RTL, bảng gain và hình."""
import json, sys
import numpy as np
from scipy import signal
import spec_eq as s



def design_lpf(edges, n=s.N_TAPS):
    """remez trọng số đều, n taps, đệm 0 hai bên cho đủ N_TAPS (tâm vẫn ở tap D)."""
    short = signal.remez(n, [0, edges[0], edges[1], s.FS / 2], [1, 0], fs=s.FS, maxiter=500)
    h = np.zeros(s.N_TAPS); k = (n - 1) // 2; h[s.D - k:s.D + k + 1] = short
    q = np.round(h * 2**s.F_COEF).astype(np.int64)
    assert np.array_equal(q, q[::-1]) and abs(q).max() < 2**(s.W_COEF - 1)
    return h, q


def bits_signed(m):
    return int(m).bit_length() + 1


def widths(qL, qH):
    xmax = 2**(s.W_IN - 1)
    acc = max(np.abs(qL).sum(), np.abs(qH).sum()) * xmax
    w_acc = bits_signed(acc)
    d = np.zeros(s.N_TAPS, np.int64); d[s.D] = 2**s.F_COEF
    band = max(np.abs(qL).sum(), np.abs(qH).sum(), np.abs(qH - qL).sum(), np.abs(d - qH).sum())
    w_band = bits_signed(band * xmax // 2**s.F_COEF + 2)
    return w_acc, w_band


def gain_lut():
    dbs = np.arange(s.GAIN_DB_MIN, s.GAIN_DB_MAX + 1)
    g = np.round(10 ** (dbs / 20) * 2**s.F_GAIN).astype(np.int64)
    assert g.max() < 2**(s.W_GAIN - 1)
    return dbs, g


def hexw(v, w):
    return f"{int(v) & ((1 << w) - 1):0{(w + 3) // 4}X}"


def response(qL, qH, W):
    L = signal.freqz(qL / 2**s.F_COEF, worN=W, fs=s.FS)[1]
    H = signal.freqz(qH / 2**s.F_COEF, worN=W, fs=s.FS)[1]
    z = np.exp(-2j * np.pi * W / s.FS * s.D)
    return L, H - L, z - H


def metrics(qL, qH):
    W = np.geomspace(10, 23_999, 20_000)
    B, M, T = response(qL, qH, W)
    dB = lambda x: 20 * np.log10(np.maximum(abs(x), 1e-12))
    at = lambda X, f: float(dB(X[np.argmin(abs(W - f))]))
    def cross(a, b, fc):
        m = (W > fc / 2) & (W < 2 * fc); d = dB(a[m]) - dB(b[m])
        return float(W[m][np.where(np.diff(np.sign(d)))[0][0]])
    return {
        "cross_bass_mid_hz": cross(B, M, s.F_BASS),
        "cross_mid_treble_hz": cross(M, T, s.F_TREBLE),
        "bass_at_500hz_db": at(B, 500), "mid_at_125hz_db": at(M, 125),
        "mid_at_8khz_db": at(M, 8000), "treble_at_2khz_db": at(T, 2000),
        "bass_stop_max_db": float(dB(B[W >= s.EDGES_L[1]]).max()),
        "sum_unity_max_dev_db": float(np.max(abs(dB(B + M + T)))),
        "latency_ms": s.D / s.FS * 1e3,
    }


def write_svh(path, qL, qH, w_acc, w_band, m):
    def flat(q):
        return ", ".join(f"{s.W_COEF}'h{hexw(v, s.W_COEF)}" for v in q[::-1][: s.N_UNIQUE][::-1])
    lines = [
        "// Sinh tự động bởi design_eq.py - không sửa tay.",
        "`ifndef EQ_PARAMS_SVH", "`define EQ_PARAMS_SVH",
        f"// LPF {s.F_BASS} Hz: remez trọng số đều, dải chuyển {s.EDGES_L[0]}-{s.EDGES_L[1]} Hz",
        f"// LPF {s.F_TREBLE} Hz: remez trọng số đều, {s.N_TAPS_H} taps đệm 0 tới {s.N_TAPS}, dải chuyển {s.EDGES_H[0]}-{s.EDGES_H[1]} Hz",
        f"// Giao -6 dB: {m['cross_bass_mid_hz']:.0f} Hz / {m['cross_mid_treble_hz']:.0f} Hz",
        f"localparam int EQ_N_TAPS   = {s.N_TAPS};  // độ dài đường trễ và LPF {s.F_BASS} Hz",
        f"localparam int EQ_N_TAPS_TREBLE = {s.N_TAPS_H};  // LPF {s.F_TREBLE} Hz thật sự, đã đệm 0 cho đủ EQ_N_TAPS",
        f"localparam int EQ_TREBLE_FIRST  = {s.H_FIRST};  // h_treble[k] = 0 với k < EQ_TREBLE_FIRST",
        f"localparam int EQ_N_UNIQUE = {s.N_UNIQUE};  // h[0..N_UNIQUE-1], h[N_UNIQUE-1] là tap giữa",
        f"localparam int EQ_D        = {s.D};  // trễ nhóm = tap giữa",
        f"localparam int EQ_W_IN     = {s.W_IN};",
        f"localparam int EQ_W_COEF   = {s.W_COEF};",
        f"localparam int EQ_F_COEF   = {s.F_COEF};",
        f"localparam int EQ_W_ACC    = {w_acc};",
        f"localparam int EQ_W_BAND   = {w_band};",
        f"localparam int EQ_W_GAIN   = {s.W_GAIN};",
        f"localparam int EQ_F_GAIN   = {s.F_GAIN};",
        f"localparam int EQ_W_OUT    = {s.W_OUT};",
        "",
        "// Nửa đầu đối xứng, h[0] ở LSB.",
        f"localparam logic [EQ_N_UNIQUE*EQ_W_COEF-1:0] EQ_LPF_BASS_FLAT =\n  {{{flat(qL)}}};",
        f"localparam logic [EQ_N_UNIQUE*EQ_W_COEF-1:0] EQ_LPF_TREBLE_FLAT =\n  {{{flat(qH)}}};",
        "`endif", "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def plot(qL, qH, figdir):
    import plotstyle, matplotlib.pyplot as plt
    W = np.geomspace(20, 20_000, 4000)
    B, M, T = response(qL, qH, W)
    dB = lambda x: 20 * np.log10(np.maximum(abs(x), 1e-12))
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.3))
    for i, (X, lab) in enumerate(((B, "Bass = L"), (M, "Mid = H − L"), (T, f"Treble = x[n−{s.D}] − H"))):
        ax[0].semilogx(W, dB(X), color=plotstyle.SERIES[i], label=lab)
    ax[0].set_ylim(-80, 5); ax[0].set_title(f"(a) đáp ứng 3 band, N = {s.N_TAPS} / {s.N_TAPS_H}, Q1.17", loc="left")
    for i, g in enumerate(((12, 0, -12), (-12, 12, -12), (-12, -12, 12))):
        G = sum(10 ** (gi / 20) * X for gi, X in zip(g, (B, M, T)))
        ax[1].semilogx(W, dB(G), color=plotstyle.SERIES[i], label=f"gain {g[0]:+d} / {g[1]:+d} / {g[2]:+d} dB".replace("-", "−"))
    ax[1].set_ylim(-16, 16); ax[1].set_title("(b) đáp ứng tổng theo gain", loc="left")
    for a in ax:
        a.set_xlabel("tần số (Hz)"); a.set_xlim(20, 20_000)
        a.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False)
    ax[0].set_ylabel("|H| (dB)")
    plotstyle.save(fig, figdir / "eq_response.png")


def main():
    out = s.OUT
    (out / "coeffs").mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    hL, qL = design_lpf(s.EDGES_L)
    hH, qH = design_lpf(s.EDGES_H, s.N_TAPS_H)
    w_acc, w_band = widths(qL, qH)
    m = metrics(qL, qH)
    dbs, g = gain_lut()
    c = out / "coeffs"
    for name, q in (("lpf_bass_250", qL), ("lpf_treble_4k", qH)):
        (c / f"{name}_full.mem").write_text("".join(hexw(v, s.W_COEF) + "\n" for v in q))
        (c / f"{name}_half.mem").write_text("".join(hexw(v, s.W_COEF) + "\n" for v in q[: s.N_UNIQUE]))
    (c / "gain_lut_q4_14.mem").write_text("".join(hexw(v, s.W_GAIN) + "\n" for v in g))
    write_svh(c / "eq_params.svh", qL, qH, w_acc, w_band, m)
    json.dump({
        "fs": s.FS, "n_taps": s.N_TAPS, "n_taps_treble": s.N_TAPS_H, "treble_first": s.H_FIRST, "n_unique": s.N_UNIQUE, "d": s.D,
        "edges_bass_hz": s.EDGES_L, "edges_treble_hz": s.EDGES_H,
        "w_in": s.W_IN, "w_coef": s.W_COEF, "f_coef": s.F_COEF, "w_acc": w_acc, "w_band": w_band,
        "w_gain": s.W_GAIN, "f_gain": s.F_GAIN, "w_out": s.W_OUT,
        "gain_db": dbs.tolist(), "gain_int": g.tolist(),
        "h_bass_int": qL.tolist(), "h_treble_int": qH.tolist(),
        "h_bass_float": hL.tolist(), "h_treble_float": hH.tolist(), "metrics": m,
    }, open(c / "coeffs.json", "w"), indent=1, ensure_ascii=False)
    plot(qL, qH, out / "figures")
    print(f"N={s.N_TAPS} N_H={s.N_TAPS_H} first={s.H_FIRST} unique={s.N_UNIQUE} D={s.D} W_ACC={w_acc} W_BAND={w_band}")
    for k, v in m.items():
        print(f"  {k:24s} {v:.2f}")
    return qL, qH, w_acc, w_band


if __name__ == "__main__":
    main()
