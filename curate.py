#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""File de relecture au terminal. Append-only, jamais destructif.

Deux modes, et la distinction compte pour la publication :

  --file     (defaut) les revendications les plus prometteuses d'abord. C'est
             la curation utile : on remplit la base vite. Mais les etiquettes
             produites sont BIAISEES (on a relu ce que les regles trouvaient
             bon), donc elles ne mesurent pas la precision des regles.

  --eval N   tirage aleatoire uniforme parmi les revendications non decidees.
             Lent et ingrat, mais c'est le SEUL lot qui autorise a ecrire
             << precision 0,87 (IC 95 % 0,81-0,92) sur un echantillon aleatoire
             de 300 >>. Sans ce lot, aucun chiffre de qualite n'est defendable,
             et c'est exactement ce que les bases d'effecteurs existantes ne
             publient pas.

Touches : v valide / c corrige le niveau / r rejette / l a lire / espace passe
          / u annule la derniere decision / q quitte

  python3 curate.py
  python3 curate.py --eval 300 --curateur fx
  python3 curate.py --effecteur lpg2444
"""
from __future__ import annotations

import argparse
import datetime as dt
import getpass
import json
import os
import random
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(ICI, "store")
CLAIMS = os.path.join(STORE, "claims.jsonl")
DECISIONS = os.path.join(STORE, "decisions.jsonl")
ORDRE = ["T1", "T2", "T3", "T4", "F", "ND"]
RANG = {n: i for i, n in enumerate(ORDRE)}

G = "\033[1m"; D = "\033[0m"; J = "\033[33m"; V = "\033[32m"; R = "\033[31m"; GR = "\033[90m"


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


def ajouter(obj):
    os.makedirs(STORE, exist_ok=True)
    with open(DECISIONS, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False, sort_keys=True) + "\n")


def surligner(phrase, motifs_cles):
    out = phrase
    for m in motifs_cles:
        out = re.sub(r"(%s)" % re.escape(m), J + r"\1" + D, out, flags=re.IGNORECASE)
    return out


def afficher(r, n, total, niveaux):
    print("\n" + "=" * 78)
    nv = r["niveau"]
    print("%s[%d/%d]%s  %s%s%s  %s  %s(confiance %.2f, portee %s)%s"
          % (G, n, total, D, G, r["effecteur"], D,
             niveaux.get(nv, {}).get("libelle", nv), GR, r.get("confiance", 0), r.get("portee"), D))
    print("%s%s%s" % (G, nv, D), end="  ")
    print("%s%s%s" % (GR, r.get("organisme") or "organisme ?", D), end="  ")
    print("%s%s%s" % (GR, ", ".join(r.get("systemes_article") or []) or "systeme ?", D))
    print("%s%s (%s, %s)%s" % (GR, (r.get("titre") or "")[:150], r.get("revue") or "?",
                               r.get("annee") or "?", D))
    ids = []
    if r.get("pmid"):
        ids.append("https://europepmc.org/article/MED/%s" % r["pmid"])
    if r.get("doi"):
        ids.append("doi:%s" % r["doi"])
    print("%s%s%s" % (GR, "  ".join(ids), D))
    if r.get("negatif"):
        print("%s  resultat NEGATIF (non transloque / non secrete) %s" % (R, D))
    print("-" * 78)
    for p in r.get("preuves", [])[:4]:
        drapeaux = []
        if p["rapporte"]:
            drapeaux.append("rapporte")
        if p["attenuation"]:
            drapeaux.append("attenue")
        if p["negation"]:
            drapeaux.append("nie")
        if p.get("haut_debit"):
            drapeaux.append("haut debit")
        print("  %s%s%s  %s  %s%s%s"
              % (V, p["niveau"], D, p["essai_libelle"],
                 GR, "[%s / %s]" % (p["section"], " ".join(drapeaux) or "direct"), D))
        print("     %s" % surligner(p["phrase"][:420], [r["effecteur"]]))
    if not r.get("preuves"):
        print("  %saucune phrase appariee : l'effecteur et un essai sont dans l'article"
              " mais jamais dans la meme phrase. A lire ou a rejeter.%s" % (GR, D))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eval", type=int, metavar="N", help="lot aleatoire de N revendications")
    ap.add_argument("--curateur", default=getpass.getuser())
    ap.add_argument("--effecteur", help="ne relire que cet effecteur")
    ap.add_argument("--niveau", help="ne relire que ce niveau automatique (T1, T2, ...)")
    ap.add_argument("--graine", type=int, default=20261201)
    args = ap.parse_args()

    niveaux = json.load(open(os.path.join(ICI, "config", "niveaux.json"), encoding="utf-8"))["niveaux"]
    claims = lire_jsonl(CLAIMS)
    if not claims:
        sys.exit("store/claims.jsonl manquant : lancer extract.py")
    deja = {d["claim_id"] for d in lire_jsonl(DECISIONS)}
    restantes = [c for c in claims if c["claim_id"] not in deja]
    if args.effecteur:
        restantes = [c for c in restantes if c["effecteur"] == args.effecteur]
    if args.niveau:
        restantes = [c for c in restantes if c["niveau"] == args.niveau]

    if args.eval:
        random.Random(args.graine).shuffle(restantes)
        restantes = restantes[: args.eval]
        lot = "eval-aleatoire-%d" % args.graine
        print("lot d'evaluation : %d revendications tirees au hasard (graine %d)"
              % (len(restantes), args.graine))
    else:
        restantes.sort(key=lambda c: (RANG[c["niveau"]], -c.get("confiance", 0)))
        lot = "file"
        print("file de relecture : %d revendications non decidees sur %d"
              % (len(restantes), len(claims)))

    total = len(restantes)
    derniere = None
    for n, r in enumerate(restantes, 1):
        afficher(r, n, total, niveaux)
        while True:
            try:
                rep = input("\n  [v]alide  [c]orrige  [r]ejette  [l]it plus tard  "
                            "[espace]passe  [u]annule  [q]uitte > ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\ninterrompu.")
                return
            if rep in ("q", "quit"):
                print("\narret. %d decisions dans %s" % (len(deja), DECISIONS))
                return
            if rep == "u":
                if derniere:
                    ajouter({**derniere, "statut": "annulee", "date": dt.date.today().isoformat(),
                             "annule": derniere["claim_id"]})
                    print("  decision precedente annulee (ligne d'annulation ajoutee).")
                    derniere = None
                else:
                    print("  rien a annuler dans cette session.")
                continue
            if rep in ("", " "):
                break
            if rep in ("v", "r", "l"):
                statut = {"v": "validee", "r": "rejetee", "l": "a_lire"}[rep]
                niveau_corrige = None
            elif rep == "c":
                nv = input("  niveau correct (%s) > " % "/".join(ORDRE)).strip().upper()
                if nv not in RANG:
                    print("  niveau inconnu.")
                    continue
                statut, niveau_corrige = "corrigee", nv
            else:
                print("  touche inconnue.")
                continue
            note = input("  note (entree pour aucune) > ").strip()
            d = {
                "claim_id": r["claim_id"],
                "effecteur": r["effecteur"],
                "article": r["article"],
                "statut": statut,
                "niveau_auto": r["niveau"],
                "niveau_corrige": niveau_corrige,
                "note": note,
                "curateur": args.curateur,
                "lot": lot,
                "date": dt.date.today().isoformat(),
            }
            ajouter(d)
            derniere = d
            deja.add(r["claim_id"])
            print("  %s%s%s enregistre." % (V, statut, D))
            break

    print("\nfile epuisee. %d decisions au total." % len(deja))


if __name__ == "__main__":
    main()
