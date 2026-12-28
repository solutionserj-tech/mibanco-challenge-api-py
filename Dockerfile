# syntax=docker/dockerfile:1.7

# ---------------------------------------------------------------------------
# Imagen base fijada por version concreta para que el build sea reproducible.
# El digest exacto se resuelve en CI y queda registrado en los metadatos del
# release; aqui se fija la version para no depender del tag movil "3.12-slim".
#
# slim y no alpine: las ruedas binarias de PyPI se compilan contra glibc
# (manylinux). En alpine, pip no encuentra rueda para varias dependencias y
# compila desde fuente, lo que obliga a meter gcc y cabeceras en la imagen de
# build. La imagen final acaba siendo mas grande, no mas pequena.
# ---------------------------------------------------------------------------
ARG PYTHON_IMAGE=python:3.12.12-slim-trixie

# ---------- 1. Dependencias de ejecucion, aisladas en un prefijo ------------
FROM ${PYTHON_IMAGE} AS deps
WORKDIR /app
COPY requirements.txt ./
# --prefix deja el arbol completo bajo /install y permite copiarlo de una vez a
# la etapa final sin arrastrar pip, setuptools ni la cache.
RUN pip install --no-cache-dir --no-compile --prefix=/install -r requirements.txt

# ---------- 2. Comprobacion de que el codigo al menos compila ---------------
FROM deps AS build
WORKDIR /app
COPY src ./src
# Python no tiene etapa de compilacion, pero compileall recorre todos los
# modulos y falla ante un error de sintaxis en uno que ninguna prueba importe.
# Genera ademas los .pyc que la etapa final reutiliza.
RUN python -m compileall -q src

# ---------- 3. Runtime minimo y sin root ------------------------------------
FROM ${PYTHON_IMAGE} AS runtime

ARG APP_VERSION=0.0.0
ARG COMMIT_SHA=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="mibanco-challenge-api-py" \
      org.opencontainers.image.description="Microservicio del reto tecnico Mibanco, en Python" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${COMMIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="https://github.com/solutionserj-tech/mibanco-challenge-api-py" \
      org.opencontainers.image.licenses="UNLICENSED"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=3000 \
    PYTHONPATH=/app/src \
    APP_VERSION=${APP_VERSION} \
    COMMIT_SHA=${COMMIT_SHA}

WORKDIR /app

# Dos reducciones de superficie, en una sola capa:
#  1. apt-get upgrade aplica los parches publicados despues de que se cortara el
#     tag de la imagen base.
#  2. El runtime solo ejecuta `python -m app.server`: pip y setuptools no hacen
#     falta y son dependencias propias que el escaner reporta. Eliminarlos es la
#     correccion real, no una excepcion en el gate.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && pip uninstall -y pip setuptools wheel 2>/dev/null || true \
    && rm -rf /usr/local/lib/python3.12/ensurepip \
              /usr/local/bin/pip /usr/local/bin/pip3 /usr/local/bin/pip3.12

# La imagen de Python no trae usuario sin privilegios; se crea uno con UID fijo.
# El UID importa: el `securityContext` del framework exige `runAsNonRoot`, y con
# un UID asignado dinamicamente Kubernetes no puede comprobarlo antes de arrancar.
RUN groupadd --system --gid 1001 mibanco \
    && useradd --system --uid 1001 --gid mibanco --no-create-home mibanco

COPY --from=deps --chown=mibanco:mibanco /install /usr/local
COPY --from=build --chown=mibanco:mibanco /app/src ./src

USER mibanco
EXPOSE 3000

# Healthcheck del contenedor. En Kubernetes mandan las sondas del Deployment,
# pero esto hace la imagen util tambien con docker run / docker compose.
#
# La ruta se compone con BASE_PATH, no con /health fijo: la aplicacion monta sus
# rutas bajo ese prefijo, asi que con BASE_PATH=/py el healthcheck tiene que
# pedir /py/health. Dejarlo fijo marcaba el contenedor como unhealthy en el
# unico despliegue donde el prefijo se usa, que es justamente el publico.
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','3000')+os.environ.get('BASE_PATH','').rstrip('/')+'/health', timeout=2).status==200 else 1)"]

# Forma exec: python queda como PID 1 y recibe SIGTERM para el apagado ordenado.
CMD ["python", "-m", "app.server"]
