"""Irisan 2: closure + upvalue melawan folder closure
suite resmi (13 berkas)."""
import sys

import uji_suite

if __name__ == "__main__":
    sys.exit(0 if uji_suite.jalankan(["closure"],
             label="(irisan 2)") else 1)
