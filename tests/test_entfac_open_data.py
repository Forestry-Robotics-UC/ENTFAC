"""Tests for the ENTFAC AWS Open Data release manifest utility."""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


MODULE_PATH = Path(__file__).parents[1] / "tools" / "entfac_open_data.py"
SPEC = importlib.util.spec_from_file_location("entfac_open_data", MODULE_PATH)
assert SPEC and SPEC.loader
release = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = release
SPEC.loader.exec_module(release)


def bag(path: Path, content: bytes = b"payload") -> None:
    """Create a minimal ROS 1 signature fixture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(release.ROSBAG_MAGIC + content)


@pytest.fixture
def release_tree(tmp_path: Path) -> tuple[Path, dict]:
    """Create a source tree covering normal and routed collections."""
    bag(
        tmp_path
        / "data/site_FlagstaffHill/2024_05_03/collect_01/raw/"
        "orin_1969_0.bag"
    )
    bag(
        tmp_path
        / "data/site_FrickPark/path_1/2024_08_27/collect_01/raw/"
        "orin_0.bag"
    )
    parameters = (
        tmp_path
        / "data/site_FrickPark/path_1/2024_08_27/collect_01/raw/"
        "parameters_orin_data.yaml"
    )
    parameters.write_text("sensor: camera\n", encoding="utf-8")
    ignored = (
        tmp_path
        / "data/site_FrickPark/path_1/2024_08_27/collect_01/raw/"
        "partial.tmp"
    )
    ignored.write_bytes(b"partial")
    calibration = tmp_path / "data/calibration/camera/result.yaml"
    calibration.parent.mkdir(parents=True)
    calibration.write_text("transform: identity\n", encoding="utf-8")
    protocol = tmp_path / "data/protocol/route.gpx"
    protocol.parent.mkdir(parents=True)
    protocol.write_text("<gpx/>\n", encoding="utf-8")
    config = {
        "release_id": "v1",
        "site_aliases": {
            "site_FlagstaffHill": "flagstaff-hill",
            "site_FrickPark": "frick-park",
        },
        "exclude_patterns": [
            "*.dvc", "*.tmp", "*/processed/*",
        ],
        "collection_protocol_root": "data/protocol",
        "calibrations": [
            {
                "calibration_id": "camera-test",
                "type": "camera",
                "source": "data/calibration/camera",
            }
        ],
    }
    return tmp_path, config


def test_inventory_is_deterministic_and_normalized(
    release_tree: tuple[Path, dict],
) -> None:
    source_root, config = release_tree
    first = release.build_inventory(source_root, config)
    second = release.build_inventory(source_root, config)
    assert [record.object_key for record in first] == [
        record.object_key for record in second
    ]
    keys = [record.object_key for record in first]
    assert any(
        "site=flagstaff-hill/route=main/date=2024-05-03" in key
        for key in keys
    )
    assert any(
        "site=frick-park/route=path-1/date=2024-08-27" in key
        for key in keys
    )
    assert not any("1969" in key for key in keys)
    assert not any(key.endswith(".tmp") for key in keys)


def test_manifest_round_trip_preserves_contract(
    release_tree: tuple[Path, dict], tmp_path: Path
) -> None:
    source_root, config = release_tree
    records = release.build_inventory(source_root, config)
    manifest = tmp_path / "objects.csv"
    release.write_manifest(manifest, records)
    restored = release.read_manifest(manifest)
    assert list(vars(restored[0])) == list(release.MANIFEST_FIELDS)
    assert [vars(record) for record in restored] == [
        vars(record) for record in records
    ]


def test_duplicate_object_keys_are_rejected() -> None:
    record = release.ObjectRecord(
        release_id="v1",
        object_key="data/release=v1/file.bag",
        source_path="source.bag",
        original_name="source.bag",
        size_bytes=1,
    )
    with pytest.raises(ValueError, match="Duplicate object key"):
        release.ensure_unique_keys([record, record])


def test_header_validation_accepts_ros1_and_rejects_other_files(
    tmp_path: Path,
) -> None:
    valid = tmp_path / "valid.bag"
    invalid = tmp_path / "invalid.bag"
    bag(valid)
    invalid.write_bytes(b"not a bag")
    release.validate_header(valid)
    with pytest.raises(ValueError, match="ROSBAG V2.0"):
        release.validate_header(invalid)


def test_hash_file_matches_sha256(tmp_path: Path) -> None:
    path = tmp_path / "payload.bin"
    path.write_bytes(b"ENTFAC")
    assert release.hash_file(path) == hashlib.sha256(b"ENTFAC").hexdigest()


def test_upload_execution_requires_all_gates(
    release_tree: tuple[Path, dict],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_root, config = release_tree
    config.update(
        {
            "bucket_name": "example-entfac-bucket",
            "gates": {
                "aws_account_linked": False,
                "rights_privacy_approved": False,
                "inventory_validated": False,
            },
            "release_id": "v1",
        }
    )
    records = release.build_inventory(source_root, config)
    monkeypatch.setattr(release, "require_aws_cli", lambda: "aws")
    with pytest.raises(
        PermissionError, match="Upload gates are incomplete"
    ):
        release.upload_release(
            records, source_root, config, tmp_path, True, True
        )

def test_safe_key_normalization_preserves_only_portable_characters() -> None:
    assert release.safe_key_component("parameters_orin_data (copy).yaml") == (
        "parameters_orin_data-(copy).yaml"
    )
    assert release.safe_relative_key(
        release.PurePosixPath("Gascola Path.gpx")
    ).as_posix() == "Gascola-Path.gpx"


def test_full_rosbag_command_mounts_the_only_copy_read_only(
    release_tree: tuple[Path, dict],
) -> None:
    source_root, _ = release_tree
    source = (
        source_root
        / "data/site_FrickPark/path_1/2024_08_27/collect_01/raw/"
        "orin_0.bag"
    )
    command = release.rosbag_info_command(
        {"rosbag_validation": {"image": "fruc-ros-utils:noetic"}},
        source_root,
        source,
    )
    assert command[:5] == [
        "docker", "run", "--rm", "--network", "none",
    ]
    assert (
        f"type=bind,src={source_root},dst=/bags,readonly"
        in command
    )
    assert "compose" not in command


def test_full_validation_inspects_calibration_bags(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calibration_bag = tmp_path / "calibration/input.bag"
    bag(calibration_bag)
    record = release.ObjectRecord(
        release_id="v1",
        object_key=(
            "calibration/release=v1/type=camera/"
            "calibration_id=test/input.bag"
        ),
        source_path="calibration/input.bag",
        original_name="input.bag",
        size_bytes=calibration_bag.stat().st_size,
        artifact_role="calibration-artifact",
        calibration_id="test",
    )
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(stdout="topics: []\n")

    monkeypatch.setattr(release.subprocess, "run", fake_run)
    release.validate_records(
        [record],
        tmp_path,
        {"rosbag_validation": {"image": "fruc-ros-utils:noetic"}},
        "full",
    )
    assert len(calls) == 1
    assert record.validation_status == "validated"
