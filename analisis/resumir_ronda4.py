"""Reproduce the fourth-round timing checks using only the supplementary CSVs."""
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from itertools import groupby

from resumir_controles_tiempo import DATA, read


def signed_rank_exact(differences):
    """Two-sided conditional sign test on midranks, omitting zero differences."""
    ordered = sorted((v for v in differences if v), key=abs)
    ranks = []
    for _, group in groupby(ordered, key=abs):
        values = list(group)
        first = len(ranks) + 1
        double_midrank = 2 * first + len(values) - 1
        ranks.extend((double_midrank, v > 0) for v in values)
    maximum = sum(r for r, _ in ranks)
    positive = sum(r for r, sign in ranks if sign)
    ways = [1] + [0] * maximum
    for rank, _ in ranks:
        for i in range(maximum, rank - 1, -1):
            ways[i] += ways[i - rank]
    assert sum(ways) == 2 ** len(ranks)
    tail = sum(ways[:min(positive, maximum - positive) + 1])
    return Fraction(positive, 2), min(Fraction(1), Fraction(2 * tail, 2 ** len(ranks)))


def main():
    totals = defaultdict(int)
    for r in read(DATA/"busqueda-soporte-ampliado/replay-local.csv"):
        if r["limite"] == "16":
            for key in ("local_ns", "bases_ns"):
                totals[r["politica"],key] += int(r[key])
    for policy in ("fija","guiada"):
        full = totals[policy,"local_ns"] / 30e9
        basis = totals[policy,"bases_ns"] / 30e9
        print(policy, "full, timed basis, remaining seconds:", full, basis, full-basis)
    pairs = defaultdict(dict)
    for r in read(DATA/"filtro-estratificado/corridas.csv"):
        pairs[r["caso"],r["rep"]][r["modo"]] = Decimal(r["segundos"])
    differences = defaultdict(list)
    for (case,_), times in pairs.items():
        differences[case].append(times["filtro"] - times["original"])
    assert len(differences) == 32 and all(len(v)==2 for v in differences.values())
    means = [sum(v)/2 for v in differences.values()]
    w, p = signed_rank_exact(means)
    print("32-case panel: zero differences, distinct absolute nonzero differences, W+, exact p:",
          means.count(0), len({abs(v) for v in means if v}), w, p, float(p))


if __name__ == "__main__":
    main()
