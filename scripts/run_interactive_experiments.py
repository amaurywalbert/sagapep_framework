"""Ponto de entrada sem instalação prévia para o executor interativo SAGAPEP."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sagapep.interactive import main


if __name__ == "__main__":
    main()
