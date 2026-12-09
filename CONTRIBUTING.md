# Contributing

LICENSE NOTICE: Apache-2.0 for code and CC BY 4.0 for the ontology and the docs are placeholders pending counsel review. Do not treat them as a final legal position.

## Ground rules

- Do not commit data from a real utility, a real permit number, a named person, or a secret.
- The California profile in `data/ca-open-data/` is the one public extract this repository carries. Do not add another jurisdiction's raw register unless it has been through the same review. A new state starts as `jurisdictions/us-xx/` plus a fully synthetic sample.
- Do not add a copyleft dependency.
- Do not copy text from ISO, ISA-95, Esri, DEXPI, Brick, IFC, or schema.org into the ontology.
- A new class needs a shape and a test. Discovery changes need a synthetic row that should match and a row that must not.
- Equipment abbreviations belong in a matcher profile (`config/matcher-profile.yaml`), not in new hard-coded plant codes.
- Do not submit `docs/w3id-registration/` to w3id.org from a pull request here. Do not tag `v0.2.0` before merge. See `VERSIONING.md`.

## Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m pytest -m slow -o addopts=-q
python -m utility_knowledge_layer validate
python -m utility_knowledge_layer demo
```

`pytest` skips the 50,000-segment test. CI runs that test in a second step.

## Ontology changes

Edit the core only when every utility needs the term. Drinking water, stormwater, and recycled water belong in `ontology/modules/`. California wording belongs in `jurisdictions/us-ca/`, not in new core comments.

More detail is in `docs/contributing.md` and `GOVERNANCE.md`.
