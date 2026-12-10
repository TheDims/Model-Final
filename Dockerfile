# SolarHome Forecast - Model Final (MADS4E, ISEP 2026)
# Two images from one Dockerfile:
#   app       the app + model + code, no datasets              docker build --target app -t solarhome-app .
#   app-data  the same + the cleaned datasets + combined set   docker build --target app-data -t solarhome-app-data .
# Run:  docker run -p 8501:8501 solarhome-app      ->  http://localhost:8501   (or: docker compose up)
# The app needs internet for the live weather forecast (Open-Meteo).

FROM python:3.13-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    SOLARHOME_USER_DIR=/home/solar/gebruiker
WORKDIR /srv/solarhome
COPY requirements.txt .
RUN pip install -r requirements.txt
# code, model files, results and docs - no datasets (data/: only the README and the small ERA5 cache)
COPY *.py *.md LICENSE requirements.txt ./
COPY .streamlit/ .streamlit/
COPY solarcore/ solarcore/
COPY app/ app/
COPY modellen/ modellen/
COPY resultaten/ resultaten/
COPY data/README.md data/era5_*.csv data/
RUN useradd --create-home solar && mkdir -p "$SOLARHOME_USER_DIR" && chown -R solar /home/solar
USER solar
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"
CMD ["python", "-m", "streamlit", "run", "app/app.py", "--server.address=0.0.0.0", "--server.port=8501", \
     "--server.headless=true", "--browser.gatherUsageStats=false"]

# ---------- app + datasets ----------
# Needs the data on your computer first (see data/README.md), then: python build_combined_dataset.py
# The Kaggle licence is "Data files (c) Original Authors" (not open): push this image only to a PRIVATE registry,
# or remove data/Plant_*.csv, data/clean/ and data/combined/ before building a public one.
FROM app AS app-data
# everything in data/ that .dockerignore lets through (cleaned data, ERA5 caches, data/combined*/)
COPY --chown=solar data/ data/
# research scripts write tables and figures to resultaten/ and models to modellen/
USER root
RUN chown -R solar resultaten modellen
USER solar
CMD ["python", "-c", "print('SolarHome research image. Example: docker compose run --rm research python task10_neighbours.py')"]
