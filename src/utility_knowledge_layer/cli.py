# SPDX-License-Identifier: Apache-2.0
"""Command line for discovery, steward review, and read-only questions."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from utility_knowledge_layer.discovery import discover, write_proposals
from utility_knowledge_layer.graph import build_graph
from utility_knowledge_layer.mcp_server import serve
from utility_knowledge_layer.questions import ask, list_questions
from utility_knowledge_layer.steward import StewardError, accept_proposal, reject_proposal
from utility_knowledge_layer.validate import load_ontology_graph, load_shapes_graph, validate_graph


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="utility-knowledge-layer")
    sub = parser.add_subparsers(dest="command", required=True)

    validate_cmd = sub.add_parser("validate", help="Parse the ontology and run SHACL on it.")
    validate_cmd.set_defaults(func=_validate)

    discover_cmd = sub.add_parser("discover", help="Write a proposals file. Does not edit the ontology.")
    discover_cmd.add_argument("--data", type=Path, required=True)
    discover_cmd.add_argument("--out", type=Path, required=True)
    discover_cmd.add_argument("--llm", action="store_true", help="Optional second opinion. Requires an API key.")
    discover_cmd.set_defaults(func=_discover)

    review = sub.add_parser("review", help="List, accept, or reject one proposal.")
    review_sub = review.add_subparsers(dest="review_command", required=True)
    list_cmd = review_sub.add_parser("list")
    list_cmd.add_argument("--proposals", type=Path, required=True)
    list_cmd.set_defaults(func=_review_list)
    accept_cmd = review_sub.add_parser("accept")
    _decision_args(accept_cmd)
    accept_cmd.add_argument("--crosswalk-dir", type=Path, required=True)
    accept_cmd.set_defaults(func=_review_accept)
    reject_cmd = review_sub.add_parser("reject")
    _decision_args(reject_cmd)
    reject_cmd.add_argument("--reason", required=True)
    reject_cmd.set_defaults(func=_review_reject)

    ask_cmd = sub.add_parser("ask", help="Ask a read-only question.")
    ask_cmd.add_argument("--data", type=Path, required=True)
    ask_cmd.add_argument("--crosswalk-dir", type=Path, required=True)
    ask_cmd.add_argument("--proposals", type=Path, required=True)
    ask_cmd.add_argument("--question", default="")
    ask_cmd.add_argument("--text", default="")
    ask_cmd.add_argument("--backend", default="auto", choices=["auto", "oxigraph", "rdflib"])
    ask_cmd.set_defaults(func=_ask)

    serve_cmd = sub.add_parser("serve", help="Read-only MCP server on stdio.")
    serve_cmd.add_argument("--data", type=Path, required=True)
    serve_cmd.add_argument("--crosswalk-dir", type=Path, required=True)
    serve_cmd.add_argument("--proposals", type=Path, required=True)
    serve_cmd.add_argument("--backend", default="auto", choices=["auto", "oxigraph", "rdflib"])
    serve_cmd.set_defaults(func=_serve)

    demo_cmd = sub.add_parser("demo", help="Run the offline Brindleglass and California walkthrough.")
    demo_cmd.set_defaults(func=_demo)

    fetch_cmd = sub.add_parser(
        "fetch-ca",
        help="Optional network fetch of a larger eSMR/ECHO slice. Not used by tests or demo.",
    )
    fetch_cmd.add_argument("--out", type=Path, default=Path("data/ca-open-data/fetch-output"))
    fetch_cmd.add_argument("--years", nargs="+", default=["2024"])
    fetch_cmd.add_argument("--facilities", nargs="+", default=None)
    fetch_cmd.add_argument("--mapping", type=Path, default=None)
    fetch_cmd.set_defaults(func=_fetch_ca)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (StewardError, RuntimeError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _decision_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--id", required=True)
    parser.add_argument("--by", required=True)
    parser.add_argument("--at", required=True, help="ISO-8601 decision time.")
    parser.add_argument("--proposals", type=Path, required=True)


def _validate(_args) -> int:
    from rdflib import URIRef
    from rdflib.namespace import OWL, RDF

    graph = load_ontology_graph()
    names = sorted(str(subject).rsplit("/", 1)[-1] for subject in graph.subjects(RDF.type, OWL.Class))
    shapes = load_shapes_graph()
    shape_count = sum(1 for _ in shapes.subjects(RDF.type, URIRef("http://www.w3.org/ns/shacl#NodeShape")))
    print(f"Loaded {len(graph)} ontology triples.")
    print("Classes: " + ", ".join(names))
    print(f"SHACL node shapes: {shape_count}")
    conforms, text = validate_graph(graph)
    print("Ontology graph conforms." if conforms else "Ontology graph has shape violations.")
    if not conforms:
        print(text)
        return 1
    return 0


def _discover(args) -> int:
    document = discover(args.data, llm=args.llm)
    write_proposals(document, args.out)
    print(f"Wrote {len(document['proposals'])} proposals to {args.out}")
    return 0


def _review_list(args) -> int:
    import yaml

    document = yaml.safe_load(args.proposals.read_text(encoding="utf-8"))
    for proposal in document["proposals"]:
        print(f"{proposal['status']:9} {proposal['confidence']:.2f} {proposal['id']}  {proposal['title']}")
    return 0


def _review_accept(args) -> int:
    result = accept_proposal(args.proposals, args.crosswalk_dir, args.id, args.by, args.at)
    print(f"accepted {args.id}: {result}")
    return 0


def _review_reject(args) -> int:
    result = reject_proposal(args.proposals, args.id, args.by, args.at, args.reason)
    print(f"rejected {args.id}: {result['reason']}")
    return 0


def _ask(args) -> int:
    store, _graph = build_graph(args.data, args.crosswalk_dir, args.proposals, backend=args.backend)
    if not args.question and not args.text:
        for item in list_questions():
            print(f"{item['id']}: {item['text']}")
        return 0
    answer = ask(store, text=args.text, question_id=args.question)
    print(answer.question)
    print(answer.text())
    if answer.citations:
        print("Citations:")
        for citation in answer.citations:
            print(
                f"- {citation['system']}:{citation['local_id']} "
                f"{citation['file']} pulled {citation['pulled_at']} {citation['content_hash']}"
            )
    return 2 if answer.refused else 0


def _serve(args) -> int:
    store, _graph = build_graph(args.data, args.crosswalk_dir, args.proposals, backend=args.backend)
    serve(store)
    return 0


def _demo(_args) -> int:
    from utility_knowledge_layer.demo import run_demo

    return run_demo()


def _fetch_ca(args) -> int:
    from utility_knowledge_layer.fetch_ca import facilities_from_mapping, fetch

    if args.facilities:
        facilities = args.facilities
    elif args.mapping:
        facilities = facilities_from_mapping(args.mapping)
    else:
        raise SystemExit(
            "Pass --facilities PLACE:NPDES or --mapping path/to/identity_map.json. "
            "Real facility ids are not stored in this package."
        )
    fetch(args.out, args.years, facilities)
    return 0

