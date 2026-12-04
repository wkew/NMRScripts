"""Compatibility entry point for existing TopSpin AU and xpy commands."""

import os
import sys

driver = os.path.join(os.path.dirname(sys.argv[0]), "whisky.py")
execfile(driver, dict(globals(), _whisky_args=["ethanol"] + list(sys.argv[1:])))
