import json
import sys
from pathlib import Path

import pytest

from envmap.models import EnvInfo, Snapshot

POSIX_ONLY = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX system")


def pkg(name, version, source="pip"):
    return {"name": name, "version": version, "source": source}


def make_env(name, path, packages=(), type="venv", python="3.11.4"):
    return EnvInfo(name=name, path=str(path), python_version=python, type=type, packages=list(packages))


def make_snapshot(envs, root="/r", scanned_at="2026-01-01T00:00:00"):
    return Snapshot(root=str(root), scanned_at=scanned_at, envs=list(envs))


def make_venv(root, packages=(), cfg="version = 3.11.4\n", python_dir="python3.11"):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if cfg is not None:
        (root / "pyvenv.cfg").write_text(cfg)
    site = root / "lib" / python_dir / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    for entry in packages:
        (site / f"{entry}.dist-info").mkdir(exist_ok=True)
    return root


def make_conda(root, records=(), python="3.10.20", dist_infos=()):
    root = Path(root)
    meta = root / "conda-meta"
    meta.mkdir(parents=True, exist_ok=True)
    (meta / "history").write_text("")
    if python:
        (meta / f"python-{python}-h0_0.json").write_text(json.dumps({"version": python}))
    for record in records:
        (meta / f"{record}.json").write_text("{}")
    site = root / "lib" / "python3.10" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    for folder, installer, metadata in dist_infos:
        info = site / f"{folder}.dist-info"
        info.mkdir()
        if installer is not None:
            (info / "INSTALLER").write_text(installer + "\n")
        if metadata:
            (info / "METADATA").write_text("Name: x\n")
    return root


def as_dict(packages):
    return {p["name"]: (p["version"], p["source"]) for p in packages}
