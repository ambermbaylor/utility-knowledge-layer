# Governance

This project is a vocabulary plus a read-only crosswalk. The systems of record stay in charge. A steward is a person who accepts or rejects one proposed link at a time. The software does not merge a proposal into the ontology.

The day-to-day rules are in `docs/governance.md`: what an acceptance writes, what it must not write, and how the demo policy differs from a real review.

## Who decides

- **Data steward (any adopting utility).** Accepts or rejects proposals for that utility's exports. Those decisions stay in that utility's crosswalk files. They are not pull requests to this repository.
- **Vocabulary maintainers.** Change `ontology/` only by a reviewed pull request that includes a shape and a test. One maintainer can merge. A term that only one state needs goes in a jurisdiction profile or a module, not into the core.
- **Counsel.** The license lines are placeholders until counsel reviews them. Maintainers do not mark the licenses final.

There is no separate paid membership and no vendor seat. Mapping a commercial model in `docs/standards-mapping.md` does not give that vendor a vote.

## Asking for a term

Open an issue with the term-request template. Describe the operational need and the export columns, using fictional ids. A maintainer will say whether it belongs in the core, a module, or a profile.

## California profile

`jurisdictions/us-ca/` and `data/ca-open-data/` stay first-class. Changing them is a vocabulary-and-data review, not a drive-by edit. Do not add a file that links Plants A, B, or C to a real facility name or permit id.
