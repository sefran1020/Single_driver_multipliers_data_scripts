"""Exact eight-bit single-site synthesis over nested, topology-ranked supports."""
import csv
from itertools import combinations
from oraculo_8b import DATA, simulate, truth_column


def supports(net, target, width=8):
    prior = []
    for n,op,*pins in net:
        if n=="aux_inv":
            helper=pins
            continue
        if "aux_inv" in pins:
            pins=helper
        if n==target:
            ranked=sorted(pins)
            for out, args in reversed(prior):
                ranked.extend(sorted(args))
                ranked.append(out)
            ranked.extend(f"{p}{i}" for p in "ab" for i in range(width))
            return list(dict.fromkeys(w for w in ranked if w not in {"zero","one"}))[:16]
        prior.append((n,pins))
    raise KeyError(target)


def solve(columns, label, mask):
    pivots={}
    for i, col in enumerate(columns):
        v, coef=col & mask, 1 << i
        while v:
            k=v.bit_length()
            if k not in pivots:
                pivots[k]=(v,coef)
                break
            p,c=pivots[k]
            v,coef=v^p,coef^c
    result=0
    while label:
        entry=pivots.get(label.bit_length())
        if entry is None:
            return None
        label ^= entry[0]
        result ^= entry[1]
    return result


def main():
    bank=DATA/"campana-principal"
    with (bank/"manifiesto.csv").open() as f:
        rows=[r for r in csv.DictReader(f) if r["ancho"]=="8"]
    inputs={"zero":0,"one":(1<<65536)-1}
    for k in range(8):
        for side,shift in (("a",8),("b",0)):
            inputs[f"{side}{k}"]=truth_column((i>>(shift+k))&1 for i in range(65536))
    target=[truth_column(((i>>8)*(i&255)>>k)&1 for i in range(65536)) for k in range(16)]
    records=[]
    for row in rows:
        lines=(bank/"redes"/(row["red"]+".tsv")).read_text().splitlines()
        i=int(row["indice"])
        assert lines[i]==row["original"]
        lines[i:i+1]=row["sustitucion"].split(" | ")
        gates=[line.split() for line in lines]
        for window in row["ventana"].split(" | "):
            site,*original=window.split()
            ranked=supports(gates,site)
            assert ranked[:4]==original
            matches=[]
            for bit in (0,inputs["one"]):
                wires=simulate(gates,inputs,site,bit)
                match=inputs["one"]
                for k,col in enumerate(target):
                    match &= ~(wires[f"p{k}"]^col)
                matches.append(match)
            for limit in (4,8,16):
                signals=ranked[:limit]
                pairs=list(combinations(signals,2))
                columns=[inputs["one"]]+[wires[s] for s in signals]+[wires[a]&wires[b] for a,b in pairs]
                coef=None
                if matches[0]|matches[1]==inputs["one"]:
                    coef=solve(columns, inputs["one"]^matches[0], matches[0]^matches[1])
                if coef is not None:
                    patch=0
                    for j,col in enumerate(columns):
                        if coef & (1<<j):
                            patch ^= col
                    repaired=simulate(gates,inputs,site,patch)
                    assert all(repaired[f"p{k}"]==v for k,v in enumerate(target))
                records.append(dict(caso=row["caso"],sitio=site,limite=limit,
                    senales=" ".join(signals),coef="" if coef is None else str(coef)))
    with (DATA/"soporte-ampliado.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    for limit in (4,8,16):
        print(limit,len({r["caso"] for r in records if r["limite"]==limit and r["coef"]!=""}))


if __name__=="__main__":
    main()
