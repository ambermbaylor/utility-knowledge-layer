# w3id.org redirect (not submitted)

The vocabulary IRI is `https://w3id.org/utility-knowledge-layer/`. It is not registered. This folder is a ready-to-submit redirect for the maintainer. Do not send it to `perma-id/w3id.org` from this repository's automation.

## What the maintainer does later

1. Fork `perma-id/w3id.org`.
2. Add a directory `utility-knowledge-layer/` containing the `.htaccess` in this folder.
3. Open a pull request on that project with the w3id.org instructions they publish.
4. After this repository's 0.2.0 pull request is merged, tag `v0.2.0`, then point the `0.2.0` rewrite at that tag. Do not create the tag before merge. See `VERSIONING.md`.

Until the redirect exists, the IRI will 404. The Turtle files still use it so the identifier does not have to change later.

## Redirects in `.htaccess`

- `/` and other term paths go to `ontology/utility-core.ttl` on `main` of `ambermbaylor/utility-knowledge-layer`.
- `/0.2.0` goes to the same file on `main` until the `v0.2.0` tag exists. The comment in `.htaccess` says to retarget it after the tag.
