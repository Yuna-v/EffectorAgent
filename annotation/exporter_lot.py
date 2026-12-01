#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exporte un lot de phrases a annoter, en TSV annotable dans un tableur.

Pourquoi un TSV et pas un outil d'annotation : pour 600 phrases, un tableur fait
le travail, le fichier se versionne dans git, se diffuse tel quel avec l'article
et sera lisible dans dix ans. Un serveur d'annotation serait du temps perdu.

Trois sortes de lots, et la difference n'est pas cosmetique :

  --lot zero        50 phrases pour ecrire le guide. A JETER ensuite.
  --lot principal   echantillon STRATIFIE sur (niveau propose x section x
                    negation). Sans stratification, 85 % du lot serait du T4 et
                    le modele n'aurait presque aucun T1 a apprendre.
  --lot accord      sous-ensemble d'un lot deja exporte, EN AVEUGLE : les
                    colonnes de proposition automatique sont retirees. Voir la
                    proposition de la machine avant d'annoter detruit le kappa.

  python3 annotation/exporter_lot.py --n 600 --lot principal --graine 2
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import random
import sys

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ICI, "store")
LOTS = os.path.join(ICI, "annotation", "lots")

COLONNES_ANNOTATION = ["essai", "sujet", "polarite", "hors_perimetre", "commentaire"]
COLONNES_CONTEXTE = [
    "id_phrase", "claim_id", "effecteur_candidat", "section", "titre_section",
    "phrase", "pmid", "annee", "revue",
]
COLONNES_PROPOSITION = ["essai_propose", "niveau_propose", "confiance", "drapeaux_auto"]


def lire_jsonl(chemin):
    if not os.path.exists(chemin):
        sys.exit("manquant : %s" % chemin)
    out = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            if ligne.strip():
                out.append(json.loads(ligne))
    return out


def unites(claims):
    """Une ligne par (revendication, phrase). Les doublons de phrase exacte sont
    ecartes : annoter deux fois la meme phrase gonfle artificiellement l'accord."""
    vues = set()
    out = []
    for c in claims:
        for i, p in enumerate(c.get("preuves", [])):
            cle = p["phrase"][:200]
            if cle in vues:
                continue
            vues.add(cle)
            drap = []
            if p["negation"]:
                drap.append("negation")
            if p["attenuation"]:
                drap.append("attenuation")
            if p["rapporte"]:
                drap.append("rapporte")
            out.append(
                {
                    "id_phrase": "%s-%d" % (c["claim_id"], i),
                    "claim_id": c["claim_id"],
                    "effecteur_candidat": c["effecteur"],
                    "section": p["section"],
                    "titre_section": p.get("sous_titre", ""),
                    "phrase": p["phrase"],
                    "pmid": c.get("pmid") or "",
                    "annee": c.get("annee") or "",
                    "revue": c.get("revue") or "",
                    "essai_propose": p["essai"],
                    "niveau_propose": p["niveau"],
                    "confiance": c.get("confiance", 0),
                    "drapeaux_auto": "|".join(drap),
                    "_strate": (p["niveau"], p["section"], "neg" if p["negation"] else "pos"),
                }
            )
    return out


def tirer_stratifie(lignes, n, rng):
    """Repartition proportionnelle avec plancher : chaque strate non vide donne
    au moins une ligne, pour que les classes rares existent dans le lot."""
    par_strate = collections.defaultdict(list)
    for l in lignes:
        par_strate[l["_strate"]].append(l)
    strates = sorted(par_strate, key=lambda s: -len(par_strate[s]))
    total = len(lignes)
    quotas = {}
    for s in strates:
        quotas[s] = max(1, round(n * len(par_strate[s]) / total))
    # ajustement pour retomber sur n
    while sum(quotas.values()) > n and len(quotas) > 1:
        s = max(quotas, key=lambda s: quotas[s])
        if quotas[s] <= 1:
            break
        quotas[s] -= 1
    while sum(quotas.values()) < n:
        s = max(strates, key=lambda s: len(par_strate[s]) - quotas[s])
        if quotas[s] >= len(par_strate[s]):
            break
        quotas[s] += 1
    out = []
    for s in strates:
        lot = par_strate[s][:]
        rng.shuffle(lot)
        out.extend(lot[: quotas[s]])
    rng.shuffle(out)
    return out[:n]


def ecrire(chemin, lignes, colonnes):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for l in lignes:
            w.writerow({**{c: "" for c in COLONNES_ANNOTATION}, **l})
    print("ecrit %s (%d lignes)" % (chemin, len(lignes)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lot", required=True, choices=["zero", "principal", "accord", "actif"])
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--graine", type=int, default=1)
    ap.add_argument("--depuis-lot", help="pour --lot accord : nom du lot source")
    ap.add_argument("--annotateurs", default="a,b", help="pour --lot accord")
    args = ap.parse_args()

    rng = random.Random(args.graine)
    claims = lire_jsonl(os.path.join(STORE, "claims.jsonl"))
    toutes = unites(claims)
    print("%d phrases candidates (doublons exacts ecartes)" % len(toutes))
    if not toutes:
        sys.exit("aucune phrase : lancer harvest.py --textes puis extract.py")

    if args.lot == "accord":
        if not args.depuis_lot:
            sys.exit("--lot accord exige --depuis-lot")
        src = os.path.join(LOTS, "%s.tsv" % args.depuis_lot)
        if not os.path.exists(src):
            sys.exit("lot source introuvable : %s" % src)
        with open(src, newline="", encoding="utf-8") as f:
            lignes = list(csv.DictReader(f, delimiter="\t"))
        rng.shuffle(lignes)
        lot = lignes[: args.n]
        # en aveugle : on retire les propositions automatiques
        colonnes = COLONNES_CONTEXTE + COLONNES_ANNOTATION
        for nom in args.annotateurs.split(","):
            ecrire(os.path.join(LOTS, "accord_%s.tsv" % nom.strip()), lot, colonnes)
        print("exporte en aveugle : ni essai_propose, ni niveau_propose, ni confiance.")
        return

    if args.lot == "zero":
        rng.shuffle(toutes)
        lot = toutes[: args.n]
    else:
        lot = tirer_stratifie(toutes, args.n, rng)

    colonnes = COLONNES_CONTEXTE + COLONNES_ANNOTATION + COLONNES_PROPOSITION
    ecrire(os.path.join(LOTS, "%s.tsv" % args.lot), lot, colonnes)

    strates = collections.Counter(l["niveau_propose"] for l in lot)
    print("  composition par niveau propose : %s" % dict(strates))
    print("  sections : %s" % dict(collections.Counter(l["section"] for l in lot)))
    if args.lot == "zero":
        print("\nRappel : les phrases du lot zero servent a ECRIRE le guide.")
        print("Elles ne doivent pas entrer dans l'entrainement ni dans le test.")


if __name__ == "__main__":
    main()
