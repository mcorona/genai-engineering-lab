# Domain 1: principles and concepts of AI and its management

> **Not legal advice, and not a certification.** This guide rests on the topics of the clauses, because the standard was not bought. It is in our own words, and it has
> no text from ISO, from PECB's course or from its exam. **(to confirm)** marks what rests only on a search extract or on general knowledge.

## What the exam asks

- **17 of the 80 questions, 21.25% of the exam** ([the exam page](../results/exam_and_sources.md)). Only domains 3 and 4 have more.
- **8 competencies.** The [map](../results/exam_map.md) shows two full gaps here, ISO and the history of AI. Both need reading and not work.
- **How to study it:** learn the differences between similar ideas. Most of this domain is about telling two things apart.

## The competencies

### 1.1 What ISO is and what it does

ISO is an international organization that publishes standards. Its members are the national standards bodies, one for each country. A company cannot be a member (to confirm).

- **Who writes a standard:** committees of experts sent by the national members. They look for consensus, and the members vote on the drafts (to confirm).
- **Who wrote this one:** ISO and IEC together, in the joint committee JTC 1, subcommittee SC 42, which works on AI. That is why its name starts with "ISO/IEC".
- **What ISO does not do:** it does not audit and it does not issue certificates. A certificate comes from a certification body, which an accreditation body checks.
- **What a standard is not:** it is not a law. It becomes a duty when a law, a contract or the organization itself says so.

**How to decide:** ask who acts. ISO writes, the certification body certifies, and the accreditation body checks it. "Certified by ISO" is always wrong. The lab has no example of this.

### 1.2 ISO/IEC 42001, the other standards and the laws

| Document | What it is for | Requirements or guidance | Link with ISO/IEC 42001 |
|---|---|---|---|
| ISO/IEC 42001:2023 | A management system for AI | Requirements. An organization can be certified | – |
| ISO/IEC 22989:2022 | The concepts and words of AI | Concepts and words | ISO/IEC 42001 takes its words from it |
| ISO/IEC 23894:2023 | Managing the risk of AI, on top of ISO 31000 | Guidance | A method for the risk work of clauses 6.1.2, 6.1.3, 8.2 and 8.3 |
| ISO/IEC 42005:2025 | Assessing the impact of an AI system on people and society | Guidance | A method for clauses 6.1.4 and 8.4 |
| ISO/IEC 42006:2025 | Rules for the bodies that audit and certify these systems | Requirements, for the certification bodies | It says who is fit to certify |
| ISO/IEC 27001:2022 | A management system for information security | Requirements. An organization can be certified | The same structure. Policies, audits and records can be shared |
| ISO 9001 | A management system for quality | Requirements. An organization can be certified | The same structure. A new edition came out in September 2026 (to confirm) |

- **EU AI Act:** a law. ISO/IEC 42001 gives no presumption of conformity with it. Only a harmonized standard cited in the Official Journal does. The
  [sources page of week 26](../../semana-26/results/sources.md) has the detail.
- **NIST AI RMF:** a voluntary framework from the United States, with four functions: Govern, Map, Measure and Manage ([week 25](../../semana-25/results/nist.md)).

**How to decide:** look for the verb. If the question is about a **word**, think of 22989. If it is about **risk**, 23894. If it is about **harm to people**, 42005. If it is
about **what the organization must do**, 42001.

### 1.3 The history of AI in its main steps

| When | Step | Why it matters |
|---|---|---|
| 1950 | Alan Turing publishes "Computing Machinery and Intelligence" | It asks whether a machine can think, and how to test it |
| 1955 and 1956 | A proposal dated August 31, 1955 uses the name "artificial intelligence". The workshop takes place at Dartmouth in 1956 | The usual birth date of the field |
| 1950s to 1970s | The first programs: the Logic Theorist, a program that learns to play checkers (1959), the perceptron (1957) | Two roads from the start: rules written by people, and learning from data |
| 1970s and 1980s (to confirm the years) | Expert systems: the knowledge of a specialist, written as rules | They worked in a narrow area, and were costly to keep up to date |
| Mid-1980s | An "AI winter": interest and money fall. Many authors also count an earlier one in the 1970s (to confirm) | Promises larger than results |
| 1990s | A return, with methods that learn from data | Data starts to weigh more than rules |
| 2012 | A deep neural network clearly beats earlier methods at classifying images | The start of the wide use of deep learning |
| 2016 | AlphaGo's win at the game of Go is reported | Deep networks together with learning by reward |
| 2017 | The paper on the transformer | The design behind today's language models |
| End of 2022 | ChatGPT opens to the public (to confirm the day) | Generative AI reaches everybody |

**How to remember it:** rules, winter, data, deep networks, generative models. **In the lab:** [week 1](../../semana-01/README.md) goes from a table of pairs to a transformer.

### 1.4 The main concepts of AI

These are plain explanations. The exam uses the words of ISO/IEC 22989, which was not read here. Read its definitions before the exam.

| Concept | In plain words | In the lab |
|---|---|---|
| AI system | A system built by people that takes inputs and produces answers, forecasts, content or decisions toward a goal | LegacyBridge: a model, tools, a database and rules |
| Model | The part that learned a pattern. It is only one part of the system | Claude Haiku 4.5, inside LegacyBridge |
| Training and inference | Adjusting the model with data, and then using it to get an output | [Week 1](../../semana-01/README.md) trains a small one. [Week 4](../../semana-04/README.md) measures speed and cost in use |
| Training, validation and test data | To learn, to adjust, and to judge at the end with data that the model never saw | Week 1 reports the error on training and validation data |
| Token | A piece of text that a language model reads or writes | [Week 2](../../semana-02/README.md): the same text took 36% more tokens in Spanish than in English |
| Bias | A systematic difference in how the system treats people, groups or cases | The paired test of the [model card](../../semana-26/results/model_card.md) |
| Life cycle | From the idea to the retirement of the system | The controls of group A.6 |

**The roles around a system:** somebody provides it, somebody builds it, somebody uses it, others supply data or parts, and others are affected by it. One organization can
have several roles at once. Clause 4.1 asks the organization to know its role toward each AI system.

### 1.5 Machine learning, deep learning and neural networks

Think of boxes, one inside the other: **AI** holds **machine learning**, and machine learning holds **deep learning**. Deep learning uses **neural networks** with many layers.

- **Systems that do not learn:** rules written by people, such as an expert system. They can be AI and not machine learning.
- **Neural network:** a model made of layers of simple units with weights. With few layers it is a neural network, but it is not "deep".
- **Generative AI:** models that produce new content. Today most of them are deep networks.

| Way | What it learns from | Typical use | Sign in the question |
|---|---|---|---|
| With labels (supervised) | Examples with the right answer | Classify an email, forecast a price | "Past cases with their known result" |
| Without labels (unsupervised) | Examples with no answer | Group customers, find odd cases | "Nobody knows the groups beforehand" |
| With its own labels (self-supervised) | Text or images where it hides a part and predicts it | Language models | "It predicts the next word" |
| By reward (reinforcement) | Its own attempts, with a reward or a penalty | Games, robots | "It tries, and gets a score" |

**How to decide:** ask what the data has. An answer for each case: supervised. No answer: unsupervised. No fixed data, but an environment that gives points: reinforcement.

### 1.6 What makes an AI system different

| Feature | What it means | What it brings to the management |
|---|---|---|
| It infers | It works out the output from data, and nobody wrote every rule | Testing a few cases is not enough |
| Autonomy | It can act with little or no human help, to a degree | Decide where a person must approve |
| Learning or adapting | Some systems change after they are in use. Not all do | Watch it, and assess it again after a change |
| Variable output | The same question can get different answers | Measure several times, and give a range |
| Lack of transparency | It is hard to say why it gave that output | Explain its limits, and keep records |
| Dependence on data | It repeats the errors and the bias of its data | Controls on the quality and the origin of the data |

**In the lab:** in [week 2](../../semana-02/README.md), the variation between answers went from 0.050 at temperature 0 to 0.707 at temperature 1.0. The
[model card](../../semana-26/results/model_card.md) lists known errors. LegacyBridge does not learn from use, so "AI always learns in use" is false.

**Types of AI by capability.** Look at the breadth, and not at how impressive a system is:

- **Narrow AI** does particular tasks. The systems in use today, language models included, are usually placed here, although some authors disagree (to confirm).
- **General AI** would do any intellectual task that a person can do. It is a goal, not a product. **Superintelligence** would be above people in everything (to confirm).

### 1.7 The four levels of risk of the EU AI Act, as amended

| Level | What it means | Examples | When (state on 2027-01-01) |
|---|---|---|---|
| Unacceptable | Forbidden (Article 5) | Social scoring, harmful manipulation, emotions at work or school with narrow exceptions | In force since 2 February 2025. Two more, on sexual material, since 2 December 2026 |
| High | Allowed, with strict duties | Annex III uses, such as hiring and credit scoring. AI in the products of Annex I | Annex III: 2 December 2027. Annex I: 2 August 2028. Both scheduled |
| Transparency, also called "limited" | Say that it is AI, or mark the content (Article 50) | Chatbots, deep fakes | In force since 2 August 2026 |
| Minimal or none | No new duties from its level | Spam filters, video games | – |

- **AI literacy (Article 4)** applies to providers and deployers at any level, since 2 February 2025. The amendment softened its text.
- **General-purpose models** have their own rules, apart from the four levels.
- **The dates changed.** Older material gives August 2026 for the high-risk rules. [Week 25's page](../../semana-25/results/eu_ai_act.md) has the amended ones.

**How to decide, in this order:** is it forbidden? Is it in Annex I or Annex III? Does it talk to people or make content? If none, it is minimal. A system can have two sets of
duties at once: a chatbot that selects job applicants is high-risk and also owes the notice.

**In the lab:** [LegacyBridge](../../semana-25/results/legacybridge_classification.md) is not high-risk as it is used today. If a client used it to evaluate employees, it would be.
**The use decides, not the technology.**

### 1.8 How the parts of an AI system act on each other

An AI system is a chain: data, model, instructions, tools, interface and people. A change in one part moves the result of the whole.

- **Look for the part that causes the error.** A wrong answer can come from the data, the search, the model or the person who asked.
- **A better part does not always give a better system.** In [week 20](../../semana-20/resultados/ruteo.md), a router over three models passed 16 of 20 tasks for
  more money. One model alone passed 17, so the router was rejected.
- **Controls are parts too.** The [architecture of week 19](../../semana-19/resultados/arquitectura.md) puts a person between the proposal of a purchase order and its writing.

**How to decide:** when a question changes one part, ask which tests have to be repeated. The safe answer tests the whole system again, and not only the part.

## Easy to confuse

| This | And this | The difference |
|---|---|---|
| Certification | Accreditation | The first is for the organization. The second is for the body that certifies it |
| AI model | AI system | The system holds the model, and also data, tools, interface and people |
| Autonomy | Adapting | Acting without help, and changing after it is in use |
| A level of the EU AI Act | A risk rating of ISO/IEC 42001 | The law sets the first by the use. The organization sets the second with its own method |
| Provider | Deployer | Offers the system under its name, and uses it under its authority |

## Sources

Read on 2027-01-01. ISO's own site (iso.org) refused automated reading, and nobody got around it.

| Source | What it supports | How it was read |
|---|---|---|
| IEC store: [42001](https://webstore.iec.ch/en/publication/90574), [22989](https://webstore.iec.ch/en/publication/77839), [23894](https://webstore.iec.ch/en/publication/82914), [42005](https://webstore.iec.ch/en/publication/107659), [42006](https://webstore.iec.ch/en/publication/108460), [27001](https://webstore.iec.ch/en/publication/79694) | What each standard is for, and its edition | Page read by a tool |
| [IAF, on certificates](https://iaf.nu/en/news/self-certification-is-not-a-real-thing/) | ISO does not certify; certification and accreditation. IAF ended on 1 January 2026, and Global Accreditation Cooperation Incorporated replaced it | Page read by a tool |
| [ANSI, on ISO](https://ansi.org/iso/us-representation-in-iso/introduction) | Members and votes | Search extract (to confirm) |
| [PECB, guide to ISO/IEC 42001](https://pecb.com/en/article/a-comprehensive-guide-to-understanding-the-role-of-iso-iec-42001) | Its links with 22989 and 27001 | Page read by a tool |
| [DNV, on ISO 9001](https://www.dnv.us/assurance/Management-Systems/new-iso/transition/iso-9001-revision/) | The edition of 2026 | Search extract (to confirm) |
| [Eurostat, on language models](https://ec.europa.eu/eurostat/documents/3888793/18771440/KS-TC-24-001-EN-N.pdf/fbdbcc5b-7b93-39af-5980-944112feaff6?version=1.0) | ChatGPT at the end of 2022, and language models as narrow AI | Search extract (to confirm) |
| [Stanford AI100, short history](https://ai100.stanford.edu/2016-report/appendix-i-short-history-ai) | The history, up to 2016 | Page read by a tool |
| [Stanford HAI, definitions](https://hai.stanford.edu/assets/files/2023-03/AI-Key-Terms-Glossary-Definition.pdf) | Ways of learning, deep learning, narrow and general AI | Read in full |
| [Deep network for images, 2012](https://papers.nips.cc/paper_files/paper/2012/hash/c399862d3b9d6b76c8436e924a68c45b-Abstract.html) and [the transformer, 2017](https://arxiv.org/abs/1706.03762) | The two papers of the history | Summary page read by a tool |
| [European Commission, AI Act](https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai) | The four levels, with examples | Page read by a tool |
| [Week 25, EU AI Act](../../semana-25/results/eu_ai_act.md) | Every date and article of 1.7 | In this repository, from the official texts |
