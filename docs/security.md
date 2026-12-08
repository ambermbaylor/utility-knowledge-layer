# Security

## Read-only

The CLI question command and the MCP server answer questions. They do not update a system of record, and they do not expose a write tool.

A request to update, delete, insert, drop, or otherwise change data is refused, including a SPARQL update and a natural-language instruction such as "mark this work order completed." The MCP tool list is `list_questions`, `ask`, `get_source_record`, and `describe_concept`. A call named like a write is refused even though that tool does not exist.

`uo:crosswalkSameAs` and the query graph are derived. Changing them does not change the maintenance system, the historian, the laboratory, finance, or the files those systems store.

## No credentials in the repo

Do not commit connection strings, passwords, API keys, staff names, or a production export. The sample is fictional and has no secrets. The optional model step reads `UTILITY_ONTOLOGY_LLM_API_KEY` from the environment. The demo does not set it, and the key is not a default.

## Run locally first

Install the package, run `make demo`, and read the proposals before any real export is involved. The demo does not open a port. The MCP server speaks stdio for a local client. Do not expose it on a network until the utility has decided how it is authenticated and which exports it may see.

## What the hash is, and is not

Each source record carries a SHA-256 of the pulled fields. A changed hash means the snapshot changed. It does not authenticate the sender, and it does not protect a file at rest. Treat the export like any other copy of operational data.

## Optional model

`--llm` would send proposal titles and ids to the endpoint in `UTILITY_ONTOLOGY_LLM_BASE_URL`. Leave it off for sensitive exports. A model note cannot accept a proposal.

## Dependencies

Runtime dependencies are permissive licenses only. See `docs/dependencies.md`. Review them the way you review any other library that parses files you supply.
