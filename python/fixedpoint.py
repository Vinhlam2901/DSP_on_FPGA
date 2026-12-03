from pathlib import Path
from typing import Iterable

import numpy as np


def min_int(width: int) -> int:
    return -(1 << (width - 1))


def max_int(width: int) -> int:
    return (1 << (width - 1)) - 1


def wrap(value: int, width: int) -> int:
    mask = (1 << width) - 1
    value &= mask
    return value - (1 << width) if value >> (width - 1) else value


def saturate(value: int, width: int) -> int:
    lo, hi = min_int(width), max_int(width)
    return lo if value < lo else hi if value > hi else value


def round_shift(value: int, shift: int) -> int:
    if shift <= 0:
        return value << (-shift)
    return (value + (1 << (shift - 1))) >> shift


def trunc_zero_shift(value: int, shift: int) -> int:
    if value >= 0:
        return value >> shift
    return -((-value) >> shift)


def to_unsigned(value: int, width: int) -> int:
    return value & ((1 << width) - 1)


def quantize(x: float, frac_bits: int, width: int) -> int:
    q = int(np.round(x * (1 << frac_bits)))
    if not min_int(width) <= q <= max_int(width):
        raise OverflowError(f"{x} does not fit Q{width - frac_bits}.{frac_bits}")
    return q


def write_mem(path: Path, values: Iterable[int], width: int) -> None:
    digits = (width + 3) // 4
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for v in values:
        v = int(v)
        if not min_int(width) <= v <= max_int(width):
            raise OverflowError(f"value {v} does not fit {width} bits")
        lines.append(f"{to_unsigned(v, width):0{digits}X}")
    path.write_text("\n".join(lines) + "\n")


def read_mem(path: Path, width: int) -> list[int]:
    values = []
    for raw in Path(path).read_text().splitlines():
        line = raw.split("//", 1)[0].strip()
        if not line or line.startswith("@"):
            continue
        if any(c in line.lower() for c in "xz"):
            raise ValueError(f"{path}: unknown value '{line}' (X/Z from simulation?)")
        values.append(wrap(int(line, 16), width))
    return values
