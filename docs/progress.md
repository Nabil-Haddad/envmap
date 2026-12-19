# Progress notes

Where envmap stands after the first stretch of work: a scanner that finds environments, and a command to run it.

## What works

```bash
python src/cli.py scan              # scan the home folder
python src/cli.py scan ~/Projects   # scan one folder
```

It prints the path of every Python environment it finds. On my machine it finds all 11 real ones (4 conda, 7 venv) in about 0.2 seconds. That number is a warm run, with the directory entries already cached by Linux. A cold run will be slower, and I haven't timed one yet.

## How the scanner works

The code is in `src/discover.py`. It walks the tree with `os.walk` and checks every folder for a marker:

- a `pyvenv.cfg` file means a venv-style environment (venv, virtualenv, uv)
- a `conda-meta/` folder means a conda environment

Nothing gets executed and no package is imported. It only looks at file names, so it's safe to point at any folder.

Two things keep it fast:

- **Skip lists.** `src/config.py` has a set of folder names to ignore anywhere (`.git`, `node_modules`, `.cache`...) and a set of full paths to ignore (Chrome's config folder, the Trash). The walk never enters them, because the list of subfolders is edited in place while walking.
- **No descending into environments.** Once a folder is identified as an environment, the walk stops there. Going through `site-packages` would mean thousands of pointless folders.

## The conda base problem

My first version stopped at every environment, including the conda base (`~/miniconda`). But the base keeps the other conda environments inside its own `envs/` folder, so `ai_app`, `mini-rag` and `tf_gpu` were never found.

My test folder didn't show it, because the fake conda environment in there had nothing inside. I added a fake base with a child environment under `envs/`, watched it fail, then changed the rule: inside a conda environment, the only subfolder the walk may enter is `envs`.

Worth remembering: conda environments are not always in `~/miniconda/envs`. They can be created anywhere with `conda create -p`, or live in `~/.conda/envs` or in another install such as Anaconda or Miniforge. So the scanner looks for the marker and doesn't assume a location.

## The command line

`src/cli.py` uses `argparse`, so there are no dependencies. There is one subcommand, `scan`, with an optional folder (home by default). It reports an error if the folder doesn't exist.

The command line only reads arguments and prints. The scanner only finds and returns. I want to keep that split, since later commands will reuse the scanner.

## Mistakes worth writing down

- My first run of the scanner started at `/`, so it walked the whole Windows drive through `/mnt/c` and ran for minutes. It should always start from a folder chosen on purpose.
- Some skip-list entries never matched. Two had a stray space in the quotes, one had a comma inside a string, and some were paths while `os.walk` only gives bare folder names. Paths and names now live in two separate sets.

## Known loose ends

- `discover()` is annotated as returning `None` but returns a list.
- `config.py` imports `pydantic` without using it, which also contradicts the "no dependencies" line in the README.
- `cli.py` still has an unused import and mixed indentation in `main()`.
- The scanner only returns paths. It doesn't say whether each one is venv or conda, even though it knows at the moment it detects it.
- No handling yet for folders the scanner can't read.
