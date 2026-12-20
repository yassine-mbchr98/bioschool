#!/usr/bin/env bash
# Runs ON the Oracle VM (Ubuntu 22.04/24.04). Installs BioSchool with
# MariaDB + gunicorn + Caddy (automatic HTTPS on <IP>.sslip.io).
# Usage: sudo bash installer_serveur.sh /tmp/bioschool_src
set -euo pipefail
SRC="${1:-/tmp/bioschool_src}"
APP=/opt/bioschool
ENVF=/etc/bioschool.env
IP=$(curl -s https://ifconfig.me || hostname -I | awk '{print $1}')
DOMAINE="${DOMAINE:-${IP//./-}.sslip.io}"

echo "==> Swap (small VMs like E2.1.Micro have 1 GB RAM)"
if [ ! -f /swapfile ] && [ "$(awk '/MemTotal/{print $2}' /proc/meminfo)" -lt 3000000 ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
MEMKB=$(awk '/MemTotal/{print $2}' /proc/meminfo)
WORKERS=$([ "$MEMKB" -lt 3000000 ] && echo 2 || echo 3)

echo "==> Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-dev build-essential pkg-config \
  libmariadb-dev mariadb-server rsync curl debian-keyring debian-archive-keyring apt-transport-https gnupg
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y && apt-get install -y caddy
fi

echo "==> Firewall (Oracle Ubuntu images block 80/443 in iptables)"
for p in 80 443; do
  iptables -C INPUT -p tcp --dport $p -j ACCEPT 2>/dev/null || iptables -I INPUT 5 -p tcp --dport $p -j ACCEPT
done
command -v netfilter-persistent >/dev/null && netfilter-persistent save || true

echo "==> User + code"
id bioschool >/dev/null 2>&1 || useradd --system --home $APP --shell /usr/sbin/nologin bioschool
mkdir -p $APP
rsync -a --delete --exclude venv --exclude media --exclude staticfiles \
  --exclude cle_appareil.txt --exclude cle_claude.txt "$SRC"/ $APP/
mkdir -p $APP/media

echo "==> Secrets"
if [ ! -f $ENVF ]; then
  DBPASS=$(openssl rand -hex 16)
  cat > $ENVF <<E2
BIOSCHOOL_SECRET_KEY=$(openssl rand -hex 32)
BIOSCHOOL_DEBUG=0
BIOSCHOOL_ORIGINES=https://$DOMAINE
BIOSCHOOL_DB_NAME=bioschool
BIOSCHOOL_DB_USER=bioschool
BIOSCHOOL_DB_PASSWORD=$DBPASS
BIOSCHOOL_DB_HOST=127.0.0.1
E2
  chmod 600 $ENVF
fi
set -a; . $ENVF; set +a

echo "==> Database"
systemctl enable --now mariadb
mysql -u root <<SQL
CREATE DATABASE IF NOT EXISTS bioschool CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'bioschool'@'localhost' IDENTIFIED BY '$BIOSCHOOL_DB_PASSWORD';
CREATE USER IF NOT EXISTS 'bioschool'@'127.0.0.1' IDENTIFIED BY '$BIOSCHOOL_DB_PASSWORD';
GRANT ALL ON bioschool.* TO 'bioschool'@'localhost';
GRANT ALL ON bioschool.* TO 'bioschool'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL

echo "==> Python"
[ -d $APP/venv ] || python3 -m venv $APP/venv
$APP/venv/bin/pip install -q --upgrade pip
$APP/venv/bin/pip install -q -r $APP/requirements.txt gunicorn
cd $APP
$APP/venv/bin/python compiler_traductions.py || true
$APP/venv/bin/python manage.py migrate --noinput
$APP/venv/bin/python manage.py collectstatic --noinput
FIRST=0
if ! $APP/venv/bin/python manage.py shell -c "from django.contrib.auth.models import User;import sys;sys.exit(0 if User.objects.filter(is_superuser=True).exists() else 1)"; then
  FIRST=1
  ADMINPASS=$(openssl rand -base64 12 | tr -d '/+=')
  [ "${DONNEES_DEMO:-0}" = 1 ] && $APP/venv/bin/python manage.py loaddata donnees.json
  DJANGO_SUPERUSER_PASSWORD=$ADMINPASS $APP/venv/bin/python manage.py createsuperuser --noinput --username admin --email admin@example.com
fi
chown -R bioschool:bioschool $APP
chmod 755 $APP $APP/staticfiles

echo "==> Services"
cat > /etc/systemd/system/bioschool.service <<E3
[Unit]
Description=BioSchool (gunicorn)
After=network.target mariadb.service
[Service]
User=bioschool
WorkingDirectory=$APP
EnvironmentFile=$ENVF
ExecStart=$APP/venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers $WORKERS --timeout 120
Restart=always
[Install]
WantedBy=multi-user.target
E3
cat > /etc/caddy/Caddyfile <<E4
$DOMAINE {
    handle_path /static/* {
        root * $APP/staticfiles
        file_server
    }
    handle {
        reverse_proxy 127.0.0.1:8000
    }
}
E4
systemctl daemon-reload
systemctl enable --now bioschool
systemctl restart bioschool caddy

echo
echo "======================================================"
echo " Site: https://$DOMAINE"
[ $FIRST = 1 ] && echo " Admin login: admin / $ADMINPASS   (change it after login)"
echo "======================================================"
