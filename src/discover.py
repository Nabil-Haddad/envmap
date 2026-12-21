from pathlib import Path
from config import home_dir, sample_dir, SKIP_DIRS, SKIP_FULL_PATHS
import os  
import sys
from collections.abc import Iterator  # type hint used to describe a generator

# Algorithm
# 1. Walk the directory tree, starting from the home directory.
# 2. Skip only large directories that we are sure contain no environments.
# 3. In each directory, check for an environment marker:
#    a pyvenv.cfg file (venv) or a conda-meta/ directory (conda).
# 4. If a marker is found, store the full path of the directory that contains it.
# 5. Yield every visited folder with a flag saying whether it is an environment,
#    so the caller can show progress and collect the environment paths itself.


def discover(path: Path) -> Iterator[tuple[str, bool, str | None]]:  # a generator: it yields (folder, is_env, env_type) one at a time
    for dirpath, dirnames, filenames in os.walk(path):
        current_dir = Path(dirpath)
        # 1. Remove skipped folders in-place so os.walk never enters them
        dirnames[:] = [ d for d in dirnames if d not in SKIP_DIRS and (current_dir / d) not in SKIP_FULL_PATHS ]
        # 2. Check if the current folder is a virtual environment
        is_env = "pyvenv.cfg" in filenames or "conda-meta" in dirnames  # True for a venv or a conda env
        if "pyvenv.cfg" in filenames:
            env_type = "pip"
        elif "conda-meta" in dirnames:
            env_type = 'conda'
        else:
            env_type = None
        if is_env:
            # A conda base keeps other environments in envs/, so keep walking only there
            dirnames[:] = [d for d in dirnames if d == "envs" and "conda-meta" in dirnames]
        # 3. Hand this folder to the caller, then pause here until the next one is requested
        yield dirpath, is_env , env_type
