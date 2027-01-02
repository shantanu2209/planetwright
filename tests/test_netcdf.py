import json

import numpy as np
import pytest
from scipy.io import netcdf_file

from planetwright import build_planet, cli
from planetwright.render import write_netcdf


def test_write_netcdf_roundtrip_and_accuracy(tmp_path):
    planet = build_planet(seed=42, level=4)
    path = tmp_path / "planet.nc"
    write_netcdf(path, planet, width=360)

    with netcdf_file(path, "r") as ds:
        assert ds.Conventions == b"CF-1.8"
        assert ds.dimensions == {"lat": 180, "lon": 360}
        lat = ds.variables["lat"][:].copy()
        lon = ds.variables["lon"][:].copy()
        elev = ds.variables["elevation"][:].copy()
        assert ds.variables["lat"].units == b"degrees_north"
        assert ds.variables["lon"].units == b"degrees_east"
        assert ds.variables["elevation"].units == b"m"

    assert lat.shape == (180,)
    assert lon.shape == (360,)
    assert elev.shape == (180, 360)
    assert np.all(np.isfinite(elev))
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


def test_write_netcdf_rejects_tiny_width(tmp_path):
    planet = build_planet(seed=42, level=3)
    with pytest.raises(ValueError, match="width >= 2"):
        write_netcdf(tmp_path / "bad.nc", planet, width=1)


def test_cli_netcdf_optional_file_lifecycle(tmp_path):
    out = tmp_path / "p42"
    assert cli.main(["42", "--level", "4", "--width", "64", "--out", str(out), "--netcdf"]) == 0
    nc_path = out / "planet.nc"
    assert nc_path.is_file()
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert "planet.nc" in summary["optional_files"]

    # Re-running without --netcdf removes the previously generated planet.nc.
    assert cli.main(["42", "--level", "4", "--width", "64", "--out", str(out)]) == 0
    assert not nc_path.exists()
