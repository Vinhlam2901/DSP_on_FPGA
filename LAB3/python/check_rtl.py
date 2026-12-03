"""So sánh output RTL với golden.

RTL ghi mỗi dòng một số nguyên thập phân (hoặc hex với --hex) theo thứ tự mẫu, ví dụ:
  python check_rtl.py ../handover/vectors/tones_100_1k_10k_y_g_p12_0_m12.mem rtl_y.txt
Tùy chọn --width W (mặc định suy từ tên file), --skip K bỏ K mẫu đầu.
"""
import argparse, json
import spec_eq as s


def read(path, width, is_hex):
    vals = []
    for line in open(path):
        t = line.strip()
        if not t or t.startswith("//"):
            continue
        v = int(t, 16) if is_hex else int(t)
        if is_hex and v >= 1 << (width - 1):
            v -= 1 << width
        vals.append(v)
    return vals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("golden"); ap.add_argument("rtl")
    ap.add_argument("--hex", action="store_true"); ap.add_argument("--width", type=int)
    ap.add_argument("--skip", type=int, default=0)
    a = ap.parse_args()
    wb = json.load(open(s.OUT / "coeffs" / "coeffs.json"))["w_band"]
    w = a.width or (s.W_OUT if "_y_" in a.golden or a.golden.endswith("_x.mem") else wb)
    g = read(a.golden, w, True)[a.skip:]
    r = read(a.rtl, w, a.hex)[a.skip:]
    n = min(len(g), len(r))
    bad = [i for i in range(n) if g[i] != r[i]]
    print(f"compared {n} samples (golden {len(g)}, rtl {len(r)}), mismatches {len(bad)}")
    for i in bad[:10]:
        print(f"  n={i + a.skip}: golden {g[i]} rtl {r[i]}")
    raise SystemExit(1 if bad or n == 0 else 0)


if __name__ == "__main__":
    main()
