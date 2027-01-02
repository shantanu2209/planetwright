import json

import numpy as np
import pytest
from scipy.io import netcdf_file

from planetwright import __version__, build_planet, cli
from planetwright.render import write_netcdf


def test_write_netcdf_roundtrip_and_accuracy(tmp_path):
    planet = build_planet(seed=42, level=4)
    path = tmp_path / "planet.nc"
    write_netcdf(path, planet, step_deg=1.0)

    with netcdf_file(path, "r") as ds:
        assert ds.Conventions == b"CF-1.8"
        assert int(ds.seed) == 42
        assert ds.version == __version__.encode("utf-8")
        assert float(ds.planet_radius_m) == pytest.approx(float(planet.mesh.radius_m))
        assert ds.dimensions == {"lat": 180, "lon": 360}
        lat = ds.variables["lat"][:].copy()
        lon = ds.variables["lon"][:].copy()
        elev = ds.variables["elevation"][:].copy()
        land = ds.variables["land"][:].copy()
        crust = ds.variables["crust_kind"][:].copy()
        plate = ds.variables["plate"][:].copy()
        age = ds.variables["seafloor_age"][:].copy()

        assert ds.variables["lat"].units == b"degrees_north"
        assert ds.variables["lon"].units == b"degrees_east"
        assert ds.variables["elevation"].units == b"m"
        assert ds.variables["elevation"].long_name
        assert ds.variables["land"].units == b"1"
        assert ds.variables["land"].long_name
        assert ds.variables["crust_kind"].units == b"1"
        assert ds.variables["crust_kind"].long_name
        assert ds.variables["plate"].units == b"1"
        assert ds.variables["plate"].long_name
        assert ds.variables["seafloor_age"].units == b"Myr"
        assert ds.variables["seafloor_age"].long_name

    assert lat.shape == (180,)
    assert lon.shape == (360,)
    assert elev.shape == (180, 360)
    assert np.all(np.isfinite(elev))
    assert set(np.unique(land)).issubset({0, 1})
    assert np.array_equal(land, (elev > 0.0).astype(np.int8))
    assert set(np.unique(crust)).issubset(set(np.unique(planet.kind)))
    assert set(np.unique(plate)).issubset(set(np.unique(planet.plate)))
    assert np.any(np.isfinite(age)) and np.any(np.isnan(age))
    assert float(lat.min()) > -90.0 and float(lat.max()) < 90.0
    assert float(lon.min()) > -180.0 and float(lon.max()) < 180.0

    weights = np.cos(np.radians(lat))[:, None]
    grid_mean = float((elev * weights).sum() / (weights.sum() * len(lon)))
    mesh_w = planet.mesh.area_m2 / planet.mesh.area_m2.sum()
    mesh_mean = float((planet.elevation_m * mesh_w).sum())
    assert abs(grid_mean - mesh_mean) < 15.0

    grid_land = float(((elev > 0.0) * weights).sum() / (weights.sum() * len(lon)))
    mesh_land = float(((planet.elevation_m > 0.0) * mesh_w).sum())
    assert abs(grid_land - mesh_land) < 0.03


@pytest.mark.parametrize("bad_step", [0.0, -1.0, 91.0, float("nan")])
def test_write_netcdf_rejects_invalid_step(tmp_path, bad_step):
    planet = build_planet(seed=42, level=3)
    with pytest.raises(ValueError, match="step in degrees"):
        write_netcdf(tmp_path / "bad.nc", planet, step_deg=bad_step)


def test_cli_netcdf_optional_file_lifecycle(tmp_path):
    out = tmp_path / "p42"
    assert cli.main(["42", "--level", "4", "--width", "64", "--out", str(out), "--netcdf", "2.0"]) == 0
    nc_path = out / "planet.nc"
    assert nc_path.is_file()
    with netcdf_file(nc_path, "r") as ds:
        assert ds.dimensions == {"lat": 90, "lon": 180}
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert "planet.nc" in summary["optional_files"]

    # Re-running without --netcdf removes the previously generated planet.nc.
    assert cli.main(["42", "--level", "4", "--width", "64", "--out", str(out)]) == 0
    assert not nc_path.exists()
