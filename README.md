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

`make demo` installs the package and runs the Brindleglass walkthrough. `make test` installs and runs pytest. The demo does not use the network except for that install.

The California sample is not in this repository. Fetch it live from data.ca.gov (CKAN) and EPA ECHO:

```bash
python -m utility_knowledge_layer fetch-ca --facilities PLACE_ID:NPDES
```

Those datasets carry their publishers' terms. The command writes under `data/ca-open-data/`, which is gitignored, and it is not part of the tests.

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
ontology/                 OWL vocabulary, SHACL shapes, alignment notes
data/brindleglass/        fictional exports and a manifest
src/utility_knowledge_layer/     discovery, steward, graph, questions, MCP
crosswalks/               empty on purpose; accept writes crosswalks here or under build/
proposals/                notes on the proposals file; demo output is gitignored
docs/                     governance, security, registry, standards, adapting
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
| [docs/ca-open-data.md](docs/ca-open-data.md) | Public California extract, licenses, what is synthetic |
| [docs/build-a-sample-from-a-permit.md](docs/build-a-sample-from-a-permit.md) | Fill a train JSON and generate a synthetic register |
| [docs/open-questions.md](docs/open-questions.md) | Name is decided; other choices are still open |

## Licenses

Code is [Apache-2.0](LICENSE). The ontology and the docs are [CC BY 4.0](LICENSE-DOCS). Both are placeholders the maintainer will confirm. See [NOTICE](NOTICE) and [docs/open-questions.md](docs/open-questions.md).

Dependencies are permissive licenses only. pySHACL pulls in owlrl, which is under the W3C Software and Document License, not a copyleft license. The full list is [docs/dependencies.md](docs/dependencies.md).

The namespace `https://w3id.org/utility-knowledge-layer/` is provisional and is not registered yet.

The California sample is fetched live from data.ca.gov (CKAN) and EPA ECHO. It is not committed. `python -m utility_knowledge_layer fetch-ca` needs a local mapping file or explicit facility ids and is not part of the tests. Those datasets carry their publishers' terms. Notes on the blank license fields for the permits dataset and for ECHO are in [docs/ca-open-data.md](docs/ca-open-data.md). Those notes are not legal advice.

## Contributing

[docs/contributing.md](docs/contributing.md). Short version: no real utility data, no copyleft dependencies, no silent edits to the ontology from a proposal, and `pytest` plus `make demo` should pass.

## Roadmap

[docs/roadmap.md](docs/roadmap.md). The next useful steps are a permanent namespace, a wider but still small asset list, and a review of the class list with people who steward utility data. The demo policy stays a demonstration.
