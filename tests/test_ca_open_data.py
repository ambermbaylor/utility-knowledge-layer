import json
from pathlib import Path

import pytest

from utility_knowledge_layer.ca_sample import (
    discover,
    generate_synthetic,
    gold_planted,
    gold_real,
    load_real,
    parameter_policy,
    precision_recall,
    questions,
    sample_available,
    sample_dir,
)
from utility_knowledge_layer.paths import repo_root

requires_sample = pytest.mark.skipif(
    not sample_available(),
    reason="California sample is fetched live and is not in the repository",
)


@requires_sample
def test_real_and_planted_quirks_score_exactly(tmp_path):
    real = load_real()
    synthetic = generate_synthetic(tmp_path / "synthetic")
    found = discover(real, synthetic)
    real_score = precision_recall(found["real"], gold_real(real))
    planted_score = precision_recall(found["planted"], gold_planted(synthetic))
    assert real_score["precision"] == 1.0
    assert real_score["recall"] == 1.0
    assert real_score["gold"] >= 40
    assert planted_score["precision"] == 1.0
    assert planted_score["recall"] == 1.0
    accept, reject = parameter_policy(found["parameters"])
    accepted_pairs = {(item["left"], item["right"]) for item in accept}
    assert ("Biochemical Oxygen Demand (BOD) (5-day @ 20 Deg. C)", "Chemical Oxygen Demand") not in accepted_pairs
    assert not any(item["right"] == "Chemical Oxygen Demand" or item["left"] == "Chemical Oxygen Demand" for item in accept)
    for needle in ("Chemical Oxygen Demand", "Total Coliform", "UV Dose"):
        matched = [item for item in reject if needle in item["title"]]
        assert matched
        assert all(item["confidence"] < 0.8 for item in matched)
    assert any("nitrate" in item["title"].lower() for item in accept)


@requires_sample
def test_questions_mark_real_and_synthetic_and_cite(tmp_path):
    real = load_real()
    synthetic = generate_synthetic(tmp_path / "synthetic")
    answered = questions(real, synthetic)
    assert len(answered) == 5
    blob = "\n".join(line for item in answered for line in item["lines"])
    assert "REAL" in blob and "SYNTHETIC" in blob
    assert "15" in blob and "PA-NPDES" in blob
    assert "EFF-001" in blob
    assert "ND" in blob
    origins = {citation["origin"] for item in answered for citation in item["citations"]}
    assert origins == {"REAL", "SYNTHETIC"}
    assert all(citation["local_id"] for item in answered for citation in item["citations"])


@requires_sample
def test_default_sample_uses_pseudonyms_and_keeps_pdfs_out():
    root = sample_dir()
    assert not list(root.rglob("*.pdf"))
    assert not list(root.rglob("*.png"))
    trains = json.loads((root / "permits" / "trains" / "pa.json").read_text(encoding="utf-8"))
    assert trains["npdes"] == "PA-NPDES"
    assert trains["short"] == "PA"
    assert trains["site"] == "California Plant A"


def test_demo_does_not_call_the_network_fetch():
    demo = (repo_root() / "src" / "utility_knowledge_layer" / "demo.py").read_text(encoding="utf-8")
    assert "fetch_ca" not in demo
    assert "echodata.epa.gov" not in demo
    assert "data.ca.gov" not in demo
