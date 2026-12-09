"""0.2 vocabulary, Hearthfen sample, and configurable matcher profile."""

from pathlib import Path

import pytest
import yaml
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDFS

from utility_knowledge_layer.matchers import load_matcher_profile, parse_signature
from utility_knowledge_layer.namespaces import term
from utility_knowledge_layer.paths import repo_root
from utility_knowledge_layer.validate import load_ontology_graph, validate_instances


def test_asset_hierarchy_and_modules_are_additive():
    graph = load_ontology_graph()
    subclass = RDFS.subClassOf
    ontology = URIRef("https://w3id.org/utility-knowledge-layer/")
    assert str(graph.value(ontology, OWL.versionInfo)) == "0.2.0"
    assert (ontology, OWL.versionIRI, URIRef("https://w3id.org/utility-knowledge-layer/0.2.0")) in graph
    expect = {
        "LinearAsset": "Asset",
        "Pipe": "LinearAsset",
        "Main": "Pipe",
        "NetworkSegment": "LinearAsset",
        "Valve": "Asset",
        "Hydrant": "Asset",
        "Manhole": "Asset",
        "Pump": "Asset",
        "Meter": "Asset",
        "NetworkNode": "Asset",
        "Sensor": "Asset",
        "WaterSystemFacility": "Facility",
        "MaximumContaminantLevel": "Limit",
        "Ms4Permit": "Permit",
        "StormwaterOutfall": "Location",
        "BestManagementPractice": "Asset",
        "RecycledWaterUseSite": "Location",
    }
    for child, parent in expect.items():
        assert (URIRef(term(child)), subclass, URIRef(term(parent))) in graph


def test_core_comments_leave_jurisdiction_specific_codes_to_the_profile():
    text = (repo_root() / "ontology" / "utility-core.ttl").read_text(encoding="utf-8")
    for needle in ("ECHO", "eSMR", "E90"):
        assert needle not in text
    blob = "\n".join(path.read_text(encoding="utf-8") for path in (repo_root() / "ontology").rglob("*.ttl"))
    assert "owl:equivalentClass" not in blob
    assert "owl:imports" not in blob


def test_hearthfen_and_sensor_examples_conform():
    for name in ("hearthfen.ttl", "sensor-observation.ttl"):
        graph = Graph()
        graph.parse(repo_root() / "examples" / name, format="turtle")
        conforms, text = validate_instances(graph)
        assert conforms, f"{name}\n{text}"


def test_hearthfen_csvs_exist_and_use_fictional_ids():
    root = repo_root() / "data" / "hearthfen"
    systems = (root / "drinking_water" / "systems.csv").read_text(encoding="utf-8")
    assert "HF-PWS-01" in systems
    assert "CA" not in systems.split("HF-PWS-01")[0]
    pipes = (root / "network" / "pipes.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(pipes) == 2


def test_matcher_profile_is_configurable(tmp_path: Path):
    profile = {
        "token_map": {"xyzq": "quill"},
        "code_patterns": [
            {"pattern": "^ZZ-(\\d+)$", "type": "pump", "context": "fictional"},
        ],
        "point_codes": {
            "finished_prefixes": ["QF-"],
            "effluent_prefixes": [],
            "effluent_exact": [],
        },
    }
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(profile), encoding="utf-8")
    try:
        load_matcher_profile(path)
        parsed = parse_signature("quill pump 3", ["ZZ-3"])
        assert parsed.type == "pump"
        assert parsed.index == "3"
        assert parsed.context == "fictional"
    finally:
        load_matcher_profile()


def test_default_profile_still_reads_brindleglass_codes():
    load_matcher_profile()
    parsed = parse_signature("HS Pump 1 Discharge Flow", ["HSP1_DISCH_FLOW", "P-HS-01"])
    assert parsed.type == "pump" and parsed.index == "1" and parsed.context == "high_service"


@pytest.mark.slow
def test_fifty_thousand_segments_index_quickly(tmp_path: Path):
    import importlib.util
    import time

    script = repo_root() / "tools" / "scale" / "generate_network.py"
    spec = importlib.util.spec_from_file_location("generate_network", script)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)

    dest = tmp_path / "segments.csv"
    started = time.perf_counter()
    module.generate(50_000, dest)
    edges: dict[str, str] = {}
    with dest.open(encoding="utf-8") as handle:
        next(handle)
        for line in handle:
            segment, left, right, _diameter, _material = line.rstrip("\n").split(",")
            edges[segment] = f"{left}>{right}"
    elapsed = time.perf_counter() - started
    assert len(edges) == 50_000
    assert edges["HF-SEG-000000"] == "HF-N-000000>HF-N-000001"
    assert elapsed < 30
