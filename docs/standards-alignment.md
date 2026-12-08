# Standards alignment

Alignments are notes and, for PROV-O, identifier references. Nothing in `ontology/` is an `owl:imports` of an external ontology. The graph loads offline. Copyrighted standard text is not copied. The machine-readable notes are in `ontology/alignments/external-alignments.ttl`.

| External work | What we aligned | How | License boundary |
| --- | --- | --- | --- |
| ISA-95 | Facility as a site; Asset as equipment lower in the hierarchy; WorkOrder as a unit of work with a status; Person and Role as personnel | Comment and `uo:alignmentNote` only | ISA text is copyrighted. Not copied. |
| ISA-5.1 | A historian tag as an instrument identification, proposed as an Asset only after a steward accepts the link | Note on Asset | Copyrighted. Not copied. No tag tables reproduced. |
| OGC WaterML 2.0 | Sample, Measurement, and Location as sampling and observation ideas | Note only | Schemas are not vendored. |
| PROV-O | SourceRecord as `prov:Entity`; `pulledAt` as `prov:generatedAtTime` | `uo:alignedWith` uses the W3C IRIs. PROV-O is not imported. | W3C Software and Document License. Referenced, not vendored. |
| QUDT | Unit strings such as `mg/L`, `MGD`, `kW`, `psi`, `scfm` | Plain strings on `uo:unit` | QUDT is CC BY 4.0. The QUDT ontology is not imported. |
| schema.org | Asset / Product, Location / Place, Vendor / Organization, Document / CreativeWork, Person / Person, by name only | Notes say "by name only" | schema.org's vocabulary license is CC BY-SA 4.0. Definitions are not copied and the ontology is not imported, so this project is not offered as a ShareAlike derivative of schema.org. |
| OWL `owl:sameAs` | Deliberately not used | `uo:CandidateMatch` and `uo:crosswalkSameAs` | `crosswalkSameAs` is our predicate. It is not transitive. |

SKOS is a reasonable later annotation vocabulary (W3C, permissive). Version 0.1 uses `rdfs:label` and `rdfs:comment` so the file stays small.

This project is not the UK Parliament utility ontology and not the Trias mobility utility ontology. Those projects use the word "utility" for a different scope.
