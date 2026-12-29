# A blank impact assessment, for your own AI system

> Spanish names of files are explained in the [glossary](../../docs/glossary.md).

One system at a time. It follows the clauses of ISO/IEC 42005 by topic, and it is the form that [LegacyBridge](../results/impact_assessment.md) used.

> **Not legal advice, and not a certification.** The result is for review by your counsel. A finished form does not mean that a system is safe, or that it
> meets a law or a standard.

> **Work in a private copy of the repository.** This one is public, and so is any fork of it. Make a new private repository and push a clone to it. A finished assessment
> tells the weak points of a system, and it may name people.

## What is here

| File | What it is |
|---|---|
| [blank.json](blank.json) | The empty form. The check refuses it until it is filled |
| [page.md](page.md) | The empty page where the result is written |
| [example.json](example.json), [example.md](example.md) and [example_evidence.md](example_evidence.md) | The form filled for an invented shop, its page and its evidence |

## How to use it

1. **Get the people together.** Whoever owns the system, whoever built it, and somebody who speaks for the people affected. The builder should not do it
   alone.
2. **Copy the form and the page,** from the root of your private copy. Commit the evidence there too, in files with no spaces in their names:

   ```bash
   uv sync --only-group semana25
   mkdir -p clients/yours
   cp semana-26/template/blank.json clients/yours/assessment.json
   cp semana-26/template/page.md clients/yours/assessment.md
   ```

3. **Fill `assessment.json`** in the order of the tables below. Repeat a block to add another group, benefit, harm or claim. It needs at least three harms,
   one per source.
4. **Write what you do not know.** `{"missing": "What nobody knows yet."}` in place of a whole claim is a good answer. A harm whose likelihood nobody knows is medium, not
   low.
5. **Check it and write the page,** `clients/yours/assessment.md`:

   ```bash
   uv run --no-sync python semana-26/toolkit/check_assessment.py --file clients/yours/assessment.json
   uv run --no-sync python semana-26/toolkit/build_assessment.py --file clients/yours/assessment.json --write
   ```

6. **Decide.** The decision is a proposal until somebody with the authority to stop the system signs it.
7. **Repeat it** after a change of model, data, tools or use, after a serious incident, and once a year.

`uv sync --only-group` replaces the packages of the active environment ([how to keep it](../README.md#run-it)). The check finds a field left empty, a claim with no
file, a group with no benefit and no harm, and a harm that would stay high and that the decision does not name. **It cannot tell whether what you wrote is true.**

When it refuses something:

| Message | What to do |
|---|---|
| `is not valid under any of the given schemas` | That claim or benefit has no file, or mixes the two shapes. Write `says` with at least one file in `evidence`, or only `missing` |
| `a character outside plain English` | Often a curly quote or a long dash that a word processor put there. Type it again by hand |
| `JSONDecodeError` | A comma or a quote is missing or left over. The message gives the line |

## The fields

The texts accept plain English characters only: no accents, links or markup, which includes asterisks, underscores and number signs. The entries of `register` are in
[eu.json](../../semana-25/register/eu.json), [nist.json](../../semana-25/register/nist.json) and [us.json](../../semana-25/register/us.json).

The level of each harm is not a field. It comes from its likelihood and its impact:

| Likelihood, then impact | Low | Medium | High |
|---|---|---|---|
| **High** | medium | high | high |
| **Medium** | low | medium | high |
| **Low** | low | low | medium |

<!-- register:start -->

### The file

| Field | What to write | What it accepts |
|---|---|---|
| `name` | The name of the system, as its users know it. | Letters, digits, spaces and hyphens, up to 60 |
| `assessed_on` | The day of this assessment. A new one has a new date. | A date, YYYY-MM-DD |
| `description` | What the system is, before judging it. | An object with 14 clauses: see below |
| `parties` | Everybody that the system can help or harm, also those who never use it. | A list: see below |
| `benefits` | What each group gains. It can be empty. | A list: see below |
| `harms` | What could go wrong for each group: at least one harm from the intended use, one from a failure and one from misuse. | A list: see below |
| `decision` | Whether to go ahead. It is a proposal until a person signs it. | An object: see below |

### `description`: one list of claims per clause of ISO/IEC 42005

| Clause | What to write |
|---|---|
| `6.2` | Its scope. Which version, which places and which uses are assessed, and what is left out. |
| `6.3.1` | What the system is. In two sentences that a new employee would understand, what it takes in and what it gives back. |
| `6.3.2` | What the system can do. Each thing that it can do by itself, and whether it learns from use. |
| `6.3.3` | What the system is for. The problem that it solves, and for whom. |
| `6.3.4` | Uses that are intended. Who uses it, for which tasks, and who approves what it proposes. |
| `6.3.5` | Uses that are not intended. The uses that somebody could try and that you do not accept, above all decisions about people. |
| `6.4.2` | The data. The data that it reads and the data that it keeps, for how long, and whether it can name a person. |
| `6.4.3` | The quality of the data. The errors that the data is known to have, and who checked it. |
| `6.5.2` | The algorithms in use. The steps that turn a request into an answer, and which ones are fixed rules. |
| `6.5.3` | How the algorithms were developed. How that method was chosen and tested. |
| `6.5.4` | The models in use. Each model, its maker and its version. |
| `6.5.5` | How the models were developed. Who trained each model, and what you know about how. |
| `6.6.1` | Places and languages. The countries and the languages where it works, and where the data is processed. |
| `6.6.2` | How complex the environment is, and its limits. Who can sign in, how many people use it at the same time, and what it depends on. |

### Each claim of `description`

| Field | What to write | What it accepts |
|---|---|---|
| `says` | One fact, in one or two sentences. | Text, up to 400 characters |
| `evidence` | The files that show the fact. At least one. | A list of paths from the root of the repository, with no spaces |
| `missing` | Instead of the other two: something that nobody knows yet. It is better than a guess. | Text, up to 400 characters |

### `parties`: each one

| Field | What to write | What it accepts |
|---|---|---|
| `id` | A short name for this group. The benefits and the harms use it. | Lowercase letters, digits and hyphens, up to 40 |
| `who` | The group, in plain words. Never the name of a person. | Text, up to 400 characters |
| `relation` | direct: the system affects them (6.7.2). other: they have a stake in it (6.7.3). | direct, other |

### `benefits`: each one

| Field | What to write | What it accepts |
|---|---|---|
| `party` | The group, by the id of the list of parties. | Lowercase letters, digits and hyphens, up to 40 |
| `says` | What they gain, in one sentence. | Text, up to 400 characters |
| `evidence` | The files that show the benefit. If there is none, leave the list empty and write what is missing. | A list of paths from the root of the repository, with no spaces |
| `missing` | What nobody has measured yet. Leave the field out if nothing is missing. | Text, up to 400 characters |

### `harms`: each one

| Field | What to write | What it accepts |
|---|---|---|
| `id` | A short name for this harm. The decision uses it. | Lowercase letters, digits and hyphens, up to 40 |
| `party` | Who suffers it, by the id of the list of parties. | Lowercase letters, digits and hyphens, up to 40 |
| `source` | The system works as designed, it fails, or somebody uses it in another way that could be foreseen. | intended_use, failure, misuse |
| `says` | What happens to them, in one sentence. Not what happens to the company. | Text, up to 400 characters |
| `likelihood` | As it is today. low: several unlikely things must happen. medium: it was seen in a test, it is plausible in normal use, or nobody knows. high: expected in normal use. | low, medium, high |
| `impact` | For the person. low: a nuisance that is easy to correct. medium: a loss of money, work or reputation that can be repaired. high: a loss of job or income, exposed personal data, or something hard to undo. | low, medium, high |
| `why` | The reason for both ratings. A measure counts only if a file shows that it works. | Text, up to 400 characters |
| `evidence` | The files that support the reason. At least one. | A list of paths from the root of the repository, with no spaces |
| `register` | The laws and frameworks that touch this harm, by the id of their entry in week 25's register, for example nist-genai-confabulation. An empty list is fine. | A list of ids, or an empty list |
| `treatment` | What you will do about it. | An object: see below |

### `treatment` of each harm

| Field | What to write | What it accepts |
|---|---|---|
| `option` | reduce: make it less likely or less serious. avoid: do not do what causes it. share: somebody else has to decide or act. accept: leave it as it is, never for a high harm. | reduce, avoid, share, accept |
| `action` | What will be done, so that another person can check it. | Text, up to 400 characters |
| `owner` | Who answers for it: one of the roles of the AI policy. | system owner, privacy lead, operator, builder |
| `when` | The latest moment. Use before purchase orders only if the system proposes them. | before first use, before purchase orders, in use |
| `left` | The rating that would be left once the treatment has evidence. It is a target, not today's rating. To reduce or avoid has to lower one of the two, unless the likelihood is already low. | An object with likelihood and impact, each low, medium or high |

### `decision`

| Field | What to write | What it accepts |
|---|---|---|
| `status` | signed only when a person with the authority to stop the system has read it all. | proposed, signed |
| `says` | Go ahead or not, and under which conditions. | Text, up to 400 characters |
| `accepts` | The harms that would stay high after their treatment. Whoever signs accepts them by name. | A list of ids, or an empty list |
| `signed_by` | Only if it is signed: the person who signs. Keep the signed file in a private place. | A name, up to 80 characters |
| `signed_on` | Only if it is signed: the day of the signature. | A date, YYYY-MM-DD |

<!-- register:end -->
