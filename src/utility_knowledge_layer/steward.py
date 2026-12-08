# SPDX-License-Identifier: Apache-2.0
"""Accept or reject one proposal at a time. This module does not edit ontology files."""

from __future__ import annotations

from pathlib import Path

import yaml

CLASS_SLUG = {
    "Asset": "asset",
    "Vendor": "vendor",
    "Location": "location",
    "Facility": "facility",
    "Document": "document",
    "Role": "role",
    "WorkOrder": "workorder",
    "Sample": "sample",
    "Measurement": "measurement",
    "Permit": "permit",
    "Limit": "limit",
    "Account": "account",
    "CostEvent": "costevent",
    "Person": "person",
}
KIND_CLASS = {
    "asset": "Asset",
    "vendor": "Vendor",
    "sample_point": "Location",
    "facility": "Facility",
    "document": "Document",
    "role": "Role",
}
LINK_KINDS = {"entity_link", "duplicate_vendor", "sample_point_link"}
LABEL_PRIORITY = {"cmms": 0, "lims": 1, "gis": 2, "finance": 3, "scada": 4}


class StewardError(Exception):
    """A decision the steward functions refuse to apply."""


def accept_proposal(
    proposals_path: Path,
    crosswalk_dir: Path,
    proposal_id: str,
    decided_by: str,
    decided_at: str,
) -> dict:
    document = _load(proposals_path)
    proposal = _require_open(document, proposal_id)
    kind = proposal["kind"]
    registry = _load_registry(crosswalk_dir, document["utility"])
    if kind in LINK_KINDS:
        result = _accept_link(registry, proposal, decided_by, decided_at)
    elif kind == "relationship":
        result = _accept_relationship(registry, proposal, decided_by, decided_at)
    elif kind in {"vocabulary_class", "vocabulary_field", "vocabulary_value"}:
        result = _accept_vocabulary(crosswalk_dir, document["utility"], proposal, decided_by, decided_at)
    elif kind == "possible_link":
        raise StewardError(
            "This proposal is ambiguous. Reject it, or replace it with one specific pair. "
            "It was not merged."
        )
    elif kind in {"data_gap", "unresolved_mention"}:
        raise StewardError(
            "This is a finding, not a merge. Reject it if it is wrong, or leave it open. "
            "Nothing was written to the crosswalk."
        )
    else:
        raise StewardError(f"No accept rule for proposal kind {kind}.")
    if kind in LINK_KINDS or kind == "relationship":
        _write_registry(crosswalk_dir, registry)
    proposal["status"] = "accepted"
    proposal["decided_by"] = decided_by
    proposal["decided_at"] = decided_at
    proposal["decision_result"] = result
    _dump(proposals_path, document)
    return result


def reject_proposal(
    proposals_path: Path,
    proposal_id: str,
    decided_by: str,
    decided_at: str,
    reason: str,
) -> dict:
    if not reason.strip():
        raise StewardError("A rejection needs a reason.")
    document = _load(proposals_path)
    proposal = _require_open(document, proposal_id)
    proposal["status"] = "rejected"
    proposal["decided_by"] = decided_by
    proposal["decided_at"] = decided_at
    proposal["decision_reason"] = reason.strip()
    _dump(proposals_path, document)
    return {"id": proposal_id, "status": "rejected", "reason": reason.strip()}


def _accept_link(registry: dict, proposal: dict, decided_by: str, decided_at: str) -> dict:
    members = proposal["members"]
    if len(members) < 2:
        raise StewardError("A link proposal needs two records.")
    class_name = proposal["proposed_class"]
    existing = []
    for member in members:
        entry = _find_member(registry, member["system"], member["local_id"])
        if entry and entry not in existing:
            existing.append(entry)
    if any(entry["class"] != class_name for entry in existing):
        raise StewardError(
            "Refusing to merge records that already have different canonical classes. "
            "Nothing was merged."
        )
    if len(existing) > 1:
        # The accepted pair is the steward's decision that two clusters are one thing.
        # The earlier identifier survives. The later one is kept as a superseded id
        # with no members, and is not materialized as another individual.
        entry = existing[0]
        for other in existing[1:]:
            for prior in list(other["members"]):
                _add_member(entry, prior, proposal["id"])
                for kept in entry["members"]:
                    if kept["system"] == prior["system"] and kept["local_id"] == prior["local_id"]:
                        for prior_id in prior.get("proposal_ids", []):
                            if prior_id not in kept["proposal_ids"]:
                                kept["proposal_ids"].append(prior_id)
            other["members"] = []
            other["superseded_by"] = entry["canonical_id"]
            entry.setdefault("superseded_ids", [])
            if other["canonical_id"] not in entry["superseded_ids"]:
                entry["superseded_ids"].append(other["canonical_id"])
            _retarget(registry, other["canonical_id"], entry["canonical_id"])
    elif existing:
        entry = existing[0]
    else:
        entry = _new_entry(
            registry,
            class_name,
            _slug_for(proposal, members),
            _preferred_label(members),
            decided_by,
            decided_at,
        )
        registry["entries"].append(entry)
    for member in members:
        _add_member(entry, member, proposal["id"])
    _refresh_label(entry)
    return {"canonical_id": entry["canonical_id"], "status": "accepted"}


def _accept_relationship(
    registry: dict,
    proposal: dict,
    decided_by: str,
    decided_at: str,
) -> dict:
    members = proposal["members"]
    if len(members) != 2:
        raise StewardError("A relationship proposal needs two endpoints.")
    predicate = proposal.get("predicate")
    if predicate == "locatedAt":
        source = _ensure_canonical(registry, members[0], proposal, decided_by, decided_at)
        target = _ensure_canonical(registry, members[1], proposal, decided_by, decided_at)
        _append_relationship(
            registry,
            {
                "predicate": "locatedAt",
                "from_canonical": source,
                "to_canonical": target,
                "proposal_id": proposal["id"],
                "accepted_by": decided_by,
                "accepted_at": decided_at,
            },
        )
        return {"from_canonical": source, "to_canonical": target, "predicate": "locatedAt"}
    if predicate == "refersTo":
        target = _ensure_canonical(registry, members[1], proposal, decided_by, decided_at)
        _append_relationship(
            registry,
            {
                "predicate": "refersTo",
                "from_source": {
                    "system": members[0]["system"],
                    "local_id": members[0]["local_id"],
                    "file": members[0]["file"],
                },
                "to_canonical": target,
                "proposal_id": proposal["id"],
                "accepted_by": decided_by,
                "accepted_at": decided_at,
            },
        )
        return {"to_canonical": target, "predicate": "refersTo"}
    raise StewardError(f"Unknown relationship {predicate}.")


def _accept_vocabulary(directory: Path, utility: str, proposal: dict, decided_by: str, decided_at: str) -> dict:
    path = directory / "vocabulary.yaml"
    document = _load_yaml(path) or {"utility": utility, "class_maps": [], "field_maps": [], "value_maps": []}
    record = {
        "proposal_id": proposal["id"],
        "accepted_by": decided_by,
        "accepted_at": decided_at,
        "title": proposal["title"],
    }
    if proposal["kind"] == "vocabulary_class":
        record["source"] = proposal.get("source")
        record["class"] = proposal.get("proposed_class")
        document["class_maps"].append(record)
    elif proposal["kind"] == "vocabulary_field":
        record.update(proposal.get("field") or {})
        document["field_maps"].append(record)
    elif proposal["kind"] == "vocabulary_value":
        record.update(proposal.get("field") or {})
        record["mappings"] = proposal.get("value_map") or {}
        document["value_maps"].append(record)
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(document, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return {"vocabulary": proposal["kind"], "proposal_id": proposal["id"]}


def _ensure_canonical(registry, member, proposal, decided_by, decided_at) -> str:
    entry = _find_member(registry, member["system"], member["local_id"])
    if entry:
        return entry["canonical_id"]
    class_name = KIND_CLASS.get(member.get("kind", ""), proposal.get("proposed_class") or "Asset")
    hint = member.get("slug_hint") or proposal.get("slug_hint") or _slugify(member["label"])
    entry = _new_entry(registry, class_name, hint, member["label"], decided_by, decided_at)
    _add_member(entry, member, proposal["id"])
    registry["entries"].append(entry)
    return entry["canonical_id"]


def _new_entry(registry, class_name, slug, label, decided_by, decided_at) -> dict:
    utility = registry["utility"]
    base = f"urn:uo:{utility}:{CLASS_SLUG[class_name]}:{_slugify(slug)}"
    canonical = base
    taken = {entry["canonical_id"] for entry in registry["entries"]}
    suffix = 2
    while canonical in taken:
        canonical = f"{base}-{suffix}"
        suffix += 1
    return {
        "canonical_id": canonical,
        "class": class_name,
        "label": label,
        "label_system": None,
        "minted_by": decided_by,
        "minted_at": decided_at,
        "members": [],
    }


def _add_member(entry: dict, member: dict, proposal_id: str) -> None:
    for existing in entry["members"]:
        if existing["system"] == member["system"] and existing["local_id"] == member["local_id"]:
            if proposal_id not in existing["proposal_ids"]:
                existing["proposal_ids"].append(proposal_id)
            return
    entry["members"].append(
        {
            "system": member["system"],
            "file": member["file"],
            "local_id": member["local_id"],
            "label": member["label"],
            "kind": member.get("kind"),
            "content_hash": member.get("content_hash"),
            "proposal_ids": [proposal_id],
        }
    )


def _refresh_label(entry: dict) -> None:
    best = None
    best_rank = 99
    for member in entry["members"]:
        rank = LABEL_PRIORITY.get(member["system"], 50)
        if rank < best_rank:
            best_rank = rank
            best = member
    if best:
        entry["label"] = best["label"]
        entry["label_system"] = best["system"]


def _preferred_label(members: list[dict]) -> str:
    ranked = sorted(members, key=lambda item: LABEL_PRIORITY.get(item["system"], 50))
    return ranked[0]["label"]


def _slug_for(proposal: dict, members: list[dict]) -> str:
    if proposal.get("slug_hint"):
        return str(proposal["slug_hint"])
    for member in members:
        if member.get("slug_hint"):
            return str(member["slug_hint"])
    return _preferred_label(members)


def _slugify(text: str) -> str:
    cleaned = []
    for char in text.lower():
        cleaned.append(char if char.isalnum() else "-")
    slug = "".join(cleaned)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")[:80] or "item"


def _find_member(registry: dict, system: str, local_id: str) -> dict | None:
    for entry in registry["entries"]:
        for member in entry["members"]:
            if member["system"] == system and member["local_id"] == local_id:
                return entry
    return None


def _retarget(registry: dict, old_id: str, new_id: str) -> None:
    for relationship in registry.get("relationships", []):
        if relationship.get("from_canonical") == old_id:
            relationship["from_canonical"] = new_id
        if relationship.get("to_canonical") == old_id:
            relationship["to_canonical"] = new_id


def _append_relationship(registry: dict, relationship: dict) -> None:
    registry.setdefault("relationships", [])
    registry["relationships"].append(relationship)


def _load_registry(directory: Path, utility: str) -> dict:
    path = directory / "registry.yaml"
    loaded = _load_yaml(path)
    if loaded:
        loaded.setdefault("entries", [])
        loaded.setdefault("relationships", [])
        return loaded
    return {"utility": utility, "entries": [], "relationships": []}


def _write_registry(directory: Path, registry: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "registry.yaml").write_text(
        yaml.safe_dump(registry, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    by_system: dict[str, list[dict]] = {}
    for entry in registry["entries"]:
        for member in entry["members"]:
            by_system.setdefault(member["system"], []).append(
                {
                    "local_id": member["local_id"],
                    "file": member["file"],
                    "label": member["label"],
                    "canonical_id": entry["canonical_id"],
                    "class": entry["class"],
                    "content_hash": member.get("content_hash"),
                    "proposal_ids": member["proposal_ids"],
                }
            )
    for system, mappings in sorted(by_system.items()):
        payload = {"utility": registry["utility"], "system": system, "mappings": mappings}
        (directory / f"{system}.yaml").write_text(
            yaml.safe_dump(payload, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )


def _require_open(document: dict, proposal_id: str) -> dict:
    for proposal in document["proposals"]:
        if proposal["id"] == proposal_id:
            if proposal["status"] != "proposed":
                raise StewardError(
                    f"{proposal_id} is already {proposal['status']}. It was left unchanged."
                )
            return proposal
    raise StewardError(f"No proposal with id {proposal_id}.")


def _load(path: Path) -> dict:
    document = _load_yaml(path)
    if not document or "proposals" not in document:
        raise StewardError(f"{path} is not a proposals file.")
    return document


def _load_yaml(path: Path) -> dict | None:
    if not path.exists():
        return None
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _dump(path: Path, document: dict) -> None:
    path.write_text(yaml.safe_dump(document, sort_keys=False, allow_unicode=True), encoding="utf-8")
