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
        catalogue mesure propre etat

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

catalogue:
	$(PY) $(ICI)seed_effecteurs.py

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
	@echo "articles      : $$(wc -l < $(ICI)store/articles.jsonl 2>/dev/null || echo 0)"
	@echo "textes lus    : $$(ls $(ICI)store/fulltext 2>/dev/null | wc -l)"
	@echo "revendications: $$(wc -l < $(ICI)store/claims.jsonl 2>/dev/null || echo 0)"
	@echo "decisions     : $$(wc -l < $(ICI)store/decisions.jsonl 2>/dev/null || echo 0)"

propre:
	rm -f $(ICI)store/claims.jsonl $(ICI)store/stats_extraction.json
	@echo "claims et stats supprimes. articles.jsonl, decisions.jsonl et fulltext/ sont conserves."
