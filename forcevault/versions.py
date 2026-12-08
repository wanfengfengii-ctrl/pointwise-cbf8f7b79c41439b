from .bounds import includes


def selected(runs, start=None, stop=None):
    result = {}
    for run in runs:
        for row in run.rows:
            if not includes(row.key, start, stop):
                continue
            previous = result.get(row.key)
            if previous is None or previous.version < row.version:
                result[row.key] = row
    return tuple(result[key] for key in sorted(result))


def freeze(runs, start=None, stop=None):
    """Build the stable read plan for a range read point opened now.

    Each in-range key contributes one primary Ref (the winning version at
    open time, chosen exactly like :func:`selected`) plus every catalog Ref
    carrying the same ``(key, version)``.  Those same-version Refs are
    complete replicas of the open-time sample: a damaged primary extent can
    be rescued from another replica without ever substituting a newer
    version of the same key.  The plan (and the leases pinned to its segment
    files) stays valid after later replacement or compaction drops runs.
    """
    primaries = selected(runs, start, stop)
    groups = {}
    for run in runs:
        for row in run.rows:
            groups.setdefault((row.key, row.version), []).append(row)
    plan = []
    for primary in primaries:
        replicas = groups.get((primary.key, primary.version), (primary,))
        candidates = (primary,) + tuple(ref for ref in replicas if ref is not primary)
        plan.append((primary.key, primary, candidates))
    return tuple(plan)


def latest(runs, key, exclude=None):
    winner = None
    for run in runs:
        if run.name == exclude:
            continue
        for row in run.rows:
            if row.key == key and (winner is None or winner.version < row.version):
                winner = row
    return winner
