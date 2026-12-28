# Progress notes

Where envmap stands: the first version (0.1.0). It finds environments, remembers what is installed in them, and answers questions from the saved scan. The user guide is in `docs/user-guide.md`.

## What works

Install it from PyPI with `python -m pip install envmap` (or `pipx install envmap`), or from a clone with `python -m pip install .` (`-e ".[test]"` to work on it). That gives the `envmap` command, and `python -m envmap` does the same.

```bash
envmap scan                      # scan the home folder, or load the saved scan
envmap scan ~/Projects           # one folder (uses the saved scan if it covers it)
envmap scan --refresh            # ignore the saved scan and scan again
envmap scan --update             # rescan, show what changed, and ask before saving
envmap register ~/Projects/api/.venv   # add or refresh one environment without scanning
envmap list                      # show the saved environments as a table
envmap show ragas                # one environment with every library installed in it
envmap find torch        # which environments contain torch, and which version
envmap find torch==2.6   # only torch at version 2.6.x
envmap find numpy==1.26 pandas   # environments that contain both
envmap gpu               # the libraries built for the GPU, from the saved scan
cd "$(envmap path ragas)"   # path prints only the folder, so the shell can cd into it
```

It prints the path of every Python environment it finds. On my machine it finds all 11 real ones (4 conda, 7 venv) in about 0.2 seconds. That number is a warm run, with the directory entries already cached by Linux. A cold run will be slower, and I haven't timed one yet.

`scan --update` is how I find out what changed since the last scan without losing the saved one. `update_scan()` in `cli.py` loads the saved scan and rescans its folder, `snapshot.root`, and not a path from the command line. If it scanned a smaller folder, every environment outside it would look deleted. `diff_scans()` in `inspector.py` then compares the two lists and returns what differs: new environments, deleted ones, and for the others the packages added, removed or moved to another version, plus a changed Python version or type. `render.py` prints the result (green for additions, red for removals, yellow for changes). `main()` asks `Save these changes? [y/N]`. Only `y` or `yes` writes the new scan to `env.json`, and anything else leaves the file untouched. If nothing changed it says so and doesn't ask, and without a terminal (a pipe or a script) it never saves. Accepting also removes the deleted environments from the file.

The comparison uses dictionaries and not lists. Environments are keyed by path, because names can collide, and the packages of each environment by name. Finding what is missing on one side is then key arithmetic (`old.keys() - new.keys()`) and each lookup costs the same however many entries there are. Searching a list for every item would grow with the product of environments and packages.

One thing it showed me: my first saved file was older than the rule for packages with two records, so the update listed `pdfminer-six 0.0.0` as removed and `pdfminer.six 20251230` as added. That isn't a bug in the comparison. The old file had the wrong record, and accepting the update fixed it.

`register <path>` puts one environment into the saved scan without walking the disk. `register_env()` in `cli.py` checks the path, looks at the folder with `inspect_folder()` and rebuilds the list: if the path is already saved its entry is replaced, otherwise the environment is added, and the names are rebuilt for the whole list so a collision still gets resolved. It doesn't ask for confirmation, since I typed the path on purpose. It refuses a folder that doesn't exist, one that is not an environment (no `pyvenv.cfg` and no `conda-meta`), and one outside the scanned folder, and each refusal exits with status 1. That last rule is a shortcut. The saved file has one `root`, and `scan --update` only rescans it, so an environment outside it would be reported as deleted the next time. Allowing it would need the file to remember the registered paths separately, which I'm leaving for later. The scan time in the file stays the one of the real scan, because registering isn't a scan.

`path <name>` prints the folder of one environment, found the same way as for `show`, and nothing else. It is meant for the shell: `cd "$(envmap path ragas)"`. A few details come from that. It uses a plain `print`, because `rich` would wrap a long path at the width of the terminal and insert a line break in it. Every message (unknown name, ambiguous name, no saved scan) goes to stderr through `err_console` in `render.py`, because `$(...)` captures stdout and the `cd` would otherwise receive the error text. And on failure it exits with status 1, so `cd "$(...)"` and `&&` chains stop. `find_env()` writes its messages to stderr too, which `show` shares. A program can't change the directory of the shell that started it, so the `cd` has to stay in the shell. A deleted environment is still printed until the next update removes it.

`list` never scans. It reads the saved result and prints a table with the name, type (`venv`, `uv`, `virtualenv` or `conda`), Python version, number of packages and path of each environment, plus the scanned folder and scan time as a caption. With no saved scan it says to run `scan` first on stderr and exits with status 1, and so does `scan --update`.

`show <name>` also never scans. It takes the name that `list` shows (case doesn't matter) or the full path, and prints a panel with the type, Python version, path and package count, followed by a table of every library with its version and whether conda or pip installed it. If the name is unknown it suggests similar ones, and if two environments share a name it asks for the path. Those messages go to stderr and the exit status is 1, like `path`.

`find` searches every saved environment and never scans either. Each argument is a library name, optionally with a version (`torch`, `numpy==1.26`). A name matches when it is contained in the package name, ignoring case and the difference between `-`, `_` and `.`, so `torch` also finds `torchvision`. A version matches by whole parts: it has to equal the text or start with it followed by `.`, `+` or `-`, so `2.6` finds `2.6.0+cu124` but not `2.60.1`, and `2` finds every `2.x`. The name and the version are tested on the same package. Only `LIBRARY` and `LIBRARY==VERSION` are accepted. Anything with another operator (`numpy>=1.26`, `numpy<2`) or without a name (`==1.26`) is refused with a message and exit status 1, because the first would otherwise be read as a library with a strange name and give an empty result that looks like an answer. With several arguments an environment must contain all of them, and the result is one table with a row per matching package, grouped by environment, ending with a line like "6 of 14 environments contain torch".

`gpu` lists the libraries that were installed with GPU support, and never scans unless there is nothing saved. `gpu_search()` in `cli.py` loads the saved scan. If there is none it asks `Scan <home folder> now? [y/N]`: a no, or no terminal, prints "Nothing was scanned" to stderr and exits with status 1, and a yes scans, saves and carries on. The question is the same one `scan --update` asks, so both use one `confirm()` helper. It trusts the saved scan even if it is old, so the table's caption says when the scan was made and suggests `scan --update`.

`find_gpu_envs()` in `inspector.py` decides per environment, from the saved package names and versions only, and stops at the first evidence that works:

1. A `+cpu` version suffix means no GPU, whatever else is installed. `+cu124` means CUDA 12.4 and `+rocm` means AMD.
2. A name that says GPU (`tensorflow-gpu`, `onnxruntime-gpu`, `cupy-cuda12x`) or a `jax-cuda12-plugin` next to jax.
3. CUDA companion packages: anything starting with `nvidia-` or `cuda-`, and the conda names `cudnn`, `libcudnn`, `libcublas`, `nccl` and `cudatoolkit`. The CUDA version comes from conda's `cuda-version` if it is there, otherwise from the `-cu12` or `-cu13` ending of the names.
4. Only if none of that decides, and only for torch and tensorflow, `read_cuda_build()` in `discover.py` opens one small file of the library (`torch/version.py`, or `tensorflow/python/platform/build_info.py`) and reads how it was built. It never walks a folder.

I started from the suffix, because the saved versions already have it, and then looked at my real data. Only 2 of the 6 environments with torch have a suffix, and one of those is `+cpu`. The other four have `torch 2.13.0` with nothing after it, because the `.dist-info` folder doesn't keep the local part. Their `torch/version.py` says `2.13.0+cu130`, and what the saved scan has instead are the `nvidia-*` packages next to torch. That is why the companions come second and the build file last. The first version also listed `onnxruntime` in four environments, only because torch's CUDA packages were installed beside it, so companions now count for torch and tensorflow only. The name lists are in `config.py`.

This says a library was built for the GPU. It doesn't say my machine has a GPU or that the driver is new enough. Each library family is listed once (`tensorflow` and `tensorflow-base` are one row), and the build file is read at most once per family.

The first scan saves the result to `env.json` in a fixed per-user folder (`~/.local/share/envmap` on Linux, `%LOCALAPPDATA%\envmap` on Windows). After that, `scan` loads the saved result instead of walking the disk again. The details are in `docs/storage-notes.md`.

## How the scanner works

The code is in `src/discover.py`. It walks the tree with `os.walk` and checks every folder for a marker. The check itself is a separate function, `inspect_folder()`, so `register` can use it on one folder without a walk:

- a `pyvenv.cfg` file means a venv-style environment (venv, virtualenv, uv)
- a `conda-meta/` folder means a conda environment

Nothing gets executed and no package is imported. It only looks at file names, so it's safe to point at any folder.

Two things keep it fast:

- **Skip lists.** `src/config.py` has a set of folder names to ignore anywhere (`.git`, `node_modules`, `.cache`...) and a set of full paths to ignore (Chrome's config folder, the Trash). The walk never enters them, because the list of subfolders is edited in place while walking.
- **No descending into environments.** Once a folder is identified as an environment, the walk stops there. Going through `site-packages` would mean thousands of pointless folders.

`discover()` is a generator. For every folder it visits it yields the path and a flag saying whether it is an environment. It doesn't print or build a list, so whoever calls it decides what to do with each folder. That's what makes the live spinner possible.

It also yields the type and the Python version of each environment, read from the environment's own files without running anything. For a venv-style environment, `pyvenv.cfg` has the version (`version` or `version_info`), and it also shows which tool made it: a `uv =` line means uv, a `virtualenv =` line means virtualenv, and neither means plain venv. For a conda environment, the version is in the `python-<version>…json` file inside `conda-meta/`. If a file is missing or broken, the version is `Unknown` and the scan carries on.

## How the installed libraries are found

Two functions in `discover.py`, one per kind of environment, each taking the environment's path and returning a list of `{"name", "version", "source"}` dictionaries. `discover()` calls the right one right after it reads the type and version. They only list folders and read file names, so a scan of the whole home folder still takes about 0.2 seconds.

**venv-style environments** (`read_venv_packages`):

1. Find `site-packages` (`Lib\site-packages` on Windows, `lib/python3.x/site-packages` elsewhere) and keep only the entries ending in `.dist-info`. That drops `numpy/`, `numpy.libs/`, `__pycache__/` and the `.pth` files.
2. Remove the ending and split on the last `-`: `scikit_learn-1.3.0` gives `scikit_learn` and `1.3.0`. A local version such as `2.6.0+cu124` is kept whole, which also shows whether a torch build is for the GPU.
3. Normalise the name: lower case, and every run of `-`, `_` and `.` becomes one `-`.
4. Read the `INSTALLER` file of each `.dist-info` for the source label: `uv` for a package installed by `uv`, and `pip` for anything else.
5. Add the old-style `.egg-info` records (`munkres-1.1.4-py3.9.egg-info`) for names that have no `.dist-info`. They come from `setup.py` installs. `.egg-info` is the weakest evidence, so it never replaces a `.dist-info`.

**conda environments** (`read_conda_packages`):

1. Take the `.json` files from `conda-meta/`. `history` has no `.json` ending, so it's ignored.
2. Remove the ending and split from the right twice: `python-dateutil-2.9.0.post0-pyhe01879c_2` gives name, version and build. A single split from the left would cut `python-dateutil` in two.
3. Add the `.dist-info` folders from `site-packages`, so packages installed with pip or `uv` show up too.
4. Add the `.egg-info` records whose name neither conda nor a `.dist-info` knows. Conda packages that ship an `.egg-info` (`munkres`, `PyQt5_sip`) are already covered by conda's own record, which stands.

**What I had to add to those steps.** Mixing pip and conda leaves stale records behind. `ai_app` has 14 packages with two `.dist-info` folders, and I first resolved them by taking the highest version. I checked that against what Python really imports, and it was wrong: `pillow`, `protobuf` and `wrapt` in `tf_gpu` all have a stale pip copy with a *higher* version than the one in use. What works on every case I tested:

- Each `.dist-info` has a small `INSTALLER` file that says who installed it: conda, pip or uv. If conda knows the package and conda's own `.dist-info` (installer `conda`) is still on disk, conda's record stands, even when the version in that `.dist-info` differs. `pdfminer.six` is the example: its `.dist-info` says `0.0.0`, while conda's record has the real `20251230`. Older environments may have no `INSTALLER` file, so a complete `.dist-info` (one with a `METADATA` file) of conda's version counts as well.
- If conda's own `.dist-info` is gone or incomplete, pip replaced the package. When pip upgrades a conda package it removes conda's copy first. `tensorflow` in `ai_app` is the example: pip upgraded it to 2.20.0 and left a half-deleted 2.19.1 behind with no `INSTALLER`. The highest version wins.
- If conda doesn't know the package at all, the highest version wins too.
- The `INSTALLER` file of the winning `.dist-info` also gives the source label (`conda`, `uv` or `pip`). Without it, `PyQt5` and `blis` would show as pip, because conda installed them under a different name from its own package.

**How I checked it.** The `uv` environments show `uv` for every package, and the `pip` one shows `pip` for all 91. The `virtualenv` detection was run against an environment created by the real `virtualenv` 21.19.0, and its `pyvenv.cfg` is one of the test fixtures. Both venvs I tried match `pip list` exactly (91 of 91 and 122 of 122), and the conda environment `mini-rag` matches `conda list` (184 of 184). In `ai_app` and `tf_gpu` the two disagree with me on 14 versions (13 and 1), so I compared both with the versions Python imports. `conda list` is the one that prefers the stale pip leftovers, and my result agrees with the running code in every case I could test but `tqdm`, where conda-meta and the `.dist-info` say 4.68.2 and the code reports 4.67.3. I can't explain that one.

## The conda base problem

My first version stopped at every environment, including the conda base (`~/miniconda`). But the base keeps the other conda environments inside its own `envs/` folder, so `ai_app`, `mini-rag` and `tf_gpu` were never found.

My test folder didn't show it, because the fake conda environment in there had nothing inside. I added a fake base with a child environment under `envs/`, watched it fail, then changed the rule: inside a conda environment, the only subfolder the walk may enter is `envs`.

Worth remembering: conda environments are not always in `~/miniconda/envs`. They can be created anywhere with `conda create -p`, or live in `~/.conda/envs` or in another install such as Anaconda or Miniforge. So the scanner looks for the marker and doesn't assume a location.

## Windows

I develop on Linux (WSL), so the Windows side is written but has never run on a real Windows machine. What I changed so far, after going through the scanner looking for things that only work on Linux:

- **Skip lists.** They only knew Linux folders. Windows now has `$Recycle.Bin`, `System Volume Information`, the `C:\Windows` folder (read from the `SystemRoot` variable) and the big cache folders under `AppData` (`Local\Microsoft`, `Local\Temp`, `Local\Packages`, `Local\Google`, `Local\npm-cache`, `Roaming\Microsoft`, `Roaming\npm`).
- **`AppData` is not skipped as a whole.** Poetry keeps its environments in `AppData\Local\pypoetry`. `C:\ProgramData` is also scanned, because an all-users conda install goes there.
- **Case.** Windows folder names don't care about case, so on Windows the names are compared in lower case (`Node_Modules` is skipped too). On Linux they are compared exactly.
- **Junctions.** A junction is a folder link that `os.walk` doesn't recognise as a link, so following one can loop. The scanner detects them by their reparse tag (`0xA0000003`) and doesn't enter them. This is only checked on Windows, so Linux makes no extra system calls.

The tests were simulated: I faked the platform value and the file information to check the case comparison and the junction detection, and I checked that a normal scan on Linux gives the same result as before (5,138 folders and 15 environments in my home folder).

Still true on Windows: the old `cmd.exe` console may draw the spinner and the table badly (Windows Terminal is fine), and a OneDrive folder is a different kind of link, so it is still scanned.

## How the pieces fit

The code is the package `envmap` in `src/envmap/`, and `pyproject.toml` describes it for setuptools: the `rich` dependency, Python 3.10 or newer, the `envmap` command (`envmap.cli:main`) and the pytest settings. The modules import each other with relative imports, so they only work as a package, and `python src/envmap/cli.py` doesn't run any more.

| File | Job |
|---|---|
| `discover.py` | Walks the tree and yields each folder with its type, Python version and installed packages. `inspect_folder()` is the check for one folder, also used by `register`, and `read_cuda_build()` reads how torch or tensorflow was built. Doesn't print. |
| `render.py` | The spinner with the live folder count, the results of a scan, the changes of `scan --update`, the table for `list`, the matches of `find`, the table of `gpu`, the error output on stderr and the panel and package table for `show`. Only file that imports `rich`. |
| `models.py` | `EnvInfo` (with its packages), `Snapshot`, `EnvChange`, `ScanChanges` and `GpuFinding` dataclasses, and naming the environments. |
| `store.py` | Saves and loads `env.json`. A file that can't be read, decoded or understood counts as no saved scan. |
| `inspector.py` | Inspects the saved data in `env.json`: `print_env()` is the logic of `list`, and `show_env()` prints one environment found by name or path, `path_env()` prints its folder, and `find_packages()` searches all of them for libraries and versions, and `diff_scans()` compares a saved scan with a new one, and `find_gpu_envs()` finds the libraries built for the GPU. |
| `cli.py` | Reads the arguments and runs the `scan`, `register`, `list`, `show`, `find`, `path` and `gpu` commands. For `scan` it checks the folder and decides between the saved scan and a new one, `scan --update` runs `update_scan()` and asks before saving, and `register` runs `register_env()`, and `gpu` runs `gpu_search()`. `list`, `show`, `find` and `path` are handed to `inspector.py`. |

`argparse` handles the command line, so there's no extra dependency there. The only third-party package is `rich`, for the spinner and the table.

## Mistakes worth writing down

- My first run of the scanner started at `/`, so it walked the whole Windows drive through `/mnt/c` and ran for minutes. It should always start from a folder chosen on purpose.
- Some skip-list entries never matched. Two had a stray space in the quotes, one had a comma inside a string, and some were paths while `os.walk` only gives bare folder names. Paths and names now live in two separate sets.
- I named a file `inspect.py` inside `src/`. A script's own folder goes first on Python's import path, so it hid the standard library's `inspect` and made importing pydantic crash with an unrelated-looking error. It's `inspector.py` now.
- My first rule for packages with two records was "the highest version wins". It looked right and matched most of the data, so I almost kept it. Checking against what Python really imports showed it was wrong for three packages. I should check a rule like that against the running code first and not against the files.
- The first version of the saved-scan check compared against `None`, but the loader returned an empty list when the file was missing. So a first run on a fresh machine would never have scanned. Cached results also printed as dictionaries, because the two branches returned different types.
- A git object file was left empty after a crash, which broke the repository history. I recovered it by deleting the empty files and fetching them again from GitHub, after making a backup first.

## Known limits

- **Poetry and pipenv** environments are labelled `virtualenv`, the tool they build on.
- **Conda system libraries** (`libgcc`, `zlib`...) are listed with the other packages, so `show` is long for a conda environment. A filter by source is the planned fix.
- **`gpu` reports builds, not hardware.** It reads package names and versions and, for torch and tensorflow only, one build file. jax, onnxruntime and cupy are classified from names alone, and a build with no suffix, no companion packages and no readable build file isn't listed.
- **`find`** matches part of a name, and a version or its start. Ranges (`numpy>=1.26`) are refused, and several libraries always mean "all of them".
- **`scan --update`** doesn't report a package that moved from one source to another at the same version, and **`path`** doesn't warn when the folder of an environment is gone.
- **Unreadable folders** are skipped without a message.
- **Backups and fixtures.** A scan lists every environment it finds, including those in backup copies of a project and in the `sample_tree/` test fixtures, which are bare markers with no packages and an unknown Python version. Package count can't separate them from real ones, since a new `uv` environment has none either. An `--exclude` option for `scan` is the planned fix.

## Tests

`test/` has about 400 tests, run with `python -m pytest`. `conftest.py` points `ENVMAP_HOME` to a throwaway folder before anything is imported, and `factories.py` builds fake venvs, conda environments and saved records. Most of them call the functions directly. `test_cli.py` runs the real commands as subprocesses, and answers the question of `scan --update` (and of `gpu`, in `test_gpu.py`) through a pseudo-terminal, because the code refuses to save without one. I wrote them to be strict and let them fail first, and they found these, now fixed:

- `env.json` with bytes that aren't UTF-8, or a folder in its place, crashed `load_envs` instead of counting as "no saved scan".
- A conda `python-*.json` that held a JSON list crashed `read_conda_version`, and one broken record could hide a good one.
- `version_key` put `2.0.0rc1` above `2.0.0`, so a stale pre-release could win the duplicate-record rule. It now ranks pre-releases below the release and ignores the `+cu124` label.
- Two environments could still get the same name (`/x/a/proj/api/.venv` and `/x/b/proj/api/.venv`), and `/.venv` got the name `/.venv`. Names now grow by one parent folder at a time, only for the ones that still collide.
- `scan` of a missing folder or of a file exited with 0, and `show` and `register` did the same when they refused.
- The virtualenv version came out as `3.11.4.final.0`, and one package was counted as "1 packages".

## Next

1. Scan a real Windows machine and check for slowness in `AppData`. The tests already run on Windows in continuous integration, and they found a real crash there (`confirm()` on the NUL device), but the scan itself has only been simulated.
2. Time a cold scan and decide whether the skip lists need work.
3. Decide what `--refresh` of a subfolder should do to the saved scan.
4. Check the saved GPU result against the driver: `nvidia-smi` could say which of the listed environments my machine can really run. It is a system command and not an inspection of an environment, so it is kept out of `gpu` for now.
5. Add `scan --exclude` for backups and fixtures.
6. Publish to PyPI. The name `envmap` was free when I checked, and a release can use trusted publishing, so no token is stored.
