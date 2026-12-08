# Brindleglass Utility (fictional)

Brindleglass Utility is not a real utility. The town, the plants, the vendors, and the role titles are invented. There are no personal names. Coordinates are schematic zeros, not a surveyed site. Exports use ordinary words for pumps, samples, and invoices so the discovery workflow has something to compare. They do not name real products or agencies.

The snapshot time for every file is `2026-12-01T06:00:00Z`.

These files were typed by hand. There is no generator. See `docs/synthetic-data.md`.

## Systems

| Folder | What it pretends to be | Identifier style |
| --- | --- | --- |
| `cmms/` | Maintenance assets, work orders, vendors, documents, roles | `AST-`, `WO-`, `V-` |
| `scada/` | Historian tags and one reading each | `HSP2_DISCH_FLOW`, equip codes like `P-HS-02` |
| `lims/` | Samples and results | `S-2026-`, point codes |
| `finance/` | Vendors, accounts, cost events | `SUP-`, `INV-` |
| `gis/` | Facilities, asset points, permits, limits | `FAC_`, `PUMP_`, `LIM-` |

## Defects planted for discovery

The matcher is not supposed to be told these. They are here so a reviewer knows the fixture is deliberate.

- The same high-service pump is `AST-10442`, `P-HS-02` / `HSP2_DISCH_FLOW`, and `PUMP_HS_2`, with different spellings.
- Pump 1 and pump 2 must not collapse together. A header-pressure tag (`HSP_HDR_PRESS`) uses the same words as both pumps and is not either pump.
- Fennel Pump Supply is stored four ways, across maintenance and finance. Ferret Pump Service is a different vendor with a similar shape.
- Plover Electric and Silt Chemical each have two spellings.
- Work order `WO-89001` points at `AST-99999`, which is not in the asset export.
- The emergency generator is in the historian and on the map, and missing from maintenance.
- Clarifier 2 has no historian tag. River Road Lift Station has no assets.
- Laboratory point `EFFLUENT_01` is named "Finished Water Tap" and is a drinking-water sample. The code looks like effluent; the name, site, and matrix do not. The permit point for that tap is `SP-FW-01`.
- The reclamation-plant outfall is `WRF_OUT` in the lab and `SP-EFF-01` on the limit. The outfall result is above the limit on purpose.
- Invoice `INV-2291` says "high service pump" and does not say which one.
