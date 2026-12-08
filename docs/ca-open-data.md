# California open-data sample

This sits beside the fictional Brindleglass bundle. It is not committed. Fetch it live from data.ca.gov (CKAN) and EPA ECHO with `python -m utility_knowledge_layer fetch-ca`. Those datasets carry their publishers' terms. The real-to-pseudonym map stays on your machine. `data/ca-open-data/` is listed in `.gitignore`.

When you have a local copy, it uses public eSMR rows, a public permit register, and a public ECHO chart. The worked example labels three plants California Plant A, Plant B, and Plant C. The real names are not in the repository.

The underlying rows are real public monitoring and permit data. Identifiers that name the utility, the place, the order, or the public-record row were replaced with stable pseudonyms so joins still work. Design flows, sample dates, and result values were left in place. A determined reader can re-identify the plants from those values. This is not an anonymization that survives a comparison with the public tables.

Maintenance assets, work orders, and finance rows are synthetic. They are generated with seed `20261205` and are not a history of those plants. Every question that mixes the two says where the real rows stop and the synthetic rows start. Synthetic ids look like `SYN-PA-`.

## Provenance and licensing

Not legal advice. Those datasets carry their publishers' terms.

- The eSMR extract is from a dataset the California open-data portal labeled public domain (`other-pd`, "No restrictions on public use") on the retrieval date. Keep the source note with any copy.
- The permits-and-orders dataset had a blank license field in CKAN. The ECHO pages used here did not state an explicit license. Both are flagged for counsel before this repository is made public.
- Permit PDFs and diagram images are not in git. URLs and file hashes are only in the private map, because they identify the source documents. The train JSON cites page numbers and short technical snippets.
- One real agency's plants were left out of the default sample. The name is only in the private map.

## What discovery is scored on

`src/utility_knowledge_layer/ca_sample.py` reads a local `data/ca-open-data/` directory and the generated CMMS. It does not read `real_quirks_key.json` or the generator answer key while proposing. The public repository does not include that directory.

Real findings it has to recover:

- `EFF-001` used at all three plants, with different location ids
- Plant A permit codes `EFF-001A` / `EFF-001B` while eSMR still says `EFF-001`
- Plant C wells `RGW-008` and `RGW-009` on the location index and not on the permit list
- ECHO outfall renames in the feature index (`001` with `EFFA` at Plant A, `001`/`EFF1` and `002`/`EFF2` at Plant C, and the influent pairs)
- Facility titles that differ between the order text, eSMR, and the permit register for the same place id
- ND rows with an empty result, and less-than rows that store the threshold
- Parameters reported in more than one unit

Planted CMMS findings come from the generator's answer key: duplicate asset ids, alternate names, dangling work orders, closed-before-opened dates, totals that are not the sum of the parts, work after retirement, instruments with a blank monitoring point, permit locations with no asset, and the count of work-order name variants.

Parameter traps that must be proposed and must not auto-accept: biochemical oxygen demand with chemical oxygen demand, total coliform with color, and UV dose with dinoseb. Two of the echo-side labels are not measurement rows in the 2024 chart; they are listed in `reference/adversarial_parameter_labels.csv` and marked as labels only.

## Offline boundary

`make demo` and pytest stay offline on the Brindleglass sample. California scoring is skipped unless `data/ca-open-data/` is present locally. `python -m utility_knowledge_layer fetch-ca` is the live path. It needs `--facilities PLACE:NPDES` or `--mapping` pointing at a local map that is not stored in this repository. Nothing in the default tests calls the network.
