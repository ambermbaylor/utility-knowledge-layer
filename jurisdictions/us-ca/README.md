# California profile

This is the first-class jurisdiction profile for California. It is not an appendix. The committed extract is `data/ca-open-data/`: 2024 eSMR effluent rows, the public permit register, 2024 ECHO charts, and the permit-train JSON for California Plant A, Plant B, and Plant C.

Those rows came from data.ca.gov (CKAN) and EPA ECHO and are used under their publishers' terms. The CKAN license field on the permits dataset was blank at the source. See `data/ca-open-data/README.md` and `docs/ca-open-data.md`.

`fetch-ca` can pull a larger live slice. It is not what the tests run. The tests and `make demo` use the committed files and stay offline.

Core class comments stay generic so another state can add `jurisdictions/us-xx/` without rewriting the ontology. Notes that mention ECHO, eSMR, and violation codes as this dataset uses them are in `profile.ttl`.
