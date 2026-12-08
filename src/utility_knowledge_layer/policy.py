# SPDX-License-Identifier: Apache-2.0
"""The demo's scripted steward. A real review accepts or rejects one proposal at a time.

Do not point this policy at a production extract. It exists so `make demo` can
show a human decision without pretending the machine is the steward.
"""

from __future__ import annotations

KIND_ORDER = {
    "entity_link": 0,
    "duplicate_vendor": 1,
    "sample_point_link": 2,
    "relationship": 3,
    "vocabulary_class": 4,
    "vocabulary_field": 5,
    "vocabulary_value": 6,
}
HEADER_TAG = "HSP_HDR_PRESS"


def select_decisions(proposals: list[dict]) -> tuple[list[str], list[str]]:
    accept: list[dict] = []
    reject: list[str] = []
    for proposal in proposals:
        local_ids = {
            member["local_id"]
            for member in list(proposal.get("members") or []) + list(proposal.get("candidate_targets") or [])
        }
        kind = proposal["kind"]
        if kind == "possible_link" and HEADER_TAG in local_ids:
            reject.append(proposal["id"])
            continue
        if (
            kind in {"entity_link", "duplicate_vendor", "sample_point_link", "relationship"}
            and proposal["confidence"] >= 0.8
            and not proposal.get("ambiguous")
        ):
            accept.append(proposal)
        elif kind in {"vocabulary_class", "vocabulary_field", "vocabulary_value"} and proposal["confidence"] >= 0.85:
            accept.append(proposal)
    accept.sort(key=lambda item: (KIND_ORDER.get(item["kind"], 9), item["id"]))
    return [item["id"] for item in accept], reject
