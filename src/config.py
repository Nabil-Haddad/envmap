import os
import sys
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
    "$Recycle.Bin",  # Windows
    "System Volume Information",  # Windows
}
SKIP_FULL_PATHS = {
    home_dir / ".config/google-chrome",
    home_dir / ".local/share/Trash",
    # Windows: big folders of caches and installed programs that never hold environments.
    # AppData itself is not skipped, because Poetry keeps its environments in AppData\Local\pypoetry.
    home_dir / "AppData/Local/Microsoft",
    home_dir / "AppData/Local/Temp",
    home_dir / "AppData/Local/Packages",
    home_dir / "AppData/Local/Google",
    home_dir / "AppData/Local/npm-cache",
    home_dir / "AppData/Roaming/Microsoft",
    home_dir / "AppData/Roaming/npm",
}

IS_WINDOWS = sys.platform == "win32"
if IS_WINDOWS and "SystemRoot" in os.environ:
    SKIP_FULL_PATHS.add(Path(os.environ["SystemRoot"]))  # C:\Windows

# Windows folder names are not case sensitive, so compare them in lower case there
_SKIP_NAMES = {name.casefold() for name in SKIP_DIRS} if IS_WINDOWS else set(SKIP_DIRS)


def is_skipped_name(name: str) -> bool:
    return (name.casefold() if IS_WINDOWS else name) in _SKIP_NAMES


def is_junction(path: Path) -> bool:
    # A Windows junction is a folder link that os.walk does not recognise, so following it can loop forever
    if not IS_WINDOWS:
        return False  # no junctions on other systems, so no system call is needed
    try:
        # 0xA0000003 is the reparse tag Windows gives to junctions (stat.IO_REPARSE_TAG_MOUNT_POINT, Windows only)
        return getattr(path.lstat(), "st_reparse_tag", 0) == 0xA0000003
    except OSError:
        return False


# library name -> family; the family decides which libraries count as the same thing (tensorflow and tensorflow-base)
GPU_LIBRARIES = {
    "torch": "torch", "pytorch": "torch",
    "tensorflow": "tensorflow", "tensorflow-base": "tensorflow", "tensorflow-gpu": "tensorflow",
    "jax": "jax", "onnxruntime": "onnxruntime", "onnxruntime-gpu": "onnxruntime", "cupy": "cupy",
}
GPU_NAMED = {"tensorflow-gpu", "onnxruntime-gpu"}  # the name alone says GPU
CUDA_COMPANIONS = {"cudatoolkit", "cudnn", "libcudnn", "libcublas", "nccl"}  # conda names; the rest start with the prefixes below
CUDA_COMPANION_PREFIXES = ("nvidia-", "cuda-")  # pip: nvidia-cudnn-cu12; pip and conda: cuda-version
BUILD_FILE_FAMILIES = {"torch", "tensorflow"}  # the libraries that write their build into a file
COMPANION_FAMILIES = {"torch", "tensorflow"}  # they load the CUDA packages directly; onnxruntime and jax need their own GPU package

GENERIC_NAMES = {".venv", "venv", "env", ".env"}



def subfolders(directory: Path) -> None:
    subfolders = [p for p in directory.iterdir() if p.is_dir()]

    for s in subfolders:
        print(s.name)


if __name__ == "__main__":
    subfolders(home_dir)