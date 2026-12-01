# Plateforme de veille bibliographique sur les effecteurs sécrétés

Rédigé le 2026-12-01. Accompagne le code dans ce dépôt.
Complète [`neurips_jeu_de_donnees_et_litterature.md`](neurips_jeu_de_donnees_et_litterature.md)
§2.1 (« provenance par séquence ») et §2.2 (« niveaux de preuve ») : ce document-ci
dit **comment** on produit cette provenance, et à quel coût.

> Les chiffres attribués ci-dessous à des articles tiers proviennent de
> recherches bibliographiques, pas de la lecture intégrale des articles.
> Les lignes à vérifier avant citation sont marquées (?).

---

## 1. Ce qui existe maintenant

Une chaîne en quatre étapes, en Python de base, sans aucune dépendance. Elle
tourne sur le Mac, sur l'IFB et sur ummisco sans environnement à préparer.

| Étape | Commande | Ce qu'elle produit |
|---|---|---|
| catalogue | `make catalogue` | `data/effecteurs.tsv` — 164 protéines (139 effecteurs T4SS, 25 substrats T2SS), alias et locus, reconstruit depuis les tables du dépôt |
| moisson | `make moisson` | `store/articles.jsonl` + `store/journal_moisson.jsonl` — 7 corpus Europe PMC, incrémental, journalisé |
| extraction | `make extraction` | `store/claims.jsonl` — une revendication = un effecteur × un article × un essai, avec la phrase citée |
| site | `make site` | `site/index.html` + `site/data.js` — s'ouvre par double-clic, hors ligne |
| relecture | `make trier` | `store/decisions.jsonl` — append-only, c'est la seule source de vérité humaine |
| mesure | `make mesure` | précision par niveau, intervalle de Wilson, kappa inter-annotateurs |

### Le choix qui structure tout le reste

**Les règles proposent, l'humain dispose, et l'interface le dit.** Le site a deux
colonnes distinctes : *preuve établie* (relue) et *preuve proposée* (règles). Un
onglet « À trier » isole ce qui n'a jamais été relu, et rien de ce qui s'y trouve
n'alimente un export destiné à un article.

Ce n'est pas de la prudence excessive, c'est ce qui rend le jeu de données
citable. Les bases d'effecteurs existantes mélangent les deux : SecretEPDB
annonce 2 142 effecteurs « expérimentalement vérifiés » sans jamais dire, par
entrée, quel essai l'établit (?). C'est précisément le trou identifié au §2.1 du
document NeurIPS, et c'est le trou que cette plateforme comble.

### Les trois garde-fous de l'extraction

1. **Co-occurrence dans la phrase, pas dans l'article.** Un article qui décrit
   40 effecteurs et fait un essai CyaA sur trois d'entre eux produirait 40 faux
   T1 avec un appariement à l'échelle de l'article. Ces appariements larges sont
   quand même émis, mais marqués `portée = article` et confiance 0,20 : pistes de
   lecture, pas preuves.
2. **Conscience des sections.** « SidC est transloqué par Dot/Icm » en
   Introduction cite les travaux d'autrui. La phrase est marquée *énoncé
   rapporté* et ne peut pas produire une preuve de première main. C'est la
   première source de faux positifs de ce genre de chaîne, et c'est aussi la
   leçon méthodologique de l'étude CONSORT : prépendre l'en-tête de section à la
   phrase améliore nettement la classification (?).
3. **La négation est conservée, pas jetée.** « n'a pas été transloqué » produit
   une revendication marquée *résultat négatif*. Un négatif expérimental publié
   ne figure dans aucune base d'effecteurs, et c'est exactement le matériau du
   jeu de négatifs du §2.5.

### Le parti pris d'interface

**L'interface du site est en anglais**, le code et la documentation en français :
le site est l'objet destiné à être partagé, cité et éventuellement publié en
GitHub Pages ; les libellés affichés (niveaux de preuve, noms d'essais, systèmes)
vivent donc en anglais dans `config/niveaux.json` et `config/lexique.json`, qui
sont la source unique pour le site comme pour le terminal.

L'entrée est **visuelle** : une carte où chaque protéine est un disque, groupée
par système, niveau de preuve, organisme ou ancienneté. Trois canaux y portent
l'information, et un seul est la couleur :

- **aire** ∝ nombre d'articles (jamais le rayon : ce serait mentir d'un facteur
  carré) ;
- **couleur** = niveau de preuve. T1 > T2 > T3 > T4 est un *ordre*, donc la
  rampe est séquentielle, d'une seule teinte, fort = foncé — pas une palette
  catégorielle, et surtout pas un arc-en-ciel. F et ND ne sont pas des degrés de
  preuve : ils restent gris ;
- **remplissage** = relu ou non. C'est le canal qui ne dépend pas de la couleur,
  et il porte la distinction la plus importante de tout le projet.

Les panneaux partagent une échelle en pixels (sinon les tailles ne seraient plus
comparables d'un groupe à l'autre) mais sont recadrés sur leur propre contenu
(sinon un groupe de quatre protéines occuperait le carré vide du plus gros).
Les listes détaillées restent sur leurs onglets : la carte montre la forme, le
tableau donne les valeurs — c'est le *table-view twin* exigé de toute
visualisation.

L'interface ne doit pas ressembler à une démo. Concrètement : aucun dégradé,
aucune ombre portée, une seule couleur d'accent, aucun emoji, aucune animation
décorative, filets d'un seul ton au-dessus de la surface, identifiants en
monospace, raccourcis clavier (`/`, `1`–`4`, `j`/`k`), mode clair et mode sombre
tous deux choisis pas à pas (jamais une inversion automatique), état complet
dans l'URL — filtres, regroupement, thème et fiche ouverte — donc partageable,
et export TSV / BibTeX / JSON de la sélection courante.

Un point de fond, pas de forme : chaque facette annonce sa portée. Une facette
dont on ignore si elle filtre les articles ou les protéines produit des chiffres
faux sans prévenir.

---

## 2. Comment les autres domaines s'y prennent

### 2.1 L'outillage de curation existe déjà, il faut s'y brancher

| Ressource | Ce qu'elle apporte ici |
|---|---|
| **Europe PMC Annotations API** | > 1,3 milliard d'annotations, 42 types de concepts, sur résumés et articles en libre accès (?). Un groupe extérieur peut *y déposer* ses annotations et elles s'affichent dans le panneau de l'article. **C'est la voie de diffusion à viser** : publier les annotations d'effecteurs là où les gens lisent déjà. |
| **PubTator3** | normalisation de 6 types d'entités, extraction de 12 types de relations, API et téléchargement en masse (?). Utile pour enrichir la reconnaissance des noms de protéines, que mes règles traitent par dictionnaire. |
| **LitSieve**, **Textpresso Central**, **SIBiLS**, **neXtA5** | tous construits sur la même boucle : *triage* (curatable / non curatable) → *formulaire de curation* → *phrase de preuve conservée* → *export vers une base*. Textpresso Central permet des formulaires personnalisés et conserve la phrase de preuve. `curate.py` reproduit cette boucle au terminal ; si la relecture devient collective, c'est vers Textpresso qu'il faut regarder plutôt que de réécrire une interface web. |
| **ECO / codes de preuve GO** | le vocabulaire standard pour dire « expérimental » plutôt que « calculé ». ECO est utilisé par UniProt et le GO. Mon échelle T1–T4 y est mappée dans `config/niveaux.json` (T1 → ECO:0000314 / IDA, T2 → ECO:0000269 / EXP, T3 → ECO:0000250 / ISS, T4 → ECO:0000363 / IEA). |

**Conséquence pratique :** ne pas inventer de vocabulaire. L'échelle T1–T4 reste
l'échelle de travail parce qu'elle est spécifique à la translocation, mais chaque
niveau porte son identifiant ECO. Un relecteur qui demande « pourquoi cette
échelle-là » reçoit une réponse en une ligne.

### 2.2 Les revues systématiques vivantes, et ce qu'elles ont appris

Le modèle à copier vient de l'épidémiologie, pas de la microbiologie.

- Un pilote publié au *Journal of Clinical Epidemiology* rapporte qu'une mise à
  jour semi-automatisée a retrouvé **100 % des études pertinentes** trouvées par
  une mise à jour manuelle, sur une revue de vaccination COVID (?).
- Les recommandations convergent : **recherche automatisée mensuelle**, criblage
  des **seuls enregistrements nouveaux**, décisions journalisées, instantané daté
  à chaque exécution.
- Un outil, `living-review-updater`, classe les nouvelles études à partir des
  décisions de criblage antérieures et **n'exclut jamais automatiquement**. C'est
  la bonne règle : le modèle ordonne la file, il ne décide pas.
- Une revue vivante en physique de la matière active produit chaque mois un
  instantané daté, un nouveau diagramme PRISMA et une ligne de journal des
  modifications, le tout dans un dépôt sous licence MIT. Le criblage y est fait
  par vote de trois modèles ouverts, avec une sensibilité annoncée de 1,00 et
  une spécificité de 0,98 (?) — chiffres non vérifiés, et l'auteur précise que
  la première mise à jour mensuelle n'avait pas encore tourné.
- Avertissement utile : une analyse Cochrane 2025 aurait trouvé que **la moitié
  seulement** des revues dites vivantes avaient été mises à jour une seule fois (?).

**Ce que j'en retiens pour la plateforme.** Trois choses sont déjà en place et
viennent directement de là : le journal de moisson (une ligne par exécution et
par corpus, avec la requête effective), le recouvrement de 60 jours sur les
bornes de date (Europe PMC indexe en retard), et le fait que les décisions
humaines soient en append-only, donc rejouables. Ce qui manque encore : un
instantané daté versionné à chaque exécution, c'est-à-dire le commit
automatique — déjà écrit dans `automatisation/`.

### 2.3 Le précédent méthodologique dans le même domaine

Les 660 modèles de Sidorczuk et al. 2022 (peptides antimicrobiens, *Briefings in
Bioinformatics*) montrent que le classement des méthodes dépend du tirage des
négatifs. L'argument de ce document-ci est le même, déplacé d'un cran en amont :
**le classement dépend aussi de la façon dont les positifs ont été extraits de la
littérature**, et personne ne publie cette étape.

---

## 3. Faut-il entraîner un modèle de langue ? — réponse

**Pas tout de suite, et probablement jamais un gros.** Mais il faut annoter, et
l'annotation est la vraie contribution. Le raisonnement en quatre points :

**a) Les règles tiennent la première marche.** Le vocabulaire des essais de
translocation est petit, stable et très spécifique : CyaA, BlaM/TEM-1, CCF2,
split-GFP, étiquette GSK, FlAsH, ΔdotA, IcmSW. Ce ne sont pas des concepts flous,
ce sont des noms de protocoles. Un dictionnaire de 17 familles d'essais
(`config/lexique.json`) couvre l'essentiel. Mettre un modèle là-dessus avant
d'avoir mesuré ce que font les règles, c'est se priver de la référence qui
dira si le modèle sert à quelque chose.

**b) Un encodeur affiné bat un grand modèle en zéro-coup, et de loin.** Le
*benchmark* Nature Communications sur 12 tâches biomédicales : macro-moyenne
**0,65 pour l'affinage contre 0,51** pour le meilleur grand modèle en zéro ou
quelques coups, et **0,79 contre 0,33** sur l'extraction de relations. Les
auteurs concluent que les modèles de domaine affinés restent le premier choix (?).
Un article ACL 2025 ajoute que les grands modèles utilisés comme juges tombent
**sous 50 % d'exactitude** en extraction de relations biomédicales, et recommande
la vérification par des annotateurs experts (?). Donc : pas de grand modèle en
bout de chaîne décisionnelle.

**c) Le budget d'annotation est modeste.** Une étude 2026 sur la découverte de
régulateurs de la chondrogenèse obtient **AUC-ROC 0,93 avec 1 238 phrases**
annotées, sélectionnées par apprentissage actif (?). La classification des
modèles expérimentaux avec PubMedBERT affiné atteint **F1 0,83** (?). L'ordre de
grandeur est donc : **500 à 1 200 phrases**, pas 50 000.

**d) Jean-Zay n'est pas nécessaire.** PubMedBERT-base, c'est 110 M de paramètres
et 600 phrases d'entraînement : quelques minutes sur le CPU du Mac. Jean-Zay ne
devient utile que dans un seul scénario, celui où l'on voudrait faire passer un
grand modèle ouvert sur le texte intégral de 10⁴ articles pour produire des
**pré-annotations** — et dans ce cas-là c'est un usage de pré-annotation, pas de
décision. Pour la veille mensuelle, c'est ummisco ou l'IFB qu'il faut (un cron,
pas un GPU).

### La question qui mérite vraiment un modèle

Ce n'est pas « cette phrase décrit-elle un essai ». Les règles le font. C'est :

> **Quelle protéine, dans cette phrase, est le sujet de l'essai ?**

Exemple : « Unlike SidC, which is translocated in a Dot/Icm-dependent manner,
LegA3 was not detected in the host cytosol. » Deux effecteurs, deux niveaux
opposés, une seule phrase. Les règles produisent ici deux faux. C'est une tâche
d'**extraction de relation** (protéine, essai, polarité) sur un empan de texte,
et c'est là que l'affinage d'un encodeur gagne vraiment contre un dictionnaire.
C'est aussi, accessoirement, une tâche propre et nouvelle — donc publiable.

---

## 4. Comment construire le corpus d'annotation

### 4.1 L'unité d'annotation

**La phrase, plus son en-tête de section.** Deux raisons : l'étude CONSORT montre
que le meilleur modèle utilise la phrase *avec* les phrases voisines et l'en-tête
de section (micro-F1 0,71) (?) ; et la section est ce qui distingue une preuve de
première main d'un énoncé rapporté.

### 4.2 Le schéma d'étiquettes

Trois décisions par phrase, pas une. Les mélanger est l'erreur classique.

| Champ | Valeurs | Remarque |
|---|---|---|
| `essai` | les 17 familles de `config/lexique.json`, ou `aucun` | ce que les règles trouvent déjà |
| `sujet` | les empans de protéines qui sont **sujets** de l'essai | c'est le champ qui demande un modèle |
| `polarité` | démontré / nié / atténué / rapporté | quatre valeurs, pas un booléen |
| `niveau` | T1 / T2 / T3 / T4 / F / ND | **déduit** des trois précédents par une table, jamais annoté à la main |

Déduire le niveau au lieu de l'annoter, c'est ce qui garde l'accord
inter-annotateurs mesurable : on ne demande pas à deux personnes de s'accorder
sur un jugement composite.

### 4.3 Le protocole, dans l'ordre

1. **Écrire le guide avant d'annoter.** Il est déjà commencé :
   [`annotation/guide_annotation.md`](../annotation/guide_annotation.md).
   Dix cas limites tranchés valent cent lignes de principes. L'étude sur les
   modèles expérimentaux reconnaît explicitement n'avoir **pas donné de
   consignes claires sur la délimitation des empans**, et obtient un kappa de
   0,62 (jusqu'à 0,42 sur une classe) (?). C'est l'erreur à ne pas répéter.
2. **Lot zéro, 50 phrases, deux annotateurs, puis révision du guide.** Jeter ces
   50 phrases. C'est le lot qui sert à écrire le guide, pas à entraîner.
3. **Lot principal, 600 phrases**, tirées par échantillonnage **stratifié** sur
   (niveau proposé par les règles × section × présence de négation), pour ne pas
   se retrouver avec 90 % de T4. Un annotateur.
4. **Lot d'accord, 200 phrases du lot principal**, relues en aveugle par une
   seconde personne. Kappa de Cohen sur `essai`, sur `sujet` (F1 d'empan) et sur
   `polarité`. **Viser κ ≥ 0,75 sur la polarité** ; en dessous, le guide est
   fautif, pas les annotateurs.
5. **Lot aléatoire, 300 revendications** (`make eval`) : tirage uniforme, sans
   tenir compte du score des règles. **C'est le seul lot qui autorise à publier
   un chiffre de précision.** La file de relecture ordinaire est biaisée par
   construction — on y relit ce que les règles trouvaient bon.
6. **Apprentissage actif ensuite.** Les phrases suivantes sont choisies par
   incertitude du modèle. Mais jamais pour le jeu de test : un jeu de test
   sélectionné par apprentissage actif ne mesure plus rien.

### 4.4 Les découpages

Les mêmes principes qu'au §2.4 du document NeurIPS, transposés au texte :

| Découpage | Pourquoi |
|---|---|
| **par article** | deux phrases du même article ne tombent jamais de part et d'autre. Sinon le modèle apprend le style de l'équipe, pas l'essai. C'est l'équivalent textuel de la fuite par homologie. |
| **temporel** | entraînement sur les articles antérieurs à une date, test sur les suivants. Reproduit l'usage réel : on veut lire ce qui vient de paraître. |
| **par organisme** | entraînement sur *Legionella*, test sur *Coxiella* / *Salmonella*. Teste la transférabilité du vocabulaire d'essai. |

### 4.5 Le coût réel

| Poste | Volume | Temps |
|---|---|---|
| guide + lot zéro | 50 phrases × 2 | 2 h |
| lot principal | 600 phrases à ~45 s | 7 h 30 |
| lot d'accord | 200 phrases | 2 h 30 |
| lot aléatoire d'évaluation | 300 revendications | 3 h |
| **total** | | **≈ 15 h, soit deux jours** |

Deux jours pour un artefact publiable et réutilisable. À comparer au mois
qu'annonce le §5 du document NeurIPS pour la provenance par séquence : c'est le
même travail, mais organisé pour produire en plus un corpus.

---

## 5. Le modèle, concrètement

Quand les 600 phrases existent — et pas avant :

- **Modèle** : `microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext`
  (ex-PubMedBERT). Comparer à `BioLinkBERT-base`. Ne pas partir d'un modèle
  généraliste : le vocabulaire est le gain principal.
- **Entrée** : `[section] titre_de_section [SEP] phrase_précédente [SEP] phrase [SEP] phrase_suivante`,
  avec les mentions de protéines marquées par des balises d'entité pour la tâche
  de sujet.
- **Trois têtes** : `essai` (multi-étiquette), `polarité` (4 classes),
  `sujet` (étiquetage de séquence BIO).
- **Référence obligatoire** : les règles actuelles. Si le modèle ne les bat pas
  sur le découpage temporel, il ne sert à rien — et ce résultat négatif est
  lui-même publiable, dans la logique du §1 du plan NeurIPS.
- **Deuxième référence obligatoire** : régression logistique sur sacs de mots.
  C'est la leçon de FLIP2 : des modèles simples égalent souvent les gros.
- **Calibration et abstention.** Le modèle doit pouvoir dire « je ne sais pas ».
  Seuil réglé pour une précision ≥ 0,95 sur T1, le reste part en file de
  relecture. Un modèle qui classe tout n'est pas utilisable dans une base citée.
- **Où** : le Mac suffit (quelques minutes). L'IFB si plusieurs variantes.
  Jean-Zay seulement pour des pré-annotations par un grand modèle ouvert sur
  texte intégral à grande échelle.

---

## 6. La mise à jour mensuelle

Trois mises en œuvre fournies dans [`automatisation/`](../automatisation/).

| Option | Avantage | Inconvénient | Verdict |
|---|---|---|---|
| **GitHub Actions** (`veille.yml`) | gratuit, journalisé, versionne l'instantané, ouvre une issue listant ce qu'il faut relire, peut publier le site en Pages | le dépôt doit être sur GitHub | **à retenir** |
| `cron` sur ummisco ou l'IFB (`mise_a_jour.sh`) | indépendant de GitHub, verrou anti-concurrence | il faut penser à regarder le journal | bon secours |
| `launchd` sur le Mac (`.plist`) | rattrape les exécutions manquées pendant le sommeil de la machine | ne tourne que si le Mac est allumé | pratique au quotidien |

La recommandation : **GitHub Actions pour la moisson mensuelle** dans le dépôt
EffectorAgent, parce qu'il produit l'instantané daté et versionné qui rend la
veille vérifiable, et l'issue de relecture qui fait que le travail humain arrive
effectivement. Le script `launchd` en complément sur le Mac si l'on veut le site
à jour sans attendre le 1er du mois.

**Ce que la mise à jour automatique ne doit jamais faire :** valider. Elle
moissonne, extrait, reconstruit, et **range le nouveau dans « à trier »**. La
moitié des revues vivantes meurent parce que personne ne fait le travail humain ;
l'issue mensuelle, avec les 40 revendications les plus prometteuses listées, est
là pour que ce travail soit court et donc fait.

---

## 7. Ce qui rend l'ensemble publiable

Les artefacts, dans l'ordre de valeur :

1. **La table de provenance par protéine** : protéine × article × essai × niveau
   × phrase citée × curateur × date. C'est le §2.1 du plan NeurIPS, et aucune
   base d'effecteurs ne la publie.
2. **Le corpus annoté de phrases de preuve** (≈ 600 phrases, guide, kappa) :
   premier corpus du genre pour les systèmes de sécrétion. Publiable seul, en
   piste Evaluations & Datasets.
3. **La mesure de précision des règles**, lot aléatoire, intervalle de Wilson,
   par niveau. Un chiffre que personne ne publie.
4. **Le résultat négatif attendu** : la proportion d'effecteurs « établis » dans
   la littérature dont on ne retrouve **aucune** phrase d'essai de translocation.
   S'il est élevé — et il le sera — c'est la démonstration empirique directe de
   l'affirmation centrale du plan NeurIPS.
5. **Les négatifs expérimentaux publiés**, ceux des phrases niées. Matériau du
   jeu N4 du §2.5, et personne ne les collecte.

À faire pour la forme : licence CC-BY-4.0 sur les annotations (attention aux
conditions des tableaux supplémentaires des articles sources), versionnement
sémantique, DOI Zenodo par version, métadonnées Croissant, et dépôt des
annotations dans l'**Annotations API d'Europe PMC** pour qu'elles apparaissent
là où les gens lisent.

---

## 8. Ce qu'il ne faut pas faire

- **Ne pas laisser un grand modèle décider.** Sous 50 % d'exactitude comme juge
  en extraction de relations (?). Comme pré-annotateur, oui ; comme décideur,
  non. Et une pré-annotation par modèle doit être marquée comme telle dans
  `decisions.jsonl`, jamais confondue avec une décision humaine.
- **Ne pas mesurer la précision sur la file de relecture.** Elle est biaisée par
  le score des règles. Seul le lot aléatoire compte, et `mesure.py` refuse de
  donner un chiffre s'il n'existe pas.
- **Ne pas annoter le niveau directement.** Le déduire de (essai, polarité,
  sujet), sinon l'accord inter-annotateurs n'est pas interprétable.
- **Ne pas supprimer une revendication rejetée.** Les rejets sont la moitié de
  la valeur du corpus : ce sont les exemples négatifs.
- **Ne pas confondre `isOpenAccess` et texte intégral disponible.** 2 075
  articles sont marqués libre accès dans la moisson actuelle, et une partie
  renvoie 500 ou 503 sur `fullTextXML` — ils sont dans PMC mais pas dans le
  sous-ensemble libre d'Europe PMC. Les identifiants concernés sont mémorisés
  dans `store/fulltext_indisponibles.json` pour ne pas être redemandés chaque
  mois.
- **Ne pas faire une interface qui a l'air d'une démo.** §1, dernier paragraphe.

---

## 9. Calendrier réaliste

| Quand | Quoi | Durée |
|---|---|---|
| décembre, semaine 1 | compléter les textes intégraux (sauvegarde initiale, ~3 h de réseau en tâche de fond), lancer `make eval` sur 300 revendications | 1 jour |
| décembre, semaine 2 | écrire le guide d'annotation sur lot zéro, puis lot principal 600 phrases | 2 jours |
| décembre, semaine 3 | lot d'accord 200 phrases avec une seconde personne, kappa | 1 jour |
| janvier | entraîner, comparer aux deux références, publier la table de provenance | la provenance par séquence du §5 NeurIPS |
| à partir de février | veille mensuelle automatique + 1 h de relecture par mois | — |

Le chemin critique n'est ni le code ni le GPU : c'est **trouver la seconde
personne** pour le lot d'accord. Sans kappa, pas de corpus publiable.

---

## 10. Références

### Curation et text-mining
1. **PubTator 3.0** (2024), *Nucleic Acids Research* 52(W1):W540.
   https://academic.oup.com/nar/article/52/W1/W540/7640526
2. **Europe PMC annotated full-text corpus** (2023), *Scientific Data*.
   https://www.nature.com/articles/s41597-023-02617-x
3. **Textpresso Central** (2018), *BMC Bioinformatics* 19:94.
   https://pmc.ncbi.nlm.nih.gov/articles/PMC5845379/
4. **LitSieve** (2025), *F1000Research* 14:685. https://f1000research.com/articles/14-685
5. **neXtA5** (2018) — accélération de la curation neXtProt.
   https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6301339/
6. **Human-in-the-loop AI-driven literature curation** (2026), revue.
   https://pmc.ncbi.nlm.nih.gov/articles/PMC12904773/
7. **ECO, the Evidence & Conclusion Ontology**.
   https://www.osti.gov/pages/biblio/1625570 · guide GO :
   https://archive.geneontology.org/docs/guide-go-evidence-codes/

### Classification de preuve et budget d'annotation
8. **Benchmarking LLMs for biomedical NLP** (2025), *Nature Communications* 16.
   https://www.nature.com/articles/s41467-025-56989-2 — affinage 0,65 contre 0,51 ;
   extraction de relations 0,79 contre 0,33.
9. **LLMs-as-the-Judge en extraction de relations biomédicales** (ACL 2025).
   https://aclanthology.org/2025.acl-long.1238.pdf — juges sous 50 %.
10. **Classification automatique des modèles expérimentaux** (2023),
    *J. Biomed. Semantics* 14. https://jbiomedsem.biomedcentral.com/articles/10.1186/s13326-023-00292-w
    — PubMedBERT F1 0,83, kappa 0,62, et l'aveu sur les consignes d'empan.
11. **Complétude des essais randomisés selon CONSORT** (2024), *Scientific Reports* 14.
    https://www.nature.com/articles/s41598-024-72130-7 — phrase + voisines + en-tête de section.
12. **Classifieur PubMedBERT à faible budget d'annotation** (2026, préprint).
    https://www.biorxiv.org/content/10.64898/2026.09.24.754045v1.full — 1 238 phrases, AUC 0,93.
13. **EvidenceBench** (2025). https://arxiv.org/html/2504.18736 — annexe utile
    pour la rédaction du guide.

### Revues vivantes
14. **Mises à jour automatisées en temps réel** (2022), *J. Clin. Epidemiol.*
    https://www.jclinepi.com/article/S0895-4356(22)00213-X/fulltext
15. **Optimiser une revue systématique vivante : 30 mises à jour plus tard** (2023),
    *J. Clin. Epidemiol.* https://www.jclinepi.com/article/S0895-4356(23)00321-9/fulltext
16. **living-review-updater**. https://github.com/mattebso/living-review-updater
    — classe, n'exclut jamais.
17. **Active Matter Living Review** — instantané mensuel, PRISMA régénéré,
    dépôt MIT. https://akmaier.substack.com/p/a-systematic-review-that-keeps-itself

### Bases d'effecteurs
18. **SecretEPDB** (2017), *Scientific Reports* 7:41031.
    https://www.nature.com/articles/srep41031 — 2 142 effecteurs, preuve
    expérimentale exigée mais non détaillée par entrée.
19. **T3SEdb** (2010). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC2957687/
20. **InTxDB** (2025) — interactions effecteur / protéine hôte.
    https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12576788/
