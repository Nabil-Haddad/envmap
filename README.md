<h1 align="center">envmap</h1>

<p align="center">
  <b>Find every Python environment on your machine, see what's inside.</b>
</p>

<p align="center">
  <img alt="Status: in development" src="https://img.shields.io/badge/status-in%20development-orange">
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-blue?logo=python&logoColor=white">
  <img alt="Platform: Linux | Windows" src="https://img.shields.io/badge/platform-linux%20%7C%20windows-lightgrey">
  <img alt="Dependencies: rich" src="https://img.shields.io/badge/dependencies-rich-blue">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
</p>

> **Work in progress.** envmap is in early development. The design is settled and the code is being written. Scanning, updating, registering, listing, showing, searching and printing paths work (see [Try it](#try-it)), and everything else below is still planned. Commands, names and behaviour will change. I'm building it in the open, so feel free to watch the repo.

---

## Why I'm building this

I work with a lot of private Python environments, and I keep running into the same two problems:

1. **I forget what I have.** When I want to write a quick script, I can't remember the names of my environments or what each one contains, so I end up creating yet another one.
2. **I forget which one fits my GPU.** When I'm working with machine-learning libraries, I lose track of which environment has the library version that my GPU actually supports.

envmap is my attempt to fix both with a small command-line tool: scan the machine once, remember the results, and answer "which env should I use for this?" in one command.

## What it will do

| Goal | Status |
|---|---|
| Scan the machine (in a realistic amount of time) and find every private environment | First version working |
| Record the libraries, tools and versions installed in each one | First version working (name, version and whether conda or pip installed it) |
| Store everything locally, so slow scans are never repeated | First version working (saved to `env.json` and reused) |
| Register a new environment quickly from the command line | First version working (`register <path>`, inside the scanned folder only) |
| Detect changes made to an environment, so I can accept (or reject) them | First version working (`scan --update` shows what changed and asks before saving) |
| Notice when an environment no longer exists and remove it from the store | First version working (`scan --update` reports it and drops it once accepted) |
| List all environments with their details and contents | First version working (name, type, Python version, path and package count; `show` lists the packages) |
| Search by library, by version, or by several at once | First version working (`find torch`, `find numpy==1.26 pandas`; ranges such as `numpy>=1.26` are refused with a message) |
| Print the path of an environment's folder | First version working (`path <name>`) |
| GPU-aware search: which envs hold GPU-capable builds of TensorFlow, PyTorch, JAX... | Planned |
| Work properly on both **Linux** and **Windows** | In progress (Windows handling is written but not yet run on a real Windows machine) |

## Try it

Scanning, updating, registering, listing, showing, finding and printing paths are the only parts that work for now. Install the one dependency, then run it from the project folder:

```bash
python -m pip install rich
python src/cli.py scan              # scan your home folder
python src/cli.py scan ~/Projects   # scan one folder
python src/cli.py scan --refresh    # ignore the saved scan and scan again
python src/cli.py scan --update     # rescan, show what changed since the saved scan, and ask before saving
python src/cli.py register ~/Projects/api/.venv   # add or refresh one environment without scanning
python src/cli.py list              # show the saved environments as a table
python src/cli.py show ragas        # one environment with every library installed in it
python src/cli.py find torch        # which environments contain torch, and which version
python src/cli.py find torch==2.6   # only torch at version 2.6.x
python src/cli.py find numpy==1.26 pandas   # environments that contain both
cd "$(python src/cli.py path ragas)"   # path prints only the folder, so the shell can cd into it
```

It prints the path of each environment it finds and saves the list to `env.json` in a per-user data folder (`~/.local/share/envmap` on Linux, `%LOCALAPPDATA%\envmap` on Windows). The next `scan` of the same folder (or a folder inside it) loads that saved list instead of walking the disk again; `--refresh` forces a new scan. `scan --update` rescans the folder of the saved scan (whatever path you give is ignored) and compares the result with `env.json`: environments that are new or gone, and in the others the packages added, removed or at a different version, or a different Python version. It prints the differences and asks `Save these changes? [y/N]`; only a yes saves, and with no changes it doesn't ask. `register <path>` adds one environment to the saved scan without scanning anything, or replaces its entry if it is already there (so it also refreshes one environment after you install something). The folder has to be inside the scanned folder and has to be an environment; it doesn't ask before saving. `path <name>` prints the folder of one environment and nothing else, so `cd "$(python src/cli.py path ragas)"` works (a program can't change the directory of your shell, so the `cd` stays yours). If the name is unknown or ambiguous, or there is no saved scan, the message goes to stderr and the exit status is 1, so the `cd` doesn't run. `list` never scans: it prints a table of what the last scan saved (name, type, Python version, number of packages and path; the type is `venv`, `uv`, `virtualenv` or `conda`, and the version is read from the environment's own files). `show` prints one environment (by the name `list` shows, or its path) with a table of its libraries, their versions and whether conda or pip installed each one. `find` searches all the saved environments for libraries, optionally at a version: `find torch` shows every environment that has torch and the version it has, and `find numpy==1.26 pandas` only the ones that have both. A name matches part of a package name (case and `-`/`_` differences don't matter), and a version matches by whole parts (`2.6` finds `2.6.0+cu124` but not `2.60.1`). Anything else after the name, such as `numpy>=1.26`, is refused with a message, so a range never looks like an empty result. A command that can't do its job (an unknown or ambiguous name, no saved scan, a refused `register`, a folder to scan that doesn't exist or isn't a folder, an unsupported `find` argument) prints the reason and exits with status 1, so it works in scripts and `&&` chains. A `find` with no match isn't an error and exits with 0. On my machine a scan of the home folder finds 11 environments in about 0.2 seconds once the filesystem is cached.

## Tests

The tests use `pytest` and live in `test/`. They build fake environments in temporary folders and use a throwaway data folder, so they never touch the real `env.json`.

```bash
python -m pip install pytest rich
python -m pytest test
```

## Planned usage

This is the interface I'm aiming for. It is a sketch, not a promise, and the final commands may differ.

```bash
envmap scan                    # find all environments and cache the results
envmap list                    # table: name, Python version, project, last used...
envmap show <env>              # full details and installed packages
envmap find torch              # which envs contain torch (and which version)?
envmap find numpy==1.26 pandas # search by several libraries / versions at once
envmap gpu                     # which envs were built for GPU use?
envmap path <env>              # print the environment's folder
```

`show`, `find` and `path` already work. Ranges such as `numpy>=1.26` are not there yet, and `gpu` doesn't exist.

## How it works (design notes)

- **Detection without running code.** Environments are recognised by their signature files: `pyvenv.cfg` for venv-style envs (venv, virtualenv, uv, Poetry...) and a `conda-meta/` folder for conda envs. The same files give the Python version and, for venv-style envs, the tool that created them (venv, uv or virtualenv).
- **Fast scanning.** The scanner prunes aggressively: it never descends into a found environment (except for the `envs/` folder of a conda install, which holds more environments), and skips system and cache folders, including the Windows ones (the recycle bin, `C:\Windows` and the big caches under `AppData`). It doesn't enter Windows junctions, which can loop, and it compares folder names without regard to case on Windows.
- **Packages are read from metadata, not from `pip`.** For a venv-style env, the installed libraries come from the names of the `*.dist-info` folders in `site-packages`. For a conda env, they come from the names of the `conda-meta/*.json` files, plus the `.dist-info` folders of anything installed with pip. Only file names are read, so inspecting an env never executes anything inside it. If a package has several records (an interrupted upgrade leaves old ones), conda's own record wins while conda's `.dist-info` is still on disk, and otherwise the highest version wins.
- **GPU hints** come from clues such as `+cu121` version suffixes and `nvidia-*` packages (pip) or `cudatoolkit` / `cudnn` (conda).
- **As few dependencies as possible.** The only one so far is [`rich`](https://github.com/Textualize/rich), which draws the progress spinner and the `list` table. Everything else (scanning, reading metadata, storage) uses the standard library. It would be ironic for a tool about dependency mess to bring a lot of its own.

## Feedback

Since this is early, ideas matter more than code right now. If you have an edge case I should think about (an odd environment layout, a tool I forgot, a Windows quirk), please open an issue.

## Author

Built by [Nabil Haddad](https://github.com/Nabil-Haddad), MSc Artificial Intelligence student at the University of Kent.

## License

[MIT](LICENSE)