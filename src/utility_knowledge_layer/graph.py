# SPDX-License-Identifier: Apache-2.0
"""Build a read-only query graph and run SPARQL on Oxigraph, or RDFLib if needed."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import yaml
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, XSD

from utility_knowledge_layer.ingest import Bundle, Record, load_bundle
from utility_knowledge_layer.namespaces import term
from utility_knowledge_layer.validate import load_ontology_graph

CLASS_IRI = {
    "Asset": term("Asset"),
    "Facility": term("Facility"),
    "Location": term("Location"),
    "Vendor": term("Vendor"),
    "WorkOrder": term("WorkOrder"),
    "Sample": term("Sample"),
    "Measurement": term("Measurement"),
    "Permit": term("Permit"),
    "Limit": term("Limit"),
    "Account": term("Account"),
    "CostEvent": term("CostEvent"),
    "Document": term("Document"),
    "Role": term("Role"),
    "Person": term("Person"),
    "SourceRecord": term("SourceRecord"),
}
KIND_CLASS = {
    "asset": "Asset",
    "facility": "Facility",
    "sample_point": "Location",
    "vendor": "Vendor",
    "work_order": "WorkOrder",
    "sample": "Sample",
    "measurement": "Measurement",
    "permit": "Permit",
    "limit": "Limit",
    "account": "Account",
    "cost_event": "CostEvent",
    "document": "Document",
    "role": "Role",
}


class QueryStore:
    backend: str

    def load_rdflib(self, graph: Graph) -> None:
        raise NotImplementedError

    def query(self, sparql: str) -> list[dict[str, str]]:
        raise NotImplementedError


def open_store(backend: str = "auto") -> QueryStore:
    if backend in {"auto", "oxigraph"}:
        try:
            return OxigraphStore()
        except ImportError:
            if backend == "oxigraph":
                raise
    return RdflibStore()


class RdflibStore(QueryStore):
    def __init__(self) -> None:
        self.backend = "rdflib"
        self.graph = Graph()

    def load_rdflib(self, graph: Graph) -> None:
        for triple in graph:
            self.graph.add(triple)

    def query(self, sparql: str) -> list[dict[str, str]]:
        rows = []
        for solution in self.graph.query(sparql):
            rows.append({str(key): _plain(solution[key]) for key in solution.labels})
        return rows


class OxigraphStore(QueryStore):
    def __init__(self) -> None:
        import pyoxigraph

        self.backend = "oxigraph"
        self._pyoxigraph = pyoxigraph
        self.store = pyoxigraph.Store()

    def load_rdflib(self, graph: Graph) -> None:
        pyoxigraph = self._pyoxigraph
        for subject, predicate, obj in graph:
            self.store.add(
                pyoxigraph.Quad(
                    _ox_term(pyoxigraph, subject),
                    _ox_term(pyoxigraph, predicate),
                    _ox_term(pyoxigraph, obj),
                )
            )

    def query(self, sparql: str) -> list[dict[str, str]]:
        result = self.store.query(sparql)
        names = [str(getattr(variable, "value", variable)) for variable in result.variables]
        rows = []
        for solution in result:
            rows.append({name: _plain(solution[name]) for name in names})
        return rows


def build_graph(
    data_dir: Path,
    crosswalk_dir: Path,
    proposals_path: Path,
    backend: str = "auto",
) -> tuple[QueryStore, Graph]:
    bundle = load_bundle(data_dir)
    registry = _read_yaml(crosswalk_dir / "registry.yaml") or {
        "entries": [],
        "relationships": [],
    }
    vocabulary = _read_yaml(crosswalk_dir / "vocabulary.yaml") or {"value_maps": []}
    proposals = _read_yaml(proposals_path) or {"proposals": []}
    graph = load_ontology_graph()
    _add_source_records(graph, bundle, _maps_by_name(vocabulary))
    _add_canonical(graph, bundle, registry)
    _add_relationships(graph, registry)
    _add_candidate_matches(graph, proposals)
    store = open_store(backend)
    store.load_rdflib(graph)
    return store, graph


def _add_source_records(graph: Graph, bundle: Bundle, value_maps: dict[str, dict[str, str]]) -> None:
    status_map = value_maps.get("work_order_status", {})
    characteristic_map = value_maps.get("characteristic", {})
    for record in bundle.records:
        subject = URIRef(_source_iri(record))
        class_name = KIND_CLASS.get(record.kind)
        graph.add((subject, RDF.type, URIRef(term("SourceRecord"))))
        if class_name:
            graph.add((subject, URIRef(term("describedAs")), URIRef(CLASS_IRI[class_name])))
        _text(graph, subject, term("localId"), record.local_id)
        _text(graph, subject, term("sourceSystem"), record.system)
        _text(graph, subject, term("sourceFile"), record.file)
        _text(graph, subject, term("contentHash"), record.content_hash)
        graph.add(
            (
                subject,
                URIRef(term("pulledAt")),
                Literal(record.pulled_at, datatype=XSD.dateTime),
            )
        )
        graph.add((subject, RDFS.label, Literal(record.label)))
        _project_fields(graph, subject, record, bundle, status_map, characteristic_map)


def _project_fields(graph, subject, record: Record, bundle: Bundle, status_map, characteristic_map) -> None:
    fields = record.fields
    if record.kind == "work_order":
        _text(graph, subject, term("referencesAssetId"), fields.get("asset_id", ""))
        raw = fields.get("wo_status", "")
        _text(graph, subject, term("rawStatus"), raw)
        canonical = _lookup(status_map, raw)
        if canonical:
            _text(graph, subject, term("canonicalStatus"), canonical)
    elif record.kind == "measurement":
        _text(graph, subject, term("referencesSampleId"), fields.get("sample_id", ""))
        characteristic = _lookup(characteristic_map, fields.get("analyte_name", "")) or _lookup(
            characteristic_map, fields.get("analyte_code", "")
        )
        _text(graph, subject, term("characteristic"), characteristic or fields.get("analyte_name", ""))
        _decimal(graph, subject, term("numericValue"), fields.get("result_value", ""))
        _text(graph, subject, term("unit"), fields.get("unit", ""))
    elif record.kind == "sample":
        _text(graph, subject, term("pointCode"), fields.get("point_code", ""))
    elif record.kind == "sample_point":
        _text(graph, subject, term("pointCode"), record.local_id)
    elif record.kind == "limit":
        _text(graph, subject, term("pointCode"), fields.get("point_code", ""))
        characteristic = _lookup(characteristic_map, fields.get("parameter_name", ""))
        _text(graph, subject, term("characteristic"), characteristic or fields.get("parameter_name", ""))
        _decimal(graph, subject, term("minValue"), fields.get("min_value", ""))
        _decimal(graph, subject, term("maxValue"), fields.get("max_value", ""))
        _text(graph, subject, term("unit"), fields.get("unit", ""))
        _text(graph, subject, term("referencesPermitId"), fields.get("permit_id", ""))
    elif record.kind == "cost_event":
        _text(graph, subject, term("referencesVendorId"), fields.get("supplier_no", ""))
        _text(graph, subject, term("referencesAccountId"), fields.get("account_no", ""))
        _decimal(graph, subject, term("amount"), fields.get("amount", ""))
        _text(graph, subject, term("currency"), fields.get("currency", ""))
    elif record.kind == "asset" and record.local_id in bundle.readings:
        reading = bundle.readings[record.local_id]
        _decimal(graph, subject, term("numericValue"), reading.get("value", ""))
        _text(graph, subject, term("unit"), reading.get("unit", ""))
        observed = reading.get("reading_time", "")
        if observed:
            graph.add((subject, URIRef(term("observedAt")), Literal(observed, datatype=XSD.dateTime)))


def _add_canonical(graph: Graph, bundle: Bundle, registry: dict) -> None:
    by_key = bundle.by_key()
    for entry in registry.get("entries", []):
        if entry.get("superseded_by") or not entry.get("members"):
            continue
        subject = URIRef(entry["canonical_id"])
        class_iri = CLASS_IRI[entry["class"]]
        graph.add((subject, RDF.type, URIRef(class_iri)))
        _text(graph, subject, term("canonicalId"), entry["canonical_id"])
        graph.add((subject, RDFS.label, Literal(entry["label"])))
        location = ""
        for member in entry["members"]:
            record = by_key.get(f"{member['system']}:{member['local_id']}")
            source = URIRef(_source_iri_parts(member["system"], member["local_id"]))
            graph.add((subject, URIRef(term("hasSourceRecord")), source))
            if record and record.fields.get("location_text"):
                if record.system == "cmms" or not location:
                    location = record.fields["location_text"]
        if location and entry["class"] == "Asset":
            _text(graph, subject, term("locationLabel"), location)
        members = entry["members"]
        for left_index, left in enumerate(members):
            for right in members[left_index + 1 :]:
                left_iri = URIRef(_source_iri_parts(left["system"], left["local_id"]))
                right_iri = URIRef(_source_iri_parts(right["system"], right["local_id"]))
                graph.add((left_iri, URIRef(term("crosswalkSameAs")), right_iri))
                graph.add((right_iri, URIRef(term("crosswalkSameAs")), left_iri))


def _add_relationships(graph: Graph, registry: dict) -> None:
    for relationship in registry.get("relationships", []):
        predicate = URIRef(term(relationship["predicate"]))
        if relationship["predicate"] == "locatedAt":
            graph.add(
                (
                    URIRef(relationship["from_canonical"]),
                    predicate,
                    URIRef(relationship["to_canonical"]),
                )
            )
        elif relationship["predicate"] == "refersTo":
            source = relationship["from_source"]
            graph.add(
                (
                    URIRef(_source_iri_parts(source["system"], source["local_id"])),
                    predicate,
                    URIRef(relationship["to_canonical"]),
                )
            )


def _add_candidate_matches(graph: Graph, proposals: dict) -> None:
    for proposal in proposals.get("proposals", []):
        subject = URIRef(f"urn:uo:proposal:{proposal['id']}")
        graph.add((subject, RDF.type, URIRef(term("CandidateMatch"))))
        _text(graph, subject, term("proposalId"), proposal["id"])
        _text(graph, subject, term("proposalStatus"), proposal["status"])
        graph.add(
            (
                subject,
                URIRef(term("confidence")),
                Literal(_decimal_text(proposal["confidence"]), datatype=XSD.decimal),
            )
        )
        evidence = proposal.get("evidence") or [{"detail": proposal["title"]}]
        for item in evidence:
            detail = item.get("detail") or proposal["title"]
            graph.add((subject, URIRef(term("matchEvidence")), Literal(detail)))
        if proposal.get("proposed_class") in CLASS_IRI:
            graph.add(
                (
                    subject,
                    URIRef(term("proposedClass")),
                    URIRef(CLASS_IRI[proposal["proposed_class"]]),
                )
            )
        members = proposal.get("members") or []
        if members:
            graph.add(
                (
                    subject,
                    URIRef(term("matchSubject")),
                    URIRef(_source_iri_parts(members[0]["system"], members[0]["local_id"])),
                )
            )
        if len(members) > 1:
            graph.add(
                (
                    subject,
                    URIRef(term("matchObject")),
                    URIRef(_source_iri_parts(members[1]["system"], members[1]["local_id"])),
                )
            )
        if proposal.get("decided_by"):
            _text(graph, subject, term("decidedBy"), proposal["decided_by"])
        if proposal.get("decided_at"):
            graph.add(
                (
                    subject,
                    URIRef(term("decidedAt")),
                    Literal(proposal["decided_at"], datatype=XSD.dateTime),
                )
            )
        if proposal.get("decision_reason"):
            _text(graph, subject, term("decisionReason"), proposal["decision_reason"])


def _maps_by_name(vocabulary: dict) -> dict[str, dict[str, str]]:
    found = {}
    for item in vocabulary.get("value_maps", []):
        name = item.get("name")
        if name:
            found[name] = {str(key): str(value) for key, value in (item.get("mappings") or {}).items()}
    return found


def _lookup(mapping: dict[str, str], raw: str) -> str | None:
    if not raw or not mapping:
        return None
    if raw in mapping:
        return mapping[raw]
    lowered = {key.lower(): value for key, value in mapping.items()}
    return lowered.get(raw.lower())


def _source_iri(record: Record) -> str:
    return _source_iri_parts(record.system, record.local_id)


def _source_iri_parts(system: str, local_id: str) -> str:
    return f"urn:uo:source:{system}:{local_id}"


def _text(graph: Graph, subject, predicate: str, value: str) -> None:
    if value is None or value == "":
        return
    graph.add((subject, URIRef(predicate), Literal(str(value))))


def _decimal(graph: Graph, subject, predicate: str, value: str) -> None:
    if value is None or str(value).strip() == "":
        return
    graph.add((subject, URIRef(predicate), Literal(_decimal_text(value), datatype=XSD.decimal)))


def _decimal_text(value) -> str:
    return format(Decimal(str(value)).quantize(Decimal("0.0001")), "f")


def _plain(value) -> str:
    if value is None:
        return ""
    raw = getattr(value, "value", None)
    if raw is None:
        return str(value)
    if isinstance(raw, datetime):
        text = raw.isoformat()
        if text.endswith("+00:00"):
            return text[:-6] + "Z"
        return text
    return str(raw)


def _ox_term(pyoxigraph, value):
    if isinstance(value, URIRef):
        return pyoxigraph.NamedNode(str(value))
    if isinstance(value, Literal):
        if value.datatype:
            return pyoxigraph.Literal(str(value), datatype=pyoxigraph.NamedNode(str(value.datatype)))
        if value.language:
            return pyoxigraph.Literal(str(value), language=str(value.language))
        return pyoxigraph.Literal(str(value))
    return pyoxigraph.BlankNode(str(value))


def _read_yaml(path: Path) -> dict | None:
    if not path.exists():
        return None
    return yaml.safe_load(path.read_text(encoding="utf-8"))
