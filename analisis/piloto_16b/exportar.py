"""Conversión combinacional TSV a AIGER ASCII sin sustitución de sumadores."""
from pathlib import Path

def export(net, path, width):
    inputs = [f"{p}{i}" for i in range(width) for p in ("a","b")]
    outputs = [f"p{i}" for i in range(2*width)]
    count = len(inputs)
    wires = {k:2*i for i,k in enumerate(inputs,1)}
    wires.update(zero=0, one=1)
    nodes = {}
    cached = {}

    def both(x,y):
        if x == y or y == 1:
            return x
        if x == 1:
            return y
        if x == 0 or y == 0 or x == (y ^ 1):
            return 0
        pair = tuple(sorted((x,y), reverse=True))
        if pair not in cached:
            lit = 2*(count+1+len(nodes))
            cached[pair] = lit
            nodes[lit] = pair
        return cached[pair]

    for line in Path(net).read_text().splitlines():
        out,op,*args = line.split()
        arity = {"BUF":1,"NOT":1,"AND":2,"OR":2,"XOR":2}[op]
        if out in wires or len(args) != arity:
            raise ValueError(line)
        x,y = wires[args[0]],wires[args[-1]]
        if op == "BUF":
            lit = x
        elif op == "NOT":
            lit = x ^ 1
        elif op == "AND":
            lit = both(x,y)
        elif op == "OR":
            lit = both(x^1,y^1)^1
        else:
            lit = both(both(x,y)^1,both(x^1,y^1)^1)
        wires[out] = lit

    outputs = [wires[key] for key in outputs]
    live = set()
    pending = outputs.copy()
    while pending:
        lit = pending.pop() & ~1
        if lit in nodes and lit not in live:
            live.add(lit)
            pending.extend(nodes[lit])
    renumber = {2*i:2*i for i in range(count+1)}
    def remap(lit):
        return renumber[lit & ~1] ^ (lit & 1)
    ands = []
    for new,old in enumerate(sorted(live),count+1):
        renumber[old] = 2*new
        ands.append(" ".join(map(str,[2*new,*map(remap,nodes[old])])))
    lines = [f"aag {count+len(ands)} {count} 0 {count} {len(ands)}",
             *(str(i) for i in range(2,2*count+1,2)), *(str(remap(l)) for l in outputs),*ands]
    path.write_bytes(("\n".join(lines)+"\n").encode("ascii"))
