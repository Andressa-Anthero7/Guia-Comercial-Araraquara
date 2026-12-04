# Branch `prod`

This branch is an archival snapshot of the live production release, separate from the application source branch `dev`.

## Backend and built frontend

The deployable package `deployment/releases/2.3.17-r2/gca-backoffice-2.3.17-r2.zip` is the exact package recorded for the 27 November 2026 production release. Its SHA-256 is `db516d8843e6d7bf6b084abaedd35232645ab81e9a33a563acfe0aa6f6e38ee5`.

The release record is next to the package. Host configuration, environment files, database contents, and backups are not included in this Git branch.

## Current public static site

`deployment/releases/2.3.17-r2/public-static-2026-12-03.zip` captures the live public page and its referenced same-origin static assets. The adjacent JSON lists the captured file hashes and API health response. This includes static changes published after the 2.3.17-r2 package.

To refresh this snapshot from production, run `python deployment/snapshot_public_static.py`. This downloads public website files and the public health endpoint only; it does not change the host.

