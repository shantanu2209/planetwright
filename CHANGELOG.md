# Changelog

## Unreleased since 0.1.0

### Changes that move planets

- Break ties between plate layouts by keeping the most area on its original plate. This moves 8 of the 20 reference planets in 0.2.0. [#24](https://github.com/shantanu2209/planetwright/issues/24)

### Saved files

- **Older planet.npz files cannot be opened by load_planet.** Build them again with the original seed, settings and library versions. New files include the sea level, heights and plate rotations needed to load a complete planet. [#28](https://github.com/shantanu2209/planetwright/pull/28)
- Open planets with very large seeds, and use NumPy's whole numbers as seeds. [#45](https://github.com/shantanu2209/planetwright/pull/45)
- Find the Python, NumPy and SciPy versions, the kind of system and the settings you changed in `summary.json`. [#52](https://github.com/shantanu2209/planetwright/pull/52)
- Look up every field of `planet.npz` and `summary.json` in [Reading a planet](docs/FILES.md). [#49](https://github.com/shantanu2209/planetwright/pull/49)

### Building and viewing planets

- Tell the ocean from low ground below sea level inland, report inland patches in `summary.json`, and colour them ochre-olive on maps. [#68](https://github.com/shantanu2209/planetwright/issues/68)

- Try five reproducible example worlds from [the settings gallery](docs/SETTINGS.md).

- Build a range of seeds with `--end-seed`. The last seed is included. [#13](https://github.com/shantanu2209/planetwright/pull/13)
- Catch incompatible settings before building the mesh and get clearer limits for numeric settings. [#12](https://github.com/shantanu2209/planetwright/pull/12), [#33](https://github.com/shantanu2209/planetwright/pull/33)
- Get one clear line that names the settings file when it can't be read or a value is out of range. [#46](https://github.com/shantanu2209/planetwright/pull/46), [#53](https://github.com/shantanu2209/planetwright/pull/53)
- Use a folder again without extra maps from the planet before staying in it, and hear about an unusable `--out` before the build. [#48](https://github.com/shantanu2209/planetwright/pull/48)
- Build level 8 planets in less time, with the same result. [#56](https://github.com/shantanu2209/planetwright/pull/56)
- Follow the coastline in a mapping program with `--coasts`, which writes GeoJSON. [#10](https://github.com/shantanu2209/planetwright/pull/10)
- See the age of the sea floor right up to the coast. [#11](https://github.com/shantanu2209/planetwright/pull/11)
- Draw plate motion on a world map, use an equal-area projection or export 16-bit heights as binary PGM. [#16](https://github.com/shantanu2209/planetwright/pull/16), [#15](https://github.com/shantanu2209/planetwright/pull/15), [#14](https://github.com/shantanu2209/planetwright/pull/14)
- Request these extra files from the command line with `--plates`, `--sinusoidal` and `--pgm`. [#31](https://github.com/shantanu2209/planetwright/pull/31)
- Refuse an output folder that cannot be made or written to before building, and name the file if writing fails. [#81](https://github.com/shantanu2209/planetwright/issues/81)
- Turn a local map in the browser with [the offline globe](tools/globe.html). [#32](https://github.com/shantanu2209/planetwright/pull/32)
- See what each picture shows and what its colours mean in [Four views of planet 7](docs/PICTURES.md). [#50](https://github.com/shantanu2209/planetwright/pull/50)

### Checking results

- Regenerate the reference planets with `tools/make_reference.py` and the Earth comparison with `tools/earth_table.py`. [#29](https://github.com/shantanu2209/planetwright/pull/29), [#30](https://github.com/shantanu2209/planetwright/pull/30)
- Compare your computer with others in [the table of computers](docs/COMPUTERS.md). [#54](https://github.com/shantanu2209/planetwright/pull/54)
- Run the tests on Python 3.14 and 3.15 too. [#86](https://github.com/shantanu2209/planetwright/pull/86)
