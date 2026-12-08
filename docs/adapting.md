# Adapting this to a utility's own systems

The sample is Brindleglass Utility, which is fictional. A real deployment keeps the same split: exports in, proposals, a person, crosswalks, then read-only questions.

## 1. Copy the bundle shape

Create `data/<your-slug>/` with a `manifest.yaml` like `data/brindleglass/manifest.yaml`.

- `utility.slug` is the short token in canonical ids (`urn:uo:{slug}:...`). Use lowercase letters, digits, and hyphens.
- `snapshot_pulled_at` is the time the export was taken, not the time the laptop ran discovery.
- Each system has an id (`cmms`, `scada`, `lims`, `finance`, `gis`, or a new short token) and a list of CSV or JSON files.
- JSON files set `records_path` to the array inside the document.

Do not put real staff names in the sample you share. The ontology has `Person`, and the sample deliberately uses `Role` only. Follow your own privacy review before a person identifier is exported.

## 2. Let discovery propose, then edit the lexicon only where you mean to

Column names are matched with a structural lexicon in `src/utility_knowledge_layer/ingest.py` and `discovery.py`. Abbreviations are in `src/utility_knowledge_layer/matchers.py`. If your export says `eq_id` or `blwr`, add the header or the token and add a test that uses a synthetic row. Do not encode the answer key ("row 4 is pump 2") in the matcher.

Unmapped columns are listed in the proposals file. That list is the backlog of fields you have not given a shared name.

## 3. Review as a steward

Use `review list`, then `review accept` or `review reject` for each proposal you are willing to defend. Record a role or an account in `--by`, not a password.

Keep crosswalks in `crosswalks/<slug>/`, separate from `ontology/`. If a proposal is wrong, reject it. If two accepted clusters should become one, accepting the bridge keeps the older canonical id and marks the other `superseded_by`.

## 4. Ask questions, then add questions

`python -m utility_knowledge_layer ask` answers the five published questions and a read-only SPARQL `SELECT`. A new question belongs in `src/utility_knowledge_layer/questions.py` with a test on synthetic data and citations on every row. Do not add a write command.

## 5. Change the ontology only on purpose

New classes and properties are edits to `ontology/utility-core.ttl`, a SHACL shape when a canonical individual should be validated, and a note in `docs/standards-alignment.md` if you align to an external standard. Do not copy a copyrighted standard into the file. Do not import an ontology whose license you have not checked. schema.org in particular is CC BY-SA; this repo names it and does not copy its definitions.

## The California bundle is a worked example of a public monitoring extract plus a permit-shaped synthetic register. See `docs/ca-open-data.md` and `docs/build-a-sample-from-a-permit.md`.

6. Keep the next pull boring

Schedule a read-only export from each system. Run discovery. Review what is new or what changed hash. The systems of record remain the place where facts are corrected.
