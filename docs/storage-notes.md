# Storage: what's done, what's open

Notes on saving the environments that a scan finds, and on reusing that saved scan. The code is in `src/models.py`, `src/store.py` and `src/cli.py`.

## How it works now

- `models.py` has the `EnvInfo` dataclass (name, path, Python version), a `Snapshot` dataclass (scanned folder, scan time, environments) and `build_env_list`, which turns found paths into `EnvInfo` objects. A folder called `.venv` gets its parent's name in front (`BasketIQ/.venv`), and if two names still collide, one more parent level is added. This used to live in a separate `middleware.py`.
- `store.py` writes and reads `env.json`. The file is an object, not a bare list:

  ```json
  {
    "version": 1,
    "root": "/home/nhx",
    "scanned_at": "2026-12-21T01:13:27",
    "envs": [ { "name": "...", "path": "...", "python_version": "Unknown" } ]
  }
  ```

  `version` is a format number. It stays `1` however many environments are added or removed, and I only bump it when the layout of the file changes.
- `cli.py` decides between the saved scan and a new one:
  1. Without `--refresh`, it loads the saved scan.
  2. It reuses it only if the folder I asked for is the scanned folder or inside it.
  3. It keeps only the environments inside the requested folder, and hides the ones whose folder no longer exists.
  4. Otherwise it scans, saves the result together with the scanned folder, and prints it.
- A missing, corrupt or old-format `env.json` counts as "no saved scan", so the next scan rebuilds it.

## Done

- **`python_version` is no longer `0.0`.** It holds the text `"Unknown"` until the real version is read.
- **`env.json` is ignored by git.** It's in `.gitignore`.
- **Reading the file is safer.** A broken file or an unknown format no longer crashes. I tested a missing file, a corrupt one and the old list-style one.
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

They're hidden when loading, but they stay in `env.json` until the next scan. The file isn't growing, because a scan replaces it, but it does hold stale entries. I could rewrite the file after filtering, or leave it, since the filter runs on every load.

### 3. The write is not crash-safe

`open(path, "w")` empties the file before anything is written. If the process dies halfway, I'm left with an empty or half-written file. That's the same kind of failure that damaged my git objects. Now that a broken file is treated as "no saved scan" nothing crashes, but I'd lose the scan.

The usual fix is to write to a temporary file in the same folder and rename it over the real one with `os.replace`. The rename is atomic.

### 4. The file location depends on where I run the command

The default path is `"env.json"`, relative to the current folder. Running from another folder creates a second store, and a second saved scan.

It needs one fixed place per user: `~/.local/share/envmap/` on Linux and `%APPDATA%` on Windows. `platformdirs` does this, but I'd rather not add a second dependency, so I'd do it by hand. The path belongs in `config.py`.

### 5. Environment type and real Python version

- The scanner knows whether a folder is a venv or a conda environment when it finds one, but `discover` yields only a boolean. It should yield the type, and the type should be saved.
- The version should be read from `pyvenv.cfg` (venv) or `conda-meta` (conda) without running anything.

## Design questions I haven't answered

- **Is the name an identifier?** The planned `envmap show <env>` needs a unique name. The current naming scheme can still produce collisions, and `p.parent.parent` fails for paths close to the root. I'm leaning towards the path being the real key, with the name only used for display and as a convenient way to type it.
- **What should be ignored?** A scan of the home folder also finds environments in backup copies of the project and in `sample_tree/`. Is the skip list the right place to handle that, or should the scan take an exclude option?
- **Does the saved scan need an age limit?** Right now it's reused forever. Maybe the message is enough, since it already shows the date.

## Small cleanups

- `models.py` imports `asdict` without using it.
- `store.py` mixes `"utf_8"` and `"utf-8"`. Both work, but pick one.
- `config.py` still imports `pydantic` without using it.
- `Snapshot | None` in `store.py` needs Python 3.10, while the README says 3.9+. Either raise the README to 3.10 or use `Optional`.

## Suggested order

1. The atomic write (3), because it's small and protects the scan.
2. The environment type and real version (5), since the file format changes and I'd like to bump `version` once.
3. The fixed location (4).
4. The refresh-on-a-subfolder rule (1), when it starts to matter.
