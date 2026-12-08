# Crosswalks

This directory is intentionally empty of decisions.

A crosswalk is a steward's accepted mapping from a system of record to a canonical identifier. Discovery writes proposals. `review accept` writes files here (or, in the demo, under `build/demo/crosswalks/`).

Those files are not the ontology. Rejecting a proposal does not delete a source row, and accepting one does not edit `ontology/`.

A utility that adopts this repo should keep one directory per utility: one YAML file per system, plus `registry.yaml` (identifiers and accepted relationships) and `vocabulary.yaml` (accepted class, field, and value maps). See `docs/canonical-id-registry.md` and `docs/governance.md`.
