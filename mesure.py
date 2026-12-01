#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mesure la qualite de l'extraction automatique sur les lots aleatoires.

Trois chiffres, et un seul est publiable.

  precision globale    sur le lot aleatoire uniquement. Intervalle de Wilson,
                       qui se comporte correctement quand n est petit ou que la
                       proportion frole 1 -- contrairement a l'intervalle normal
                       qu'on voit partout et qui donne des bornes au-dela de 1.

  precision par niveau  le chiffre qui compte vraiment : la precision sur T1 est
                       ce qui decide si la colonne << preuve etablie >> vaut
                       quelque chose. Elle est toujours plus basse qu'on espere.

  accord inter-annotateurs  kappa de Cohen sur les revendications relues deux
                       fois. Sans lui, la precision n'a pas d'echelle : si deux
                       humains ne sont d'accord qu'a 0,6, un classifieur a 0,85
                       de precision apparente est suspect.

Le rappel n'est PAS mesurable ici : il faudrait un lot d'articles lus
integralement a la main, independamment du pipeline. Le protocole pour le faire
est decrit dans docs/plateforme_litterature_effecteurs.md.

  python3 mesure.py
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(ICI, "store")
ORDRE = ["T1", "T2", "T3", "T4", "F", "ND"]


def lire_jsonl(chemin):
    if not os.path.exists(chemin):
        return []
    out = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            if ligne.strip():
                try:
                    out.append(json.loads(ligne))
                except json.JSONDecodeError:
                    pass
    return out


def wilson(succes, n, z=1.96):
    """Intervalle de confiance de Wilson pour une proportion."""
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = succes / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    demi = (z / d) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (p, max(0.0, centre - demi), min(1.0, centre + demi))


def kappa_cohen(paires):
    """paires : liste de (etiquette_a, etiquette_b)."""
    n = len(paires)
    if n == 0:
        return None
    categories = sorted({x for p in paires for x in p})
    accord = sum(1 for a, b in paires if a == b) / n
    ca = collections.Counter(a for a, _ in paires)
    cb = collections.Counter(b for _, b in paires)
    hasard = sum((ca[c] / n) * (cb[c] / n) for c in categories)
    if hasard >= 1:
        return 1.0
    return (accord - hasard) / (1 - hasard)


def main():
    decisions = lire_jsonl(os.path.join(STORE, "decisions.jsonl"))
    if not decisions:
        sys.exit("aucune decision dans store/decisions.jsonl : lancer curate.py --eval 300")

    # derniere decision par (curateur, revendication) pour pouvoir calculer kappa
    par_curateur = collections.defaultdict(dict)
    for d in decisions:
        if d.get("statut") == "annulee":
            par_curateur[d.get("curateur", "?")].pop(d.get("annule"), None)
            continue
        par_curateur[d.get("curateur", "?")][d["claim_id"]] = d

    # vue aplatie, derniere decision toutes personnes confondues
    derniere = {}
    for d in decisions:
        if d.get("statut") == "annulee":
            derniere.pop(d.get("annule"), None)
        else:
            derniere[d["claim_id"]] = d

    lots = collections.Counter(d.get("lot", "?") for d in derniere.values())
    print("decisions par lot : %s" % dict(lots))

    aleatoires = [d for d in derniere.values() if str(d.get("lot", "")).startswith("eval-aleatoire")]
    if not aleatoires:
        print("\nAUCUN lot aleatoire. Les decisions existantes viennent de la file de")
        print("relecture, qui est biaisee par le score des regles : elles font avancer")
        print("la base mais ne mesurent rien. Lancer : make eval")
    else:
        print("\n== Precision des regles, lot aleatoire (n = %d)" % len(aleatoires))
        bons = [d for d in aleatoires if d["statut"] in ("validee", "corrigee")]
        justes = [d for d in aleatoires if d["statut"] == "validee"]
        p, lo, hi = wilson(len(justes), len(aleatoires))
        print("  niveau exactement correct      : %.3f  [%.3f ; %.3f]" % (p, lo, hi))
        p, lo, hi = wilson(len(bons), len(aleatoires))
        print("  revendication reelle, niveau +- : %.3f  [%.3f ; %.3f]" % (p, lo, hi))
        rejets = sum(1 for d in aleatoires if d["statut"] == "rejetee")
        a_lire = sum(1 for d in aleatoires if d["statut"] == "a_lire")
        print("  faux positifs                  : %d (%.1f %%)"
              % (rejets, 100.0 * rejets / len(aleatoires)))
        print("  indecidables sans lecture      : %d" % a_lire)

        print("\n== Precision par niveau propose")
        print("  %-6s %5s %8s   %s" % ("niveau", "n", "precis.", "IC 95 %"))
        for nv in ORDRE:
            lot = [d for d in aleatoires if d.get("niveau_auto") == nv]
            if not lot:
                continue
            ok = sum(1 for d in lot if d["statut"] == "validee")
            p, lo, hi = wilson(ok, len(lot))
            print("  %-6s %5d %8.3f   [%.3f ; %.3f]" % (nv, len(lot), p, lo, hi))

        print("\n== Ou va le niveau quand un humain le corrige")
        conf = collections.Counter()
        for d in aleatoires:
            if d["statut"] == "corrigee":
                conf[(d.get("niveau_auto"), d.get("niveau_corrige"))] += 1
        if conf:
            for (a, b), n in conf.most_common():
                print("  %s -> %s : %d" % (a, b, n))
        else:
            print("  aucune correction de niveau enregistree")

    # accord inter-annotateurs
    curateurs = [c for c in par_curateur if c != "?"]
    if len(curateurs) >= 2:
        print("\n== Accord inter-annotateurs")
        for i in range(len(curateurs)):
            for j in range(i + 1, len(curateurs)):
                a, b = curateurs[i], curateurs[j]
                communs = set(par_curateur[a]) & set(par_curateur[b])
                if len(communs) < 10:
                    continue
                paires_statut = [(par_curateur[a][c]["statut"], par_curateur[b][c]["statut"])
                                 for c in communs]
                def niveau_final(d):
                    return d.get("niveau_corrige") or d.get("niveau_auto")
                paires_niveau = [(niveau_final(par_curateur[a][c]), niveau_final(par_curateur[b][c]))
                                 for c in communs]
                print("  %s / %s, n = %d" % (a, b, len(communs)))
                print("     kappa sur le statut : %.3f" % kappa_cohen(paires_statut))
                print("     kappa sur le niveau : %.3f" % kappa_cohen(paires_niveau))
    else:
        print("\n== Accord inter-annotateurs")
        print("  un seul annotateur (%s). Pour un article, il faut un second lot" % (curateurs or ["?"])[0])
        print("  double-annote : 150 revendications relues par deux personnes,")
        print("  en aveugle, puis kappa. C'est la metrique que les relecteurs demandent.")

    print("\n== Volume")
    claims = lire_jsonl(os.path.join(STORE, "claims.jsonl"))
    print("  %d revendications, %d decidees (%.1f %%)"
          % (len(claims), len(derniere), 100.0 * len(derniere) / max(1, len(claims))))


if __name__ == "__main__":
    main()
