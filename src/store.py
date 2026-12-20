import json
from dataclasses import asdict
from models import EnvInfo
from pathlib import Path



def save_envs(envs: list[EnvInfo], filepath : str = "env.json")-> None:
    # converts each EnvInfo object into a plain dict
    data = [asdict(env) for env in envs]
    
    with open(filepath,"w", encoding="utf_8") as f:
        json.dump(data, f, indent=2)


def load_envs(filepath : str = "env.json") -> list[EnvInfo]:
    if not Path(filepath).exists():
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

     # Unpack each dict (**item) straight back into an EnvInfo object
    return [EnvInfo(**data) for data in raw_data]



