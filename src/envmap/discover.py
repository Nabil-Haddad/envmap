from pathlib import Path
from .config import SKIP_FULL_PATHS, is_skipped_name, is_junction
import os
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
    release = re.match(r"\d+(?:\.\d+){0,2}", version)  # virtualenv writes 3.11.4.final.0: keep 3.11.4
    if release:
        version = release.group()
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
        files = sorted((env_path / "conda-meta").iterdir())
    except OSError:  # no conda-meta folder, or it cannot be read
        return "Unknown"
    for file in files:
        # "python-" followed by a digit, so python-dateutil and python-flatbuffers do not match
        if re.match(r"python-\d", file.name) and file.suffix == ".json":
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
            except (OSError, ValueError):  # a broken file must not hide a good one
                continue
            if isinstance(data, dict) and isinstance(data.get("version"), str):
                return data["version"]
    return "Unknown"  # this conda environment has no python package


def normalize_name(name: str) -> str:
    # lower case, and every run of '-', '_' and '.' becomes a single '-' (the PyPI rule): Scikit_Learn -> scikit-learn
    return re.sub(r"[-_.]+", "-", name).lower()


def version_key(version: str) -> tuple:
    # something that can be compared: "2.20.0" is higher than "2.19.1", and "2.0.0rc1" is lower than "2.0.0"
    # the label after '+' (+cu124) is not part of the ranking
    main = version.split("+", 1)[0]
    match = re.match(r"[^\d]*(\d+(?:\.\d+)*)", main)
    release = [int(n) for n in match.group(1).split(".")] if match else []
    while release and release[-1] == 0:  # 1.0 and 1.0.0 are the same version
        release.pop()
    rest = main[match.end():] if match else ""
    pre = re.search(r"(?:alpha|beta|preview|pre|rc|dev|a|b|c)[.\-_]?(\d*)", rest, re.I)
    post = re.search(r"post[.\-_]?(\d*)", rest, re.I)
    if pre:
        return tuple(release), 0, int(pre.group(1) or 0)  # a pre-release comes before the release
    if post:
        return tuple(release), 1, 1 + int(post.group(1) or 0)
    return tuple(release), 1, 0


def find_site_packages(env_path: Path) -> Path | None:
    # Windows: Lib/site-packages. Linux and macOS: lib/python3.x/site-packages
    candidates = [env_path / "Lib" / "site-packages"]
    candidates += sorted((env_path / "lib").glob("python3*/site-packages"))
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return None  # an environment without installed packages


TORCH_CUDA = re.compile(r"^cuda\b[^=\n]*=\s*(?:None|['\"]([^'\"]+)['\"])", re.MULTILINE)
TORCH_HIP = re.compile(r"^hip\b[^=\n]*=\s*['\"]([^'\"]+)['\"]", re.MULTILINE)
TF_IS_CUDA = re.compile(r"\('is_cuda_build',\s*(True|False)\)")
TF_CUDA_VERSION = re.compile(r"\('cuda_version',\s*'([^']*)'\)")


def read_cuda_build(env_path: Path, family: str) -> str | None:
    # asks the installed library itself how it was built, by reading one small file; no folder walk
    # returns the CUDA version, "rocm", "cpu", or None when the file is missing or unreadable
    site_packages = find_site_packages(env_path)
    if site_packages is None:
        return None
    if family == "torch":
        build_file = site_packages / "torch" / "version.py"
    elif family == "tensorflow":
        build_file = site_packages / "tensorflow" / "python" / "platform" / "build_info.py"
    else:
        return None
    try:
        text = build_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if family == "torch":
        cuda = TORCH_CUDA.search(text)
        if cuda is None:  # the file does not have the line, so it says nothing
            return None
        if cuda.group(1):
            return cuda.group(1)
        return "rocm" if TORCH_HIP.search(text) else "cpu"
    is_cuda = TF_IS_CUDA.search(text)
    if is_cuda is None:
        return None
    if is_cuda.group(1) == "False":
        return "cpu"
    version = TF_CUDA_VERSION.search(text)
    return version.group(1) if version and version.group(1) else "?"


def list_dist_info(site_packages: Path) -> list[tuple[str, str, str]]:
    # Steps 1-3 of the venv algorithm. Returns (normalised name, version, folder name) for every
    # .dist-info folder. Only file names are used, no file is opened.
    try:
        entries = os.listdir(site_packages)
    except OSError:
        return []
    found = []
    for entry in entries:
        # 1. keep only the .dist-info entries: numpy/, numpy.libs/, __pycache__/ and *.pth files are dropped
        if not entry.endswith(".dist-info"):
            continue
        # 2. remove the ending and split on the last '-':  scikit_learn-1.3.0  ->  scikit_learn, 1.3.0
        name, _, version = entry[:-len(".dist-info")].rpartition("-")
        if not name:  # a folder that does not follow the name-version pattern
            continue
        # 3. normalise the name
        found.append((normalize_name(name), version, entry))
    return found


EGG_INFO = re.compile(r"^(?P<name>.+?)-(?P<version>\d[^-]*)(?:-py\d+(?:\.\d+)*)?\.egg-info$")


def list_egg_info(site_packages: Path) -> list[tuple[str, str]]:
    # Old-style records (setup.py installs, and a few conda packages): munkres-1.1.4-py3.9.egg-info. File names only.
    # Returns (normalised name, version). A develop-mode folder such as mypkg.egg-info has no version, so it is skipped
    try:
        entries = os.listdir(site_packages)
    except OSError:
        return []
    best = {}  # a name can have two records after an upgrade; the highest version wins, as for .dist-info
    for entry in entries:
        match = EGG_INFO.match(entry)
        if match:
            name = normalize_name(match["name"])
            if name not in best or version_key(match["version"]) > version_key(best[name]):
                best[name] = match["version"]
    return list(best.items())


def read_venv_packages(env_path: Path) -> list[dict]:
    # Libraries and tools installed in a venv-style environment, as [{"name", "version", "source"}]
    site_packages = find_site_packages(env_path)
    best = {}  # normalised name -> (version, folder)
    for name, version, folder in list_dist_info(site_packages) if site_packages else []:
        # an interrupted upgrade can leave an old .dist-info behind, so when a name appears twice the highest version wins
        if name not in best or version_key(version) > version_key(best[name][0]):
            best[name] = (version, folder)
    found = {name: {"name": name, "version": version, "source": installer_of(site_packages / folder)} for name, (version, folder) in best.items()}
    # an .egg-info is the weakest record: it counts only for a name that has no .dist-info
    for name, version in list_egg_info(site_packages) if site_packages else []:
        if name not in found:
            found[name] = {"name": name, "version": version, "source": "pip"}
    return [found[name] for name in sorted(found)]


def installer_of(dist_info: Path) -> str:
    # pip, uv and conda each write their own name into the INSTALLER file of a .dist-info folder
    # a missing file or any other tool (poetry, rye...) counts as pip
    try:
        installer = (dist_info / "INSTALLER").read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return "pip"
    return installer if installer in ("conda", "uv") else "pip"


def read_conda_packages(env_path: Path) -> list[dict]:
    # Libraries and tools installed in a conda environment: the conda packages, plus the ones installed with pip
    found = {}  # normalised name -> package
    try:
        files = os.listdir(env_path / "conda-meta")
    except OSError:
        return []
    for file in files:
        # 1. keep only the .json files: 'history' has no .json ending, so it is ignored
        if not file.endswith(".json"):
            continue
        # 2. remove the ending and split from the right twice:  python-dateutil-2.9.0.post0-pyhe01879c_2  ->  name, version, build
        parts = file[:-len(".json")].rsplit("-", 2)
        if len(parts) != 3:
            continue
        name, version, _ = parts
        found[normalize_name(name)] = {"name": name, "version": version, "source": "conda"}
    # 3. add the .dist-info folders from site-packages
    site_packages = find_site_packages(env_path)
    if site_packages is None:
        return sorted(found.values(), key=lambda package: package["name"])
    groups = {}  # normalised name -> every (version, folder) found for it
    for name, version, folder in list_dist_info(site_packages):
        groups.setdefault(name, []).append((version, folder))
    for name, items in groups.items():
        known = found.get(name)
        # conda's record stands while conda's own .dist-info is still on disk (INSTALLER says conda), even when its
        # version differs (pdfminer.six has 0.0.0). A stale pip copy with a higher version can sit next to it (pillow,
        # protobuf). pip removes conda's copy when it replaces a package, and a half-deleted one has no INSTALLER
        # (tensorflow). Older environments may lack INSTALLER, so a complete .dist-info of the same version also counts
        if known and any(installer_of(site_packages / folder) == "conda"
                         or (version_key(version) == version_key(known["version"]) and (site_packages / folder / "METADATA").exists())
                         for version, folder in items):
            continue
        # otherwise pip changed the package after conda installed it (or conda does not know it): the highest version wins
        version, folder = max(items, key=lambda item: version_key(item[0]))
        found[name] = {"name": name, "version": version, "source": installer_of(site_packages / folder)}
    # an .egg-info is the weakest record: it adds a package only when neither conda nor a .dist-info knows the name
    for name, version in list_egg_info(site_packages):
        if name not in found:
            found[name] = {"name": name, "version": version, "source": "pip"}
    return sorted(found.values(), key=lambda package: package["name"])


def inspect_folder(current_dir: Path, dirnames: list[str], filenames: list[str]) -> tuple[bool, str | None, str | None, list[dict] | None]:
    # tells whether one folder is an environment; returns (is_env, env_type, python_version, packages)
    # shared by the scan, which walks the tree, and `register`, which looks at one folder
    if "pyvenv.cfg" in filenames:
        python_version, env_type = read_venv_version(current_dir)  # the file tells which tool made it
        return True, env_type, python_version, read_venv_packages(current_dir)
    if "conda-meta" in dirnames:
        return True, "conda", read_conda_version(current_dir), read_conda_packages(current_dir)
    return False, None, None, None  # not an environment


def discover(path: Path) -> Iterator[tuple[str, bool, str | None, str | None, list[dict] | None]]:  # a generator: it yields (folder, is_env, env_type, python_version, packages) one at a time
    for dirpath, dirnames, filenames in os.walk(path):
        current_dir = Path(dirpath)
        # 1. Remove skipped folders in-place so os.walk never enters them
        dirnames[:] = [ d for d in dirnames if not is_skipped_name(d) and (current_dir / d) not in SKIP_FULL_PATHS and not is_junction(current_dir / d) ]
        # 2. Check if the current folder is a virtual environment
        is_env, env_type, python_version, packages = inspect_folder(current_dir, dirnames, filenames)
        if is_env:
            # A conda base keeps other environments in envs/, so keep walking only there
            dirnames[:] = [d for d in dirnames if d == "envs" and "conda-meta" in dirnames]
        # 3. Hand this folder to the caller, then pause here until the next one is requested
        yield dirpath, is_env , env_type, python_version, packages
