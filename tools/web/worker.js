// Python runs here, off the page's own thread, so that the page does not freeze.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const SOURCES = ["__init__.py", "__main__.py", "boundaries.py", "cli.py", "coasts.py", "columns.py", "continents.py", "crust.py",
  "mesh.py", "planet.py", "plates.py", "render.py", "seafloor.py", "settings.py", "sphere.py",
  "data/earthlike.json", "data/ridge_density.txt"];
const FILES = ["map.png", "globe.png", "height.png", "seafloor-age.png", "planet.npz", "summary.json"];

const say = (step) => self.postMessage({ step });
let python;

async function read(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`could not read ${response.url} (${response.status})`);
  return new Uint8Array(await response.arrayBuffer());
}

async function load() {
  say("Downloading Python");
  const py = await loadPyodide();
  say("Downloading NumPy and SciPy");
  await py.loadPackage(["numpy", "scipy"], { checkIntegrity: true });
  say("Reading planetwright");
  py.FS.mkdirTree("/app/planetwright/data");
  for (const name of SOURCES) py.FS.writeFile(`/app/planetwright/${name}`, await read(`../../src/planetwright/${name}`));
  py.FS.writeFile("/app/build.py", await read("build.py"));
  py.runPython("import sys; sys.path.insert(0, '/app')");
  return py;
}

self.onmessage = async ({ data: { seed, level } }) => {
  try {
    // loadPackage reports a failed download without throwing, so the import below is what notices.
    python ??= await load();
    const refused = python.pyimport("build").build(seed, level, "/out", say);
    if (refused) return self.postMessage({ refused });
    const files = Object.fromEntries(FILES.map((name) => [name, python.FS.readFile(`/out/${name}`)]));
    self.postMessage({ files }, Object.values(files).map((bytes) => bytes.buffer));
  } catch (error) {
    self.postMessage({ error: String(error.message || error) });
  }
};
