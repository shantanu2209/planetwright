# Five ways to change a planet

Each example is a small JSON file that changes only a few of the settings in
[earthlike.json](../src/planetwright/data/earthlike.json). Leave everything else at its default. The numbers here are
chosen for fictional worlds, not findings about real planets. The rules have limits, especially away from Earth-like
conditions; see [SCIENCE.md](SCIENCE.md).

Install the exact versions of the libraries from the repository root with `python -m pip install ".[exact]"`. Run the
command for each example from that same folder. The pictures below are the actual `map.png` files generated with seed 7,
the default level 6 and a width of 768 pixels. Add `--end-seed 9` to a command to make all three seeds in the table
below. Each command uses a separate output folder, so one set does not overwrite another.

## Water world

[water-world.json](settings/water-world.json)

```
planetwright 7 --settings docs/settings/water-world.json --width 768 --out water-world
```

Give the planet 1.60 billion km³ of water instead of 1.3324 billion km³. The same hollows have to hold more water:
low land floods and the dry land on seed 7 shrinks to 8.3% of the surface, with many smaller islands.

![A mostly blue world with small islands, generated from seed 7](images/settings-water-world.png)

## More continental crust, less land

[wide-continents.json](settings/wide-continents.json)

```
planetwright 7 --settings docs/settings/wide-continents.json --width 768 --out wide-continents
```

Raise `continents.share` from 0.41 to 0.50, without changing the water volume. Counterintuitively, seed 7 has **less**
dry land, 15.0% instead of 27.2% with the default settings in this run. The setting counts continental crust, not
land above the sea. More continental crust leaves less room in deep ocean basins for the same water, so the sea can
flood the edges. It is not a direct control for how much dry land a planet has.

![Wider continental crust but many flooded edges and disconnected dry islands, seed 7](images/settings-wide-continents.png)

## Fewer plates

[few-plates.json](settings/few-plates.json)

```
planetwright 7 --settings docs/settings/few-plates.json --width 768 --out few-plates
```

Use three large and seven small plates instead of seven large and 41 small ones. The large plates still take 80% of
the sphere. All three seeds below have ten plates; seed 7 has several broad land masses instead of its default pattern.

![A ten-plate world with several broad land masses, seed 7](images/settings-few-plates.png)

## Smaller world

[small-world.json](settings/small-world.json)

```
planetwright 7 --settings docs/settings/small-world.json --width 768 --out small-world
```

Set the radius to 5,000 km rather than 6,371 km. With a smaller surface, give it about the same water volume per unit
area: 0.82 billion km³, chosen by scaling the default water volume with the square of the radius. The level 6 mesh
now represents smaller distances. This is a smaller fictional world, not a new gravity model: the gravity and other
Earth-tuned rules described in [SCIENCE.md](SCIENCE.md#known-limits) have not changed.

![A smaller-radius world with coastlines and a wide ocean, seed 7](images/settings-small-world.png)

## Lower mountains and gentler land

[low-relief.json](settings/low-relief.json)

```
planetwright 7 --settings docs/settings/low-relief.json --width 768 --out low-relief
```

Reduce the collision and Andean belts' added-crust ceilings to 10 km, and set `relief.scale` to 0.25 instead of about
0.92. This reduces mountain-building and stable-continent relief, not the planet's starting crust thickness. Seed 7's
highest cell is about 2.27 km above sea level instead of 4.37 km in the default run. It is a cell average, not a peak.

![A world with broad green lowlands and lower mountain belts, seed 7](images/settings-low-relief.png)

## Tried with three seeds

All 15 builds completed at the default level 6 with NumPy 2.2.6 and SciPy 1.15.3 on Linux (Python 3.12). These are
measured dry-land shares from their `summary.json` files, rounded to one decimal place, not values demanded by the
settings. Results for other seeds will differ. For numerical repeatability across machines see
[the README](../README.md#the-same-number-the-same-planet).

| Example | Seed 7 | Seed 8 | Seed 9 |
|---|---:|---:|---:|
| Water world | 8.3% | 6.2% | 3.8% |
| More continental crust | 15.0% | 10.7% | 9.8% |
| Fewer plates | 32.0% | 29.6% | 28.1% |
| Smaller world | 23.4% | 18.5% | 14.1% |
| Lower mountains | 28.6% | 28.2% | 25.5% |
