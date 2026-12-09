# Standards mapping

This table is informative. It is not an endorsement of a vendor, a standards body, or a product, and it does not copy their text. Machine-readable mappings that are safe to assert are in `ontology/alignments/standards-alignment.ttl`. Those use `rdfs:subClassOf` or `skos:closeMatch`. They do not use `owl:equivalentClass`, and they do not `owl:imports` the external ontology.

| External model | How this vocabulary sits near it | Strength |
| --- | --- | --- |
| SOSA / SSN | `uo:Sensor` and `uo:Observation` are utility-specific kinds of the SOSA sensor and observation. Result time and simple result use `skos:closeMatch`. | Asserted in Turtle. SOSA is not imported. |
| QUDT | `uo:unit` stays the source string. `uo:unitIRI` may cite a QUDT unit IRI such as `http://qudt.org/vocab/unit/MilliGM-PER-L` for mg/L. | Optional IRI. QUDT is not imported. QUDT is CC BY 4.0. |
| PROV-O | A source record is close to `prov:Entity`. Pull time is close to `prov:generatedAtTime`. | Asserted. Already noted in 0.1. |
| DCAT | A source record is close to a distribution. A document is close to a resource. | `skos:closeMatch` only. |
| ISO 55000 | Asset, work order, and cost event are the concepts an asset register talks about: the thing, the work, and the money. | Informative only. The ISO text is copyrighted and is not copied. |
| Esri Utility Network | Their published water, wastewater, and stormwater models use devices, lines, junctions, and assemblies, with an asset group and an asset type. Here a line is `uo:Pipe` or `uo:NetworkSegment`, a junction is `uo:NetworkNode`, and a device is `uo:Valve`, `uo:Meter`, `uo:Pump`, or `uo:Hydrant`. | Informative mapping of ideas. Not a copy of the Esri schema and not a requirement to use Esri software. |
| DEXPI | A plant item and a piping connection are the process-plant cousins of `uo:Asset` and `uo:Pipe`. | Informative only. DEXPI artifacts are not vendored. |
| Brick | Brick's equipment and point classes are a building-systems vocabulary. A sensor point is close to `uo:Sensor` plus `uo:ObservableProperty`. | Informative. Brick is aimed at buildings, not sewers. Not imported. |
| IFC / CityGML | IFC and CityGML describe buildings and city objects. A pipe or a manhole in those models can be mapped to `uo:Pipe` or `uo:Manhole` by a local crosswalk. | Informative. No IFC or CityGML schema is included. |
| ISA-95 | Facility, asset, work order, person, and role were already noted in `docs/standards-alignment.md` as conceptual only. | Note only. ISA text is not copied. |

SKOS is used as a mapping vocabulary (W3C). Its definitions are not copied into this repository.
