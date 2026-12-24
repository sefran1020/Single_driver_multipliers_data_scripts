"""E1 con la clasificación de restauraciones corregida (versión 2, 22 de diciembre de 2026).

El análisis histórico (../sexta_ronda/e1_optimizado.py) queda congelado y se importa sin cambios.
Aquí solo se redefine `analyse`. El original fusiona las señales iguales, salvo complemento, en el
conjunto de cuidado y decide si un soporte es de restauración mirando la primera señal de cada clase.
La identidad con una entrada de la puerta sana se define sobre las 65.536 entradas y puede variar
dentro de una clase. Aquí cada clase conserva qué miembros coinciden globalmente con una entrada
sana y cuáles no. Casos, sitios, ventanas, búsqueda y tope de ramas son los del protocolo.

Uso, desde la raíz y con el entorno del proyecto (WSL solo aporta yosys-abc):
  .\\.venv\\Scripts\\python.exe -B -X utf8 analisis/revision_integracion/e1_corregido.py lote [NSDR]
Salida: datos/revision-integracion/e1-v2/casos. No lee ni escribe en datos/sexta-ronda/e1.
"""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"analisis"/"sexta_ronda"))
import e1_optimizado as e1
from contrastar import optimize

OUT = ROOT/"datos"/"revision-integracion"/"e1-v2"


def classes(eligible, base, care, restore):
    """Clases de señales iguales salvo complemento en `care`: primera señal, una sana y una distinta."""
    out = {}
    for w in eligible:
        c = base[w] & care
        if c in (0, care):
            continue
        rec = out.setdefault(min(c, c ^ care), dict(nombre=w, sana=None, otra=None))
        key = "sana" if base[w] in restore else "otra"
        if rec[key] is None:
            rec[key] = w
    return list(out.values())


def classify(found, groups):
    """Clasifica los soportes mínimos; cada soporte es una tupla de índices de clase."""
    healthy = [s for s in found if s and all(groups[k]["sana"] for k in s)]
    other = [s for s in found if not s or any(groups[k]["otra"] for k in s)]
    return dict(restauracion=int(not other), alguna_no_restauracion=int(bool(other)),
                ninguna_restauracion=int(not healthy),
                soporte_restauracion=[groups[k]["sana"] for k in healthy[0]] if healthy else None)


def direct_restoration(eligible, base, restore, p, q, size):
    """Control independiente de las clases: prueba los soportes formados solo por entradas sanas."""
    pins = {min(base[w], base[w] ^ e1.ONE) for w in eligible if base[w] in restore}
    return size > 0 and any(e1.separated(group, p, q) for group in combinations(pins, size))


def analyse(gates, restore, variant):
    base = e1.simulate(gates)
    assert e1.wrong(base)
    source = {} if variant == "N" else {g[0]: g[2] for g in gates if g[1] == "NOT"}
    near, fanout, order = e1.structure(gates, source)
    legal = [w for w in order if w != "aux_inv" and not w.startswith("p")]
    sites = []
    for i, (name, op, *_) in enumerate(gates):
        if name == "aux_inv" or not (variant == "N" or op == "AND" or name.startswith("p")):
            continue
        p, q = e1.forced(gates, base, i, 0), e1.forced(gates, base, i, e1.ONE)
        if p & q:
            continue
        rec = dict(sitio=name, salida=int(name.startswith("p")))
        illegal = e1.cone(fanout, name)
        eligible = [w for w in legal if w not in illegal]
        for key, win in (("w", e1.nearest(near, order, name, illegal)), ("o", e1.window(gates, i, source))):
            for k in (4, 8, 16):
                cols = [base[w] for w in win[:k]]
                rec[f"{key}{k}"] = int(e1.separated(cols, p, q))
                rec[f"{key}{k}q"] = int(rec[f"{key}{k}"] and e1.quadratic(cols, p, q))
        groups = classes(eligible, base, p | q, restore)
        cols = [base[g["nombre"]] for g in groups]
        rec.update(card=None, grado=None, soporte=None, restauracion=None, n_soportes=0)
        budget = [e1.BRANCH_CAP]
        try:
            for size in range(4):
                found = e1.supports(cols, p, q, size, budget) if size else ([()] if not (p and q) else [])
                if found:
                    graded = [(e1.degree([cols[k] for k in s], p, q), s) for s in found]
                    best = min(d for d, _ in graded)
                    minimal = next(s for d, s in graded if d == best)
                    rec.update(card=size, grado=best, soporte=[groups[k]["nombre"] for k in minimal],
                               n_soportes=len(found), **classify(found, groups))
                    assert direct_restoration(eligible, base, restore, p, q, size) == (not rec["ninguna_restauracion"])
                    break
        except OverflowError:
            rec["incompleto"] = 1
            rec["card_tope"] = size
        sites.append(rec)
    return dict(nodos=sum(g[1] == "AND" for g in gates), puertas=len(gates), rectificables=sites,
                tope=int(any(s.get("incompleto") for s in sites)))


def run(args):
    row, variant = args
    dest = OUT/"casos"/f"{row['caso']}-{variant}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    _, gates, restore = e1.mutant(row)
    reference = e1.simulate(gates)
    net = e1.optimize(gates, variant) if variant == "N" else optimize(gates, variant)
    v = e1.simulate(net)
    assert all(v[f"p{k}"] == reference[f"p{k}"] for k in range(2*e1.W)), (row["caso"], variant)
    record = dict(caso=row["caso"], variante=variant, familia=row["familia"], etapa=row["etapa"], red=row["red"],
                  sha_red=hashlib.sha256("".join(" ".join(g)+"\n" for g in net).encode()).hexdigest(),
                  **analyse(net, restore, variant))
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=1), encoding="utf8", newline="\n")
    tmp.replace(dest)
    return record


if __name__ == "__main__":
    if (ROOT/".venv").exists() and Path(sys.prefix).resolve() != ROOT/".venv":
        raise SystemExit("Ejecutar con el entorno del proyecto: .venv/Scripts/python.exe")
    (OUT/"casos").mkdir(parents=True, exist_ok=True)
    variants = sys.argv[2] if len(sys.argv) > 2 else "NSDR"
    jobs = [(r, v) for r in e1.bank() for v in variants if sys.argv[1] in ("lote", r["caso"])]
    with ProcessPoolExecutor(12) as pool:
        for rec in pool.map(run, jobs):
            rs = rec["rectificables"]
            print(rec["caso"], rec["variante"], rec["nodos"], len(rs),
                  min((s["card"] for s in rs if s["card"] is not None), default="-"), rec["tope"], flush=True)
