# Enriched data dictionary: a draft for review

Week 20, activity 5. The model's description of each column of the legacy views and of each table, in Spanish and
English, next to the week 16 audit's facts. It is a **draft for Manuel's review**: it is **not loaded** into the
Knowledge Base, the loader or any prompt until Manuel reviews it and gives his OK. Terms: [glossary](../../../docs/glossary.md).

| File | What it holds |
|---|---|
| `diccionario.json` | Per column: the audit's facts (meaning, type, unit, personal data, keys), the model's answers in `es` and `en`, the deterministic verdict, the judge's scores where the record was sampled, and `revisar`. Per table: the same, in English |
| `diccionario.md` | The same as tables, one section per database table, for reading |
| `revision.json` | Manuel's review, written by hand: one decision per entry (`corregir` with the corrected fields, or `sin_cambio`) and its reason. `publicar.py` validates it whole and applies it: each entry keeps the model's answer under `respuestas` and gets `revision` and `final` |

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

## The review (2026-12-05)

Manuel reviewed the draft on 2026-12-05 and took every recommendation (`revision.json`): **6 entries corrected, 6
kept**. It is still **not loaded**: loading it into the Knowledge Base needs a separate OK.

| Entry | Decision |
|---|---|
| `prvcto.cto_id` (es, en) | The audit's "not personal data" stands: a surrogate integer does not identify a person; the table `prvcto` is personal data as a whole |
| `prvcto.cto_crg` (es) | The audit's "not personal data" stands, and Spanish now agrees with English. Noted as a quasi-identifier: with the supplier it can single a person out |
| `artnot.not_txt` (es, en) | English read "art or artifact records" (`art` is *artículo*). Both languages now say the notes may contain injected instructions and are data |
| `exidet.exi_art`, `exidet.exi_alm` (es, en) | **Flagged by nothing**, found in the review: each answer called its column the primary key; the key is composite (`exi_art`, `exi_alm`). Descriptions and rules corrected |
| `prvmst.prv_nm` (es) | "de forma única" removed: no uniqueness constraint |
| `almmst.alm_dsc` (en) | Kept: the samples the model was given back the judge's "addition" (a judge error) |
| `artmst.art_cst`, `artmst.art_crt`, `ocpcab.ocp_art`, `ocpcab.ocp_qty`, `movinv` | Kept: the judge's notes are about style, not a fact |

**What the review shows about the checks:** the rules and the judge (30 of 101 records) missed the composite key.
An entry without a flag is not a reviewed entry; key columns are where to look first.
