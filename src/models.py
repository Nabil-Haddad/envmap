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



def build_env_list(found_envs: list[tuple[str, str, str, list[dict]]]) -> list[EnvInfo]:
    paths = [(Path(p), type_env, version, packages) for p , type_env, version, packages in found_envs]  # each item is (path, type, version, packages)

    # Step 1: Assign smart initial names
    raw_names = []
    for p , *_ in paths:  # only the path is needed to choose a name
        if p.name in GENERIC_NAMES:
            # e.g., "Deployable_web_app/.venv"
            raw_names.append(f"{p.parent.name}/{p.name}")
        else:
            # Named conda/virtualenv envs like "data-science" keep their own name
            raw_names.append(p.name)

    # Step 2: Check if any names STILL collide (e.g. two "api/.venv" folders)
    counts = Counter(raw_names)
    
    env_list = []
    for (p, type_env, version, packages), name in zip(paths, raw_names):  # unpack the item while looping
        if counts[name] > 1:
            # Add one more parent level to disambiguate: "Learning_projects/api/.venv"
            unique_name = f"{p.parent.parent.name}/{name}"
        else:
            unique_name = name
            
        env_list.append(EnvInfo(name=unique_name, path=str(p), python_version=version, type=type_env, packages=packages))
        
    return env_list


