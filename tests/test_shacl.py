from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, XSD

from utility_knowledge_layer.namespaces import term
from utility_knowledge_layer.validate import validate_instances

HASH = "sha256:" + ("ab" * 32)


def _source(graph: Graph, iri: str, local_id: str = "AST-1") -> None:
    subject = URIRef(iri)
    graph.add((subject, RDF.type, URIRef(term("SourceRecord"))))
    graph.add((subject, URIRef(term("sourceSystem")), Literal("cmms")))
    graph.add((subject, URIRef(term("localId")), Literal(local_id)))
    graph.add((subject, URIRef(term("sourceFile")), Literal("cmms/assets.csv")))
    graph.add((subject, URIRef(term("contentHash")), Literal(HASH)))
    graph.add(
        (
            subject,
            URIRef(term("pulledAt")),
            Literal("2026-12-01T06:00:00Z", datatype=XSD.dateTime),
        )
    )


def test_valid_asset_work_order_and_candidate_match_conform():
    graph = Graph()
    _source(graph, "urn:uo:source:cmms:AST-1")
    asset = URIRef("urn:uo:brindleglass:asset:high-service-pump-2")
    graph.add((asset, RDF.type, URIRef(term("Asset"))))
    graph.add((asset, URIRef(term("canonicalId")), Literal("urn:uo:brindleglass:asset:high-service-pump-2")))
    graph.add((asset, RDFS.label, Literal("High Service Pump #2")))
    graph.add((asset, URIRef(term("hasSourceRecord")), URIRef("urn:uo:source:cmms:AST-1")))
    order = URIRef("urn:uo:brindleglass:workorder:wo-88341")
    graph.add((order, RDF.type, URIRef(term("WorkOrder"))))
    graph.add((order, URIRef(term("canonicalId")), Literal("urn:uo:brindleglass:workorder:wo-88341")))
    graph.add((order, URIRef(term("workOrderStatus")), URIRef(term("StatusOpen"))))
    graph.add((order, URIRef(term("targetsAsset")), asset))
    match = URIRef("urn:uo:proposal:prop-0123abcdef01")
    graph.add((match, RDF.type, URIRef(term("CandidateMatch"))))
    graph.add((match, URIRef(term("proposalId")), Literal("prop-0123abcdef01")))
    graph.add((match, URIRef(term("proposalStatus")), Literal("proposed")))
    graph.add((match, URIRef(term("confidence")), Literal("0.9100", datatype=XSD.decimal)))
    graph.add((match, URIRef(term("matchEvidence")), Literal("labels share an index")))
    conforms, text = validate_instances(graph)
    assert conforms, text


def test_unknown_work_order_status_fails():
    graph = Graph()
    _source(graph, "urn:uo:source:cmms:AST-1")
    asset = URIRef("urn:uo:brindleglass:asset:high-service-pump-2")
    graph.add((asset, RDF.type, URIRef(term("Asset"))))
    graph.add((asset, URIRef(term("canonicalId")), Literal("urn:uo:brindleglass:asset:high-service-pump-2")))
    graph.add((asset, RDFS.label, Literal("High Service Pump #2")))
    graph.add((asset, URIRef(term("hasSourceRecord")), URIRef("urn:uo:source:cmms:AST-1")))
    order = URIRef("urn:uo:brindleglass:workorder:wo-1")
    graph.add((order, RDF.type, URIRef(term("WorkOrder"))))
    graph.add((order, URIRef(term("canonicalId")), Literal("urn:uo:brindleglass:workorder:wo-1")))
    graph.add((order, URIRef(term("workOrderStatus")), URIRef(term("StatusBanana"))))
    graph.add((order, URIRef(term("targetsAsset")), asset))
    conforms, text = validate_instances(graph)
    assert not conforms
    assert "status" in text.lower() or "WorkOrder" in text


def test_source_record_without_hash_fails():
    graph = Graph()
    subject = URIRef("urn:uo:source:cmms:AST-1")
    graph.add((subject, RDF.type, URIRef(term("SourceRecord"))))
    graph.add((subject, URIRef(term("sourceSystem")), Literal("cmms")))
    graph.add((subject, URIRef(term("localId")), Literal("AST-1")))
    graph.add((subject, URIRef(term("sourceFile")), Literal("cmms/assets.csv")))
    graph.add(
        (
            subject,
            URIRef(term("pulledAt")),
            Literal("2026-12-01T06:00:00Z", datatype=XSD.dateTime),
        )
    )
    conforms, _text = validate_instances(graph)
    assert not conforms


def test_confidence_above_one_fails():
    graph = Graph()
    match = URIRef("urn:uo:proposal:prop-0123abcdef01")
    graph.add((match, RDF.type, URIRef(term("CandidateMatch"))))
    graph.add((match, URIRef(term("proposalId")), Literal("prop-0123abcdef01")))
    graph.add((match, URIRef(term("proposalStatus")), Literal("proposed")))
    graph.add((match, URIRef(term("confidence")), Literal("1.5000", datatype=XSD.decimal)))
    graph.add((match, URIRef(term("matchEvidence")), Literal("too sure")))
    conforms, _text = validate_instances(graph)
    assert not conforms


def test_limit_needs_a_bound():
    graph = Graph()
    limit = URIRef("urn:uo:example:limit")
    graph.add((limit, RDF.type, URIRef(term("Limit"))))
    graph.add((limit, URIRef(term("characteristic")), Literal("total residual chlorine")))
    graph.add((limit, URIRef(term("unit")), Literal("mg/L")))
    conforms, _text = validate_instances(graph)
    assert not conforms
