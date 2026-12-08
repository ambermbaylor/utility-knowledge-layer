from rdflib import URIRef
from rdflib.namespace import OWL

from utility_knowledge_layer.namespaces import term
from utility_knowledge_layer.validate import load_ontology_graph

EXPECTED = [
    "Facility",
    "Asset",
    "Location",
    "WorkOrder",
    "Sample",
    "Measurement",
    "Permit",
    "Limit",
    "Parameter",
    "Unit",
    "Exceedance",
    "Vendor",
    "Account",
    "CostEvent",
    "Document",
    "Person",
    "Role",
    "SourceRecord",
    "CandidateMatch",
    "SystemOfRecord",
    "WorkOrderStatus",
]


def test_core_classes_and_provenance_terms_load():
    graph = load_ontology_graph()
    classes = {str(subject) for subject in graph.subjects(None, OWL.Class)}
    for name in EXPECTED:
        assert term(name) in classes
    for name in (
        "canonicalId",
        "localId",
        "sourceSystem",
        "pulledAt",
        "contentHash",
        "crosswalkSameAs",
        "confidence",
        "proposalStatus",
    ):
        assert (URIRef(term(name)), None, None) in graph
    assert (None, OWL.sameAs, None) not in graph
    statuses = ["StatusOpen", "StatusInProgress", "StatusOnHold", "StatusCompleted", "StatusCancelled"]
    for name in statuses:
        assert (URIRef(term(name)), None, None) in graph


def test_crosswalk_property_is_not_declared_transitive():
    graph = load_ontology_graph()
    assert (URIRef(term("crosswalkSameAs")), OWL.sameAs, None) not in graph
    assert (None, URIRef(term("crosswalkSameAs")), OWL.sameAs) not in graph
