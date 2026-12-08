# Dependencies

Runtime and test dependencies are permissive. No copyleft package is required. Versions below are the ones exercised while building 0.1.0 on Python 3.12.

## Direct

| Package | Tested | License | Role |
| --- | --- | --- | --- |
| rdflib | 7.6.0 | BSD-3-Clause | Parse Turtle, build the graph, SPARQL fallback |
| pySHACL | 0.40.2 | Apache-2.0 | SHACL validation, inference disabled |
| pyoxigraph | 0.5.13 | MIT OR Apache-2.0 | Preferred SPARQL store (Oxigraph) |
| PyYAML | 6.0.4 | MIT | Proposals, crosswalks, manifest |
| pytest | 9.2.0 | MIT | Tests only |

## Transitive

| Package | Brought in by | License |
| --- | --- | --- |
| pyparsing | rdflib | MIT |
| html5rdf | pyshacl via `rdflib[html]` | MIT |
| owlrl | pyshacl | W3C Software and Document License (W3C-20150513), permissive, not copyleft |
| packaging | pyshacl and pytest | Apache-2.0 OR BSD-2-Clause |
| prettytable | pyshacl | BSD-3-Clause |
| iniconfig | pytest | MIT |
| pluggy | pytest | MIT |
| Pygments | pytest | BSD-2-Clause |

pySHACL depends on owlrl. This project calls pySHACL with `inference="none"`, so OWL-RL closure is not part of the demo result. The package is still installed because pySHACL requires it.

The Python standard library covers CSV, JSON, hashing, and the optional HTTP call. That call is off unless `--llm` is set.

## Standards named, not packaged

ISA-95, ISA-5.1, OGC WaterML, PROV-O, QUDT, and schema.org are discussed in `docs/standards-alignment.md`. Their documents are not dependencies of the install.
