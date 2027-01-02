"""The whole build, step by step: from a seed and settings to a planet."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from . import seafloor
from .boundaries import find_boundary
from .columns import ColumnTables, stretched_height
from .continents import draw_continents
from .crust import shape_crust
from .mesh import Mesh, unit_mesh
from .plates import draw_plates
from .settings import load_settings
from .sphere import ARC, CONTINENTAL, CONVERGENT, OCEANIC, Refused, arc_km, checked_seed, nearest_face_km, network, reach, wave_field, whole_number

REFERENCE_LEVEL = 6                              # plates and continents are laid out here, whatever level is asked for
_RELIEF_STREAM = (20261111, 7)                   # with the planet's seed, the seed of the relief's waves
_HALF_CORRELATION = 1.8954942670339809           # where sin(x)/x is a half
_FILE_FORMAT = 2                                 # .npz layout with height_m, sea_level_m and plate rotations


@dataclass(frozen=True)
class Planet:
    """A finished planet. Every array has one entry for each cell of `mesh`; heights are against the settings' datum, so
    use `elevation_m` for heights above the sea."""

    seed: int
    mesh: Mesh
    plate: np.ndarray                 # which plate each cell is on
    kind: np.ndarray                  # 0 oceanic crust, 1 continental, 2 island arc
    thickness_m: np.ndarray           # of the crust
    age_myr: np.ndarray               # of the sea floor; nan where there is none
    height_m: np.ndarray
    sea_level_m: float
    boundary_face: np.ndarray         # the mesh's faces between plates
    boundary_kind: np.ndarray         # -1 closing, 0 sliding, 1 opening
    opening_m_per_yr: np.ndarray
    sliding_m_per_yr: np.ndarray
    rotation_rad_per_yr: np.ndarray   # each plate's rotation
    settings: dict = field(repr=False)

    @property
    def elevation_m(self) -> np.ndarray:
        """Heights above the sea, negative under it."""
        return self.height_m - self.sea_level_m

    def _water_bodies(self) -> tuple[np.ndarray, np.ndarray, int]:
        """Split cells at or below sea level into the largest connected ocean and inland patches."""
        below = self.elevation_m <= 0.0
        water_cells = np.flatnonzero(below)
        if len(water_cells) == 0:
            empty = np.zeros(self.mesh.cells, dtype=bool)
            return empty, empty, 0
        index = np.full(self.mesh.cells, -1, dtype=np.int64)
        index[water_cells] = np.arange(len(water_cells), dtype=np.int64)
        left, right = self.mesh.faces[:, 0], self.mesh.faces[:, 1]
        both = below[left] & below[right]
        u, v = index[left[both]], index[right[both]]
        graph = csr_matrix(
            (np.ones(len(u), dtype=np.int8), (u, v)),
            shape=(len(water_cells), len(water_cells)),
        )
        count, labels = connected_components(graph, directed=False)
        areas = np.bincount(labels, weights=self.mesh.area_m2[water_cells])
        ocean_label = int(np.argmax(areas))
        ocean_mask = np.zeros(self.mesh.cells, dtype=bool)
        ocean_mask[water_cells[labels == ocean_label]] = True
        return ocean_mask, below & ~ocean_mask, int(count - 1)

    @property
    def ocean(self) -> np.ndarray:
        """Cells belonging to the ocean, meaning the largest connected body of water."""
        return self._water_bodies()[0]

    @property
    def inland_low_ground(self) -> np.ndarray:
        """Cells at or below sea level that are not connected to the ocean."""
        return self._water_bodies()[1]

    def summary(self) -> dict:
        """A few figures to compare with Earth's."""
        area, ocean = self.mesh.area_m2, self.kind == OCEANIC
        elevation = self.elevation_m
        _, inland_low, inland_patches = self._water_bodies()
        plates = np.bincount(self.plate, weights=area)/self.mesh.radius_m**2
        order = np.argsort(self.height_m, kind="stable")
        rank = np.cumsum(area[order])/area.sum()
        heights = {"%g%%" % (100*s): float(elevation[order][min(len(area) - 1, int(np.searchsorted(rank, s)))])
                   for s in (0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99)}
        speed = 0.5*self.mesh.face_length_m[self.boundary_face]*self.opening_m_per_yr
        sides = (self.kind[self.mesh.faces[self.boundary_face]] != CONTINENTAL).sum(axis=1)
        return {"land_share": float(area[elevation > 0.0].sum()/area.sum()),
                "inland_low_ground_patches": inland_patches,
                "inland_low_ground_share": float(area[inland_low].sum()/area.sum()),
                "highest_m": float(elevation.max()), "deepest_m": float(elevation.min()),
                "heights_by_share_of_the_surface_m": heights,
                "mean_sea_floor_age_myr": float((self.age_myr[ocean]*area[ocean]).sum()/area[ocean].sum()),
                "sea_floor_made_km2_per_yr": float((speed*sides)[self.boundary_kind == 1].sum()/1e6),
                "plates": int((plates > 0).sum()), "plates_larger_than_1_sr": int((plates > 1.0).sum())}

    def digest(self) -> str:
        """A fingerprint of every number in the planet: two planets with the same one are the same to the last bit."""
        out = hashlib.sha256()
        for name, value in (("plate", self.plate), ("kind", self.kind), ("thickness_m", self.thickness_m), ("age_myr", self.age_myr),
                            ("height_m", self.height_m), ("boundary_face", self.boundary_face), ("boundary_class", self.boundary_kind),
                            ("opening_m_per_yr", self.opening_m_per_yr), ("sliding_m_per_yr", self.sliding_m_per_yr)):
            value = np.ascontiguousarray(value)
            for part in (name, str(value.dtype), str(value.shape)):
                out.update(part.encode("utf-8"))
            out.update(value.tobytes())
        out.update(repr(float(self.sea_level_m)).encode("utf-8"))
        return out.hexdigest()

    def save(self, path) -> None:
        """Write everything to one .npz file, which `load_planet` or `numpy.load` reads."""
        m = self.mesh
        # Beyond uint64 NumPy would pickle an object array. The reader accepts decimal text too.
        seed = self.seed if self.seed < 2**64 else str(self.seed)
        np.savez_compressed(path, format_version=_FILE_FORMAT, seed=seed, level=m.level, radius_m=m.radius_m, points=m.points,
                            area_m2=m.area_m2, faces=m.faces, plate=self.plate, kind=self.kind, thickness_m=self.thickness_m, age_myr=self.age_myr,
                            height_m=self.height_m, sea_level_m=self.sea_level_m, elevation_m=self.elevation_m, boundary_face=self.boundary_face,
                            boundary_kind=self.boundary_kind, opening_m_per_yr=self.opening_m_per_yr, sliding_m_per_yr=self.sliding_m_per_yr,
                            rotation_rad_per_yr=self.rotation_rad_per_yr, settings=json.dumps(self.settings))


def load_planet(path) -> Planet:
    """Read back a planet written by `Planet.save`. Raises ValueError for files from older versions or with another mesh."""
    with np.load(path, allow_pickle=False) as saved:
        if "format_version" not in saved:
            raise ValueError("this planet file was saved by an older version of planetwright, before heights, sea level and "
                             "plate rotations were stored; build the planet again and save it")
        version = int(saved["format_version"])
        if version != _FILE_FORMAT:
            raise ValueError("planet file format %d is not supported; this version reads format %d" % (version, _FILE_FORMAT))
        level, radius = int(saved["level"]), float(saved["radius_m"])
        mesh = unit_mesh(level).scaled(radius)
        if not np.array_equal(mesh.points, saved["points"]) or not np.array_equal(mesh.faces, saved["faces"]):
            raise ValueError("the mesh in this planet file does not match level %d" % level)
        return Planet(seed=int(saved["seed"]), mesh=mesh, plate=saved["plate"], kind=saved["kind"], thickness_m=saved["thickness_m"],
                      age_myr=saved["age_myr"], height_m=saved["height_m"], sea_level_m=float(saved["sea_level_m"]),
                      boundary_face=saved["boundary_face"], boundary_kind=saved["boundary_kind"], opening_m_per_yr=saved["opening_m_per_yr"],
                      sliding_m_per_yr=saved["sliding_m_per_yr"], rotation_rad_per_yr=saved["rotation_rad_per_yr"],
                      settings=json.loads(str(saved["settings"])))


@lru_cache(maxsize=2)
def _unit_mesh(level):
    return unit_mesh(level)


@lru_cache(maxsize=4)
def _tables(columns_json):
    return ColumnTables(json.loads(columns_json))


def build_planet(seed: int, level: int = 6, settings=None) -> Planet:
    """Make the planet of a seed.

    `level` sets the detail: 6 is 40,962 cells about 120 km apart, and each level more is four times as many. The plates
    and continents are the same at every level. `settings` is anything `load_settings` takes. Raises `Refused` for the
    rare seed whose draw breaks a rule; nothing is patched up behind your back.
    """
    level = whole_number(level)
    if level is None or not 3 <= level <= 9:
        raise ValueError("the level must be a whole number from 3 to 9")
    seed = checked_seed(seed)
    settings = load_settings(settings)
    radius = float(settings["planet"]["radius_m"])
    reference = _unit_mesh(REFERENCE_LEVEL)
    mesh = _unit_mesh(level).scaled(radius)

    # 1. Plates: how many, how large, where, and how they move.
    plate_there, omega = draw_plates(seed, reference, radius, settings["plates"], settings["motions"])
    plate = _onto(mesh, reference, plate_there)
    # 2. Where they meet: opening, closing or sliding.
    boundary = find_boundary(mesh, plate, omega, settings["motions"])
    # 3. Continents, and the thickness of their crust.
    crust = settings["crust"]
    continents = draw_continents(seed, reference, plate_there, len(omega), settings["continents"], crust["thickness_noise"])
    land = continents.is_land_crust(mesh.points, plate)
    thickness = np.where(land, crust["thickness_mean_m"] + crust["thickness_sd_m"]*wave_field(continents.thickness_waves, mesh.points),
                         crust["oceanic_m"])
    thickness = np.maximum(thickness, crust["least_m"])
    kind = np.where(land, CONTINENTAL, OCEANIC).astype(np.int8)
    # 4. The sea floor's age, then belts, arcs, trenches and rifts.
    age = seafloor.sea_floor_ages(mesh, plate, kind, boundary)
    shaped = shape_crust(mesh, plate, kind, thickness, age, boundary, settings["belts"], crust["oceanic_m"])
    # 5. Heights, sediment and the sea.
    height, thickness, sea = _heights(seed, mesh, shaped, age, boundary, settings)
    return Planet(seed=seed, mesh=mesh, plate=plate, kind=shaped.kind, thickness_m=thickness, age_myr=age, height_m=height, sea_level_m=sea,
                  boundary_face=boundary.face, boundary_kind=boundary.kind, opening_m_per_yr=boundary.opening,
                  sliding_m_per_yr=boundary.sliding, rotation_rad_per_yr=omega, settings=settings)


def _onto(mesh, reference, plate):
    """The reference mesh's plates on another mesh: each cell takes its nearest reference cell's."""
    if mesh.level == reference.level:
        return plate.copy()
    distance, near = cKDTree(reference.points).query(mesh.points, k=2)
    tie = distance[:, 1] <= distance[:, 0]
    return plate[np.where(tie, near.min(axis=1), near[:, 0])]


def _heights(seed, mesh, crust, age, boundary, settings):
    kind, area, floor, sediment = crust.kind, mesh.area_m2, settings["sea_floor"], settings["sea_floor"]["sediment"]
    load, water = sediment["load"], float(settings["planet"]["ocean_volume_m3"])
    ocean, continental = kind == OCEANIC, kind == CONTINENTAL

    # Coasts where nothing goes under: the crust there was stretched thin when the ocean opened.
    coast = _quiet_coasts(mesh, kind, boundary)
    margin, inland, opened = _margins(mesh, kind, age, coast, settings["margins"])

    height = _column_heights(mesh, crust, settings["columns"])
    stable = continental & ~crust.strained & ~margin
    height[stable] += _relief(seed, mesh, stable, settings["relief"])
    thickness = crust.thickness.copy()
    edge, width = float(settings["margins"]["edge_crust_m"]), float(settings["margins"]["width_m"])
    for j in np.flatnonzero(margin):
        whole = float(crust.thickness[j])
        thickness[j] = min(whole, edge + (whole - edge)*inland[j]/width)
        height[j] = stretched_height(float(height[j]), whole/float(thickness[j]), whole, float(opened[j]), settings["margins"]["stretching"])

    # The sea floor: its depth by its age, trenches, and the lift of plateaus and of the floor as a whole.
    bare = np.where(ocean, -seafloor.depth_from_age(np.nan_to_num(age, nan=0.0), floor["depth_law"]) + crust.trench, 0.0)
    near, far = seafloor.floor_zones(mesh, kind, bare, age, floor)
    lift = np.where(ocean, float(floor["level_m"]), 0.0)
    lift[seafloor.plateaus(seed, mesh, kind, far, floor["plateaus"])] += float(floor["plateaus"]["height_m"])
    distance = np.full(mesh.cells, np.inf)
    distance[ocean] = nearest_face_km(mesh, coast, np.flatnonzero(ocean))
    by_law = np.zeros(mesh.cells)
    by_law[ocean] = seafloor.rise_m(seafloor.sediment_m(age[ocean], distance[ocean], sediment["predictor"]), load)

    # A first sea level, to know how much sediment the margins can hold below it.
    height[ocean] = bare[ocean] + by_law[ocean] + lift[ocean]
    if not np.isfinite(height).all():
        raise Refused("a cell has no height")
    first_sea = _sea_level(height, area, water)
    if not (height[ocean] < first_sea).all():
        raise Refused("the sea floor stands above the sea")
    uniform = {zone: float(seafloor.rise_m(np.array([float(sediment[zone])]), load)[0]) for zone in ("near_zone_m", "far_zone_m")}
    height[near] = bare[near] + lift[near] + uniform["near_zone_m"]
    height[far] = bare[far] + lift[far] + uniform["far_zone_m"]
    height[margin] = height[margin] + seafloor.rise_m(seafloor.fill_below(height[margin], first_sea, sediment["margin_m"], load), load)
    if not (height[ocean] < _sea_level(height, area, water)).all():
        raise Refused("the sea floor stands above the sea")

    # The open floor's sediment by the law instead of the uniform one, then rough ground, then the sea itself.
    height[far] = height[far] - uniform["far_zone_m"] + by_law[far]
    height = height + seafloor.roughness(seed, mesh, near | far, floor["roughness"])
    return height, thickness, _sea_level(height, area, water)


def _quiet_coasts(mesh, kind, boundary):
    """The faces between a continent and the sea floor where neither goes under the other."""
    a, b = kind[mesh.faces].T
    edge = ((a == CONTINENTAL) & (b == OCEANIC)) | ((a == OCEANIC) & (b == CONTINENTAL))
    edge[boundary.face[boundary.kind == CONVERGENT]] = False
    return np.flatnonzero(edge)


def _margins(mesh, kind, age, coast, spec):
    """The continental cells near a quiet coast, their distance from it, and the age of the oldest sea floor beside it."""
    continental = kind == CONTINENTAL
    faces = mesh.faces[coast]
    first_is_land = continental[faces[:, 0]]
    ashore, afloat = np.where(first_is_land, faces.T, faces.T[::-1])
    distance, nearest = reach(network(mesh, continental[mesh.faces].all(axis=1)), ashore)
    distance = distance + 0.5*float(np.median(mesh.distance_m))
    margin = continental & (distance < float(spec["width_m"]))
    oldest = np.full(mesh.cells, -np.inf)
    np.maximum.at(oldest, ashore, age[afloat])
    opened = np.full(mesh.cells, np.nan)
    opened[margin] = oldest[nearest[margin]]
    return margin, distance, opened


def _column_heights(mesh, crust, columns):
    """The heights of continents and arcs, by the weight of their columns. Oceanic cells are left as nan."""
    tables = _tables(json.dumps(columns, sort_keys=True))
    height = np.full(mesh.cells, np.nan)
    for j in np.flatnonzero(crust.strained):
        height[j] = tables.strained(float(crust.base[j]), float(crust.thickness[j]))
    classes = _age_classes(mesh, crust, [float(c["share"]) for c in tables.classes])
    for j in np.flatnonzero((crust.kind != OCEANIC) & ~crust.strained):
        height[j] = tables.stable(float(crust.thickness[j]), classes[j])
    return height


def _age_classes(mesh, crust, shares):
    """The age class of each cell of continent: the youngest lies nearest to oceans and belts, the oldest farthest from
    them, each class with its share of the area. Arcs and strained crust are active, class -1, and count as youngest."""
    if abs(sum(shares) - 1.0) > 1e-9 or min(shares) < 0.0:
        raise ValueError("the shares of the age classes must add up to one")
    active = (crust.kind == ARC) | crust.strained
    out = np.full(mesh.cells, -1)
    old = np.flatnonzero((crust.kind != OCEANIC) & ~active)
    source = (crust.kind == OCEANIC) | active
    distance = arc_km(cKDTree(mesh.points[source]).query(mesh.points[old])[0], mesh.radius_m)
    # Running sums, cell by cell, so that the result does not depend on how a library groups its additions.
    total = float(sum(mesh.area_m2[crust.kind != OCEANIC].tolist()))
    limits, run = [], 0.0
    for share in shares:
        run += share*total
        limits.append(run)
    limits[-1] = total
    limits = np.array(limits)
    area = mesh.area_m2[old]
    order = np.lexsort((old, distance))
    before = np.cumsum(np.concatenate([[float(sum(mesh.area_m2[active].tolist()))], area[order]]))[:-1]
    out[old[order]] = np.searchsorted(limits, before + 0.5*area[order], side="right")
    return out


def _relief(seed, mesh, stable, spec):
    """How far each cell of stable continent stands above or below its column: heights spread as Earth's are, laid by rank on
    a smooth random field whose values `half_km` apart are correlated by a half."""
    rng = np.random.default_rng([seed, *_RELIEF_STREAM])
    waves = int(spec["waves"])
    direction = rng.normal(size=(waves, 3))
    direction = direction/np.linalg.norm(direction, axis=1)[:, None]
    phase = rng.uniform(0.0, 2.0*np.pi, size=waves)
    k = _HALF_CORRELATION/(1e3*float(spec["half_km"])/mesh.radius_m)
    values = (np.sqrt(2.0/waves)*np.cos(k*(mesh.points @ direction.T) + phase).sum(axis=1))[stable]
    area = mesh.area_m2[stable]
    order = np.argsort(values, kind="stable")
    share = area[order]/area.sum()
    rank = np.empty(len(values))
    rank[order] = np.cumsum(share) - 0.5*share
    quantiles = np.asarray(spec["quantiles_m"], dtype=float)
    return float(spec["scale"])*np.interp(rank, np.linspace(0.0, 1.0, len(quantiles)), quantiles)


def _sea_level(height, area, volume_m3):
    """The level at which the hollows hold the planet's water, by halving."""
    low, high = float(height.min()), float(height.max()) + volume_m3/float(area.sum())
    for _ in range(200):
        middle = 0.5*(low + high)
        if float((np.maximum(middle - height, 0.0)*area).sum()) < volume_m3:
            low = middle
        else:
            high = middle
        if high - low <= 1e-9*max(1.0, abs(high)):
            break
    return 0.5*(low + high)
