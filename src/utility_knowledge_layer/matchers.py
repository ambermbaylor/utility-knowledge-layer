"""Deterministic string, structure, and field comparisons.

Scores are inputs to a steward. They never write the ontology.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

import yaml

from utility_knowledge_layer.ingest import Record

# Filled by load_matcher_profile(). The committed default is the Brindleglass demo.
TOKEN_MAP: dict[str, str] = {}
CODE_PATTERNS: list[tuple[str, dict[str, str]]] = []
POINT_CODE_RULES: dict[str, list[str]] = {
    "finished_prefixes": [],
    "effluent_prefixes": [],
    "effluent_exact": [],
}

LEGAL_SUFFIXES = {
    "inc",
    "incorporated",
    "co",
    "company",
    "llc",
    "ltd",
    "limited",
    "corp",
    "corporation",
    "distributors",
    "distributor",
    "dist",
    "the",
}
VENDOR_STEM = {"pumps": "pump", "chemicals": "chemical", "chem": "chemical"}
VENDOR_GENERIC = {"pump", "supply", "service", "electric", "chemical", "water", "and"}

STATUS_SUGGESTIONS = {
    "opn": "open",
    "open": "open",
    "in-progress": "in_progress",
    "in progress": "in_progress",
    "comp": "completed",
    "complete": "completed",
    "completed": "completed",
    "hold": "on_hold",
    "on-hold": "on_hold",
    "on hold": "on_hold",
    "cancelled": "cancelled",
    "canceled": "cancelled",
}

ANALYTE_SUGGESTIONS = {
    "trc": "total residual chlorine",
    "total residual chlorine": "total residual chlorine",
}


@dataclass
class Signature:
    type: str | None = None
    context: str | None = None
    index: str | None = None
    header: bool = False
    from_code: bool = False
    normalized: str = ""

    def slug_parts(self) -> str | None:
        if not self.type:
            return None
        parts: list[str] = []
        if self.context:
            parts.append(self.context.replace("_", "-"))
        parts.append(self.type)
        if self.index:
            parts.append(self.index)
        return "-".join(parts)

    def agrees(self, other: "Signature") -> bool:
        return (
            self.type is not None
            and self.type == other.type
            and self.context == other.context
            and self.index == other.index
            and self.header == other.header
        )


def normalize_text(text: str) -> str:
    text = text.lower().replace("#", " ").replace("&", " and ")
    text = re.sub(r"\br\.w\.\b", "raw water", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    tokens: list[str] = []
    for token in text.split():
        mapped = TOKEN_MAP.get(token, token)
        tokens.extend(mapped.split())
    return " ".join(tokens)


def signature_for(record: Record) -> Signature:
    codes = [
        record.local_id,
        record.fields.get("equip_code", ""),
        record.fields.get("gis_id", ""),
        record.fields.get("tag", ""),
    ]
    label_bits = [
        record.label,
        record.fields.get("asset_type", ""),
        record.fields.get("kind", ""),
        record.fields.get("description", ""),
        record.fields.get("related_asset_text", ""),
    ]
    return parse_signature(" ".join(bit for bit in label_bits if bit), codes)


def parse_signature(label: str, codes: list[str]) -> Signature:
    normalized = normalize_text(label)
    parsed = Signature(normalized=normalized)
    _apply_label(parsed, normalized)
    for code in codes:
        if code and _apply_code(parsed, code.strip()):
            parsed.from_code = True
    if "header" in normalized.split() or parsed.header:
        parsed.header = True
    return parsed


def pair_asset_score(left: Signature, right: Signature) -> float | None:
    """Return a confidence, or None when the pair must not be proposed."""
    if left.header or right.header:
        return None
    if not left.type or left.type != right.type:
        return None
    if left.index and right.index and left.index != right.index:
        return None
    if left.context and right.context and left.context != right.context:
        return None
    if not left.index and not right.index and not left.context and not right.context:
        if SequenceMatcher(None, left.normalized, right.normalized).ratio() < 0.9:
            return None
    string_score = SequenceMatcher(None, left.normalized, right.normalized).ratio()
    index_score = 1.0 if left.index and right.index else 0.7
    context_score = 1.0 if left.context and right.context else 0.85
    if left.from_code and right.from_code:
        code_score = 1.0
    elif left.from_code or right.from_code:
        code_score = 0.8
    else:
        code_score = 0.55
    confidence = (
        0.25 * string_score
        + 0.20 * context_score
        + 0.35 * index_score
        + 0.20 * code_score
    )
    return round(min(confidence, 0.99), 4)


def vendor_tokens(name: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower())
    tokens = []
    for token in cleaned.split():
        if token in LEGAL_SUFFIXES:
            continue
        tokens.append(VENDOR_STEM.get(token, token))
    return set(tokens)


def vendor_score(left: set[str], right: set[str]) -> float | None:
    if not left or not right:
        return None
    shared = left & right
    if not (shared - VENDOR_GENERIC):
        return None
    jaccard = len(shared) / len(left | right)
    if jaccard < 0.66:
        return None
    return round(min(0.5 + 0.5 * jaccard, 0.97), 4)


def vendor_slug(names: list[str]) -> str:
    token_sets = [vendor_tokens(name) for name in names if name]
    if not token_sets:
        return "vendor"
    longest = max(token_sets, key=len)
    ordered = sorted(longest - VENDOR_GENERIC) + sorted(longest & VENDOR_GENERIC)
    return "-".join(ordered) or "vendor"


def point_role(record: Record) -> tuple[str | None, str]:
    """Classify a sample point. Name, site, and matrix outrank a misleading code."""
    name = normalize_text(record.fields.get("point_name") or record.label)
    site = normalize_text(record.fields.get("site_name", ""))
    matrix = normalize_text(record.fields.get("matrix", ""))
    code = record.local_id.upper()
    blob = " ".join([name, site, matrix])
    note = ""
    finished_code = any(code.startswith(prefix.upper()) for prefix in POINT_CODE_RULES["finished_prefixes"])
    if "drinking water" in matrix or "finished" in blob or finished_code:
        role = "finished_water"
        if "EFF" in code and "finished" in blob:
            note = (
                f"Point code {record.local_id} looks like an effluent code, but the "
                "name, site, and matrix say finished drinking water. Those fields "
                "were trusted over the code."
            )
        return role, note
    if (
        "outfall" in blob
        or "reclamation" in blob
        or "wastewater" in matrix
        or any(code.startswith(prefix.upper()) for prefix in POINT_CODE_RULES["effluent_prefixes"])
        or code in POINT_CODE_RULES["effluent_exact"]
    ):
        return "wrf_effluent", note
    return None, note


def jaccard_text(left: str, right: str) -> float:
    a = set(normalize_text(left).split())
    b = set(normalize_text(right).split())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _index_token(raw: str) -> str:
    token = raw.lower()
    if token.isdigit():
        return str(int(token))
    return token


def _apply_label(parsed: Signature, normalized: str) -> None:
    tokens = set(normalized.split())
    if "pump" in tokens:
        parsed.type = "pump"
    elif "blower" in tokens:
        parsed.type = "blower"
    elif "meter" in tokens:
        parsed.type = "meter"
    elif "generator" in tokens:
        parsed.type = "generator"
    elif "clarifier" in tokens:
        parsed.type = "clarifier"
    if "header" in tokens:
        parsed.header = True
    if "high" in tokens and "service" in tokens:
        parsed.context = "high_service"
    elif "raw" in tokens and "water" in tokens:
        parsed.context = "raw_water"
    elif "aeration" in tokens or ("air" in tokens and "blower" in tokens):
        parsed.context = "aeration"
    elif "effluent" in tokens:
        parsed.context = "effluent"
    elif "emergency" in tokens or "standby" in tokens:
        parsed.context = "emergency"
    elif "secondary" in tokens and parsed.type == "clarifier":
        parsed.context = "secondary"
    match = re.search(
        r"\b(?:pump|blower|clarifier|meter|generator)\s+(?:number\s+)?(\d+|[a-d])\b",
        normalized,
    )
    if match:
        parsed.index = _index_token(match.group(1))


def load_matcher_profile(path: str | Path | None = None) -> Path:
    """Load equipment abbreviations. Another utility passes its own file.

    The default file is config/matcher-profile.yaml. Set
    UTILITY_KNOWLEDGE_LAYER_MATCHER_PROFILE to use a different file for this process.
    """
    global TOKEN_MAP, CODE_PATTERNS, POINT_CODE_RULES
    if path is None:
        env = os.environ.get("UTILITY_KNOWLEDGE_LAYER_MATCHER_PROFILE")
        if env:
            path = Path(env)
        else:
            from utility_knowledge_layer.paths import repo_root

            path = repo_root() / "config" / "matcher-profile.yaml"
    path = Path(path)
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    TOKEN_MAP = {str(key): str(value) for key, value in document["token_map"].items()}
    patterns: list[tuple[str, dict[str, str]]] = []
    for item in document["code_patterns"]:
        fields = {str(key): str(value) for key, value in item.items() if key != "pattern"}
        patterns.append((str(item["pattern"]), fields))
    CODE_PATTERNS = patterns
    rules = document.get("point_codes") or {}
    POINT_CODE_RULES = {
        "finished_prefixes": [str(item) for item in rules.get("finished_prefixes", [])],
        "effluent_prefixes": [str(item) for item in rules.get("effluent_prefixes", [])],
        "effluent_exact": [str(item).upper() for item in rules.get("effluent_exact", [])],
    }
    return path


def _apply_code(parsed: Signature, code: str) -> bool:
    for pattern, fields in CODE_PATTERNS:
        match = re.match(pattern, code, flags=re.IGNORECASE)
        if not match:
            continue
        parsed.type = fields.get("type", parsed.type)
        parsed.context = fields.get("context", parsed.context)
        if fields.get("header") == "yes":
            parsed.header = True
        if "index" in fields:
            parsed.index = _index_token(fields["index"])
        elif match.groups():
            parsed.index = _index_token(match.group(1))
        return True
    return False


load_matcher_profile()
