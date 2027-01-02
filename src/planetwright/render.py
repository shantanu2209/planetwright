"""Pictures and height maps of a finished planet, as PNG files. Colours show height alone: there is no climate yet."""
from __future__ import annotations

import math
import struct
import zlib

import numpy as np
from scipy.io import netcdf_file
from scipy.spatial import cKDTree

from . import __version__

# height above the sea in m, then red, green and blue
_COLOURS = np.array([(-11000, 8, 20, 48), (-6000, 14, 40, 84), (-4500, 24, 66, 120), (-3000, 44, 98, 156), (-1000, 84, 146, 190),
                     (-200, 134, 188, 214), (-1, 172, 214, 226), (0, 98, 138, 84), (300, 134, 160, 96), (800, 184, 180, 122),
                     (1500, 178, 146, 100), (2500, 146, 110, 84), (4000, 178, 166, 160), (6000, 246, 246, 246)], dtype=float)


def map_directions(width: int) -> np.ndarray:
    """The direction of each pixel of a map twice as wide as it is high, with north at the top."""
    height = width//2
    lon = (np.arange(width) + 0.5)/width*2.0*np.pi - np.pi
    lat = np.pi/2.0 - (np.arange(height) + 0.5)/height*np.pi
    lon, lat = np.meshgrid(lon, lat)
    return np.stack([np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)], axis=-1)


def sinusoidal_directions(width: int) -> np.ndarray:
    """Equal-area sinusoidal map, north up, with nan beyond the curved edges."""
    height = width//2
    x = (np.arange(width) + 0.5)/width*2.0*np.pi - np.pi
    lat = np.pi/2.0 - (np.arange(height) + 0.5)/height*np.pi
    x, lat = np.meshgrid(x, lat)
    # A parallel is cos(latitude) times as long as the equator.
    lon = x/np.cos(lat)
    directions = np.stack([np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)], axis=-1)
    directions[np.abs(lon) > np.pi] = np.nan
    return directions


def globe_directions(size: int, longitude: float = 0.0, latitude: float = 20.0) -> np.ndarray:
    """The direction of each pixel of a globe seen from far above a place; nan outside the globe."""
    axis = (np.arange(size) + 0.5)/size*2.1 - 1.05
    x, y = np.meshgrid(axis, -axis)
    with np.errstate(invalid="ignore"):
        z = np.sqrt(1.0 - x*x - y*y)
    lon, lat = np.radians(longitude), np.radians(latitude)
    east = np.array([-np.sin(lon), np.cos(lon), 0.0])
    up = np.array([np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)])
    return x[..., None]*east + y[..., None]*np.cross(up, east) + z[..., None]*up


def sample(planet, directions, values=None) -> np.ndarray:
    """A quantity of the planet, its elevation unless another is given, blended between the three nearest cells."""
    values = planet.elevation_m if values is None else values
    flat = directions.reshape(-1, 3)
    seen = np.isfinite(flat[:, 0])
    distance, cell = cKDTree(planet.mesh.points).query(flat[seen], k=3)
    weight = 1.0/np.maximum(distance, 1e-9)**2
    out = np.full(len(flat), np.nan)
    out[seen] = (values[cell]*weight).sum(axis=1)/weight.sum(axis=1)
    return out.reshape(directions.shape[:-1])


def nearest(planet, directions, values) -> np.ndarray:
    """A quantity of the planet taken from the single nearest cell (no blending)."""
    flat = directions.reshape(-1, 3)
    seen = np.isfinite(flat[:, 0])
    _, cell = cKDTree(planet.mesh.points).query(flat[seen], k=1)
    fill = np.nan if np.issubdtype(values.dtype, np.floating) else 0
    out = np.full(len(flat), fill, dtype=values.dtype)
    out[seen] = values[cell]
    return out.reshape(directions.shape[:-1])


def grid_directions(width: int, height: int) -> np.ndarray:
    """Directions on a regular longitude/latitude grid of arbitrary width and height."""
    lon = (np.arange(width) + 0.5) / width * 2.0 * np.pi - np.pi
    lat = np.pi / 2.0 - (np.arange(height) + 0.5) / height * np.pi
    lon, lat = np.meshgrid(lon, lat)
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=-1)
    """A quantity of the planet, its elevation unless another is given, blended between the three nearest cells."""
    values = planet.elevation_m if values is None else values
    flat = directions.reshape(-1, 3)
    seen = np.isfinite(flat[:, 0])
    distance, cell = cKDTree(planet.mesh.points).query(flat[seen], k=3)
    weight = 1.0/np.maximum(distance, 1e-9)**2
    out = np.full(len(flat), np.nan)
    out[seen] = (values[cell]*weight).sum(axis=1)/weight.sum(axis=1)
    return out.reshape(directions.shape[:-1])


def picture(planet, directions) -> np.ndarray:
    """A coloured picture, shaded as if lit from the upper left."""
    height = sample(planet, directions)
    seen = np.isfinite(height)
    filled = np.where(seen, height, 0.0)
    colour = np.stack([np.interp(filled, _COLOURS[:, 0], _COLOURS[:, i]) for i in (1, 2, 3)], axis=-1)
    down, right = np.gradient(filled)
    metres = 2.0*np.pi*planet.mesh.radius_m/directions.shape[1]      # about one pixel on the ground
    slope = (right + down)/metres*np.where(filled > 0.0, 35.0, 12.0)
    colour *= (1.0 + 0.35*np.tanh(slope))[..., None]
    colour[~seen] = 255.0
    return np.clip(colour, 0.0, 255.0).astype(np.uint8)


def seafloor_age_picture(planet, directions):
    """Colour sea-floor age from red (new) to blue (old), with grey where no age exists.

    Preserve the nearest cell's sea-floor mask, and blend only finite ages at
    the three nearest cells. Otherwise a single continental neighbour would
    erase a coastal sea-floor pixel, or blending would paint onto the continent.
    Return the picture and the maximum age used for its colour scale, in Myr.
    """
    ages = planet.age_myr
    finite = np.isfinite(ages)
    oldest = float(ages[finite].max()) if finite.any() else 0.0
    flat = directions.reshape(-1, 3)
    seen = np.isfinite(flat).all(axis=1)
    distance, cell = cKDTree(planet.mesh.points).query(flat[seen], k=3)
    known = finite[cell]
    weight = np.where(known, 1.0/np.maximum(distance, 1e-9)**2, 0.0)
    # Choose the valid pixels before division: their nearest cell is finite.
    ocean = known[:, 0]
    mean = (np.where(known, ages[cell], 0.0)*weight)[ocean].sum(axis=1)/weight[ocean].sum(axis=1)
    fraction = np.clip(mean/oldest, 0.0, 1.0) if oldest else np.zeros_like(mean)
    # Chosen visual colours, not geological parameters.
    young, old = np.array([220., 60., 40.]), np.array([30., 80., 180.])
    colour = np.full((len(flat), 3), 220, dtype=np.uint8)
    colour[np.flatnonzero(seen)[ocean]] = np.round(young + fraction[:, None]*(old - young)).astype(np.uint8)
    return colour.reshape(*directions.shape[:-1], 3), oldest


def height_map(planet, width: int):
    """A 16-bit grey map of height, and the heights in m above the sea that black and white stand for."""
    height = sample(planet, map_directions(width))
    low, high = float(height.min()), float(height.max())
    return np.round((height - low)/(high - low)*65535.0).astype(np.uint16), low, high


def write_png(path, pixels) -> None:
    """Write an array as a PNG: (rows, columns, 3) of 8 bits for colour, or (rows, columns) of 16 bits for grey."""
    grey = pixels.ndim == 2 and pixels.dtype == np.uint16
    if not grey and not (pixels.ndim == 3 and pixels.shape[2] == 3 and pixels.dtype == np.uint8):
        raise ValueError("a picture is 8-bit red, green and blue, or 16-bit grey")
    rows = pixels.astype(">u2") if grey else pixels
    raw = np.frombuffer(rows.tobytes(), dtype=np.uint8).reshape(len(pixels), -1)
    data = np.concatenate([np.zeros((len(pixels), 1), dtype=np.uint8), raw], axis=1).tobytes()

    def chunk(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
    header = struct.pack(">IIBBBBB", pixels.shape[1], pixels.shape[0], 16 if grey else 8, 0 if grey else 2, 0, 0, 0)
    with open(path, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(data, 6)) + chunk(b"IEND", b""))


def write_pgm(path, pixels) -> None:
    """Write height_map's grey values as a binary 16-bit PGM (Netpbm P5)."""
    if pixels.ndim != 2 or pixels.dtype != np.uint16 or not pixels.size:
        raise ValueError("a height map needs a non-empty grid of 16-bit grey values")
    rows, columns = pixels.shape
    with open(path, "wb") as out:
        out.write(f"P5\n{columns} {rows}\n65535\n".encode("ascii"))
        out.write(pixels.astype(">u2", copy=False).tobytes())


def write_netcdf(path, planet, step_deg: float = 1.0) -> None:
    """Write elevation, land/sea, crust kind, plate, and sea-floor age on a lon/lat grid as NetCDF-3 (CF-1.8)."""
    if not math.isfinite(step_deg) or step_deg <= 0 or step_deg > 90:
        raise ValueError("NetCDF grid step in degrees must be > 0 and <= 90")
    width = max(2, int(round(360.0 / step_deg)))
    height = max(1, int(round(180.0 / step_deg)))
    lon = (np.arange(width) + 0.5) / width * 360.0 - 180.0
    lat = 90.0 - (np.arange(height) + 0.5) / height * 180.0
    directions = grid_directions(width, height)
    elevation = sample(planet, directions).astype(np.float32)
    land = (elevation > 0.0).astype(np.int8)
    crust_kind = nearest(planet, directions, planet.kind).astype(np.int8)
    plate = nearest(planet, directions, planet.plate).astype(np.int32)
    seafloor_age = nearest(planet, directions, planet.age_myr).astype(np.float32)
    with netcdf_file(path, "w") as ds:
        ds.Conventions = "CF-1.8"
        ds.title = "planetwright planet grid"
        ds.source = "planetwright"
        ds.planet_radius_m = float(planet.mesh.radius_m)
        seed_val = int(planet.seed)
        ds.seed = seed_val if -2147483648 <= seed_val <= 2147483647 else str(seed_val)
        ds.version = __version__

        ds.createDimension("lat", height)
        ds.createDimension("lon", width)

        lat_var = ds.createVariable("lat", "d", ("lat",))
        lat_var.units = "degrees_north"
        lat_var.standard_name = "latitude"
        lat_var.long_name = "Latitude"
        lat_var[:] = lat

        lon_var = ds.createVariable("lon", "d", ("lon",))
        lon_var.units = "degrees_east"
        lon_var.standard_name = "longitude"
        lon_var.long_name = "Longitude"
        lon_var[:] = lon

        elev_var = ds.createVariable("elevation", "f", ("lat", "lon"))
        elev_var.units = "m"
        elev_var.standard_name = "surface_altitude"
        elev_var.long_name = "Height above sea level"
        elev_var[:] = elevation

        land_var = ds.createVariable("land", "b", ("lat", "lon"))
        land_var.units = "1"
        land_var.long_name = "Land or sea (0 = sea, 1 = land)"
        land_var.flag_values = np.array([0, 1], dtype=np.int8)
        land_var.flag_meanings = "sea land"
        land_var[:] = land

        kind_var = ds.createVariable("crust_kind", "b", ("lat", "lon"))
        kind_var.units = "1"
        kind_var.long_name = "Kind of crust from nearest cell (0 = oceanic, 1 = continental, 2 = island arc)"
        kind_var.flag_values = np.array([0, 1, 2], dtype=np.int8)
        kind_var.flag_meanings = "oceanic continental island_arc"
        kind_var[:] = crust_kind

        plate_var = ds.createVariable("plate", "i", ("lat", "lon"))
        plate_var.units = "1"
        plate_var.long_name = "Tectonic plate index from nearest cell"
        plate_var[:] = plate

        age_var = ds.createVariable("seafloor_age", "f", ("lat", "lon"))
        age_var.units = "Myr"
        age_var.long_name = "Age of the sea floor from nearest cell (NaN on continental or island arc crust)"
        age_var._FillValue = np.float32(np.nan)
        age_var[:] = seafloor_age


# Chosen for contrast with the terrain: closing, sliding and opening.
_EDGE_COLOURS = {-1: (220, 30, 50), 0: (255, 215, 0), 1: (0, 230, 230)}


def plate_map(planet, width: int) -> np.ndarray:
    """A longitude and latitude map with plate edges in red, gold and cyan."""
    image = picture(planet, map_directions(width))
    height = len(image)
    ends = planet.mesh.face_corners[planet.boundary_face]
    for (a, b), kind in zip(planet.mesh.corners[ends], planet.boundary_kind):
        lon = np.unwrap(np.arctan2([a[1], b[1]], [a[0], b[0]]))
        lat = np.arcsin(np.clip([a[2], b[2]], -1, 1))
        x = (lon/(2*np.pi) + 0.5)*width
        y = (0.5 - lat/np.pi)*height
        steps = int(np.ceil(max(abs(x[1] - x[0]), abs(y[1] - y[0]))))
        # Draw on the short side of the date line, wrapping columns only.
        cols = np.floor(np.linspace(*x, steps + 1)).astype(int) % width
        rows = np.floor(np.linspace(*y, steps + 1)).astype(int).clip(0, height - 1)
        image[rows, cols] = _EDGE_COLOURS[kind]
    return image
