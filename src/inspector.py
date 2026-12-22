from pathlib import Path
from discover import normalize_name  # the same name rule the scan uses
from render import print_table, print_env_details, print_matches, console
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


def show_env(name: str) -> None:
    # one environment: its details and every installed package
    snapshot = load_envs()
    if snapshot is None:
        console.print("No saved scan yet. Run `scan` first.", markup=False)
        return
    env = find_env(snapshot, name)
    if env is not None:
        print_env_details(env)


def parse_spec(spec: str) -> tuple[str, str | None]:
    # "numpy==1.26" -> ("numpy", "1.26"); "torch" -> ("torch", None)
    package, _, version = spec.partition("==")
    return package.strip(), (version.strip() or None)


def find_packages(specs: list[str]) -> None:
    # which environments contain every package in `specs`, and with which version
    snapshot = load_envs()
    if snapshot is None:
        console.print("No saved scan yet. Run `scan` first.", markup=False)
        return
    parsed = [parse_spec(spec) for spec in specs]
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
        return
    print_matches(found, f"{len(found)} of {len(snapshot.envs)} environments contain {label}")
