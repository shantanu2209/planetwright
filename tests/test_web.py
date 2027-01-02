"""The web page's Python, run here without a browser."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from planetwright import Refused, build_planet, cli, load_planet

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def web():
    spec = importlib.util.spec_from_file_location("web_build", ROOT / "tools/web/build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_page_fetches_every_source_file():
    text = (ROOT / "tools/web/worker.js").read_text(encoding="utf-8")
    listed = json.loads(re.search(r"const SOURCES = (\[.*?\]);", text, re.S).group(1))
    package = ROOT / "src/planetwright"
    there = [p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    assert sorted(listed) == sorted(there)


def test_each_step_is_said_and_the_planet_is_the_same(web, tmp_path):
    real, said = cli.build_planet, []
    assert web.build("8", 4, str(tmp_path), said.append) == ""
    assert said == [message for _, _, message in web._STEPS]
    assert load_planet(tmp_path / "planet.npz").digest() == build_planet(8, 4).digest()
    assert cli.build_planet is real


def test_a_refused_seed_gets_a_message(web, tmp_path, monkeypatch):
    def refuse(*args):
        raise Refused("a plate has no cell")
    monkeypatch.setattr(cli, "build_planet", refuse)
    assert web.build("5", 6, str(tmp_path), print) == "Seed 5 makes no planet: a plate has no cell. Try another seed."
    assert not list(tmp_path.iterdir())
