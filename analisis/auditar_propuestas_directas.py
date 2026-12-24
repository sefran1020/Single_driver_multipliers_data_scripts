"""Check minimum-support proposals independently on their actual round prefixes."""
import csv
import json
import tarfile
from itertools import combinations

from auditar_biblioteca import DATA
from oraculo_8b import simulate
from replay_proposals import inputs_and_product


def quadratic_functions(n):
    patterns=range(1<<n)
    functions=[(0,0)]
    for degree in range(3):
        for indices in combinations(range(n),degree):
            mask=sum(1<<i for i in indices)
            column=sum(1<<k for k in patterns if k&mask==mask)
            functions += [(table^column,support|mask) for table,support in functions]
    return sorted(functions,key=lambda entry:(entry[1].bit_count(),entry[1]))


def check():
    libraries={n:quadratic_functions(n) for n in range(1,5)}
    audited=0
    for archive in sorted((DATA/"comparacion-biblioteca").glob("*.tar.gz")):
        case=archive.name[:-7]
        with tarfile.open(archive) as tar:
            def read(path):
                return tar.extractfile(case+"/"+path).read().decode()
            gates=[line.split() for line in read("mutante.tsv").splitlines()]
            windows={site:wires for site,*wires in map(str.split,read("candidatos.tsv").splitlines())}
            examples=json.loads(read("minima/ejemplos.json"))
            pairs=[(e["a"],e["b"]) for e in examples]
            inputs,target=inputs_and_product(pairs,8)
            required={}
            for site,signals in windows.items():
                allowed=[]
                for forced in (0,inputs["one"]):
                    wires=simulate(gates,inputs,site,forced)
                    match=inputs["one"]
                    for k,col in enumerate(target):
                        match &= ~(wires[f"p{k}"]^col)
                    allowed.append(match)
                patterns=[sum(((wires[s]>>i)&1)<<j for j,s in enumerate(signals)) for i in range(len(pairs))]
                required[site]=(allowed,patterns)
            trace=csv.DictReader(read("minima/traza.tsv").splitlines(),delimiter="\t")
            for row in trace:
                if row["diagnostico"]!="propuesta":
                    continue
                site=row["punto"]
                n=len(windows[site])
                allowed,patterns=required[site]
                zeros=ones=0
                for i in range(int(row["ejemplos"])):
                    assert (allowed[0]|allowed[1])>>i&1
                    if not (allowed[0]>>i&1):
                        ones |= 1<<patterns[i]
                    if not (allowed[1]>>i&1):
                        zeros |= 1<<patterns[i]
                _,minimal=next((f,m) for f,m in libraries[n] if f&ones==ones and not f&zeros)
                terms=[0]+[1<<i for i in range(n)]+[(1<<i)|(1<<j) for i,j in combinations(range(n),2)]
                actual=0
                coeff=int(row["accion"])
                for i,mask in enumerate(terms):
                    if coeff>>i&1:
                        actual |= mask
                assert minimal==actual,(case,row,minimal,actual)
                audited+=1
    print("Minimum-support proposals checked:",audited)
    assert audited==461


if __name__=="__main__":
    check()
