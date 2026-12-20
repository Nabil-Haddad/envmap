from dataclasses import dataclass, asdict
from models import EnvInfo
from pathlib import Path
from config import GENERIC_NAMES
from collections import Counter

@dataclass
class EnvInfo:
    name: str
    path : str
    python_version : str

    

def build_env_list(found_paths: list[str]) -> list[EnvInfo]:
    paths = [Path(p) for p in found_paths]
    
    # Step 1: Assign smart initial names
    raw_names = []
    for p in paths:
        if p.name in GENERIC_NAMES:
            # e.g., "Deployable_web_app/.venv"
            raw_names.append(f"{p.parent.name}/{p.name}")
        else:
            # Named conda/virtualenv envs like "data-science" keep their own name
            raw_names.append(p.name)

    # Step 2: Check if any names STILL collide (e.g. two "api/.venv" folders)
    counts = Counter(raw_names)
    
    env_list = []
    for p, name in zip(paths, raw_names):
        if counts[name] > 1:
            # Add one more parent level to disambiguate: "Learning_projects/api/.venv"
            unique_name = f"{p.parent.parent.name}/{name}"
        else:
            unique_name = name
            
        env_list.append(EnvInfo(name=unique_name, path=str(p), python_version= 0.0))
        
    return env_list


