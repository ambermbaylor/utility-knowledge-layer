# Proposals

Discovery writes a proposals file. The demo writes it to `build/demo/proposals.yaml`, which is gitignored, so the sample data stays the input and the decisions stay an output.

Each proposal has an id, a kind, a confidence score, evidence, and a status of `proposed`, `accepted`, or `rejected`. Nothing in that file is copied into `ontology/`.

Review one proposal at a time:

```bash
python -m utility_knowledge_layer review list --proposals build/demo/proposals.yaml
python -m utility_knowledge_layer review accept \
  --id prop-REPLACE --by utility-steward --at 2026-12-01T06:00:00Z \
  --proposals build/demo/proposals.yaml \
  --crosswalk-dir crosswalks/brindleglass
python -m utility_knowledge_layer review reject \
  --id prop-REPLACE --by utility-steward --at 2026-12-01T06:00:00Z \
  --reason "These are different assets." \
  --proposals build/demo/proposals.yaml
```
