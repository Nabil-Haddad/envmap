<h1 align="center">envmap</h1>

<p align="center">
  <b>Find every Python environment on your machine, and see what's inside.</b>
</p>

<p align="center">
  <img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-blue">
  <img alt="CI" src="https://github.com/Nabil-Haddad/envmap/actions/workflows/ci.yml/badge.svg">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white">
  <img alt="Platform: Linux | Windows" src="https://img.shields.io/badge/platform-linux%20%7C%20windows-lightgrey">
  <img alt="Dependencies: rich" src="https://img.shields.io/badge/dependencies-rich-blue">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
</p>

> **First version (0.1.0).** The commands described here work and are tested on Linux and Windows. The interface may still change before 1.0, and feedback shapes what comes next.

## Why I'm building this

I work with a lot of private Python environments, and I keep running into the same two problems:

1. **I forget what I have.** When I want to write a quick script, I can't remember my environments or what each one contains, so I create yet another one.
2. **I forget which one fits my GPU.** I lose track of which environment has the library version that my GPU supports.

envmap is my attempt to fix both with a small command-line tool: scan the machine once, remember the results, and answer "which env should I use for this?" in one command.

## Quick start

```bash
python -m pip install envmap
envmap scan              # find your environments (saved for next time)
envmap find torch        # which of them have torch?
```

`pipx install envmap` works too, and keeps the tool out of every environment it is meant to map. To run it from a clone instead: `python -m pip install .`

```text
┏━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━┓
┃ Environment ┃ Type  ┃ Library     ┃ Version      ┃ Source ┃
┡━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━┩
│ ai_app      │ conda │ torch       │ 2.6.0+cu124  │ pip    │
│             │       │ torchvision │ 0.21.0+cu124 │ pip    │
├─────────────┼───────┼─────────────┼──────────────┼────────┤
│ api/.venv   │ venv  │ torch       │ 2.5.1        │ pip    │
└─────────────┴───────┴─────────────┴──────────────┴────────┘
              2 of 3 environments contain torch
```

A scan of my home folder takes about 0.2 seconds once the filesystem is cached.

## Commands

| Command | What it does |
|---|---|
| `scan [folder]` | Find environments (your home folder by default) and save them |
| `scan --refresh` | Ignore the saved scan and scan again |
| `scan --update` | Rescan, show what changed, and ask before saving |
| `register <folder>` | Add or refresh one environment without a scan |
| `list` | Show the saved environments as a table |
| `show <name>` | One environment, with every library installed in it |
| `find torch` | Which environments contain torch, and which version |
| `find numpy==1.26 pandas` | Environments that contain all of these |
| `gpu` | Which libraries are built for the GPU, with the CUDA version and why |
| `path <name>` | Print an environment's folder: `cd "$(envmap path ragas)"` |

A command that can't do its job prints why and exits with status 1, so it works in scripts. Ranges like `numpy>=1.26` aren't supported yet.

## Roadmap

- [x] Scan the machine and find every environment (venv, uv, virtualenv, conda)
- [x] Record the libraries and versions installed in each one
- [x] Save the results, so slow scans are never repeated
- [x] Detect changes, and let me accept or reject them
- [x] Search by library, by version, or by several at once
- [x] Print the folder of an environment
- [x] GPU-aware search: which environments hold GPU builds of PyTorch, TensorFlow, JAX...
- [ ] Scan a real Windows machine (the tests already run on Windows in CI; the scan itself has only been simulated there)

## How it works

- **No code is run.** An environment is recognised by its marker file (`pyvenv.cfg` or a `conda-meta/` folder), and the libraries come from file names. Inspecting an environment never executes anything inside it.
- **Fast scanning.** The scanner skips system and cache folders and never walks into an environment it has found.
- **Saved locally.** Results go to `env.json` in a per-user folder (`~/.local/share/envmap` on Linux, `%LOCALAPPDATA%\envmap` on Windows).
- **Few dependencies.** Only [`rich`](https://github.com/Textualize/rich), for the tables and the spinner. It would be ironic for a tool about dependency mess to bring a lot of its own.

Why it exists and how to use every command is in the [user guide](docs/user-guide.md). The details, with the reasons behind them, are in [docs/progress.md](docs/progress.md) and [docs/storage-notes.md](docs/storage-notes.md).

## Tests

```bash
python -m pip install -e ".[test]"
python -m pytest
```

The tests build fake environments in temporary folders, so they never touch your real data. They run on Linux and Windows with Python 3.10 to 3.13 in GitHub Actions.

## Feedback

Ideas matter more than code right now. If you have an edge case I should think about (an odd environment layout, a tool I forgot, a Windows quirk), please open an issue.

## Author

Built by [Nabil Haddad](https://github.com/Nabil-Haddad), MSc Artificial Intelligence student at the University of Kent.

## License

[MIT](LICENSE)
