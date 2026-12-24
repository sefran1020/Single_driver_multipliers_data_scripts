"""Evaluate the existing ABC adapter on all sixteen-bit cases and the eight-bit failures."""
import hashlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from abc_eco import DATA, checked_bank, run, savecsv


def case_block(job):
    row,orders=job
    return [dict(divisores="anteriores" if wide else "cuatro",**run(row,wide)) for wide in orders]


def main():
    import csv
    with (DATA/"oraculo-8b.csv").open() as f:
        exhausted={r["caso"] for r in csv.DictReader(f) if r["supplied_quadratic"]=="0"}
    rows=sorted(checked_bank(),key=lambda r:hashlib.sha256(("eco-ext-1/"+r["caso"]).encode()).digest())
    jobs=[(r,(False,True) if i%2==0 else (True,False)) for i,r in enumerate(rows) if r["ancho"]=="16" or r["caso"] in exhausted]
    assert len(jobs)==147
    dest=DATA/"abc-eco-divisores"
    dest.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=6) as pool:
        results=[r for group in pool.map(case_block,jobs) for r in group]
    savecsv(dest/"corridas.csv",[{k:v for k,v in r.items() if k!="intentos"} for r in results])
    print(Counter((r["divisores"],r["estado"]) for r in results))


if __name__=="__main__":
    main()
