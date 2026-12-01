#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Etape 2 : affiner un encodeur biomedical sur les phrases annotees.

A NE LANCER QU'APRES avoir annote (lot principal >= 500 phrases) et mesure
l'accord inter-annotateurs. Avant, il n'y a rien a entrainer et rien a comparer.

Contrairement au reste du dossier, ce script a des dependances :
    pip install torch transformers scikit-learn
Il tourne en quelques minutes sur le CPU du Mac pour 600 phrases. Jean-Zay n'est
utile que pour faire passer un grand modele ouvert en PRE-annotation sur du
texte integral a grande echelle, pas pour cet affinage-la.

Trois exigences qui ne sont pas negociables, et que le script impose :

  1. DECOUPAGE PAR ARTICLE. Deux phrases du meme article ne tombent jamais de
     part et d'autre. Sinon le modele apprend le style d'une equipe et le score
     est faux -- l'equivalent textuel de la fuite par homologie.
  2. DEUX REFERENCES. Les regles actuelles, et une regression logistique sur
     sacs de mots. Si l'encodeur ne les bat pas, le resultat utile est ce
     constat, pas le modele.
  3. ABSTENTION. Le modele doit pouvoir se taire. Le seuil est choisi pour une
     precision cible sur la classe forte ; le reste part en relecture humaine.

  python3 annotation/entrainer.py --lot annotation/lots/principal.tsv
  python3 annotation/entrainer.py --lot ... --decoupage temporel
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import random
import sys

MODELE_DEFAUT = "microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext"
POLARITES = ["demontre", "nie", "attenue", "rapporte"]


def charger(chemin):
    with open(chemin, newline="", encoding="utf-8") as f:
        lignes = [l for l in csv.DictReader(f, delimiter="\t")]
    gardees = [
        l for l in lignes
        if (l.get("polarite") or "").strip().lower() in POLARITES
        and not (l.get("hors_perimetre") or "").strip()
    ]
    print("%d lignes, %d annotees et dans le perimetre" % (len(lignes), len(gardees)))
    if len(gardees) < 100:
        sys.exit("moins de 100 phrases annotees : annoter d'abord (voir guide_annotation.md)")
    return gardees


def entree(l):
    """Phrase + en-tete de section. L'etude CONSORT montre que prependre
    l'en-tete de section ameliore nettement la classification au niveau de la
    phrase ; c'est gratuit, on le fait."""
    return "%s | %s : %s" % (
        l.get("section", "inconnue"),
        (l.get("titre_section") or "")[:60],
        l["phrase"],
    )


def decouper(lignes, mode, graine=1):
    """Rend (entrainement, test). Jamais deux phrases du meme article des deux
    cotes, quel que soit le mode."""
    par_article = collections.defaultdict(list)
    for l in lignes:
        par_article[l.get("pmid") or l["id_phrase"]].append(l)
    articles = list(par_article)
    if mode == "temporel":
        def annee(a):
            v = par_article[a][0].get("annee") or "0"
            return int(v) if str(v).isdigit() else 0
        articles.sort(key=annee)
        coupe = int(len(articles) * 0.75)
        bascule = annee(articles[coupe])
        print("decoupage temporel : test = articles de %d et apres" % bascule)
    else:
        random.Random(graine).shuffle(articles)
        coupe = int(len(articles) * 0.75)
        print("decoupage groupe par article (aleatoire)")
    tr = [l for a in articles[:coupe] for l in par_article[a]]
    te = [l for a in articles[coupe:] for l in par_article[a]]
    print("  %d phrases d'entrainement (%d articles), %d de test (%d articles)"
          % (len(tr), coupe, len(te), len(articles) - coupe))
    return tr, te


def rapport(nom, vrais, predits, etiquettes):
    from sklearn.metrics import classification_report, confusion_matrix
    print("\n== %s" % nom)
    print(classification_report(vrais, predits, labels=etiquettes,
                                target_names=etiquettes, zero_division=0, digits=3))
    print("matrice de confusion (lignes = verite) :")
    print(confusion_matrix(vrais, predits, labels=etiquettes))


def reference_regles(lignes):
    """Les regles actuelles, traduites en prediction de polarite.
    C'est la reference a battre, et elle est plus forte qu'on ne croit."""
    out = []
    for l in lignes:
        d = set((l.get("drapeaux_auto") or "").split("|"))
        if "rapporte" in d:
            out.append("rapporte")
        elif "negation" in d:
            out.append("nie")
        elif "attenuation" in d:
            out.append("attenue")
        else:
            out.append("demontre")
    return out


def reference_sacs_de_mots(tr, te, y_tr):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    tube = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    )
    tube.fit([entree(l) for l in tr], y_tr)
    return list(tube.predict([entree(l) for l in te]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lot", required=True, help="TSV annote")
    ap.add_argument("--modele", default=MODELE_DEFAUT)
    ap.add_argument("--decoupage", default="article", choices=["article", "temporel"])
    ap.add_argument("--epoques", type=int, default=5)
    ap.add_argument("--lot-taille", type=int, default=16)
    ap.add_argument("--sorties", default="annotation/modele")
    ap.add_argument("--references-seulement", action="store_true",
                    help="ne calculer que les deux references, sans torch")
    args = ap.parse_args()

    lignes = charger(args.lot)
    tr, te = decouper(lignes, args.decoupage)
    norm = lambda l: (l.get("polarite") or "").strip().lower()
    y_tr, y_te = [norm(l) for l in tr], [norm(l) for l in te]
    print("\nrepartition test : %s" % dict(collections.Counter(y_te)))

    rapport("reference 1 : les regles actuelles", y_te, reference_regles(te), POLARITES)
    rapport("reference 2 : tf-idf + regression logistique", y_te,
            reference_sacs_de_mots(tr, te, y_tr), POLARITES)
    if args.references_seulement:
        return

    import numpy as np
    import torch
    from torch.utils.data import DataLoader, Dataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.modele)
    idx = {p: i for i, p in enumerate(POLARITES)}

    class Jeu(Dataset):
        def __init__(self, lignes, y):
            self.x = [entree(l) for l in lignes]
            self.y = [idx[v] for v in y]

        def __len__(self):
            return len(self.x)

        def __getitem__(self, i):
            e = tok(self.x[i], truncation=True, max_length=256, padding="max_length",
                    return_tensors="pt")
            return ({k: v.squeeze(0) for k, v in e.items()}, self.y[i])

    modele = AutoModelForSequenceClassification.from_pretrained(
        args.modele, num_labels=len(POLARITES))
    appareil = ("mps" if torch.backends.mps.is_available()
                else "cuda" if torch.cuda.is_available() else "cpu")
    print("\nappareil : %s" % appareil)
    modele.to(appareil)

    # classes desequilibrees : ponderation inverse des effectifs, sinon le
    # modele apprend a toujours repondre << demontre >>
    comptes = collections.Counter(y_tr)
    poids = torch.tensor([len(y_tr) / (len(POLARITES) * max(1, comptes[p])) for p in POLARITES],
                         dtype=torch.float, device=appareil)
    print("poids de classe : %s" % dict(zip(POLARITES, [round(float(w), 2) for w in poids])))

    opt = torch.optim.AdamW(modele.parameters(), lr=2e-5)
    perte = torch.nn.CrossEntropyLoss(weight=poids)
    chargeur = DataLoader(Jeu(tr, y_tr), batch_size=args.lot_taille, shuffle=True)
    for ep in range(args.epoques):
        modele.train()
        total = 0.0
        for lot, y in chargeur:
            lot = {k: v.to(appareil) for k, v in lot.items()}
            y = y.to(appareil)
            opt.zero_grad()
            p = perte(modele(**lot).logits, y)
            p.backward()
            opt.step()
            total += float(p)
        print("  epoque %d : perte %.4f" % (ep + 1, total / max(1, len(chargeur))))

    modele.eval()
    probas = []
    with torch.no_grad():
        for lot, _ in DataLoader(Jeu(te, y_te), batch_size=32):
            lot = {k: v.to(appareil) for k, v in lot.items()}
            probas.append(torch.softmax(modele(**lot).logits, -1).cpu().numpy())
    probas = np.vstack(probas)
    predits = [POLARITES[i] for i in probas.argmax(1)]
    rapport("encodeur affine", y_te, predits, POLARITES)

    # seuil d'abstention : precision cible sur << demontre >>, la classe qui
    # alimente les niveaux T1/T2 et donc le jeu de donnees
    print("\n== Abstention : precision sur 'demontre' selon le seuil")
    j = idx["demontre"]
    print("  %-7s %6s %9s %9s" % ("seuil", "n", "precision", "couverture"))
    for seuil in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
        pris = [i for i in range(len(y_te)) if probas[i][j] >= seuil]
        if not pris:
            continue
        justes = sum(1 for i in pris if y_te[i] == "demontre")
        print("  %-7.2f %6d %9.3f %9.3f"
              % (seuil, len(pris), justes / len(pris), len(pris) / len(y_te)))
    print("\nChoisir le seuil qui donne >= 0,95 de precision. Tout ce qui est")
    print("sous le seuil reste 'a trier' et part en relecture humaine.")

    os.makedirs(args.sorties, exist_ok=True)
    modele.save_pretrained(args.sorties)
    tok.save_pretrained(args.sorties)
    with open(os.path.join(args.sorties, "entrainement.json"), "w", encoding="utf-8") as f:
        json.dump({"modele": args.modele, "decoupage": args.decoupage,
                   "n_entrainement": len(tr), "n_test": len(te),
                   "epoques": args.epoques, "lot": args.lot}, f, indent=2)
    print("\nmodele ecrit dans %s" % args.sorties)


if __name__ == "__main__":
    main()
