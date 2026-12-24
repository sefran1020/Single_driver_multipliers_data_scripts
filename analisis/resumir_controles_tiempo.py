"""Summarize order-balanced repeats at the defect level; all differences are paired."""
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1]/"datos"


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def q(values):
    lower, _, upper = st.quantiles(values,n=4,method="inclusive")
    return tuple(round(v,4) for v in (lower, st.median(values), upper))


def local():
    runs = read(DATA/"busqueda-soporte-ampliado/replay-local.csv")
    assert len(runs)==120*2*2*30
    for limit in ("8","16"):
        index = {(r["caso"],int(r["repeticion"]),r["politica"]):r for r in runs if r["limite"]==limit}
        cases = sorted({case for case,_,_ in index})
        assert len(cases)==120
        blocks = defaultdict(list)
        medians = defaultdict(list)
        for case in cases:
            values = defaultdict(list)
            for rep in range(1,31,2):
                delta = []
                for j in (rep,rep+1):
                    g,f = [index[case,j,p] for p in ("guiada","fija")]
                    assert g["posicion"]!=f["posicion"]
                    for r in (g,f):
                        assert int(r["bases"])>0
                        values[r["politica"]+"_basis_us"].append(int(r["bases_ns"])/int(r["bases"])/1000)
                        values[r["politica"]+"_basis_pct"].append(100*int(r["bases_ns"])/int(r["local_ns"]))
                        values[r["politica"]+"_local_ms"].append(int(r["local_ns"])/1e6)
                    delta.append((int(g["local_ns"])-int(f["local_ns"]))/1e6)
                assert g["posicion"]!=index[case,rep,"guiada"]["posicion"]
                values["delta_local_ms"].append(st.mean(delta))
                blocks[rep].append(st.mean(delta))
            for metric,v in values.items():
                medians[metric].append(st.median(v))
        print(limit,{k:q(v) for k,v in medians.items()})
        print("range across 15 block medians (ms)", min(map(st.median,blocks.values())),max(map(st.median,blocks.values())))


def screen():
    runs=read(DATA/"filtro-estratificado/corridas.csv")
    assert len(runs)==128
    pairs=defaultdict(dict)
    for r in runs:
        pairs[r["caso"],int(r["rep"])][r["modo"]]=r
    deltas=defaultdict(list)
    for (case,rep),m in pairs.items():
        assert len(m)==2
        deltas[case].append(float(m["filtro"]["segundos"])-float(m["original"]["segundos"]))
    print("filter extension median paired difference and quartiles (s)",q([st.mean(v) for v in deltas.values()]))
    for mode in ("original","filtro"):
        rs=[r for r in runs if r["modo"]==mode]
        from collections import Counter
        print(mode,Counter(r["estado"] for r in rs))
    completed=[m for m in pairs.values() if all(r["estado"] in ("certificado","busqueda_agotada") for r in m.values())]
    print("complete pairs",len(completed))
    for mode in ("original","filtro"):
        print(mode,{k:sum(int(m[mode][k]) for m in completed) for k in ("propuestas","z3_llamadas","simulacion_rechazos")})
    print("discordant pairs",sum(m["original"]["estado"]!=m["filtro"]["estado"] for m in pairs.values()))


if __name__ == "__main__":
    local()
    screen()
