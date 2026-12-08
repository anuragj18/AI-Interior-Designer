import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for p in (os.path.join(ROOT, "packages"), os.path.join(ROOT, "apps", "api"), ROOT):
    sys.path.insert(0, p)
