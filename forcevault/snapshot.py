class Snapshot:
    """A closable, with-able left-closed/right-open range read point.

    The entry plan is frozen at construction: each entry carries the
    open-time winning Ref and every same-version replica known then.  Leases
    are pinned on every segment named by the plan, so later replacement or
    compaction (which may drop and unlink segments) cannot change what this
    read point emits, and a damaged primary extent can be served from a
    pinned same-version replica.  Iteration yields rows in key order.
    """

    def __init__(self, reader, plan):
        self.reader = reader
        self.entries = iter(plan)
        self.leases = {}
        self.closed = False
        try:
            for _key, primary, candidates in plan:
                for ref in candidates:
                    if ref.name not in self.leases:
                        try:
                            self.leases[ref.name] = reader.payloads.open(ref.name)
                        except FileNotFoundError:
                            self.leases[ref.name] = None
        except BaseException:
            self.close()
            raise

    def __iter__(self):
        return self

    def __next__(self):
        if self.closed:
            raise StopIteration
        key, primary, candidates = next(self.entries)
        return key, self.reader.resolve(primary, self.leases, candidates)

    def close(self):
        for lease in self.leases.values():
            if lease is not None:
                lease.close()
        self.leases.clear()
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
