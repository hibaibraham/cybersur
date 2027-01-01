#!/bin/bash
# Installe le modèle décrit dans un profil, puis règle l'application dessus.
# Pipeline :       bash deploy/deployer_modele.sh                  (lit deploy/modele.env)
# Bascule directe : bash deploy/deployer_modele.sh deploy/v1.env
set -euo pipefail

PROFIL=${1:-deploy/modele.env}
APPLI=${APPLI:-/opt/llm}
CREATEUR=$(pwd)/finetune/creer_modele.sh
source "$PROFIL"
MODELE="$MODEL_NOM:$MODEL_VERSION"
TEMPORAIRE="$APPLI/.modele-en-cours.gguf"       # sur le disque : /tmp est en mémoire vive
trap 'rm -f "$TEMPORAIRE"' EXIT                 # même en cas d'erreur, ne pas laisser 2 Go

compose() { (cd "$APPLI" && docker compose "$@"); }

# Le prompt sera écrit entre guillemets dans .env : on refuse ce qui casserait le fichier.
if [[ "$SYSTEM_PROMPT" == *[\"\$]* ]]; then
  echo "SYSTEM_PROMPT ne doit contenir ni guillemet double ni \$"; exit 1
fi

echo "== Modèle demandé : $MODELE"
if compose exec -T ollama ollama list | awk '{print $1}' | grep -qxF "$MODELE"; then
  echo "Déjà présent dans Ollama : rien à télécharger"
else
  echo "== 1/3 Téléchargement depuis le registre : $MODEL_S3"
  aws s3 cp "$MODEL_S3" "$TEMPORAIRE" --no-progress
  echo "== 2/3 Vérification de l'empreinte SHA-256"
  if ! echo "$MODEL_SHA256  $TEMPORAIRE" | sha256sum -c -; then
    echo "Empreinte différente : fichier corrompu ou MODEL_SHA256 faux. Rien n'a été changé."; exit 1
  fi
  echo "== 3/3 Création dans Ollama"
  compose cp "$TEMPORAIRE" ollama:/tmp/modele.gguf
  compose cp "$CREATEUR" ollama:/tmp/creer_modele.sh
  compose exec -T ollama sh /tmp/creer_modele.sh /tmp/modele.gguf "$MODELE"
fi

echo "== Bascule de l'application sur $MODELE"
sed -i -e "s|^MODEL=.*|MODEL=$MODELE|" -e '/^SYSTEM_PROMPT=/d' "$APPLI/.env"
printf 'SYSTEM_PROMPT="%s"\n' "$SYSTEM_PROMPT" >> "$APPLI/.env"
echo "Réglages mis à jour : l'application doit maintenant être redémarrée"
