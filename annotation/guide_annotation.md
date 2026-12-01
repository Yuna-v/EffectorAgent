# Guide d'annotation — phrases de preuve d'effecteur

Version 0.1, 2026-12-01. **À réviser après le lot zéro** (50 phrases), avant le
lot principal. Le guide est un document vivant : chaque désaccord tranché devient
une ligne du §5.

Raison d'être : une étude de classification de modèles expérimentaux reconnaît
n'avoir pas donné de consignes claires sur la délimitation des empans, et obtient
un kappa de 0,62 — jusqu'à 0,42 sur une classe. Les cas limites du §5 sont là
pour éviter ça.

---

## 1. Ce qu'on annote

**Une phrase, avec sa section et ses voisines affichées pour contexte.** On
n'annote que la phrase du milieu. Les voisines servent à comprendre, pas à
étiqueter.

Trois champs, dans cet ordre. **Ne jamais annoter le niveau T1–T4 : il est
déduit** par la table du §4.

### 1.1 `essai` — quel protocole la phrase décrit-elle ?

Choisir dans les 17 familles de `config/lexique.json`, ou `aucun`. Plusieurs
valeurs possibles.

Règle de décision : **le protocole doit être nommé ou décrit dans la phrase.**
« SidC is a Dot/Icm effector » ne nomme aucun essai → `aucun`, même si c'est vrai.

### 1.2 `sujet` — sur quelle protéine l'essai porte-t-il ?

Sélectionner l'empan exact de chaque protéine **qui subit l'essai**. Pas celles
qui sont mentionnées pour comparaison, pas la machine de sécrétion, pas les
protéines de l'hôte.

Délimitation de l'empan, trois règles sans exception :
- le nom seul, sans l'article ni l'apposition : dans « the effector SidC »,
  l'empan est `SidC` ;
- une fusion `SidC-CyaA` → empan `SidC` (la partie rapporteur n'en fait pas
  partie) ;
- une liste « SidC, SidD and SdeA were translocated » → **trois empans
  distincts**, pas un seul empan couvrant la liste.

### 1.3 `polarité` — qu'affirme la phrase ?

| Valeur | Quand | Exemple |
|---|---|---|
| `demontre` | l'essai a été fait **dans cet article** et il est positif | « CyaA fusions of SidC accumulated cAMP in a DotA-dependent manner. » |
| `nie` | l'essai a été fait et il est **négatif** | « LegA3-CyaA produced no detectable cAMP. » |
| `attenue` | les auteurs supposent, proposent, suggèrent | « SidK may be translocated during early infection. » |
| `rapporte` | le résultat est celui d'un **autre** article | « SidC was previously shown to be translocated [12]. » |

Priorité quand plusieurs s'appliquent : `rapporte` > `nie` > `attenue` >
`demontre`. Un énoncé rapporté reste rapporté même s'il est négatif : la preuve
appartient à l'article cité, pas à celui-ci.

---

## 2. Comment se décide `rapporte`

C'est le champ qui fait le plus de dégâts quand il est mal réglé, parce que c'est
la principale source de faux positifs de la chaîne automatique.

Marquer `rapporte` si **au moins un** de ces indices est présent :
- un appel de référence dans ou juste après la clause (`[12]`, `(Zhu et al. 2011)`) ;
- un verbe au passé de type rapport : *previously shown*, *has been reported*,
  *it is known that* ;
- la phrase est en **Introduction** ou en **Discussion**, sauf si elle renvoie
  explicitement aux résultats du présent article (*here we show*, *in this study*,
  *our data*, *Fig. 3*).

La section seule ne suffit pas à trancher : une Discussion contient des phrases
de première main. L'exception *here we show* / *Fig. N* est donc obligatoire.

---

## 3. Ce qu'on n'annote pas

- Les phrases de Matériel et méthodes qui décrivent un protocole **sans nommer de
  protéine testée** (« CyaA translocation assays were performed as described »).
  → `essai` renseigné, `sujet` vide, polarité vide. Elles servent au modèle.
- Les légendes de figures et le contenu des tableaux. L'extraction les écarte
  déjà ; si l'une arrive dans le lot, la marquer `hors_perimetre`.
- Les mentions de familles ou de groupes (« the Sde family ») : pas un empan de
  protéine.

---

## 4. Table de déduction du niveau

Appliquée par le code, pas par la personne. Reproduite ici pour que l'on
comprenne ce que l'annotation entraîne.

| essai | polarité | niveau |
|---|---|---|
| essai de translocation (niveau T1 du lexique) | `demontre` | **T1** |
| essai de translocation | `nie` | **T1 négatif** (conservé, étiquette négative) |
| essai de translocation | `attenue` | **T2** |
| essai de translocation | `rapporte` | aucun niveau pour cet article ; sert d'indice bibliographique |
| sécrétion, interaction machine, signal C-terminal | `demontre` | **T2** |
| orthologie | `demontre` ou `attenue` | **T3** |
| prédiction (apprentissage, motif, structure) | n'importe laquelle | **T4** |
| fonction ou structure seulement | `demontre` | **F** |
| `aucun` | — | **ND** |

---

## 5. Cas limites tranchés

À compléter pendant le lot zéro. Chaque ligne est une décision, pas une
suggestion.

1. **Comparaison interne.** « Unlike SidC, LegA3 was not detected in the host
   cytosol. » → deux sujets, deux polarités : `SidC` = `rapporte` (la
   translocation de SidC est un acquis invoqué ici), `LegA3` = `nie`. **Si
   l'interface ne permet pas deux polarités dans une phrase, dupliquer la
   phrase** — ne jamais choisir une polarité moyenne.
2. **Criblage à grande échelle.** « Of the 275 candidates tested, 164 were
   translocated. » → `essai` = criblage de translocation, `sujet` **vide**
   (aucune protéine nommée), polarité `demontre`. Le lien protéine-par-protéine
   est dans le tableau supplémentaire, pas dans le texte : à traiter à la main,
   hors chaîne.
3. **Dépendance partielle.** « Translocation of SidH was reduced but not
   abolished in the ΔicmS mutant. » → `demontre`, pas `nie`. La translocation a
   lieu ; c'est son efficacité qui varie.
4. **Hétérologue.** « SidC was translocated by the *Coxiella* Dot/Icm system. »
   → `demontre`, mais noter l'organisme : la preuve porte sur la machine de
   *Coxiella*. À ne jamais compter comme preuve T1 chez *L. pneumophila*.
5. **Sécrétion in vitro sans cellule hôte.** « SidC was detected in culture
   supernatant. » → essai `surnageant`, donc T2, **jamais T1**, même si la phrase
   voisine parle de translocation.
6. **Fusion seule.** « We constructed a SidC-BlaM fusion. » → `essai` renseigné,
   polarité **vide** : construire n'est pas mesurer.
7. **Résumé.** Une phrase de résumé qui annonce un résultat du présent article
   est `demontre`, pas `rapporte`. Le résumé est de première main.
8. **Prédiction validée dans la même phrase.** « Predicted by OPT4e and confirmed
   by CyaA assay » → deux essais, polarité `demontre`, niveau T1. Le niveau le
   plus fort gagne.
9. **Nom ambigu.** `legK4` désigne un gène et une kinase. L'empan est annoté dans
   les deux cas ; c'est la normalisation en aval, pas l'annotation, qui tranche.
10. **Effecteur hors catalogue.** Annoter l'empan quand même, et le signaler :
    ces noms-là alimentent l'enrichissement de `data/effecteurs.tsv`.

---

## 6. Déroulé pratique

```sh
# 1. lot zéro : 50 phrases, deux personnes, puis révision de ce guide
python3 annotation/exporter_lot.py --n 50 --lot zero --graine 1

# 2. lot principal, stratifié
python3 annotation/exporter_lot.py --n 600 --lot principal --graine 2

# 3. lot d'accord : 200 phrases du lot principal, en aveugle
python3 annotation/exporter_lot.py --lot accord --depuis-lot principal --n 200

# 4. accord inter-annotateurs
python3 annotation/accord.py annotation/lots/accord_a.tsv annotation/lots/accord_b.tsv
```

Les fichiers sont des TSV : annotables dans un tableur, versionnables dans git,
lisibles dans dix ans. Pas d'outil d'annotation à installer — pour 600 phrases,
un tableur et une colonne par champ suffisent, et le format reste diffusable
tel quel avec l'article.

**Aveugle, concrètement :** le lot d'accord est exporté sans les colonnes
`essai_propose`, `niveau_propose` et `confiance`. Voir la proposition de la
machine avant d'annoter détruit la mesure.
