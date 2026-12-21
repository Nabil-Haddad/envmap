from pathlib import Path
from config import home_dir, sample_dir, SKIP_FULL_PATHS, is_skipped_name, is_junction
import os
import sys
import json  # conda-meta files are JSON
import re  # to match the name of the python package file in conda-meta
from collections.abc import Iterator  # type hint used to describe a generator

# Algorithm
# 1. Walk the directory tree, starting from the home directory.
# 2. Skip only large directories that we are sure contain no environments.
# 3. In each directory, check for an environment marker:
#    a pyvenv.cfg file (venv) or a conda-meta/ directory (conda).
# 4. If a marker is found, store the full path of the directory that contains it.
# 5. Yield every visited folder with a flag saying whether it is an environment,
#    so the caller can show progress and collect the environment paths itself.


def read_venv_version(env_path: Path) -> tuple[str, str]:
    # Read pyvenv.cfg and return (python version, tool that created the environment).
    try:
        text = (env_path / "pyvenv.cfg").read_text(encoding="utf-8", errors="ignore")
    except OSError:  # missing or unreadable file: it is still a venv-style environment
        return "Unknown", "venv"
    values = {}
    for line in text.splitlines():
        key, _, value = line.partition("=")  # lines look like "version = 3.13.5"
        if value.strip():  # an empty value does not count
            values[key.strip()] = value.strip()
    # venv writes 'version', uv and virtualenv write 'version_info'
    version = values.get("version") or values.get("version_info") or "Unknown"
    # uv and virtualenv add a line with their own name and version; plain venv adds neither
    if "uv" in values:
        tool = "uv"
    elif "virtualenv" in values:
        tool = "virtualenv"
    else:
        tool = "venv"
    return version, tool


def read_conda_version(env_path: Path) -> str:
    # Read the Python version from the python package file in conda-meta, e.g. python-3.10.20-h741d88c_0.json.
    try:
        for file in (env_path / "conda-meta").iterdir():
            # "python-" followed by a digit, so python-dateutil and python-flatbuffers do not match
            if re.match(r"python-\d", file.name) and file.suffix == ".json":
                return json.loads(file.read_text(encoding="utf-8")).get("version", "Unknown")
    except (OSError, json.JSONDecodeError):  # unreadable folder or broken file
        return "Unknown"
    return "Unknown"  # this conda environment has no python package


def discover(path: Path) -> Iterator[tuple[str, bool, str | None, str | None]]:  # a generator: it yields (folder, is_env, env_type, python_version) one at a time
    for dirpath, dirnames, filenames in os.walk(path):
        current_dir = Path(dirpath)
        # 1. Remove skipped folders in-place so os.walk never enters them
        dirnames[:] = [ d for d in dirnames if not is_skipped_name(d) and (current_dir / d) not in SKIP_FULL_PATHS and not is_junction(current_dir / d) ]
        # 2. Check if the current folder is a virtual environment
        is_env = "pyvenv.cfg" in filenames or "conda-meta" in dirnames  # True for a venv or a conda env
        python_version = None  # stays None for folders that are not environments
        if "pyvenv.cfg" in filenames:
            python_version, env_type = read_venv_version(current_dir)  # the file tells which tool made it
        elif "conda-meta" in dirnames:
            env_type = 'conda'
            python_version = read_conda_version(current_dir)
        else:
            env_type = None
        if is_env:
            # A conda base keeps other environments in envs/, so keep walking only there
            dirnames[:] = [d for d in dirnames if d == "envs" and "conda-meta" in dirnames]
        # 3. Hand this folder to the caller, then pause here until the next one is requested
        yield dirpath, is_env , env_type, python_version
