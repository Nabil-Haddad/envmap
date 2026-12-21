from pathlib import Path
from discover import normalize_name  # the same name rule the scan uses
from render import print_table, print_env_details, console
from store import load_envs


def print_env() -> None:
    snapshot = load_envs()
    if snapshot is None:  # nothing saved yet, so there is nothing to list
        console.print("No saved scan yet. Run `scan` first.", markup=False)
        return
    caption = f"{len(snapshot.envs)} environments from the scan of {snapshot.root} made on {snapshot.scanned_at}"
    print_table(snapshot.envs, caption)


def find_env(snapshot, name: str):
    # Returns the one environment called `name`, or None after explaining the problem
    # the name as shown by `list`, ignoring case; if that finds nothing, the full path is accepted too
    matches = [env for env in snapshot.envs if env.name.casefold() == name.casefold()]
    if not matches:
        matches = [env for env in snapshot.envs if Path(env.path) == Path(name).expanduser()]
    if not matches:
        close = [env.name for env in snapshot.envs if name.casefold() in env.name.casefold()]
        message = f"No environment named '{name}'."
        if close:
            message += " Did you mean: " + ", ".join(close) + "?"
        console.print(message, markup=False, highlight=False)
        return None
    if len(matches) > 1:  # two environments can end up with the same name
        console.print(f"More than one environment is named '{name}'. Use its path instead:", markup=False, highlight=False)
        for env in matches:
            console.print(f"  {env.path}", markup=False, highlight=False)
        return None
    return matches[0]


def show_env(name: str | None = None, show_all: bool = False, package: str | None = None) -> None:
    snapshot = load_envs()
    if snapshot is None:
        console.print("No saved scan yet. Run `scan` first.", markup=False)
        return
    if show_all:
        envs = snapshot.envs
    else:
        env = find_env(snapshot, name)
        if env is None:
            return
        envs = [env]
    shown = 0  # how many environments were printed
    for env in envs:
        packages = env.packages
        if package:
            # a part of the name is enough (torch finds torchvision); case and - _ . differences do not matter
            wanted = normalize_name(package)
            packages = [p for p in env.packages if wanted in normalize_name(p["name"])]
            if not packages:  # this environment has no match, so it is left out
                continue
        print_env_details(env, packages, package)
        shown += 1
    if package:  # a closing line, which also explains an empty result
        if not shown:
            where = "any environment" if show_all else f"'{env.name}'"
            console.print(f"No package matching '{package}' in {where}.", markup=False, highlight=False)
        elif show_all:
            console.print(f"{shown} of {len(envs)} environments contain a package matching '{package}'.", markup=False, highlight=False)
