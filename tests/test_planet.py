import hashlib
import json
from importlib import resources

import numpy as np
import pytest

from planetwright import Refused, build_planet, default_settings, load_settings
from planetwright.columns import ColumnTables, stretched_height
from planetwright.mesh import unit_mesh
from planetwright.plates import _whole_cells, draw_areas
from planetwright.seafloor import depth_from_age, fill_below, rise_m
from planetwright.sphere import FOUR_PI, network, reach, stream


@pytest.mark.parametrize("a, b, expected", [(5, 6, [1, 0, 0]), (6, 5, [0, 2, 0])])
def test_split_cells_keep_the_most_area_when_the_number_of_changes_ties(a, b, expected):
    # The last cell sets the smallest possible worst error at 7. Either of the
    # first two can leave plate 0, but moving the 5:4 split loses less area.
    shares = np.array([[a, 9 - a, 0, 0], [b, 0, 9 - b, 0], [8, 0, 0, 7]], dtype=float)
    owner = _whole_cells(shares, shares.sum(axis=1), shares.sum(axis=0))
    np.testing.assert_array_equal(owner, expected)


def test_mesh_covers_the_sphere():
    mesh = unit_mesh(4)
    assert mesh.cells == 10*4**4 + 2 and len(mesh.faces) == 30*4**4
    assert mesh.area_m2.sum() == pytest.approx(FOUR_PI, rel=1e-12)
    assert sorted(set(np.bincount(mesh.faces.ravel()))) == [5, 6]
    assert mesh.scaled(2.0).area_m2.sum() == pytest.approx(4.0*FOUR_PI, rel=1e-12)


@pytest.mark.parametrize("seed", range(5))
def test_plate_areas_fill_the_sphere(seed):
    spec = default_settings()["plates"]
    areas = draw_areas(stream(seed, "plates"), spec)
    assert len(areas) == 48 and areas.sum() == pytest.approx(FOUR_PI, rel=1e-12)
    assert areas[7:].min() >= spec["smallest_sr"] and areas[7:].max() <= areas[:7].min()


def test_reach_takes_the_lowest_of_equal_sources():
    mesh = unit_mesh(2)
    everywhere = network(mesh, np.ones(len(mesh.faces), dtype=bool))
    distance, nearest = reach(everywhere, [5, 9])
    assert distance[5] == 0.0 and nearest[9] == 9 and set(nearest) == {5, 9}
    alone_5, alone_9 = reach(everywhere, [5])[0], reach(everywhere, [9])[0]
    assert np.array_equal(distance, np.minimum(alone_5, alone_9))
    assert (nearest[alone_5 == alone_9] == 5).all()


def test_sea_floor_law():
    law = default_settings()["sea_floor"]["depth_law"]
    assert depth_from_age(0.0, law) == 2600.0
    assert np.all(np.diff(depth_from_age(np.arange(0.0, 200.0), law)) > 0.0)


def test_sediment_raises_the_floor_by_less_than_its_thickness():
    load = default_settings()["sea_floor"]["sediment"]["load"]
    s = np.array([0.0, 10.0, 500.0, 5000.0])
    assert rise_m(s, load)[0] == 0.0 and np.all(rise_m(s, load)[1:] < s[1:])
    height = np.array([-9000.0, -500.0, 10.0])
    laid = fill_below(height, 0.0, 3044.0, load)
    assert laid[0] == 3044.0 and laid[2] == 0.0
    assert height[1] + rise_m(laid, load)[1] == pytest.approx(0.0, abs=1e-5)


def test_columns():
    settings = default_settings()
    tables = ColumnTables(settings["columns"])
    levels = [tables.stable(35000.0, one) for one in range(8)]
    assert max(levels) - min(levels) < 1e-3                                # one height whatever the age
    assert tables.stable(45000.0, 0) > tables.stable(38000.0, 0)
    assert tables.strained(40000.0, 60000.0) > tables.strained(40000.0, 40000.0) > tables.strained(40000.0, 30000.0)
    stretching = settings["margins"]["stretching"]
    assert stretched_height(500.0, 1.0, 40000.0, 100.0, stretching) == pytest.approx(500.0)
    assert stretched_height(500.0, 2.0, 40000.0, 100.0, stretching) < stretched_height(500.0, 2.0, 40000.0, 10.0, stretching) < 0.0


def test_planet_is_whole(planet):
    area, ocean = planet.mesh.area_m2, planet.kind == 0
    assert np.isfinite(planet.height_m).all() and set(np.unique(planet.kind)) <= {0, 1, 2}
    assert np.isfinite(planet.age_myr[ocean]).all() and planet.age_myr[ocean].min() >= 0.0
    assert np.isnan(planet.age_myr[planet.kind == 1]).all()
    assert len(np.unique(planet.plate)) == 48
    water = (np.maximum(planet.sea_level_m - planet.height_m, 0.0)*area).sum()
    assert water == pytest.approx(planet.settings["planet"]["ocean_volume_m3"], rel=1e-9)
    assert 0.1 < planet.summary()["land_share"] < 0.4


def test_same_seed_same_planet_and_other_seed_other_planet(planet):
    assert build_planet(8, level=5).digest() == planet.digest() != build_planet(9, level=5).digest()


def test_numpy_integers_give_the_same_planet(planet):
    other = build_planet(np.int64(8), level=np.uint32(5))
    assert type(other.seed) is int and type(other.mesh.level) is int
    assert other.digest() == planet.digest()
    assert stream(np.uint64(8), "plates").random() == stream(8, "plates").random()


def test_levels_share_their_plates():
    # The first cells of a finer mesh are the cells of the coarser one.
    coarse, fine = build_planet(8, level=4), build_planet(8, level=5)
    assert np.array_equal(coarse.plate, fine.plate[:coarse.mesh.cells])


def test_save_and_load_give_back_the_same_planet(tmp_path):
    from planetwright import load_planet, render
    from planetwright.coasts import coastlines

    planet = build_planet(8, level=4)
    path = tmp_path/"planet.npz"
    planet.save(path)
    with np.load(path) as saved:
        assert int(saved["format_version"]) == 2
        assert saved["seed"].dtype.kind in "iu"
        assert np.array_equal(saved["height_m"], planet.height_m)
        assert float(saved["sea_level_m"]) == planet.sea_level_m
        assert np.array_equal(saved["rotation_rad_per_yr"], planet.rotation_rad_per_yr)
    loaded = load_planet(path)
    assert loaded.digest() == planet.digest()
    assert loaded.seed == planet.seed and loaded.mesh.level == planet.mesh.level
    assert loaded.mesh.radius_m == planet.mesh.radius_m
    assert np.array_equal(loaded.rotation_rad_per_yr, planet.rotation_rad_per_yr)
    assert np.array_equal(loaded.elevation_m, planet.elevation_m)
    assert loaded.settings == planet.settings
    directions = render.map_directions(64)
    assert np.array_equal(render.picture(planet, directions), render.picture(loaded, directions))
    grey, low, high = render.height_map(planet, 64)
    loaded_grey, loaded_low, loaded_high = render.height_map(loaded, 64)
    assert np.array_equal(grey, loaded_grey) and (low, high) == (loaded_low, loaded_high)
    assert coastlines(loaded) == coastlines(planet)


def test_seed_larger_than_uint64_round_trips_without_pickle(tmp_path):
    from planetwright import load_planet

    planet = build_planet(2**70, level=3)
    path = tmp_path/"large-seed.npz"
    planet.save(path)
    with np.load(path, allow_pickle=False) as saved:
        assert int(saved["seed"]) == 2**70
    loaded = load_planet(path)
    assert loaded.seed == 2**70 and loaded.digest() == planet.digest()


def test_each_plate_has_a_rotation(planet):
    assert planet.rotation_rad_per_yr.shape == (len(np.unique(planet.plate)), 3)
    assert np.isfinite(planet.rotation_rad_per_yr).all()


def test_loading_an_older_file_explains_the_problem(tmp_path):
    from planetwright import load_planet

    path = tmp_path/"old.npz"
    np.savez_compressed(path, seed=8, level=4, radius_m=1.0, plate=np.zeros(1, dtype=np.int64))
    with pytest.raises(ValueError, match="older version"):
        load_planet(path)


def test_more_water_less_land(planet):
    wetter = build_planet(8, level=5, settings={"planet": {"ocean_volume_m3": 1.6e18}})
    assert wetter.summary()["land_share"] < planet.summary()["land_share"]
    assert np.array_equal(wetter.plate, planet.plate)


@pytest.mark.parametrize("changes, message", [
    ({"plates": {"large_count": 0}}, "plates.large_count"),
    ({"plates": {"small_count": 2.5}}, "plates.small_count"),
    ({"plates": {"small_count": 1, "large_share": 0.99}}, "plates.small_count"),
    ({"plates": {"large_share": 0.1}}, "plates.large_share"),
    ({"plates": {"large_count": 4, "small_count": 4, "large_share": 0.5}}, "plates.large_share"),
    ({"plates": {"smallest_sr": 0.07}}, "plates.smallest_sr"),
    ({"plates": {"large_count": 1, "large_share": 0.75, "small_count": 4,
                 "smallest_sr": FOUR_PI/16}}, "plates.smallest_sr"),
    ({"continents": {"share": 0.7}}, "continents.carrier_fill_bound"),
    ({"belts": {"saturation_m": 60000}}, "belts.collision.ceiling_m"),
    ({"belts": {"andean": {"ceiling_m": 46000}}}, "belts.andean.ceiling_m"),
])
def test_impossible_settings_fail_before_the_draw(changes, message):
    with pytest.raises(ValueError, match=message) as error:
        load_settings(changes)
    assert not isinstance(error.value, Refused)


def test_settings_are_checked_after_merging_a_file(tmp_path):
    path = tmp_path/"world.json"
    path.write_text(json.dumps({"continents": {"share": 0.7, "carrier_fill_bound": 0.7},
                                "belts": {"saturation_m": 100000, "andean": {"ceiling_m": 46000}}}))
    settings = load_settings(path)
    assert settings["continents"]["share"] == 0.7
    assert settings["belts"]["andean"]["ceiling_m"] == 46000


def test_a_planet_too_dry_is_refused():
    with pytest.raises(Refused, match="above the sea"):
        build_planet(8, level=4, settings={"planet": {"ocean_volume_m3": 1e16}})


@pytest.mark.parametrize("changes, message", [({"planet": {"radus_m": 1.0}}, "unknown setting: planet.radus_m"),
                                              ({"planet": 3}, "must be a group"), ({"planet": {"radius_m": "big"}}, "must be a number")])
def test_bad_settings_are_errors(changes, message):
    with pytest.raises(ValueError, match=message):
        load_settings(changes)


@pytest.mark.parametrize("seed, level", [
    (-1, 4), (1.5, 4), (9.0, 4), (True, 4), (np.bool_(True), 4), ("9", 4),
    (1, 2), (1, "6"), (1, 4.0), (1, True), (1, np.bool_(True)), (1, np.int64(10)),
])
def test_bad_seeds_and_levels_are_errors(seed, level):
    with pytest.raises(ValueError):
        build_planet(seed, level)


def test_ridge_data_is_the_published_file():
    data = resources.files("planetwright").joinpath("data/ridge_density.txt").read_bytes()
    assert hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() == "31ef21704b98f05ce7a7ef08cde0a45f2c6d05a5b7f0e85b9e658be84df3f54a"


def test_settings_are_plain_json():
    assert json.loads(json.dumps(default_settings())) == default_settings()
