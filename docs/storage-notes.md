# Storage: problems and things to build

Notes on the first version of saving the environments that a scan finds (`src/models.py`, `src/store.py`, `src/middleware.py`). It works: after a scan, `env.json` holds every environment as a name, a path and a Python version. This is the list of what could go wrong and what is still missing.

## What is there today

- `models.py` has the `EnvInfo` dataclass (name, path, Python version).
- `middleware.py` turns the list of found paths into `EnvInfo` objects and picks a name for each one. A folder called `.venv` gets its parent's name in front (`BasketIQ/.venv`), and if two names still collide, one more parent level is added.
- `store.py` writes the list to `env.json` and reads it back.
- `cli.py` saves after every scan.

## Problems to fix

### 1. A scan overwrites the whole file

Running `scan ~/Projects/something` replaces the store with only what was found in that folder, and every other environment disappears from it.

I need a rule. My current idea: a scan of the whole home folder replaces the store, and a scan of a smaller folder only updates the entries under that folder. That rule also covers the planned "remove environments that no longer exist" feature, because a full scan can tell that an old entry is gone.

### 2. The write is not crash-safe

`open(path, "w")` empties the file before anything is written. If the process dies halfway, I'm left with an empty or half-written `env.json`. That is the same kind of failure that damaged my git objects.

The usual fix is to write to a temporary file in the same folder and then rename it over the real one with `os.replace`. The rename is atomic, so the file is either the old version or the new one.

### 3. `python_version` is `0.0`

The field is typed as a string but holds a float, and the number means nothing. Until the version is really read, it should be `None` (or `"unknown"`), so the file doesn't pretend to know something it doesn't.

### 4. The file location depends on where I run the command

The default path is `"env.json"`, relative to the current folder. Running from another folder creates a second store.

It needs one fixed place per user: `~/.local/share/envmap/` on Linux and `%APPDATA%` on Windows. `platformdirs` does this, but the README promises no dependencies, so I'd have to do it by hand or drop the promise. The path belongs in `config.py`.

### 5. `env.json` should not be committed

It contains paths from my own machine. Either add it to `.gitignore` or, better, move it out of the repository with item 4.

### 6. Reading the file is fragile

- A corrupted file crashes `load_envs` with a `JSONDecodeError`.
- `EnvInfo(**data)` fails as soon as a field is added, removed or renamed, because older files no longer match.

The file needs a version number at the top (`{"version": 1, "envs": [...]}`), and loading should deal with a broken or unknown file on purpose: report it, and let a rescan rebuild it.

## Things to add

- **Environment type.** The scanner knows whether a folder is a venv or a conda environment when it finds one, but `discover` now only yields a boolean. It should yield the type, and the type should be saved.
- **Scan date.** A `scanned_at` value for the file, and probably one per environment, for the "last used" column later.
- **A message after saving.** Something like "Saved 15 environments to <path>", so the command doesn't end silently.
- **The real Python version**, read from `pyvenv.cfg` or `conda-meta` without running anything.

## Design questions I haven't answered

- **Is the name an identifier?** The planned `envmap show <env>` needs a unique name. The current naming scheme can still produce collisions, and `p.parent.parent` fails for paths close to the root. I'm leaning towards the path being the real key, with the name only used for display and as a convenient way to type it.
- **What should `middleware.py` be called?** Middleware sits between a request and a handler, and this file does neither. It builds objects and picks names, so `naming.py`, or a function inside `models.py`, would be more honest.
- **What should be ignored?** `env.json` currently has entries from `envmap_backup/` and `sample_tree/`. Is the skip list the right place to handle that, or should the scan take an exclude option?

## Small cleanups

- `models.py` imports `asdict` without using it.
- `config.py` still imports `pydantic` without using it.
- `store.py` mixes `"utf_8"` and `"utf-8"`. Both work, but pick one.

## Suggested order

1. Items 2 and 3. They're small and stop the file from lying or breaking.
2. Item 1, the merge rule, because the stale-environment and change-detection features depend on it.
3. Items 4 and 5, the fixed location and `.gitignore`.
4. The version number in the file (item 6), before the format changes again.
5. The environment type, then the real Python version.
