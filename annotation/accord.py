#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Accord inter-annotateurs sur deux TSV du lot d'accord. Stdlib seulement.

Ce que ca calcule, et pourquoi chaque metrique est differente :

  essai      kappa de Cohen sur des ensembles d'etiquettes -> on calcule le
             kappa sur << meme ensemble exactement >> et, separement, le F1
             d'etiquettes (plus indulgent et plus informatif en multi-etiquette).
  polarite   kappa de Cohen, 4 classes. C'EST LA METRIQUE QUI COMPTE.
             Seuil a tenir : 0,75. En dessous, le guide est fautif.
  sujet      F1 d'empans, apparies par chaine de caracteres normalisee. Le kappa
             n'a pas de sens sur des empans : il n'y a pas d'ensemble fini de
             categories, donc pas d'accord par hasard calculable.

  python3 annotation/accord.py lots/accord_a.tsv lots/accord_b.tsv
"""
from __future__ import annotations

import collections
import csv
import math
import sys


def lire(chemin):
    with open(chemin, newline="", encoding="utf-8") as f:
        return {l["id_phrase"]: l for l in csv.DictReader(f, delimiter="\t")}


def ensemble(champ):
    return frozenset(x.strip().lower() for x in (champ or "").replace(",", "|").split("|") if x.strip())


def kappa(paires):
    n = len(paires)
    if not n:
        return None
    cats = sorted({x for p in paires for x in p}, key=str)
    po = sum(1 for a, b in paires if a == b) / n
    ca = collections.Counter(a for a, _ in paires)
    cb = collections.Counter(b for _, b in paires)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    return 1.0 if pe >= 1 else (po - pe) / (1 - pe)


def f1_ensembles(paires):
    """F1 micro sur des ensembles d'etiquettes : indulgent, et c'est voulu."""
    tp = fp = fn = 0
    for a, b in paires:
        tp += len(a & b)
        fp += len(b - a)
        fn += len(a - b)
    if not tp:
        return 0.0
    p = tp / (tp + fp)
    r = tp / (tp + fn)
    return 2 * p * r / (p + r)


def wilson(k, n, z=1.96):
    if not n:
        return (0, 0, 0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = (z / d) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (p, max(0, c - h), min(1, c + h))


def interpretation(k):
    if k is None:
        return "non calculable"
    for seuil, mot in ((0.80, "excellent"), (0.75, "suffisant pour publier"),
                       (0.60, "insuffisant : reviser le guide"),
                       (0.40, "mauvais : les consignes sont ambigues")):
        if k >= seuil:
            return mot
    return "nul : le schema d'etiquettes est a refaire"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = lire(sys.argv[1]), lire(sys.argv[2])
    communs = sorted(set(a) & set(b))
    if not communs:
        sys.exit("aucun id_phrase commun aux deux fichiers")
    print("%d phrases annotees par les deux personnes "
          "(%d et %d au total)" % (len(communs), len(a), len(b)))

    hors = [c for c in communs if (a[c].get("hors_perimetre") or b[c].get("hors_perimetre"))]
    if hors:
        print("  %d marquees hors perimetre par au moins une personne, exclues" % len(hors))
    communs = [c for c in communs if c not in set(hors)]

    pol = [((a[c].get("polarite") or "").strip().lower(),
            (b[c].get("polarite") or "").strip().lower()) for c in communs]
    pol = [p for p in pol if p[0] or p[1]]
    k = kappa(pol)
    acc = sum(1 for x, y in pol if x == y)
    p, lo, hi = wilson(acc, len(pol))
    print("\n== polarite (la metrique decisive)")
    print("  n = %d, accord brut %.3f [%.3f ; %.3f]" % (len(pol), p, lo, hi))
    print("  kappa de Cohen = %.3f  -> %s" % (k, interpretation(k)))
    desacc = collections.Counter((x, y) for x, y in pol if x != y)
    if desacc:
        print("  desaccords les plus frequents :")
        for (x, y), n in desacc.most_common(6):
            print("    %-10s vs %-10s : %d" % (x or "(vide)", y or "(vide)", n))

    ess = [(ensemble(a[c].get("essai")), ensemble(b[c].get("essai"))) for c in communs]
    exact = [(tuple(sorted(x)), tuple(sorted(y))) for x, y in ess]
    print("\n== essai")
    print("  kappa sur l'ensemble exact = %.3f" % kappa(exact))
    print("  F1 micro d'etiquettes      = %.3f" % f1_ensembles(ess))

    suj = [(ensemble(a[c].get("sujet")), ensemble(b[c].get("sujet"))) for c in communs]
    print("\n== sujet (empans)")
    print("  F1 micro d'empans = %.3f" % f1_ensembles(suj))
    vides = sum(1 for x, y in suj if not x and not y)
    print("  %d phrases sans sujet pour les deux (accord trivial, exclu du F1)" % vides)

    print("\nA reporter dans l'article : n, kappa de polarite avec son "
          "intervalle, F1 d'empans, et la liste des desaccords residuels.")


if __name__ == "__main__":
    main()
