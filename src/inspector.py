from pathlib import Path
from discover import normalize_name  # the same name rule the scan uses
from render import print_table, print_env_details, print_matches, console, err_console
from store import load_envs
from models import EnvInfo, EnvChange, ScanChanges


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
        err_console.print(message, markup=False, highlight=False)
        return None
    if len(matches) > 1:  # two environments can end up with the same name
        err_console.print(f"More than one environment is named '{name}'. Use its path instead:", markup=False, highlight=False)
        for env in matches:
            err_console.print(f"  {env.path}", markup=False, highlight=False)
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


def show_env(name: str) -> bool:
    # one environment: its details and every installed package; False when it could not be shown
    snapshot = load_envs()
    if snapshot is None:
        err_console.print("No saved scan yet. Run `scan` first.", markup=False)
        return False
    env = find_env(snapshot, name)
    if env is None:
        return False
    print_env_details(env)
    return True


def path_env(name: str) -> bool:
    # prints only the folder of one environment, so `cd "$(envmap path name)"` works; messages go to stderr
    snapshot = load_envs()
    if snapshot is None:
        err_console.print("No saved scan yet. Run `scan` first.", markup=False)
        return False
    env = find_env(snapshot, name)
    if env is None:
        return False
    print(env.path)  # plain print: rich would wrap a long path at the terminal width
    return True


def parse_spec(spec: str) -> tuple[str, str | None]:
    # "numpy==1.26" -> ("numpy", "1.26"); "torch" -> ("torch", None); anything else is refused
    package, _, version = spec.partition("==")
    package, version = package.strip(), version.strip()
    if any(char in package + version for char in "<>=!~"):
        raise ValueError(f"'{spec}' is not supported: use LIBRARY or LIBRARY==VERSION (ranges such as numpy>=1.26 are not available).")
    if not package:
        raise ValueError(f"'{spec}' has no library name: use LIBRARY or LIBRARY==VERSION.")
    return package, (version or None)


def find_packages(specs: list[str]) -> bool:
    # which environments contain every package in `specs`, and with which version
    # False when the search could not run (a spec that is refused, or no saved scan); finding nothing is still True
    try:
        parsed = [parse_spec(spec) for spec in specs]
    except ValueError as error:
        err_console.print(str(error), markup=False, highlight=False)
        return False
    snapshot = load_envs()
    if snapshot is None:
        err_console.print("No saved scan yet. Run `scan` first.", markup=False)
        return False
    label = ", ".join(specs)
    found = []  # (environment, the packages that matched) for each environment that has all the specs
    for env in snapshot.envs:
        matched = []
        for package, version in parsed:
            hits = [p for p in env.packages if package_matches(p, package, version)]
            if not hits:  # one spec is missing here, so the environment is left out
                break
            matched.extend(p for p in hits if p not in matched)
        else:
            found.append((env, matched))
    if not found:
        console.print(f"No environment contains {label}.", markup=False, highlight=False)
        return True
    print_matches(found, f"{len(found)} of {len(snapshot.envs)} environments contain {label}")
    return True


def diff_scans(old_envs: list[EnvInfo], new_envs: list[EnvInfo]) -> ScanChanges:
    # dictionaries keyed by path (names can collide), so each lookup is O(1) instead of a search through a list
    old = {env.path: env for env in old_envs}
    new = {env.path: env for env in new_envs}
    deleted_envs = [old[path] for path in old.keys() - new.keys()]
    added_envs = [new[path] for path in new.keys() - old.keys()]
    changed_envs = []
    for path in old.keys() & new.keys():  # the environments present in both scans
        before, after = old[path], new[path]
        old_pkgs = {p["name"]: p for p in before.packages}
        new_pkgs = {p["name"]: p for p in after.packages}
        added = [new_pkgs[n] for n in new_pkgs.keys() - old_pkgs.keys()]
        removed = [old_pkgs[n] for n in old_pkgs.keys() - new_pkgs.keys()]
        changed = [(n, old_pkgs[n]["version"], new_pkgs[n]["version"])
                   for n in old_pkgs.keys() & new_pkgs.keys() if old_pkgs[n]["version"] != new_pkgs[n]["version"]]
        env_type = (before.type, after.type) if before.type != after.type else None
        python = (before.python_version, after.python_version) if before.python_version != after.python_version else None
        if added or removed or changed or env_type or python:
            changed_envs.append(EnvChange(after.name, path, env_type, python, sorted(added, key=lambda p: p["name"]),
                                          sorted(removed, key=lambda p: p["name"]), sorted(changed)))
    by_name = lambda envs: sorted(envs, key=lambda e: e.name.casefold())
    return ScanChanges(by_name(added_envs), by_name(deleted_envs), sorted(changed_envs, key=lambda c: c.name.casefold()))
