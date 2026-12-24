"""Check adapter receipts, archived patches, and proof-checker completion."""
import csv
import hashlib
import json
import tarfile
from pathlib import Path

DATA=Path(__file__).resolve().parents[1]/"datos"


def audit():
    dirs=DATA/"abc-eco-divisores"
    with (dirs/"corridas.csv").open() as f:
        trials=[(DATA/"abc-eco" if r["divisores"]=="cuatro" else dirs,r) for r in csv.DictReader(f)]
    public=DATA/"redes-publicas/abc"
    with (public/"corridas.csv").open() as f:
        trials.extend((public,r) for r in csv.DictReader(f))
    assert len(trials)==306
    certified=0
    for folder,r in trials:
        case=r["caso"]
        receipt=json.loads((folder/(case+".json")).read_text())
        assert receipt["estado"]==r["estado"]
        if r["estado"]!="equivalente":
            continue
        verdict=receipt["intentos"][-1]["check"]
        assert verdict["estado"]=="certificado" and verdict["motor"]=="AMulet2+Pacheck2"
        assert float(r["segundos"])<=60
        with tarfile.open(folder/(case+".tar.gz")) as archive:
            patch=archive.extractfile("patch.tsv").read()
            assert hashlib.sha256(patch).hexdigest()==verdict["sha256"]
            assert archive.getmember("proof/prueba.pac").size>0
            assert archive.getmember("proof/pacheck.log").size>0
        certified+=1
    print(len(trials),"ABC receipts;",certified,"checked patch archives.")


if __name__=="__main__":
    audit()
