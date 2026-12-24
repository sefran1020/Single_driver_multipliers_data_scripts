"""Generador por filas y Wallace derivado del banco validado de ocho bits."""
def generate(arch, width):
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
           for i in range(width)] for j in range(width)]
    def ripple(left, right, stage):
        result, carry = [], "zero"
        for x, y in zip(left, right):
            s, carry = add3(x, y, carry, stage)
            result.append(s)
        return result

    if arch == "filas":
        acc = pp[0] + ["zero"] * width
        for j in range(1, width):
            row = ["zero"] * j + pp[j] + ["zero"] * (width - j)
            acc = ripple(acc, row, "final" if j == width-1 else "reduccion")
    elif arch == "wallace":
        cols = [[] for _ in range(2*width+1)]
        for j in range(width):
            for i in range(width):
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
        left, right = zip(*[(col + ["zero", "zero"])[:2] for col in cols[:2*width]])
        acc = ripple(left, right, "final")
    else:
        raise ValueError(arch)
    gates.extend((f"p{i}", "BUF", wire) for i, wire in enumerate(acc))
    return gates, stages



