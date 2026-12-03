
from pathlib import Path

FS = 48_000
FCLK = 12_288_000
CLKS_PER_SAMPLE = 256

F_BASS = 250          # Hz, điểm giao Bass/Mid (-6 dB)
F_TREBLE = 4_000      # Hz, điểm giao Mid/Treble (-6 dB)
EDGES_L = (125, 375)  # Hz, dải chuyển LPF 250 Hz (đối xứng quanh 250)
EDGES_H = (2500, 5500)  # Hz, dải chuyển LPF 4 kHz: rộng tương đương bass tính theo quãng tám

N_TAPS_H = 49                    # LPF 4 kHz chỉ cần 49 taps; đệm 0 hai bên cho đủ N_TAPS

N_TAPS = 503                     # lẻ -> Type I, D nguyên
N_UNIQUE = (N_TAPS + 1) // 2     # 252 MAC/mẫu (đối xứng), dư 4 chu kỳ trong 256
D = (N_TAPS - 1) // 2            # 251 mẫu
H_FIRST = D - (N_TAPS_H - 1) // 2  # tap khác 0 đầu tiên của LPF 4 kHz (227)

W_IN = 24
W_OUT = 24
W_COEF = 18
F_COEF = 17                      # Q1.17
W_GAIN = 18
F_GAIN = 14                      # Q4.14, gain tối đa +12 dB = 3.98
GAIN_DB_MIN, GAIN_DB_MAX = -12, 12

ROOT = Path(__file__).resolve().parent.parent
COEFF_DIR = ROOT / "00_src" / "coeffs"
VECTOR_DIR = ROOT / "01_tb" / "vectors"
OUT = ROOT / "python" / "output"
