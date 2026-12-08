"""Read a utility export bundle into records. The manifest lists files, not matches."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Table:
    system: str
    file: str
    columns: list[str]
    rows: list[dict[str, str]]
    inferred_class: str | None = None
    id_column: str | None = None
    label_column: str | None = None


@dataclass
class Record:
    system: str
    file: str
    local_id: str
    label: str
    kind: str
    fields: dict[str, str]
    content_hash: str
    pulled_at: str

    @property
    def key(self) -> str:
        return f"{self.system}:{self.local_id}"


@dataclass
class Bundle:
    utility_slug: str
    utility_name: str
    pulled_at: str
    tables: list[Table]
    records: list[Record]
    readings: dict[str, dict[str, str]] = field(default_factory=dict)

    def by_key(self) -> dict[str, Record]:
        return {record.key: record for record in self.records}

    def of_kind(self, kind: str) -> list[Record]:
        return [record for record in self.records if record.kind == kind]


def load_bundle(data_dir: Path) -> Bundle:
    manifest_path = data_dir / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    utility = manifest["utility"]
    pulled_at = str(manifest["snapshot_pulled_at"])
    tables: list[Table] = []
    records: list[Record] = []
    readings: dict[str, dict[str, str]] = {}
    for system in manifest["systems"]:
        system_id = system["id"]
        for spec in system["files"]:
            path = data_dir / spec["path"]
            rows = _read_rows(path, spec["format"], spec.get("records_path"))
            columns = list(rows[0].keys()) if rows else []
            table = Table(
                system=system_id,
                file=spec["path"],
                columns=columns,
                rows=rows,
            )
            table.inferred_class = infer_class(columns)
            table.id_column, table.label_column = identity_columns(table.inferred_class, columns)
            tables.append(table)
            if table.file.endswith("readings.csv"):
                for row in rows:
                    readings[row["tag"]] = row
                continue
            records.extend(
                _records_from_table(table, pulled_at)
            )
    return Bundle(
        utility_slug=utility["slug"],
        utility_name=utility["name"],
        pulled_at=pulled_at,
        tables=tables,
        records=records,
        readings=readings,
    )


def infer_class(columns: list[str]) -> str | None:
    """Guess an ontology class from column names. This is a proposal input, not a merge."""
    cols = {column.lower() for column in columns}
    if "wo_status" in cols or "wo_id" in cols:
        return "WorkOrder"
    if "analyte_code" in cols or "result_id" in cols:
        return "Measurement"
    if "reading_time" in cols and "tag" in cols:
        return "Measurement"
    if "sample_id" in cols and "point_code" in cols:
        return "Sample"
    if "parameter_name" in cols and ("min_value" in cols or "max_value" in cols):
        return "Limit"
    if "permit_id" in cols and "program" in cols:
        return "Permit"
    if "account_no" in cols and "account_name" in cols:
        return "Account"
    if "event_id" in cols and "amount" in cols:
        return "CostEvent"
    if "supplier_no" in cols or "vendor_name" in cols or "supplier_name" in cols:
        return "Vendor"
    if "doc_id" in cols or "related_asset_text" in cols:
        return "Document"
    if "role_id" in cols:
        return "Role"
    if "tag" in cols and "equip_code" in cols:
        return "Asset"
    if "asset_id" in cols or "asset_name" in cols:
        return "Asset"
    if "lon" in cols and "gis_id" in cols:
        return "Facility"
    if "gis_id" in cols and "kind" in cols:
        return "Asset"
    return None


def identity_columns(inferred: str | None, columns: list[str]) -> tuple[str | None, str | None]:
    present = {column.lower(): column for column in columns}
    id_preferences = {
        "WorkOrder": ["wo_id"],
        "Measurement": ["result_id", "tag"],
        "Sample": ["sample_id"],
        "Limit": ["limit_id"],
        "Permit": ["permit_id"],
        "Account": ["account_no"],
        "CostEvent": ["event_id"],
        "Vendor": ["vendor_id", "supplier_no"],
        "Document": ["doc_id"],
        "Role": ["role_id"],
        "Asset": ["asset_id", "tag", "gis_id"],
        "Facility": ["gis_id"],
    }
    label_preferences = {
        "WorkOrder": ["summary"],
        "Measurement": ["analyte_name", "tag"],
        "Sample": ["point_name"],
        "Limit": ["parameter_name"],
        "Permit": ["title"],
        "Account": ["account_name"],
        "CostEvent": ["description"],
        "Vendor": ["vendor_name", "supplier_name"],
        "Document": ["title"],
        "Role": ["role_title"],
        "Asset": ["asset_name", "description", "name"],
        "Facility": ["name"],
    }
    id_column = _first_present(present, id_preferences.get(inferred or "", []))
    label_column = _first_present(present, label_preferences.get(inferred or "", []))
    return id_column, label_column


def content_hash(system: str, file: str, local_id: str, fields: dict[str, str]) -> str:
    payload = {
        "system": system,
        "file": file,
        "local_id": local_id,
        "fields": fields,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _records_from_table(table: Table, pulled_at: str) -> list[Record]:
    kind = _kind_for_class(table.inferred_class)
    records: list[Record] = []
    seen_points: set[str] = set()
    for row in table.rows:
        if not table.id_column:
            continue
        local_id = row.get(table.id_column, "").strip()
        if not local_id:
            continue
        label = row.get(table.label_column or "", "").strip() or local_id
        records.append(
            _make_record(table.system, table.file, local_id, label, kind, row, pulled_at)
        )
        point_code = row.get("point_code", "").strip()
        if point_code and point_code not in seen_points and kind in {"sample", "limit"}:
            seen_points.add(point_code)
            point_label = row.get("point_name") or row.get("point_description") or point_code
            point_fields = {
                "point_code": point_code,
                "point_name": point_label,
                "site_name": row.get("site_name", ""),
                "matrix": row.get("matrix", ""),
                "derived_from": local_id,
            }
            records.append(
                _make_record(
                    table.system,
                    table.file,
                    point_code,
                    point_label,
                    "sample_point",
                    point_fields,
                    pulled_at,
                )
            )
    return records


def _make_record(
    system: str,
    file: str,
    local_id: str,
    label: str,
    kind: str,
    fields: dict[str, str],
    pulled_at: str,
) -> Record:
    clean = {key: "" if value is None else str(value) for key, value in fields.items()}
    return Record(
        system=system,
        file=file,
        local_id=local_id,
        label=label,
        kind=kind,
        fields=clean,
        content_hash=content_hash(system, file, local_id, clean),
        pulled_at=pulled_at,
    )


def _kind_for_class(inferred: str | None) -> str:
    return {
        "WorkOrder": "work_order",
        "Measurement": "measurement",
        "Sample": "sample",
        "Limit": "limit",
        "Permit": "permit",
        "Account": "account",
        "CostEvent": "cost_event",
        "Vendor": "vendor",
        "Document": "document",
        "Role": "role",
        "Asset": "asset",
        "Facility": "facility",
    }.get(inferred or "", "record")


def _first_present(present: dict[str, str], names: list[str]) -> str | None:
    for name in names:
        if name in present:
            return present[name]
    return None


def _read_rows(path: Path, fmt: str, records_path: str | None) -> list[dict[str, str]]:
    if fmt == "csv":
        with path.open(newline="", encoding="utf-8") as handle:
            return [
                {key: (value or "").strip() for key, value in row.items()}
                for row in csv.DictReader(handle)
            ]
    if fmt == "json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        raw_rows = payload[records_path] if records_path else payload
        rows = []
        for item in raw_rows:
            rows.append({key: "" if value is None else str(value) for key, value in item.items()})
        return rows
    raise ValueError(f"Unsupported format {fmt} for {path}")
