# Branch `prod`

Production snapshot for the state checked on 3 December 2026 (America/Sao_Paulo). It stores the deployable release and the later file overlays recorded as published to the hosts.

## Backend application

`deployment/releases/2.3.17-r2/gca-backoffice-2.3.17-r2.zip` is the full application package from the 27 November release. Its SHA-256 matches the published deployment record: `db516d8843e6d7bf6b084abaedd35232645ab81e9a33a563acfe0aa6f6e38ee5`.

The 2 December SEO update changed three backend files. Their exact deployed versions and hashes are recorded in `deployment/overlays/api-2026-12-02/deployment.json`; `api-seo-profiles-2026-12-02.zip` contains those files at the paths used by the release package. Apply this overlay on top of the 2.3.17-r2 package to reproduce the backend application files recorded for production.

## Public site

`deployment/releases/2.3.17-r2/public-static-2026-12-03.zip` captures the live public page and its referenced same-origin assets. Its manifest records hashes and the API health response. It includes static updates published after the 2.3.17-r2 package.

To refresh the public snapshot, run `python deployment/snapshot_public_static.py`. This reads public website files and the health endpoint only; it does not change the host.

Host-managed settings, environment files, database contents, and backups remain outside Git. This branch captures the production application release and recorded overlays, not a byte-for-byte image of the entire hosting server.
