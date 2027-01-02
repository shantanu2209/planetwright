"""Tests for distinguishing the ocean from low ground below sea level inland."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from planetwright import build_planet, render


def _neighbours(mesh) -> list[list[int]]:
    adj: list[list[int]] = [[] for _ in range(mesh.cells)]
    for a, b in mesh.faces:
        adj[int(a)].append(int(b))
        adj[int(b)].append(int(a))
    return adj


def test_planet_7_ocean_and_inland_low_ground():
    planet = build_planet(7)
    below = planet.elevation_m <= 0.0
    ocean = planet.ocean
    inland = planet.inland_low_ground

    assert np.array_equal(ocean | inland, below)
    assert not (ocean & inland).any()
    assert planet.mesh.area_m2[ocean].sum() > planet.mesh.area_m2[inland].sum()

    summary = planet.summary()
    assert summary["inland_low_ground_patches"] == 25
    assert summary["inland_low_ground_share"] == pytest.approx(0.01393, abs=0.001)
    assert float(planet.elevation_m[inland].min()) == pytest.approx(-1144.7, abs=1.0)


def test_two_seas_joined_by_one_cell_count_as_one():
    base = build_planet(7, level=3)
    mesh = base.mesh
    adj = _neighbours(mesh)

    # Start with all cells above sea level (+500 m).
    heights = np.full(mesh.cells, base.sea_level_m + 500.0, dtype=float)

    # Pick a bridge cell and two distinct non-adjacent neighbours to seed two basins.
    bridge = 0
    nbrs = adj[bridge]
    seed_a = nbrs[0]
    seed_b = next(n for n in nbrs[1:] if n not in adj[seed_a])

    # Build a larger sea around seed_a (3 cells) and a smaller sea around seed_b (1 cell),
    # separated by land except for the single bridge cell.
    sea_a = {seed_a}
    for n in adj[seed_a]:
        if n != bridge and n != seed_b and seed_b not in adj[n]:
            sea_a.add(n)
            if len(sea_a) >= 3:
                break
    sea_b = {seed_b}

    for c in sea_a | sea_b:
        heights[c] = base.sea_level_m - 200.0

    # Without the bridge cell below sea level, sea_b is a separate inland patch.
    separated = replace(base, height_m=heights.copy())
    assert separated.summary()["inland_low_ground_patches"] == 1
    assert separated.ocean[seed_a] and not separated.ocean[seed_b]
    assert separated.inland_low_ground[seed_b]

    # Lowering the single bridge cell joins the two seas into one ocean.
    heights[bridge] = base.sea_level_m - 10.0
    joined = replace(base, height_m=heights)
    assert joined.summary()["inland_low_ground_patches"] == 0
    assert joined.summary()["inland_low_ground_share"] == 0.0
    assert joined.ocean[seed_a] and joined.ocean[bridge] and joined.ocean[seed_b]
    assert not joined.inland_low_ground.any()


def test_all_land_planet_has_no_ocean_or_inland_patches():
    base = build_planet(7, level=3)
    all_land = replace(base, height_m=np.full(base.mesh.cells, base.sea_level_m + 100.0))
    assert not all_land.ocean.any()
    assert not all_land.inland_low_ground.any()
    summary = all_land.summary()
    assert summary["inland_low_ground_patches"] == 0
    assert summary["inland_low_ground_share"] == 0.0


def test_picture_colours_inland_low_ground_differently_from_ocean():
    planet = build_planet(7, level=4)
    inland_cells = np.flatnonzero(planet.inland_low_ground)
    ocean_cells = np.flatnonzero(planet.ocean)
    assert len(inland_cells) > 0 and len(ocean_cells) > 0

    # Sample directions aimed directly at an inland low-ground cell and an ocean cell
    # (2x2 grid so np.gradient works cleanly).
    inland_dir = planet.mesh.points[inland_cells[0]]
    ocean_dir = planet.mesh.points[ocean_cells[0]]
    directions = np.array([[inland_dir, inland_dir], [ocean_dir, ocean_dir]])
    pixels = render.picture(planet, directions)

    inland_rgb = pixels[0, 0]
    ocean_rgb = pixels[1, 0]
    # Ocean is blue-dominant (B > R); inland low ground is ochre-olive (R > B).
    assert int(ocean_rgb[2]) > int(ocean_rgb[0])
    assert int(inland_rgb[0]) > int(inland_rgb[2])
