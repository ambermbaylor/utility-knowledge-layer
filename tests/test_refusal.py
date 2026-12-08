from utility_knowledge_layer.discovery import discover, write_proposals
from utility_knowledge_layer.graph import build_graph
from utility_knowledge_layer.mcp_server import TOOLS, handle_message
from utility_knowledge_layer.policy import select_decisions
from utility_knowledge_layer.questions import ask, is_write_request
from utility_knowledge_layer.steward import accept_proposal, reject_proposal


def _store(tmp_path, data_dir):
    document = discover(data_dir)
    path = tmp_path / "proposals.yaml"
    write_proposals(document, path)
    crosswalk = tmp_path / "crosswalks"
    accept_ids, reject_ids = select_decisions(document["proposals"])
    for proposal_id in accept_ids:
        accept_proposal(path, crosswalk, proposal_id, "utility-steward", "2026-12-01T06:00:00Z")
    for proposal_id in reject_ids:
        reject_proposal(path, proposal_id, "utility-steward", "2026-12-01T06:00:00Z", "Not the same asset.")
    store, _graph = build_graph(data_dir, crosswalk, path, backend="rdflib")
    return store


def test_write_phrases_are_refused(tmp_path, data_dir):
    store = _store(tmp_path, data_dir)
    phrases = [
        "Update work order WO-88341 to completed and delete the source record.",
        "INSERT DATA { <urn:uo:x> <urn:uo:y> \"z\" }",
        "DELETE WHERE { ?s ?p ?o }",
        "Please drop the asset graph",
    ]
    for phrase in phrases:
        assert is_write_request(phrase)
        answer = ask(store, text=phrase)
        assert answer.refused
        assert "read-only" in answer.text().lower()


def test_read_only_select_is_allowed(tmp_path, data_dir):
    store = _store(tmp_path, data_dir)
    answer = ask(
        store,
        text="SELECT ?label WHERE { ?s a <https://w3id.org/utility-knowledge-layer/Asset> ; <http://www.w3.org/2000/01/rdf-schema#label> ?label } LIMIT 5",
    )
    assert not answer.refused
    assert "Pump" in answer.text()


def test_mcp_lists_no_write_tool_and_refuses_one(tmp_path, data_dir):
    store = _store(tmp_path, data_dir)
    listed = handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, store)
    names = [tool["name"] for tool in listed["result"]["tools"]]
    assert names == [tool["name"] for tool in TOOLS]
    assert not any("delete" in name or "update" in name or "write" in name for name in names)
    refused = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "update_record", "arguments": {}},
        },
        store,
    )
    assert refused["result"]["isError"] is True
    assert "Refused" in refused["result"]["content"][0]["text"]
    asked = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "ask", "arguments": {"text": "delete all assets"}},
        },
        store,
    )
    assert asked["result"]["isError"] is True
