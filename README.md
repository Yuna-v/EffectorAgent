# EffectorAgent

A literature watch for **secreted bacterial effectors**, and for the experiment
that established each one.

The platform collects papers that mention effector proteins — Dot/Icm in
*Legionella*, T1SS to T9SS elsewhere — and records, per paper, **how the protein
was shown to be an effector**: translocation demonstrated at the bench,
secretion, inference from orthology, or an unvalidated prediction. The
distinction between a bench experiment and a computational call is the point of
the whole thing, so it is a first-class field rather than something to read back
out of prose.

The output is a **static site** that works offline, with no server and no build
step. The pipeline is plain Python 3 with **no dependencies**, so it runs
anywhere Python is installed.

Design notes and the reasoning behind each choice are in
[`docs/plateforme_litterature_effecteurs.md`](docs/plateforme_litterature_effecteurs.md)
(in French, as are the code comments; the site interface is in English).

---

## Quick start

```sh
make open            # open site/index.html in a browser
make status          # current volumes
```

First full run, once. The full-text backfill takes a few hours of network time:

```sh
make initial
```

Monthly update, end to end:

```sh
make update          # harvest + full texts + extraction + site
make review          # review the queue in the terminal
make site            # rebuild after reviewing
```

French target names (`ouvrir`, `mois`, `trier`, `etat`…) remain available as
aliases.

---

## Layout

```
config/     lexique.json      17 assay families, 11 secretion systems, negation,
                              hedging and reported speech — hand-editable
            requetes.json     7 Europe PMC corpora
            niveaux.json      the T1–T4 scale and its ECO / GO mapping
data/       effecteurs.tsv    the proteins tracked (see Catalogue below)
store/      articles.jsonl    the harvest, append-only
            fulltext/         cached JATS XML (not versioned)
            claims.jsonl      extracted claims
            decisions.jsonl   human decisions, append-only
            journal_moisson.jsonl   one line per run and per corpus
site/       index.html        the site: offline, no server
annotation/ guide_annotation.md   annotation guide and adjudicated edge cases
            exporter_lot.py   annotation batches as TSV
            accord.py         inter-annotator kappa
automatisation/  veille.yml   GitHub Actions, monthly
            mise_a_jour.sh    cron
            *.plist           launchd
```

---

## The principle not to lose sight of

**Rules propose, humans decide.** An automatically extracted claim carries the
status *unreviewed*. It feeds neither the “Established” column of the site nor
any export meant for a paper. Only `store/decisions.jsonl`, written by
`curate.py`, counts as evidence.

A consequence for measurement: the ordinary review queue is **biased**, because
what gets reviewed is what the rules ranked highly. To publish a precision
figure you need the random batch:

```sh
make eval            # 300 claims drawn at random
make measure         # precision per level, Wilson interval, kappa
```

`mesure.py` refuses to report a global figure when no random batch exists. That
is deliberate.

---

## Evidence levels

| | | ECO | Use in a dataset |
|---|---|---|---|
| **T1** | translocation demonstrated (CyaA, BlaM, split-GFP, GSK, ΔdotA…) | ECO:0000314 | test **and** training |
| **T2** | secretion, interaction with the machine, C-terminal signal | ECO:0000269 | training only |
| **T3** | orthologue of a T1/T2 | ECO:0000250 | training, never in the same fold as a homologous T1 |
| **T4** | unvalidated prediction | ECO:0000363 | never a positive; candidate set |
| **F** | function or structure, not translocation | ECO:0000269 | metadata |
| **ND** | mentioned with no identifiable assay | — | none |

Each assay in `config/lexique.json` also carries a `categorie` field —
`paillasse` (bench) or `calcul` (computational) — which is what the site uses to
separate the two.

---

## Reading the site

Four tabs: **Assays** (the entry point), **Effectors** and **Claims** (the
detailed tables), **Method** (provenance, harvest log, limitations).

The Assays tab answers “by which experiment?”. Ranked bars order experiments by
the number of **proteins** they established — proteins rather than sentences,
since a group repeating one assay across ten papers does not make that assay
more common in the repertoire. Below them, a **protein × experiment** matrix:
one row per protein, one column per assay, bench to the left of the rule and
computational to the right. A **solid** square is evidence reviewed by a human,
an **outlined** square is proposed by the rules. Colour gives the level.
Clicking a column filters on it; clicking a row opens the record.

Filters are a single row of menus above the content.

`/` search · `1`–`4` switch tab · `j` `k` next / previous row · `Enter` open the
record · `Esc` close. A light/dark button sits in the bar: **the page is light
by default** and does not follow the operating system setting.

The URL carries the full state, so any view is shareable:
`index.html#vue=essais&niveau=T1|T2`, or `index.html#eff=lpg0234` to open one
protein directly.

---

## What the pipeline cannot do

- **Supplementary tables.** A screen publishing 275 effectors in an `.xlsx` is
  seen as a single claim with no named subject. Such tables need manual
  treatment (Patel 2024 and Zhu 2011 are the cases here).
- **Papers without open full text.** Only the abstract is read, and abstracts
  rarely name the assay. `isOpenAccess = Y` guarantees nothing: some records
  return 500 or 503 on `fullTextXML`, and those identifiers are remembered in
  `store/fulltext_indisponibles.json`.
- **Effectors outside the catalogue.** Never recognised, but names following the
  usual conventions are collected and listed under the Method tab. Worth
  watching: that is where recently described effectors show up.
- **Two proteins of opposite polarity in one sentence.** “Unlike SidC, LegA3 was
  not translocated” yields two claims of the same polarity, so one of them is
  wrong. This is precisely the limitation that would justify a trained model.

---

## Catalogue

`data/effecteurs.tsv` lists the tracked proteins with public columns only:
identifier, locus, gene name, aliases, organism, expected secretion system. It
is **generated outside this repository**, from whatever curated set a given
project maintains, and committed as a plain table.

Anything a project does not wish to publish — internal confidence levels,
dataset membership, phylogenetic annotations — belongs in a sibling file that
git ignores, never in the versioned catalogue. `build_site.py` enforces the
boundary a second time through its `CHAMPS_INTERNES` constant: listed fields
never reach `site/data.json`, which is the file the site actually serves.

To track a different organism or a different secretion system, replace this
table and adjust `config/requetes.json`. Nothing else in the pipeline is
specific to any one species.
