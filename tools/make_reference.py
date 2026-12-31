"""Make tests/reference_planets.json again, or list which planets moved and by how much.

Run it with the exact versions from `python -m pip install -e ".[exact,test]"` on Linux:

    python tools/make_reference.py           # write tests/reference_planets.json
    python tools/make_reference.py --list    # only list the planets that moved; write nothing
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT/"tests"/"reference_planets.json"
EXACT = {"numpy": "2.2.6", "scipy": "1.15.3"}
SEEDS = ("414074", "415716", "420424", "424658", "430020", "432630", "433950", "437191", "438103", "443356",
         "451073", "452888", "459528", "459786", "463710", "476197", "476448", "486805", "494199", "495900")
ABOUT = ("20 reference planets at level 6, made with numpy 2.2.6 and scipy 1.15.3 on Linux. Heights are above the sea, "
         "at these shares of the surface: 1, 5, 10, 25, 50, 75, 90, 95 and 99%.")


def planet(seed: str) -> dict:
    """Build one planet and return its reference entry."""
    from planetwright import build_planet
    p, summary = build_planet(int(seed)), None
    summary = p.summary()
    plate_digest = hashlib.sha256(p.plate.astype("<i8", copy=False).tobytes()).hexdigest()
    return {"digest": p.digest(), "plate_digest": plate_digest, "sea_level_m": round(float(p.sea_level_m), 3),
            "land_share": round(float(summary["land_share"]), 6),
            "heights_m": [round(float(h), 3) for h in summary["heights_by_share_of_the_surface_m"].values()]}


def moved(before: dict, after: dict) -> str | None:
    """Say how far a planet moved, or None when its entry is identical."""
    if before == after:
        return None
    parts = []
    if before.get("digest") != after["digest"]:
        parts.append("digest changed")
    if "plate_digest" in before and before["plate_digest"] != after["plate_digest"]:
        parts.append("plate layout changed")
    if before.get("sea_level_m") != after["sea_level_m"]:
        parts.append(f"sea level {after['sea_level_m'] - before.get('sea_level_m', 0.0):+.3f} m")
    if before.get("land_share") != after["land_share"]:
        parts.append(f"land share {after['land_share'] - before.get('land_share', 0.0):+.6f}")
    old_heights = before.get("heights_m") or []
    if old_heights != after["heights_m"] and len(old_heights) == len(after["heights_m"]):
        parts.append(f"heights up to {max(abs(h - o) for h, o in zip(after['heights_m'], old_heights)):.3f} m")
    return ", ".join(parts) or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make tests/reference_planets.json again.")
    parser.add_argument("--list", action="store_true",
                        help="only list which planets moved and by how much; do not write the file")
    args = parser.parse_args(argv)

    try:
        import numpy
        import scipy
    except ImportError as exc:
        sys.exit(f'This needs numpy {EXACT["numpy"]} and scipy {EXACT["scipy"]}, but {exc}. '
                 'Install them with: python -m pip install -e ".[exact,test]"')
    found = {"numpy": numpy.__version__, "scipy": scipy.__version__}
    wrong = [f"{name} {version} (need {EXACT[name]})" for name, version in found.items() if version != EXACT[name]]
    if wrong:
        sys.exit("The reference file is only made byte for byte with numpy 2.2.6 and scipy 1.15.3; found "
                 + ", ".join(wrong) + '. Install them with: python -m pip install -e ".[exact,test]"')
    if not sys.platform.startswith("linux"):
        print("Warning: the reference file was made on Linux; on other systems the last digits can differ.",
              file=sys.stderr)

    old = json.loads(REFERENCE.read_text(encoding="utf-8")).get("planets", {}) if REFERENCE.exists() else {}
    planets = {seed: planet(seed) for seed in SEEDS}
    lines = [f"{seed}: {moved(old[seed], planets[seed]) if seed in old else 'new'}" for seed in SEEDS
             if seed not in old or moved(old[seed], planets[seed])]
    if args.list:
        print("\n".join(lines) if lines else "")
        print(f"{len(lines)} of {len(SEEDS)} planets moved." if old else f"{len(SEEDS)} planets; no reference file yet.")
        return 0
    REFERENCE.write_text(json.dumps({"about": ABOUT, "planets": planets}, indent=1), encoding="utf-8")
    print("\n".join(lines))
    print(f"Wrote {REFERENCE.relative_to(ROOT)} (new seeds: {sum(seed not in old for seed in SEEDS)}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
