"""Small common utilities for immutable experiment artifacts."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import platform
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd
import sklearn

from ._version import __version__


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def identifier(prefix: str) -> str:
    return f"{prefix}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:12]}"


def digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def file_digest(path: Path) -> str:
    checksum = sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def versions() -> dict[str, str]:
    return {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "scikit-learn": sklearn.__version__, "sagapep": __version__}


def new_experiment(root: Path, prefix: str) -> Path:
    path = root / identifier(prefix)
    path.mkdir(parents=True, exist_ok=False)
    return path
