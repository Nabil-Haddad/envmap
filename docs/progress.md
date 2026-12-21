# Progress notes

Where envmap stands: a scanner that finds environments, a spinner while it works, a saved scan that is reused, and a command to run it all.

## What works

```bash
python src/cli.py scan                      # scan the home folder, or load the saved scan
python src/cli.py scan ~/Projects           # one folder (uses the saved scan if it covers it)
python src/cli.py scan --refresh            # ignore the saved scan and scan again
python src/cli.py list                      # show the saved environments as a table
```

It prints the path of every Python environment it finds. On my machine it finds all 11 real ones (4 conda, 7 venv) in about 0.2 seconds. That number is a warm run, with the directory entries already cached by Linux. A cold run will be slower, and I haven't timed one yet.

`list` never scans. It reads the saved result and prints a table with the name, Python version and path of each environment, plus the scanned folder and scan time as a caption. With no saved scan it says to run `scan` first.

The first scan saves the result to `env.json` in a fixed per-user folder (`~/.local/share/envmap` on Linux, `%LOCALAPPDATA%\envmap` on Windows). After that, `scan` loads the saved result instead of walking the disk again. The details are in `docs/storage-notes.md`.

## How the scanner works

The code is in `src/discover.py`. It walks the tree with `os.walk` and checks every folder for a marker:

- a `pyvenv.cfg` file means a venv-style environment (venv, virtualenv, uv)
- a `conda-meta/` folder means a conda environment

Nothing gets executed and no package is imported. It only looks at file names, so it's safe to point at any folder.

Two things keep it fast:

- **Skip lists.** `src/config.py` has a set of folder names to ignore anywhere (`.git`, `node_modules`, `.cache`...) and a set of full paths to ignore (Chrome's config folder, the Trash). The walk never enters them, because the list of subfolders is edited in place while walking.
- **No descending into environments.** Once a folder is identified as an environment, the walk stops there. Going through `site-packages` would mean thousands of pointless folders.

`discover()` is a generator. For every folder it visits it yields the path and a flag saying whether it is an environment. It doesn't print or build a list, so whoever calls it decides what to do with each folder. That's what makes the live spinner possible.

## The conda base problem

My first version stopped at every environment, including the conda base (`~/miniconda`). But the base keeps the other conda environments inside its own `envs/` folder, so `ai_app`, `mini-rag` and `tf_gpu` were never found.

My test folder didn't show it, because the fake conda environment in there had nothing inside. I added a fake base with a child environment under `envs/`, watched it fail, then changed the rule: inside a conda environment, the only subfolder the walk may enter is `envs`.

Worth remembering: conda environments are not always in `~/miniconda/envs`. They can be created anywhere with `conda create -p`, or live in `~/.conda/envs` or in another install such as Anaconda or Miniforge. So the scanner looks for the marker and doesn't assume a location.

## How the pieces fit

| File | Job |
|---|---|
| `discover.py` | Walks the tree and yields folders. Doesn't print. |
| `render.py` | The spinner with the live folder count, the results of a scan and the table for `list`. Only file that imports `rich`. |
| `models.py` | `EnvInfo` and `Snapshot` dataclasses, and naming the environments. |
| `store.py` | Saves and loads `env.json`. |
| `inspector.py` | Inspects the saved data in `env.json`. For now it holds `print_env()`, the logic of `list`. Reading the details inside an environment will go here later. |
| `cli.py` | Reads the arguments and runs the `scan` and `list` commands. For `scan` it checks the folder and decides between the saved scan and a new one. `list` is handed to `inspector.py`. |

`argparse` handles the command line, so there's no extra dependency there. The only third-party package is `rich`, for the spinner and the table.

## Mistakes worth writing down

- My first run of the scanner started at `/`, so it walked the whole Windows drive through `/mnt/c` and ran for minutes. It should always start from a folder chosen on purpose.
- Some skip-list entries never matched. Two had a stray space in the quotes, one had a comma inside a string, and some were paths while `os.walk` only gives bare folder names. Paths and names now live in two separate sets.
- I named a file `inspect.py` inside `src/`. A script's own folder goes first on Python's import path, so it hid the standard library's `inspect` and made importing pydantic crash with an unrelated-looking error. It's `inspector.py` now.
- The first version of the saved-scan check compared against `None`, but the loader returned an empty list when the file was missing. So a first run on a fresh machine would never have scanned. Cached results also printed as dictionaries, because the two branches returned different types.
- A git object file was left empty after a crash, which broke the repository history. I recovered it by deleting the empty files and fetching them again from GitHub, after making a backup first.

## Known loose ends

- `config.py` imports `pydantic` without using it.
- `discover.py` imports `home_dir`, `sample_dir` and `sys` without using them, and `models.py` imports `asdict` without using it.
- The scanner doesn't say whether an environment is venv or conda, even though it knows at the moment it detects it.
- The Python version of each environment is saved as `"Unknown"`.
- No handling yet for folders the scanner can't read.
- A scan of the home folder also lists environments inside backup copies of the project and in `sample_tree/`.
- `src/try.py` is a scratch file. It can't be imported (`try` is a keyword), and it's ignored by git.

## Next

1. Return the environment type and read the real Python version, then bump the file's `version`.
2. Time a cold scan and decide whether the skip lists need work.
3. Decide what `--refresh` of a subfolder should do to the saved scan.
