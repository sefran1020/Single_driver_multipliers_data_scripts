"""Generación determinista del banco de calibración de ocho bits."""
import random


def generate(arch):
    gates, stages = [], {}
    def gate(op, *args, stage):
        name = f"n{len(gates):04}"
        gates.append((name, op, *args))
        stages[name] = stage
        return name

    def add3(x, y, z, stage):
        def op(kind, u, v):
            return gate(kind, u, v, stage=stage)
        t = op("XOR", x, y)
        return op("XOR", t, z), op("OR", op("AND", x, y), op("AND", t, z))

    pp = [[gate("AND", f"a{i}", f"b{j}", stage="producto")
           for i in range(8)] for j in range(8)]
    def ripple(left, right, stage):
        result, carry = [], "zero"
        for x, y in zip(left, right):
            s, carry = add3(x, y, carry, stage)
            result.append(s)
        return result

    if arch == "filas":
        acc = pp[0] + ["zero"] * 8
        for j in range(1, 8):
            row = ["zero"] * j + pp[j] + ["zero"] * (8 - j)
            acc = ripple(acc, row, "final" if j == 7 else "reduccion")
    elif arch == "wallace":
        cols = [[] for _ in range(17)]
        for j in range(8):
            for i in range(8):
                cols[i + j].append(pp[j][i])
        while max(map(len, cols)) > 2:
            nxt = [[] for _ in cols]
            for k, col in enumerate(cols):
                while len(col) >= 3:
                    s, c = add3(col.pop(), col.pop(), col.pop(), "reduccion")
                    nxt[k].append(s)
                    nxt[k+1].append(c)
                nxt[k].extend(col)
            cols = nxt
        left, right = zip(*[(col + ["zero", "zero"])[:2] for col in cols[:16]])
        acc = ripple(left, right, "final")
    else:
        raise ValueError(arch)
    gates.extend((f"p{i}", "BUF", wire) for i, wire in enumerate(acc))
    return gates, stages


def draw_cases(gates, stages, seed):
    rng = random.Random(seed)
    for stage in ("producto", "reduccion", "final"):
        # Sustituciones binarias con dos entradas distintas de las constantes.
        pool = [i for i, (name, op, *args) in enumerate(gates)
                if stages.get(name) == stage and op in ("AND", "XOR", "OR")
                and "zero" not in args and len(set(args)) == 2]
        i = rng.choice(pool)
        bad = gates.copy()
        name, op, *args = gates[i]
        bad[i] = (name, {"AND":"XOR", "XOR":"OR", "OR":"AND"}[op], *args)
        # Ventana estructural con tres sospechosos contiguos y orden estable.
        start = max(0, min(i - rng.randrange(3), len(gates) - 3))
        yield stage, bad, i, [g[0] for g in gates[start:start+3]]
