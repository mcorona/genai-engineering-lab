# Week 22, activity 6: the image of the tools service (Cloud Run `herramientas`). The build context is the repository's root:
#   docker build --platform linux/amd64 -f semana-22/herramientas/Dockerfile .
# desplegar.sh builds and pushes it by digest. It holds public code and no secret: the database connection is IAM, not a
# password. The files keep their repository paths, so the service runs the same modules the tests run.
FROM python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY semana-22/herramientas/requirements.txt ./
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.txt
COPY semana-10/legado/diccionario.json semana-10/legado/
COPY semana-13/golden/reglas_negocio.json semana-13/golden/
COPY semana-13/herramientas/herramientas.py semana-13/herramientas/diccionario_extra.json \
     semana-13/herramientas/permisos.json semana-13/herramientas/
COPY semana-16/legacy-schema-audit/servidor/sql_lectura.py semana-16/legacy-schema-audit/servidor/
COPY semana-19/agente/escritor_orden.py semana-19/agente/
COPY semana-19/computo/__init__.py semana-19/computo/transparency.py semana-19/computo/
COPY semana-19/herramientas/adaptadores.py semana-19/herramientas/catalogo13.py semana-19/herramientas/contrato.py \
     semana-19/herramientas/guardia_sql.py semana-19/herramientas/handler.py semana-19/herramientas/
COPY semana-22/servicio/__init__.py semana-22/servicio/conexion.py semana-22/servicio/guardia.py \
     semana-22/servicio/registro.py semana-22/servicio/servidor.py semana-22/servicio/
COPY semana-22/herramientas/principal.py semana-22/herramientas/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
ENTRYPOINT ["python", "semana-22/herramientas/principal.py"]
