"""Build the development panel and calibration controls without running a repairer."""
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ANALYSIS = HERE.parent
sys.path[:0] = [str(ANALYSIS), str(ANALYSIS/"campana"), str(ANALYSIS/"piloto_16b")]
from campana import control
from replay_proposals import errors, inputs_and_product, patterns
from soporte_ampliado import supports

DATA = ANALYSIS.parent/"datos"
OUT = DATA/"piloto-selector"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False)+"\n", encoding="utf8")
    tmp.replace(path)


def carry(site_index, rank):
    healthy = control.BANK/"redes/filas_8.tsv"
    gates = [line.split() for line in healthy.read_text().splitlines()]
    gen, prop, target = gates[site_index-2:site_index+1]
    assert gen[1] == prop[1] == "AND" and target[1:] == ["OR", gen[0], prop[0]]
    assert sum(g.count(gen[0])+g.count(prop[0]) for g in gates) == 4
    site = target[0]
    mutant = gates[:site_index-2]+[[site, "BUF", gen[2]]]+gates[site_index+1:]
    net = control.encoded(mutant)
    available = [g[0] for g in mutant if g[0]!=site and g[1]=="OR"]
    decoys = sorted(available, key=lambda s: digest((site+"/"+s).encode()))[:2]
    decoys.insert(rank % 3, site)
    pairs = patterns(8)
    bits = errors(net.decode(), *inputs_and_product(pairs,8))
    assert bits
    a,b = pairs[(bits & -bits).bit_length()-1]
    return healthy,net,decoys,(a,b)


def panel():
    hard8 = {r["caso"] for r in rows(DATA/"oraculo-8b.csv") if r["supplied_quadratic"]=="0"}
    hard16 = {r["caso"] for r in rows(DATA/"resultados-campana/pares.csv")
              if r["red"].endswith("_16") and r["guiada"]==r["fija"]=="0"}
    assert len(hard8)==len(hard16)==30
    cases = {}
    for r in control.checked_bank():
        case = r["caso"]
        if case in hard8 | hard16:
            healthy,net,win,w = control.build(r)
            sites = [line.split()[0] for line in win.decode().splitlines()]
            cases[case] = (healthy,net,sites,(w["a"],w["b"]))
    for rank,index in enumerate(range(78,104,5)):
        cases[f"acarreo_8_n{index:04d}"] = carry(index,rank)
    assert len(cases)==66
    return dict(sorted(cases.items(),key=lambda item:digest(("selector-dev1/"+item[0]).encode())))


def windows(gates, sites, width, limit):
    primaries = [f"{s}{k}" for s in "ab" for k in range(width)]
    result = []
    for site in sites:
        if limit:
            wires = supports(gates,site,width)[:limit]
        else:
            wires = primaries.copy()
            for name,*_ in gates:
                if name == site:
                    break
                if name != "aux_inv" and not name.startswith("p"):
                    wires.append(name)
        result.append(" ".join([site]+wires))
    return "\n".join(result)+"\n"


def manifest():
    entries = []
    for idx,(case,(healthy,net,sites,pair)) in enumerate(panel().items()):
        width = int(healthy.stem.split("_")[-1])
        gates = [line.split() for line in net.decode().splitlines()]
        entries.append(dict(case=case, design=healthy.stem, width=width, sites=sites, initial=pair,
                            mutant=digest(net), legal=digest(windows(gates,sites,width,0).encode()),
                            first="selector" if idx%2==0 else "enumeracion"))
    return entries


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    path = OUT/"panel.json"
    if path.exists():
        assert json.loads(path.read_text()) == json.loads(json.dumps(manifest()))
    else:
        write_json(path,manifest())
