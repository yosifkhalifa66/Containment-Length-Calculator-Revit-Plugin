# -*- coding: utf-8 -*-
"""Run the pure-Python containment calculation tests.

Usage:
    python run_tests.py
"""

from __future__ import absolute_import, print_function

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(ROOT, "ContainmentLength.extension", "lib")
TESTS = os.path.join(ROOT, "tests")

for path in (LIB, TESTS):
    if path not in sys.path:
        sys.path.insert(0, path)


def main():
    loader = unittest.TestLoader()
    suite = loader.discover(TESTS, pattern="test_*.py", top_level_dir=TESTS)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
