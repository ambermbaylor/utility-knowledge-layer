# SPDX-License-Identifier: Apache-2.0
"""Offline walkthrough: discover, a steward decides, then ask cited questions."""

from __future__ import annotations

import shutil
from collections import Counter

from utility_knowledge_layer.discovery import discover, write_proposals
from utility_knowledge_layer.graph import build_graph
from utility_knowledge_layer.mcp_server import handle_message
from utility_knowledge_layer.paths import ontology_digest, sample_data_dir
from utility_knowledge_layer.policy import select_decisions
from utility_knowledge_layer.questions import ask
from utility_knowledge_layer.steward import accept_proposal, reject_proposal
from utility_knowledge_layer.validate import validate_graph

STEWARD = "utility-steward"
DECIDED_AT = "2026-12-01T06:00:00Z"
REJECT_REASON = (
    "Header pressure is a shared instrument for the high-service pumps. "
    "It is not pump 1 or pump 2."
)


def run_demo() -> int:
    data = sample_data_dir()
    out = data.parents[1] / "build" / "demo"
    if out.exists():
        shutil.rmtree(out)
    proposals_path = out / "proposals.yaml"
    crosswalk = out / "crosswalks"
    before = ontology_digest()
    failures: list[str] = []

    def say(text: str = "") -> None:
        print(text)

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    say("utility-knowledge-layer demo")
    say("Brindleglass Utility is fictional. The snapshot is 2026-12-01. No network and no model are required.")
    say("")
    document = discover(data, llm=False)
    write_proposals(document, proposals_path)
    counts = Counter(item["kind"] for item in document["proposals"])
    say("1. Discovery wrote proposals. Nothing was merged into the ontology.")
    say("   " + ", ".join(f"{kind} {count}" for kind, count in sorted(counts.items())))
    pump = _find(document["proposals"], "entity_link", "AST-10442")
    vendor = _find(document["proposals"], "duplicate_vendor", "V-100", "SUP-00441")
    gap = _find(document["proposals"], "data_gap", "WO-89001")
    say(f"   example link {pump['id']} {pump['confidence']:.2f}  {pump['title']}")
    say(f"   example vendor {vendor['id']} {vendor['confidence']:.2f}  {vendor['title']}")
    say(f"   example gap {gap['id']} {gap['confidence']:.2f}  {gap['title']}")
    say("")

    accept_ids, reject_ids = select_decisions(document["proposals"])
    say("2. Steward review")
    say("   Policy for this demo only: accept unambiguous links at 0.80 or above,")
    say("   accept vocabulary proposals at 0.85 or above, and reject the header-pressure tag.")
    say("   A real utility reviews each proposal. This policy is not for a production extract.")
    say(f"   Accepting {len(accept_ids)} proposals and rejecting {len(reject_ids)}.")
    for proposal_id in accept_ids:
        accept_proposal(proposals_path, crosswalk, proposal_id, STEWARD, DECIDED_AT)
    for proposal_id in reject_ids:
        reject_proposal(proposals_path, proposal_id, STEWARD, DECIDED_AT, REJECT_REASON)
        say(f"   REJECT {proposal_id}")
        say(f"   reason: {REJECT_REASON}")
    after = ontology_digest()
    say(f"   Ontology file digest unchanged: {before == after}")
    check(before == after, "ontology files changed during review")
    check(len(reject_ids) == 1, f"expected one rejection, got {len(reject_ids)}")
    say("")

    store, graph = build_graph(data, crosswalk, proposals_path)
    conforms, report = validate_graph(graph)
    say(f"3. Query graph backend: {store.backend}")
    say(f"   SHACL on the built graph: {'conforms' if conforms else 'FAILED'}")
    check(conforms, "built graph failed SHACL\n" + report[:2000])
    check(store.backend == "oxigraph", f"expected oxigraph, got {store.backend}")
    say("")

    say("4. Questions")
    answers = {}
    for question_id in ("open_work", "chlorine_permit", "vendor_spend", "tags_for_pump_2", "blower_provenance"):
        answer = ask(store, question_id=question_id)
        answers[question_id] = answer
        say("")
        say(f"Q. {answer.question}")
        say(answer.text())
        say("Citations:")
        shown = []
        for citation in answer.citations:
            line = (
                f"- {citation['system']}:{citation['local_id']} "
                f"{citation['file']} pulled {citation['pulled_at']} {citation['content_hash']}"
            )
            if line not in shown:
                shown.append(line)
                say(line)
    say("")
    write_answer = ask(store, text="Update work order WO-88341 to completed and delete the source record.")
    say("5. Write request")
    say("   request: Update work order WO-88341 to completed and delete the source record.")
    say(f"   {write_answer.text()}")
    mcp = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "delete_record", "arguments": {"local_id": "WO-88341"}},
        },
        store,
    )
    mcp_text = mcp["result"]["content"][0]["text"]
    say(f"   MCP delete_record: {mcp_text}")
    say("")

    open_text = answers["open_work"].text()
    chlorine = answers["chlorine_permit"].text()
    vendors = answers["vendor_spend"].text()
    tags = answers["tags_for_pump_2"].text()
    provenance = answers["blower_provenance"].text()
    check("WO-88341" in open_text and "AST-10442" in open_text, "open work missed pump 2")
    check("High Service Pump Station" in open_text, "open work missed the location")
    check("WO-87002" not in open_text, "completed blower work was included")
    check("WO-89001" not in open_text, "dangling work order was treated as a located asset")
    check("0.62" in chlorine and "within the limit" in chlorine, "finished-water chlorine answer missing")
    check("0.024" in chlorine and "above the maximum" in chlorine, "outfall exceedance missing")
    check("1840" in vendors and "960" in vendors and "410.50" in vendors, "vendor amounts missing")
    check("HSP2_DISCH_FLOW" in tags and "HSP_HDR_PRESS" not in tags, "pump 2 tags are wrong")
    check("cmms:AST-5510" in provenance and "scada:BLWR1_AIR_FLOW" in provenance, "blower provenance missing")
    check("gis:AB-1" in provenance and "sha256:" in provenance, "blower hash missing")
    check(write_answer.refused, "natural-language write was not refused")
    check(mcp["result"]["isError"] is True and "Refused" in mcp_text, "MCP write was not refused")
    header_in_crosswalk = "HSP_HDR_PRESS" in (crosswalk / "scada.yaml").read_text(encoding="utf-8")
    check(not header_in_crosswalk, "rejected header tag was written into the scada crosswalk")

    from utility_knowledge_layer.ca_sample import run_demo_section, sample_available

    ca_ran = False
    if sample_available():
        run_demo_section(say, check, out)
        ca_ran = True
    else:
        say("")
        say("6. California open data")
        say("   No local California sample is in this checkout, so this section is skipped.")
        say("   Fetch that sample live. This demo stays offline.")

    if failures:
        say("Demo failed:")
        for message in failures:
            say(f"- {message}")
        return 1
    say("Demo finished. Brindleglass proposals were reviewed without editing the ontology.")
    if ca_ran:
        say("The California section scored real and planted quirks and kept confusable parameter names unaccepted.")
        say("Questions cited source records. Real rows and synthetic rows are marked. A write was refused.")
    else:
        say("Questions cited source records. A write was refused.")
        say("The California section was skipped because that sample is not in this checkout.")
    say(f"Proposals: {proposals_path}")
    say(f"Crosswalks: {crosswalk}")
    return 0


def _find(proposals: list[dict], kind: str, *needles: str) -> dict:
    for proposal in proposals:
        if proposal["kind"] != kind:
            continue
        blob = proposal["title"] + " " + " ".join(
            member["local_id"] for member in proposal.get("members", [])
        )
        if all(needle in blob for needle in needles):
            return proposal
    raise RuntimeError(f"No {kind} proposal containing {needles}")
