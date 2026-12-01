# Veille bibliographique sur les effecteurs secretes.
# Aucune dependance : python3 de base suffit, sur le Mac comme sur l'IFB.
#
#   make mois      la mise a jour mensuelle, de bout en bout
#   make trier     la file de relecture au terminal
#   make ouvrir    ouvre le site dans le navigateur
#
PY ?= python3
ICI := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

.PHONY: aide mois moisson textes extraction site trier eval ouvrir servir \
        catalogue mesure propre etat \
        help update harvest fulltext extract review measure open serve \
        clean status

aide:
	@sed -n '1,10p' $(ICI)Makefile
	@echo
	@echo "Cibles :"
	@grep -E '^[a-z-]+:' $(ICI)Makefile | cut -d: -f1 | sort | tr '\n' ' '
	@echo

# -- chaine complete -------------------------------------------------------

mois: moisson textes extraction site
	@echo
	@echo "Mise a jour terminee. A faire a la main maintenant :"
	@echo "  make trier     relire les nouvelles revendications"
	@echo "  make site      reconstruire apres relecture"

moisson:
	$(PY) $(ICI)harvest.py

textes:
	$(PY) $(ICI)harvest.py --textes --max 400

extraction:
	$(PY) $(ICI)extract.py

site:
	$(PY) $(ICI)build_site.py

# Le catalogue est produit hors depot : si le generateur n'est pas la, on
# garde simplement data/effecteurs.tsv tel qu'il est versionne, ce qui suffit
# a faire tourner toute la chaine.
catalogue:
	@if [ -f $(ICI)seed_effecteurs.py ]; then \
		$(PY) $(ICI)seed_effecteurs.py; \
	else \
		echo "pas de generateur de catalogue ici : on garde data/effecteurs.tsv"; \
	fi

# -- premier remplissage ---------------------------------------------------

initial: catalogue
	$(PY) $(ICI)harvest.py --tout
	$(PY) $(ICI)harvest.py --textes --max 2500
	$(PY) $(ICI)extract.py
	$(PY) $(ICI)build_site.py

# -- curation --------------------------------------------------------------

trier:
	$(PY) $(ICI)curate.py

# Lot aleatoire : le seul qui autorise a publier un chiffre de precision.
eval:
	$(PY) $(ICI)curate.py --eval 300

mesure:
	$(PY) $(ICI)mesure.py

# -- consultation ----------------------------------------------------------

ouvrir:
	open $(ICI)site/index.html || xdg-open $(ICI)site/index.html

servir:
	@echo "http://localhost:8765/"
	cd $(ICI)site && $(PY) -m http.server 8765

etat:
	@echo "articles      : $$(cat $(ICI)store/articles.jsonl 2>/dev/null | wc -l)"
	@echo "textes lus    : $$(ls $(ICI)store/fulltext 2>/dev/null | wc -l)"
	@echo "revendications: $$(cat $(ICI)store/claims.jsonl 2>/dev/null | wc -l)"
	@echo "decisions     : $$(cat $(ICI)store/decisions.jsonl 2>/dev/null | wc -l)"

propre:
	rm -f $(ICI)store/claims.jsonl $(ICI)store/stats_extraction.json
	@echo "claims et stats supprimes. articles.jsonl, decisions.jsonl et fulltext/ sont conserves."

# -- noms anglais ----------------------------------------------------------
# Le README est en anglais ; ces alias evitent de le faire citer des cibles
# francaises. Les deux jeux de noms marchent.

help:    aide
update:  mois
harvest: moisson
fulltext: textes
extract: extraction
review:  trier
measure: mesure
open:    ouvrir
serve:   servir
clean:   propre
status:  etat
