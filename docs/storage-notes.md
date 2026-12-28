# Storage: what's done, what's open

Notes on saving the environments that a scan finds, and on reusing that saved scan. The code is in `src/models.py`, `src/store.py`, `src/cli.py` and `src/inspector.py` (the `list`, `show`, `find` and `scan --update` commands read the saved file through it).

## How it works now

- `models.py` has the `EnvInfo` dataclass (name, path, Python version, type, packages), a `Snapshot` dataclass (scanned folder, scan time, environments) and `build_env_list`, which turns found paths into `EnvInfo` objects. A folder called `.venv` gets its parent's name in front (`BasketIQ/.venv`), and while two names still collide, the colliding environments get one more parent folder each, until they differ. A name never starts with a slash. This used to live in a separate `middleware.py`.
- `store.py` writes and reads `env.json`, which lives in one fixed folder per user (see below). The file is an object, not a bare list:

  ```json
  {
    "version": 3,
    "root": "/home/nhx",
    "scanned_at": "2026-12-21T01:13:27",
    "envs": [
      {
        "name": "BasketIQ/.venv", "path": "...", "python_version": "3.12.3", "type": "uv",
        "packages": [ { "name": "aiohttp", "version": "3.14.5", "source": "pip" } ]
      }
    ]
  }
  ```

  `version` is a format number. It stays `3` however many environments are added or removed, and I only bump it when the layout of the file changes. It went from 1 to 2 when the `type` field was added and from 2 to 3 when `packages` was, and an older file is ignored, so the next scan rebuilds it. The packages of my 15 environments (1,757 of them) make the file about 200 KB.
- `cli.py` decides between the saved scan and a new one:
  1. Without `--refresh`, it loads the saved scan.
  2. It reuses it only if the folder I asked for is the scanned folder or inside it.
  3. It keeps only the environments inside the requested folder, and hides the ones whose folder no longer exists.
  4. Otherwise it scans, saves the result together with the scanned folder, and prints it.
- `register` changes one entry of the saved scan and keeps `root` and the scan time as they were. It only accepts folders inside `root`, so the rule that `scan --update` rescans `root` stays true.
- A missing, corrupt or old-format `env.json` counts as "no saved scan", so the next scan rebuilds it.

### Where the file lives

`config.py` has `data_dir()`, and `STORE_FILE` is `data_dir() / "env.json"`:

| System | Folder |
|---|---|
| Linux | `$XDG_DATA_HOME/envmap`, or `~/.local/share/envmap` if that variable isn't set |
| Windows | `%LOCALAPPDATA%\envmap` |
| macOS | `~/Library/Application Support/envmap` |

Setting `ENVMAP_HOME` replaces all of this with a folder of my choice, which is also how I test without touching the real file. I used `LOCALAPPDATA` and not `APPDATA` on Windows, because `APPDATA` is the roaming folder and the paths in the file only make sense on one machine. Python inside WSL counts as Linux, so it has its own store, separate from the one Windows-side Python would use. I haven't run the Windows branch on a real Windows machine.

`save_envs` creates the folder if it doesn't exist.

### How the file is written

`save_envs` writes the new content to a temporary file in the same folder, flushes it to disk, and then replaces `env.json` with `os.replace`. The replace is atomic, so `env.json` is always either the old complete file or the new complete one. If the write fails, the temporary file is deleted and `env.json` keeps its old content. If the process is killed outright, a stray `.tmp` file can stay behind.

## Done

- **`python_version` is the real version.** It's read during the scan, and it holds the text `"Unknown"` only when the file can't be read or doesn't say.
- **The reading works without running anything.** `read_venv_version` reads `pyvenv.cfg`: the version is the `version` line (written by `venv`) or the `version_info` line (written by `uv` and `virtualenv`). `read_conda_version` looks in `conda-meta/` for the file named `python-<digit>…json` and reads its `version` field. A pattern that only checks for `python-` isn't enough, because `python-dateutil` and `python-flatbuffers` live in the same folder. A missing, empty or broken file gives `"Unknown"` and never stops the scan.
- **The installed libraries are saved with each environment.** Every package is `{"name", "version", "source"}`, where the source is `conda` or `pip`. `read_venv_packages` and `read_conda_packages` in `discover.py` find them from file names only (the `.dist-info` folders in `site-packages`, and the `conda-meta` files), and `show` displays them. The rules, including how a package with several records is resolved, are in `docs/progress.md` under "How the installed libraries are found". Package names are normalised (lower case, runs of `-`, `_` and `.` become one `-`) for venv-style environments, while conda packages keep the name conda gives them (`_libgcc_mutex`).
- **`env.json` is outside the repository.** It's in a per-user data folder now. The old `.gitignore` entry is only a safety net.
- **The environment type is saved, and it names the tool.** `conda` for a `conda-meta` folder. For a `pyvenv.cfg`, the file shows which tool made it: a `uv = …` line means `uv`, a `virtualenv = …` line means `virtualenv`, and neither means plain `venv`. It travels through the scan into `EnvInfo` and `env.json`, and `list` shows it in a Type column. The layout of the file didn't change, so older saved scans still load, but they show the old label `pip` and `Unknown` until the next `--refresh`.
- **The location no longer depends on the folder I run the command from.**
- **The write is crash-safe.** Temporary file plus atomic replace.
- **Reading the file is safer.** A broken file or an unknown format no longer crashes. I tested a missing file, a corrupt one, bytes that aren't UTF-8, a folder in place of the file and the old list-style one.
- **The saved scan knows what it covered.** A first scan of a subfolder can no longer be reported later as if it were the whole machine.
- **The scan time is saved** (once per file, not per environment).
- **Deleted environments are hidden** when loading from the saved scan.
- **There's a way to rescan:** `--refresh`.
- **The command says where its output comes from**, and tells me how to refresh.

## Still open

### 1. `--refresh` on a subfolder replaces the whole saved scan

If the home folder was scanned and I run `scan ~/Projects --refresh`, the file then covers only `~/Projects`. A later `scan` of the home folder has to scan again.

The alternative is to update only the entries under that subfolder and keep the rest. That's more work, and it needs a rule for what the file's `root` means after a merge. I'll decide when this starts to annoy me.

### 2. Deleted environments stay in the file

`scan` hides them when it loads the saved scan, but `list` shows the file as it is, so a deleted environment still appears in the table. They stay in `env.json` until the next scan, or until I accept a `scan --update`, which reports them as deleted and writes the new list without them. The file isn't growing, because a scan replaces it, but it does hold stale entries. I could rewrite the file after filtering, or leave it, since the filter runs on every load.

### 3. Limits of the type and version detection

- `virtualenv` detection follows how that tool documents its file. None of my environments was made by it, so I only tested it with a made-up file. Its `version_info` line says `3.11.4.final.0`, and only the release numbers (`3.11.4`) are kept.
- Poetry and pipenv create their environments with `virtualenv`, so they show up as `virtualenv`. Only the folder (for example `~/.cache/pypoetry/virtualenvs`) could tell them apart.
- A conda environment with no Python package shows `Unknown`.

### 4. Limits of the package list

- Old-style `.egg-info` records are not read. A few conda packages still use them, but conda's own record covers those.
- A package installed by conda under a different name from its Python name appears twice: `pyqt` from conda's record and `pyqt5` from the `.dist-info` (both with the source `conda`). `conda list` hides the second one.
- A venv made by `uv` shows its packages with the source `pip`, because telling them apart would mean reading the `INSTALLER` file of every package.
- The saved list is as old as the last scan. Installing or removing a package changes nothing in `env.json` until the next `scan --refresh`, or until I accept a `scan --update`, which shows exactly what differs first. An update rescans the folder of the saved scan, so it keeps `root` as it was and never narrows it the way `--refresh` on a subfolder does.

## Design questions I haven't answered

- **Should the field be called `type`?** It shadows Python's built-in `type` inside the class. `env_type` avoids the confusion, at the cost of another format change.
- **Is the name an identifier?** `envmap show <env>` needs a unique name. Names are unique inside one scan now, because colliding ones grow by a parent folder until they differ. But a name can change when another environment with the same tail is added, so it isn't stable. I'm leaning towards the path being the real key, with the name only used for display and as a convenient way to type it.
- **What should be ignored?** A scan also finds environments in backup copies of a project, which are real folders with real markers. The skip list is for folders that never hold environments, so it is the wrong place for them. An exclude option on `scan`, chosen by the user, fits better.
- **Does the saved scan need an age limit?** Right now it's reused forever. Maybe the message is enough, since it already shows the date.

## Small cleanups

- `store.py` mixes `"utf_8"` and `"utf-8"`. Both work, but pick one.
- Type hints like `Snapshot | None` need Python 3.10, so the README says 3.10+. Using `Optional` would bring 3.9 back if I ever want it.

## Suggested order

1. The refresh-on-a-subfolder rule (1), when it starts to matter.
2. Cleaning stale entries out of the file (2), if I decide it's worth it.
