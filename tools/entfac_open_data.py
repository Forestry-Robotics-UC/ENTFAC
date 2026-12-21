#!/usr/bin/env python3
"""Build and verify ENTFAC AWS Open Data release manifests.

The utility never renames or copies dataset payloads. It maps read-only source
paths to normalized S3 keys and delegates transfers to the official AWS CLI.
"""

from __future__ import annotations

import argparse
import base64
import csv
import fnmatch
import hashlib
import json
import mimetypes
import os
import re
import shlex
import shutil
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Iterator, Sequence

import yaml
from tqdm import tqdm


MANIFEST_FIELDS = (
    "release_id", "object_key", "source_path", "original_name", "size_bytes",
    "sha256", "media_type", "site", "route", "collection_date", "collection",
    "artifact_role", "calibration_id", "validation_status",
)
COLLECTION_FIELDS = (
    "site", "route", "collection_date", "collection", "bag_count",
    "size_bytes", "parameters_object_key",
)
CALIBRATION_FIELDS = ("calibration_id", "type", "object_count", "size_bytes")
TOPIC_FIELDS = (
    "object_key", "topic", "message_type", "message_count", "frequency_hz",
)
FINDING_FIELDS = ("source_path", "line", "category", "match")
SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9!_.*'()=/\-]+$")
DATE_RE = re.compile(r"^\d{4}_\d{2}_\d{2}$")
COLLECTION_RE = re.compile(r"^collect_(\d+)$")
ROSBAG_MAGIC = b"#ROSBAG V2.0\n"
TEXT_SUFFIXES = {
    ".csv", ".gpx", ".kml", ".launch", ".md", ".py", ".rviz", ".txt",
    ".urdf", ".xml", ".yaml", ".yml",
}
SENSITIVE_PATTERNS = {
    "credential": re.compile(
        r"(?i)(aws_access_key_id|aws_secret_access_key|password|"
        r"private[_ -]?key)\s*[:=]"
    ),
    "private_path": re.compile(r"/(?:home|Users)/[^/\s]+/"),
    "device_identifier": re.compile(
        r"(?i)\b(?:guid|serial(?:_number)?)\s*[:=]"
    ),
}


@dataclass
class ObjectRecord:
    """One immutable mapping from a local source file to a public S3 key."""

    release_id: str
    object_key: str
    source_path: str
    original_name: str
    size_bytes: int
    sha256: str = ""
    media_type: str = "application/octet-stream"
    site: str = ""
    route: str = ""
    collection_date: str = ""
    collection: str = ""
    artifact_role: str = ""
    calibration_id: str = ""
    validation_status: str = "inventoried"

    @classmethod
    def from_row(cls, row: dict[str, str]) -> "ObjectRecord":
        """Construct a record from a CSV row."""
        values: dict[str, Any] = dict(row)
        values["size_bytes"] = int(values["size_bytes"])
        return cls(**values)


def load_config(config_path: Path) -> tuple[dict[str, Any], Path]:
    """Load release configuration and resolve its repository source root."""
    with config_path.open(encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    required = {
        "release_id", "source_root", "site_aliases", "calibrations", "gates",
    }
    missing = sorted(required.difference(config))
    if missing:
        raise ValueError(
            f"Missing release configuration keys: {', '.join(missing)}"
        )
    source_root = (config_path.parent / config["source_root"]).resolve()
    return config, source_root


def is_excluded(
    relative_path: PurePosixPath, patterns: Sequence[str]
) -> bool:
    """Return true when a repository-relative path matches an exclusion."""
    value = relative_path.as_posix()
    return any(
        fnmatch.fnmatch(value, pattern)
        or fnmatch.fnmatch(relative_path.name, pattern)
        for pattern in patterns
    )


def media_type(path: Path) -> str:
    """Return a useful content type for known dataset formats."""
    overrides = {
        ".bag": "application/x-rosbag",
        ".gpx": "application/gpx+xml",
        ".kml": "application/vnd.google-earth.kml+xml",
        ".urdf": "application/xml",
        ".yaml": "application/yaml",
        ".yml": "application/yaml",
    }
    return overrides.get(
        path.suffix.lower(),
        mimetypes.guess_type(path.name)[0] or "application/octet-stream",
    )


def safe_key_component(value: str) -> str:
    """Normalize one source name into a portable, non-empty S3 component."""
    ascii_value = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    normalized = re.sub(r"[^A-Za-z0-9!_.*'()\-]+", "-", ascii_value)
    normalized = re.sub(r"-{2,}", "-", normalized).strip("-")
    if normalized in {"", ".", ".."}:
        raise ValueError(
            f"Unsafe empty object-key component from: {value!r}"
        )
    return normalized


def safe_relative_key(path: PurePosixPath) -> PurePosixPath:
    """Normalize key components while preserving the source path separately."""
    return PurePosixPath(
        *(safe_key_component(part) for part in path.parts)
    )


def natural_sort_key(path: Path) -> tuple[Any, ...]:
    """Sort recorder parts by embedded numbers instead of lexical digits."""
    return tuple(
        int(part) if part.isdigit() else part.casefold()
        for part in re.split(r"(\d+)", path.name)
    )


def collection_identity(
    relative_path: PurePosixPath, site_aliases: dict[str, str]
) -> tuple[str, str, str, str]:
    """Parse site, route, date, and collection from an ENTFAC raw path."""
    parts = relative_path.parts
    site_index = next(
        (index for index, part in enumerate(parts) if part in site_aliases),
        None,
    )
    if site_index is None:
        raise ValueError(f"No configured site in path: {relative_path}")
    date_index = next(
        (
            index
            for index in range(site_index + 1, len(parts))
            if DATE_RE.match(parts[index])
        ),
        None,
    )
    if date_index is None:
        raise ValueError(f"No collection date in path: {relative_path}")
    collection_index = next(
        (
            index
            for index in range(date_index + 1, len(parts))
            if COLLECTION_RE.match(parts[index])
        ),
        None,
    )
    if collection_index is None:
        raise ValueError(f"No collection identifier in path: {relative_path}")
    route_parts = parts[site_index + 1:date_index]
    route = "-".join(part.replace("_", "-") for part in route_parts) or "main"
    collection_match = COLLECTION_RE.match(parts[collection_index])
    assert collection_match is not None
    return (
        site_aliases[parts[site_index]],
        route,
        parts[date_index].replace("_", "-"),
        collection_match.group(1).zfill(2),
    )


def raw_collection_files(
    source_root: Path, config: dict[str, Any]
) -> Iterator[ObjectRecord]:
    """Yield normalized ROS bag and collection-parameter records."""
    release_id = config["release_id"]
    aliases = config["site_aliases"]
    patterns = config["exclude_patterns"]
    bag_groups: dict[tuple[str, str, str, str], list[Path]] = {}
    parameter_files: dict[tuple[str, str, str, str], Path] = {}

    for path in sorted((source_root / "data").rglob("*")):
        if not path.is_file() or path.parent.name != "raw":
            continue
        relative = PurePosixPath(path.relative_to(source_root).as_posix())
        if is_excluded(relative, patterns):
            continue
        try:
            identity = collection_identity(relative, aliases)
        except ValueError:
            continue
        if path.suffix.lower() == ".bag":
            bag_groups.setdefault(identity, []).append(path)
        elif path.name == "parameters_orin_data.yaml":
            parameter_files[identity] = path

    for identity in sorted(bag_groups):
        site, route, date, collection = identity
        prefix = (
            f"data/release={release_id}/format=ros1-bag/site={site}/"
            f"route={route}/date={date}/collection={collection}"
        )
        for part_number, path in enumerate(
            sorted(bag_groups[identity], key=natural_sort_key)
        ):
            yield ObjectRecord(
                release_id=release_id,
                object_key=f"{prefix}/part={part_number:04d}.bag",
                source_path=path.relative_to(source_root).as_posix(),
                original_name=path.name,
                size_bytes=path.stat().st_size,
                media_type=media_type(path),
                site=site,
                route=route,
                collection_date=date,
                collection=collection,
                artifact_role="raw-sensor-recording",
            )
        parameters = parameter_files.get(identity)
        if parameters is not None:
            key = (
                f"metadata/release={release_id}/collection-parameters/"
                f"site={site}/route={route}/date={date}/"
                f"collection={collection}/parameters.yaml"
            )
            yield ObjectRecord(
                release_id=release_id,
                object_key=key,
                source_path=parameters.relative_to(source_root).as_posix(),
                original_name=parameters.name,
                size_bytes=parameters.stat().st_size,
                media_type=media_type(parameters),
                site=site,
                route=route,
                collection_date=date,
                collection=collection,
                artifact_role="collection-parameters",
            )


def calibration_files(
    source_root: Path, config: dict[str, Any]
) -> Iterator[ObjectRecord]:
    """Yield files from the successful-calibration allowlist."""
    release_id = config["release_id"]
    patterns = config["exclude_patterns"]
    for calibration in config["calibrations"]:
        calibration_root = source_root / calibration["source"]
        if not calibration_root.is_dir():
            continue
        for path in sorted(calibration_root.rglob("*")):
            if not path.is_file():
                continue
            relative = PurePosixPath(
                path.relative_to(source_root).as_posix()
            )
            if is_excluded(relative, patterns):
                continue
            artifact_path = safe_relative_key(PurePosixPath(
                path.relative_to(calibration_root).as_posix()
            ))
            key = (
                f"calibration/release={release_id}/"
                f"type={calibration['type']}/"
                f"calibration_id={calibration['calibration_id']}/"
                f"{artifact_path}"
            )
            yield ObjectRecord(
                release_id=release_id,
                object_key=key,
                source_path=relative.as_posix(),
                original_name=path.name,
                size_bytes=path.stat().st_size,
                media_type=media_type(path),
                artifact_role="calibration-artifact",
                calibration_id=calibration["calibration_id"],
            )


def protocol_files(
    source_root: Path, config: dict[str, Any]
) -> Iterator[ObjectRecord]:
    """Yield individual collection-protocol and apparatus files."""
    release_id = config["release_id"]
    protocol_root = source_root / config["collection_protocol_root"]
    if not protocol_root.is_dir():
        return
    for path in sorted(protocol_root.rglob("*")):
        if not path.is_file():
            continue
        source_relative = PurePosixPath(
            path.relative_to(source_root).as_posix()
        )
        if is_excluded(source_relative, config["exclude_patterns"]):
            continue
        protocol_relative = safe_relative_key(PurePosixPath(
            path.relative_to(protocol_root).as_posix()
        ))
        yield ObjectRecord(
            release_id=release_id,
            object_key=(
                f"docs/release={release_id}/collection-protocol/"
                f"{protocol_relative}"
            ),
            source_path=source_relative.as_posix(),
            original_name=path.name,
            size_bytes=path.stat().st_size,
            media_type=media_type(path),
            artifact_role="collection-protocol",
        )


def build_inventory(
    source_root: Path, config: dict[str, Any]
) -> list[ObjectRecord]:
    """Build the deterministic payload inventory without reading contents."""
    records = list(raw_collection_files(source_root, config))
    records.extend(calibration_files(source_root, config))
    records.extend(protocol_files(source_root, config))
    records.sort(key=lambda record: record.object_key)
    ensure_unique_keys(records)
    return records


def ensure_unique_keys(records: Sequence[ObjectRecord]) -> None:
    """Reject duplicate or unsafe object keys before transfer."""
    seen: set[str] = set()
    for record in records:
        if record.object_key in seen:
            raise ValueError(f"Duplicate object key: {record.object_key}")
        if not SAFE_KEY_RE.fullmatch(record.object_key):
            raise ValueError(f"Unsafe object key: {record.object_key}")
        if any(
            part in {".", ".."}
            for part in PurePosixPath(record.object_key).parts
        ):
            raise ValueError(
                f"Relative path element in object key: {record.object_key}"
            )
        seen.add(record.object_key)


def write_csv(
    path: Path,
    fieldnames: Sequence[str],
    rows: Iterable[dict[str, Any]],
) -> None:
    """Write a stable UTF-8 CSV with a header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fieldnames, extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)


def read_manifest(path: Path) -> list[ObjectRecord]:
    """Read object records from a generated manifest."""
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            ObjectRecord.from_row(row)
            for row in csv.DictReader(handle)
        ]


def write_manifest(path: Path, records: Sequence[ObjectRecord]) -> None:
    """Write object records using the public manifest contract."""
    write_csv(path, MANIFEST_FIELDS, (asdict(record) for record in records))


def collection_rows(
    records: Sequence[ObjectRecord],
) -> list[dict[str, Any]]:
    """Aggregate raw bag records into collection discovery metadata."""
    groups: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for record in records:
        if not record.site:
            continue
        identity = (
            record.site, record.route, record.collection_date,
            record.collection,
        )
        row = groups.setdefault(
            identity,
            {
                "site": record.site,
                "route": record.route,
                "collection_date": record.collection_date,
                "collection": record.collection,
                "bag_count": 0,
                "size_bytes": 0,
                "parameters_object_key": "",
            },
        )
        if record.artifact_role == "raw-sensor-recording":
            row["bag_count"] += 1
            row["size_bytes"] += record.size_bytes
        elif record.artifact_role == "collection-parameters":
            row["parameters_object_key"] = record.object_key
    return [groups[key] for key in sorted(groups)]


def calibration_rows(
    records: Sequence[ObjectRecord], config: dict[str, Any]
) -> list[dict[str, Any]]:
    """Aggregate calibration artifacts by explicit calibration ID."""
    calibration_types = {
        item["calibration_id"]: item["type"]
        for item in config["calibrations"]
    }
    rows = []
    for calibration_id in sorted(calibration_types):
        selected = [
            record for record in records
            if record.calibration_id == calibration_id
        ]
        rows.append(
            {
                "calibration_id": calibration_id,
                "type": calibration_types[calibration_id],
                "object_count": len(selected),
                "size_bytes": sum(
                    record.size_bytes for record in selected
                ),
            }
        )
    return rows


def write_discovery_metadata(
    output_dir: Path,
    records: Sequence[ObjectRecord],
    config: dict[str, Any],
) -> None:
    """Write manifest and aggregate discovery tables."""
    write_manifest(output_dir / "objects.csv", records)
    write_csv(
        output_dir / "collections.csv",
        COLLECTION_FIELDS,
        collection_rows(records),
    )
    write_csv(
        output_dir / "calibrations.csv",
        CALIBRATION_FIELDS,
        calibration_rows(records, config),
    )
    if not (output_dir / "topics.csv").exists():
        write_csv(output_dir / "topics.csv", TOPIC_FIELDS, [])


def hash_file(path: Path, overall: tqdm[Any] | None = None) -> str:
    """Calculate SHA-256 with visible byte-level progress."""
    digest = hashlib.sha256()
    with path.open("rb") as handle, tqdm(
        total=path.stat().st_size,
        unit="B",
        unit_scale=True,
        desc=path.name[:32],
        leave=False,
    ) as progress:
        for chunk in iter(lambda: handle.read(16 * 1024 * 1024), b""):
            digest.update(chunk)
            progress.update(len(chunk))
            if overall is not None:
                overall.update(len(chunk))
    return digest.hexdigest()


def validate_header(path: Path) -> None:
    """Perform a fast ROS 1 signature check without rewriting the bag."""
    with path.open("rb") as handle:
        if handle.read(len(ROSBAG_MAGIC)) != ROSBAG_MAGIC:
            raise ValueError("missing ROSBAG V2.0 signature")


def rosbag_info_command(
    config: dict[str, Any], source_root: Path, path: Path
) -> list[str]:
    """Build the reusable FRUC Noetic rosbag-info command."""
    settings = config["rosbag_validation"]
    relative = path.relative_to(source_root).as_posix()
    container_path = f"/bags/{relative}"
    return [
        "docker", "run", "--rm", "--network", "none",
        "--mount",
        f"type=bind,src={source_root},dst=/bags,readonly",
        settings["image"],
        "bash", "-lc",
        (
            "source /opt/ros/noetic/setup.bash && "
            f"rosbag info --yaml {shlex.quote(container_path)}"
        ),
    ]


def scan_text_file(
    source_root: Path, path: Path
) -> list[dict[str, Any]]:
    """Find credential, private-path, and device-ID review candidates."""
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return []
    findings: list[dict[str, Any]] = []
    try:
        lines = path.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()
    except OSError:
        return findings
    for line_number, line in enumerate(lines, start=1):
        for category, pattern in SENSITIVE_PATTERNS.items():
            match = pattern.search(line)
            if match:
                findings.append(
                    {
                        "source_path": path.relative_to(
                            source_root
                        ).as_posix(),
                        "line": line_number,
                        "category": category,
                        "match": match.group(0)[:120],
                    }
                )
    return findings


def validate_records(
    records: list[ObjectRecord],
    source_root: Path,
    config: dict[str, Any],
    mode: str,
    jobs: int = 1,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate sources and optionally run full rosbag inspection."""
    ensure_unique_keys(records)
    findings: list[dict[str, Any]] = []
    topic_rows: list[dict[str, Any]] = []
    errors: list[str] = []
    environment = dict(os.environ)
    environment["BAGS_PATH"] = str(source_root)

    rosbag_results: dict[str, Any] = {}
    if mode == "full":
        if jobs < 1:
            raise ValueError("jobs must be at least 1")
        bag_records = [
            record for record in records
            if Path(record.source_path).suffix.lower() == ".bag"
        ]

        def inspect_bag(record: ObjectRecord) -> tuple[str, Any]:
            path = source_root / record.source_path
            try:
                result = subprocess.run(
                    rosbag_info_command(config, source_root, path),
                    cwd=source_root,
                    env=environment,
                    check=True,
                    capture_output=True,
                    text=True,
                )
            except subprocess.CalledProcessError as error:
                return record.source_path, error
            return record.source_path, result

        with ThreadPoolExecutor(max_workers=jobs) as executor:
            futures = [
                executor.submit(inspect_bag, record)
                for record in bag_records
            ]
            for future in tqdm(
                as_completed(futures),
                total=len(futures),
                desc="Inspecting ROS bags",
                unit="bag",
            ):
                source_path, result = future.result()
                rosbag_results[source_path] = result

    for record in tqdm(
        records, desc="Validating objects", unit="object"
    ):
        path = source_root / record.source_path
        try:
            if not path.is_file():
                raise ValueError("source file is missing")
            if path.stat().st_size != record.size_bytes:
                raise ValueError("source size changed after inventory")
            if path.suffix.lower() == ".bag":
                validate_header(path)
                if mode == "full":
                    result = rosbag_results[record.source_path]
                    if isinstance(result, subprocess.CalledProcessError):
                        raise result
                    info = yaml.safe_load(result.stdout) or {}
                    for topic in info.get("topics", []) or []:
                        topic_rows.append(
                            {
                                "object_key": record.object_key,
                                "topic": topic.get("topic", ""),
                                "message_type": topic.get("type", ""),
                                "message_count": topic.get(
                                    "messages", ""
                                ),
                                "frequency_hz": topic.get(
                                    "frequency", ""
                                ),
                            }
                        )
            findings.extend(scan_text_file(source_root, path))
            record.validation_status = "validated"
        except (
            OSError, ValueError, subprocess.CalledProcessError,
            yaml.YAMLError,
        ) as error:
            record.validation_status = "rejected"
            errors.append(f"{record.source_path}: {error}")
    if errors:
        raise RuntimeError(
            "Validation failed:\n" + "\n".join(errors[:50])
        )
    return findings, topic_rows


def checksum_records(
    records: list[ObjectRecord], source_root: Path
) -> None:
    """Populate SHA-256 values for every payload object."""
    total_bytes = sum(record.size_bytes for record in records)
    with tqdm(
        total=total_bytes,
        unit="B",
        unit_scale=True,
        desc="Release SHA-256",
    ) as overall:
        for record in tqdm(
            records, desc="Hashing objects", unit="object"
        ):
            record.sha256 = hash_file(
                source_root / record.source_path, overall
            )


def write_checksums(
    path: Path, records: Sequence[ObjectRecord]
) -> None:
    """Write a sha256sum-compatible object-key checksum file."""
    missing = [
        record.object_key for record in records if not record.sha256
    ]
    if missing:
        raise ValueError(
            "Checksums are missing; rerun package-metadata --checksum"
        )
    path.write_text(
        "".join(
            f"{record.sha256}  {record.object_key}\n"
            for record in records
        ),
        encoding="utf-8",
    )


def copy_bucket_documents(
    config_path: Path, output_dir: Path
) -> None:
    """Stage only small repository-owned bucket documentation files."""
    source_dir = config_path.parent / "bucket"
    mappings = {
        source_dir / "README.txt": output_dir / "README.txt",
        source_dir / "LICENSE.txt": output_dir / "LICENSE.txt",
        source_dir / "DATA_DICTIONARY.md":
            output_dir / "docs" / "DATA_DICTIONARY.md",
        source_dir / "COLLECTION_PROTOCOL.md":
            output_dir / "docs" / "COLLECTION_PROTOCOL.md",
        source_dir / "KNOWN_ISSUES.md":
            output_dir / "docs" / "KNOWN_ISSUES.md",
    }
    for source, destination in mappings.items():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def metadata_uploads(
    build_dir: Path, release_id: str
) -> list[tuple[Path, str]]:
    """Return staged metadata paths and their public object keys."""
    uploads = [
        (build_dir / "README.txt", "README.txt"),
        (build_dir / "LICENSE.txt", "LICENSE.txt"),
        (
            build_dir / "docs" / "DATA_DICTIONARY.md",
            f"docs/release={release_id}/DATA_DICTIONARY.md",
        ),
        (
            build_dir / "docs" / "COLLECTION_PROTOCOL.md",
            f"docs/release={release_id}/COLLECTION_PROTOCOL.md",
        ),
        (
            build_dir / "docs" / "KNOWN_ISSUES.md",
            f"docs/release={release_id}/KNOWN_ISSUES.md",
        ),
    ]
    for name in (
        "objects.csv", "collections.csv", "topics.csv",
        "calibrations.csv", "SHA256SUMS",
    ):
        uploads.append(
            (build_dir / name, f"metadata/release={release_id}/{name}")
        )
    return uploads


def require_aws_cli() -> str:
    """Return the AWS CLI executable or fail actionably."""
    executable = shutil.which("aws")
    if executable is None:
        raise RuntimeError(
            "AWS CLI v2 is required for upload or S3 verification"
        )
    return executable


def aws_copy_command(
    aws: str, source: Path, bucket: str, key: str
) -> list[str]:
    """Build a checksum-enabled AWS CLI copy command."""
    return [
        aws, "s3", "cp", str(source), f"s3://{bucket}/{key}",
        "--checksum-algorithm", "SHA256", "--only-show-errors",
    ]


def upload_release(
    records: Sequence[ObjectRecord],
    source_root: Path,
    config: dict[str, Any],
    build_dir: Path,
    execute: bool,
    confirmed: bool,
) -> None:
    """Print or execute manifest-driven AWS CLI transfers."""
    bucket = config.get("bucket_name", "")
    if not bucket:
        raise ValueError(
            "bucket_name is empty in the release configuration"
        )
    if execute:
        incomplete = [
            name for name, value in config["gates"].items()
            if value is not True
        ]
        if incomplete:
            raise PermissionError(
                f"Upload gates are incomplete: {', '.join(incomplete)}"
            )
        if not confirmed:
            raise PermissionError(
                "Pass --confirm-public-upload with --execute"
            )
        if any(
            record.validation_status != "validated"
            for record in records
        ):
            raise ValueError(
                "Every payload object must be validated"
            )
        if any(not record.sha256 for record in records):
            raise ValueError(
                "Every payload object must have a SHA-256 checksum"
            )
    aws = require_aws_cli()
    uploads = [
        (source_root / record.source_path, record.object_key)
        for record in records
    ]
    uploads.extend(metadata_uploads(build_dir, config["release_id"]))
    for source, key in tqdm(
        uploads, desc="Uploading objects", unit="object"
    ):
        command = aws_copy_command(aws, source, bucket, key)
        if execute:
            subprocess.run(command, check=True)
        else:
            print(shlex.join(command))


def verify_s3(
    records: Sequence[ObjectRecord],
    config: dict[str, Any],
    anonymous: bool,
) -> None:
    """Compare public object lengths and checksums with S3."""
    bucket = config.get("bucket_name", "")
    if not bucket:
        raise ValueError(
            "bucket_name is empty in the release configuration"
        )
    aws = require_aws_cli()
    errors: list[str] = []
    for record in tqdm(
        records, desc="Verifying S3", unit="object"
    ):
        command = [
            aws, "s3api", "head-object", "--bucket", bucket,
            "--key", record.object_key, "--checksum-mode", "ENABLED",
            "--output", "json",
        ]
        if anonymous:
            command.append("--no-sign-request")
        try:
            result = subprocess.run(
                command, check=True, capture_output=True, text=True
            )
            metadata = json.loads(result.stdout)
            if int(metadata["ContentLength"]) != record.size_bytes:
                errors.append(
                    f"size mismatch: {record.object_key}"
                )
            remote_checksum = metadata.get("ChecksumSHA256")
            if remote_checksum and record.sha256:
                local_checksum = base64.b64encode(
                    bytes.fromhex(record.sha256)
                ).decode()
                if remote_checksum != local_checksum:
                    errors.append(
                        f"checksum mismatch: {record.object_key}"
                    )
        except (
            subprocess.CalledProcessError, json.JSONDecodeError, KeyError
        ) as error:
            errors.append(
                f"unable to verify {record.object_key}: {error}"
            )
    if errors:
        raise RuntimeError(
            "S3 verification failed:\n" + "\n".join(errors[:50])
        )


def default_build_dir(
    config_path: Path, release_id: str
) -> Path:
    """Return the ignored build directory for one release."""
    return config_path.parent / "build" / f"release-{release_id}"


def parser() -> argparse.ArgumentParser:
    """Create the command-line interface."""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--config",
        type=Path,
        default=Path("open-data/release-v1.yaml"),
        help="release configuration",
    )
    subcommands = cli.add_subparsers(
        dest="command", required=True
    )
    subcommands.add_parser(
        "inventory", help="build a deterministic payload manifest"
    )
    validate = subcommands.add_parser(
        "validate", help="validate an existing manifest"
    )
    validate.add_argument(
        "--bag-mode",
        choices=("header", "full"),
        default="header",
        help=(
            "header checks are fast; full checks use the FRUC "
            "Noetic container"
        ),
    )
    validate.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="parallel read-only rosbag inspections for full mode",
    )
    package = subcommands.add_parser(
        "package-metadata",
        help="stage bucket documentation and optional checksums",
    )
    package.add_argument(
        "--checksum",
        action="store_true",
        help="read every payload byte and generate SHA256SUMS",
    )
    upload = subcommands.add_parser(
        "upload", help="print or execute AWS CLI transfers"
    )
    upload.add_argument(
        "--execute",
        action="store_true",
        help="execute transfers; otherwise print a dry run",
    )
    upload.add_argument(
        "--confirm-public-upload",
        action="store_true",
        help="explicit confirmation required with --execute",
    )
    verify = subcommands.add_parser(
        "verify-s3", help="compare manifest objects with S3"
    )
    verify.add_argument(
        "--anonymous",
        action="store_true",
        help="verify public access without signing requests",
    )
    return cli


def main(argv: Sequence[str] | None = None) -> int:
    """Run one release workflow command."""
    args = parser().parse_args(argv)
    config_path = args.config.resolve()
    config, source_root = load_config(config_path)
    build_dir = default_build_dir(
        config_path, config["release_id"]
    )
    manifest_path = build_dir / "objects.csv"
    try:
        if args.command == "inventory":
            records = build_inventory(source_root, config)
            write_discovery_metadata(build_dir, records, config)
            print(
                f"Inventoried {len(records)} objects "
                f"({sum(record.size_bytes for record in records):,} "
                f"bytes) into {manifest_path}"
            )
        elif args.command == "validate":
            records = read_manifest(manifest_path)
            findings, topics = validate_records(
                records, source_root, config, args.bag_mode, args.jobs
            )
            write_manifest(manifest_path, records)
            write_csv(
                build_dir / "sensitive-data-findings.csv",
                FINDING_FIELDS,
                findings,
            )
            write_csv(
                build_dir / "topics.csv", TOPIC_FIELDS, topics
            )
            print(
                f"Validated {len(records)} objects; "
                f"{len(findings)} review findings written"
            )
        elif args.command == "package-metadata":
            records = read_manifest(manifest_path)
            copy_bucket_documents(config_path, build_dir)
            if args.checksum:
                checksum_records(records, source_root)
                write_manifest(manifest_path, records)
                write_checksums(
                    build_dir / "SHA256SUMS", records
                )
            elif not (build_dir / "SHA256SUMS").exists():
                (build_dir / "SHA256SUMS").write_text(
                    "# Run package-metadata --checksum before "
                    "public upload.\n",
                    encoding="utf-8",
                )
            print(f"Staged bucket metadata in {build_dir}")
        elif args.command == "upload":
            records = read_manifest(manifest_path)
            upload_release(
                records,
                source_root,
                config,
                build_dir,
                args.execute,
                args.confirm_public_upload,
            )
        elif args.command == "verify-s3":
            verify_s3(
                read_manifest(manifest_path), config, args.anonymous
            )
            print("S3 payload verification passed")
    except (
        OSError, ValueError, RuntimeError, PermissionError
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
