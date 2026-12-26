# Week 22, activity 5: the image of the loader job (semana22-cargador). The build context is the repository's root:
#   docker build --platform linux/amd64 -f semana-22/cargador/Dockerfile .
# desplegar.sh builds and pushes it by digest. It holds public code and the synthetic seed 42: no secret, no AWS SDK.
# The files keep their repository paths, so the job runs the same modules the tests run.
FROM python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY semana-22/cargador/requirements.txt ./
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.txt
COPY semana-19/infra/loader/handler.py semana-19/infra/loader/canarios.py semana-19/infra/loader/ddl_copilot.sql \
     semana-19/infra/loader/legado.sql semana-19/infra/loader/artnot.sql semana-19/infra/loader/red_team.sql \
     semana-19/infra/loader/seed42_datos.sql.gz semana-19/infra/loader/
COPY semana-19/comun/__init__.py semana-19/comun/cargar.py semana-19/comun/
COPY semana-19/seguridad/envenenamiento.py semana-19/seguridad/
COPY semana-22/adaptadores/__init__.py semana-22/adaptadores/opciones.py semana-22/adaptadores/secretos.py semana-22/adaptadores/
COPY semana-22/servicio/__init__.py semana-22/servicio/conexion.py semana-22/servicio/registro.py semana-22/servicio/
COPY semana-22/cargador/principal.py semana-22/cargador/dorado.json semana-22/cargador/filas_n12.json semana-22/cargador/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
ENTRYPOINT ["python", "semana-22/cargador/principal.py"]
