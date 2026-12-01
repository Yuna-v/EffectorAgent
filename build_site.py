#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Assemble site/data.json a partir du magasin + des decisions humaines.

CE QUI NE SORT PAS. Le site est fait pour etre partage, voire publie. Rien de
la recherche non publiee n'y entre : ni la datation des effecteurs, ni les
niveaux attribues par le jeu de donnees interne, ni l'appartenance a ses
sous-ensembles. Ces colonnes restent en local, dans un catalogue enrichi que
git ignore. La constante CHAMPS_INTERNES ci-dessous en est la liste : y
toucher, c'est decider de publier quelque chose.

Le site est un fichier HTML et un fichier JSON : aucun serveur, aucune
dependance, il s'ouvre par double-clic et fonctionne hors ligne. C'est aussi ce
qui le rend archivable tel quel a cote d'un article.

Regle qui gouverne tout le fichier : une decision humaine ecrase toujours la
sortie des regles. Les decisions vivent dans store/decisions.jsonl, en
append-only, et ce script ne les ecrit jamais.

  python3 build_site.py
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import os
import re
import subprocess

ICI = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(ICI, "store")
SITE = os.path.join(ICI, "site")
ORDRE = ["T1", "T2", "T3", "T4", "F", "ND"]

# Colonnes de data/effecteurs.tsv qui ne doivent JAMAIS atteindre site/data.json.
CHAMPS_INTERNES = ("classe_anciennete", "niveau_interne", "source_interne")
RANG = {n: i for i, n in enumerate(ORDRE)}


def charger_json(chemin, defaut=None):
    if not os.path.exists(chemin):
        return defaut
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def lire_jsonl(chemin):
    if not os.path.exists(chemin):
        return []
    out = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne:
                try:
                    out.append(json.loads(ligne))
                except json.JSONDecodeError:
                    pass
    return out


def nettoyer(texte):
    """Titres Europe PMC : balises italiques echappees a retirer."""
    if not texte:
        return ""
    t = html.unescape(str(texte))
    t = re.sub(r"<[^>]+>", "", t)
    return " ".join(t.split())


def version_depot():
    try:
        return subprocess.check_output(
            ["git", "-C", ICI, "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL
        ).decode().strip()
    except Exception:
        return "hors depot"


def main():
    niveaux = charger_json(os.path.join(ICI, "config", "niveaux.json"))
    lexique = charger_json(os.path.join(ICI, "config", "lexique.json"))
    requetes = charger_json(os.path.join(ICI, "config", "requetes.json"))
    with open(os.path.join(ICI, "data", "effecteurs.tsv"), newline="", encoding="utf-8") as f:
        catalogue = {l["id_canonique"]: l for l in csv.DictReader(f, delimiter="\t")}

    # Les libelles d'essais sont figes dans claims.jsonl au moment de
    # l'extraction. On les re-resout ici depuis le lexique : la config reste
    # la source unique, et renommer un essai ne demande pas de tout reextraire.
    libelles_essais_src = {
        k: v["libelle"] for k, v in lexique["essais"].items() if not k.startswith("_")
    }

    claims = lire_jsonl(os.path.join(STORE, "claims.jsonl"))
    decisions_brutes = lire_jsonl(os.path.join(STORE, "decisions.jsonl"))
    etat = charger_json(os.path.join(STORE, "etat.json"), {}) or {}
    journal = lire_jsonl(os.path.join(STORE, "journal_moisson.jsonl"))
    stats_extraction = charger_json(os.path.join(STORE, "stats_extraction.json"), {}) or {}

    # derniere decision par revendication
    decisions = {}
    for d in decisions_brutes:
        if d.get("claim_id"):
            decisions[d["claim_id"]] = d

    revendications = []
    for c in claims:
        d = decisions.get(c["claim_id"])
        niveau_final = c["niveau"]
        statut = "a_trier"
        note, curateur, date_decision = "", "", ""
        if d:
            statut = d.get("statut", "a_trier")
            note = d.get("note", "") or ""
            curateur = d.get("curateur", "") or ""
            date_decision = d.get("date", "") or ""
            if d.get("niveau_corrige"):
                niveau_final = d["niveau_corrige"]
        eff = catalogue.get(c["effecteur"], {})
        preuves = []
        for p in c.get("preuves", [])[:3]:
            preuves.append(
                {
                    "essai": p["essai"],
                    "libelle": libelles_essais_src.get(p["essai"], p["essai_libelle"]),
                    "niveau": p["niveau"],
                    "section": p["section"],
                    "titre_section": p.get("sous_titre", "")[:60],
                    "phrase": p["phrase"][:450],
                    "neg": bool(p["negation"]),
                    "att": bool(p["attenuation"]),
                    "rap": bool(p["rapporte"]),
                }
            )
        revendications.append(
            {
                "id": c["claim_id"],
                "eff": c["effecteur"],
                "gene": eff.get("nom_gene", ""),
                "sys_attendu": eff.get("systeme_attendu", ""),
                "pmid": c.get("pmid") or "",
                "pmcid": c.get("pmcid") or "",
                "doi": c.get("doi") or "",
                "titre": nettoyer(c.get("titre")),
                "revue": nettoyer(c.get("revue")),
                "auteurs": (c.get("auteurs") or "")[:220],
                "annee": int(c["annee"]) if str(c.get("annee") or "").isdigit() else None,
                "oa": bool(c.get("libre_acces")),
                "org": c.get("organisme") or "",
                "sys": c.get("systemes_article") or [],
                "niveau_auto": c["niveau"],
                "niveau": niveau_final,
                "neg": bool(c.get("negatif")),
                "portee": c.get("portee"),
                "ft": bool(c.get("texte_integral_lu")),
                "conf": c.get("confiance", 0),
                "statut": statut,
                "note": note,
                "curateur": curateur,
                "date_decision": date_decision,
                "nouveau": c.get("premiere_moisson", ""),
                "preuves": preuves,
            }
        )

    # agregation par effecteur : seules les revendications relues comptent dans
    # le niveau << etabli >>. Le niveau automatique est montre a part.
    effecteurs = {}
    for cid, e in catalogue.items():
        effecteurs[cid] = {
            "id": cid,
            "gene": e.get("nom_gene", ""),
            "alias": [a for a in e.get("alias", "").split("|") if a],
            "org": e.get("organisme", ""),
            "sys": e.get("systeme_attendu", ""),
            "niveau_etabli": None,
            "niveau_auto": None,
            "n_rev": 0,
            "n_validees": 0,
            "n_a_trier": 0,
            "n_negatives": 0,
            "annee_min": None,
            "annee_max": None,
            "essais": [],
            "articles": [],
        }
    for r in revendications:
        e = effecteurs.setdefault(
            r["eff"],
            {
                "id": r["eff"], "gene": r["gene"], "alias": [r["eff"]], "org": r["org"],
                "sys": "",
                "niveau_etabli": None, "niveau_auto": None, "n_rev": 0, "n_validees": 0,
                "n_a_trier": 0, "n_negatives": 0, "annee_min": None, "annee_max": None,
                "essais": [], "articles": [],
            },
        )
        if r["statut"] == "rejetee":
            continue
        e["n_rev"] += 1
        if r["statut"] in ("validee", "corrigee"):
            e["n_validees"] += 1
            if e["niveau_etabli"] is None or RANG[r["niveau"]] < RANG[e["niveau_etabli"]]:
                e["niveau_etabli"] = r["niveau"]
        if r["statut"] == "a_trier":
            e["n_a_trier"] += 1
        if r["neg"]:
            e["n_negatives"] += 1
        if e["niveau_auto"] is None or RANG[r["niveau_auto"]] < RANG[e["niveau_auto"]]:
            e["niveau_auto"] = r["niveau_auto"]
        if r["annee"]:
            e["annee_min"] = r["annee"] if e["annee_min"] is None else min(e["annee_min"], r["annee"])
            e["annee_max"] = r["annee"] if e["annee_max"] is None else max(e["annee_max"], r["annee"])
        for p in r["preuves"]:
            if p["essai"] not in e["essais"]:
                e["essais"].append(p["essai"])
        if r["pmid"] and r["pmid"] not in e["articles"]:
            e["articles"].append(r["pmid"])

    libelles_essais = {
        k: {
            "libelle": v["libelle"],
            "niveau": v["niveau"],
            "categorie": v.get("categorie", "calcul"),
            "abrege": v.get("abrege", k),
            "ordre": v.get("ordre", 99),
        }
        for k, v in lexique["essais"].items()
        if not k.startswith("_")
    }
    libelles_systemes = {k: v["libelle"] for k, v in lexique["systemes"].items() if not k.startswith("_")}

    data = {
        "meta": {
            "construit_le": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "version_depot": version_depot(),
            "n_effecteurs": len(effecteurs),
            "n_revendications": len(revendications),
            "n_articles": len({r["pmid"] or r["id"] for r in revendications}),
            "n_decisions": len(decisions),
            "corpus": [{"id": c["id"], "libelle": c["libelle"]} for c in requetes["corpus"]],
            "etat_moisson": etat,
            "journal_moisson": journal[-20:],
            "stats_extraction": {
                k: v for k, v in stats_extraction.items() if k != "candidats_hors_catalogue"
            },
            "candidats_hors_catalogue": list(
                (stats_extraction.get("candidats_hors_catalogue") or {}).items()
            )[:60],
        },
        "niveaux": niveaux["niveaux"],
        "ordre_niveaux": ORDRE,
        "statuts": niveaux["statuts_curation"],
        "essais": libelles_essais,
        "systemes": libelles_systemes,
        "effecteurs": sorted(effecteurs.values(), key=lambda e: e["id"]),
        "revendications": sorted(
            revendications, key=lambda r: (RANG[r["niveau"]], -(r["annee"] or 0), r["eff"])
        ),
    }

    os.makedirs(SITE, exist_ok=True)
    cible = os.path.join(SITE, "data.json")
    with open(cible, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    # Le meme contenu en .js : un navigateur refuse fetch() depuis file://,
    # donc la page charge data.js par <script> et s'ouvre par double-clic,
    # sans serveur. data.json reste la pour les autres usages (R, pandas, API).
    with open(os.path.join(SITE, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.EFFECTORLIT = ")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    taille = os.path.getsize(cible) / 1e6
    print("ecrit %s et site/data.js (%.1f Mo)" % (cible, taille))
    print("  %d effecteurs, %d revendications, %d decisions humaines"
          % (len(effecteurs), len(revendications), len(decisions)))
    a_trier = sum(1 for r in revendications if r["statut"] == "a_trier")
    print("  %d revendications a trier" % a_trier)


if __name__ == "__main__":
    main()
