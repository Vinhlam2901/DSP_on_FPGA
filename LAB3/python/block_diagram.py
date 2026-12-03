
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import plotstyle
import spec_eq as s

BOX = "#eef3fb"; EDGE = "#2a78d6"; TXT = "#0b0b0b"


def box(ax, x, y, w, h, text, fc=BOX):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=EDGE, lw=1.2))
    ax.text(x, y, text, ha="center", va="center", fontsize=9, color=TXT)


def arrow(ax, x0, y0, x1, y1):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", color="#52514e", lw=1))


def main():
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.set_xlim(0, 10); ax.set_ylim(0, 5.6); ax.axis("off")
    box(ax, 1.0, 4.9, 1.6, 0.6, "Audio vào x[n]\n24 bit")
    box(ax, 3.4, 4.9, 2.6, 0.6, f"Đường trễ chung (RAM vòng)\n{s.N_TAPS} mẫu × 24 bit")
    arrow(ax, 1.8, 4.9, 2.1, 4.9)
    box(ax, 1.9, 3.6, 2.3, 0.85, f"FIR1 folded: LPF {s.F_BASS} Hz\n{s.N_TAPS} taps\n1 DSP")
    box(ax, 4.6, 3.6, 2.3, 0.85, f"FIR2 folded: LPF {s.F_TREBLE // 1000} kHz\n{s.N_TAPS_H} taps, đệm 0 tới {s.N_TAPS}\n1 DSP")
    box(ax, 7.4, 3.6, 2.2, 0.85, f"Tap giữa x[n−{s.D}]\n(trễ D = {s.D} mẫu)")
    for x in (1.9, 4.6):
        arrow(ax, 3.4 if x == 1.9 else 3.6, 4.6, x, 4.03)
    arrow(ax, 4.7, 4.75, 7.4, 4.03)
    box(ax, 1.9, 2.35, 2.0, 0.6, "Bass = L")
    box(ax, 4.6, 2.35, 2.0, 0.6, "Mid = H − L")
    box(ax, 7.4, 2.35, 2.4, 0.6, f"Treble = x[n−{s.D}] − H")
    arrow(ax, 1.9, 3.17, 1.9, 2.65); arrow(ax, 4.6, 3.17, 4.6, 2.65); arrow(ax, 7.4, 3.17, 7.4, 2.65)
    arrow(ax, 3.05, 3.4, 4.0, 2.65)   # L -> Mid
    arrow(ax, 5.75, 3.4, 6.6, 2.65)   # H -> Treble
    for x, n in ((1.9, "gain Bass"), (4.6, "gain Mid"), (7.4, "gain Treble")):
        box(ax, x, 1.35, 1.8, 0.55, f"× {n}\n(Q4.14)", fc="#fdf0e9")
        arrow(ax, x, 2.05, x, 1.63)
    box(ax, 4.6, 0.45, 3.0, 0.55, "Cộng + bão hòa 24 bit → y[n]", fc="#e8f6f0")
    arrow(ax, 1.9, 1.07, 3.3, 0.6); arrow(ax, 4.6, 1.07, 4.6, 0.73); arrow(ax, 7.4, 1.07, 5.9, 0.6)
    plotstyle.save(fig, s.OUT / "figures" / "eq_block_diagram.png")


if __name__ == "__main__":
    main()
