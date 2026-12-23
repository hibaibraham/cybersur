FROM python:3.12-slim
WORKDIR /srv

# Les dépendances d'abord : Docker réutilise cette couche tant qu'elles ne changent pas.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py recherche.py connaissances.md ./
COPY static ./static

# Numéro de version donné par le pipeline (identifiant du commit).
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
