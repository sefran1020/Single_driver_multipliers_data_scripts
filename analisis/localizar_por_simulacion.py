"""Rank internal drivers by restoring observed products under a constant intervention."""
import json
import time
from functools import reduce
from operator import or_
from replay_proposals import inputs_and_product, patterns
from oraculo_8b import simulate


def rank_sites(gates,width,initial):
    pairs=list(dict.fromkeys([(initial["a"],initial["b"])]+patterns(width)))
    inputs,targets=inputs_and_product(pairs,width)
    def mismatches(site,bit):
        w=simulate(gates,inputs,site,bit)
        return reduce(or_,(w[f"p{k}"]^v for k,v in enumerate(targets)))
    bad=mismatches(None,0)
    allbits=inputs["one"]
    outputs={f"p{k}" for k in range(2*width)}
    scores=[]
    prior=[]
    for i,(name,op,*pins) in enumerate(gates):
        if name not in outputs:
            alternatives=[]
            for bit in (0,allbits):
                wrong=mismatches(name,bit)
                alternatives.append(((bad&~wrong).bit_count(), -(wrong&~bad).bit_count()))
            score=max(alternatives)
            scores.append((score,i,name))
        prior.append((name,pins))
    ranked=sorted(scores,key=lambda row:(-row[0][0],-row[0][1],row[1]))
    windows=[]
    for score,i,name in ranked[:3]:
        signals=list(sorted(prior[i][1]))
        for previous,pins in reversed(prior[:i]):
            signals.extend(sorted(pins))
            signals.append(previous)
            if len(set(signals)-{"zero","one"})>=4:
                break
        signals.extend(f"{p}{j}" for p in "ab" for j in range(width))
        signals=list(dict.fromkeys(w for w in signals if w not in {"zero","one"}))[:4]
        windows.append(" ".join([name]+signals))
    return windows,bad.bit_count()


def localize(root,policy,width):
    start=time.monotonic()
    gates=[s.split() for s in (root/"mutante.tsv").read_text().splitlines()]
    windows,failing=rank_sites(gates,width,json.loads((root/"inicial.json").read_text()))
    (root/"candidatos.tsv").write_text("\n".join(windows)+"\n")
    (root/(policy+"-localizacion.json")).write_text(json.dumps(dict(ventanas=windows,fallidos=failing,
                                                                  segundos=time.monotonic()-start)))
