import unittest
from incident import run


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.discover('tests')
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)
    raise SystemExit(run())
