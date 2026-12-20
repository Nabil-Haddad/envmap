import pydantic
from pathlib import Path


root_dir = Path(Path.cwd().anchor)
home_dir = Path.home()
working_dir = Path(__file__).resolve().parent.parent
sample_dir = working_dir / "sample_tree"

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