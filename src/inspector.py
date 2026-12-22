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


def version_matches(version: str, wanted: str) -> bool:
    # whole parts only: 2.6 matches 2.6, 2.6.0 and 2.6.0+cu124, but not 2.60.1
    wanted = wanted.strip().lower()
    version = version.lower()
    return version == wanted or (version.startswith(wanted) and version[len(wanted)] in ".+-")


def package_matches(p: dict, package: str | None, version: str | None) -> bool:
    # both conditions must hold for the same package
    if package and normalize_name(package) not in normalize_name(p["name"]):
        return False
    if version and not version_matches(p["version"], version):
        return False
    return True


def show_env(name: str | None = None, show_all: bool = False, package: str | None = None, version: str | None = None) -> None:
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
    filtered = bool(package or version)
    # one description of the filter, reused by the panel and the closing line: "torch", "version 2.6" or "torch, version 2.6"
    parts = ([package] if package else []) + ([f"version {version}"] if version else [])
    label = ", ".join(parts)
    shown = 0  # how many environments were printed
    for env in envs:
        packages = env.packages
        if filtered:
            # a part of the name is enough (torch finds torchvision); case and - _ . differences do not matter
            packages = [p for p in env.packages if package_matches(p, package, version)]
            if not packages:  # this environment has no match, so it is left out
                continue
        print_env_details(env, packages, label if filtered else None)
        shown += 1
    if filtered:  # a closing line, which also explains an empty result
        if not shown:
            where = "any environment" if show_all else f"'{env.name}'"
            console.print(f"No package matching '{label}' in {where}.", markup=False, highlight=False)
        elif show_all:
            console.print(f"{shown} of {len(envs)} environments contain a package matching '{label}'.", markup=False, highlight=False)
