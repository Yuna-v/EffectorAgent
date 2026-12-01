#!/bin/sh
# Mise a jour mensuelle, en local ou sur un serveur (IFB, ummisco).
#
# Rien de specifique a une machine : python3 de base, un acces sortant HTTPS
# vers www.ebi.ac.uk, et c'est tout. Pas de GPU, pas d'environnement conda.
#
# Installation sur l'IFB ou ummisco, en cron utilisateur :
#   crontab -e
#   17 4 1 * *  /chemin/vers/EffectorAgent/automatisation/mise_a_jour.sh
#
# Sur le Mac, cron n'est pas fiable (machine endormie) : utiliser le fichier
# launchd fourni a cote, qui rattrape les executions manquees.
#
# Le script est idempotent : relance sans risque, il reprend ou il en etait.
set -eu

ICI=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-python3}
JOURNAL="$ICI/store/mise_a_jour.log"
mkdir -p "$ICI/store"

note() { printf '%s  %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" >> "$JOURNAL"; }

note "debut"

# Le verrou evite deux executions simultanees (cron + lancement a la main),
# qui corromperaient articles.jsonl.
VERROU="$ICI/store/.verrou"
if ! mkdir "$VERROU" 2>/dev/null; then
  note "abandon : une mise a jour est deja en cours ($VERROU)"
  exit 0
fi
trap 'rmdir "$VERROU" 2>/dev/null || true' EXIT INT TERM

{
  "$PY" "$ICI/harvest.py"
  "$PY" "$ICI/harvest.py" --textes --max 400
  "$PY" "$ICI/extract.py"
  "$PY" "$ICI/build_site.py"
} >> "$JOURNAL" 2>&1

# Si le dossier est un depot git, on versionne la moisson : c'est ce qui
# permet de dire << voici l'etat de la litterature au 1er mars >> et de le
# rejouer. Sinon on ne fait rien.
if [ -d "$ICI/../.git" ] && command -v git >/dev/null 2>&1; then
  cd "$ICI/.."
  if ! git diff --quiet -- store site 2>/dev/null; then
    git add store site
    git commit -q -m "veille : moisson du $(date +%Y-%m-%d)" || true
    note "commit effectue (pas de push automatique : a faire a la main)"
  fi
fi

A_TRIER=$("$PY" - <<PY
import json
d = json.load(open("$ICI/site/data.json"))
print(sum(1 for r in d["revendications"] if r["statut"] == "a_trier"))
PY
)
note "fin : $A_TRIER revendications en attente de relecture"
printf 'Veille mise a jour. %s revendications en attente de relecture.\n' "$A_TRIER"
printf 'Relecture : make -C %s trier\n' "$ICI"
