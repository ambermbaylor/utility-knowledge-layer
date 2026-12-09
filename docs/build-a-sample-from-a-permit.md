# Build a sample from your own permit

Use this when you want a synthetic maintenance register shaped like a real treatment train, without putting a real work-order history in the repository.

1. Copy `tools/ca_open_data/train_template.json` to a new file. Fill `site`, `order`, `npdes`, the place id, design flow, and `era` years you are willing to treat as assumptions.
2. Add one `units` entry per step on the liquids and solids trains. Set `count` only when the order states it (`count_basis: stated`) or when you are explicit that you assumed it (`assumed`). Put `pdf_page`, `page_label`, and a short `snippet` on each text citation. If the count came from a drawing, say `diagram` and do not commit the drawing.
3. Add `monitoring` codes from the permit's monitoring table (the codes the lab and the DMR actually use).
4. Do not commit the permit PDF or a diagram PNG. Record the public URL, page count, and SHA-256 in a local sources note that stays out of git.
5. Generate, do not hand-edit, the asset register:

```bash
python tools/ca_open_data/generate_cmms.py \
  --train path/to/your-train.json \
  --seed 20261205 \
  --out build/your-plant
```

The same seed and the same train produce the same files. Output CSVs are labeled `SYNTHETIC`. Makes are `Make-A` and the like. Costs are fabricated.

6. Point discovery at those CSVs the way `ca_sample.generate_synthetic` does, and keep any real monitoring extract in a separate directory. Questions that use both must say which rows are real and which are synthetic.
7. If the order's license or a third-party figure is unclear, leave it out and ask counsel before a public copy. That is a flag, not a legal conclusion.

The committed California trains in `data/ca-open-data/permits/trains/` are filled examples for Plants A, B, and C. Brindleglass, under `data/brindleglass/`, is the fully fictional bundle with no permit behind it. See `docs/synthetic-data.md` for how Brindleglass was typed by hand.
