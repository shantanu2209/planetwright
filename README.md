# planetwright

Give it a number and it builds a planet. It draws tectonic plates and sets them moving, then works out where
continents sit, where mountains and trenches form, how old and deep the sea floor is, and where the sea comes to.

<img src="docs/images/planet-7-map.png" alt="Map of planet 7" width="64%"> <img src="docs/images/planet-7-globe.png" alt="Globe of planet 7" width="32%">

[See the colour key, sea-floor age and height maps](docs/PICTURES.md).

The planets are plausible, not simulated through time. The rules and most numbers come from published studies of
Earth, some numbers are tuned so that planets come out Earth-like, and [docs/SCIENCE.md](docs/SCIENCE.md) says which.

## Try it

You need Python 3.10 or later. Download this repository (the green **Code** button, then **Download ZIP**), unpack it,
and in a terminal in its folder run:

```
python -m pip install .
planetwright 7
```

About ten seconds later there is a folder `planet-7` with:

| File | What it holds |
|---|---|
| `map.png` | a map of the whole planet |
| `globe.png` | the planet from space |
| `seafloor-age.png` | sea-floor age: red (0 Myr) to blue (oldest on the planet, recorded as `seafloor_age_map.oldest_myr` in `summary.json`); grey where no age exists |
| `height.png` | a 16-bit grey height map for other programs; `summary.json` says which heights black and white stand for |
| `planet.npz` | every number, for Python |
| `summary.json` | land share, highest and deepest points, plate count and more |

See [Reading a planet](docs/FILES.md) for field names, units and cell coordinates.

Change the number for another planet. `planetwright 7 --level 7` gives the same planet in finer detail, and
`planetwright --help` lists the rest.

To trace the coasts, run `planetwright 7 --coasts`. This also writes `coasts.geojson`, a collection of lines
in longitude and latitude. Each line follows the edges of the land cells. At the edge of the map it stops and
resumes on the other side. Changing `--width` only changes the pictures. Use `--level` for a finer coastline.

To add a plate boundary map, an equal-area map and a 16-bit height file, use
`planetwright 7 --plates --sinusoidal --pgm`. These write `plates.png`, `sinusoidal.png` and `height.pgm`; see
[PLATE_MAP.md](docs/PLATE_MAP.md), [SINUSOIDAL.md](docs/SINUSOIDAL.md) and [PGM.md](docs/PGM.md).
Set the centre of the globe with `--longitude 45 --latitude -20` for 45° east and 20° south.
Latitude must be between −90 and 90. The default view is 0° east and 20° north.

To build a range of seeds, use `planetwright 7 --end-seed 9`. Both endpoints are included.
Each planet gets its usual `planet-SEED` folder. With multiple seeds, `--out planets`
puts those folders inside `planets/`; for a single seed, `--out` still names the exact
output folder (including when the endpoints are equal). If a seed is refused, the
command stops with exit code 1, retaining the completed planets and leaving later
seeds unbuilt. Invalid inputs stop with exit code 2.

Pass `--jobs 2` to build two planets at the same time (the default stays `1`;
capped at 61 workers on Windows). Because the solver already uses several cores,
about half the number of cores is a good starting point (on 4 cores, four level 6
planets took 44 s with `--jobs 1`, 24 s with `--jobs 2`, and 34 s with `--jobs 4`).
Output files are byte-identical to sequential runs, and each planet is staged in a
hidden temporary folder before being moved into place so an interrupted run never
leaves a half-written `planet-SEED` directory. If a seed is refused or fails, planets
already under way finish and are kept. Plan memory per parallel worker:
measured for the whole command on Linux, `planetwright` peaked at **509 MiB** (level 6),
**553 MiB** (level 7), and **1,235 MiB** (level 8); see [docs/COMPUTERS.md](docs/COMPUTERS.md)
for per-platform details.

## Turn a planet in your browser

Open [tools/globe.html](tools/globe.html) from a local checkout in a modern
browser. Choose the planet's `map.png` or try `docs/images/planet-7-map.png`.
Drag the globe or focus it and use the arrow keys. Reset view returns to
longitude 0°, latitude 20°. The page reads the map locally and needs no server.
Use the plain longitude and latitude map, since an equal-area map will distort
the poles.

## Change the planet

Every number is in [earthlike.json](src/planetwright/data/earthlike.json). Write a file with only what you want to
change, say `wet.json`:

```json
{"planet": {"ocean_volume_m3": 1.6e18}, "continents": {"share": 0.35}}
```

and run `planetwright 7 --settings wet.json`. The rules expect plates that move and a sea that covers its floor. A
planet that breaks them, such as one with half of Earth's water, is refused with a reason.

See [SETTINGS.md](docs/SETTINGS.md) for five tried settings files, pictures, and the results of building each with three seeds.

## Use it from Python

```python
from planetwright import build_planet, load_planet

planet = build_planet(seed=7, level=6)
planet.elevation_m        # one height above the sea for each cell, in metres
planet.mesh.points        # each cell's direction from the planet's centre
planet.plate, planet.kind, planet.age_myr, planet.thickness_m
planet.rotation_rad_per_yr  # each plate's rotation, in radians a year
planet.summary()

loaded = load_planet("planet-7/planet.npz")   # the same planet: loaded.digest() == planet.digest()
```

## How like Earth is it?

On 20 seeds chosen before the planets were made, the middle value of each measure came inside the range set for it
beforehand:

| Measure | Earth | Middle of 20 planets | Range allowed |
|---|---|---|---|
| Land's share of the surface | 27.7% | 27.0% | ± 4 points |
| Lowest 1% of the surface lies below | −5,863 m | −5,965 m | ± 500 m |
| Middle height | −3,300 m | −3,179 m | ± 500 m |
| Highest 5% lies above | 1,031 m | 884 m | ± 500 m |
| Highest 1% lies above | 2,301 m | 2,426 m | ± 500 m |
| Mean age of the sea floor | 64 million years | 55 million years | ± 15 |
| Sea floor made each year | 3.4 km² | 3.7 km² | ± 1 |

That is a fair test of the middle planet and not of each one: single planets differ from Earth by more. Several
settings were tuned to Earth on other seeds first, so it does not show that the rules are right.

**What it does not do yet:** rivers, erosion, climate, ice, or any history. Seas inside continents are low ground
below sea level. The highest cells are averages over about 120 km, so there are no single peaks.

## The same number, the same planet

On one computer with the same versions of Python's libraries, a seed always gives the same planet, to the last bit. On
another kind of computer with the same versions, the plates stay the same, and sea level and the spread of heights
differ by less than a metre. A few single cells can differ by much more, by over a kilometre in one test: where two
places are almost equally near, the last digit of a number decides which of them a cell follows.
See [measurements on different computers](docs/COMPUTERS.md) for these differences in the spread of heights, running
times and memory use.

Version 0.2.0 changes which plate gets a cell when several layouts fit equally well. This moves 8 of the 20
reference planets compared with 0.1.0. All 20 now have the same plate layout with SciPy 1.15.3 and 1.18.1.
For the library versions used to make the reference planets, install:

```
python -m pip install ".[exact]"
```

The pinned versions in `.[exact]` work on Python 3.10 to 3.13. The test workflow also tries Python 3.14 and 3.15
with `.[test]` and the newest NumPy and SciPy available for each version.

## Taking part

[CONTRIBUTING.md](CONTRIBUTING.md) says how to run the tests and lists good first jobs.

No specialist has reviewed the science yet. The tests compare generated planets with the
[reference measurements](tests/reference_planets.json).

The code is under the [MIT licence](LICENSE). One data file is by others and under CC BY 4.0: see
[THIRD_PARTY.md](THIRD_PARTY.md).
