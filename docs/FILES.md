# Reading a planet

Run `planetwright 7` and look in `planet-7/`. Use `summary.json` to compare worlds and
`planet.npz` to inspect individual cells. The same cell index works across all cell arrays.

## planet.npz

N counts cells, F counts faces shared by pairs of cells, B counts faces between different
plates, and P counts plate rotations. Indices start at zero. A scalar has shape `()`.

| Entry | Shape | Meaning and unit |
| --- | --- | --- |
| `format_version` | scalar | Archive layout number (2), independent of the software version |
| `seed` | scalar | Random seed, stored as decimal text if too large for an unsigned 64-bit integer |
| `level` | scalar | Mesh subdivision level |
| `radius_m` | scalar | Planet radius in metres |
| `points` | (N, 3) | Unit directions (x, y, z) to cell centres, dimensionless |
| `area_m2` | (N,) | Cell area in m² |
| `faces` | (F, 2) | Indices of the two cells sharing each face |
| `plate` | (N,) | Index into the plate rotations |
| `kind` | (N,) | Crust code. 0 oceanic, 1 continental, 2 island arc |
| `thickness_m` | (N,) | Crust thickness in metres |
| `age_myr` | (N,) | Sea-floor age in millions of years, NaN where absent |
| `height_m` | (N,) | Surface height in metres above the model datum |
| `sea_level_m` | scalar | Sea level in metres above that datum |
| `elevation_m` | (N,) | Height minus sea level in metres, negative underwater |
| `boundary_face` | (B,) | Indices into `faces` for plate boundaries |
| `boundary_kind` | (B,) | Motion code. −1 closing, 0 sliding, 1 opening |
| `opening_m_per_yr` | (B,) | Separation rate in m/year, negative for closing |
| `sliding_m_per_yr` | (B,) | Speed along the boundary in m/year |
| `rotation_rad_per_yr` | (P, 3) | Angular velocity vector per plate in radians/year |
| `settings` | scalar | JSON text containing the settings used for the build |

For example, find the longitude and latitude of the highest cell in degrees.
Positive longitude runs east from the x axis. Positive latitude runs north towards z.

```python
import numpy as np

with np.load("planet-7/planet.npz") as planet:
    cell = np.argmax(planet["elevation_m"])
    x, y, z = planet["points"][cell]
    longitude = np.degrees(np.arctan2(y, x))
    latitude = np.degrees(np.arcsin(np.clip(z, -1, 1)))
    print(longitude, latitude)
```

## summary.json

Each row describes a scalar unless marked as an object. Dots indicate nested fields.

| Entry | Meaning and unit |
| --- | --- |
| `seed` | Integer seed used for the build |
| `level` | Mesh subdivision level |
| `version` | Planetwright software version string |
| `digest` | Hexadecimal fingerprint of the planet data for exact comparisons |
| `runtime.python` | Python version that built the planet |
| `runtime.numpy` | NumPy version |
| `runtime.scipy` | SciPy version |
| `runtime.system` | Kind of system, such as Linux, Windows or Darwin (a Mac) |
| `settings_changes` | Object with the settings that differ from the defaults, in the same groups as the settings file. Empty when none do. |
| `land_share` | Fraction of surface area strictly above sea level, from 0 to 1 |
| `inland_low_ground_patches` | Count of separate connected patches of cells at or below sea level, other than the ocean. Cells are connected when they share an edge. The ocean is the largest such region by area. Zero when there are no inland patches. |
| `inland_low_ground_share` | Fraction of the whole planet's surface area covered by inland low ground at or below sea level, from 0 to 1. Excludes the ocean. |
| `highest_m` | Maximum elevation in metres above sea level |
| `deepest_m` | Minimum elevation in metres, negative below sea level |
| `heights_by_share_of_the_surface_m` | Object mapping 1%, 5%, 10%, 25%, 50%, 75%, 90%, 95% and 99% to elevations in metres. For example, 50% is the area-weighted median. |
| `mean_sea_floor_age_myr` | Area-weighted average age of oceanic crust in millions of years |
| `sea_floor_made_km2_per_yr` | New sea floor at opening boundaries in km²/year |
| `plates` | Count of plates with positive area |
| `plates_larger_than_1_sr` | Count covering more than one steradian each |
| `optional_files` | Object mapping each optional output filename to its SHA-256 checksum in hexadecimal. Present only when optional files were written. A later build uses it to remove stale outputs only if they are unchanged. |
| `height_map.black_is_m` | Elevation in metres at sample 0 in height.png |
| `height_map.white_is_m` | Elevation in metres at sample 65535 in height.png |
| `seafloor_age_map.oldest_myr` | Blue end of the age scale in millions of years, zero if no age exists |
