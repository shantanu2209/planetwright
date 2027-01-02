import json
import os
import sys
from pathlib import Path

import pytest

from planetwright import cli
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


def test_existing_folder_stages_inside_and_moves_summary_last(tmp_path, monkeypatch):
    parent = tmp_path / "locked_parent"
    parent.mkdir()
    out_dir = parent / "planet-1"
    out_dir.mkdir()

    replaced = []
    real_replace = os.replace

    def tracking_replace(src, dst):
        replaced.append((Path(src).parent, Path(dst).name))
        return real_replace(src, dst)

    monkeypatch.setattr(cli.os, "replace", tracking_replace)

    read_only_parent = sys.platform != "win32" and os.geteuid() != 0
    if read_only_parent:
        parent.chmod(0o555)
    try:
        status = main(["1", "--level", "3", "--width", "32", "--out", str(out_dir)])
    finally:
        if read_only_parent:
            parent.chmod(0o755)

    assert status == 0
    assert replaced
    assert all(src_parent.parent == out_dir for src_parent, _ in replaced)
    assert replaced[-1][1] == "summary.json"
    assert not list(out_dir.glob(".planetwright-tmp-*"))


def test_parallel_keyboard_interrupt_returns_130_and_cancels(monkeypatch):
    events = []

    class FakeFuture:
        def __init__(self, seed):
            self.seed = seed
            self.cancelled_flag = False

        def cancel(self):
            self.cancelled_flag = True
            events.append(("cancel", self.seed))
            return True

    class FakeExecutor:
        def __init__(self, max_workers, mp_context=None):
            events.append(("init", max_workers))

        def submit(self, fn, seed, options, out_str):
            return FakeFuture(seed)

        def shutdown(self, wait=True, cancel_futures=False):
            events.append(("shutdown", wait, cancel_futures))

    def interrupted_wait(pending, return_when=None):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "ProcessPoolExecutor", FakeExecutor)
    monkeypatch.setattr(cli, "wait", interrupted_wait)

    status = main(["1", "--end-seed", "3", "--level", "3", "--jobs", "2"])
    assert status == 130
    assert ("cancel", 1) in events
    assert ("cancel", 2) in events
    assert ("cancel", 3) not in events
    assert ("shutdown", True, True) in events


def test_parallel_refusal_prints_finished_planets_from_same_batch(tmp_path, capsys, monkeypatch):
    def fake_worker(seed, options, out_str):
        if seed == 1:
            return 1, "Building planet 1.\n", "Seed 1 makes no planet.\n"
        return 0, f"Building planet {seed}.\nWritten to {out_str}: map.png and summary.json.\n", ""

    class FakeFuture:
        def __init__(self, seed, result_tuple):
            self.seed = seed
            self._result = result_tuple

        def result(self):
            return self._result

        def done(self):
            return True

        def cancelled(self):
            return False

        def exception(self):
            return None

        def cancel(self):
            return False

    class FakeExecutor:
        def __init__(self, max_workers, mp_context=None):
            pass

        def submit(self, fn, seed, options, out_str):
            return FakeFuture(seed, fake_worker(seed, options, out_str))

        def shutdown(self, wait=True, cancel_futures=False):
            pass

    monkeypatch.setattr(cli, "ProcessPoolExecutor", FakeExecutor)
    monkeypatch.setattr(cli, "wait", lambda pending, return_when=None: (set(pending.keys()), set()))

    status = main(["1", "--end-seed", "2", "--level", "3", "--jobs", "2", "--out", str(tmp_path)])
    captured = capsys.readouterr()
    assert status == 1
    assert "Building planet 1." in captured.out
    assert "Seed 1 makes no planet." in captured.err
    assert "Written to " in captured.out
    assert "planet-2" in captured.out
