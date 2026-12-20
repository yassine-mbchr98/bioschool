#!/usr/bin/env bash
# Railway: migrate, create the admin once, then start gunicorn on $PORT.
set -e
mkdir -p media
python manage.py migrate --noinput
if [ -n "$BIOSCHOOL_ADMIN_PASSWORD" ]; then
python manage.py shell <<PY
from django.contrib.auth.models import User
if not User.objects.filter(is_superuser=True).exists():
    User.objects.create_superuser("admin", "", "$BIOSCHOOL_ADMIN_PASSWORD")
    print("Admin cree")
PY
fi
exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --timeout 120
