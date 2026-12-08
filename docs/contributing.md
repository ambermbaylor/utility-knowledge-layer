# Contributing

## Ground rules

- Code is Apache-2.0. Ontology files and docs are CC BY-4.0. Those are the maintainer's placeholders until confirmed. See `docs/open-questions.md`.
- Do not commit data from a real utility, a real agency's records, a vendor product dump, or a named person.
- Do not add a copyleft dependency. `docs/dependencies.md` lists what is already used.
- Do not copy text from ISA-95, ISA-5.1, or schema.org definitions into the ontology.
- A change to a class or a shape needs a test. A change to discovery needs a synthetic row that shows the new behavior and a row that must not match.

## Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m utility_knowledge_layer demo
```

`make test` and `make demo` do the install and the run. The demo must stay offline: it refuses to require an API key.

## Ontology changes

Edit `ontology/utility-core.ttl`, add or adjust a shape, and say in `docs/standards-alignment.md` if an external standard is involved. Discovery must still leave the ontology digest unchanged. That is tested.

## Proposals are not pull requests against the ontology

If you want a new shared term, open an issue that describes the operational need and the systems that would map to it. Landing it in `utility-core.ttl` is a reviewed vocabulary change, not the accept button in the steward CLI.
