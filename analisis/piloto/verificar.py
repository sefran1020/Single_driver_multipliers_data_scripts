"""Netlist TSV topológica. Cada línea declara salida, operador y operandos."""
from pathlib import Path
import sys

WIDTH = 8
COUNT = 1 << (2 * WIDTH)
MASK = (1 << COUNT) - 1


def plane(values, bit):
    packed = bytearray(COUNT // 8)
    for row, value in enumerate(values):
        packed[row // 8] |= ((value >> bit) & 1) << (row % 8)
    return int.from_bytes(packed, "little")


def check(path):
    rows = range(COUNT)
    a = [i >> WIDTH for i in rows]
    b = [i & 255 for i in rows]
    product = [x * y for x, y in zip(a, b)]
    signals = {f"{name}{bit}": plane(values, bit)
               for name, values in (("a", a), ("b", b)) for bit in range(WIDTH)}
    signals.update(zero=0, one=MASK)
    for line in Path(path).read_text().splitlines():
        out, op, *args = line.split()
        assert out not in signals
        x, *rest = [signals[k] for k in args]
        if op == "BUF":
            value = x
        elif op == "NOT":
            value = MASK ^ x
        elif op == "AND":
            value = x & rest[0]
        elif op == "XOR":
            value = x ^ rest[0]
        elif op == "OR":
            value = x | rest[0]
        else:
            raise ValueError(op)
        signals[out] = value
    mismatch = 0
    for bit in range(2 * WIDTH):
        mismatch |= signals[f"p{bit}"] ^ plane(product, bit)
    if mismatch:
        first = (mismatch & -mismatch).bit_length() - 1
        return mismatch.bit_count(), a[first], b[first]
    return 0, 0, 0


if __name__ == "__main__":
    print(*check(sys.argv[1]))
