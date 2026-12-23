"""Week 22, activity 2: check the matrix's rows and write them into resultados/matriz.md ($0, offline).

    python semana-22/matriz/generar.py              # exit 1 if a row has a defect or the document is out of date
    python semana-22/matriz/generar.py --escribir   # (--write) the same check, then the document's generated block

resultados/matriz.json is the only place where a row is edited. A row is accepted when:

- it is one of the plan's rows (CAPAS), in the plan's order, with every field and no markup in its texts;
- each cloud's side has a source: an official page of that cloud, the date it was read and its words;
- a "measured" mark names a result file, or the week's README, of that cloud's runs (Google Cloud: weeks 12 and 22;
  Azure: week 22);
- every figure in its texts is in the files, the quotes or the price list (precios.json) of the same clouds.

The texts and links come from web pages and end in a public document, so what does not fit is rejected, not cleaned.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

RAIZ = Path(__file__).absolute().parents[2]
INICIO = "<!-- rows:begin (generated from matriz.json by semana-22/matriz/generar.py --escribir; do not edit) -->"
FIN = "<!-- rows:end -->"
INICIO_DE_LA_SEMANA = date(2026, 12, 22)

CAPAS = {   # the plan's rows: layer -> (title, ids in order)
    "models": ("Models", ["model-hosting", "claude-availability", "claude-quota-new-accounts", "native-model",
                          "prompt-caching", "batch-inference", "model-routing", "provisioned-capacity"]),
    "agents": ("Agents", ["agent-runtime", "tool-gateway", "tool-policy", "prompt-management", "agent-evaluation"]),
    "safety": ("Safety", ["guardrails", "prompt-attack-detection", "pii-filters", "grounding-checks"]),
    "data": ("Data", ["relational-iam-auth", "vector-store", "managed-rag", "async-state-store"]),
    "compute": ("Compute and flow", ["serverless-compute", "async-api", "human-approval-workflow"]),
    "identity": ("Identity and keys", ["user-auth-scopes", "workload-identity", "secrets", "customer-managed-keys"]),
    "network": ("Network", ["private-endpoints", "no-egress"]),
    "operations": ("Operations", ["metrics", "traces", "genai-observability", "dashboards-alarms",
                                  "budgets-spend-freeze", "audit-trail"]),
    "delivery": ("Delivery", ["iac", "ci-federation"]),
}
NUBES = {"aws": "AWS", "azure": "Azure", "gcp": "Google Cloud"}   # key in a row -> name, here and in precios.json
MARCAS = {"measured": "Measured", "documented": "Documented", "not offered": "Not offered"}
BRECHAS = {"sin_equivalente": "No equivalent", "distinto": "Behaves differently", "costo": "Costs differently"}

COMUNES = {"platform.claude.com", "developer.hashicorp.com", "registry.terraform.io", "docs.github.com"}
DOMINIOS = {"aws": COMUNES | {"docs.aws.amazon.com", "aws.amazon.com"},
            "azure": COMUNES | {"learn.microsoft.com", "azure.microsoft.com"},
            "gcp": COMUNES | {"cloud.google.com", "docs.cloud.google.com", "ai.google.dev"}}
REGISTRO = r"/(resultados/|README\.md\Z)"   # where a week records what it measured
EVIDENCIA = {"aws": r"semana-\d\d" + REGISTRO, "azure": "semana-22" + REGISTRO, "gcp": "semana-(12|22)" + REGISTRO}
URL = re.compile(r"https://[^\s()<>\[\]|\"]+")
CIFRA = r"\d+(?:\.\d+)*"


# --- The shape of a row ------------------------------------------------------------------------------------------

def _objeto(**propiedades) -> dict:
    return {"type": "object", "properties": propiedades, "required": list(propiedades), "additionalProperties": False}


def _lista(de: dict) -> dict:
    return {"type": "array", "items": de}


CADENA = {"type": "string", "pattern": r"\S"}
# Shown in a table of a public page: no markup, no new line, and no bare link, which GitHub would make clickable.
TEXTO = {"type": "string", "pattern": r"^(?=.*\S)(?!.*(://|www\.))[^\n\r|<>\[\]]+\Z"}
TEXTO_O_NADA = {"anyOf": [TEXTO, {"type": "null"}]}
FUENTES = _lista(_objeto(url=CADENA, leido=CADENA, cita=CADENA))
OTRA_NUBE = _objeto(equivalente=TEXTO_O_NADA, marca={"enum": list(MARCAS)}, estado={"enum": ["GA", "preview", "not stated", None]},
                    evidencia=_lista(CADENA), fuentes=FUENTES, brecha=_objeto(**{b: TEXTO_O_NADA for b in BRECHAS}))
FILA = Draft202012Validator(_objeto(
    id={"type": "string", "pattern": r"^[a-z]+(-[a-z]+)*\Z"}, capa={"enum": list(CAPAS)}, capacidad=TEXTO,
    aws=_objeto(mecanismo=TEXTO, uso={"enum": ["used", "tried and dropped", "decided against"]}, resultado=TEXTO,
                marca={"enum": ["measured", "documented"]}, evidencia=_lista(CADENA), decision=_lista(CADENA),
                fuentes=FUENTES),
    azure=OTRA_NUBE, gcp=OTRA_NUBE))


def _forma(fila: dict) -> list[str]:
    errores = sorted(FILA.iter_errors(fila), key=lambda e: [str(p) for p in e.absolute_path])
    return [f"{'.'.join(map(str, e.absolute_path))}: {e.message}" for e in errores]


# --- What backs a row --------------------------------------------------------------------------------------------

def _es_de_la_semana(leido: str) -> bool:
    try:
        return date.fromisoformat(leido) >= INICIO_DE_LA_SEMANA
    except ValueError:
        return False


def _fuentes(nube: str, lado: dict) -> list[str]:
    malas = []
    for n, f in enumerate(lado["fuentes"]):
        if not URL.fullmatch(f["url"]) or urlsplit(f["url"]).netloc not in DOMINIOS[nube]:
            malas.append(f"{nube}.fuentes.{n}.url: {f['url']}")
        if not _es_de_la_semana(f["leido"]):
            malas.append(f"{nube}.fuentes.{n}.leido: {f['leido']}")
    return malas


def _marca(nube: str, lado: dict) -> list[str]:
    """What the mark promises: a measurement has its files; anything else, a source; and a service is named unless the
    cloud does not offer one. A documented row may also cite a file: the one that records why nothing was measured."""
    malas = []
    if lado["marca"] == "measured" and not lado["evidencia"]:
        malas.append(f"{nube}: measured, without an evidence file")
    if not lado["fuentes"] and (nube != "aws" or lado["marca"] != "measured"):
        malas.append(f"{nube}: {lado['marca']}, without a source")
    if nube != "aws" and (lado["marca"] == "not offered") != (lado["equivalente"] is None):
        malas.append(f"{nube}: {lado['marca']}, with the service {lado['equivalente']}")
    return malas


def _archivos(nube: str, lado: dict, raiz: Path) -> list[str]:
    reglas = [("evidencia", EVIDENCIA[nube]), ("decision", r"semana-\d\d/")]
    return [f"{nube}.{campo}: {ruta}" for campo, regla in reglas for ruta in lado.get(campo, [])
            if ".." in ruta or not re.match(regla, ruta) or not (raiz / ruta).is_file()]


def _cifras(texto: str, patron: str) -> dict[Decimal | str, str]:
    """The figures of a text by value (0.10 is 0.1, 1,815 is 1815); a version such as 1.17.2 stays as written."""
    salida = {}
    for cifra in re.findall(patron, re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", texto)):
        try:
            salida[Decimal(cifra)] = cifra
        except InvalidOperation:
            salida[cifra] = cifra
    return salida


def _respaldo(nube: str, lado: dict, raiz: Path) -> str:
    """Everything the lab read about one side of a row: its files, its quotes and its cloud's rows of the price list."""
    precios = json.loads((raiz / "semana-22/resultados/precios.json").read_text(encoding="utf-8"))
    archivos = [(raiz / r).read_text(encoding="utf-8") for r in lado["evidencia"] + lado.get("decision", [])]
    return "\n".join(archivos + [f["cita"] for f in lado["fuentes"]]
                     + [f"{_decimal(p['valor'])} {p['gratis']} {p['cita']}" for p in precios if p["nube"] == NUBES[nube]])


def _decimal(valor):
    """A price as a person writes it: 0.000026, and not Python's 2.6e-05."""
    return f"{Decimal(str(valor)):f}" if isinstance(valor, float) else valor


def _sin_respaldo(donde: str, texto: str | None, respaldo: str) -> list[str]:
    """The figures of a text that its sources do not hold. A digit inside a name (S3, haiku-4-5) is not a figure."""
    conocidas = _cifras(respaldo, CIFRA)
    return [f"{donde}: figure without a source: {cifra}"
            for valor, cifra in _cifras(texto or "", rf"(?<![\w.-]){CIFRA}").items() if valor not in conocidas]


def _figuras(fila: dict, raiz: Path) -> list[str]:
    aws = fila["aws"]
    base = _respaldo("aws", aws, raiz)
    malas = [m for c in ("mecanismo", "resultado") for m in _sin_respaldo(f"aws.{c}", aws[c], base)]
    for nube in ("azure", "gcp"):
        lado = fila[nube]
        respaldo = "\n".join([base, aws["mecanismo"], aws["resultado"], _respaldo(nube, lado, raiz)])
        textos = {"equivalente": lado["equivalente"], **{f"brecha.{b}": t for b, t in lado["brecha"].items()}}
        malas += [m for c, t in textos.items() for m in _sin_respaldo(f"{nube}.{c}", t, respaldo)]
    return malas


def defectos(fila: dict, raiz: Path = RAIZ) -> list[str]:
    """What a row lacks to be published, as `field: reason`. Each check reads what the one before it accepted."""
    if malas := _forma(fila):
        return malas
    if malas := [m for n in NUBES for m in _fuentes(n, fila[n]) + _marca(n, fila[n]) + _archivos(n, fila[n], raiz)]:
        return malas
    return _figuras(fila, raiz)


def defectos_de_la_matriz(filas: list[dict], raiz: Path = RAIZ) -> list[str]:
    """The defects of each row, and the plan's rows that are missing, unknown, repeated or out of order."""
    plan = [(capa, i) for capa, (_, ids) in CAPAS.items() for i in ids]
    estan = [(f.get("capa"), f.get("id")) for f in filas]
    malas = [f"{f.get('id')}: {d}" for f in filas for d in defectos(f, raiz)]
    malas += [f"missing: {i}" for capa, i in plan if (capa, i) not in estan]
    malas += [f"unknown: {capa}/{i}" for capa, i in estan if (capa, i) not in plan]
    malas += [f"repeated: {i}" for (_, i), veces in Counter(estan).items() if veces > 1]
    if not malas and estan != plan:
        malas.append("order: the rows are not in the plan's order")
    return malas


# --- What the reader sees ----------------------------------------------------------------------------------------

def _enlace(ruta: str) -> str:
    adr = re.search(r"/adr/(\d{4})-", ruta)
    nombre = f"ADR {adr[1]}" if adr else f"week {ruta[7:9]}, {ruta.rsplit('/', 1)[1]}"
    return f"[{nombre}](../../{ruta})"


def _frase(texto: str) -> str:
    return texto.rstrip(". ") + "."


def _citadas(fuentes: list[dict]) -> str:
    """`[1](url), [2](url), read 2026-12-23`: each page once, with the dates it was read."""
    if not fuentes:
        return ""
    paginas = dict.fromkeys(f["url"] for f in fuentes)
    fechas = " and ".join(sorted({f["leido"] for f in fuentes}))
    return "Sources: " + ", ".join(f"[{n}]({url})" for n, url in enumerate(paginas, 1)) + f", read {fechas}"


def _celda_aws(lado: dict) -> str:
    enlaces = ", ".join(_enlace(r) for r in lado["evidencia"] + lado["decision"])
    partes = [f"*{lado['uso'].capitalize()}.*", _frase(lado["mecanismo"]),
              f"**{MARCAS[lado['marca']]}:** {_frase(lado['resultado'])}", enlaces, _citadas(lado["fuentes"])]
    return " ".join(p for p in partes if p)


def _celda(lado: dict) -> str:
    estado = {None: "", "not stated": ", release status not stated"}.get(lado["estado"], f", {lado['estado']}")
    partes = [_frase(lado["equivalente"]) if lado["equivalente"] else "", f"**{MARCAS[lado['marca']]}**{estado}.",
              ", ".join(_enlace(r) for r in lado["evidencia"]), _citadas(lado["fuentes"])]
    return " ".join(p for p in partes if p)


def _celda_brecha(lado: dict) -> str:
    return "<br>".join(f"*{BRECHAS[b]}:* {t}" for b, t in lado["brecha"].items() if t) or "No gap found."


def _tabla(encabezado: list[str], filas: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(f) + " |" for f in [encabezado, ["---"] * len(encabezado), *filas])


def tablas(filas: list[dict]) -> str:
    """Two tables per layer: what each cloud has, and the gaps against AWS."""
    partes = []
    for capa, (titulo, _) in CAPAS.items():
        if propias := [f for f in filas if f["capa"] == capa]:
            servicios = [[f'<a id="{f["id"]}"></a>**{f["capacidad"]}**', _celda_aws(f["aws"]), _celda(f["azure"]),
                          _celda(f["gcp"])] for f in propias]
            brechas = [[f["capacidad"], _celda_brecha(f["azure"]), _celda_brecha(f["gcp"])] for f in propias]
            partes += [f"### {titulo}", _tabla(["Capability", "AWS, in the lab", "Azure", "Google Cloud"], servicios),
                       _tabla(["Capability", "Gaps on Azure", "Gaps on Google Cloud"], brechas)]
    return "\n\n".join(partes)


def resumen(filas: list[dict]) -> str:
    """How many rows each cloud has under each mark."""
    cuentas = {n: Counter(f[n]["marca"] for f in filas) for n in NUBES}
    return _tabla(["Cloud", *MARCAS.values()], [[NUBES[n], *(str(c[m]) for m in MARCAS)] for n, c in cuentas.items()])


def ruta_datos(raiz: Path) -> Path:
    return raiz / "semana-22/resultados/matriz.json"


def _al_dia(documento: str, filas: list[dict]) -> str:
    if documento.count(INICIO) != 1 or documento.count(FIN) != 1:
        raise ValueError(f"matriz.md needs one {INICIO} and one {FIN}")
    antes, resto = documento.split(INICIO)
    return f"{antes}{INICIO}\n\n{resumen(filas)}\n\n{tablas(filas)}\n\n{FIN}{resto.split(FIN)[1]}"


def main(argv: list[str] | None = None, raiz: Path = RAIZ) -> int:
    p = argparse.ArgumentParser(description="Check the matrix's rows and write them into resultados/matriz.md")
    p.add_argument("--escribir", "--write", action="store_true", help="write the generated block of matriz.md")
    escribir = p.parse_args(argv).escribir
    filas = json.loads(ruta_datos(raiz).read_text(encoding="utf-8"))
    if malas := defectos_de_la_matriz(filas, raiz):
        print("\n".join(malas))
        return 1
    md = ruta_datos(raiz).with_suffix(".md")
    actual = md.read_text(encoding="utf-8")
    nuevo = _al_dia(actual, filas)
    if nuevo != actual:
        if not escribir:
            print("matriz.md is out of date: run semana-22/matriz/generar.py --escribir")
            return 1
        md.write_text(nuevo, encoding="utf-8")
    print(f"{len(filas)} rows, no defects")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
