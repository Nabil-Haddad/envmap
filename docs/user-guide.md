# envmap user guide

envmap finds every Python environment on a machine (venv, uv, virtualenv and conda), remembers what is installed in each one, and answers questions about them from that saved scan. This guide explains why that is worth having, and then how to use it.

## Why use envmap

### One environment per project

An environment is made for a single project. It holds the libraries that project needs, at the versions it needs, and nothing else. That is the whole point of an environment: two projects can need different versions of the same library, and keeping them apart is what stops one from breaking the other.

envmap is not an argument for putting several projects in one environment. The opposite is true. Working this way leaves you with many environments, a few per week if you experiment a lot, spread across your home folder, your project folders and conda's own directory. Nobody remembers all of them. envmap exists to keep track of that, not to reduce how many you make.

The one place where reusing an environment is fine is a throwaway script that belongs to no project. Finding an environment that already has the libraries you need, instead of building a new one, is a good use of `envmap find`.

### For developers

- **You stop losing environments.** `envmap list` shows every environment on the machine with its type, Python version and path, wherever it was created. `envmap path <name>` takes you to one.
- **You can see what is inside without activating anything.** `envmap show <name>` lists every installed library and its version. Nothing is started or imported.
- **You can ask which environment has what.** `envmap find torch` or `envmap find numpy==1.26 pandas` answers in a fraction of a second from the saved scan.
- **You can tell which environments can use a GPU.** `envmap gpu` lists the libraries that were installed with CUDA support, with the CUDA version and the evidence for it. That saves a lot of time when one environment has a CPU build of PyTorch and another a GPU build and you do not remember which is which.

### For security teams

envmap is an inventory tool. It does not check libraries against a vulnerability database, and it does not claim to. What it gives is the question every advisory starts with: where is this installed on this machine?

- **Finding an affected version.** When a library version is reported as vulnerable, `envmap find <library>==<version>` lists every environment that has it, including conda and `uv` environments that nobody has activated for months. A search can be run from a script, because it exits with status 1 when it cannot run.
- **Seeing what is forgotten.** Old environments with old Python versions, or with libraries nobody updated, stand out in `envmap list` and `envmap show`.
- **Noticing change.** `envmap scan --update` rescans the folder of the saved scan and shows what is new, what is gone and which libraries moved to another version, then asks before saving. An environment or a library that appeared without anyone remembering installing it is visible.
- **A safe tool to run.** envmap never runs code from inside an environment. It identifies an environment by its marker file (`pyvenv.cfg` or a `conda-meta` folder) and reads the installed libraries from file names. It makes no network connection and changes nothing in the environments. The only file it writes is its own saved scan, `env.json`, in a per-user data folder.

The limit that comes with that: it trusts the metadata that is on disk. A library that was copied into an environment by hand, without its metadata folder, will not be listed.

## Install

Python 3.10 or newer. From PyPI:

```bash
python -m pip install envmap
```

For a command-line tool, [pipx](https://pipx.pypa.io) is the cleaner choice, because it gives envmap an environment of its own instead of installing it into one of the environments you want to map:

```bash
pipx install envmap
```

To update later, run `python -m pip install --upgrade envmap`, or `pipx upgrade envmap`. pipx keeps its environments in its own folder, so a scan of your home folder lists them like any other.

That gives the `envmap` command (`python -m envmap` does the same). The only dependency is [`rich`](https://github.com/Textualize/rich), for the tables and the spinner.

### From source

To run the latest code, or to work on envmap itself, clone the repository:

```bash
git clone https://github.com/Nabil-Haddad/envmap.git
cd envmap
python -m pip install -e ".[test]"
python -m pytest
```

Use `python -m pip install .` instead if you only want to run it.

## First scan

```bash
envmap scan
```

This scans your home folder, shows a spinner with a live count, prints the path of every environment it finds and saves the result. The scan skips system and cache folders, and it never walks into an environment it has found, so it is quick: about 0.2 seconds on my machine once the filesystem is cached. A cold scan will be slower.

To scan one folder instead, give it:

```bash
envmap scan ~/Projects
```

The next time you run `scan`, the saved result is loaded and the disk is not walked again. A scan of a folder inside the saved one reuses the saved scan too. Use `--refresh` to ignore the saved scan and scan again.

## Looking at what you have

Every command in this section reads the saved scan. None of them scans, and without a saved scan they tell you to run `scan` first and exit with status 1.

### `list`

```text
$ envmap list
┏━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Name            ┃ Type  ┃ Python  ┃ Packages ┃ Path                         ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ ai_app          │ conda │ 3.10.20 │        6 │ ~/work/miniconda/envs/ai_app │
│ notebooks/.venv │ uv    │ 3.12.1  │        3 │ ~/work/notebooks/.venv       │
│ api/.venv       │ venv  │ 3.11.4  │        3 │ ~/work/api/.venv             │
└─────────────────┴───────┴─────────┴──────────┴──────────────────────────────┘
```

The name is the folder's name. A generic name such as `.venv` gets its parent folder in front (`api/.venv`), and two environments that would still share a name get one more parent folder each. The type is `venv`, `uv`, `virtualenv` or `conda`, read from the environment itself.

Use the name from this table, in any case, or the full path, wherever a command asks for an environment.

### `show <name>`

One environment, with every library installed in it:

```text
$ envmap show api/.venv
╭─ api/.venv ─────────────────────────────────────────────────────────╮
│ Type      venv                                                      │
│ Python    3.11.4                                                    │
│ Path      ~/work/api/.venv                                          │
│ Packages  3                                                         │
╰─────────────────────────────────────────────────────────────────────╯
┏━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┓
┃ Library  ┃ Version ┃ Source ┃
┡━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━┩
│ fastapi  │ 0.115.0 │ pip    │
│ numpy    │ 1.26.4  │ pip    │
│ requests │ 2.31.0  │ pip    │
└──────────┴─────────┴────────┘
```

The source says which tool installed the library: `pip`, `uv` or `conda`. A conda environment also lists its system libraries (`zlib`, `libgcc`...), so its list is long. If the name is unknown, envmap suggests similar ones.

### `find <library>[==version] ...`

Which environments contain a library, and at which version:

```text
$ envmap find torch
┏━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━┓
┃ Environment     ┃ Type  ┃ Library ┃ Version     ┃ Source ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━┩
│ ai_app          │ conda │ torch   │ 2.6.0+cu124 │ pip    │
├─────────────────┼───────┼─────────┼─────────────┼────────┤
│ notebooks/.venv │ uv    │ torch   │ 2.5.1       │ pip    │
└─────────────────┴───────┴─────────┴─────────────┴────────┘
             2 of 3 environments contain torch
```

How the matching works:

- A name matches when it is contained in the package name, ignoring case and the difference between `-`, `_` and `.`. `torch` therefore also finds `torchvision`.
- A version matches by whole parts. `2.6` matches `2.6`, `2.6.0` and `2.6.0+cu124`, but not `2.60.1`.
- With several arguments (`envmap find numpy==1.26 pandas`), an environment must contain all of them.
- Ranges such as `numpy>=1.26` are refused with a message and exit status 1, because they would otherwise be read as a library with a strange name and give an empty result that looks like an answer.

Finding nothing is a normal answer: it prints "No environment contains ..." and exits with status 0.

### `gpu`

The libraries that were installed with GPU support:

```text
$ envmap gpu
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Environment ┃ Library    ┃ Version     ┃ CUDA ┃ Evidence              ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━┩
│ ai_app      │ tensorflow │ 2.20.0      │ 12   │ 1 CUDA package        │
│             │ torch      │ 2.6.0+cu124 │ 12.4 │ version suffix +cu124 │
└─────────────┴────────────┴─────────────┴──────┴───────────────────────┘
2 libraries built for the GPU in 1 environment, from the scan of ~/work made on 2026-12-28T13:09:20. Run `scan --update` to refresh.
```

It decides from the saved package names and versions, and stops at the first evidence that settles a library:

1. A `+cpu` version suffix means no GPU, whatever else is installed. `+cu124` means CUDA 12.4, and `+rocm` means AMD.
2. A name that says GPU: `tensorflow-gpu`, `onnxruntime-gpu`, `cupy-cuda12x`, or a `jax-cuda12-plugin` next to jax.
3. CUDA packages next to torch or tensorflow: anything starting with `nvidia-` or `cuda-`, and the conda packages `cudnn`, `libcudnn`, `libcublas`, `nccl` and `cudatoolkit`. Recent PyTorch wheels from PyPI have no `+cu` suffix at all, and this is how they are recognised.
4. Only if nothing else decides, and only for torch and tensorflow, one small file of the library that records how it was built.

The `Evidence` column tells you which of these applied. Without a saved scan, `gpu` asks `Scan <your home folder> now? [y/N]`. Answer `y` to scan and carry on.

Be clear about what this means. It says a library was built for the GPU. It does not say your machine has a GPU, or that the driver is new enough for that CUDA version.

### `path <name>`

Prints the folder of an environment and nothing else, so the shell can use it:

```bash
cd "$(envmap path api/.venv)"
```

Messages go to stderr and a failure exits with status 1, so the `cd` does not run on an error. A program cannot change the directory of the shell that started it, which is why the `cd` stays in the shell.

## Keeping the scan current

The saved scan is as old as the last scan. Installing a library changes nothing in it until you update it.

### `scan --update`

```bash
envmap scan --update
```

It rescans the folder of the saved scan, shows the difference (new environments, deleted ones, and for the others the libraries added, removed or moved to another version), and asks `Save these changes? [y/N]`. Only `y` or `yes` saves. Anything else, or no terminal, leaves the saved scan untouched. Accepting also removes the environments that were deleted.

### `register <folder>`

Adds one environment to the saved scan, or refreshes it if it is already there, without walking the disk:

```bash
envmap register ~/Projects/api/.venv
```

It refuses a folder that does not exist, one that is not an environment, and one outside the folder of the saved scan.

### `scan --refresh`

Ignores the saved scan and scans again. Be careful with a subfolder: `envmap scan ~/Projects --refresh` replaces the whole saved scan with one that covers only `~/Projects`.

## Using it in scripts

Every command that cannot do its job prints the reason to stderr and exits with status 1. `path` prints only the folder on stdout. A search that finds nothing is not a failure, and without a terminal `scan --update` shows the changes but never saves them. So this stops at the first failure, as you would hope:

```bash
cd "$(envmap path ai_app)" && python train.py
```

## Where the data is

The saved scan is `env.json`, in a folder that does not depend on where you run the command:

| System | Folder |
|---|---|
| Linux | `$XDG_DATA_HOME/envmap`, or `~/.local/share/envmap` |
| Windows | `%LOCALAPPDATA%\envmap` |
| macOS | `~/Library/Application Support/envmap` |

Set `ENVMAP_HOME` to use another folder. The file is written to a temporary file and then swapped in, so a crash never leaves a half-written scan. A file that is missing, damaged or in an older format simply counts as "no saved scan".

## Limits

- **Windows.** The test suite runs on Windows in continuous integration. Scanning a real Windows machine, with its `AppData` folders and OneDrive, has not been checked yet.
- **Copies are environments too.** A backup copy of a project that contains its `.venv` shows up as a separate environment. There is no way yet to exclude a folder.
- **Poetry and pipenv** environments are labelled `virtualenv`, the tool they build on.
- **`register`** only accepts folders inside the folder of the saved scan.
- **Names are for display.** A name can change when another environment with the same ending is added. The path is the real identity.
- **`gpu` reads names and one build file,** not hardware. A GPU build with no suffix, no companion packages and no readable build file is not listed.

More detail on how things work, and why, is in [progress.md](progress.md) and [storage-notes.md](storage-notes.md).
