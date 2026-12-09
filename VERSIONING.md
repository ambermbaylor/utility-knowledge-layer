# Versioning

The vocabulary IRI stays `https://w3id.org/utility-knowledge-layer/`. That string is not a version. `owl:versionIRI` names a published snapshot. 0.2.0 uses `https://w3id.org/utility-knowledge-layer/0.2.0`.

- Additive classes, properties, and modules bump the minor number.
- Removing or renaming a term, or changing a canonical-id pattern, bumps the major number.
- `owl:versionInfo` on the ontology matches the package version in `pyproject.toml`.
- The package and the vocabulary share a number so a checkout is one release.

## Tag

Tag `v0.2.0` only after the 0.2 pull request is merged to `main`. This branch does not create the tag. After the tag exists, retarget the `0.2.0` rule in `docs/w3id-registration/.htaccess` from `main` to `v0.2.0` and submit the w3id redirect separately. That submission is not part of this repository's automation.
