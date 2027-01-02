"""The command `planetwright`: one or more planets, each in its own folder of files."""
from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
import hashlib
import json
import math
import os
import platform
import shutil
import sys
from pathlib import Path

import numpy as np
import scipy

from . import Refused, __version__, build_planet, default_settings, render
from .coasts import coastlines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="planetwright", description="Build a plausible Earth-like planet from a seed.")
    parser.add_argument("seed", type=int, help="any whole number, zero or more; the same number gives the same planet")
    parser.add_argument("--end-seed", type=int, help="last seed to build (inclusive; default: build only seed)")
    parser.add_argument("--level", type=int, default=6, help="detail, 3 to 9: 6 (the default) has cells 120 km apart, 7 has 60 km")
    parser.add_argument("--settings", type=Path, help="a JSON file with the settings to change")
    parser.add_argument("--out", type=Path, help="output folder for one seed, or parent folder for a range (default: planet-SEED per seed)")
    parser.add_argument("--width", type=int, default=2048, help="the maps' width in pixels (default 2048)")
    parser.add_argument("--coasts", action="store_true", help="write the outline of coasts to coasts.geojson")
    parser.add_argument("--plates", action="store_true", help="write plates.png with plate boundaries")
    parser.add_argument("--sinusoidal", action="store_true", help="write the equal-area sinusoidal.png")
    parser.add_argument("--pgm", action="store_true", help="write height.pgm with the same samples as height.png")
    parser.add_argument("--longitude", type=float, default=0.0, help="globe centre in degrees east")
    parser.add_argument("--latitude", type=float, default=20.0, help="globe centre in degrees north")
    parser.add_argument("--jobs", type=int, default=1, help="number of planets to build at the same time (default 1)")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    if not -90 <= args.latitude <= 90:
        parser.error("latitude must be between -90 and 90 degrees")
    if not math.isfinite(args.longitude):
        parser.error("longitude must be finite")
    if args.width < 16:
        parser.error("the width must be at least 16 pixels")
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    end = args.seed if args.end_seed is None else args.end_seed
    if args.end_seed is not None and (args.seed < 0 or end < args.seed):
        parser.error("--end-seed requires 0 <= seed <= end-seed")

    tasks: list[tuple[int, Path]] = []
    for seed in range(args.seed, end + 1):
        out = args.out or Path("planet-%d" % seed)
        if end > args.seed and args.out is not None:
            out = args.out / ("planet-%d" % seed)
        tasks.append((seed, out))

    if args.jobs == 1 or len(tasks) == 1:
        for seed, out in tasks:
            status = build_one(seed, args, out)
            if status:
                return status
        return 0

    options = _options_from_args(args)
    workers = min(args.jobs, len(tasks))
    executor = ProcessPoolExecutor(max_workers=workers)
    try:
        pending = {
            executor.submit(_run_one_worker, seed, options, str(out)): seed
            for seed, out in tasks
        }
        while pending:
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in sorted(done, key=lambda f: pending[f]):
                pending.pop(future)
                status, stdout_text, stderr_text = future.result()
                if stdout_text:
                    print(stdout_text, end="")
                if stderr_text:
                    print(stderr_text, end="", file=sys.stderr)
                if status:
                    for leftover in pending:
                        leftover.cancel()
                    executor.shutdown(wait=True, cancel_futures=True)
                    return status
    except KeyboardInterrupt:
        for leftover in pending:
            leftover.cancel()
        executor.shutdown(wait=True, cancel_futures=True)
        return 130
    else:
        executor.shutdown(wait=True)
    return 0


def _options_from_args(args: argparse.Namespace) -> dict:
    return {
        "level": args.level,
        "settings": str(args.settings) if args.settings is not None else None,
        "width": args.width,
        "coasts": args.coasts,
        "plates": args.plates,
        "sinusoidal": args.sinusoidal,
        "pgm": args.pgm,
        "longitude": args.longitude,
        "latitude": args.latitude,
    }


def _run_one_worker(seed: int, options: dict, out_str: str) -> tuple[int, str, str]:
    """Module-level worker for ProcessPoolExecutor (compatible with Windows spawn)."""
    import io

    args = argparse.Namespace(
        level=options["level"],
        settings=Path(options["settings"]) if options["settings"] is not None else None,
        width=options["width"],
        coasts=options["coasts"],
        plates=options["plates"],
        sinusoidal=options["sinusoidal"],
        pgm=options["pgm"],
        longitude=options["longitude"],
        latitude=options["latitude"],
    )
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out_buf, err_buf
    try:
        status = build_one(seed, args, Path(out_str))
    except KeyboardInterrupt:
        status = 130
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    return status, out_buf.getvalue(), err_buf.getvalue()


def settings_changes(settings, defaults):
    """Keep only branches with at least one changed leaf."""
    changes = {}
    for key, value in settings.items():
        if value != defaults[key]:
            changes[key] = settings_changes(value, defaults[key]) if isinstance(value, dict) else value
    return changes


def build_one(seed: int, args: argparse.Namespace, out: Path) -> int:
    for folder in (out, *out.parents):
        if folder.exists() or folder.is_symlink():
            if not folder.is_dir():
                print("Error: cannot use %s as an output folder" % out, file=sys.stderr)
                return 2
            break
    print("Building planet %d. This takes a few seconds at level 6 and longer at finer levels." % seed)
    try:
        planet = build_planet(seed, args.level, args.settings)
    except Refused as refusal:
        print("Seed %d makes no planet: %s. Try another seed, or settings nearer the defaults." % (seed, refusal), file=sys.stderr)
        return 1
    except (OSError, ValueError) as problem:
        print("Error: %s" % problem, file=sys.stderr)
        return 2

    parent = out.parent if str(out.parent) else Path(".")
    parent.mkdir(parents=True, exist_ok=True)
    staging = parent / (".%s.tmp-%d-%d" % (out.name, os.getpid(), seed))
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    try:
        render.write_png(staging/"map.png", render.picture(planet, render.map_directions(args.width)))
        render.write_png(staging/"globe.png", render.picture(planet, render.globe_directions(args.width//2, args.longitude, args.latitude)))
        grey, low, high = render.height_map(planet, args.width)
        render.write_png(staging/"height.png", grey)
        age_picture, oldest = render.seafloor_age_picture(planet, render.map_directions(args.width))
        render.write_png(staging/"seafloor-age.png", age_picture)
        planet.save(staging/"planet.npz")
        summary = dict(planet.summary(), seed=seed, level=args.level, version=__version__, digest=planet.digest(),
                       runtime={"python": platform.python_version(), "system": platform.system(),
                                "numpy": np.__version__, "scipy": scipy.__version__},
                       settings_changes=settings_changes(planet.settings, default_settings()),
                       height_map={"black_is_m": low, "white_is_m": high},
                       seafloor_age_map={"oldest_myr": oldest})
        print("Land covers %.0f%% of it, and its highest cell stands %.0f m above the sea." % (100*summary["land_share"], summary["highest_m"]))
        files = "map.png, globe.png, height.png, seafloor-age.png, planet.npz"
        if args.plates:
            render.write_png(staging/"plates.png", render.plate_map(planet, args.width))
            files += ", plates.png"
        if args.sinusoidal:
            render.write_png(staging/"sinusoidal.png", render.picture(planet, render.sinusoidal_directions(args.width)))
            files += ", sinusoidal.png"
        if args.pgm:
            render.write_pgm(staging/"height.pgm", grey)
            files += ", height.pgm"
        if args.coasts:
            (staging/"coasts.geojson").write_text(json.dumps(coastlines(planet), allow_nan=False) + "\n", encoding="utf-8")
            files += ", coasts.geojson"
        # Remember only optional files we wrote. A matching name alone is not evidence of ownership.
        try:
            previous = json.loads((out/"summary.json").read_text(encoding="utf-8")).get("optional_files", {})
        except (OSError, ValueError, AttributeError):
            previous = {}
        current = {}
        for name, requested in (("plates.png", args.plates), ("sinusoidal.png", args.sinusoidal),
                                ("height.pgm", args.pgm), ("coasts.geojson", args.coasts)):
            path = staging/name
            if requested:
                current[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            elif isinstance(previous, dict) and name in previous:
                old_path = out/name
                if not old_path.is_symlink() and old_path.is_file():
                    if hashlib.sha256(old_path.read_bytes()).hexdigest() == previous[name]:
                        old_path.unlink()
        if current:
            summary["optional_files"] = current
        (staging/"summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

        if out.exists():
            for entry in staging.iterdir():
                os.replace(entry, out / entry.name)
            staging.rmdir()
        else:
            os.replace(staging, out)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    print("Written to %s: %s and summary.json." % (out, files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
