# SPDX-License-Identifier: Apache-2.0
"""Propose shared concepts and crosswalks. Never edits the ontology."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

import yaml

from utility_knowledge_layer.ingest import Bundle, Record, load_bundle
from utility_knowledge_layer.matchers import (
    ANALYTE_SUGGESTIONS,
    STATUS_SUGGESTIONS,
    Signature,
    jaccard_text,
    normalize_text,
    pair_asset_score,
    point_role,
    signature_for,
    vendor_score,
    vendor_slug,
    vendor_tokens,
)

LINK_THRESHOLD = 0.80
POSSIBLE_THRESHOLD = 0.55
FIELD_MAP = {
    "Asset": {
        "asset_id": "uo:localId",
        "tag": "uo:localId",
        "gis_id": "uo:localId",
        "asset_name": "rdfs:label",
        "description": "rdfs:label",
        "name": "rdfs:label",
        "equip_code": "uo:localId",
    },
    "WorkOrder": {
        "wo_id": "uo:localId",
        "wo_status": "uo:workOrderStatus",
        "summary": "rdfs:label",
        "asset_id": "uo:referencesAssetId",
    },
    "Vendor": {
        "vendor_id": "uo:localId",
        "supplier_no": "uo:localId",
        "vendor_name": "rdfs:label",
        "supplier_name": "rdfs:label",
    },
    "Sample": {
        "sample_id": "uo:localId",
        "point_code": "uo:pointCode",
        "point_name": "rdfs:label",
    },
    "Measurement": {
        "result_id": "uo:localId",
        "analyte_name": "uo:characteristic",
        "analyte_code": "uo:characteristic",
        "result_value": "uo:numericValue",
        "value": "uo:numericValue",
        "unit": "uo:unit",
    },
    "Limit": {
        "limit_id": "uo:localId",
        "parameter_name": "uo:characteristic",
        "point_code": "uo:pointCode",
        "min_value": "uo:minValue",
        "max_value": "uo:maxValue",
        "unit": "uo:unit",
        "permit_id": "uo:referencesPermitId",
    },
    "Permit": {"permit_id": "uo:localId", "title": "rdfs:label"},
    "Account": {"account_no": "uo:localId", "account_name": "rdfs:label"},
    "CostEvent": {
        "event_id": "uo:localId",
        "amount": "uo:amount",
        "description": "rdfs:label",
        "supplier_no": "uo:referencesVendorId",
        "account_no": "uo:referencesAccountId",
        "currency": "uo:currency",
    },
    "Document": {"doc_id": "uo:localId", "title": "rdfs:label"},
    "Role": {"role_id": "uo:localId", "role_title": "rdfs:label"},
    "Facility": {"gis_id": "uo:localId", "name": "rdfs:label"},
}


def discover(data_dir: Path, llm: bool = False) -> dict:
    bundle = load_bundle(data_dir)
    proposals = []
    proposals.extend(_class_proposals(bundle))
    proposals.extend(_field_proposals(bundle))
    proposals.extend(_asset_links(bundle))
    proposals.extend(_vendor_links(bundle))
    proposals.extend(_sample_point_links(bundle))
    proposals.extend(_location_relationships(bundle))
    proposals.extend(_document_relationships(bundle))
    proposals.extend(_status_vocabulary(bundle))
    proposals.extend(_characteristic_vocabulary(bundle))
    proposals.extend(_gaps(bundle))
    proposals.extend(_unresolved_mentions(bundle))
    _ensure_unique_ids(proposals)
    document = {
        "utility": bundle.utility_slug,
        "utility_name": bundle.utility_name,
        "snapshot_pulled_at": bundle.pulled_at,
        "method": "deterministic-v1",
        "llm": False,
        "note": (
            "Proposals only. Accepting or rejecting them writes crosswalk files. "
            "The ontology is not modified."
        ),
        "unmapped_columns": _unmapped_columns(bundle),
        "proposals": proposals,
    }
    if llm:
        _apply_llm(document)
        document["llm"] = True
    return document


def write_proposals(document: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(document, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


def _class_proposals(bundle: Bundle) -> list[dict]:
    found = []
    for table in bundle.tables:
        if not table.inferred_class:
            continue
        found.append(
            _proposal(
                kind="vocabulary_class",
                confidence=0.91,
                title=f"{table.file} rows look like {table.inferred_class}",
                proposed_class=table.inferred_class,
                id_extra=table.file,
                source=table.file,
                evidence=[
                    {
                        "matcher": "structure",
                        "score": 0.91,
                        "detail": (
                            f"Columns {', '.join(table.columns)} match the "
                            f"{table.inferred_class} header rules. "
                            f"Identifier column: {table.id_column}. "
                            f"Label column: {table.label_column}."
                        ),
                    }
                ],
            )
        )
    return found


def _field_proposals(bundle: Bundle) -> list[dict]:
    found = []
    for table in bundle.tables:
        mapping = FIELD_MAP.get(table.inferred_class or "", {})
        for column in table.columns:
            prop = mapping.get(column)
            if not prop:
                continue
            found.append(
                _proposal(
                    kind="vocabulary_field",
                    confidence=0.9,
                    title=f"{table.file}#{column} maps to {prop}",
                    proposed_class=table.inferred_class,
                    id_extra=f"{table.file}#{column}->{prop}",
                    source=f"{table.file}#{column}",
                    field={"column": column, "property": prop, "file": table.file},
                    evidence=[
                        {
                            "matcher": "structure",
                            "score": 0.9,
                            "detail": (
                                f"Header {column!r} is in the field lexicon for "
                                f"{table.inferred_class} property {prop}."
                            ),
                        }
                    ],
                )
            )
    return found


def _asset_links(bundle: Bundle) -> list[dict]:
    assets = bundle.of_kind("asset")
    signatures = {record.key: signature_for(record) for record in assets}
    found = []
    header_records = [record for record in assets if signatures[record.key].header]
    ordinary = [record for record in assets if not signatures[record.key].header]
    for index, left in enumerate(ordinary):
        for right in ordinary[index + 1 :]:
            if left.system == right.system and left.file == right.file:
                continue
            score = pair_asset_score(signatures[left.key], signatures[right.key])
            if score is None or score < POSSIBLE_THRESHOLD:
                continue
            hint = signatures[left.key].slug_parts() or signatures[right.key].slug_parts()
            kind = "entity_link" if score >= LINK_THRESHOLD else "possible_link"
            found.append(
                _link_proposal(
                    kind=kind,
                    left=left,
                    right=right,
                    confidence=score,
                    proposed_class="Asset",
                    slug_hint=hint,
                    evidence=_asset_evidence(left, right, signatures, score),
                )
            )
    for header in header_records:
        targets = [
            record
            for record in ordinary
            if signatures[record.key].type == "pump"
            and signatures[record.key].context == "high_service"
            and signatures[record.key].index
        ]
        # One proposal, not one per pump. The words fit more than one asset.
        dedup_targets = []
        seen_index = set()
        for target in targets:
            marker = (target.system, signatures[target.key].index)
            if target.system != "cmms" or marker in seen_index:
                continue
            seen_index.add(marker)
            dedup_targets.append(target)
        found.append(
            _proposal(
                kind="possible_link",
                confidence=0.64,
                title=(
                    f"Ambiguous: {header.local_id} shares high-service pump words "
                    "but is a header instrument"
                ),
                proposed_class="Asset",
                members=[_member(header)],
                candidate_targets=[_member(target) for target in dedup_targets],
                ambiguous=True,
                slug_hint=None,
                evidence=[
                    {
                        "matcher": "string",
                        "score": 0.64,
                        "detail": (
                            f"{header.label!r} ({header.local_id}) contains the words "
                            "high, service, and pump, and it has no pump index. "
                            "It is equally close to pumps "
                            + ", ".join(target.local_id for target in dedup_targets)
                            + ". A header instrument is not one of those pumps."
                        ),
                    }
                ],
            )
        )
    return found


def _vendor_links(bundle: Bundle) -> list[dict]:
    vendors = bundle.of_kind("vendor")
    tokens = {record.key: vendor_tokens(record.label) for record in vendors}
    found = []
    for index, left in enumerate(vendors):
        for right in vendors[index + 1 :]:
            score = vendor_score(tokens[left.key], tokens[right.key])
            if score is None:
                continue
            hint = vendor_slug([left.label, right.label])
            same_system = left.system == right.system
            found.append(
                _link_proposal(
                    kind="duplicate_vendor",
                    left=left,
                    right=right,
                    confidence=score,
                    proposed_class="Vendor",
                    slug_hint=hint,
                    evidence=[
                        {
                            "matcher": "string",
                            "score": score,
                            "detail": (
                                f"Vendor names {left.label!r} and {right.label!r} "
                                f"share a distinctive token after legal suffixes are removed"
                                f"{' inside ' + left.system if same_system else ' across systems'}."
                            ),
                        }
                    ],
                )
            )
    return found


def _sample_point_links(bundle: Bundle) -> list[dict]:
    points = bundle.of_kind("sample_point")
    roles = {record.key: point_role(record) for record in points}
    found = []
    for index, left in enumerate(points):
        for right in points[index + 1 :]:
            if left.system == right.system:
                continue
            left_role, left_note = roles[left.key]
            right_role, right_note = roles[right.key]
            if not left_role or left_role != right_role:
                continue
            shared = jaccard_text(left.label, right.label)
            confidence = 0.9 if shared >= 0.3 else 0.82
            notes = " ".join(note for note in (left_note, right_note) if note)
            found.append(
                _link_proposal(
                    kind="sample_point_link",
                    left=left,
                    right=right,
                    confidence=confidence,
                    proposed_class="Location",
                    slug_hint=left_role.replace("_", "-"),
                    evidence=[
                        {
                            "matcher": "field",
                            "score": confidence,
                            "detail": (
                                f"Both points classify as {left_role.replace('_', ' ')} "
                                f"from name, site, and matrix. Codes stay different: "
                                f"{left.local_id} and {right.local_id}. {notes}"
                            ).strip(),
                        }
                    ],
                )
            )
    return found


def _location_relationships(bundle: Bundle) -> list[dict]:
    found = []
    facilities = bundle.of_kind("facility")
    for asset in bundle.of_kind("asset"):
        place = asset.fields.get("location_text", "")
        if not place:
            continue
        for facility in facilities:
            score = jaccard_text(place, facility.label)
            if score < 0.8:
                continue
            hint = signature_for(asset).slug_parts()
            found.append(
                _proposal(
                    kind="relationship",
                    confidence=round(min(0.7 + 0.3 * score, 0.97), 4),
                    title=f"{asset.local_id} is located at {facility.label}",
                    proposed_class="Facility",
                    predicate="locatedAt",
                    members=[_member(asset, hint), _member(facility, _slug(facility.label))],
                    evidence=[
                        {
                            "matcher": "string",
                            "score": round(score, 4),
                            "detail": (
                                f"Location text {place!r} and facility name "
                                f"{facility.label!r} match after expanding abbreviations "
                                "such as PS for pump station."
                            ),
                        }
                    ],
                )
            )
    return found


def _document_relationships(bundle: Bundle) -> list[dict]:
    found = []
    assets = bundle.of_kind("asset")
    asset_sigs = {record.key: signature_for(record) for record in assets}
    points = {record.local_id: record for record in bundle.of_kind("sample_point")}
    for document in bundle.of_kind("document"):
        text = document.fields.get("related_asset_text", "")
        if not text:
            continue
        doc_sig = signature_for(document)
        matches = [
            asset
            for asset in assets
            if not asset_sigs[asset.key].header and doc_sig.agrees(asset_sigs[asset.key])
        ]
        # Prefer the maintenance row when several exports describe one asset.
        matches = [asset for asset in matches if asset.system == "cmms"] or matches
        if len({asset.local_id for asset in matches}) == 1 or (
            matches and len({signature_for(asset).slug_parts() for asset in matches}) == 1
        ):
            target = next(asset for asset in matches if asset.system == "cmms") if any(
                asset.system == "cmms" for asset in matches
            ) else matches[0]
            found.append(
                _proposal(
                    kind="relationship",
                    confidence=0.93,
                    title=f"{document.local_id} refers to {target.local_id}",
                    proposed_class="Document",
                    predicate="refersTo",
                    members=[
                        _member(document),
                        _member(target, signature_for(target).slug_parts()),
                    ],
                    evidence=[
                        {
                            "matcher": "string",
                            "score": 0.93,
                            "detail": (
                                f"Document text {text!r} has the same equipment type, "
                                f"context, and index as {target.label!r}."
                            ),
                        }
                    ],
                )
            )
            continue
        if text in points:
            target = points[text]
            found.append(
                _proposal(
                    kind="relationship",
                    confidence=0.96,
                    title=f"{document.local_id} cites point {text}",
                    proposed_class="Document",
                    predicate="refersTo",
                    members=[_member(document), _member(target)],
                    evidence=[
                        {
                            "matcher": "field",
                            "score": 0.96,
                            "detail": f"related_asset_text is exactly the point code {text}.",
                        }
                    ],
                )
            )
    return found


def _status_vocabulary(bundle: Bundle) -> list[dict]:
    observed: list[str] = []
    for record in bundle.of_kind("work_order"):
        raw = record.fields.get("wo_status", "")
        if raw and raw not in observed:
            observed.append(raw)
    mapping = {}
    unknown = []
    for raw in observed:
        key = raw.strip().lower().replace("_", "-")
        key = key.replace("in progress", "in-progress") if key == "in progress" else key
        canonical = STATUS_SUGGESTIONS.get(raw.strip().lower(), STATUS_SUGGESTIONS.get(key))
        if canonical:
            mapping[raw] = canonical
        else:
            unknown.append(raw)
    if not mapping and not unknown:
        return []
    detail = "Observed status codes: " + ", ".join(f"{raw}->{canonical}" for raw, canonical in mapping.items())
    if unknown:
        detail += ". Unmapped, left for the steward: " + ", ".join(unknown)
    return [
        _proposal(
            kind="vocabulary_value",
            confidence=0.93 if not unknown else 0.7,
            title="Work-order status codes share one canonical list",
            proposed_class="WorkOrder",
            id_extra="work_order_status",
            field={"name": "work_order_status", "property": "uo:workOrderStatus"},
            value_map=mapping,
            evidence=[{"matcher": "field", "score": 0.93, "detail": detail}],
        )
    ]


def _characteristic_vocabulary(bundle: Bundle) -> list[dict]:
    observed: list[str] = []
    for record in bundle.records:
        for column in ("analyte_code", "analyte_name", "parameter_name"):
            raw = record.fields.get(column, "")
            if raw and raw not in observed:
                observed.append(raw)
    mapping = {}
    for raw in observed:
        canonical = ANALYTE_SUGGESTIONS.get(raw.strip().lower())
        if canonical:
            mapping[raw] = canonical
    if not mapping:
        return []
    return [
        _proposal(
            kind="vocabulary_value",
            confidence=0.95,
            title="TRC and total residual chlorine are one characteristic",
            proposed_class="Measurement",
            id_extra="characteristic",
            field={"name": "characteristic", "property": "uo:characteristic"},
            value_map=mapping,
            evidence=[
                {
                    "matcher": "field",
                    "score": 0.95,
                    "detail": (
                        "The code TRC and the name 'Total residual chlorine' "
                        "appear on laboratory results and on permit limits."
                    ),
                }
            ],
        )
    ]


def _gaps(bundle: Bundle) -> list[dict]:
    found = []
    asset_ids = {record.local_id for record in bundle.of_kind("asset") if record.system == "cmms"}
    for order in bundle.of_kind("work_order"):
        referenced = order.fields.get("asset_id", "")
        if referenced and referenced not in asset_ids:
            found.append(
                _proposal(
                    kind="data_gap",
                    confidence=0.99,
                    title=f"Work order {order.local_id} references missing asset {referenced}",
                    proposed_class="WorkOrder",
                    members=[_member(order)],
                    id_extra=referenced,
                    evidence=[
                        {
                            "matcher": "field",
                            "score": 0.99,
                            "detail": (
                                f"{order.file} asset_id {referenced} is not an asset_id "
                                "in the maintenance asset export."
                            ),
                        }
                    ],
                )
            )
    signatures = {record.key: signature_for(record) for record in bundle.of_kind("asset")}
    generators = [
        record
        for record in bundle.of_kind("asset")
        if signatures[record.key].type == "generator"
    ]
    if generators and not any(record.system == "cmms" for record in generators):
        found.append(
            _proposal(
                kind="data_gap",
                confidence=0.86,
                title="Emergency generator has no maintenance asset",
                proposed_class="Asset",
                members=[_member(record) for record in generators],
                id_extra="missing-cmms-generator",
                evidence=[
                    {
                        "matcher": "structure",
                        "score": 0.86,
                        "detail": (
                            "Historian and map exports describe a generator. "
                            "The maintenance asset export has no generator row."
                        ),
                    }
                ],
            )
        )
    clarifiers = [
        record
        for record in bundle.of_kind("asset")
        if signatures[record.key].type == "clarifier"
    ]
    if clarifiers and not any(record.system == "scada" for record in clarifiers):
        found.append(
            _proposal(
                kind="data_gap",
                confidence=0.8,
                title="Clarifier has no historian tag",
                proposed_class="Asset",
                members=[_member(record) for record in clarifiers],
                id_extra="missing-scada-clarifier",
                evidence=[
                    {
                        "matcher": "structure",
                        "score": 0.8,
                        "detail": "A clarifier is in maintenance and on the map, with no tag export.",
                    }
                ],
            )
        )
    occupied = {
        record.fields.get("facility_gis_id", "")
        for record in bundle.of_kind("asset")
        if record.fields.get("facility_gis_id")
    }
    for facility in bundle.of_kind("facility"):
        if facility.local_id not in occupied:
            found.append(
                _proposal(
                    kind="data_gap",
                    confidence=0.84,
                    title=f"{facility.label} has no asset in the map export",
                    proposed_class="Facility",
                    members=[_member(facility)],
                    id_extra="facility-without-assets",
                    evidence=[
                        {
                            "matcher": "structure",
                            "score": 0.84,
                            "detail": (
                                f"No asset point lists facility_gis_id {facility.local_id}."
                            ),
                        }
                    ],
                )
            )
    return found


def _unresolved_mentions(bundle: Bundle) -> list[dict]:
    found = []
    for event in bundle.of_kind("cost_event"):
        text = event.fields.get("description", "")
        parsed = signature_for(event)
        if parsed.type == "pump" and parsed.context == "high_service" and not parsed.index:
            found.append(
                _proposal(
                    kind="unresolved_mention",
                    confidence=0.44,
                    title=f"{event.local_id} mentions a high-service pump without saying which",
                    proposed_class="CostEvent",
                    members=[_member(event)],
                    ambiguous=True,
                    evidence=[
                        {
                            "matcher": "string",
                            "score": 0.44,
                            "detail": (
                                f"{text!r} matches the high-service pump words and has no index. "
                                "No asset link was proposed."
                            ),
                        }
                    ],
                )
            )
    return found


def _unmapped_columns(bundle: Bundle) -> list[dict]:
    rows = []
    for table in bundle.tables:
        known = set(FIELD_MAP.get(table.inferred_class or "", {}))
        for column in table.columns:
            if column not in known:
                rows.append(
                    {
                        "file": table.file,
                        "column": column,
                        "note": "No shared concept proposed for this column yet.",
                    }
                )
    return rows


def _apply_llm(document: dict) -> None:
    key = os.environ.get("UTILITY_ONTOLOGY_LLM_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "The optional LLM review was requested, but UTILITY_ONTOLOGY_LLM_API_KEY "
            "is not set. Discovery runs offline without an LLM."
        )
    base = os.environ.get("UTILITY_ONTOLOGY_LLM_BASE_URL", "").strip().rstrip("/")
    if not base:
        raise RuntimeError(
            "UTILITY_ONTOLOGY_LLM_BASE_URL is not set. Refusing to guess an endpoint."
        )
    model = os.environ.get("UTILITY_ONTOLOGY_LLM_MODEL", "gpt-4o-mini")
    preview = [
        {"id": item["id"], "title": item["title"], "kind": item["kind"]}
        for item in document["proposals"]
    ]
    body = json.dumps(
        {
            "model": model,
            "temperature": 0,
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "You are reviewing vocabulary proposals. "
                        "Reply with a JSON list of {id, note}. Do not accept or reject.\n"
                        + json.dumps(preview)
                    ),
                }
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        base + "/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    note = payload["choices"][0]["message"]["content"]
    document.setdefault("llm_notes", note)
    for item in document["proposals"]:
        item.setdefault("evidence", []).append(
            {
                "matcher": "llm",
                "score": None,
                "detail": "An optional model returned a note. It cannot accept a proposal.",
            }
        )


def _link_proposal(
    kind: str,
    left: Record,
    right: Record,
    confidence: float,
    proposed_class: str,
    slug_hint: str | None,
    evidence: list[dict],
) -> dict:
    return _proposal(
        kind=kind,
        confidence=confidence,
        title=f"{left.label} ({left.system}:{left.local_id}) and {right.label} ({right.system}:{right.local_id})",
        proposed_class=proposed_class,
        members=[_member(left, slug_hint), _member(right, slug_hint)],
        slug_hint=slug_hint,
        evidence=evidence,
    )


def _asset_evidence(left: Record, right: Record, signatures: dict[str, Signature], score: float) -> list[dict]:
    left_sig = signatures[left.key]
    right_sig = signatures[right.key]
    return [
        {
            "matcher": "string",
            "score": round(SequenceMatcher(None, left_sig.normalized, right_sig.normalized).ratio(), 4),
            "detail": f"Normalized labels {left_sig.normalized!r} and {right_sig.normalized!r}.",
        },
        {
            "matcher": "structure",
            "score": score,
            "detail": (
                f"Type {left_sig.type}, context {left_sig.context}, index {left_sig.index}. "
                f"Codes contributed: left={left_sig.from_code}, right={right_sig.from_code}."
            ),
        },
    ]


def _member(record: Record, slug_hint: str | None = None) -> dict:
    payload = {
        "system": record.system,
        "file": record.file,
        "local_id": record.local_id,
        "label": record.label,
        "kind": record.kind,
        "content_hash": record.content_hash,
    }
    if slug_hint:
        payload["slug_hint"] = slug_hint
    return payload


def _proposal(**kwargs) -> dict:
    members = kwargs.get("members") or []
    keys = [f"{item['system']}:{item['local_id']}" for item in members]
    extra = kwargs.get("id_extra") or kwargs.get("slug_hint") or ""
    raw = "|".join([kwargs["kind"], str(extra), *sorted(keys)])
    payload = {
        "id": "prop-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12],
        "kind": kwargs["kind"],
        "status": "proposed",
        "confidence": float(kwargs["confidence"]),
        "title": kwargs["title"],
        "proposed_class": kwargs.get("proposed_class"),
        "members": members,
        "candidate_targets": kwargs.get("candidate_targets") or [],
        "evidence": kwargs.get("evidence") or [],
        "ambiguous": bool(kwargs.get("ambiguous", False)),
    }
    for key in ("slug_hint", "predicate", "value_map", "field", "source"):
        if kwargs.get(key) is not None:
            payload[key] = kwargs[key]
    return payload


def _slug(text: str) -> str:
    slug = normalize_text(text)
    slug = "-".join(slug.split())
    return slug[:80] or "item"


def _ensure_unique_ids(proposals: list[dict]) -> None:
    seen: set[str] = set()
    for item in proposals:
        if item["id"] not in seen:
            seen.add(item["id"])
            continue
        salt = 2
        while True:
            candidate = "prop-" + hashlib.sha256(f"{item['id']}|{salt}".encode()).hexdigest()[:12]
            salt += 1
            if candidate not in seen:
                item["id"] = candidate
                seen.add(candidate)
                break
