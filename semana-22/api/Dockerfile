# Week 22, activity 6: the image of the api service (semana22-api), the front door of the asynchronous flow (ADR 0024).
# The build context is the repository's root:
#   docker build --platform linux/amd64 -f semana-22/api/Dockerfile .
# It holds public code only: no secret, no SDK for AWS, no trace exporter (trazas.py is not copied; cola.py needs only the token).
# The files keep their repository paths, so the service runs the same modules the tests run.
FROM python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY semana-22/api/requirements.txt ./
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.txt
COPY semana-19/agente/traza.py semana-19/agente/
COPY semana-19/computo/__init__.py semana-19/computo/transparency.py semana-19/computo/
COPY semana-19/consultas/__init__.py semana-19/consultas/api.py semana-19/consultas/
COPY semana-22/adaptadores/__init__.py semana-22/adaptadores/cola.py semana-22/adaptadores/credenciales.py \
     semana-22/adaptadores/estado.py semana-22/adaptadores/https.py semana-22/adaptadores/opciones.py semana-22/adaptadores/
COPY semana-22/api/identidad.py semana-22/api/principal.py semana-22/api/
COPY semana-22/servicio/__init__.py semana-22/servicio/registro.py semana-22/servicio/servidor.py semana-22/servicio/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
ENTRYPOINT ["python", "semana-22/api/principal.py"]
