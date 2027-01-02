# Where the rules and numbers come from

Every number is in `src/planetwright/data/earthlike.json`. Here each group has its source and one of three labels:

- **Published**: taken from a study of Earth.
- **Tuned**: set so that these planets match a measurement of Earth. It stands in for something the rules leave out, so
  do not expect it to hold for a very different planet.
- **Chosen**: a sensible value picked by hand.

No part of this has been reviewed by a geophysicist, and none should be read as a finding about Earth or real planets.

## 1. Plates (`plates`, `motions`)

| Setting | Label | Source |
|---|---|---|
| 7 large and 41 small plates, the large ones 80% of the sphere | Chosen | after Earth's 52 plates in Bird 2003 |
| `large_concentration`, how alike the large plates are | Tuned | the likeliest value for Bird's seven largest plates |
| `small_exponent` 0.25 | Published | Sornette and Pisarenko 2003 |
| Speeds: median 4 cm a year, a factor of 2 spread | Chosen | read against McCaffrey 1994 and Seton and others 2020 |
| Warps, thresholds, tries | Chosen | |

Each cell goes to a near plate, at the least total distance for which every plate gets its area: a linear programme,
solved by SciPy's HiGHS. This can split a cell between plates. We give each split cell to one of those plates,
keeping the largest error in any plate's area as small as possible.

Several layouts can do equally well. We first move as few cells as possible away from the plate that held the
largest share of each. If that still leaves a tie, we keep the most area on its original plate. For example, of two
equal cells split 60:40 and 90:10, we would move the 60:40 one. These are choices about rounding the layout.

Plate edges on a mesh are zigzags, so rates are averaged over steps of eight faces.

## 2. Continents and their crust (`continents`, `crust`)

| Setting | Label | Source |
|---|---|---|
| Continental crust on 41% of the planet | Published | Cogley 1984 |
| Mean thickness 39.0 km, spread 4.3 km | Published | area averages over stable crust in CRUST1.0 (Laske and others 2013) |
| Oceanic crust 7.1 km | Published | White, McKenzie and O'Nions 1992 |
| Counts, shapes and fill | Chosen | |

## 3. Sea floor (`sea_floor`)

| Setting | Label | Source |
|---|---|---|
| Ages: the steady spread of a planet that makes and swallows floor | Published | Parsons 1982 |
| `depth_law`, how floor sinks as it cools | Published | Stein and Stein 1992 (GDH1) |
| `predictor`, sediment by age and distance from land | Published | Dutkiewicz and others 2017, equation 5 |
| `load`, how sediment weighs the floor down | Published | Hoggard and others 2017 |
| Sediment near land and on margins, 2,183 m and 3,044 m | Published | Straume and others 2019 (GlobSed); the first is an estimate from its tables |
| `level_m` and the plateaus' area and height | Tuned | to Earth's floor in CRUST1.0; they stand in for volcanoes and swells |
| `roughness`, 540 m | Tuned | the size is from a global fit to sea-floor depths. It **failed** a separate test: Earth's roughness differs from region to region and is rougher over short distances |

## 4. Belts, arcs, trenches and rifts (`belts`)

| Setting | Label | Source |
|---|---|---|
| `collision.width_m` (about 714 km) and `andean.width_m` (about 535 km) | Tuned | Set to match the share of Earth covered by mountain belts in CRUST1.0 (Laske and others 2013). |
| `closing_for_ceiling_m_per_yr` (0.05 m/yr) | Chosen | Closing speed at which the belt, arc or trench reaches full strength. |
| `collision.ceiling_m` (30 km) and `andean.ceiling_m` (25 km) | Chosen | Maximum gains in crustal thickness, so two colliding continents can have crust about 70 km thick. |
| `saturation_m` (90 km) | Chosen | Thick crust gains less as it approaches this thickness. |
| `arc.width_m` (150 km), `arc.thickness_m` (22 km) and `arc.least_gain_m` (3 km) | Chosen | The arc tapers from its peak thickness. Oceanic crust must gain at least 3 km to count as arc crust. |
| `trench.width_m` (60 km) and `trench.depth_m` (2.5 km) | Chosen | The depression falls to about 37% of its initial depth over one width. |
| `rift.half_width_m` (100 km) and `rift.thickness_m` (25 km) | Chosen | Thinning tapers from the centre of the rift to either edge. |

## 5. Heights of continents (`columns`, `margins`, `relief`)

A column of crust and mantle floats at the height where it weighs as much as the column under a mid-ocean ridge. The
method and the ridge's densities are from Theunissen and others 2022.

| Setting | Label | Source |
|---|---|---|
| Densities, heat and expansion | Published | Theunissen and others 2022; two layers of heat, chosen |
| `crust_density_slope_kg_m3_per_km` | Tuned | in place of Zoback and Mooney's (2003) 7.3, so that thick crust stands no higher than Earth's does |
| `level_below_reference_m` | Tuned | to the height of stable crust in CRUST1.0 |
| Age classes and their mantle roots | Published | Artemieva 2006 |
| `stretching`, thinned crust beside young oceans | Published | the model of McKenzie 1978 |
| Margins' width | Tuned | to the area of Earth's margins in CRUST1.0 |
| `relief`, hills and basins of old continents | Tuned | the spread of heights of Earth's stable crust in CRUST1.0, laid out at random |

The sea level is then the one at which the hollows hold the planet's water, 1.33 billion km³ by default.

## Coastlines

A face lies on the coast when exactly one of its cells is above sea level. The lines follow these faces, so they
can differ a little from the colours on the map, which blends heights. Lines are cut at 180° longitude as
[GeoJSON recommends](https://www.rfc-editor.org/rfc/rfc7946.html#section-3.1.9). The cut is where the shorter
great-circle arc between the two corners meets the antimeridian.

## Known limits

- The planet's gravity is not a setting. Trench depths, ridge densities and the rest are Earth's, whatever the radius.
- A planet's plates, age of sea floor and mountains all belong to one moment. Nothing remembers an earlier one.
- Old mountain ranges far from plate edges are missing; today's belts are made wider instead.
- The upper heights run low: the highest 5% starts about 150 m lower than Earth's.
- Plateaus are all one size and look like discs on the map.
- Sea level is worked out as if low ground below sea level inland held water too.

## Sources

- Artemieva 2006, *Tectonophysics* 416, [10.1016/j.tecto.2005.11.022](https://doi.org/10.1016/j.tecto.2005.11.022)
- Bird 2003, *G-Cubed* 4, [10.1029/2001GC000252](https://doi.org/10.1029/2001GC000252)
- Cogley 1984, *Reviews of Geophysics* 22, [10.1029/RG022i002p00101](https://doi.org/10.1029/RG022i002p00101)
- Dutkiewicz and others 2017, *G-Cubed* 18, [10.1002/2017GC007258](https://doi.org/10.1002/2017GC007258)
- Hoggard and others 2017, *JGR Solid Earth*, [10.1002/2016JB013457](https://doi.org/10.1002/2016JB013457)
- Laske and others 2013, CRUST1.0, *Geophysical Research Abstracts* 15, EGU2013-2658
- McCaffrey 1994, on how fast plates converge
- McKenzie 1978, *Earth and Planetary Science Letters* 40, [10.1016/0012-821X(78)90071-7](https://doi.org/10.1016/0012-821X(78)90071-7)
- Parsons 1982, *JGR* 87, [10.1029/JB087iB01p00289](https://doi.org/10.1029/JB087iB01p00289)
- Seton and others 2020, *G-Cubed*, [10.1029/2020GC009214](https://doi.org/10.1029/2020GC009214)
- Sornette and Pisarenko 2003, *Geophysical Research Letters* 30, [10.1029/2002GL015043](https://doi.org/10.1029/2002GL015043)
- Stein and Stein 1992, *Nature* 359, [10.1038/359123a0](https://doi.org/10.1038/359123a0)
- Straume and others 2019, *G-Cubed* 20, [10.1029/2018GC008115](https://doi.org/10.1029/2018GC008115)
- Theunissen and others 2022, *Earth-Science Reviews* 233, [10.1016/j.earscirev.2022.104153](https://doi.org/10.1016/j.earscirev.2022.104153)
- White, McKenzie and O'Nions 1992, *JGR* 97, [10.1029/92JB01749](https://doi.org/10.1029/92JB01749)
- Zoback and Mooney 2003, *International Geology Review* 45, [10.2747/0020-6814.45.2.95](https://doi.org/10.2747/0020-6814.45.2.95)
