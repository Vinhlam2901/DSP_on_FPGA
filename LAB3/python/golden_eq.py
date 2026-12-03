"""Golden model số nguyên (khớp bit) của equalizer và sinh vector test cho RTL.

Hợp đồng fixed-point (mọi phép là số nguyên có dấu):
  accL = sum h_bass[k]  * x[n-k]        (k = 0..N-1, lịch sử ban đầu = 0)
  accH = sum h_treb[k]  * x[n-k]
  L    = (accL + 2^16) >>> 17           (làm tròn nửa lên, không bão hòa, W_BAND bit)
  H    = (accH + 2^16) >>> 17
  bass = L ; mid = H - L ; treble = x[n-D] - H
  y    = sat24((gB*bass + gM*mid + gT*treble + 2^13) >>> 14)    (gain Q4.14)
Khi cả 3 gain = 0 dB (16384) thì y[n] = x[n-D] đúng từng bit.
"""
import json
import numpy as np
import spec_eq as s


def load():
    c = json.load(open(s.OUT / "coeffs" / "coeffs.json"))
    return np.array(c["h_bass_int"], dtype=object), np.array(c["h_treble_int"], dtype=object), c


def rshift_round(v, sh):
    return (v + (1 << (sh - 1))) >> sh


def sat(v, w):
    lo, hi = -(1 << (w - 1)), (1 << (w - 1)) - 1
    return max(lo, min(hi, v))


def bands(x, hL, hH):
    x = [int(v) for v in x]
    N = len(hL); hist = [0] * N
    L, H, B, M, T = [], [], [], [], []
    hl, hh = [int(v) for v in hL], [int(v) for v in hH]
    for n, xn in enumerate(x):
        hist = [xn] + hist[:-1]
        aL = sum(a * b for a, b in zip(hl, hist))
        aH = sum(a * b for a, b in zip(hh, hist))
        l, h = rshift_round(aL, s.F_COEF), rshift_round(aH, s.F_COEF)
        L.append(l); H.append(h); B.append(l); M.append(h - l); T.append(hist[s.D] - h)
    return dict(L=L, H=H, bass=B, mid=M, treble=T)


def mix(b, gains_int):
    gB, gM, gT = gains_int
    return [sat(rshift_round(gB * x + gM * y + gT * z, s.F_GAIN), s.W_OUT)
            for x, y, z in zip(b["bass"], b["mid"], b["treble"])]


def gain_int(db, c):
    return c["gain_int"][c["gain_db"].index(db)]


def inputs():
    fs = 2**(s.W_IN - 1) - 1
    n = np.arange(4096); t = n / s.FS
    rng = np.random.default_rng(2026)
    imp = np.zeros(1024, dtype=np.int64); imp[0] = 2**22
    tones = np.round(0.3 * fs * (np.sin(2*np.pi*100*t) + np.sin(2*np.pi*1000*t) + np.sin(2*np.pi*10000*t)))
    tc = np.arange(8192) / s.FS
    k = np.log(20000 / 20)
    chirp = np.round(0.9 * fs * np.sin(2*np.pi*20*(tc[-1]/k)*(np.exp(k*tc/tc[-1]) - 1)))
    noise = rng.integers(-fs, fs + 1, 4096)
    square = np.where(np.sin(2*np.pi*1000*t + 1e-9) >= 0, fs, -fs)
    tones_low = np.round(0.06 * fs * (np.sin(2*np.pi*100*t) + np.sin(2*np.pi*1000*t) + np.sin(2*np.pi*10000*t)))
    return {"impulse": imp, "tones_100_1k_10k": tones, "tones_low_no_sat": tones_low, "chirp_20_20k": chirp,
            "noise_fullscale": noise, "square_1k_fullscale": square}


GAIN_SETS = {"g_0_0_0": (0, 0, 0), "g_p12_0_m12": (12, 0, -12),
             "g_m12_p12_m12": (-12, 12, -12), "g_m12_m12_p12": (-12, -12, 12)}


def hexw(v, w):
    return f"{int(v) & ((1 << w) - 1):0{(w + 3) // 4}X}"


def main():
    hL, hH, c = load()
    vdir = s.OUT / "vectors"; vdir.mkdir(parents=True, exist_ok=True)
    wb = c["w_band"]
    summary = []
    for name, x in inputs().items():
        x = [int(v) for v in x]
        b = bands(x, hL, hH)
        (vdir / f"{name}_x.mem").write_text("".join(hexw(v, s.W_IN) + "\n" for v in x))
        for k in ("L", "H", "bass", "mid", "treble"):
            assert all(-(1 << (wb - 1)) <= v < (1 << (wb - 1)) for v in b[k]), (name, k)
            (vdir / f"{name}_{k}.mem").write_text("".join(hexw(v, wb) + "\n" for v in b[k]))
        for gname, gdb in GAIN_SETS.items():
            y = mix(b, [gain_int(d, c) for d in gdb])
            (vdir / f"{name}_y_{gname}.mem").write_text("".join(hexw(v, s.W_OUT) + "\n" for v in y))
            if gdb == (0, 0, 0):
                ref = [0] * s.D + x[: len(x) - s.D]
                assert y == ref, f"{name}: unity-gain output is not x[n-D]"
            nsat = sum(v in (-2**(s.W_OUT - 1), 2**(s.W_OUT - 1) - 1) for v in y)
            summary.append(f"{name:22s} {gname:15s} samples={len(y):5d} at_rail={nsat}")
    (vdir / "README_vectors.txt").write_text(
        f"N={s.N_TAPS} (LPF 4 kHz: {s.N_TAPS_H} taps đệm 0) D={s.D} W_IN={s.W_IN} W_BAND={wb} W_OUT={s.W_OUT}\n"
        "Mỗi dòng một mẫu, hex bù 2. <case>_x.mem là đầu vào; L/H/bass/mid/treble rộng W_BAND bit;\n"
        "y_<gain set> rộng 24 bit. Gain set g_A_B_C = gain bass/mid/treble (p = +, m = -) dB.\n"
        "Lịch sử đường trễ ban đầu = 0 (RTL phải xóa RAM đường trễ trước mẫu đầu).\n\n" + "\n".join(summary) + "\n",
        encoding="utf-8")
    print("\n".join(summary))
    print("unity gain == x[n-D] bit-exact: OK for all cases")


if __name__ == "__main__":
    main()
