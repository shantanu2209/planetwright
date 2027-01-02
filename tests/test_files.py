import json
import struct
import zlib
from types import SimpleNamespace

import numpy as np
import pytest

from planetwright import render
from planetwright.cli import main


def read_png(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    at, body = 8, b""
    while at < len(data):
        size, name = struct.unpack(">I4s", data[at:at + 8])
        part = data[at + 8:at + 8 + size]
        assert struct.unpack(">I", data[at + 8 + size:at + 12 + size])[0] == zlib.crc32(name + part)
        if name == b"IHDR":
            width, height, bits, colour = struct.unpack(">IIBB", part[:10])
        if name == b"IDAT":
            body += part
        at += 12 + size
    rows = np.frombuffer(zlib.decompress(body), dtype=np.uint8).reshape(height, -1)[:, 1:]
    return rows.reshape(height, width, 3) if colour == 2 else rows.copy().view(">u2")


def test_png_round_trip(tmp_path):
    colour = np.arange(5*7*3, dtype=np.uint8).reshape(5, 7, 3)
    grey = np.arange(35, dtype=np.uint16).reshape(5, 7)*1000
    for name, pixels in (("colour.png", colour), ("grey.png", grey)):
        render.write_png(tmp_path/name, pixels)
        assert np.array_equal(read_png(tmp_path/name), pixels)
    with pytest.raises(ValueError):
        render.write_png(tmp_path/"bad.png", colour.astype(float))


def test_height_map_spans_the_planet(planet):
    grey, low, high = render.height_map(planet, 256)
    assert grey.shape == (128, 256) and grey.min() == 0 and grey.max() == 65535
    assert planet.elevation_m.min() <= low < 0.0 < high <= planet.elevation_m.max()


def test_globe_has_a_white_surround(planet):
    globe = render.picture(planet, render.globe_directions(64))
    assert (globe[0, 0] == 255).all() and not (globe[32, 32] == 255).all()


@pytest.mark.parametrize("directions", [
    render.map_directions(360),
    render.globe_directions(360, longitude=0, latitude=0),
    render.sinusoidal_directions(360),
])
def test_coordinate_lines_follow_zero_degrees(directions):
    pixels = np.full((*directions.shape[:2], 3), 100, dtype=np.uint8)
    lined = render.coordinate_lines(pixels, directions)
    centre = (directions.shape[0] // 2, directions.shape[1] // 2)
    assert not np.array_equal(lined[centre], pixels[centre])
    if np.isnan(directions[0, 0]).any():
        assert np.array_equal(lined[0, 0], pixels[0, 0])


def test_coordinate_lines_are_thin_and_leave_off_grid_pixels_alone():
    directions = render.map_directions(360)
    pixels = np.full((*directions.shape[:2], 3), 100, dtype=np.uint8)
    lined = render.coordinate_lines(pixels, directions)
    assert not np.array_equal(lined[89, 210], pixels[89, 210])  # 30° east
    assert not np.array_equal(lined[60, 190], pixels[60, 190])  # 30° north
    assert np.array_equal(lined[65, 190], pixels[65, 190])      # 24.5° north, 10.5° east


def test_seafloor_age_map_masks_land_and_ignores_nan_neighbours():
    planet = SimpleNamespace(
        mesh=SimpleNamespace(points=np.array([[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])),
        age_myr=np.array([0., 100., np.nan]),
    )
    directions = np.array([[[1., 0., 0.], [0.8, 0.6, 0.], [0., 1., 0.], [0., 0., 1.]]])
    pixels, max_age = render.seafloor_age_picture(planet, directions)
    assert max_age == 100
    assert pixels.dtype == np.uint8 and pixels.shape == (1, 4, 3)
    assert tuple(pixels[0, 0]) == (220, 60, 40)
    assert tuple(pixels[0, 2]) == (30, 80, 180)
    assert tuple(pixels[0, 3]) == (220, 220, 220)
    assert not np.array_equal(pixels[0, 1], pixels[0, 3])
    assert 30 < pixels[0, 1, 0] < 220  # finite blend beside the non-seafloor cell


def test_seafloor_age_map_no_finite_ages():
    planet = SimpleNamespace(
        mesh=SimpleNamespace(points=np.eye(3)), age_myr=np.full(3, np.nan),
    )
    pixels, max_age = render.seafloor_age_picture(planet, np.eye(3)[None, ...])
    assert max_age == 0
    assert (pixels == 220).all()


def test_command(tmp_path, capsys):
    (tmp_path/"s.json").write_text('{"continents": {"share": 0.3}}')
    out = tmp_path/"planet"
    assert main(["8", "--level", "4", "--out", str(out), "--width", "200", "--settings", str(tmp_path/"s.json")]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["globe.png", "height.png", "map.png", "planet.npz", "seafloor-age.png", "summary.json"]
    summary = json.loads((out/"summary.json").read_text())
    assert summary["settings_changes"] == {"continents": {"share": 0.3}}
    assert set(summary["runtime"]) == {"python", "numpy", "scipy", "system"}
    assert all(summary["runtime"].values())
    assert summary["runtime"]["numpy"] == np.__version__
    age_pixels = read_png(out/"seafloor-age.png")
    assert age_pixels.shape == (100, 200, 3)
    assert summary["seafloor_age_map"]["oldest_myr"] > 0
    assert (age_pixels == 220).all(axis=-1).any()
    assert (~(age_pixels == 220).all(axis=-1)).any()
    with np.load(out/"planet.npz") as saved:
        assert saved["elevation_m"].max() == summary["highest_m"] and int(saved["seed"]) == 8
        assert json.loads(str(saved["settings"]))["continents"]["share"] == 0.3
    assert "Land covers" in capsys.readouterr().out


def test_command_explains_what_went_wrong(tmp_path, capsys):
    (tmp_path/"dry.json").write_text('{"planet": {"ocean_volume_m3": 1e16}}')
    (tmp_path/"slip.json").write_text('{"planets": {}}')
    common = ["8", "--level", "4", "--out", str(tmp_path/"p"), "--settings"]
    assert main(common + [str(tmp_path/"dry.json")]) == 1 and "Try another seed" in capsys.readouterr().err
    assert main(common + [str(tmp_path/"slip.json")]) == 2 and "unknown setting" in capsys.readouterr().err
    assert main(common + [str(tmp_path/"none.json")]) == 2
    assert not (tmp_path/"p").exists()


def test_command_seed_range(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["7", "--end-seed", "8", "--level", "3", "--width", "32"]) == 0
    for seed in (7, 8):
        out = tmp_path / f"planet-{seed}"
        summary = json.loads((out / "summary.json").read_text())
        assert summary["seed"] == seed
        assert sorted(p.name for p in out.iterdir()) == ["globe.png", "height.png", "map.png", "planet.npz", "seafloor-age.png", "summary.json"]
    assert main(["7", "--level", "3", "--width", "32", "--out", "single"]) == 0
    assert json.loads((tmp_path / "single" / "summary.json").read_text())["digest"] == json.loads((tmp_path / "planet-7" / "summary.json").read_text())["digest"]


def test_command_range_output_and_refusal(tmp_path, monkeypatch, capsys):
    from planetwright import Refused
    from planetwright import cli

    original = cli.build_planet
    def build(seed, *args):
        if seed == 8:
            raise Refused("fixture refusal")
        return original(seed, *args)

    monkeypatch.setattr(cli, "build_planet", build)
    assert main(["7", "--end-seed", "9", "--level", "3", "--width", "32", "--out", str(tmp_path)]) == 1
    assert (tmp_path / "planet-7" / "summary.json").exists()
    assert not (tmp_path / "planet-8").exists()
    assert not (tmp_path / "planet-9").exists()
    assert "Seed 8 makes no planet" in capsys.readouterr().err


def test_command_rejects_descending_range(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["9", "--end-seed", "7", "--out", str(tmp_path / "unused")])
    assert exc.value.code == 2
    assert "0 <= seed <= end-seed" in capsys.readouterr().err
    assert not (tmp_path / "unused").exists()


def test_command_explicit_range_parent(tmp_path):
    out = tmp_path / "planets"
    assert main(["7", "--end-seed", "8", "--out", str(out), "--level", "3", "--width", "32"]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["planet-7", "planet-8"]
    same = tmp_path / "same"
    assert main(["7", "--end-seed", "7", "--out", str(same), "--level", "3", "--width", "32"]) == 0
    assert (same / "summary.json").exists()
def test_optional_maps_and_globe(tmp_path):
    args = ["8", "--level", "3", "--width", "64", "--out", str(tmp_path)]
    assert main(args) == 0
    original = (tmp_path/"globe.png").read_bytes()
    assert main(args + ["--plates", "--sinusoidal", "--pgm", "--longitude", "45", "--latitude", "-20"]) == 0
    for name in ("plates.png", "sinusoidal.png"):
        assert (tmp_path/name).read_bytes().startswith(b"\x89PNG")
    assert (tmp_path/"height.pgm").read_bytes().startswith(b"P5\n64 32\n65535\n")
    assert (tmp_path/"globe.png").read_bytes() != original


def test_lines_change_colour_maps_but_not_data_maps(tmp_path):
    args = ["8", "--level", "3", "--width", "360", "--out", str(tmp_path)]
    assert main(args) == 0
    original = {name: (tmp_path/name).read_bytes() for name in ("map.png", "globe.png", "height.png", "seafloor-age.png")}
    assert main(args + ["--lines", "--sinusoidal"]) == 0
    assert (tmp_path/"map.png").read_bytes() != original["map.png"]
    assert (tmp_path/"globe.png").read_bytes() != original["globe.png"]
    assert (tmp_path/"height.png").read_bytes() == original["height.png"]
    assert (tmp_path/"seafloor-age.png").read_bytes() == original["seafloor-age.png"]
    assert (tmp_path/"sinusoidal.png").is_file()


@pytest.mark.parametrize("angle", ["-91", "90.1", "nan"])
def test_invalid_latitude(angle, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["8", "--latitude", angle])
    assert exc.value.code == 2
    assert "latitude" in capsys.readouterr().err


def test_reusing_output_removes_only_previous_optional_files(tmp_path):
    args = ["--level", "3", "--width", "64", "--out", str(tmp_path)]
    assert main(["8", *args, "--coasts", "--plates", "--pgm", "--sinusoidal"]) == 0
    names = ["coasts.geojson", "plates.png", "height.pgm", "sinusoidal.png"]
    assert all((tmp_path/name).exists() for name in names)
    (tmp_path/"notes.txt").write_text("keep")
    assert main(["9", *args]) == 0
    assert not any((tmp_path/name).exists() for name in names)
    assert (tmp_path/"notes.txt").read_text() == "keep"


def test_leave_user_files_with_optional_names(tmp_path):
    args = ["8", "--level", "3", "--width", "64", "--out", str(tmp_path)]
    assert main(args + ["--plates"]) == 0
    for name in ("plates.png", "coasts.geojson"):
        (tmp_path/name).write_text("mine")
    assert main(args) == 0
    for name in ("plates.png", "coasts.geojson"):
        assert (tmp_path/name).read_text() == "mine"


def test_reject_file_before_build(tmp_path, monkeypatch, capsys):
    out = tmp_path/"file"
    out.write_text("keep")
    monkeypatch.setattr("planetwright.cli.build_planet", lambda *args: pytest.fail("started build"))
    assert main(["8", "--out", str(out)]) == 2
    error = capsys.readouterr().err.splitlines()
    assert len(error) == 1 and str(out) in error[0]
    assert out.read_text() == "keep"


def test_refuse_folder_that_cannot_be_made(tmp_path, monkeypatch, capsys):
    from planetwright import cli

    out = tmp_path / "blocked" / "out"

    def deny(self, *args, **kwargs):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(cli.Path, "mkdir", deny)
    monkeypatch.setattr(cli, "build_planet", lambda *args: pytest.fail("started build"))
    assert main(["8", "--level", "4", "--out", str(out)]) == 2
    error = capsys.readouterr().err.splitlines()
    assert len(error) == 1 and str(out) in error[0]
    assert not out.exists()


def test_refuse_folder_that_cannot_be_written_to(tmp_path, monkeypatch, capsys):
    from planetwright import cli

    out = tmp_path / "readonly"
    out.mkdir()
    original_write_text = cli.Path.write_text

    def deny(self, *args, **kwargs):
        if self.parent == out:
            raise PermissionError(13, "Permission denied", str(self))
        return original_write_text(self, *args, **kwargs)

    monkeypatch.setattr(cli.Path, "write_text", deny)
    monkeypatch.setattr(cli, "build_planet", lambda *args: pytest.fail("started build"))
    assert main(["8", "--level", "4", "--out", str(out)]) == 2
    error = capsys.readouterr().err.splitlines()
    assert len(error) == 1 and str(out) in error[0]


def test_write_failure_names_the_file(tmp_path, monkeypatch, capsys):
    from planetwright import render

    original = render.write_png

    def fail(path, pixels):
        if path.name == "globe.png":
            raise OSError(28, "No space left on device")
        return original(path, pixels)

    monkeypatch.setattr(render, "write_png", fail)
    out = tmp_path / "fulldisk"
    assert main(["8", "--level", "3", "--width", "32", "--out", str(out)]) == 2
    error = capsys.readouterr().err.splitlines()
    assert len(error) == 1 and str(out / "globe.png") in error[0]


def test_seed_range_keeps_finished_planets_when_write_fails(tmp_path, monkeypatch, capsys):
    from planetwright import render

    original = render.write_png

    def fail(path, pixels):
        if path.parent.name == "planet-8":
            raise OSError(28, "No space left on device")
        return original(path, pixels)

    monkeypatch.setattr(render, "write_png", fail)
    out = tmp_path / "planets"
    assert main(["7", "--end-seed", "8", "--level", "3", "--width", "32", "--out", str(out)]) == 2
    assert (out / "planet-7" / "summary.json").exists()
    error = capsys.readouterr().err.splitlines()
    assert len(error) == 1 and str(out / "planet-8" / "map.png") in error[0]


def test_default_summary_has_no_overrides(tmp_path):
    out = tmp_path/"planet"
    assert main(["7", "--level", "3", "--width", "32", "--out", str(out)]) == 0
    summary = json.loads((out/"summary.json").read_text(encoding="utf-8"))
    assert summary["settings_changes"] == {}
