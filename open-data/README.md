# ENTFAC AWS Open Data release workflow

This directory contains the small, reviewable control plane for the immutable
ENTFAC v1 release. Dataset payloads remain in place and are never renamed or
copied locally.

## Safe local preparation

Create an isolated environment if needed and install the pinned runtime ranges:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r open-data/requirements.txt
```

Build a deterministic inventory and run fast read-only checks:

```bash
python3 tools/entfac_open_data.py inventory
python3 tools/entfac_open_data.py validate --bag-mode header
python3 tools/entfac_open_data.py package-metadata
```

Full ROS validation reuses the existing FRUC ROS Utils Noetic container:

```bash
python3 tools/entfac_open_data.py validate --bag-mode full --jobs 4
```

Full SHA-256 generation reads approximately 1.6 TiB and can take hours:

```bash
python3 tools/entfac_open_data.py package-metadata --checksum
```

Generated files are written to the ignored
`open-data/build/release-v1/` directory.

Review automated privacy findings using `PRIVACY_REVIEW.md`. The technical
classification does not authorize imagery, precise GNSS, or hardware-ID
publication; record the named data-owner approval in `RELEASE_CHECKLIST.md`.

## Upload safety

Do not set any gate to true without the corresponding signed evidence in
`RELEASE_CHECKLIST.md`. Before account linkage, `bucket_name` intentionally
remains empty and upload refuses to run.

After AWS linkage, review the dry-run commands:

```bash
python3 tools/entfac_open_data.py upload
```

A live upload additionally requires all gates, `--execute`, and the explicit
`--confirm-public-upload` flag. Transfers use the official AWS CLI with
SHA-256 checksums. Verify signed and anonymous access afterward:

```bash
python3 tools/entfac_open_data.py verify-s3
python3 tools/entfac_open_data.py verify-s3 --anonymous
```

The AWS Open Data handbook says not to create/upload to the sponsored bucket
until the dedicated account has been confirmed as linked.
