# EffectorAgent — veille bibliographique sur les effecteurs sécrétés

Recense les articles qui parlent d'effecteurs (Dot/Icm chez *Legionella*, et
T1SS à T9SS ailleurs) et, pour chaque article, **par quel essai l'effecteur a été
établi** : translocation démontrée, sécrétion, orthologie, ou simple prédiction.

Conception et justifications : [`docs/plateforme_litterature_effecteurs.md`](docs/plateforme_litterature_effecteurs.md).

Python 3 de base, **aucune dépendance**. Tourne sur le Mac, l'IFB et ummisco sans
environnement à préparer.

**L'interface du site est en anglais** (elle est destinée à être partagée et
publiée) ; le code, ses commentaires et la documentation restent en français.

---

## Démarrer

```sh
make ouvrir          # ouvre site/index.html (double-clic marche aussi)
make etat            # volumes actuels
```

Premier remplissage complet, à lancer une fois (le rattrapage des textes
intégraux prend quelques heures de réseau, en tâche de fond) :

```sh
make initial
```

Mise à jour mensuelle, de bout en bout :

```sh
make mois            # moisson + textes + extraction + site
make trier           # relecture au terminal
make site            # reconstruire après relecture
```

---

## Comment c'est organisé

```
config/     lexique.json      17 familles d'essais, 11 systèmes, négation,
                              atténuation, énoncé rapporté — éditable à la main
            requetes.json     7 corpus Europe PMC
            niveaux.json      l'échelle T1–T4 et sa correspondance ECO / GO
data/       effecteurs.tsv    164 protéines suivies, colonnes publiques
                              (seed_effecteurs.py, qui écrit à côté un
                              effecteurs_interne.tsv ignoré par git)
store/      articles.jsonl    la moisson, append-only
            fulltext/         XML JATS en cache
            claims.jsonl      les revendications extraites
            decisions.jsonl   les décisions humaines, append-only
            journal_moisson.jsonl   une ligne par exécution et par corpus
site/       index.html        le site, hors ligne, sans serveur
annotation/ guide_annotation.md     le guide, à réviser après le lot zéro
            exporter_lot.py   lots d'annotation en TSV
            accord.py         kappa inter-annotateurs
automatisation/  veille.yml   GitHub Actions, mensuel
            mise_a_jour.sh    cron IFB / ummisco
            *.plist           launchd sur le Mac
```

## Le principe à ne pas perdre de vue

**Les règles proposent, l'humain dispose.** Une revendication extraite
automatiquement a le statut `à trier` et n'entre ni dans la colonne « preuve
établie » du site, ni dans un export destiné à un article. Seul
`store/decisions.jsonl`, écrit par `curate.py`, fait foi.

Corollaire sur la mesure : la file de relecture ordinaire est **biaisée** (on y
relit ce que les règles trouvaient bon). Pour publier un chiffre de précision, il
faut le lot aléatoire :

```sh
make eval            # 300 revendications tirées au hasard
make mesure          # précision par niveau, intervalle de Wilson, kappa
```

`mesure.py` refuse de donner un chiffre global s'il n'existe aucun lot
aléatoire. C'est voulu.

## Les niveaux de preuve

| | | ECO | Usage dans un jeu de données |
|---|---|---|---|
| **T1** | translocation démontrée (CyaA, BlaM, split-GFP, GSK, ΔdotA…) | ECO:0000314 | test **et** entraînement |
| **T2** | sécrétion, interaction avec la machine, signal C-terminal | ECO:0000269 | entraînement seulement |
| **T3** | orthologue d'un T1/T2 | ECO:0000250 | entraînement, jamais dans le même pli qu'un T1 homologue |
| **T4** | prédiction non validée | ECO:0000363 | jamais un positif ; jeu de candidats |
| **F** | fonction ou structure, pas la translocation | ECO:0000269 | métadonnée |
| **ND** | mention sans essai identifiable | — | aucun |

## Ce que la chaîne ne sait pas faire

- **Les tableaux supplémentaires.** Un criblage qui publie 275 effecteurs dans un
  `.xlsx` est vu comme une seule revendication sans sujet nommé. Ces tableaux
  sont à traiter à la main (c'est le cas de Patel 2024 et de Zhu 2011).
- **Les articles sans texte intégral libre.** Seul le résumé est lu, et les
  résumés nomment rarement l'essai. `isOpenAccess = Y` ne garantit rien : une
  partie renvoie 500 ou 503 sur `fullTextXML`, et ces identifiants sont mémorisés
  dans `store/fulltext_indisponibles.json`.
- **Les effecteurs hors catalogue.** Jamais reconnus, mais les noms suivant les
  conventions de nommage sont collectés et listés dans l'onglet « Méthode ». À
  regarder : c'est là que sont les effecteurs récemment décrits.
- **Deux protéines de polarité opposée dans une même phrase.** « Unlike SidC,
  LegA3 was not translocated » produit deux revendications de même polarité, donc
  une fausse. C'est exactement la limite qui justifierait un modèle entraîné
  (§3 du document de conception).

## Raccourcis du site

Quatre onglets : **Assays** (l'entrée), **Effectors** et **Claims** (les listes
détaillées), **Method** (provenance, journal de moisson, limites).

L'onglet Assays répond à la question « par quelle manipulation ? ». Des barres
classent les expériences par nombre de **protéines** établies — on compte les
protéines et non les phrases, sinon une équipe qui répète le même essai dans dix
articles rendrait l'essai artificiellement fréquent. En dessous, une matrice
**protéine × expérience** : une ligne par protéine, une colonne par essai,
paillasse à gauche du filet, calcul à droite. Un carré **plein** = relu par un
humain, **creux** = proposé par les règles. La couleur donne le niveau. Cliquer
une colonne filtre dessus, cliquer une ligne ouvre la fiche.

La distinction paillasse / calcul vient de `config/lexique.json`, champ
`categorie` de chaque essai.

Les filtres sont une rangée de menus en haut, pas une colonne permanente.

`/` chercher · `1`–`4` changer d'onglet · `j` `k` ligne suivante / précédente ·
`Entrée` ouvrir la fiche · `Échap` fermer. Bouton clair/sombre dans la barre :
**la page est claire par défaut**, le réglage du système n'est pas suivi.

L'URL porte l'état complet, donc tout est partageable :
`index.html#vue=essais&niveau=T1|T2` ou, pour ouvrir directement une fiche,
`index.html#eff=lpg0234`.

## Ce qui ne sort pas du dépôt

Ce dépôt est public. **Rien de la recherche non publiée n'y entre** : ni la
datation des effecteurs, ni les niveaux attribués par le jeu de données interne,
ni l'appartenance à ses sous-ensembles.

`data/effecteurs.tsv` ne porte que des colonnes publiques — identifiant, gène,
alias, organisme, système attendu. Le catalogue enrichi vit à côté, dans
`data/effecteurs_interne.tsv`, que git ignore.

Deux garde-fous, à deux étages :

| garde-fou | ce qu'il empêche |
|---|---|
| `CHAMPS_INTERNES`, générateur du catalogue | d'écrire ces colonnes dans le fichier versionné |
| `CHAMPS_INTERNES` dans `build_site.py` | qu'elles atteignent `site/data.json` |

Y toucher, c'est décider de publier quelque chose.

Le catalogue est **généré hors dépôt**, par un script qui lit le jeu de données
interne et n'est pas versionné ici (il nomme des chemins privés). Le dépôt porte
son résultat public, qui suffit à faire tourner toute la chaîne : personne n'a
besoin du générateur pour utiliser la plateforme.

Le catalogue est **généré hors dépôt**, par un script qui lit le jeu de données
interne et n'est pas versionné ici (`seed_effecteurs.py`, ignoré par git, car il
nomme des chemins privés). Le dépôt porte son résultat public, qui suffit à
faire tourner toute la chaîne : personne n'a besoin du générateur pour utiliser
la plateforme.
