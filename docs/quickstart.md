# Start in 10 minutes

You do not need to learn OWL to see the idea. A utility already has a maintenance system, a historian, a lab, a finance system, and a map. This project does not replace them. It gives them a shared vocabulary and a way to ask a question that cites the row it came from.

## 1. Run the demo

Python 3.11 or 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
make demo
```

The first half is Brindleglass, a fictional utility. The second half is the committed California profile: public 2024 monitoring for three pseudonymous plants, plus synthetic work orders. No network call and no API key.

## 2. Ask one question

```bash
python -m utility_knowledge_layer ask \
  --data data/brindleglass \
  --crosswalk-dir build/demo/crosswalks \
  --proposals build/demo/proposals.yaml \
  --question tags_for_pump_2
```

## 3. Look at the other samples

- `data/hearthfen/` is a second fictional utility: drinking water, stormwater, recycled water, and a few pipes. `examples/hearthfen.ttl` is the same facts for the shape checker.
- `data/ca-open-data/` is the California profile. Read `jurisdictions/us-ca/README.md` before you copy it.
- `docs/standards-mapping.md` says which external models the terms sit near. Mapping is not an endorsement.

## 4. Bring your own export

Copy `config/matcher-profile.yaml` if your equipment codes differ. Point `UTILITY_KNOWLEDGE_LAYER_MATCHER_PROFILE` at the copy. Do not commit a real utility's rows. See `docs/adapting.md` and `CONTRIBUTING.md`.
