from dataclasses import dataclass, asdict
from pathlib import Path
from config import GENERIC_NAMES
from collections import Counter

@dataclass
class EnvInfo:
    name: str
    path : str
    python_version : str
    type : str
    packages : list[dict]  # each package is {"name", "version", "source"}


@dataclass
class Snapshot:  # the result of one saved scan
    root: str  # the folder that was scanned
    scanned_at: str  # when the scan ran, as text like 2026-12-21T10:30:00
    envs: list[EnvInfo]  # the environments found under root


@dataclass
class EnvChange:  # what changed inside one environment that exists in both scans
    name: str
    path: str
    type: tuple[str, str] | None  # (old, new), or None when unchanged
    python_version: tuple[str, str] | None
    added: list[dict]  # packages that are new
    removed: list[dict]  # packages that are gone
    changed: list[tuple[str, str, str]]  # (package, old version, new version)


@dataclass
class GpuFinding:  # one library of one environment that is built for the GPU
    env: EnvInfo
    library: str  # the package name, e.g. torch
    version: str
    cuda: str  # the CUDA version, or "-" when the evidence does not give it
    evidence: str  # why it was listed


@dataclass
class ScanChanges:  # the difference between the saved scan and a new one
    new_envs: list[EnvInfo]
    deleted_envs: list[EnvInfo]
    changed_envs: list[EnvChange]

    @property
    def has_changes(self) -> bool:
        return bool(self.new_envs or self.deleted_envs or self.changed_envs)


def build_env_list(found_envs: list[tuple[str, str, str, list[dict]]]) -> list[EnvInfo]:
    paths = [(Path(p), type_env, version, packages) for p , type_env, version, packages in found_envs]  # each item is (path, type, version, packages)

    # Step 1: the folders of each path, without the drive or the root, and how many of them the first name uses
    parts = [p.parts[1:] if p.anchor else p.parts for p, *_ in paths]
    # "Deployable_web_app/.venv" for generic names, the folder's own name for named conda/virtualenv envs like "data-science"
    depth = [min(2 if p.name in GENERIC_NAMES else 1, len(names)) for (p, *_), names in zip(paths, parts)]

    def names_at(depths: list[int]) -> list[str]:
        return ["/".join(names[len(names) - d:]) for names, d in zip(parts, depths)]

    # Step 2: while names still collide, give each colliding environment one more parent folder
    names = names_at(depth)
    while True:
        counts = Counter(names)
        grown = False
        for i, name in enumerate(names):
            if counts[name] > 1 and depth[i] < len(parts[i]):
                depth[i] += 1
                grown = True
        if not grown:
            break
        names = names_at(depth)

    return [EnvInfo(name=name, path=str(p), python_version=version, type=type_env, packages=packages)
            for (p, type_env, version, packages), name in zip(paths, names)]
