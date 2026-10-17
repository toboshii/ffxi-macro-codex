#!/usr/bin/env python3
"""Entry point: ./macros.py pull|push|restore|where|validate|migrate-waits|emulate (see README.md)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from macrocodex.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
