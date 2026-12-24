"""Exact single-site feasibility on the four supplied signals, for all 8-bit inputs."""
import csv
import hashlib
from collections import Counter

from replay_proposals import DATA, OPS


def truth_column(values):
    packed = bytearray(8192)
    for i, v in enumerate(values):
        packed[i >> 3] |= v << (i & 7)
    return int.from_bytes(packed, "little")


def simulate(gates, inputs, site, force):
    wires = inputs.copy()
    for name, op, *pins in gates:
        if name == site:
            wires[name] = force
        elif op == "NOT":
            wires[name] = inputs["one"] ^ wires[pins[0]]
        elif op == "BUF":
            wires[name] = wires[pins[0]]
        else:
            wires[name] = OPS[op](wires[pins[0]], wires[pins[1]])
    return wires


def feasibilities(gates, inputs, target, site, signals):
    allowed = []
    for forced in (0, inputs["one"]):
        wires = simulate(gates, inputs, site, forced)
        match = inputs["one"]
        for k, col in enumerate(target):
            match &= ~(col ^ wires[f"p{k}"])
        allowed.append(match)
    if allowed[0] | allowed[1] != inputs["one"]:
        return False, False, False
    # One feasible truth table per site suffices. Enumerate all 2^11 quadratic
    # functions on the four signal values, independent of the Julia solver.
    required = [0, 0]
    for p in range(16):
        lanes = inputs["one"]
        for k, signal in enumerate(signals):
            lanes &= wires[signal] if p & (1 << k) else ~wires[signal]
        for label in (0, 1):
            if lanes & ~allowed[1-label]:
                required[label] |= 1 << p
    if required[0] & required[1]:
        return True, False, False
    quadratic = any(not (f & required[0] or ~f & required[1]) for f in QUADRATICS)
    return True, True, quadratic


monomials = [m for m in range(16) if m.bit_count() <= 2]
QUADRATICS = [0]
for mask in monomials:
    column = sum(1 << p for p in range(16) if p & mask == mask)
    QUADRATICS += [f ^ column for f in QUADRATICS]
assert len(set(QUADRATICS)) == 2048


def main():
    bank = DATA/"campana-principal"
    inputs = {"zero": 0, "one": (1 << 65536)-1}
    for k in range(8):
        inputs[f"a{k}"] = truth_column((i >> (8+k)) & 1 for i in range(65536))
        inputs[f"b{k}"] = truth_column((i >> k) & 1 for i in range(65536))
    target = [truth_column(((i >> 8)*(i & 255) >> k) & 1 for i in range(65536)) for k in range(16)]
    with (bank/"manifiesto.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["ancho"] == "8"]
    with (DATA/"resultados-campana/pares.csv").open() as f:
        main_results = {r["caso"]: r for r in csv.DictReader(f)}
    totals = Counter()
    details = []
    for row in rows:
        lines = (bank/"redes"/(row["red"]+".tsv")).read_text().splitlines()
        i = int(row["indice"])
        assert lines[i] == row["original"]
        lines[i:i+1] = row["sustitucion"].split(" | ")
        assert hashlib.sha256(("\r\n".join(lines)+"\r\n").encode()).hexdigest() == row["sha_mutante"]
        gates = [line.split() for line in lines]
        sites = {}
        for window in row["ventana"].split(" | "):
            site, *signals = window.split()
            assert len(signals) == 4
            sites[site] = feasibilities(gates, inputs, target, site, signals)
        detail = {"caso": row["caso"]}
        for label, group in (("supplied", sites), ("omitted", [s for s in sites if s != row["punto"]])):
            for j, condition in enumerate(("site", "four_signals", "quadratic")):
                feasible = any(sites[s][j] for s in group)
                detail[f"{label}_{condition}"] = int(feasible)
                totals[label, condition] += feasible
        found = any(v[2] for v in sites.values())
        result = main_results[row["caso"]]
        totals["agreement", "guiada"] += found == bool(int(result["guiada"]))
        totals["agreement", "fija"] += found == bool(int(result["fija"]))
        # Independent fixed-pin replacement baseline on exactly the same mutants.
        gate_match = False
        for j, (name, op, *pins) in enumerate(gates):
            if name not in sites or op not in OPS:
                continue
            for other in OPS.keys() - {op}:
                trial = gates.copy()
                trial[j] = [name, other, *pins]
                wires = simulate(trial, inputs, None, 0)
                if all(wires[f"p{k}"] == col for k, col in enumerate(target)):
                    gate_match = True
                    break
            if gate_match:
                break
        totals["gate_and_guided", str((gate_match, bool(int(result["guiada"]))))] += 1
        details.append(dict(detail, gate_replacement=int(gate_match), guiada=result["guiada"], fija=result["fija"]))
    with (DATA/"oraculo-8b.csv").open("w", newline="", encoding="utf8") as out:
        writer = csv.DictWriter(out, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    print(len(rows), sorted(totals.items()))


if __name__ == "__main__":
    main()
