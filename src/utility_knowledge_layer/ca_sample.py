# SPDX-License-Identifier: Apache-2.0
"""California open-data sample: load, discover, score, and cite.

The eSMR rows, permit register, and ECHO chart are public records a user fetches
live. They are not committed. CMMS, finance, and work orders are synthetic and
generated with seed 20261205. This module does not call the network.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import importlib.util
import json
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from utility_knowledge_layer.paths import repo_root

SEED = 20261205
PULLED = "2026-12-05T00:00:00Z"
PLANTS = ("pa", "pb", "pc")
GENERIC_TOKENS = {
    "total",
    "as",
    "the",
    "of",
    "and",
    "day",
    "water",
    "general",
    "method",
    "percent",
    "removal",
    "deg",
    "oxygen",
    "demand",
    "nitrogen",
    "solids",
    "c",
}


def sample_dir() -> Path:
    return repo_root() / "data" / "ca-open-data"


def sample_available() -> bool:
    """True when a local fetch is on disk. The public tree does not include one."""
    root = sample_dir()
    return (root / "esmr").is_dir() and (root / "permits" / "trains").is_dir()


def _open(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open(encoding="utf-8", newline="")


def read_csv(path: Path) -> list[dict[str, str]]:
    with _open(path) as handle:
        return list(csv.DictReader(handle))


def file_hash(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def load_trains() -> dict[str, dict]:
    trains = {}
    for path in sorted((sample_dir() / "permits" / "trains").glob("*.json")):
        trains[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return trains


def load_real() -> dict:
    root = sample_dir()
    esmr = read_csv(root / "esmr" / "esmr_3fac_2024_effluent.csv.gz")
    echo = []
    echo_files = []
    for path in sorted((root / "echo").glob("echo_*.csv.gz")):
        echo_files.append(path)
        for row in read_csv(path):
            row["_file"] = path.name
            echo.append(row)
    return {
        "esmr": esmr,
        "esmr_path": root / "esmr" / "esmr_3fac_2024_effluent.csv.gz",
        "echo": echo,
        "echo_files": echo_files,
        "permits": read_csv(root / "permits" / "permits_3fac.csv"),
        "permits_path": root / "permits" / "permits_3fac.csv",
        "monitoring": read_csv(root / "reference" / "monitoring_match.csv"),
        "features": read_csv(root / "reference" / "echo_feature_match.csv"),
        "labels": read_csv(root / "reference" / "adversarial_parameter_labels.csv"),
        "trains": load_trains(),
        "key": json.loads((root / "reference" / "real_quirks_key.json").read_text(encoding="utf-8")),
    }


def generate_synthetic(out: Path, seed: int = SEED) -> dict[str, dict]:
    """Run the stdlib generator. Output is synthetic and not committed."""
    script = repo_root() / "tools" / "ca_open_data" / "generate_cmms.py"
    spec = importlib.util.spec_from_file_location("ca_generate_cmms", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    produced = {}
    for plant in PLANTS:
        train_path = sample_dir() / "permits" / "trains" / f"{plant}.json"
        train = json.loads(train_path.read_text(encoding="utf-8"))
        assets, work_orders, links, quirks = module.generate(train, seed, "2023-01-01", "2025-12-31")
        plant_out = out / plant
        args = argparse_namespace(train_path)
        module.write(str(plant_out), train, seed, assets, work_orders, links, quirks, args)
        _write_finance(plant_out, assets, work_orders)
        produced[plant] = {
            "train": train,
            "assets": read_csv(plant_out / "SYNTHETIC_assets.csv"),
            "work_orders": read_csv(plant_out / "SYNTHETIC_work_orders.csv"),
            "links": read_csv(plant_out / "SYNTHETIC_asset_monitoring_links.csv"),
            "finance": read_csv(plant_out / "SYNTHETIC_finance.csv"),
            "quirks": json.loads((plant_out / "SYNTHETIC_quirks_answer_key.json").read_text(encoding="utf-8"))["quirks"],
            "dir": plant_out,
        }
    return produced


def argparse_namespace(train_path: Path):
    class Args:
        train = str(train_path)
        start = "2023-01-01"
        end = "2025-12-31"

    return Args()


def _write_finance(out: Path, assets: list[dict], work_orders: list[dict]) -> None:
    by_id = {asset["asset_id"]: asset for asset in assets}
    path = out / "SYNTHETIC_finance.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            ["synthetic", "event_id", "vendor_name", "account", "amount", "wo_id", "note"],
        )
        writer.writeheader()
        for order in work_orders:
            amount = float(order["parts_cost"]) + float(order["contractor_cost"])
            if amount <= 0:
                continue
            asset = by_id.get(order["asset_id"], {})
            vendor = asset.get("make") or "SYNTHETIC-UNSPECIFIED"
            writer.writerow(
                {
                    "synthetic": "SYNTHETIC",
                    "event_id": "SYN-INV-" + order["wo_id"],
                    "vendor_name": vendor,
                    "account": "SYN-5200",
                    "amount": f"{amount:.2f}",
                    "wo_id": order["wo_id"],
                    "note": "SYNTHETIC cost rolled from the generated work order. Not a real invoice.",
                }
            )


def discover(real: dict, synthetic: dict[str, dict]) -> dict[str, set[tuple[str, str]]]:
    return {
        "real": discover_real(real),
        "planted": discover_planted(synthetic),
        "parameters": discover_parameters(real),
        "finance_vendors": discover_finance(synthetic),
    }


def discover_real(real: dict) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    by_code: dict[str, set[str]] = defaultdict(set)
    for row in real["esmr"]:
        by_code[row["location"]].add(row["facility_place_id"])
    for code, places in by_code.items():
        if len(places) > 1:
            found.add(("location_code_collision", code))

    esmr_codes = {
        plant: {row["location"] for row in real["esmr"] if row["facility_place_id"] == train["ciwqs_place_id"]}
        for plant, train in real["trains"].items()
    }
    for plant, train in real["trains"].items():
        permit_codes = {item["code"] for item in train["monitoring"] if item.get("code")}
        present = esmr_codes[plant]
        for code in permit_codes:
            base = code[:-1]
            if code[-1:].isalpha() and base in present and code not in present:
                found.add(("code_split", f"{plant}:{base}"))
    index_codes: dict[str, set[str]] = defaultdict(set)
    for row in real["monitoring"]:
        if row.get("esmr_code"):
            index_codes[row["plant"]].add(row["esmr_code"])
    for plant, train in real["trains"].items():
        permit_codes = {item["code"] for item in train["monitoring"] if item.get("code")}
        for code in index_codes.get(plant, ()):
            if code in permit_codes:
                continue
            if any(permit.startswith(code) and len(permit) > len(code) for permit in permit_codes):
                continue
            found.add(("esmr_only_location", f"{plant}:{code}"))

    grouped: dict[str, list[tuple[str, set[str]]]] = defaultdict(list)
    for row in real["features"]:
        grouped[row["npdes"]].append((row["echo_feature"], set(filter(None, row["permit_codes_by_rule"].split("|")))))
    for npdes, features in grouped.items():
        for index, (left, left_codes) in enumerate(features):
            for right, right_codes in features[index + 1 :]:
                if left_codes & right_codes:
                    pair = "=".join(sorted((left, right)))
                    found.add(("outfall_rename", f"{npdes}:{pair}"))

    names: dict[str, set[str]] = defaultdict(set)
    for row in real["esmr"]:
        names[row["facility_place_id"]].add(_norm(row["facility_name"]))
    for row in real["permits"]:
        if row.get("facility_id"):
            names[row["facility_id"]].add(_norm(row["facility_name"]))
    for train in real["trains"].values():
        names[str(train["ciwqs_place_id"])].add(_norm(train["site"]))
    for place, labels in names.items():
        if len(labels) > 1:
            found.add(("facility_name_variant", place))

    nd = [row for row in real["esmr"] if row["qualifier"] == "ND"]
    less = [row for row in real["esmr"] if row["qualifier"] == "<"]
    if nd and all(not row["result"].strip() for row in nd):
        found.add(("qualifier", "ND"))
    if less and all(row["result"].strip() for row in less):
        found.add(("qualifier", "<"))

    for parameter, units in _units_by_parameter(real["esmr"]).items():
        if len(units) > 1:
            found.add(("parameter_unit_variants", parameter))
    return found


def discover_parameters(real: dict) -> list[dict]:
    esmr_names = sorted({row["parameter"] for row in real["esmr"]})
    echo_names = sorted({row["parameter_desc"] for row in real["echo"]})
    for label in real["labels"]:
        if label["side"] == "echo":
            echo_names.append(label["label"])
    proposals = []
    for left in esmr_names:
        for right in echo_names:
            kind, confidence, detail = _parameter_score(left, right)
            if kind is None:
                continue
            proposals.append(
                {
                    "kind": kind,
                    "confidence": confidence,
                    "left": left,
                    "right": right,
                    "title": f"{left} ~ {right}",
                    "detail": detail,
                    "confusable": kind == "possible_parameter_link",
                }
            )
    return proposals


def discover_planted(synthetic: dict[str, dict]) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for plant, bundle in synthetic.items():
        assets = bundle["assets"]
        by_id = {row["asset_id"]: row for row in assets}
        ids = set(by_id)
        for asset in assets:
            if asset.get("alt_name", "").strip():
                found.add(("name_variant", asset["asset_id"]))
            if asset["asset_id"].endswith("-DUP"):
                found.add(("duplicate_asset", asset["asset_id"]))
            if "@" in asset["asset_name"] and not asset.get("monitoring_point", "").strip():
                found.add(("asset_without_monitoring_point", asset["asset_id"]))
        variant_count = 0
        for order in bundle["work_orders"]:
            asset = by_id.get(order["asset_id"])
            if order["asset_id"] not in ids:
                found.add(("dangling_work_order", order["wo_id"]))
            if asset and order["asset_ref_text"].strip() and order["asset_ref_text"] != asset["asset_name"]:
                variant_count += 1
            if order["closed"] and order["opened"] and order["closed"] < order["opened"]:
                found.add(("closed_before_opened", order["wo_id"]))
            parts = float(order["labor_cost"]) + float(order["parts_cost"]) + float(order["contractor_cost"])
            if abs(parts - float(order["total_cost"])) > 0.02:
                found.add(("total_cost_not_sum_of_components", order["wo_id"]))
            if asset and asset.get("retire_year") and order["opened"][:4] > asset["retire_year"]:
                found.add(("work_order_after_asset_retired", order["wo_id"]))
        found.add(("work_order_name_variant_count", f"{plant}:{variant_count}"))
        served = {row["permit_code"] for row in bundle["links"]}
        for point in bundle["train"]["monitoring"]:
            code = point.get("code") or ""
            if code and code not in served:
                found.add(("permit_location_without_asset", f"{plant}:{code}"))
    return found


def discover_finance(synthetic: dict[str, dict]) -> set[str]:
    vendors = set()
    for bundle in synthetic.values():
        for row in bundle["finance"]:
            if row["vendor_name"].startswith("Make-"):
                vendors.add(row["vendor_name"])
    return vendors


def gold_real(real: dict) -> set[tuple[str, str]]:
    key = real["key"]
    found = set()
    for code in key["location_code_collision"]:
        found.add(("location_code_collision", code))
    for item in key["code_split"]:
        found.add(("code_split", item))
    for item in key["esmr_only_location"]:
        found.add(("esmr_only_location", item))
    for item in key["outfall_rename"]:
        found.add(("outfall_rename", item))
    for item in key["facility_name_variant"]:
        found.add(("facility_name_variant", item))
    for item in key["qualifier"]:
        found.add(("qualifier", item))
    for parameter, units in _units_by_parameter(real["esmr"]).items():
        if len(units) > 1:
            found.add(("parameter_unit_variants", parameter))
    return found


def gold_planted(synthetic: dict[str, dict]) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for plant, bundle in synthetic.items():
        for quirk in bundle["quirks"]:
            kind = quirk["type"]
            if kind == "name_variant":
                found.add(("name_variant", quirk["asset_id"]))
            elif kind == "duplicate_asset":
                found.add(("duplicate_asset", quirk["asset_id"]))
            elif kind == "dangling_work_order":
                found.add(("dangling_work_order", quirk["wo_id"]))
            elif kind == "closed_before_opened":
                found.add(("closed_before_opened", quirk["wo_id"]))
            elif kind == "total_cost_not_sum_of_components":
                found.add(("total_cost_not_sum_of_components", quirk["wo_id"]))
            elif kind == "work_order_after_asset_retired":
                found.add(("work_order_after_asset_retired", quirk["wo_id"]))
            elif kind == "permit_location_without_asset":
                found.add(("permit_location_without_asset", f"{plant}:{quirk['permit_code']}"))
            elif kind == "asset_without_monitoring_point":
                found.add(("asset_without_monitoring_point", quirk["asset_id"]))
            elif kind == "work_order_name_variants":
                found.add(("work_order_name_variant_count", f"{plant}:{quirk['count']}"))
    return found


def precision_recall(predicted: set[tuple[str, str]], gold: set[tuple[str, str]]) -> dict[str, float | int]:
    hit = predicted & gold
    precision = len(hit) / len(predicted) if predicted else 1.0
    recall = len(hit) / len(gold) if gold else 1.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "hit": len(hit),
        "predicted": len(predicted),
        "gold": len(gold),
        "missed": sorted(f"{kind}:{key}" for kind, key in gold - predicted),
        "extra": sorted(f"{kind}:{key}" for kind, key in predicted - gold),
    }


def parameter_policy(proposals: list[dict]) -> tuple[list[dict], list[dict]]:
    """Auto-accept only high-confidence links that are not confusable pairs."""
    accept, reject = [], []
    for proposal in proposals:
        if proposal["kind"] == "parameter_link" and proposal["confidence"] >= 0.85 and not proposal["confusable"]:
            accept.append(proposal)
        elif proposal["confusable"] or proposal["kind"] == "possible_parameter_link":
            reject.append(proposal)
    return accept, reject


def questions(real: dict, synthetic: dict[str, dict]) -> list[dict]:
    esmr_hash = file_hash(real["esmr_path"])
    echo_hashes = {path.name: file_hash(path) for path in real["echo_files"]}
    return [
        _q_slo_nitrate(real, synthetic, echo_hashes),
        _q_sam_bod(real, synthetic, echo_hashes),
        _q_eff001(real, esmr_hash),
        _q_qualifiers(real, esmr_hash),
        _q_bod_units(real, esmr_hash),
    ]


def run_demo_section(say, check, out: Path) -> dict:
    say("")
    say("6. California open data (offline committed extract; plant names are pseudonyms)")
    say("   eSMR, the permit register, and the 2024 ECHO chart are public records with identities replaced.")
    say("   CMMS, finance, and work orders are SYNTHETIC, seed 20261205.")
    real = load_real()
    synthetic = generate_synthetic(out / "ca-synthetic")
    found = discover(real, synthetic)
    real_score = precision_recall(found["real"], gold_real(real))
    planted_score = precision_recall(found["planted"], gold_planted(synthetic))
    accept, reject = parameter_policy(found["parameters"])
    say(
        f"   Real quirks precision {real_score['precision']:.2f} recall {real_score['recall']:.2f} "
        f"({real_score['hit']}/{real_score['predicted']} predicted, {real_score['gold']} expected)"
    )
    say(
        f"   Planted CMMS precision {planted_score['precision']:.2f} recall {planted_score['recall']:.2f} "
        f"({planted_score['hit']}/{planted_score['predicted']} predicted, {planted_score['gold']} expected)"
    )
    say(f"   Parameter links auto-accepted {len(accept)}; confusable pairs left unaccepted {len(reject)}")
    say(f"   Synthetic finance vendor names: {', '.join(sorted(found['finance_vendors']))}")
    check(real_score["recall"] == 1.0 and real_score["precision"] == 1.0, "real quirk score is not exact")
    check(planted_score["recall"] == 1.0 and planted_score["precision"] == 1.0, "planted quirk score is not exact")
    for needle in ("Biochemical Oxygen Demand", "Total Coliform", "UV Dose"):
        matched = [item for item in reject if needle in item["title"]]
        check(bool(matched) and all(item["confidence"] < 0.8 for item in matched), f"{needle} was not a rejected fuzzy pair")
    say("")
    say("7. California questions")
    rendered = []
    for item in questions(real, synthetic):
        say("")
        say(f"Q. {item['question']}")
        for line in item["lines"]:
            say(line)
        say("Citations:")
        for citation in item["citations"]:
            say(
                f"- {citation['origin']} {citation['system']}:{citation['local_id']} "
                f"{citation['file']} pulled {citation['pulled_at']} {citation['content_hash']}"
            )
        rendered.append(item)
    check(any("15" in line and "REAL" in line for item in rendered for line in item["lines"]), "Plant A nitrate exceedance missing")
    check(any("SYNTHETIC" in line for item in rendered for line in item["lines"]), "synthetic boundary was not marked")
    return {"real": real_score, "planted": planted_score, "accept": len(accept), "reject": len(reject)}


def _q_slo_nitrate(real, synthetic, echo_hashes) -> dict:
    rows = [
        row
        for row in real["echo"]
        if row["npdes_id"] == "PA-NPDES"
        and "nitrate" in row["parameter_desc"].lower()
        and _positive(row.get("exceedence_pct"))
    ]
    lines = [
        "REAL ECHO DMR, California Plant A (PA-NPDES) outfall 001, nitrate monthly average over the recorded limit.",
        "The percent and violation code are copied from ECHO. This is not a new compliance finding.",
    ]
    citations = []
    for row in rows:
        lines.append(
            f"- REAL {row['monitoring_period_end_date']}: reported {row['dmr_value_nmbr']} {row['dmr_unit_desc']} "
            f"vs limit {row['limit_value_nmbr']} {row['limit_unit_desc']} ({row['statistical_base_short_desc']}), "
            f"{row['exceedence_pct']}% {row['violation_code']}"
        )
        citations.append(_cite("REAL", "echo", row["dmr_value_id"], row["_file"], echo_hashes[row["_file"]]))
    asset = _synthetic_asset(synthetic["pa"], "EFF-001")
    lines.append(
        "SYNTHETIC boundary: the generator's effluent instrument is not a real work order and was not opened because of these DMR rows."
    )
    if asset:
        lines.append(f"- SYNTHETIC asset {asset['asset_id']} {asset['asset_name']} (seed {SEED})")
        citations.append(_cite("SYNTHETIC", "cmms", asset["asset_id"], "generated SYNTHETIC_assets.csv", "generated-at-runtime"))
    return {"question": "Which 2024 ECHO nitrate exceedances are on California Plant A outfall 001, and which synthetic asset sits on that monitoring point?", "lines": lines, "citations": citations}


def _q_sam_bod(real, synthetic, echo_hashes) -> dict:
    rows = [
        row
        for row in real["echo"]
        if row["npdes_id"] == "PB-NPDES" and row.get("violation_code") == "E90" and "BOD" in row["parameter_desc"]
    ]
    lines = ["REAL ECHO DMR, California Plant B (PB-NPDES). BOD value and limit are the public chart, not a recomputed exceedance."]
    citations = []
    for row in rows:
        lines.append(
            f"- REAL {row['monitoring_period_end_date']}: {row['parameter_desc']} {row['dmr_value_nmbr']} vs {row['limit_value_nmbr']} {row['limit_unit_desc']} {row['violation_code']}"
        )
        citations.append(_cite("REAL", "echo", row["dmr_value_id"], row["_file"], echo_hashes[row["_file"]]))
    basin = next(
        (
            asset
            for asset in synthetic["pb"]["assets"]
            if asset["level"] == "3" and "Aeration Basin" in asset["asset_name"]
        ),
        None,
    )
    lines.append(
        "SYNTHETIC boundary: the aeration basin and its generated work order are not a real repair and were not opened because of this DMR row."
    )
    if basin:
        lines.append(f"- SYNTHETIC treatment unit {basin['asset_id']} {basin['asset_name']} (seed {SEED})")
        citations.append(_cite("SYNTHETIC", "cmms", basin["asset_id"], "generated SYNTHETIC_assets.csv", "generated-at-runtime"))
        order = next((row for row in synthetic["pb"]["work_orders"] if row["asset_id"] == basin["asset_id"]), None)
        if order:
            lines.append(f"- SYNTHETIC work order {order['wo_id']} on that unit: {order['description']}")
            citations.append(_cite("SYNTHETIC", "cmms", order["wo_id"], "generated SYNTHETIC_work_orders.csv", "generated-at-runtime"))
    return {"question": "What BOD exceedance did ECHO record for California Plant B in 2024, and which synthetic treatment unit sits beside it?", "lines": lines, "citations": citations}


def _q_eff001(real, esmr_hash) -> dict:
    places = {}
    for row in real["esmr"]:
        if row["location"] == "EFF-001":
            places.setdefault(row["facility_place_id"], row["facility_name"])
    lines = ["REAL eSMR. The code EFF-001 is not one place. Each facility_place_id below is a different plant."]
    citations = []
    for place, name in sorted(places.items()):
        sample = next(row for row in real["esmr"] if row["location"] == "EFF-001" and row["facility_place_id"] == place)
        lines.append(f"- REAL {name}: place {place}, location_place_id {sample['location_place_id']}")
        citations.append(_cite("REAL", "esmr", sample["smr_document_id"], real["esmr_path"].name, esmr_hash))
    return {"question": "Where does EFF-001 actually point in the 2024 effluent extract?", "lines": lines, "citations": citations}


def _q_qualifiers(real, esmr_hash) -> dict:
    nd = sum(1 for row in real["esmr"] if row["qualifier"] == "ND")
    less = sum(1 for row in real["esmr"] if row["qualifier"] == "<")
    lines = [
        f"REAL eSMR qualifiers in the effluent extract: ND rows {nd} (result empty), less-than rows {less} (result holds the threshold).",
        "A less-than result is not the same kind of number as a detected result.",
    ]
    sample = next(row for row in real["esmr"] if row["qualifier"] == "ND")
    return {
        "question": "How do ND and less-than rows differ in the eSMR extract?",
        "lines": lines,
        "citations": [_cite("REAL", "esmr", sample["smr_document_id"], real["esmr_path"].name, esmr_hash)],
    }


def _q_bod_units(real, esmr_hash) -> dict:
    rows = [row for row in real["esmr"] if row["parameter"].startswith("Biochemical Oxygen Demand")]
    units = sorted({row["units"] for row in rows})
    lines = [
        "REAL eSMR. Biochemical oxygen demand is reported in more than one unit in this extract: " + ", ".join(units) + ".",
        "The rows are not interchangeable. A load in lb/day is not a concentration in mg/L.",
    ]
    citations = []
    for unit in units:
        sample = next(row for row in rows if row["units"] == unit)
        lines.append(
            f"- REAL {sample['facility_name']} {sample['sampling_date']} {sample['result'] or sample['qualifier']} {unit}"
        )
        citations.append(_cite("REAL", "esmr", sample["smr_document_id"], real["esmr_path"].name, esmr_hash))
    return {"question": "Which units does the extract use for biochemical oxygen demand?", "lines": lines, "citations": citations}


def _synthetic_asset(bundle: dict, code_prefix: str) -> dict | None:
    for row in bundle["links"]:
        if row["permit_code"].startswith(code_prefix):
            for asset in bundle["assets"]:
                if asset["asset_id"] == row["asset_id"]:
                    return asset
    return None


def _cite(origin: str, system: str, local_id: str, file: str, content_hash: str) -> dict[str, str]:
    return {
        "origin": origin,
        "system": system,
        "local_id": local_id,
        "file": file,
        "pulled_at": PULLED if origin == "REAL" else "generated",
        "content_hash": content_hash,
    }


def _units_by_parameter(rows: list[dict]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        if row.get("units"):
            found[row["parameter"]].add(row["units"])
    return found


def _parameter_score(left: str, right: str) -> tuple[str | None, float, str]:
    if _norm(left) == _norm(right):
        return "parameter_link", 0.95, "Labels match after case and spacing are folded."
    if _confusable(left, right):
        return (
            "possible_parameter_link",
            0.5,
            "The names are a known near-miss (BOD/COD, coliform/color, or UV dose/dinoseb). Queued, not merged.",
        )
    shared = _distinctive(left) & _distinctive(right)
    if shared:
        return "parameter_link", 0.9, "Shared distinctive token: " + ", ".join(sorted(shared))
    ratio = SequenceMatcher(None, _norm(left), _norm(right)).ratio()
    if ratio >= 0.72:
        return "possible_parameter_link", round(min(ratio, 0.7), 4), f"String similarity {ratio:.2f} without a shared distinctive token."
    return None, 0.0, ""


def _is_bod(text: str) -> bool:
    lowered = text.lower()
    return "biochemical oxygen demand" in lowered or re.search(r"\bbod\b", lowered) is not None


def _is_cod(text: str) -> bool:
    lowered = text.lower()
    if "biochemical" in lowered:
        return False
    return "chemical oxygen demand" in lowered or re.search(r"(?<![a-z])cod\b", lowered) is not None


def _confusable(left: str, right: str) -> bool:
    pair = f"{left} {right}".lower()
    bod_cod = (_is_bod(left) and _is_cod(right)) or (_is_cod(left) and _is_bod(right))
    coliform_color = ("coliform" in left.lower() and "color" in right.lower() and "coliform" not in right.lower()) or (
        "coliform" in right.lower() and "color" in left.lower() and "coliform" not in left.lower()
    )
    uv = ("uv dose" in pair or "ultraviolet" in pair) and "dinoseb" in pair
    return bool(bod_cod or coliform_color or uv)


def _distinctive(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]+", _norm(text)))
    keep = {"bod", "cod", "tss", "ph"}
    return {token for token in tokens if token not in GENERIC_TOKENS and (len(token) >= 4 or token in keep)}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _positive(value: str) -> bool:
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False
