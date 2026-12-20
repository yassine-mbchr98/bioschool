FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential pkg-config default-libmysqlclient-dev libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn whitenoise
COPY . .
RUN BIOSCHOOL_DEBUG=0 python compiler_traductions.py || true
RUN BIOSCHOOL_DEBUG=0 python manage.py collectstatic --noinput
CMD ["bash", "deploy/railway_demarrage.sh"]
