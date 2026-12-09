# utility-knowledge-layer

![Intelligence layer overview](docs/img/intelligence-layer-overview.png)

## Statewide policy questions

![Statewide policy questions](docs/img/statewide-policy-questions.png)

Illustrative sandbox concept.

A shared vocabulary and a read-only intelligence layer for water and wastewater utilities. The systems you already run stay in charge. This project gives them a common language and a way to ask a question that crosses them.

A maintenance system, a historian, a laboratory, a finance system, and a map or permitting export do not have to be replaced, and they do not have to share one vendor's database. Each keeps its own identifiers. A data steward accepts or rejects proposed links. People and agents then ask questions and get answers that cite the source rows.

This is not the UK Parliament utility ontology, and it is not a customer-billing model. It is a small water and wastewater vocabulary plus the workflow that maps existing exports onto it.

Version 0.1 is meant to be cloned and run. The demo is offline. It does not call a model, and it does not need an API key.

## Why

Utilities already have systems of record. The missing piece is usually not another database. It is a vocabulary that lets a question survive contact with five different names for one pump, two spellings of one vendor, and a sample point whose code does not match its name.

Discovery proposes that vocabulary and those links, with a score and the evidence. A person accepts or rejects. Nothing is merged into the canonical ontology by the machine.

## What you get

- An OWL/Turtle ontology: Facility, Asset, Location, WorkOrder, Sample, Measurement, Permit, Limit, Vendor, Account, CostEvent, Document, Person, Role, and SourceRecord, plus a candidate-match pattern that is not `owl:sameAs`.
- SHACL shapes for canonical ids, source-record provenance (system, local id, pull time, content hash), work-order status, and match confidence.
- One fictional utility, Brindleglass, with five exports that disagree on purpose.
- A deterministic discovery pipeline, and an optional model step that stays off unless you set a flag and an environment variable.
- A steward CLI: accept or reject one proposal at a time. Accepting writes a crosswalk. It does not edit the ontology.
- A read-only question layer on Oxigraph (RDFLib if Oxigraph is not installed), as a CLI and as an MCP server with no write tools.

## Architecture

```mermaid
flowchart LR
  subgraph systems [Systems of record stay authoritative]
    CMMS[Maintenance]
    SCADA[Historian]
    LIMS[Laboratory]
    FIN[Finance]
    GIS[Maps and permits]
  end
  systems --> exports[CSV and JSON exports]
  exports --> discover[Vocabulary discovery]
  discover --> proposals[Proposals with evidence]
  proposals --> steward[Human steward]
  steward -->|accept| crosswalks[Crosswalks and canonical ids]
  steward -->|reject| proposals
  ontology[OWL ontology and SHACL] --> graph[Read-only graph]
  crosswalks --> graph
  exports --> graph
  graph --> ask[CLI and MCP]
  ask --> cited[Answers with source citations]
```

More detail is in [docs/architecture.md](docs/architecture.md).

## Quickstart

Python 3.11 or 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
make demo
```

`make demo` installs the package and runs the Brindleglass walkthrough, then the committed California profile. `make test` installs and runs pytest. The demo does not use the network except for that install.

A ten-minute tour is [docs/quickstart.md](docs/quickstart.md).

The California sample is committed at `data/ca-open-data/` and is a first-class jurisdiction profile ([jurisdictions/us-ca/](jurisdictions/us-ca/README.md)). It came from data.ca.gov (CKAN) and EPA ECHO. Those datasets carry their publishers' terms. The CKAN license field on the permits dataset was blank at the source. A larger slice is still `python -m utility_knowledge_layer fetch-ca`, which is not part of the tests.

You should see three things:

1. Discovery proposes links across the fictional exports: the same pump under three ids, duplicate vendor spellings, a status vocabulary, and gaps such as a work order that points at an asset that is not in the export.
2. A scripted steward accepts the unambiguous proposals and rejects one: the historian tag for high-service header pressure, which is not pump 1 or pump 2. Gaps stay open. The ontology files are unchanged.
3. Five questions come back with source citations (system, local id, file, pull time, hash). A request to update a work order and delete a row is refused, including by the MCP server.

The scripted steward is for this demo. Do not point it at a real extract. Review proposals one at a time. See [docs/governance.md](docs/governance.md).

## Try one command after the demo

```bash
python -m utility_knowledge_layer ask \
  --data data/brindleglass \
  --crosswalk-dir build/demo/crosswalks \
  --proposals build/demo/proposals.yaml \
  --question tags_for_pump_2
```

Published questions: `open_work`, `chlorine_permit`, `vendor_spend`, `tags_for_pump_2`, `blower_provenance`.

A SPARQL `SELECT` is allowed. `INSERT`, `DELETE`, and the usual update words are refused.

To review a single proposal yourself:

```bash
python -m utility_knowledge_layer review list --proposals build/demo/proposals.yaml
python -m utility_knowledge_layer review reject \
  --id prop-REPLACE \
  --by utility-steward \
  --at 2026-12-01T06:00:00Z \
  --reason "These are different assets." \
  --proposals build/demo/proposals.yaml
```

## Repository layout

```text
ontology/                 OWL vocabulary, modules, SHACL, alignments
data/brindleglass/        fictional exports and a manifest
data/ca-open-data/        committed California profile (eSMR, permits, ECHO)
data/hearthfen/           second fictional utility (drinking water, stormwater, recycled)
jurisdictions/us-ca/      first-class California profile notes
src/utility_knowledge_layer/     discovery, steward, graph, questions, MCP
crosswalks/               empty on purpose; accept writes crosswalks here or under build/
docs/                     quickstart, governance, standards, w3id packet
tests/                    ontology, SHACL, discovery, questions, write refusal
```

| Path | Role |
| --- | --- |
| [ontology/utility-core.ttl](ontology/utility-core.ttl) | Classes and the candidate-match pattern |
| [ontology/shapes/utility-shapes.ttl](ontology/shapes/utility-shapes.ttl) | SHACL |
| [docs/discovery-method.md](docs/discovery-method.md) | Scores, thresholds, what the demo accepts |
| [docs/canonical-id-registry.md](docs/canonical-id-registry.md) | `urn:uo:{utility}:{class}:{slug}` |
| [docs/governance.md](docs/governance.md) | Human decisions and the steward workflow |
| [docs/security.md](docs/security.md) | Read-only, no credentials, local first |
| [docs/adapting.md](docs/adapting.md) | Using your own exports |
| [docs/standards-alignment.md](docs/standards-alignment.md) | ISA-95, ISA-5.1, WaterML, PROV-O, QUDT, schema.org |
| [docs/dependencies.md](docs/dependencies.md) | Packages and licenses |
| [docs/contributing.md](docs/contributing.md) | How to contribute |
| [docs/roadmap.md](docs/roadmap.md) | What 0.1 is not yet |
| [docs/synthetic-data.md](docs/synthetic-data.md) | How the Brindleglass exports were written |
| [docs/quickstart.md](docs/quickstart.md) | Start in 10 minutes |
| [CHANGELOG.md](CHANGELOG.md) | 0.2.0 notes |
| [VERSIONING.md](VERSIONING.md) | IRI, versionIRI, tag after merge |
| [docs/standards-mapping.md](docs/standards-mapping.md) | Informative mappings, not endorsements |
| [docs/w3id-registration/README.md](docs/w3id-registration/README.md) | Redirect packet; not submitted |
| [jurisdictions/us-ca/README.md](jurisdictions/us-ca/README.md) | California profile |
| [data/hearthfen/README.md](data/hearthfen/README.md) | Fictional drinking-water, stormwater, and recycled sample |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute |
| [GOVERNANCE.md](GOVERNANCE.md) | Steward model |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Expected behavior |
| [docs/ca-open-data.md](docs/ca-open-data.md) | Public California extract, licenses, what is synthetic |
| [docs/build-a-sample-from-a-permit.md](docs/build-a-sample-from-a-permit.md) | Fill a train JSON and generate a synthetic register |
| [docs/open-questions.md](docs/open-questions.md) | Name is decided; other choices are still open |

## Licenses

Code is [Apache-2.0](LICENSE). The ontology and the docs are [CC BY 4.0](LICENSE-DOCS). LICENSE NOTICE: those choices are placeholders pending counsel review. See [NOTICE](NOTICE) and [docs/open-questions.md](docs/open-questions.md).

Dependencies are permissive licenses only. pySHACL pulls in owlrl, which is under the W3C Software and Document License, not a copyleft license. The full list is [docs/dependencies.md](docs/dependencies.md).

The namespace `https://w3id.org/utility-knowledge-layer/` is unchanged in 0.2.0. It is not registered yet. A redirect is prepared in [docs/w3id-registration/](docs/w3id-registration/README.md) and has not been submitted. Versioning is [VERSIONING.md](VERSIONING.md). The `v0.2.0` tag waits until this line of work is merged.

The California sample is committed and is part of the tests and the demo. It was retrieved from data.ca.gov (CKAN) and EPA ECHO. Those datasets carry their publishers' terms. The permits dataset had a blank license field at the source. Notes are in [docs/ca-open-data.md](docs/ca-open-data.md). Those notes are not legal advice. `fetch-ca` remains available for a larger live slice and is not part of the tests.

## Contributing

[docs/contributing.md](docs/contributing.md). Short version: no real utility data, no copyleft dependencies, no silent edits to the ontology from a proposal, and `pytest` plus `make demo` should pass.

## Roadmap

[docs/roadmap.md](docs/roadmap.md). The next useful steps are a permanent namespace, a wider but still small asset list, and a review of the class list with people who steward utility data. The demo policy stays a demonstration.
