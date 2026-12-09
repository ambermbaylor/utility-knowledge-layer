# SPDX-License-Identifier: Apache-2.0
"""Load the ontology and run the SHACL shapes with inference turned off."""

from __future__ import annotations

from rdflib import Graph
from pyshacl import validate

from utility_knowledge_layer.paths import ontology_files, shapes_path


def load_ontology_graph() -> Graph:
    graph = Graph()
    for path in ontology_files():
        if path.parent.name == "shapes":
            continue
        graph.parse(path, format="turtle")
    return graph


def load_shapes_graph() -> Graph:
    graph = Graph()
    for path in sorted(shapes_path().parent.glob("*.ttl")):
        graph.parse(path, format="turtle")
    return graph


def validate_graph(data: Graph) -> tuple[bool, str]:
    """Validate a data graph that already includes the ontology triples."""
    conforms, _results, text = validate(
        data,
        shacl_graph=load_shapes_graph(),
        inference="none",
        abort_on_first=False,
    )
    return bool(conforms), text


def validate_instances(instances: Graph) -> tuple[bool, str]:
    merged = load_ontology_graph()
    for triple in instances:
        merged.add(triple)
    return validate_graph(merged)
