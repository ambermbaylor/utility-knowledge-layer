# SPDX-License-Identifier: Apache-2.0
"""Optional network fetch for a larger California / ECHO slice.

Not used by tests or by `make demo`. The California sample is fetched live
and is not committed. This talks to data.ca.gov and echodata.epa.gov. It does
not write the ontology.
"""

from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from pathlib import Path

CKAN = "https://data.ca.gov/api/3/action"
DUMP = "https://data.ca.gov/datastore/dump"
ESMR_PKG = "water-quality-effluent-electronic-self-monitoring-report-esmr-data"
PERMITS_RES = "2446e10e-8682-4d7a-952e-07ffe20d4950"


def _get(url: str, dest: Path | None = None) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "utility-knowledge-layer-sample-fetch/0.1"},
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        body = response.read()
    if dest is not None:
        dest.write_bytes(body)
    return body


def facilities_from_mapping(path: Path) -> list[str]:
    """Read real place id and NPDES pairs from a local JSON file that is not in git."""
    document = json.loads(path.read_text(encoding="utf-8"))
    plants = document.get("plants") or {}
    pairs = []
    for code in sorted(plants):
        item = plants[code]
        place = str(item["real_facility_place_id"])
        npdes = str(item["real_npdes"])
        pairs.append(f"{place}:{npdes}")
    if not pairs:
        raise ValueError(f"{path} has no plants.")
    return pairs


def fetch(out: Path, years: list[str], facilities: list[str]) -> None:
    if not facilities:
        raise ValueError("No facilities. Pass --facilities PLACE:NPDES or --mapping.")
    out.mkdir(parents=True, exist_ok=True)
    pairs = [item.split(":") for item in facilities]
    ids = [int(item[0]) for item in pairs]
    package = json.loads(_get(f"{CKAN}/package_show?id={ESMR_PKG}"))["result"]
    meta = {
        "dataset": package["name"],
        "license": package.get("license_title"),
        "rights": package.get("rights"),
        "metadata_modified": package["metadata_modified"],
        "note": "Fetched at runtime. Not the committed extract. Review the license notes in docs/ca-open-data.md before redistributing.",
    }
    for year in years:
        resource = [
            item
            for item in package["resources"]
            if str(item["name"]).startswith(f"{year} eSMR Analytical Data")
        ][0]
        query = urllib.parse.urlencode(
            {"format": "csv", "filters": json.dumps({"facility_place_id": ids})}
        )
        _get(f"{DUMP}/{resource['id']}?{query}", out / f"esmr_{year}.csv")
        print(f"eSMR {year} {resource['id']}")
    query = urllib.parse.urlencode(
        {"format": "csv", "filters": json.dumps({"facility_id": [str(item) for item in ids]})}
    )
    _get(f"{DUMP}/{PERMITS_RES}?{query}", out / "permits.csv")
    print("permits ok")
    first, last = min(years), max(years)
    for _place, npdes in pairs:
        query = urllib.parse.urlencode(
            {
                "output": "CSV",
                "p_id": npdes,
                "start_date": f"01/01/{first}",
                "end_date": f"12/31/{last}",
            }
        )
        _get(
            f"https://echodata.epa.gov/echo/eff_rest_services.download_effluent_chart?{query}",
            out / f"echo_{npdes}.csv",
        )
        print(f"ECHO {npdes}")
    (out / "SOURCE.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="utility-knowledge-layer fetch-ca")
    parser.add_argument("--out", type=Path, default=Path("data/ca-open-data/fetch-output"))
    parser.add_argument("--years", nargs="+", default=["2024"])
    parser.add_argument("--facilities", nargs="+", default=None, help="PLACE_ID:NPDES from your own notes.")
    parser.add_argument("--mapping", type=Path, default=None, help="Local JSON map. Not stored in the repository.")
    args = parser.parse_args(argv)
    if args.facilities:
        facilities = args.facilities
    elif args.mapping:
        facilities = facilities_from_mapping(args.mapping)
    else:
        raise SystemExit(
            "Pass --facilities PLACE:NPDES or --mapping path/to/identity_map.json. "
            "Real facility ids are not stored in this package."
        )
    fetch(args.out, args.years, facilities)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
