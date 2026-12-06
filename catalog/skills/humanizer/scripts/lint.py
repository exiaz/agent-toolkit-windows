#!/usr/bin/env python3
"""Auditor kaidah baku, kalke, dan klise AI (mesin humanizer-id karya apissaj, MIT).

Pakai dari akar skill:
    python scripts/lint.py berkas.md --preset akademik|dinas|jurnalistik|umum [--kampus ui]

Hanya melaporkan. --fix dan --write sengaja diblokir: autofix bawaan mengambil saran
pertama secara buta dan terbukti merusak kalimat ("Oleh karena itu, dapat disimpulkan
bahwa" menjadi "Oleh karena itu, Dengan demikian,"), serta mengganti kata yang sah
(metodologi menjadi metode). Perbaikan dilakukan agen kalimat demi kalimat.
"""
import os
import sys

if any(a in ("--fix", "--write", "-w") for a in sys.argv[1:]):
    sys.exit("lint.py hanya mengaudit; --fix/--write dinonaktifkan (lihat docstring).")

for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from humanizer_id.engine import main  # noqa: E402

if __name__ == "__main__":
    main()
