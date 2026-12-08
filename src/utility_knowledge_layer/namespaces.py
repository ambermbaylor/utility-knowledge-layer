"""Provisional IRIs for utility-knowledge-layer.

The namespace https://w3id.org/utility-knowledge-layer/ is the chosen vocabulary
IRI. It is not registered. The prefix uo: is only the abbreviation in Turtle
and SPARQL. Canonical record ids use urn:uo: and are a different string.
"""

NS = "https://w3id.org/utility-knowledge-layer/"
PREFIXES = f"""
PREFIX uo: <{NS}>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX dcterms: <http://purl.org/dc/terms/>
""".strip()

XSD_STRING = "http://www.w3.org/2001/XMLSchema#string"
XSD_DECIMAL = "http://www.w3.org/2001/XMLSchema#decimal"
XSD_DATETIME = "http://www.w3.org/2001/XMLSchema#dateTime"


def term(local: str) -> str:
    return NS + local
