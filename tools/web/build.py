"""What the web page runs in Pyodide: the command `planetwright`, with a word before each step."""
import contextlib
import io

from planetwright import Refused, cli, planet, render, seafloor

_STEPS = ((planet, "draw_plates", "Laying out the plates"),
          (planet, "find_boundary", "Finding where the plates meet"),
          (planet, "draw_continents", "Placing the continents"),
          (seafloor, "sea_floor_ages", "Working out the age of the sea floor"),
          (planet, "shape_crust", "Building mountains, arcs, trenches and rifts"),
          (planet, "_heights", "Working out heights and filling the sea"),
          (render, "picture", "Drawing the maps"),
          (planet.Planet, "save", "Writing planet.npz"))


@contextlib.contextmanager
def _replaced(owner, name, new):
    old = getattr(owner, name)
    setattr(owner, name, new)
    try:
        yield
    finally:
        setattr(owner, name, old)


def build(seed: str, level: int, out: str, say) -> str:
    """Write the planet's files to `out`, calling `say` before each step. Return "", or why there is no planet."""
    said, refused, errors = set(), [], io.StringIO()

    def told(real, message):
        def step(*args, **kwargs):
            if message not in said:
                said.add(message)
                say(message)
            return real(*args, **kwargs)
        return step

    def watched(*args, real=cli.build_planet):
        try:
            return real(*args)
        except Refused as why:
            refused.append(why)
            raise

    with contextlib.ExitStack() as stack:
        for owner, name, message in _STEPS:
            stack.enter_context(_replaced(owner, name, told(getattr(owner, name), message)))
        stack.enter_context(_replaced(cli, "build_planet", watched))
        stack.enter_context(contextlib.redirect_stderr(errors))
        status = cli.main([seed, "--level", str(level), "--out", out])
    if refused:
        return "Seed %s makes no planet: %s. Try another seed." % (seed, refused[0])
    if status:
        raise RuntimeError(errors.getvalue().strip())
    return ""
