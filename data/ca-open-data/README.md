# California open data (three pseudonymous plants)

Public eSMR effluent rows for 2024, the public permit register, a 2024 ECHO chart, and permit-train JSON for California Plant A, Plant B, and Plant C (`PA`, `PB`, `PC`). The assignment is not alphabetical and is not in git.

The rows are real public data with identities replaced. A determined reader could re-identify the plants from design flows, dates, and reported results. See `SOURCES.md` and `docs/ca-open-data.md`.

CMMS and finance are not in this folder. They are generated at demo and test time with seed `20261205`. Those rows are synthetic.

`reference/real_quirks_key.json` is the score key for real quirks. Discovery does not read it.

## Data notice

Source: data.ca.gov (CKAN) and EPA ECHO. The rows are used under their publishers' terms. The CKAN license field on the permits-and-orders dataset was blank at the source. This notice is not legal advice.
