import pytest

from utility_knowledge_layer.discovery import discover
from utility_knowledge_layer.matchers import parse_signature, vendor_score, vendor_tokens
from utility_knowledge_layer.paths import ontology_digest


def _clusters(proposals, kinds, threshold=0.8):
    parent: dict[str, str] = {}

    def find(key: str) -> str:
        parent.setdefault(key, key)
        if parent[key] != key:
            parent[key] = find(parent[key])
        return parent[key]

    def union(left: str, right: str) -> None:
        parent[find(right)] = find(left)

    for proposal in proposals:
        if proposal["kind"] not in kinds or proposal["confidence"] < threshold or proposal.get("ambiguous"):
            continue
        members = [f"{item['system']}:{item['local_id']}" for item in proposal["members"]]
        for member in members[1:]:
            union(members[0], member)
    return find


def test_equipment_signatures_keep_pump_index_and_header():
    pump_2 = parse_signature("High Service Pump #2", ["AST-10442"])
    pump_1 = parse_signature("HS Pump 1 Discharge Flow", ["HSP1_DISCH_FLOW", "P-HS-01"])
    header = parse_signature("High Service Pump Header Pressure", ["HSP_HDR_PRESS", "P-HS-HDR"])
    assert pump_2.type == "pump" and pump_2.index == "2" and not pump_2.header
    assert pump_1.index == "1"
    assert header.header and header.index is None


def test_ferret_does_not_score_as_fennel():
    assert vendor_score(vendor_tokens("Fennel Pump Supply"), vendor_tokens("Ferret Pump Service")) is None


def test_discovery_finds_cross_system_assets_vendors_and_gaps(data_dir):
    before = ontology_digest()
    document = discover(data_dir, llm=False)
    proposals = document["proposals"]
    assert document["llm"] is False
    find = _clusters(proposals, {"entity_link"})
    assert find("cmms:AST-10442") == find("gis:PUMP_HS_2") == find("scada:HSP2_DISCH_FLOW")
    assert find("cmms:AST-10441") == find("gis:PUMP_HS_1") == find("scada:HSP1_DISCH_FLOW")
    assert find("cmms:AST-10442") != find("cmms:AST-10441")
    assert find("cmms:AST-2201") == find("gis:RW_PUMP_A") == find("scada:RWP_A_RUN")
    assert find("cmms:AST-5510") == find("gis:AB-1") == find("scada:BLWR1_AIR_FLOW")
    assert find("cmms:AST-3300") == find("gis:MTR_EFF_FLOW") == find("scada:EFF_FLOW_MGD")
    assert find("scada:GEN1_KW") == find("gis:GEN_BLDG_1")
    vendors = _clusters(proposals, {"duplicate_vendor"})
    assert vendors("cmms:V-100") == vendors("cmms:V-118") == vendors("finance:SUP-00441") == vendors("finance:SUP-00442")
    assert vendors("cmms:V-240") == vendors("finance:SUP-01002")
    assert vendors("cmms:V-301") == vendors("finance:SUP-00880")
    assert "finance:SUP-00441" != vendors("cmms:V-119")
    points = _clusters(proposals, {"sample_point_link"})
    assert points("lims:EFFLUENT_01") == points("gis:SP-FW-01")
    assert points("lims:WRF_OUT") == points("gis:SP-EFF-01")
    assert points("lims:EFFLUENT_01") != points("lims:WRF_OUT")
    assert any(item["kind"] == "data_gap" and "AST-99999" in item["title"] for item in proposals)
    assert any(item["kind"] == "data_gap" and "generator" in item["title"].lower() for item in proposals)
    header = [
        item
        for item in proposals
        if item["kind"] == "possible_link" and any(member["local_id"] == "HSP_HDR_PRESS" for member in item["members"])
    ]
    assert len(header) == 1
    assert header[0]["ambiguous"] is True
    assert header[0]["confidence"] < 0.8
    status = next(item for item in proposals if item.get("field", {}).get("name") == "work_order_status")
    assert status["value_map"]["OPN"] == "open"
    assert status["value_map"]["COMP"] == "completed"
    assert status["value_map"]["HOLD"] == "on_hold"
    assert any(
        item["kind"] == "vocabulary_class" and item["proposed_class"] == "Asset" and "assets.csv" in item["source"]
        for item in proposals
    )
    assert any(item["kind"] == "vocabulary_class" and item["proposed_class"] == "WorkOrder" for item in proposals)
    assert any(item["kind"] == "vocabulary_field" and item["title"].endswith("uo:workOrderStatus") for item in proposals)
    assert ontology_digest() == before
    ids = [item["id"] for item in proposals]
    assert len(ids) == len(set(ids))


def test_llm_flag_requires_a_key(data_dir, monkeypatch):
    monkeypatch.delenv("UTILITY_ONTOLOGY_LLM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="UTILITY_ONTOLOGY_LLM_API_KEY"):
        discover(data_dir, llm=True)
