import json
from pathlib import Path

import pytest

from planetwright.cli import main


def _snapshot(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


def test_parallel_jobs_match_sequential_byte_for_byte(tmp_path):
    seq_dir = tmp_path / "seq"
    par_dir = tmp_path / "par"

    assert main(["1", "--end-seed", "4", "--level", "3", "--width", "64", "--out", str(seq_dir)]) == 0
    assert main(["1", "--end-seed", "4", "--level", "3", "--width", "64", "--jobs", "4", "--out", str(par_dir)]) == 0

    for seed in range(1, 5):
        seq_files = _snapshot(seq_dir / f"planet-{seed}")
        par_files = _snapshot(par_dir / f"planet-{seed}")
        assert seq_files.keys() == par_files.keys()
        for name in seq_files:
            assert seq_files[name] == par_files[name], f"mismatch in seed {seed} file {name}"

    assert not list(par_dir.glob("*.tmp-*"))


def test_jobs_rejects_non_positive_values():
    with pytest.raises(SystemExit) as exc:
        main(["1", "--level", "3", "--jobs", "0"])
    assert exc.value.code == 2


def test_parallel_refusal_returns_nonzero_and_leaves_no_temp_dirs(tmp_path):
    dry = tmp_path / "dry.json"
    dry.write_text(json.dumps({"planet": {"ocean_volume_m3": 1e16}}), encoding="utf-8")
    out_dir = tmp_path / "out"
    status = main(["1", "--end-seed", "4", "--level", "3", "--width", "32", "--jobs", "2", "--settings", str(dry), "--out", str(out_dir)])
    assert status == 1
    assert not list(tmp_path.glob("*.tmp-*"))
    if out_dir.exists():
        assert not list(out_dir.glob("*.tmp-*"))
