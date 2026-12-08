# Canonical identifier registry

Canonical identifiers are minted when a steward accepts a link or a relationship that needs an endpoint. Discovery does not mint them. The ontology file does not store them.

## Form

```text
urn:uo:{utility}:{class}:{slug}
```

Example: `urn:uo:brindleglass:asset:high-service-pump-2`

The vocabulary namespace `https://w3id.org/utility-knowledge-layer/` is a different string on purpose. A utility's asset identifier must not be able to collide with a class name. The `w3id.org` namespace is provisional; see `docs/open-questions.md`.

Class slugs used in identifiers: `facility`, `asset`, `location`, `workorder`, `sample`, `measurement`, `permit`, `limit`, `vendor`, `account`, `costevent`, `document`, `person`, `role`.

The slug is a readable key taken from the equipment signature (`high-service-pump-2`), the vendor tokens (`fennel-pump-supply`), or the place name. It is chosen once, when the identifier is minted. Later accepts add members. They do not rename the identifier.

## Registry file

`registry.yaml` is the list of identifiers. Each entry has:

- `canonical_id`
- `class`
- `label` (preferred source label; maintenance text wins over a historian description)
- `minted_by` and `minted_at`
- `members`: system, file, local id, label, content hash, and the proposal ids that support the member

Each system also gets `{system}.yaml` rewritten from the registry: local id, file, canonical id, class, hash, proposal ids. That file is the system's crosswalk. It is not part of the ontology.

## Rules

1. One live identifier for one accepted cluster.
2. Identifiers are immutable. If two clusters are later accepted as the same thing, the earlier identifier survives. The later one stays in the registry with `superseded_by` and no members. It is not loaded as a second individual.
3. A source local id can sit in at most one live entry.
4. Accepting a link never writes `owl:sameAs`. The query graph may say `uo:crosswalkSameAs` between the source records of one live entry. That property is symmetric and not transitive. The canonical individual is the closure the steward accepted. A reasoner is not asked to discover more.
5. Intra-system foreign keys, such as a work order's asset id, are copied onto the source record. They are not crosswalk proposals and they do not mint an identifier.
6. A gap or an ambiguous proposal cannot be accepted. Reject it, or leave it open.
7. The content hash is `sha256:` plus the hex digest of the canonical JSON of system, file, local id, and fields. A later pull with a different hash is a changed snapshot, not a silent edit of the identifier.
8. The sample registry is produced under `build/` and is not committed. A utility's real registry is an operational record and should be reviewed like any other controlled document.

SHACL requires the `urn:uo:{utility}:{class}:{slug}` pattern on canonical assets, vendors, locations, facilities, and work orders. Source records require system, local id, pull time, file, and a `sha256` hash.
