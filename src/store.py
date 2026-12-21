import json
from dataclasses import asdict
from datetime import datetime  # used to record when a scan ran
from models import EnvInfo, Snapshot
from pathlib import Path

FORMAT_VERSION = 1  # bump this when the layout of the file changes, so old files are ignored


def save_envs(envs: list[EnvInfo], root: Path, filepath : str = "env.json")-> None:
    # the file is now an object: format version, scanned folder, scan time and the environments
    data = {
        "version": FORMAT_VERSION,
        "root": str(root),  # remember which folder this scan covered
        "scanned_at": datetime.now().isoformat(timespec="seconds"),  # local time, no microseconds
        # converts each EnvInfo object into a plain dict
        "envs": [asdict(env) for env in envs],
    }

    with open(filepath,"w", encoding="utf_8") as f:
        json.dump(data, f, indent=2)


def load_envs(filepath : str = "env.json") -> Snapshot | None:
    # Verify that the path exist
    if not Path(filepath).exists():
        return None
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
        if raw_data.get("version") != FORMAT_VERSION:  # an old list-style file fails here (a list has no .get)
            return None
        # Unpack each dict (**item) straight back into an EnvInfo object
        envs = [EnvInfo(**data) for data in raw_data["envs"]]
        return Snapshot(root=raw_data["root"], scanned_at=raw_data["scanned_at"], envs=envs)
    except (json.JSONDecodeError, AttributeError, KeyError, TypeError):
        # broken, old or unexpected content: behave as if there were no saved scan, so a new scan rebuilds it
        return None
