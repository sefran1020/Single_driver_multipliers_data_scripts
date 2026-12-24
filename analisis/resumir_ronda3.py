"""Rebuild third-round summaries from tabular records (Python standard library)."""
from collections import Counter, defaultdict
from random import Random
from statistics import mean, median
from resumir_controles_tiempo import DATA, read


def sums(rows, key, field):
    total=Counter()
    for r in rows:
        total[tuple(r[k] for k in key)]+=float(r[field])
    return total


def main():
    bank=DATA/"busqueda-soporte-ampliado"
    warm=read(bank/"replay-local.csv")
    manifest={r["caso"]:r for r in read(DATA/"campana-principal/manifiesto.csv")}
    for r in warm:
        r["familia"]=manifest[r["caso"]]["familia"]
    for keys in (["limite","politica","familia"],["limite","politica"]):
        full=sums(warm,keys,"local_ns")
        basis=sums(warm,keys,"bases_ns")
        for k in sorted(full):
            print("batch",k,round(full[k]/3e10,5),round(100*basis[k]/full[k],3))
    for cohort in ("perfil-filtro","filtro-estratificado"):
        rows=read(DATA/cohort/"corridas.csv")
        paired=defaultdict(dict)
        for r in rows:
            paired[r["caso"],r["rep"]][r["modo"]]=float(r["segundos"])
        diffs=defaultdict(list)
        for (case,_),d in sorted(paired.items()):
            diffs[case].append(d["filtro"]-d["original"])
        assert all(len(v)==2 for v in diffs.values())
        v=[mean(x) for x in diffs.values()]
        rng=Random(301)
        samples=sorted(median(rng.choices(v,k=len(v))) for _ in range(50000))
        print("filter median percentile CI",cohort,median(v),samples[1249],samples[48749])
    paths=read(DATA/"filtro-estratificado/trayectorias.csv")
    pairs=defaultdict(dict)
    for r in paths:
        pairs[r["caso"],r["rep"]][r["modo"]]=r
    percase=defaultdict(set)
    for (case,_),d in pairs.items():
        a,b=d["original"],d["filtro"]
        diff=int(b["propuestas"])-int(a["propuestas"])
        percase[case].add(((diff>0)-(diff<0),a["secuencia"]!=b["secuencia"]))
    print("path cases",Counter(tuple(sorted(x)) for x in percase.values()),"visits",sums(paths,["modo"],"visitas"))
    sens=read(DATA/"sensibilidad-sospechosos/corridas.csv")
    complete={"certificado","busqueda_agotada"}
    cohort={r["caso"] for r in sens}-{r["caso"] for r in sens if r["estado"] not in complete}
    allruns=read(DATA/"resultados-campana/corridas.csv")
    chosen=[r for r in allruns if r["caso"] in cohort and r["politica"] in ("pares","guiada","fija")]
    complete3=cohort-{r["caso"] for r in chosen if r["estado"] not in complete}
    chosen=[r for r in chosen if r["caso"] in complete3]
    print("three policies",len(complete3),sums(chosen,["politica"],"intentos"),sums(chosen,["politica"],"propuestas"),sums(chosen,["politica"],"segundos"))
    c=read(bank/"componentes16.csv")
    print("16-signal timers (s, totals)",sums(c,["politica"],"verificar_s"),sums(c,["politica"],"espera_julia_s"))
    rows=read(bank/"orden-filas.csv")
    assert len(rows)==5280
    totals=sums(rows,["limite","politica","semilla"],"visitas")
    for limit in ("8","16"):
        for p in ("guiada","fija"):
            v=[totals[limit,p,str(i)] for i in range(1,11)]
            print("row order",limit,p,totals[limit,p,"0"],min(v),mean(v),max(v),
                  "changed hashes",sum(int(r["hash_distinto"]) for r in rows if r["limite"]==limit and r["politica"]==p))


if __name__=="__main__":
    main()
