# Governance

## Systems of record stay authoritative

The maintenance system, the historian, the laboratory, finance, and the map and permitting export remain the authorities for their own facts. This repository is a shared vocabulary plus a read-only index.

If a label, a status, or a result is wrong, fix it in the system that owns it. Export a new snapshot. Run discovery again. The content hash will change. Do not "correct" the source by editing the graph.

The graph may lag the systems. That lag is visible: every cited row has a pull time and a hash.

## What a person decides

These are human decisions. The software will not take them.

| Decision | What changes | What does not change |
| --- | --- | --- |
| Accept an entity, vendor, or sample-point link | Registry, that system's crosswalk, query graph | `ontology/*.ttl` |
| Reject a link | Proposal status and reason | Crosswalk, unless it was never accepted |
| Accept a vocabulary class, field, or value map | `vocabulary.yaml` | The ontology file. Promoting a term into the ontology is a separate change to this repo. |
| Accept a relationship | A `locatedAt` or `refersTo` edge, and a new identifier only if an endpoint does not have one | Identity of records that were not endpoints |
| Leave a gap open | Nothing | The finding stays `proposed` so the next reviewer sees it |
| Supersede an identifier | `superseded_by` on the old id | The old id is not deleted |
| Add a system export | A new manifest entry and, after review, new crosswalk rows | Existing canonical ids |
| Add a class to the ontology | A reviewed change to `ontology/`, with SHACL and a test | No automatic edit from a proposal |

Accepting a class or field proposal records that the steward agrees the column means that concept. It does not rewrite the OWL file. Adding a class is a vocabulary change with a pull request, a shape, and a note in `docs/standards-alignment.md` when an external standard is involved.

## Steward workflow

1. Put exports in a directory with a `manifest.yaml`. Use the sample as the shape. Do not include passwords, connection strings, or named staff unless the utility's privacy review says so. The sample uses roles only.
2. Run `python -m utility_knowledge_layer discover --data <dir> --out proposals.yaml`.
3. Read proposals with `review list`. Look at the evidence, not only the score. Scores are deterministic and explained in `docs/discovery-method.md`. They are not permission to merge.
4. Accept or reject one id at a time. Record who decided and when. A rejection needs a reason.
5. Build is implicit in `ask`. Questions use only accepted crosswalks. Open and rejected proposals remain visible as candidate matches.
6. When the next export arrives, run discovery again. Do not hand-edit canonical ids to chase a renamed source row. If the hash changed, review the difference.

The demo applies a written policy so it can run without a keyboard. The policy rejects one ambiguous tag and leaves gaps open. Do not point that policy at a real extract.

## Candidate matches

A candidate match is the proposal pattern in the ontology: subject, object when there is a pair, proposed class, confidence, evidence, and status `proposed`, `accepted`, or `rejected`.

Acceptance does not assert `owl:sameAs`. It writes the crosswalk and, in the query graph only, `uo:crosswalkSameAs` between source records in that cluster. `uo:crosswalkSameAs` is not transitive, so a bad link cannot pull in extra records by reasoning.

## Duplicate vendors and similar names

Whether two vendor strings are one organization is a business fact. The sample proposes Fennel variants and does not propose Ferret Pump Service. A utility confirms that with procurement. The graph should not invent a legal entity.
