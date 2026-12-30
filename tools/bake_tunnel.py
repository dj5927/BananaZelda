#!/usr/bin/env python3
"""smz3/data/tunnel.pack: the shapes of voyage.py's tunnels, which take a slow handheld seconds to work out"""
import os
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smz3 import voyage  # noqa: E402

with open(voyage.PACK, "wb") as f:
    f.write(zlib.compress(b"".join(a + b for a, b in map(voyage.shape, voyage.SHAPES)), 9))
print(os.path.getsize(voyage.PACK), "bytes")
