"""Replay a fixed simulation screen and forced-site tests on main-campaign archives."""
import csv
import hashlib
import json
import operator
import tarfile
from collections import Counter
from functools import reduce
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "datos"
OPS = {"AND": operator.and_, "OR": operator.or_, "XOR": operator.xor}


def patterns(width):
    # One digest per lane; neither case labels nor archived counterexamples enter.
    mask = (1 << width) - 1
    pairs = []
    for i in range(256):
        d = hashlib.sha256(f"ASPA-screen-v1/{width}/{i}".encode()).digest()
        pairs.append((int.from_bytes(d[:2], "big") & mask,
                      int.from_bytes(d[2:4], "big") & mask))
    return pairs


def pack(values, bits):
    return [sum(((value >> k) & 1) << i for i, value in enumerate(values))
            for k in range(bits)]


def inputs_and_product(pairs, width):
    inputs = {"zero": 0, "one": (1 << len(pairs)) - 1}
    for side, name in enumerate("ab"):
        inputs.update({f"{name}{k}": bits for k, bits in
                       enumerate(pack([x[side] for x in pairs], width))})
    return inputs, pack([a*b for a, b in pairs], 2*width)


def errors(net, inputs, target, forced_site=None, value=0):
    wires = inputs.copy()
    for gate in net.splitlines():
        name, op, *pins = gate.split()
        if name == forced_site:
            wires[name] = value
        elif op == "BUF":
            wires[name] = wires[pins[0]]
        elif op == "NOT":
            wires[name] = inputs["one"] ^ wires[pins[0]]
        else:
            wires[name] = OPS[op](wires[pins[0]], wires[pins[1]])
    return reduce(operator.or_, (wires[f"p{k}"] ^ col for k, col in enumerate(target)), 0)


def main():
    with (DATA/"campana-principal"/"manifiesto.csv").open(encoding="utf-8-sig") as f:
        cases = list(csv.DictReader(f))
    totals = Counter()
    details = []
    missed = []
    for row in cases:
        case, width = row["caso"], int(row["ancho"])
        pairs = patterns(width)
        inputs, product = inputs_and_product(pairs, width)
        with tarfile.open(DATA/"resultados-campana"/f"{case}.tar.gz") as archive:
            def read(name):
                return archive.extractfile(f"{case}/{name}").read().decode()

            net = read("mutante.tsv")
            assert hashlib.sha256(net.encode()).hexdigest() == row["sha_mutante"]
            # The initial failure is available even when the altered site is omitted.
            obs, expected = inputs_and_product(pairs + [(int(row["a"]), int(row["b"]))], width)
            decoys = set(row["sospechosos"].split()) - {row["punto"]}
            assert len(decoys) == 2
            ruled_out = 0
            detail = {"caso": case}
            for j, site in enumerate(sorted(decoys), 1):
                failures = errors(net, obs, expected, site, 0) & errors(net, obs, expected, site, obs["one"])
                detail[f"sitio_{j}"] = site
                example = ""
                if failures:
                    lane = (failures & -failures).bit_length()-1
                    a, b = (pairs + [(int(row["a"]), int(row["b"]))])[lane]
                    example = f"{a} {b}"
                    ruled_out += 1
                detail[f"testigo_{j}"] = example
            details.append(detail)
            totals[f"omission_{ruled_out}_sites_excluded"] += 1
            for policy in ("guiada", "fija"):
                for member in archive.getnames():
                    if not member.startswith(f"{case}/{policy}/veredicto_") or not member.endswith(".json"):
                        continue
                    number = Path(member).stem.split("_")[-1]
                    verdict = json.loads(read(f"{policy}/veredicto_{number}.json"))
                    proposal = read(f"{policy}/propuesta_{number}.tsv")
                    assert hashlib.sha256(proposal.encode()).hexdigest() == verdict["red"]
                    rejected = bool(errors(proposal, inputs, product))
                    state = verdict["estado"]
                    if state == "contraejemplo" and not rejected:
                        difference = verdict["salida"] ^ verdict["producto"]
                        assert difference
                        missed.append(dict(caso=case, ancho=width, politica=policy, propuesta=number,
                                           red=verdict["red"], a=verdict["a"], b=verdict["b"],
                                           primer_bit_erroneo=(difference & -difference).bit_length()-1,
                                           bits_erroneos=difference.bit_count()))
                    assert not (state == "certificado" and rejected)
                    totals[f"{policy}/{state}/{'rejected' if rejected else 'passed'}"] += 1
    with (DATA/"omision-testigos.csv").open("w", newline="", encoding="utf8") as out:
        writer = csv.DictWriter(out, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    with (DATA/"filtro-contraejemplos-omitidos.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=missed[0])
        writer.writeheader()
        writer.writerows(missed)
    print(json.dumps(totals, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
