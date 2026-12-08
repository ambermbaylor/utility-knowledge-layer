# Synthetic CMMS generator

`generate_cmms.py` is the seeded standard-library generator for a treatment-train JSON. `train_template.json` is the empty shape.

```bash
python tools/ca_open_data/generate_cmms.py --train path/to/your-train.json --seed 20261205 --out build/synthetic
```

Same seed, same train, same bytes. Everything it writes is synthetic. The demo calls it through `utility_knowledge_layer.ca_sample` and does not commit the output.

How to fill a train from a permit you hold: `docs/build-a-sample-from-a-permit.md`.
