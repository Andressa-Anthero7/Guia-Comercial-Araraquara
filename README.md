# Branch `prod`

Production application snapshot captured on 3 December 2026 (America/Sao_Paulo). This branch keeps deployable release artifacts and read-only snapshots of the active files on both hosting accounts.

## Current backend host

`deployment/live-host-2026-12-03/live-application-2026-12-03.tar.gz` was captured directly from the backend host over SSH. It contains the current API source and the active backoffice HTML/assets referenced by its index. The adjacent manifest lists each included file's SHA-256. Host settings, environment files, database, user uploads, and stale unreferenced frontend assets were excluded.

The 2 December SEO deployment record is retained at `deployment/overlays/api-2026-12-02/deployment.json`. Its three deployed file hashes match the current host snapshot.

## Current public host

`deployment/releases/2.3.17-r2/public-static-2026-12-03.zip` captures the current public page and its referenced same-origin assets from the public host. Its manifest includes file hashes and the API health response.

## Release package and refresh

`deployment/releases/2.3.17-r2/gca-backoffice-2.3.17-r2.zip` is the full package used for the 27 November release. Its SHA-256 matches the deployment record. The current host snapshots above include updates made after that release.

Refresh the public snapshot with `python deployment/snapshot_public_static.py`. Refresh the backend snapshot with `python deployment/capture_live_host_snapshot.py`; that reads the backend application files over SSH and does not change the host. Host-managed configuration and database contents remain outside Git, so this branch is not a byte-for-byte image of the entire hosting server.
