"""Measure the emitted ABC function and reconnect its ANF on every eight-bit input."""
import csv
import hashlib
import json
import re
import tarfile
from collections import Counter

from oraculo_8b import DATA, simulate, truth_column


def anf(patch):
    """Recover coefficients on independent values of the declared Verilog inputs."""
    inputs = re.search(r"^\s*input ([^;]+);", patch, re.M).group(1)
    pins = [name.strip() for name in inputs.split(",")]
    gates = []
    for op, args in re.findall(r"^\s*(\w+)\s*\(([^)]*)\)\s*;", patch, re.M):
        output, *args = [name.strip() for name in args.split(",")]
        assert op in {"and", "or", "xor", "buf", "not"} and 1 <= len(args) <= 2
        gates.append([output, op.upper(), *args])
    values = []
    for pattern in range(1 << len(pins)):
        inputs = {pin: (pattern >> k) & 1 for k, pin in enumerate(pins)}
        values.append(simulate(gates, dict(inputs, one=1), None, 0)["t_0"])
    coeff = values.copy()
    for bit in range(len(pins)):
        for mask in range(len(coeff)):
            if mask & (1 << bit):
                coeff[mask] ^= coeff[mask ^ (1 << bit)]
    terms = [mask for mask, present in enumerate(coeff) if present]
    for pattern, value in enumerate(values):
        assert (sum((term & pattern) == term for term in terms) % 2) == value
    return pins, terms


def main():
    bank = DATA / "campana-principal"
    abc = DATA / "abc-eco-divisores"
    with (DATA / "oraculo-8b.csv").open() as f:
        selected = {row["caso"] for row in csv.DictReader(f) if row["supplied_quadratic"] == "0"}
    with (bank / "manifiesto.csv").open() as f:
        rows = list(csv.DictReader(f))
    inputs = {"zero": 0, "one": (1 << 65536) - 1}
    for k in range(8):
        inputs[f"a{k}"] = truth_column((i >> (8 + k)) & 1 for i in range(65536))
        inputs[f"b{k}"] = truth_column((i >> k) & 1 for i in range(65536))
    product = [truth_column(((i >> 8) * (i & 255) >> j) & 1 for i in range(65536)) for j in range(16)]
    output = []
    for row in rows:
        case = row["caso"]
        if case not in selected:
            continue
        receipt = json.loads((abc / (case + ".json")).read_text())
        attempt = receipt["intentos"][-1]
        assert receipt["estado"] == "equivalente" and attempt["check"]["estado"] == "certificado"
        site = attempt["site"]
        with tarfile.open(abc / (case + ".tar.gz")) as archive:
            patch = archive.extractfile("patch.v").read().decode()
            assert patch == attempt["patch"]
            assert hashlib.sha256(archive.extractfile("patch.tsv").read()).hexdigest() == attempt["check"]["sha256"]
        pins, terms = anf(patch)
        original = row["original"].split()
        lines = (bank / "redes" / (row["red"] + ".tsv")).read_text().splitlines()
        index = int(row["indice"])
        assert lines[index].split() == original
        lines[index:index+1] = row["sustitucion"].split(" | ")
        gates = [line.split() for line in lines]
        upstream = simulate(gates, inputs, None, 0)
        function = 0
        for term in terms:
            column = inputs["one"]
            for k, pin in enumerate(pins):
                if term & (1 << k):
                    column &= upstream[pin]
            function ^= column
        repaired = simulate(gates, inputs, site, function)
        assert all(repaired[f"p{j}"] == col for j, col in enumerate(product))
        support = [pin for k, pin in enumerate(pins) if any(term & (1 << k) for term in terms)]
        windows = {point: signals for point, *signals in (l.split() for l in row["ventana"].split(" | "))}
        output.append(dict(caso=case, sitio=site, sitio_inyectado=row["punto"], soporte=" ".join(support),
                           grado=max(map(int.bit_count, terms)), mascaras_anf=" ".join(map(str, terms)),
                           orden_entradas=" ".join(pins), fuera_ventana=" ".join(s for s in support if s not in windows[site]),
                           pines_originales=int(site == row["punto"] and set(support) == set(original[2:])),
                           productos_verificados=65536))
    assert {r["caso"] for r in output} == selected and len(output) == 30
    dest = DATA / "quinta-ronda"
    dest.mkdir(exist_ok=True)
    with (dest / "abc-soporte-8b.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=output[0])
        writer.writeheader()
        writer.writerows(output)
    print("Degree", Counter(r["grado"] for r in output))
    print("Effective support size", Counter(len(r["soporte"].split()) for r in output))
    print("Contains a signal outside the original window", sum(bool(r["fuera_ventana"]) for r in output))
    print("Same site and both original pins", sum(r["pines_originales"] for r in output))


if __name__ == "__main__":
    main()
