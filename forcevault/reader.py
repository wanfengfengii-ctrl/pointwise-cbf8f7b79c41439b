from .errors import Damaged
from .runs import digest


class Reader:
    def __init__(self, catalog, payloads, lock):
        self.catalog, self.payloads, self.lock = catalog, payloads, lock

    def _fetch(self, ref, lease):
        """Read and verify one exact Ref.  Returns None when the source is
        absent, unreadable or its bytes fail the content checksum."""
        try:
            if lease is None:
                with self.payloads.open(ref.name) as source:
                    raw = source.read(ref.size, ref.offset)
            else:
                raw = lease.read(ref.size, ref.offset)
        except FileNotFoundError:
            return None
        except OSError:
            # A failing extent (for example a read-only/failed disk slot)
            # must not abort resolution while another valid replica exists.
            return None
        if len(raw) == ref.size and digest(raw) == ref.digest:
            return raw
        return None

    def version_group(self, key, version):
        """All catalog Refs for the exact (key, version), in run order."""
        group = []
        for run in self.catalog.runs.values():
            for row in run.rows:
                if row.key == key and row.version == version:
                    group.append(row)
        return tuple(group)

    def resolve(self, primary, leases=None, candidates=None):
        """Return the verified original bytes of ``primary``'s exact version.

        ``candidates`` is the frozen replica list of an opened range read
        point; otherwise the live catalog's same-(key, version) group is
        used.  A newer version of the same key is never accepted as a
        substitute.  If no source for this exact version verifies, raise
        Damaged carrying key and version so callers can report the gap
        while neighbouring keys stay readable.
        """
        with self.lock:
            if candidates is None:
                candidates = self.version_group(primary.key, primary.version)
                if primary not in candidates:
                    candidates = (primary,) + candidates
            for ref in candidates:
                lease = leases.get(ref.name) if leases is not None else None
                raw = self._fetch(ref, lease)
                if raw is not None:
                    return raw
            raise Damaged(primary.key, primary.version)

    def read(self, ref, lease=None):
        leases = {ref.name: lease} if lease is not None else None
        return self.resolve(ref, leases=leases)

    def get(self, key):
        with self.lock:
            ref = self.catalog.latest(key)
            return None if ref is None else self.resolve(ref)
