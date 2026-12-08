# Decisions for the maintainer

## Decided

1. The project name is `utility-knowledge-layer`. That name is decided. The earlier working name `water-utility-ontology` is retired. The shorter name `utility-ontology` stays set aside because other projects already use "utility ontology" for unrelated scopes, including a UK Parliament vocabulary and a Trias mobility vocabulary.

2. The Turtle and SPARQL prefix stays `uo:`. Canonical record ids stay `urn:uo:{utility}:{class}:{slug}`. Those strings are separate from the vocabulary IRI.

## Still open

These should be settled before a public release. The demo does not depend on them.

1. Confirm Apache-2.0 for code and CC BY-4.0 for the ontology and docs. Both are placeholders.
2. The vocabulary IRI `https://w3id.org/utility-knowledge-layer/` follows the project name. It is provisional and not registered. Register it, or replace it, before treating the IRIs as permanent.
3. Should accepted crosswalks ever be published as linked data, or do they stay private operational files?
4. Who is allowed to turn on the optional model step, and which exports may leave the building to do it?
5. Is the first class list enough, or does customer billing belong in the next round? The sample does not include it.
6. Person records: the sample uses roles and no names. What has to be true before a utility exports a person identifier?
7. What review, outside this repository's tests, has to happen before a term moves from a crosswalk proposal into `utility-core.ttl`?
8. Before any public release, counsel should look at the blank CKAN license on the permits-and-orders dataset and at the ECHO pages, which did not state an explicit license in the notes for this sample. The eSMR extract was labeled public domain. This is a flag, not legal advice. See `docs/ca-open-data.md`.
9. Plant names in the California sample are now pseudonyms (Plant A/B/C). Design flows, dates, and results were left in place, so a determined reader can re-identify them from the public tables. Is that residual risk acceptable before a public release?
10. One real agency's plants stay out of the default sample. The name is only in the private map. Is that still the rule if the repository is later shared with that agency?
11. The committed ECHO chart is calendar 2024. The outfall renames (`001` with `EFFA` / `EFF1`) show up in the 2024–2025 feature index, and Plant A has a reported ECHO gap after August 2024. A missing month must not be read as a zero. Is a later committed chart worth adding?
