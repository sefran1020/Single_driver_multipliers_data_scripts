"""Apply the same four-divisor ABC adapter on every public transfer-panel case."""
import csv
import json
import tarfile
from concurrent.futures import ProcessPoolExecutor

from abc_eco import run,savecsv
from redes_publicas import DEST


def source(row):
    case=row["caso"]
    root=DEST/row["diseno"]
    with tarfile.open(root/(case+".tar.gz")) as archive:
        def read(member):
            return archive.extractfile(case+"/"+member).read()
        return root/"sana.tsv",read("mutante.tsv"),read("candidatos.tsv"),json.loads(read("inicial.json"))


def check(row):
    _,_,_,initial=source(row)
    request=dict(**row,ancho="16",a=initial["a"],b=initial["b"])
    return run(request,source=source,output=DEST/"abc")


def main():
    (DEST/"abc").mkdir(exist_ok=True)
    with (DEST/"extracciones.csv").open() as f:
        rows=[r for r in csv.DictReader(f) if r["detectado"]=="1"]
    assert len(rows)==12
    with ProcessPoolExecutor(max_workers=6) as pool:
        results=list(pool.map(check,rows))
    savecsv(DEST/"abc"/"corridas.csv",[{k:v for k,v in r.items() if k!="intentos"} for r in results])


if __name__=="__main__":
    main()
