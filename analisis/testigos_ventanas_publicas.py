"""Recover a concrete impossibility witness at each site of exhausted public runs."""
import csv
import json
import tarfile

from oraculo_8b import DATA, simulate
from replay_proposals import errors, inputs_and_product


def witness(net, samples, site, signals):
    pairs = [(e["a"], e["b"]) for e in samples]
    inputs, product = inputs_and_product(pairs, 16)
    zero_fails = errors(net, inputs, product, site, 0)
    one_fails = errors(net, inputs, product, site, inputs["one"])
    wires = simulate([line.split() for line in net.splitlines()], inputs, None, 0)
    seen = {}
    for i, (a, b) in enumerate(pairs):
        z, o = (zero_fails >> i) & 1, (one_fails >> i) & 1
        if z and o:
            return dict(tipo="ambas_fuerzas_fallan", a=a, b=b, etiqueta="", a2="", b2="", etiqueta2="", patron="")
    for i, (a, b) in enumerate(pairs):
        if not ((one_fails | zero_fails) >> i & 1):
            continue
        label = (zero_fails >> i) & 1
        pattern = "".join(str(wires[s] >> i & 1) for s in signals)
        if (pattern, 1-label) in seen:
            a2, b2 = seen[pattern, 1-label]
            return dict(tipo="observacion_identica", a=a, b=b, etiqueta=label,
                        a2=a2, b2=b2, etiqueta2=1-label, patron=pattern)
        seen[pattern, label] = (a, b)
    raise ValueError(f"No witness of these two types at {site}")


def main():
    root = DATA / "redes-publicas"
    with (root / "extracciones.csv").open() as f:
        manifest = {r["caso"]: r for r in csv.DictReader(f) if r["detectado"] == "1"}
    with (root / "corridas.csv").open() as f:
        exhausted = [r["caso"] for r in csv.DictReader(f)
                     if r["politica"] == "completa" and r["estado"] == "busqueda_agotada"]
    result = []
    for case in exhausted:
        row = manifest[case]
        with tarfile.open(root / row["diseno"] / (case + ".tar.gz")) as tar:
            def read(path):
                return tar.extractfile(case + "/" + path).read().decode()
            net = read("mutante.tsv")
            samples = json.loads(read("completa/ejemplos.json"))
            for line in read("candidatos.tsv").splitlines():
                site, *signals = line.split()
                result.append(dict(caso=case, sitio=site, inyectado=int(site == row["sitio"]),
                                   senales=" ".join(signals), **witness(net, samples, site, signals)))
    assert len(exhausted) == 7 and len(result) == 21
    out = DATA / "quinta-ronda"
    out.mkdir(exist_ok=True)
    with (out / "testigos-publicos.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=result[0])
        writer.writeheader()
        writer.writerows(result)


if __name__ == "__main__":
    main()
