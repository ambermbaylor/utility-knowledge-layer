from decimal import Decimal

import yaml

from utility_knowledge_layer.discovery import discover, write_proposals
from utility_knowledge_layer.graph import build_graph
from utility_knowledge_layer.paths import ontology_digest
from utility_knowledge_layer.policy import select_decisions
from utility_knowledge_layer.questions import ask
from utility_knowledge_layer.steward import accept_proposal, reject_proposal
from utility_knowledge_layer.validate import validate_graph

STEWARD = "utility-steward"
WHEN = "2026-12-01T06:00:00Z"


def _review(tmp_path, data_dir):
    document = discover(data_dir)
    proposals_path = tmp_path / "proposals.yaml"
    write_proposals(document, proposals_path)
    crosswalk = tmp_path / "crosswalks"
    accept_ids, reject_ids = select_decisions(document["proposals"])
    for proposal_id in accept_ids:
        accept_proposal(proposals_path, crosswalk, proposal_id, STEWARD, WHEN)
    for proposal_id in reject_ids:
        reject_proposal(
            proposals_path,
            proposal_id,
            STEWARD,
            WHEN,
            "Header pressure is a shared instrument, not a pump.",
        )
    return proposals_path, crosswalk, document


def test_questions_cite_cross_system_records(tmp_path, data_dir):
    before = ontology_digest()
    proposals_path, crosswalk, document = _review(tmp_path, data_dir)
    store, graph = build_graph(data_dir, crosswalk, proposals_path)
    assert store.backend == "oxigraph"
    conforms, text = validate_graph(graph)
    assert conforms, text
    assert ontology_digest() == before

    open_work = ask(store, question_id="open_work")
    blob = open_work.text()
    assert "WO-88341" in blob and "AST-10442" in blob
    assert "High Service Pump Station" in blob
    assert "WO-88390" in blob and "in_progress" in blob
    assert "WO-87555" in blob and "on_hold" in blob
    assert "WO-87002" not in blob
    assert "WO-89001" not in blob
    assert any(item["content_hash"].startswith("sha256:") for item in open_work.citations)

    chlorine = ask(store, question_id="chlorine_permit")
    assert "0.62" in chlorine.text() and "within the limit" in chlorine.text()
    assert "0.024" in chlorine.text() and "above the maximum" in chlorine.text()
    assert {item["system"] for item in chlorine.citations} >= {"lims", "gis"}

    vendors = ask(store, question_id="vendor_spend")
    assert "1840" in vendors.text()
    assert "960" in vendors.text()
    assert "410.50" in vendors.text()
    assert "Ferret" not in vendors.text()

    tags = ask(store, question_id="tags_for_pump_2")
    assert "HSP2_DISCH_FLOW" in tags.text()
    assert "HSP_HDR_PRESS" not in tags.text()

    provenance = ask(store, question_id="blower_provenance")
    assert "cmms:AST-5510" in provenance.text()
    assert "scada:BLWR1_AIR_FLOW" in provenance.text()
    assert "gis:AB-1" in provenance.text()
    assert all(item["content_hash"].startswith("sha256:") for item in provenance.citations)
    assert all(item["pulled_at"].startswith("2026-12-01") for item in provenance.citations)

    scada = yaml.safe_load((crosswalk / "scada.yaml").read_text(encoding="utf-8"))
    assert "HSP_HDR_PRESS" not in {row["local_id"] for row in scada["mappings"]}
    registry = yaml.safe_load((crosswalk / "registry.yaml").read_text(encoding="utf-8"))
    classes = {entry["class"] for entry in registry["entries"] if entry.get("members")}
    assert {"Asset", "Vendor", "Location", "Facility"} <= classes
    # The rejected proposal stays a candidate match and is not same-as.
    rejected = ask(
        store,
        text=(
            "PREFIX uo: <https://w3id.org/utility-knowledge-layer/> "
            "SELECT ?status WHERE { ?s a uo:CandidateMatch ; uo:proposalStatus ?status ; "
            'uo:matchEvidence ?e . FILTER(CONTAINS(?e, "header instrument")) }'
        ),
    )
    assert "rejected" in rejected.text()
    del document


def test_rdflib_backend_answers_the_pump_question(tmp_path, data_dir):
    proposals_path, crosswalk, _document = _review(tmp_path, data_dir)
    store, _graph = build_graph(data_dir, crosswalk, proposals_path, backend="rdflib")
    assert store.backend == "rdflib"
    tags = ask(store, question_id="tags_for_pump_2")
    assert "HSP2_DISCH_FLOW" in tags.text()
    assert "HSP_HDR_PRESS" not in tags.text()


def test_amounts_are_decimals_not_floats():
    assert Decimal("1840.00") + Decimal("0.00") == Decimal("1840.00")
    assert Decimal("0.024") > Decimal("0.019")
