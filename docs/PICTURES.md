# Four views of planet 7

Run `planetwright 7 --width 640` to make these pictures at level 6.

## Map

![World map with blue oceans and green lowlands](images/planet-7-map.png)

North is up. Each pixel spans the same number of degrees, so the map stretches the poles.
The key gives elevations relative to sea level before shading. Colours blend between rows.

![Elevation key with colour swatches and metre values](images/elevation.svg)

## Globe

![Planet 7 seen from above 20 degrees north](images/planet-7-globe.png)

The globe shows one hemisphere centred on 0° longitude and 20° north.
Use `--longitude` and `--latitude` to turn it.

## Sea-floor age

![Red ridges stand out against older blue sea floor](images/planet-7-seafloor-age.png)

Red marks new crust. Blue marks the oldest sea floor, about 198.4 million years here.
Grey means no age is available. For other seeds check `seafloor_age_map.oldest_myr` in `summary.json`.

## Height

![Greyscale terrain with dark ocean basins and bright peaks](images/planet-7-height.png)

This 16-bit image runs from black (−6,517 m) to white (+4,268 m) at this resolution.
Use `height_map.black_is_m` and `height_map.white_is_m` in `summary.json` for the exact endpoints.
