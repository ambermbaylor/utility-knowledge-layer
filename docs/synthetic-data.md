# How the Brindleglass sample was made

The five exports under `data/brindleglass/` were written by hand as CSV and JSON. There is no generator script, no random seed, and no faker library. The files in git are the data. Checking out the repository reproduces them exactly because they are static, not because a program rebuilds them.

`data/brindleglass/manifest.yaml` only lists those files and the snapshot time `2026-12-01T06:00:00Z`. Discovery reads the manifest. It does not read this document, and it does not read `data/brindleglass/README.md`.

## Why these names

Brindleglass is an invented utility. An earlier working name collided with real places that have water projects, so it was dropped. Vendor strings are invented words (Fennel, Ferret, Plover, Silt), not product names. Role rows say "Maintenance Planner", "Lead Operator", and "Laboratory Analyst". No person is named. Coordinates are `0.000`, `0.001`, `0.002`, and `0.003`, marked as schematic so they are not a surveyed site. Dates sit in late 2026 so they are near the snapshot and are not a real operating year for a real plant.

Identifier shapes differ on purpose, the way separate systems usually differ:

| System | Pattern | Examples |
| --- | --- | --- |
| Maintenance | `AST-`, `WO-`, `V-`, `DOC-` | `AST-10442`, `WO-88341`, `V-100` |
| Historian | tag plus equip code | `HSP2_DISCH_FLOW`, `P-HS-02` |
| Laboratory | sample id and point code | `S-2026-2210`, `EFFLUENT_01` |
| Finance | `SUP-` and `INV-` | `SUP-00441`, `INV-2291` |
| Map and permits | short codes | `PUMP_HS_2`, `FAC_HSPS`, `LIM-1` |

## How the numbers were chosen

They are story numbers, not a copy of a real permit or a real invoice.

- Finished-water total residual chlorine is `0.62 mg/L`, against a made-up permit band of `0.20` to `4.0 mg/L`, so the answer is inside the range.
- The reclamation-plant outfall result is `0.024 mg/L` against a made-up daily maximum of `0.019 mg/L`, so the answer is just over the limit.
- The laboratory point code for the finished-water tap is `EFFLUENT_01` even though the site, the point name ("Finished Water Tap"), and the matrix (`drinking_water`) say finished water. That disagreement is the point of the row.
- Invoice amounts are round figures: `1840.00`, `960.00`, and `410.50` USD.
- Historian readings (`2.4` MGD on high-service pump 2, `0.0` kW on the generator, and so on) are single snapshot values so a tag has a number attached. The published questions do not depend on those readings.
- Work-order status text is the awkward source spellings `OPN`, `OPEN`, `In-Progress`, `COMP`, and `HOLD`.

## What was planted

`data/brindleglass/README.md` lists the same defects for a person reading the fixture. Short version:

- One high-service pump is `AST-10442`, `P-HS-02` / `HSP2_DISCH_FLOW`, and `PUMP_HS_2`, with different spellings. Pump 1 is a parallel set and must stay separate.
- `HSP_HDR_PRESS` uses the words "high service pump" and is a header instrument, not either pump.
- Fennel Pump Supply is stored four ways (`V-100`, `V-118`, `SUP-00441`, `SUP-00442`). Ferret Pump Service (`V-119`) is a different vendor that only shares generic words such as "pump".
- Plover Electric and Silt Chemical each have two spellings.
- Work order `WO-89001` points at `AST-99999`, which is not in the asset file.
- The emergency generator is on the historian and the map, and missing from maintenance.
- The clarifier has no historian tag. River Road Lift Station has no assets.
- The outfall is `WRF_OUT` in the lab and `SP-EFF-01` on the limit.
- Invoice `INV-2291` says "high service pump" and does not say which one.

## What the tests check

The tests are the checkable list of expected outcomes. They are not an input to the matcher.

- `tests/test_discovery.py` builds clusters from proposals at confidence 0.80 and asserts the pump, blower, meter, generator, vendor, and sample-point groups above, including that pump 1 is not pump 2 and that Ferret is not Fennel. It also asserts the header proposal, the missing-asset gap, the missing generator, and the work-order status map (`OPN` → `open`, and so on).
- `tests/test_queries.py` runs the steward policy and checks the five answers: open work and locations, both chlorine comparisons, the three vendor amounts, the single pump-2 tag, and the three blower source records with hashes.
- `tests/test_refusal.py` checks that update and delete requests are refused.
- `tests/test_synthetic_names.py` checks that the data directory does not contain a short list of real product and program names.

There is no answer-key file under `data/` that discovery loads.

## A sample for another utility

Copy `data/brindleglass/` to `data/<your-slug>/`, replace the rows with a synthetic or approved export, and point `manifest.yaml` at the files. Keep the snapshot time in the manifest. Do not put the expected matches in the manifest. Steps for a real adaptation are in `docs/adapting.md`.

If you later want a generator, add it as a script with a fixed seed and a test that the committed files match the script output. This version does not have that script. Editing the CSV and JSON, then updating the assertions in `tests/test_discovery.py` and `tests/test_queries.py`, is how this sample changes.
