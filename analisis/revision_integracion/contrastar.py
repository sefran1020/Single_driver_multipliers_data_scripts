"""Comprobaciones de solo lectura sobre el paquete de datos de Integration."""
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analisis" / "sexta_ronda"))
import e1_optimizado as e1

ZIP = ROOT / "aspa-supplementary-data.zip"
PREFIX = "datos/sexta-ronda/"
OK = "verificado_por_referencia"

# Cada testigo nombra el nodo y las señales de la red cuya huella se comprueba.
RESTORATIONS = {
    ("filas_8_final_reconexion_04", "D"): ("g0356", "g0315", "g0352"),
    ("filas_8_reduccion_reconexion_03", "D"): ("g0321", "g0272", "g0292"),
    ("filas_8_reduccion_reconexion_03", "R"): ("g0321", "g0273", "g0293"),
}
EXTRA = {
    ("filas_8_reduccion_sustitucion_01", "R"): ("g0422", "g0419", "g0417", "g0416"),
    ("wallace_8_final_reconexion_02", "R"): ("g0412", "g0409", "g0386", "g0383"),
    ("wallace_8_final_atasco_02", "S"): ("g0536", "g0525", "g0519", "g0508"),
}
# Para p12, basta este subconjunto de índices 256*a+b con etiquetas opuestas.
OUTPUT_CASE = "wallace_8_final_atasco_05"
INPUTS = (8320, 8192, 6336, 1152, 8635, 8697, 24624, 0, 5824, 4224, 5328,
          128, 18496, 18546, 8656, 8672, 12502, 53759, 59551, 52958, 8952,
          55391, 48623, 11199, 33215, 16893, 57327, 11456, 49132)


def optimize(gates, variant):
    if os.name != "nt":
        return e1.optimize(gates, variant)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "in.blif").write_bytes(e1.blif(gates).encode())
        wsl = ["wsl.exe", "-d", "Ubuntu-24.04", "--exec"]
        folder = subprocess.check_output(wsl + ["wslpath", "-a", path.as_posix()], text=True).strip()
        cmd = f'read_blif "{folder}/in.blif"; {e1.SCRIPTS[variant]}; write_aiger "{folder}/out.aig"'
        subprocess.run(wsl + ["yosys-abc", "-c", cmd], check=True, capture_output=True, timeout=120)
        return e1.parse_aig((path / "out.aig").read_bytes())


def check_patch(gates, index, value):
    # Sustituir el nodo y volver a calcular las 16 salidas en los 65 536 pares.
    values = e1.simulate(gates[:index])
    values[gates[index][0]] = value
    for name, op, *pins in gates[index + 1:]:
        values[name] = e1.step(values, op, pins)
    assert e1.wrong(values) == 0


def check_case(row, record):
    variant = record["variante"]
    key = (row["caso"], variant)
    _, mutant, original = e1.mutant(row)
    gates = optimize(mutant, variant)
    raw = "".join(" ".join(g) + "\n" for g in gates).encode()
    assert hashlib.sha256(raw).hexdigest() == record["sha_red"], key
    base = e1.simulate(gates)
    index = {g[0]: i for i, g in enumerate(gates)}
    source = {g[0]: g[2] for g in gates if g[1] == "NOT"}
    near, fanout, order = e1.structure(gates, source)
    sites = record["rectificables"]
    output_case = key[0] == OUTPUT_CASE and variant in "DR"
    size = min((s["card"] for s in sites if s["card"] is not None), default=3)
    restoration = False
    earlier = False
    witness = RESTORATIONS.get(key) or EXTRA.get(key)
    if witness:
        assert witness[0] in {s["sitio"] for s in sites}
    for site in sites:
        name = site["sitio"]
        i = index[name]
        illegal = e1.cone(fanout, name)
        legal = [w for w in order if w not in illegal and w != "aux_inv" and not w.startswith("p")]
        p = e1.forced(gates, base, i, 0)
        q = e1.forced(gates, base, i, e1.ONE)
        assert not p & q
        window = e1.nearest(near, order, name, illegal, 4)
        assert not e1.separated([base[w] for w in window], p, q)
        if output_case:
            assert len(sites) == 1 and name == "p12"
            mask = sum(1 << j for j in INPUTS)
            columns = {min(base[w] & mask, ~base[w] & mask) for w in legal}
            # Toda solución completa también separaría estas 29 entradas.
            assert not e1.supports(list(columns), p & mask, q & mask, 3, [e1.BRANCH_CAP])
            print(*key, "p12 sin soporte de hasta tres señales")
            return None, None
        if key in EXTRA:
            # Una solución con cero o una señal también funcionaría en algún par.
            assert len(legal) > 2
            assert not any(e1.separated([base[a], base[b]], p, q) for a, b in combinations(legal, 2))
        elif site["card"] != size:
            continue
        else:
            support = site["soporte"]
            assert set(support) <= set(legal)
            assert e1.quadratic([base[w] for w in support], p, q)
            earlier |= all(index.get(w, -1) < i for w in support)
        # Examinar todas las coincidencias globales, antes de fusionar por el conjunto de cuidado.
        pins = [base[w] for w in legal if base[w] in original]
        restoration |= any(e1.separated(group, p, q) for group in combinations(pins, size))
        if witness and name == witness[0]:
            wires = witness[1:]
            assert set(wires) <= set(legal) and all(index[w] < i for w in wires)
            if key in RESTORATIONS:
                x, y = (base[w] for w in wires)
                assert x in original and y in original and size == 2
                assert not any(e1.separated([base[w]], p, q) for w in legal)
                value = (x ^ e1.ONE) & y
            else:
                assert site["incompleto"] == 1
                x, y, z = (base[w] for w in wires)
                if name == "g0536":
                    value = e1.ONE ^ ((x & y) | (y & z) | (x & z))
                else:
                    value = x ^ y ^ z
                    if name == "g0412":
                        value ^= e1.ONE
            check_patch(gates, i, value)
            print(*key, name, "errores antes y después", e1.wrong(base).bit_count(), 0)
    return not restoration, earlier


def audit_e1(archive):
    bank = {row["caso"]: row for row in e1.bank()}
    table = archive.read(PREFIX + "e1/resumen-por-caso.csv").decode("utf-8-sig")
    totals = Counter()
    revised = Counter()
    gaps = {"D": set(), "R": set()}
    for row in csv.DictReader(io.StringIO(table)):
        case, variant = row["caso"], row["variante"]
        key = (case, variant)
        if variant == "N" or (row["brecha"] == "0" and row["tope"] == "0"):
            continue
        if row["w4"] == "1":
            assert row["e3"] == "1"
            continue
        record = json.loads(archive.read(PREFIX + f"e1/casos/{case}-{variant}.json"))
        nr, earlier = check_case(bank[case], record)
        if nr is None:
            continue
        revised[variant, "brecha"] += 1
        revised[variant, "NR"] += nr
        if row["sitio_salida"] == "0":
            revised[variant, "brecha interna"] += 1
            revised[variant, "NR interna"] += nr
        if key in EXTRA:
            assert nr and row["brecha"] == "0"
            continue
        assert nr == (row["nr"] == "1" and key not in RESTORATIONS), key
        if variant in gaps:
            gaps[variant].add(case)
        totals[variant, "brecha"] += 1
        totals[variant, "sin restauración"] += nr
        totals[variant, "sin restauración interna"] += nr and row["sitio_salida"] == "0"
        totals[variant, "sin testigo anterior guardado"] += not earlier
    print("E1 sobre la brecha registrada", dict(sorted(totals.items())))
    print("E1 con testigos posteriores", dict(sorted(revised.items())))
    print("D y R, intersección y unión", len(gaps["D"] & gaps["R"]), len(gaps["D"] | gaps["R"]))


def records(archive, folder):
    for path in archive.namelist():
        if path.startswith(PREFIX + folder + "/") and path.endswith(".json"):
            yield json.loads(archive.read(path))


def by_design(pairs):
    differences = Counter()
    for design, a, b in pairs:
        differences[design] += int(a) - int(b)
    wins = sum(v > 0 for v in differences.values())
    ties = sum(v == 0 for v in differences.values())
    return wins, ties, len(differences) - wins - ties


def audit_public(archive):
    controls = {r["case"]: r for r in records(archive, "e3e/corridas")}
    trials = list(records(archive, "e3d/corridas"))
    assert len(controls) == len(trials) == 108
    for seconds in (20, 60):
        comparisons = {"enumeracion": [], "poda": [], "abc": []}
        for trial in trials:
            case = trial["case"]
            design = case.rsplit("-", 2)[0]
            result = trial["at20"] if seconds == 20 else {
                k: v["outcome"] for k, v in trial["at60"].items()
            }
            control = controls[case]
            result = dict(result, poda=control.get(f"s{seconds}", control["s20"])["outcome"])
            for method, pairs in comparisons.items():
                pairs.append((design, result["selector"] == OK, result[method] == OK))
        for method, pairs in comparisons.items():
            print(seconds, method, sum(a for _, a, b in pairs), sum(b for _, a, b in pairs), by_design(pairs))
    public = list(records(archive, "e4/casos"))
    assert len(public) == 240
    for variant in "DR":
        rows = [r for r in public if r["variante"] == variant and r["rectificables"]]
        wins = [r for r in rows if r["selector"]["outcome"] == OK]
        only = [r for r in wins if r["enumeracion"]["outcome"] != OK]
        print("E4", variant, len(rows), len(wins), len(only), sum(not r["selector"]["restauracion"] for r in only))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Ejecutar sin -O para habilitar las comprobaciones.")
    with ZipFile(ZIP) as source:
        for path in [Path(e1.__file__), e1.BANK / "manifiesto.csv",
                     e1.BANK / "redes/filas_8.tsv", e1.BANK / "redes/wallace_8.tsv"]:
            assert source.read(path.relative_to(ROOT).as_posix()) == path.read_bytes(), path
        audit_e1(source)
        audit_public(source)
