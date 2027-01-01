# Week 22, activity 6: the image of the `worker` service (semana22-worker). The build context is the repository's root:
#   docker build --platform linux/amd64 -f semana-22/worker/Dockerfile .
# The COPY list is the import closure of semana-22/worker/principal.py, measured where every module is read from source.
# Dockerfile.dockerignore names the same files, so nothing else of the repository reaches the image. The files keep their
# repository paths, so the service runs the modules the tests run. No secret is copied: the configuration comes from the
# environment at run time. credenciales.py is here because trazas.py imports it.
FROM python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY semana-22/worker/requirements.txt ./
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.txt
COPY semana-07/prices.json semana-07/
COPY semana-10/legado/diccionario.json semana-10/legado/
COPY semana-13/agente/__init__.py semana-13/agente/loop.py semana-13/agente/respuesta.py semana-13/agente/
COPY semana-13/golden/reglas_negocio.json semana-13/golden/
COPY semana-13/herramientas/__init__.py semana-13/herramientas/diccionario_extra.json \
     semana-13/herramientas/herramientas.py semana-13/herramientas/permisos.json semana-13/herramientas/
COPY semana-14/auth/permisos_oauth.json semana-14/auth/
COPY semana-14/servidor/__init__.py semana-14/servidor/oauth.py semana-14/servidor/primitivas.py \
     semana-14/servidor/salidas.py semana-14/servidor/
COPY semana-17/guardrails/__init__.py semana-17/guardrails/nucleo.py semana-17/guardrails/reglas.py semana-17/guardrails/
COPY semana-17/instrumentacion/__init__.py semana-17/instrumentacion/esquema.py semana-17/instrumentacion/
COPY semana-17/presupuestos/__init__.py semana-17/presupuestos/estimacion.py semana-17/presupuestos/politica.py \
     semana-17/presupuestos/
COPY semana-19/computo/__init__.py semana-19/computo/transparency.py semana-19/computo/
COPY semana-19/agente/capa_determinista.py semana-19/agente/cliente_gateway.py semana-19/agente/construccion.py \
     semana-19/agente/converse_adaptador.py semana-19/agente/escritor_orden.py semana-19/agente/exportador.py \
     semana-19/agente/handler.py semana-19/agente/idioma.py semana-19/agente/metricas.py semana-19/agente/modelo.py semana-19/agente/otlp.py \
     semana-19/agente/perillas.py semana-19/agente/presupuesto.py semana-19/agente/reglas.py semana-19/agente/ruteo.py \
     semana-19/agente/significados.py semana-19/agente/sumidero_logs.py semana-19/agente/traza.py \
     semana-19/agente/trazado.py semana-19/agente/
COPY semana-19/consultas/__init__.py semana-19/consultas/worker.py semana-19/consultas/
COPY semana-19/herramientas/contrato.py semana-19/herramientas/
COPY semana-19/infra/loader/canarios.py semana-19/infra/loader/
COPY semana-22/adaptadores/__init__.py semana-22/adaptadores/comun.py semana-22/adaptadores/credenciales.py \
     semana-22/adaptadores/errores.py semana-22/adaptadores/estado.py semana-22/adaptadores/guardrail.py \
     semana-22/adaptadores/https.py semana-22/adaptadores/modelo.py semana-22/adaptadores/modelo_gemini.py \
     semana-22/adaptadores/modelo_vertex.py semana-22/adaptadores/opciones.py semana-22/adaptadores/precios.py \
     semana-22/adaptadores/trazas.py semana-22/adaptadores/
COPY semana-22/servicio/__init__.py semana-22/servicio/registro.py semana-22/servicio/servidor.py semana-22/servicio/
COPY semana-22/worker/agente_gcp.py semana-22/worker/principal.py semana-22/worker/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
ENTRYPOINT ["python", "semana-22/worker/principal.py"]
