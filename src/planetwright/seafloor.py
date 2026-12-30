"""Steps 5 and 6b: the age of the sea floor, its depth, and what lies on it: sediment, plateaus and rough ground."""
from __future__ import annotations

import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree
from scipy.special import sph_harm_y_all

from .sphere import CONTINENTAL, DIVERGENT, OCEANIC, Refused, nearest_face_km, reach

_PLATEAU_STREAM = (20261111, 5)    # with the planet's seed, the seed of the plateaus' places
_ROUGHNESS_OFFSET = 900000         # added to the planet's seed for the rough ground
_CHUNK = 2000


# Age

def sea_floor_ages(mesh, plate, kind, boundary):
    """Each oceanic cell's age in million years. Cells are ranked by how long the floor took to travel from the ridge that
    made it. The ages then follow the spread that a planet has when it makes and swallows sea floor at a steady rate
    (Parsons 1982): the oldest is twice the sea floor's area over the area made in a year."""
    ocean = kind == OCEANIC
    if not ocean.any():
        raise Refused("the planet has no sea floor")
    made = sea_floor_made(mesh, kind, boundary)
    if not made > 0.0:
        raise Refused("no plates move apart under the sea, so no sea floor is made")
    years = _travel_years(mesh, plate, ocean, boundary)
    cells = np.flatnonzero(ocean)
    if not np.isfinite(years[cells]).any():
        raise Refused("no ridge reaches the sea floor")
    order = cells[np.argsort(years[cells], kind="stable")]
    oldest = 2.0*float(mesh.area_m2[ocean].sum()/1e6)/made/1e6

    total = np.cumsum(mesh.area_m2[order])
    younger = total/total[-1]                                   # the share of the floor younger than each cell's far side
    x = np.sqrt(np.maximum(1.0 - np.concatenate([[0.0], younger[:-1]]), 0.0))
    y = np.sqrt(np.maximum(1.0 - younger, 0.0))
    age = np.full(mesh.cells, np.nan)
    age[order] = oldest*(1.0 - (2.0/3.0)*(x*x + x*y + y*y)/(x + y))
    return age


def sea_floor_made(mesh, kind, boundary):
    """The sea floor made at ridges, in km2 a year."""
    sides = (kind[mesh.faces[boundary.face]] != CONTINENTAL).astype(np.float64).sum(axis=1)
    made = 0.5*mesh.face_length_m[boundary.face]*boundary.opening*sides
    return float(made[boundary.kind == DIVERGENT].sum()/1e6)


def _travel_years(mesh, plate, ocean, boundary):
    """The years each oceanic cell took to come from its nearest ridge, along its own plate, at half the ridge's opening."""
    a, b = mesh.faces.T
    ridge = np.flatnonzero(boundary.kind == DIVERGENT)
    keep = (plate[a] == plate[b]) & ocean[a] & ocean[b]
    rows, cols, weight = [a[keep], b[keep]], [b[keep], a[keep]], [mesh.distance_m[keep]]*2
    nodes = mesh.cells + np.arange(len(ridge))                  # each ridge face is a place of its own, half a cell from both sides
    joined = np.zeros(len(ridge), dtype=bool)
    for side in (a, b):
        beside = side[boundary.face[ridge]]
        wet = ocean[beside]
        gap = 0.5*mesh.distance_m[boundary.face[ridge]]
        rows += [nodes[wet], beside[wet]]
        cols += [beside[wet], nodes[wet]]
        weight += [gap[wet], gap[wet]]
        joined |= wet
    total = mesh.cells + len(ridge)
    graph = csr_matrix((np.concatenate(weight), (np.concatenate(rows), np.concatenate(cols))), shape=(total, total))
    distance, nearest = reach(graph, nodes[joined])
    distance, nearest = distance[:mesh.cells], nearest[:mesh.cells]
    years = np.full(mesh.cells, np.inf)
    reached = ocean & (nearest >= 0)
    years[reached] = distance[reached]/(0.5*boundary.opening[ridge])[nearest[reached] - mesh.cells]
    return years


# Depth and sediment

def depth_from_age(age_myr, law):
    """How deep bare sea floor lies: it sinks as it cools (Stein and Stein 1992)."""
    t = np.asarray(age_myr, dtype=np.float64)
    young = law["ridge_m"] + law["root_m"]*np.sqrt(np.maximum(t, 0.0))
    old = law["asymptote_m"] - law["amplitude_m"]*np.exp(-law["rate_per_myr"]*t)
    return np.where(t <= law["switch_myr"], young, old)


def sediment_m(age_myr, distance_km, law):
    """The sediment on open sea floor, thicker on old floor and near continents (Dutkiewicz and others 2017)."""
    a = (np.minimum(age_myr, float(law["age_limit_myr"])) - float(law["age_mean_myr"]))/float(law["age_sd_myr"])
    d = (np.minimum(distance_km, float(law["distance_limit_km"])) - float(law["distance_mean_km"]))/float(law["distance_sd_km"])
    c = [float(v) for v in law["coefficients"]]
    return np.exp(c[0] + c[1]*a + c[2]*d + c[3]*a*a + c[4]*a*d + c[5]*d*d + c[6]*a**3 + c[7]*d**3)


def rise_m(sediment, load):
    """How far a thickness of sediment raises the sea floor, less than its thickness because its weight pushes the floor down."""
    s = np.asarray(sediment, dtype=float)
    out, on = np.zeros_like(s), s > 0.0
    t = s[on]
    pores = float(load["phi0"])*float(load["lambda_m"])/t*(-np.expm1(-t/float(load["lambda_m"])))
    rho_a, rho_g, rho_w = float(load["rho_ast"]), float(load["rho_grain"]), float(load["rho_w"])
    out[on] = (rho_a - (rho_g - (rho_g - rho_w)*pores))/(rho_a - rho_w)*t
    return out


def fill_below(height, sea_m, wanted_m, load):
    """The sediment laid on margins: as much as is wanted, or as much as fits below the sea."""
    out = np.zeros_like(height)
    full = height + rise_m(np.full(len(height), float(wanted_m)), load) <= sea_m
    out[full] = float(wanted_m)
    part = ~full & (height < sea_m)
    low, high = np.zeros(int(part.sum())), np.full(int(part.sum()), float(wanted_m))
    while len(low) and (high - low).max() > 1e-6:
        middle = 0.5*(low + high)
        fits = height[part] + rise_m(middle, load) <= sea_m
        low, high = np.where(fits, middle, low), np.where(fits, high, middle)
    out[part] = low
    return out


def floor_zones(mesh, kind, floor_m, age_myr, spec):
    """The sea floor near land and the open sea floor, leaving out trenches."""
    ocean = kind == OCEANIC
    depth = depth_from_age(np.nan_to_num(age_myr, nan=0.0), spec["depth_law"])
    trench = ocean & (floor_m + depth < float(spec["sediment"]["trench_below_m"]))
    distance = np.full(mesh.cells, np.inf)
    shore = np.flatnonzero(ocean[mesh.faces[:, 0]] != ocean[mesh.faces[:, 1]])
    distance[ocean] = nearest_face_km(mesh, shore, np.flatnonzero(ocean))
    near = distance <= float(spec["sediment"]["near_zone_km"])
    return ocean & ~trench & near, ocean & ~trench & ~near


# Plateaus and rough ground

def plateaus(seed, mesh, kind, open_floor, spec):
    """The cells of oceanic plateaus: discs of one size round random points, together a set part of the sea floor."""
    cells, area = np.flatnonzero(open_floor), mesh.area_m2[open_floor]
    wanted = float(spec["part"])*float(mesh.area_m2[kind == OCEANIC].sum())
    out = np.zeros(mesh.cells, dtype=bool)
    if wanted == 0.0 or int(spec["count"]) == 0:
        return out
    if not wanted < float(area.sum()):
        raise Refused("the open sea floor is too small for its plateaus")
    rng = np.random.default_rng([seed, *_PLATEAU_STREAM])
    points = rng.normal(size=(int(spec["candidates"]), 3))
    points = points/np.linalg.norm(points, axis=1)[:, None]
    centres = points[open_floor[cKDTree(mesh.points).query(points)[1]]][:int(spec["count"])]
    if len(centres) < int(spec["count"]):
        raise Refused("too few of the points drawn for plateaus fall on open sea floor")
    distance = cKDTree(centres).query(mesh.points[cells])[0]
    order = np.lexsort((cells, distance))
    before = np.cumsum(area[order]) - area[order]
    out[cells[order[before + 0.5*area[order] < wanted]]] = True
    return out


def roughness(seed, mesh, where, spec):
    """Random hills and hollows on the cells of `where`, their mean zero and their spread `rms_m`. The power falls with
    the wavenumber, over spherical harmonics from `lowest_degree` to `highest_degree`."""
    out = np.zeros(mesh.cells)
    if float(spec["rms_m"]) == 0.0 or not where.any():
        return out
    low, high = int(spec["lowest_degree"]), int(spec["highest_degree"])
    rng = np.random.default_rng(seed + _ROUGHNESS_OFFSET)
    drawn = {l: rng.standard_normal(2*l + 1) for l in range(low, high + 1)}
    # Only these cells contribute to the weighted mean and the result.
    points = mesh.points[where]
    p = points/np.linalg.norm(points, axis=1)[:, None]
    theta, phi = np.arccos(np.clip(p[:, 2], -1.0, 1.0)), np.arctan2(p[:, 1], p[:, 0])
    field = np.empty(len(points))
    for start in range(0, len(points), _CHUNK):
        part = slice(start, start + _CHUNK)
        y = sph_harm_y_all(high, high, theta[part], phi[part])
        total = 0
        for l, c in drawn.items():
            one = c[l]*np.real(y[l, 0]) + math.sqrt(2.0)*(c[l + 1:] @ np.real(y[l, 1:l + 1]) + c[:l][::-1] @ np.imag(y[l, 1:l + 1]))
            total = total + math.sqrt(1.0/(math.sqrt(l*(l + 1.0))*(2*l + 1)))*one
        field[part] = total
    weight = mesh.area_m2[where]/mesh.area_m2[where].sum()
    centred = field - float((weight*field).sum())
    out[where] = centred*float(spec["rms_m"])/float(math.sqrt(float((weight*centred*centred).sum())))
    return out
