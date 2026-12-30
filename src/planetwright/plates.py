"""Step 1: how many plates there are, how large each is, where it lies and how it moves.

A few large plates share most of the sphere. The small ones follow the power law seen in Earth's plates, drawn so
that all areas add up to the whole sphere. Every cell is then given to a plate so that each plate gets its drawn area.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import optimize, sparse, special

from .sphere import FOUR_PI, Refused, angle, cap_radius, draw_waves, stream, unit, warped

_BATCH = 1024                      # proposals drawn together: changing it changes every planet
_TOLERANCE = 1e-9                  # of the layout's checks
_MILP = {"time_limit": 60.0, "mip_rel_gap": 0.0, "disp": False}


# Sizes

def draw_areas(rng, spec):
    """The plates' areas in steradians, the large ones first."""
    least, share, small = float(spec["smallest_sr"]), float(spec["large_share"]), int(spec["small_count"])
    large = rng.dirichlet(np.full(int(spec["large_count"]), float(spec["large_concentration"])))*share*FOUR_PI
    if large.min() < least:
        raise Refused("a large plate was drawn smaller than the least plate")
    rest, most = (1.0 - share)*FOUR_PI, float(large.min())
    if not small*most > rest:
        raise Refused("the small plates cannot fill the area the large ones leave")
    exponent = float(spec["small_exponent"])
    tilt = _tilt(small, exponent, least, most, rest)
    return np.concatenate([large, _areas_with_sum(rng, small, exponent, least, most, rest, tilt, int(spec["draw_budget"]))])


def _tilted_mean(s, mu, lo, hi):
    """The mean of a power law between lo and hi, damped by exp(-s*area)."""
    t, a, big = s*lo, 1.0 - mu, hi/lo
    g = special.gamma(a)
    d = g*(special.gammainc(a, t*big) - special.gammainc(a, t)) if t < 1.0 else g*(special.gammaincc(a, t) - special.gammaincc(a, t*big))
    edge = big**-mu*math.exp(-t*big)
    return lo*mu*t**(mu - 1.0)*d/(math.exp(-t) - edge - t**mu*d)


def _tilt(n, mu, lo, hi, total):
    """The damping at which n areas add up to `total` on average, which makes the exact draw below quick."""
    target, big = total/n, hi/lo
    if not lo < target < hi:
        raise Refused("no set of small plates has the area asked for")
    if lo*mu/(1.0 - mu)*(big**(1.0 - mu) - 1.0)/(1.0 - big**-mu) <= target:
        return 0.0
    low, high = math.log(1e-30/lo), math.log(50.0/lo)

    def gap(x):
        return math.log(_tilted_mean(math.exp(x), mu, lo, hi)) - math.log(target)
    if not gap(low) > 0.0 > gap(high):
        raise Refused("the small plates' damping is not bracketed")
    return math.exp(optimize.brentq(gap, low, high, xtol=1e-14, rtol=4*np.finfo(float).eps, maxiter=500))


def _tilted_draws(rng, count, mu, lo, hi, s):
    kept, wanted = [], count
    while wanted > 0:
        u = rng.random(wanted)
        x = lo*(1.0 - u*(1.0 - (lo/hi)**mu))**(-1.0/mu)
        u = rng.random(wanted)
        ok = (x >= lo) & (x <= hi) & (u < np.exp(-s*(x - lo)))
        kept.append(x[ok])
        wanted -= int(ok.sum())
    return np.concatenate(kept)


def _areas_with_sum(rng, n, mu, lo, hi, total, s, budget):
    """n areas of the power law given that they add up to `total`, by rejection: exact, not adjusted afterwards."""
    done = 0
    while done < budget:
        size = min(_BATCH, budget - done)
        x = _tilted_draws(rng, size*(n - 1), mu, lo, hi, s).reshape(size, n - 1)
        last = total - x.sum(axis=1)
        v = rng.random(size)
        inside = (last >= lo) & (last <= hi)
        ratio = np.zeros(size)
        ratio[inside] = (last[inside]/lo)**(-1.0 - mu)*np.exp(-s*(last[inside] - lo))
        hit = np.flatnonzero(inside & (v < ratio))
        if len(hit):
            return np.concatenate([x[hit[0]], [last[hit[0]]]])
        done += size
    raise Refused("no set of small plates was found within %d tries" % budget)


# Places and motions

def _placed(rng, areas_sr, tries):
    """Centres placed largest first, each the best of `tries` random points by its distance from those already placed."""
    radius = cap_radius(areas_sr)
    centres = np.empty((len(radius), 3))
    done = []
    for one in np.argsort(-areas_sr, kind="stable"):
        candidates = unit(rng.normal(size=(tries, 3)))
        best = 0
        if done:
            best = int(np.argmax((angle(candidates, centres[done])/(radius[one] + radius[done])[None, :]).min(axis=1)))
        centres[one] = candidates[best]
        done.append(int(one))
    return centres


def _spin_spread(centres, poles, areas_sr):
    """The root mean square distance of a round plate from its own axis of rotation: how much of its spin is speed."""
    c = np.clip(1.0 - areas_sr/(2.0*np.pi), -1.0, 1.0)
    about_centre = (1.0 + c + c*c)/3.0
    m2 = np.clip((centres*poles).sum(axis=1), -1.0, 1.0)**2
    about_pole = m2*about_centre + (1.0 - m2)*0.5*(1.0 - about_centre)
    return np.sqrt(np.maximum(1.0 - about_pole, 1e-300))


def draw_plates(seed, reference, radius_m, plates, motions):
    """Each cell's plate on the reference mesh, and each plate's rotation in radians a year."""
    rng = stream(seed, "plates")
    areas = draw_areas(rng, plates)
    centres = _placed(rng, areas, int(plates["placement_tries"]))
    warp = [draw_waves(rng, plates["warp"]) for _ in range(3)]
    moved = warped(reference.points, warp, float(plates["warp"]["amplitude_rad"]))
    owner = _layout(angle(moved, centres), reference.area_m2, areas)

    rng, count = stream(seed, "motions"), len(areas)
    poles = unit(rng.normal(size=(count, 3)))
    speed = float(motions["median_m_per_yr"])*float(motions["factor"])**rng.normal(size=count)
    return owner, (speed/(radius_m*_spin_spread(centres, poles, areas)))[:, None]*poles


# The layout: which cell belongs to which plate

def _layout(cost, area, areas_sr):
    """Each cell's plate. Cells go to near plates, at the least total distance for which every plate has its drawn area.
    That is a linear programme; it may split a few dozen cells between plates, and each is then given whole to one of
    them so that the largest error in any plate's area is as small as it can be."""
    cells, plates = cost.shape
    capacity = area/area.sum()*cells
    target = areas_sr*cells/FOUR_PI
    shares = _cheapest_shares(cost, capacity, target, cap_radius(areas_sr))
    owner = _whole_cells(shares, capacity, target)
    if (np.bincount(owner, minlength=plates) == 0).any():
        raise Refused("a plate has no cell")
    if float(np.abs(np.bincount(owner, weights=capacity, minlength=plates) - target).max()) > float(capacity.max()):
        raise Refused("a plate misses its area by more than a cell")
    return owner.astype(np.int64)


def _programme(cost, capacity, target, keep):
    cells, plates = cost.shape
    j, p = np.nonzero(keep)
    n = len(j)
    a = sparse.csr_matrix((np.ones(2*n), (np.concatenate([j, cells + p]), np.concatenate([np.arange(n), np.arange(n)]))), shape=(cells + plates, n))
    res = optimize.linprog(cost[j, p], A_eq=a[:-1], b_eq=np.concatenate([capacity, target])[:-1], bounds=(0, None), method="highs-ds",
                           options={"presolve": True, "time_limit": 600.0, "maxiter": 10**7, "primal_feasibility_tolerance": 1e-9,
                                    "dual_feasibility_tolerance": 1e-9, "disp": False})
    duals = getattr(getattr(res, "eqlin", None), "marginals", None)
    if res.status != 0 or res.x is None or duals is None:
        return None
    x = np.zeros((cells, plates))
    x[j, p] = res.x
    duals = np.asarray(duals)
    return x, duals[:cells], np.concatenate([duals[cells:], [0.0]])


def _plate_prices(cost, capacity, target, start):
    """A close guess at each plate's price, the handicap that gives it its area, by Newton's method on a blurred problem
    that is sharpened in steps."""
    prices, eps = np.array(start, dtype=float), 0.05

    def held(v):
        z = -(cost - v[None, :])/eps
        z -= z.max(axis=1, keepdims=True)
        part = np.exp(z)
        part /= part.sum(axis=1, keepdims=True)
        return capacity @ part, part
    while True:
        for _ in range(100):
            mass, part = held(prices)
            miss = target - mass
            if np.abs(miss).max() <= 1e-6*target.min():
                break
            slope = (np.diag(mass) - part.T @ (capacity[:, None]*part))/eps
            step = np.zeros(len(prices))
            step[1:] = np.linalg.lstsq(slope[1:, 1:], miss[1:], rcond=None)[0]
            size = 1.0
            while size > 1e-6 and not np.abs(target - held(prices + size*step)[0]).max() < np.abs(miss).max():
                size *= 0.5
            prices = prices + size*step
        if eps <= 1e-3:
            return prices
        eps = max(eps*0.3, 1e-3)


def _cheapest_shares(cost, capacity, target, start):
    """The programme's optimum. Only the pairs of cell and plate that could matter are offered; any pair the solution's
    own prices show to be worth having is added and the programme solved again, so the answer is that of all pairs."""
    gap = cost - _plate_prices(cost, capacity, target, start)[None, :]
    least, width = gap.min(axis=1, keepdims=True), 5e-3
    keep = gap <= least + width
    for _ in range(8):
        solved = _programme(cost, capacity, target, keep)
        if solved is None:
            width *= 2.0
            keep |= gap <= least + width
            continue
        shares, u, w = solved
        add = ((cost - u[:, None] - w[None, :]) < -_TOLERANCE) & ~keep
        if not add.any():
            break
        keep |= add
    else:
        solved = _programme(cost, capacity, target, np.ones(cost.shape, dtype=bool))
        if solved is None:
            raise Refused("the plates' layout has no solution")
        shares, u, w = solved
    reduced, positive = cost - u[:, None] - w[None, :], shares > 0.0
    holds = (np.all(np.abs(shares.sum(axis=1) - capacity) <= _TOLERANCE*capacity)
             and np.all(np.abs(shares.sum(axis=0) - target) <= _TOLERANCE*target)
             and np.all(shares >= -1e-12) and np.all(reduced >= -_TOLERANCE)
             and np.all(np.abs(reduced[positive]) <= _TOLERANCE)
             and int(positive.sum()) <= sum(cost.shape) - 1)
    if not holds:
        raise Refused("the plates' layout fails its checks")
    return shares


def _whole_cells(shares, capacity, target):
    """Minimise the largest plate area error, then move the fewest cells away from their largest share.
    Among those layouts keep as much of the original area on its plate as possible."""
    plates = shares.shape[1]
    owner = np.argmax(shares >= (shares.max(axis=1) - _TOLERANCE*capacity)[:, None], axis=1)
    split = np.flatnonzero((shares > 0.0).sum(axis=1) > 1)
    if not len(split):
        return owner
    kept = np.ones(len(owner), dtype=bool)
    kept[split] = False
    base = np.bincount(owner[kept], weights=capacity[kept], minlength=plates)
    pair_cell, pair_plate = [], []
    for j in split:
        for p in np.flatnonzero(shares[j] > 0.0):
            pair_cell.append(int(j))
            pair_plate.append(int(p))
    pair_cell, pair_plate = np.array(pair_cell), np.array(pair_plate)
    n = len(pair_cell)

    # One unknown, 0 or 1, for each pair, and a last one, the largest error.
    rows, cols, vals, lo, hi = [], [], [], [], []
    for r, j in enumerate(split):                             # each split cell goes to exactly one plate
        for k in np.flatnonzero(pair_cell == j):
            rows.append(r), cols.append(k), vals.append(1.0)
        lo.append(1.0), hi.append(1.0)
    r = len(split)
    for p in range(plates):                                   # each plate's area is within the largest error of its target
        for sign in (1.0, -1.0):
            for k in np.flatnonzero(pair_plate == p):
                rows.append(r), cols.append(k), vals.append(sign*capacity[pair_cell[k]])
            rows.append(r), cols.append(n), vals.append(-1.0)
            lo.append(-np.inf), hi.append(sign*(target[p] - base[p]))
            r += 1
    limits = optimize.LinearConstraint(sparse.csr_matrix((vals, (rows, cols)), shape=(r, n + 1)), lo, hi)

    def solve(objective, largest_error):
        res = optimize.milp(objective, constraints=limits, integrality=np.concatenate([np.ones(n), [0.0]]),
                            bounds=optimize.Bounds(np.zeros(n + 1), np.concatenate([np.ones(n), [largest_error]])), options=_MILP)
        if res.status != 0 or res.x is None:
            raise Refused("the cells split between plates cannot be given out: %s" % res.message)
        taken = np.round(res.x[:n]).astype(int)
        if np.abs(res.x[:n] - taken).max() > _TOLERANCE or np.any(np.bincount(pair_cell, weights=taken)[split] != 1):
            raise Refused("a cell split between plates was not given to exactly one")
        again = owner.copy()
        again[pair_cell[taken == 1]] = pair_plate[taken == 1]
        return again, float(np.abs(np.bincount(again, weights=capacity, minlength=plates) - target).max())

    first, least = solve(np.concatenate([np.zeros(n), [1.0]]), np.inf)
    # Losing a share costs its area. One more change costs the area of all split
    # cells, more than any saving from choosing a different set of shares.
    changed = owner[pair_cell] != pair_plate
    lost = capacity[pair_cell] - shares[pair_cell, pair_plate]
    cost = changed*capacity[split].sum() + lost
    second, error = solve(np.append(cost, 0.0), least + _TOLERANCE)
    return second if error <= least + _TOLERANCE else first
