from .errors import InterruptedWrite
from .runs import stage


def repair(db, segment, hook, short_after):
    with db.maintenance:
        with db.lock:
            run = db.catalog.runs[segment]
            if run.pending:
                raise ValueError('only sorted segments may be replaced')
        # Read every row at its exact version.  A damaged extent is rescued
        # from another complete same-version source by the reader; a newer
        # version of the same key can never masquerade as the replaced one.
        replacement = stage(db.payloads, 'seg',
                            ((r.key, r.version, db.reader.read(r)) for r in run.rows))
        hook('staged')
        with db.lock:
            # Drop the old segment and publish the replacement in ONE catalog
            # frame.  A short write (or a kill before the frame is complete)
            # leaves the previous committed state intact on reopen, so the
            # old segment and its valid sources remain readable; a complete
            # frame atomically switches to the replacement.
            try:
                db.catalog.publish(replacement, drop=(segment,), short_after=short_after)
            except InterruptedWrite:
                hook('short')
                raise
            hook('published')
            db.payloads.retire((segment,))
        return replacement.name
