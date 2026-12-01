#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Moissonnage Europe PMC. Bibliotheque standard uniquement.

Principes :
  - incremental : chaque corpus garde sa borne de date dans store/etat.json,
    et on recouvre volontairement 60 jours en arriere parce que l'indexation
    d'Europe PMC est retardee pour une partie des revues ;
  - append-only : store/articles.jsonl n'est jamais reecrit, seulement complete.
    Un article deja vu est mis a jour en place (derniere version gagnante) mais
    sa premiere date de moisson est conservee -- c'est ce qui permet l'onglet
    << nouveautes du mois >> et le decoupage temporel du jeu de donnees ;
  - journal : store/journal_moisson.jsonl garde une ligne par execution et par
    corpus. Sans ce journal, aucune revue systematique vivante n'est defendable.

Exemples
  python3 harvest.py --tout                 # premier remplissage
  python3 harvest.py                        # mise a jour du mois
  python3 harvest.py --corpus legionella_doticm --depuis 2024-01-01
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import threading
from concurrent import futures

ICI = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(ICI, "store")
ARTICLES = os.path.join(STORE, "articles.jsonl")
ETAT = os.path.join(STORE, "etat.json")
JOURNAL = os.path.join(STORE, "journal_moisson.jsonl")
FULLTEXT = os.path.join(STORE, "fulltext")

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
AGENT = "EffectorLit/0.1 (pipeline de curation bibliographique; contact via le depot)"
RECOUVREMENT_JOURS = 60
PAUSE = 0.7  # s entre deux appels : Europe PMC coupe si on va plus vite

CHAMPS_GARDES = (
    "id source pmid pmcid doi title authorString journalTitle journalVolume "
    "pubYear firstPublicationDate isOpenAccess inEPMC hasTextMinedTerms "
    "citedByCount abstractText pubTypeList"
).split()


# --------------------------------------------------------------------------- io


def charger_json(chemin, defaut=None):
    if not os.path.exists(chemin):
        return defaut
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def ecrire_json(chemin, obj):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, chemin)


def charger_articles():
    """-> dict cle -> article. Cle = 'SOURCE:ID' (ex MED:12345678)."""
    out = {}
    if not os.path.exists(ARTICLES):
        return out
    with open(ARTICLES, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                a = json.loads(ligne)
            except json.JSONDecodeError:
                continue
            out[a["cle"]] = a
    return out


def ajouter_ligne(chemin, obj):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False, sort_keys=True) + "\n")


def reecrire_articles(articles):
    os.makedirs(STORE, exist_ok=True)
    tmp = ARTICLES + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for cle in sorted(articles):
            f.write(json.dumps(articles[cle], ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(tmp, ARTICLES)


# ------------------------------------------------------------------------ reseau


def appel(url, essais=6, delai=60):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    for n in range(essais):
        try:
            with urllib.request.urlopen(req, timeout=delai) as r:
                brut = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    brut = gzip.decompress(brut)
                return brut
        except OSError as e:  # couvre URLError, HTTPError, socket.timeout
            attente = 2 ** n
            print("    reseau : %s -- nouvelle tentative dans %ds" % (e, attente), file=sys.stderr)
            time.sleep(attente)
    raise RuntimeError("echec apres %d tentatives : %s" % (essais, url))


def rechercher(requete, page_size, result_type, plafond):
    """Pagination par cursorMark. Rend la liste des resultats bruts."""
    curseur = "*"
    vus = []
    while True:
        params = urllib.parse.urlencode(
            {
                "query": requete,
                "format": "json",
                "pageSize": page_size,
                "resultType": result_type,
                "cursorMark": curseur,
            }
        )
        try:
            rep = json.loads(appel("%s/search?%s" % (BASE, params)).decode("utf-8"))
        except RuntimeError as e:
            # une coupure en cours de pagination ne doit pas perdre les pages
            # deja obtenues : on rend le partiel, la prochaine execution
            # reprendra grace au recouvrement de dates.
            print("    pagination interrompue (%s) -- %d resultats conserves" % (e, len(vus)),
                  file=sys.stderr)
            return vus[:plafond]
        lot = rep.get("resultList", {}).get("result", [])
        vus.extend(lot)
        suivant = rep.get("nextCursorMark")
        total = rep.get("hitCount", 0)
        print("    %d / %d" % (len(vus), total))
        if not lot or not suivant or suivant == curseur or len(vus) >= min(total, plafond):
            break
        curseur = suivant
        time.sleep(PAUSE)
    return vus[:plafond]


def recuperer_texte_integral(pmcid, essais=2):
    """Cache le XML JATS. Rend le chemin, ou None si indisponible.

    Attention : isOpenAccess=Y ne garantit pas le texte integral. Une part des
    articles (surtout avant 2010) renvoie 500 ou 503 : ils sont dans PMC mais
    pas dans le sous-ensemble libre d'Europe PMC. On note ces identifiants dans
    store/fulltext_indisponibles.json pour ne pas les redemander chaque mois.
    """
    os.makedirs(FULLTEXT, exist_ok=True)
    cible = os.path.join(FULLTEXT, "%s.xml" % pmcid)
    if os.path.exists(cible):
        return cible
    try:
        brut = appel("%s/%s/fullTextXML" % (BASE, pmcid), essais=essais, delai=30)
    except (RuntimeError, OSError):
        return None
    if not brut or b"<article" not in brut[:4000]:
        return None
    with open(cible, "wb") as f:
        f.write(brut)
    return cible


def mode_textes(plafond, parallele=4):
    """Recupere les textes integraux manquants, par ordre de priorite de corpus
    puis du plus recent au plus ancien. Reprend ou il s'est arrete.

    Quelques fils en parallele, parce que la latence d'Europe PMC sur
    fullTextXML est de 5 a 30 s par article : en sequentiel, un rattrapage
    complet demande une nuit. Quatre fils restent polis et suffisent."""
    cfg = charger_json(os.path.join(ICI, "config", "requetes.json"))
    priorite = {c["id"]: c.get("priorite", 9) for c in cfg["corpus"]}
    indispo = set(charger_json(os.path.join(STORE, "fulltext_indisponibles.json"), []) or [])
    articles = list(charger_articles().values())

    def cle_ordre(a):
        p = min([priorite.get(c, 9) for c in a.get("corpus", [])] or [9])
        annee = int(a["pubYear"]) if str(a.get("pubYear") or "").isdigit() else 0
        return (p, -annee)

    candidats = [
        a for a in articles
        if a.get("pmcid")
        and str(a.get("inEPMC", "N")).upper() in ("Y", "YES", "TRUE")
        and a["pmcid"] not in indispo
        and not os.path.exists(os.path.join(FULLTEXT, "%s.xml" % a["pmcid"]))
    ]
    candidats.sort(key=cle_ordre)
    deja = len(os.listdir(FULLTEXT)) if os.path.isdir(FULLTEXT) else 0
    print("%d textes integraux en cache, %d candidats manquants, %d indisponibles connus"
          % (deja, len(candidats), len(indispo)))
    a_faire = [a["pmcid"] for a in candidats[:plafond]]
    ok = ko = fait = 0
    verrou = threading.Lock()

    def travail(pmcid):
        return pmcid, recuperer_texte_integral(pmcid, essais=1)

    with futures.ThreadPoolExecutor(max_workers=parallele) as pool:
        for pmcid, chemin in pool.map(travail, a_faire):
            with verrou:
                fait += 1
                if chemin:
                    ok += 1
                else:
                    ko += 1
                    indispo.add(pmcid)
                if fait % 50 == 0:
                    print("   %d/%d : %d obtenus, %d indisponibles"
                          % (fait, len(a_faire), ok, ko))
                    ecrire_json(os.path.join(STORE, "fulltext_indisponibles.json"),
                                sorted(indispo))
    ecrire_json(os.path.join(STORE, "fulltext_indisponibles.json"), sorted(indispo))
    print("termine : %d obtenus, %d indisponibles" % (ok, ko))


# ------------------------------------------------------------------------- logique


def elaguer(r):
    return {c: r.get(c) for c in CHAMPS_GARDES if r.get(c) is not None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", action="append", help="limiter a cet id de corpus (repetable)")
    ap.add_argument("--depuis", help="borne basse FIRST_PDATE, AAAA-MM-JJ")
    ap.add_argument("--jusqua", help="borne haute FIRST_PDATE, AAAA-MM-JJ")
    ap.add_argument("--tout", action="store_true", help="aucune borne de date : remplissage initial")
    ap.add_argument("--max", type=int, help="plafond de resultats par corpus")
    ap.add_argument("--sans-texte-integral", action="store_true")
    ap.add_argument("--parallele", type=int, default=4,
                    help="fils simultanes pour les textes integraux")
    ap.add_argument("--textes", action="store_true",
                    help="ne rien rechercher : completer seulement les textes integraux manquants")
    args = ap.parse_args()

    if args.textes:
        mode_textes(args.max or 500, args.parallele)
        return

    cfg = charger_json(os.path.join(ICI, "config", "requetes.json"), None)
    if cfg is None:
        sys.exit("config/requetes.json manquant")
    par = cfg["parametres"]
    corpus = cfg["corpus"]
    if args.corpus:
        corpus = [c for c in corpus if c["id"] in set(args.corpus)]
        if not corpus:
            sys.exit("aucun corpus ne correspond a %s" % args.corpus)

    etat = charger_json(ETAT, {})
    articles = charger_articles()
    print("%d articles deja en magasin" % len(articles))
    aujourdhui = dt.date.today().isoformat()
    plafond = args.max or par.get("max_par_corpus", 1000)

    nouveaux_pmcid = []
    for c in corpus:
        cid = c["id"]
        requete = c["requete"]
        if args.tout:
            borne = None
        elif args.depuis:
            borne = args.depuis
        else:
            precedent = etat.get(cid, {}).get("derniere_execution")
            if precedent:
                d = dt.date.fromisoformat(precedent) - dt.timedelta(days=RECOUVREMENT_JOURS)
                borne = d.isoformat()
            else:
                borne = None
        if borne:
            haut = args.jusqua or "3000-01-01"
            requete = "(%s) AND (FIRST_PDATE:[%s TO %s])" % (requete, borne, haut)

        print("\n== %s (%s)" % (c["libelle"], cid))
        print("   depuis %s" % (borne or "origine"))
        t0 = time.time()
        resultats = rechercher(requete, par.get("pageSize", 100), par.get("resultType", "core"), plafond)

        n_nouveaux = 0
        for r in resultats:
            cle = "%s:%s" % (r.get("source", "?"), r.get("id", "?"))
            elague = elaguer(r)
            elague["cle"] = cle
            if cle in articles:
                ancien = articles[cle]
                elague["premiere_moisson"] = ancien.get("premiere_moisson", aujourdhui)
                corpus_vus = set(ancien.get("corpus", [])) | {cid}
            else:
                elague["premiere_moisson"] = aujourdhui
                corpus_vus = {cid}
                n_nouveaux += 1
            elague["corpus"] = sorted(corpus_vus)
            elague["derniere_moisson"] = aujourdhui
            articles[cle] = elague
            if (
                par.get("texte_integral_si_libre_acces")
                and not args.sans_texte_integral
                and str(r.get("isOpenAccess", "N")).upper() in ("Y", "YES", "TRUE")
                and r.get("pmcid")
            ):
                nouveaux_pmcid.append(r["pmcid"])

        etat[cid] = {
            "derniere_execution": aujourdhui,
            "derniere_borne": borne,
            "n_resultats_derniere_execution": len(resultats),
            "n_nouveaux_derniere_execution": n_nouveaux,
            "requete": c["requete"],
        }
        ajouter_ligne(
            JOURNAL,
            {
                "date": aujourdhui,
                "corpus": cid,
                "borne_basse": borne,
                "requete_effective": requete,
                "n_resultats": len(resultats),
                "n_nouveaux": n_nouveaux,
                "duree_s": round(time.time() - t0, 1),
            },
        )
        print("   %d resultats, %d nouveaux" % (len(resultats), n_nouveaux))
        # on persiste apres chaque corpus : une coupure reseau au corpus 5
        # ne doit pas annuler les corpus 1 a 4.
        reecrire_articles(articles)
        ecrire_json(ETAT, etat)

    # textes integraux : plafonnes, le reste sera pris a la prochaine execution
    if nouveaux_pmcid:
        plafond_ft = par.get("max_texte_integral_par_execution", 150)
        a_faire = [p for p in dict.fromkeys(nouveaux_pmcid) if not os.path.exists(os.path.join(FULLTEXT, "%s.xml" % p))]
        print("\n== textes integraux : %d manquants, %d recuperes cette fois" % (len(a_faire), min(len(a_faire), plafond_ft)))
        for i, pmcid in enumerate(a_faire[:plafond_ft]):
            ok = recuperer_texte_integral(pmcid)
            if (i + 1) % 25 == 0:
                print("   %d..." % (i + 1))
            time.sleep(PAUSE if ok else 0)

    print("\n%d articles en magasin au total" % len(articles))


if __name__ == "__main__":
    main()
