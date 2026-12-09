# California sample sources

Retrieved 2026-12-05. No sign-in. This is not legal advice.

The rows are real public eSMR, permit-register, and ECHO data. Facility identities in this copy are pseudonyms: California Plant A, Plant B, and Plant C (`PA`, `PB`, `PC`). The real-to-pseudonym map is not in git. A determined reader can still re-identify the plants from values that were left in place, including design flows, sample dates, and reported results.

One additional real agency's plants were left out of the default sample. That name is only in the private map.

## eSMR analytical extract

The source dataset on the California open-data portal was labeled public domain (`license_id: other-pd`, rights text "No restrictions on public use") on the retrieval date. Publisher: State Water Resources Control Board.

Committed file: `esmr/esmr_3fac_2024_effluent.csv.gz` (14,749 data rows). Three facilities, calendar 2024, effluent locations only. It is a filter of the yearly eSMR analytical CSV, not the statewide file. Place ids, facility names, and report ids in the file are pseudonyms.

A larger slice is `python -m utility_knowledge_layer fetch-ca --mapping <local json>` or `--facilities PLACE:NPDES`. Real ids are not hardcoded. Tests and `make demo` do not run the fetch.

## Permit register

`permits/permits_3fac.csv` is a filter of the public permits-and-orders table, retrieved 2026-12-05. Names, addresses, cities, counties, postal codes, coordinates, order numbers, permit ids, and place ids are pseudonyms. The CKAN license field on that dataset was blank. Do not treat this redistribution as cleared.

## Permit orders (not in the git tree)

The order PDFs were not committed. URLs, page counts, and file hashes are in the private map only, because those values identify the source documents. `permits/trains/*.json` cites page numbers and short technical snippets. Diagram images are not included. Diagram pages were drawn by engineering firms; firm names are not repeated here.

`reference/monitoring_match.csv` and `reference/echo_feature_match.csv` are location and outfall indexes for these three plants. Monitoring codes such as `EFF-001` are unchanged so the cross-plant collision, the A/B split, and the outfall renames still show up.

## ECHO

`echo/echo_PA_2024.csv.gz`, `echo_PB_2024.csv.gz`, and `echo_PC_2024.csv.gz` are the public effluent charts for calendar 2024. Permit ids and row ids in those files are pseudonyms. No API key was used. The pages read for this sample did not state an explicit license. Flag for counsel before a public release.

Exceedance percents and violation codes are copied from ECHO. This repository does not recompute them and they are not an official compliance determination.

The 2024 chart still uses outfall `001` for Plant A and Plant C. The later rename (`001` with `EFFA` or `EFF1`) is in `reference/echo_feature_match.csv`, which covers 2024–2025. A gap in ECHO rows is not a measured zero.

## Synthetic layer

Not in git. `make demo` and the tests run `tools/ca_open_data/generate_cmms.py` with seed `20261205`. Asset ids look like `SYN-PA-`. Makes, work orders, and finance amounts are fabricated.
