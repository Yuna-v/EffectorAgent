#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extraction des revendications de preuve, phrase par phrase. Stdlib seulement.

Ce que fait ce module, et surtout ce qu'il ne fait pas.

  Il fait : decouper resumes et textes integraux en phrases etiquetees par
  section, reperer les mentions d'effecteurs connus (catalogue) et les noms
  candidats hors catalogue, apparier chaque mention avec un essai du lexique
  present dans la MEME phrase, puis affecter un niveau de preuve T1..T4.

  Il ne fait pas : decider. Toute revendication sort avec le statut << a trier >>.
  Rien n'entre dans les chiffres de la plateforme sans relecture humaine
  (curate.py). C'est la seule facon de garder le jeu de donnees citable.

Trois garde-fous valent la peine d'etre expliques :

  1. co-occurrence dans la phrase, pas dans l'article. Un article qui parle de
     40 effecteurs et fait un essai CyaA sur 3 d'entre eux produirait 40 faux
     T1 si on travaillait a l'echelle de l'article. Les appariements a l'echelle
     de l'article sont quand meme emis, mais marques portee=article et
     confiance basse : ce sont des pistes de lecture, pas des preuves.

  2. section. Une phrase d'Introduction qui dit << SidC est transloque par
     Dot/Icm >> cite les travaux d'autrui. Elle est marquee rapportee et ne peut
     pas produire une preuve de premiere main. C'est la premiere source de faux
     positifs dans ce genre de pipeline.

  3. negation. << n'a pas ete transloque >> est conserve, pas jete : un negatif
     experimental publie vaut cher et n'existe dans aucune base d'effecteurs.

  python3 extract.py [--limite N] [--sans-texte-integral]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ICI = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(ICI, "store")
ARTICLES = os.path.join(STORE, "articles.jsonl")
FULLTEXT = os.path.join(STORE, "fulltext")
CLAIMS = os.path.join(STORE, "claims.jsonl")
STATS = os.path.join(STORE, "stats_extraction.json")

ORDRE_NIVEAU = ["T1", "T2", "T3", "T4", "F", "ND"]
RANG = {n: i for i, n in enumerate(ORDRE_NIVEAU)}

SECTIONS_RAPPORTEES = ("introduction", "background", "discussion", "conclusion", "perspective")
SECTIONS_PREUVE = ("result", "method", "material", "experimental", "procedure")

# Conventions de nommage des effecteurs de Legionella : permet de reperer un
# effecteur dont on n'a pas encore le locus dans le catalogue.
MOTIF_CANDIDAT = re.compile(
    r"\b(?:lpg\d{4}|lpp\d{4}|lpl\d{4}|"
    r"(?:sid|rav|leg|ceg|vip|lem|lpn|lgt|ank|lid|mav|pde|rom|set|lne|lav|lot)"
    r"[A-Z][0-9]?)\b"
)

ABREVIATIONS = [
    "et al.", "e.g.", "i.e.", "etc.", "vs.", "cf.", "approx.", "ca.", "Fig.", "Figs.",
    "fig.", "Eq.", "Ref.", "ref.", "Dr.", "Prof.", "Mr.", "Mrs.", "sp.", "spp.",
    "subsp.", "ser.", "no.", "No.", "min.", "max.", "s.d.", "S.D.", "S.E.M.", "p.i.",
]


# ----------------------------------------------------------------- utilitaires


def charger_json(chemin, defaut=None):
    if not os.path.exists(chemin):
        return defaut
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def compiler(motifs):
    return [re.compile(m, re.IGNORECASE) for m in motifs]


def decouper_phrases(texte):
    """Decoupage naif mais protege contre les abreviations courantes."""
    t = " ".join(texte.split())
    for a in ABREVIATIONS:
        t = t.replace(a, a.replace(".", "\x00"))
    t = re.sub(r"\b([A-Z])\.", lambda m: m.group(1) + "\x00", t)  # initiales d'auteurs
    morceaux = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])", t)
    return [m.replace("\x00", ".").strip() for m in morceaux if len(m.strip()) > 25]


def classer_section(titre):
    t = (titre or "").lower()
    if not t:
        return "inconnue", False
    if t.startswith("abstract") or t == "resume":
        return "resume", False
    for mot in SECTIONS_PREUVE:
        if mot in t:
            return "resultats_methodes", False
    for mot in SECTIONS_RAPPORTEES:
        if mot in t:
            return "introduction_discussion", True
    return titre.strip()[:60].lower(), False


def texte_de(noeud):
    """Texte d'un noeud JATS, en jetant les tables, formules et legendes."""
    bouts = []
    for e in noeud.iter():
        if e.tag in ("table-wrap", "disp-formula", "inline-formula", "xref", "fig", "graphic", "tex-math"):
            continue
        if e.text:
            bouts.append(e.text)
        if e.tail:
            bouts.append(e.tail)
    return " ".join(bouts)


def unites_depuis_jats(chemin):
    """-> [(section, sous_titre, phrase)] pour un XML JATS Europe PMC."""
    try:
        racine = ET.parse(chemin).getroot()
    except ET.ParseError:
        return []
    unites = []
    corps = racine.find(".//body")
    if corps is None:
        return []
    for sec in corps.iter("sec"):
        if sec.find("sec") is not None:  # on ne traite que les feuilles
            continue
        titre_el = sec.find("title")
        titre = titre_el.text if titre_el is not None and titre_el.text else ""
        section, _ = classer_section(titre)
        for p in sec.iter("p"):
            for phrase in decouper_phrases(texte_de(p)):
                unites.append((section, titre.strip(), phrase))
    if not unites:  # articles sans <sec>
        for p in corps.iter("p"):
            for phrase in decouper_phrases(texte_de(p)):
                unites.append(("inconnue", "", phrase))
    return unites


# -------------------------------------------------------------------- moteur


class Moteur:
    def __init__(self, lexique, catalogue):
        self.systemes = {
            k: {"libelle": v["libelle"], "re": compiler(v["motifs"])}
            for k, v in lexique["systemes"].items()
        }
        self.essais = {
            k: {
                "libelle": v["libelle"],
                "niveau": v["niveau"],
                "haut_debit": v.get("haut_debit", False),
                "re": compiler(v["motifs"]),
            }
            for k, v in lexique["essais"].items()
            if not k.startswith("_")
        }
        self.negation = compiler(lexique["negation"]["motifs"])
        self.attenuation = compiler(lexique["attenuation"]["motifs"])
        self.rapporte = compiler(lexique["enonce_rapporte"]["motifs"])
        self.organismes = {
            k: compiler(v) for k, v in lexique["organismes"].items() if not k.startswith("_")
        }
        # index des alias -> id canonique ; les alias courts sont ecartes
        self.alias = {}
        for e in catalogue:
            for a in e["alias"].split("|"):
                a = a.strip()
                if len(a) >= 4:
                    self.alias.setdefault(a.lower(), e["id_canonique"])
        self.re_alias = [
            (re.compile(r"\b%s\b" % re.escape(a), re.IGNORECASE), cid)
            for a, cid in self.alias.items()
        ]

    def quels(self, index, phrase):
        return [k for k, v in index.items() if any(r.search(phrase) for r in v["re"])]

    def quelconque(self, liste, phrase):
        return any(r.search(phrase) for r in liste)

    def mentions(self, phrase):
        return sorted({cid for r, cid in self.re_alias if r.search(phrase)})

    def candidats_hors_catalogue(self, phrase):
        out = set()
        for m in MOTIF_CANDIDAT.findall(phrase):
            if m.lower() not in self.alias:
                out.add(m)
        return sorted(out)

    def organisme(self, texte):
        for nom, motifs in self.organismes.items():
            if any(r.search(texte) for r in motifs):
                return nom
        return ""


def confiance(preuves, portee):
    """Score indicatif dans [0,1]. Sert a ORDONNER la file de relecture,
    jamais a trancher. Les poids sont volontairement simples et lisibles."""
    if portee == "article":
        return 0.20
    meilleure = 0.0
    for p in preuves:
        s = 0.80
        if p["section"] == "resultats_methodes":
            s += 0.15
        elif p["section"] == "resume":
            s += 0.05
        if p["rapporte"]:
            s -= 0.35
        if p["attenuation"]:
            s -= 0.25
        if p["systemes"]:
            s += 0.10
        if p["haut_debit"]:
            s -= 0.05
        meilleure = max(meilleure, min(1.0, max(0.05, s)))
    return round(meilleure, 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limite", type=int, help="n'analyser que N articles (mise au point)")
    ap.add_argument("--sans-texte-integral", action="store_true")
    args = ap.parse_args()

    lexique = charger_json(os.path.join(ICI, "config", "lexique.json"))
    if lexique is None:
        sys.exit("config/lexique.json manquant")
    with open(os.path.join(ICI, "data", "effecteurs.tsv"), newline="", encoding="utf-8") as f:
        catalogue = list(csv.DictReader(f, delimiter="\t"))
    moteur = Moteur(lexique, catalogue)
    print("%d alias d'effecteurs, %d essais, %d systemes"
          % (len(moteur.alias), len(moteur.essais), len(moteur.systemes)))

    if not os.path.exists(ARTICLES):
        sys.exit("store/articles.jsonl manquant : lancer harvest.py d'abord")
    articles = []
    with open(ARTICLES, encoding="utf-8") as f:
        for ligne in f:
            if ligne.strip():
                articles.append(json.loads(ligne))
    if args.limite:
        articles = articles[: args.limite]
    print("%d articles a analyser" % len(articles))

    revendications = []
    stats = {
        "n_articles": len(articles),
        "n_avec_texte_integral": 0,
        "n_phrases": 0,
        "n_revendications": 0,
        "par_niveau": {},
        "par_systeme": {},
        "n_negatifs": 0,
        "candidats_hors_catalogue": {},
    }

    for n, art in enumerate(articles):
        if (n + 1) % 200 == 0:
            print("  %d / %d" % (n + 1, len(articles)))
        unites = []
        titre = art.get("title") or ""
        resume = art.get("abstractText") or ""
        if titre:
            unites.append(("resume", "Title", titre))
        for phrase in decouper_phrases(re.sub(r"<[^>]+>", " ", resume)):
            unites.append(("resume", "Abstract", phrase))
        chemin_ft = None
        if not args.sans_texte_integral and art.get("pmcid"):
            c = os.path.join(FULLTEXT, "%s.xml" % art["pmcid"])
            if os.path.exists(c):
                chemin_ft = c
                unites.extend(unites_depuis_jats(c))
                stats["n_avec_texte_integral"] += 1
        stats["n_phrases"] += len(unites)

        texte_entier = " ".join(u[2] for u in unites[:400])
        organisme = moteur.organisme(texte_entier)
        systemes_article = moteur.quels(moteur.systemes, texte_entier)

        # par effecteur -> liste de preuves
        preuves_par_eff = {}
        essais_article = set()
        for section, sous_titre, phrase in unites:
            essais = moteur.quels(moteur.essais, phrase)
            if essais:
                essais_article.update(essais)
            for cand in moteur.candidats_hors_catalogue(phrase):
                stats["candidats_hors_catalogue"][cand] = (
                    stats["candidats_hors_catalogue"].get(cand, 0) + 1
                )
            if not essais:
                continue
            effecteurs = moteur.mentions(phrase)
            if not effecteurs:
                continue
            est_rapporte = section == "introduction_discussion" or moteur.quelconque(
                moteur.rapporte, phrase
            )
            est_nie = moteur.quelconque(moteur.negation, phrase)
            est_attenue = moteur.quelconque(moteur.attenuation, phrase)
            systemes_phrase = moteur.quels(moteur.systemes, phrase)
            for eff in effecteurs:
                for cle_essai in essais:
                    e = moteur.essais[cle_essai]
                    preuves_par_eff.setdefault(eff, []).append(
                        {
                            "essai": cle_essai,
                            "essai_libelle": e["libelle"],
                            "niveau": e["niveau"],
                            "haut_debit": e["haut_debit"],
                            "section": section,
                            "sous_titre": sous_titre,
                            "phrase": phrase[:700],
                            "negation": est_nie,
                            "attenuation": est_attenue,
                            "rapporte": est_rapporte,
                            "systemes": systemes_phrase,
                        }
                    )

        # appariements a l'echelle de l'article : pistes de lecture seulement
        mentionnes_article = set(moteur.mentions(texte_entier))
        for eff in sorted(mentionnes_article - set(preuves_par_eff)):
            if not essais_article:
                continue
            preuves_par_eff[eff] = []

        for eff, preuves in preuves_par_eff.items():
            portee = "phrase" if preuves else "article"
            if preuves:
                # on garde, par niveau, la preuve la plus forte (section la plus
                # probante, non rapportee), pour que la file de relecture ne
                # repete pas 12 fois la meme chose
                meilleures = {}
                for p in preuves:
                    cle = (p["niveau"], p["essai"])
                    anc = meilleures.get(cle)
                    score = (
                        (2 if p["section"] == "resultats_methodes" else 1 if p["section"] == "resume" else 0)
                        - (2 if p["rapporte"] else 0)
                        - (1 if p["attenuation"] else 0)
                    )
                    if anc is None or score > anc[0]:
                        meilleures[cle] = (score, p)
                preuves = [v[1] for v in meilleures.values()]
                preuves.sort(key=lambda p: (RANG[p["niveau"]], -len(p["phrase"])))
                directes = [p for p in preuves if not p["rapporte"]]
                base = directes or preuves
                niveau = min((p["niveau"] for p in base), key=lambda n: RANG[n])
                nie = all(p["negation"] for p in base if p["niveau"] == niveau)
            else:
                niveau, nie = "ND", False

            cid = hashlib.sha1(("%s|%s" % (art["cle"], eff)).encode()).hexdigest()[:12]
            rev = {
                "claim_id": cid,
                "effecteur": eff,
                "article": art["cle"],
                "pmid": art.get("pmid"),
                "pmcid": art.get("pmcid"),
                "doi": art.get("doi"),
                "titre": titre,
                "revue": art.get("journalTitle"),
                "auteurs": art.get("authorString"),
                "annee": art.get("pubYear"),
                "date_publication": art.get("firstPublicationDate"),
                "libre_acces": str(art.get("isOpenAccess", "N")).upper() in ("Y", "YES", "TRUE"),
                "corpus": art.get("corpus", []),
                "premiere_moisson": art.get("premiere_moisson"),
                "organisme": organisme,
                "systemes_article": systemes_article,
                "niveau": niveau,
                "negatif": nie,
                "portee": portee,
                "texte_integral_lu": bool(chemin_ft),
                "preuves": preuves[:8],
                "confiance": confiance(preuves, portee),
                "extracteur": "regles-v1",
            }
            revendications.append(rev)
            stats["par_niveau"][niveau] = stats["par_niveau"].get(niveau, 0) + 1
            if nie:
                stats["n_negatifs"] += 1
        for s in systemes_article:
            stats["par_systeme"][s] = stats["par_systeme"].get(s, 0) + 1

    stats["n_revendications"] = len(revendications)
    stats["candidats_hors_catalogue"] = dict(
        sorted(stats["candidats_hors_catalogue"].items(), key=lambda kv: -kv[1])[:150]
    )

    os.makedirs(STORE, exist_ok=True)
    with open(CLAIMS, "w", encoding="utf-8") as f:
        for r in revendications:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    with open(STATS, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2, sort_keys=True)

    print("\n%d revendications ecrites dans %s" % (len(revendications), CLAIMS))
    print("  par niveau : %s" % stats["par_niveau"])
    print("  negatifs experimentaux : %d" % stats["n_negatifs"])
    print("  articles avec texte integral : %d / %d"
          % (stats["n_avec_texte_integral"], stats["n_articles"]))
    top = list(stats["candidats_hors_catalogue"].items())[:12]
    print("  noms candidats hors catalogue (a examiner) : %s" % top)


if __name__ == "__main__":
    main()
