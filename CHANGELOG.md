# Changelog

## 0.2.0

Unreleased until the maintainer merges the 0.2 pull request and tags `v0.2.0`. Do not tag before merge.

- Vocabulary IRI unchanged: `https://w3id.org/utility-knowledge-layer/`. Added `owl:versionIRI` for 0.2.0 and a w3id redirect packet that has not been submitted.
- Asset subclasses for pipes, mains, valves, hydrants, manholes, pumps, meters, network segments, and nodes, plus connectivity properties.
- Optional modules for drinking water, stormwater, and recycled water, with SHACL and the fictional Hearthfen sample.
- Conservative alignments to SOSA/SSN, QUDT unit IRIs, PROV-O, and DCAT. No `owl:equivalentClass`.
- Sensor and observation terms, with `examples/sensor-observation.ttl`.
- California stays a first-class profile under `jurisdictions/us-ca/` and `data/ca-open-data/`. Core class comments no longer cite ECHO or eSMR. Matcher abbreviations load from a config file.
- Scale generator for 50,000 fictional pipe segments.
- Governance files, issue and pull request templates, and a license notice that the license choices are placeholders pending counsel review.

## 0.1.0

Initial public tree: core vocabulary, Brindleglass demo, steward workflow, and the California extract.
