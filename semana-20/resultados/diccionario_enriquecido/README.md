# Enriched data dictionary: a draft for review

Week 20, activity 5. The model's description of each column of the legacy views and of each table, in Spanish and
English, next to the week 16 audit's facts. It is a **draft for Manuel's review**: it is **not loaded** into the
Knowledge Base, the loader or any prompt until Manuel reviews it and gives his OK. Terms: [glossary](../../../docs/glossary.md).

| File | What it holds |
|---|---|
| `diccionario.json` | Per column: the audit's facts (meaning, type, unit, personal data, keys), the model's answers in `es` and `en`, the deterministic verdict, the judge's scores where the record was sampled, and `revisar`. Per table: the same, in English |
| `diccionario.md` | The same as tables, one section per database table, for reading |

## How it was made

- **Source:** the on-demand run of 2026-11-29: Claude Haiku 4.5 through the application inference profile
  `semana19-enriquecimiento`, 101 records (`../lote/on_demand.jsonl`). The batch inference job was refused at the
  account level (`../batch.md` section 4.3). When it runs, this draft is rebuilt from its output.
- **Facts given to the model:** the audit's facts and the seed 42 database's counts and samples. Personal-data
  samples are masked and the injected notes are withheld (`../lote/hechos.json`).
- **Checks:** the deterministic rules (`../lote/calidad_on_demand.json`, 98 of 101 pass) and the week 19 judge on 30
  records (`../lote/juez.json`).
- **Generated** by `semana-20/lote/publicar.py --escribir`; a test holds the committed files equal to what it builds.
  Do not edit them by hand: corrections go into the review, not into these files.

## What to review

Each entry's `revisar` (the last column in the Markdown) lists:
- a rule that fails, with a `pii` that differs from the audit named as such;
- a `pii` that differs between Spanish and English;
- a confidence of `baja`;
- a judge score below 1.

An empty list means nothing was flagged, not that the entry was reviewed.

Each table's section in `diccionario.md` ends with **Judge's notes**: the judge's explanation of each score below 1,
verbatim.

### How to review each kind of flag

| Flag | What to check | Possible decisions |
|---|---|---|
| `pii ... against the audit's ...` | Does the column, alone, identify a natural person or hold their data (name, email, phone, tax ID, user)? An identifier or job title of a row that links to a person may be personal data under Mexico's LFPDPPP even when the audit says no | Keep the audit's value and correct the answer; or change the audit's value (week 16's truth), which also changes the deterministic rule's reference |
| `pii differs between es and en` | Which of the two is right, by the check above | Correct the wrong one; the two languages must agree |
| `judge Faithfulness 0.75` | Read the note: does it name something the answer adds that the facts do not hold (a meaning, a location, a uniqueness)? Compare the answer with the audit's meaning in the same row | A real addition: correct the description. A style remark ("more concise", "slight rephrasing"): no change. The judge wrong against the facts: no change, recorded as a judge error |
| `confidence baja` | Is the low confidence explained by missing facts (no rows, withheld samples)? | Keep it if the reason holds; the description may still be right |
| `rule ... fails` | The rule's name says which fact is missing (`unidad`, `llave_primaria`, `llave_foranea`, `reglas_citadas`, `idioma`, `oraciones`) | Correct the answer to carry it |

Known items:
- **`prvcto.cto_id` and `prvcto.cto_crg`:** the model marks them as personal data, against the audit.
- **`artnot.not_txt.en`:** it reads "art or artifact records" (`art` is *artículo*).
