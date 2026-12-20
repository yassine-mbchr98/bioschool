#!/usr/bin/env bash
# Runs on YOUR Mac. Copies the site to the Oracle VM and installs it.
# Usage: bash deploy/envoyer.sh <VM_PUBLIC_IP>      (add DONNEES_DEMO=1 to load demo data)
set -euo pipefail
IP="${1:?Give the VM public IP}"
CIBLE="ubuntu@$IP"
cd "$(dirname "$0")/.."
rsync -az --delete -e "ssh -o StrictHostKeyChecking=accept-new" \
  --exclude venv --exclude media --exclude staticfiles --exclude __pycache__ \
  --exclude '*.sqlite3' --exclude application/build --exclude esp32/pointage/secrets.h \
  --exclude cle_claude.txt --exclude cle_appareil.txt --exclude .DS_Store \
  ./ "$CIBLE":/tmp/bioschool_src/
ssh "$CIBLE" "sudo DONNEES_DEMO=${DONNEES_DEMO:-0} bash /tmp/bioschool_src/deploy/installer_serveur.sh /tmp/bioschool_src"
# Optional secrets, copied only if present next to manage.py
for f in cle_appareil.txt cle_claude.txt; do
  if [ -f "$f" ]; then
    scp "$f" "$CIBLE":/tmp/ && ssh "$CIBLE" "sudo install -o bioschool -m 600 /tmp/$f /opt/bioschool/$f && rm /tmp/$f && sudo systemctl restart bioschool"
  fi
done
