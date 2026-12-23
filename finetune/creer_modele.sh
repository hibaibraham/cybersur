#!/bin/sh
# À lancer DANS le conteneur Ollama : sh creer_modele.sh FICHIER.gguf NOM
# Reprend le gabarit de conversation de llama3.2:3b, le même que pendant l'entraînement.
set -eu
FICHIER=${1:?indiquez le fichier GGUF}
NOM=${2:?indiquez le nom du modele}
RECETTE=/tmp/Modelfile.cybersur

[ -s "$FICHIER" ] || { echo "Fichier introuvable ou vide : $FICHIER"; exit 1; }

echo "FROM $FICHIER" > "$RECETTE"
# On garde TEMPLATE et PARAMETER ; on retire les commentaires, l'ancien FROM et la licence.
ollama show --modelfile llama3.2:3b | sed -e '/^LICENSE/,$d' -e '/^#/d' -e '/^FROM /d' >> "$RECETTE"
grep -q '^TEMPLATE' "$RECETTE" || { echo "Gabarit absent : installez d'abord llama3.2:3b"; exit 1; }

ollama create "$NOM" -f "$RECETTE"
rm -f "$FICHIER" "$RECETTE"
ollama list
