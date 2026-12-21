import os
import sys
import pydantic
from pathlib import Path


root_dir = Path(Path.cwd().anchor)
home_dir = Path.home()
working_dir = Path(__file__).resolve().parent.parent
sample_dir = working_dir / "sample_tree"


def data_dir() -> Path:
    # ENVMAP_HOME overrides the location, which also makes testing possible
    if "ENVMAP_HOME" in os.environ:
        return Path(os.environ["ENVMAP_HOME"])
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", home_dir / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = home_dir / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", home_dir / ".local" / "share"))
    return base / "envmap"


STORE_FILE = data_dir() / "env.json"

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".cache",
    ".npm",
    ".cargo",
    ".rustup",
    ".gradle",
    ".m2",
    ".mozilla",
    ".var",
    "Trash",
    "snap",
    ".docker",
}
SKIP_FULL_PATHS = {
    home_dir / ".config/google-chrome",
    home_dir / ".local/share/Trash",
}

GENERIC_NAMES = {".venv", "venv", "env", ".env"}



def subfolders(directory: Path) -> None:
    subfolders = [p for p in directory.iterdir() if p.is_dir()]

    for s in subfolders:
        print(s.name)


if __name__ == "__main__":
    subfolders(home_dir)