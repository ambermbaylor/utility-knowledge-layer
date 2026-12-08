# Architecture

```mermaid
flowchart LR
  subgraph systems [Systems of record stay authoritative]
    CMMS[Maintenance]
    SCADA[Historian]
    LIMS[Laboratory]
    FIN[Finance]
    GIS[Maps and permits]
  end
  systems --> exports[CSV and JSON exports]
  exports --> discover[Vocabulary discovery]
  discover --> proposals[Proposals with evidence]
  proposals --> steward[Human steward]
  steward -->|accept| crosswalks[Crosswalks and canonical ids]
  steward -->|reject| proposals
  ontology[OWL ontology and SHACL] --> graph[Read-only graph]
  crosswalks --> graph
  exports --> graph
  graph --> ask[CLI and MCP]
  ask --> cited[Answers with source citations]
  ask -.->|write request| no[Refusal]
```

## Pieces

- `ontology/utility-core.ttl` is the shared vocabulary. It names classes and the candidate-match pattern. It does not contain Brindleglass rows.
- `ontology/shapes/utility-shapes.ttl` validates canonical individuals and source records. pySHACL runs with inference off.
- `ontology/alignments/external-alignments.ttl` records external alignments without importing those ontologies.
- `data/brindleglass/` is a fictional export. Five systems, their own ids, planted duplicates and gaps.
- Discovery writes proposals. The steward accepts or rejects. Crosswalk YAML is the accepted result.
- The query graph prefers Oxigraph and falls back to RDFLib. Both speak SPARQL. The graph is a projection: provenance, labels, the links questions need, and candidate matches. It is not a full mirror of every column. The hash covers the full pulled fields.
- Questions are read-only. Writes are refused.

## What is not inferred

`rdfs:domain` and `rdfs:range` are not declared. A reasoner must not conclude that a source row is itself an Asset because it shares a property with one. `uo:describedAs` points at a class and is not `rdf:type`.

`uo:crosswalkSameAs` is not `owl:sameAs` and is not transitive. The canonical individual is the set of members in the registry entry.
