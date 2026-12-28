import argparse
import sys
import os
from .discover import discover, inspect_folder
from pathlib import Path
from .config import home_dir
from .render import show_scan_progress, print_results, print_changes, print_gpu, plural, console, err_console
from .store import save_envs , load_envs
from .models import build_env_list
from .inspector import print_env, show_env, find_packages, diff_scans, path_env, find_gpu_envs


def update_scan():
    # rescans the folder of the saved scan and compares the result with it; saves nothing
    # returns (changes, new environments, scanned folder), or None when it cannot run
    snapshot = load_envs()
    if snapshot is None:
        err_console.print("No saved scan yet. Run `scan` first.", markup=False)
        return None
    root = Path(snapshot.root)  # the same folder as before, or environments outside a smaller one would look deleted
    if not root.exists():
        err_console.print(f"The scanned folder '{root}' no longer exists.", markup=False, highlight=False)
        return None
    found_envs, _ = show_scan_progress(discover(root), root)
    new_envs = build_env_list(found_envs)
    return diff_scans(snapshot.envs, new_envs), new_envs, root


def confirm(question: str) -> bool:
    # anything but a clear yes is a no; without a terminal nobody can answer, so it is a no
    if not sys.stdin.isatty():
        return False
    try:
        answer = input(f"{question} [y/N] ")
    except EOFError:  # Windows reports its NUL device as a terminal, and a closed input has nothing to read
        return False
    return answer.strip().lower() in ("y", "yes")


def gpu_search() -> bool:
    # the saved scan is used as it is; when there is none, a scan of the home folder is offered first
    # False when the search could not run; finding nothing is still True
    snapshot = load_envs()
    if snapshot is None:
        err_console.print("No saved scan yet.", markup=False)
        if not confirm(f"Scan {home_dir} now?"):
            err_console.print("Nothing was scanned.", markup=False)
            return False
        found_envs, _ = show_scan_progress(discover(home_dir), home_dir)
        save_envs(build_env_list(found_envs), home_dir)
        snapshot = load_envs()
        if snapshot is None:
            err_console.print("The scan could not be saved.", markup=False)
            return False
    findings = find_gpu_envs(snapshot.envs)
    if not findings:
        console.print(f"No environment has a library built for the GPU (scan of {snapshot.root} made on {snapshot.scanned_at}).", markup=False, highlight=False)
        return True
    count = len({finding.env.path for finding in findings})
    caption = f"{plural(len(findings), 'library', 'libraries')} built for the GPU in {plural(count, 'environment', 'environments')}, from the scan of {snapshot.root} made on {snapshot.scanned_at}. Run `scan --update` to refresh."
    print_gpu(findings, caption)
    return True


def register_env(path: Path) -> bool:
    # adds one environment to the saved scan, or refreshes it if it is already there; no scan of the disk
    snapshot = load_envs()
    if snapshot is None:
        console.print("No saved scan yet. Run `scan` first.", markup=False)
        return False
    path = path.expanduser().resolve()  # one spelling per folder, so it cannot be saved twice
    root = Path(snapshot.root)
    if not path.is_dir():
        console.print(f"'{path}' is not a folder.", markup=False, highlight=False)
        return False
    if not path.is_relative_to(root):  # the saved scan has one root, and update rescans only that folder
        console.print(f"'{path}' is outside the scanned folder '{root}'.", markup=False, highlight=False)
        return False
    with os.scandir(path) as entries:
        items = list(entries)
    dirnames = [e.name for e in items if e.is_dir()]
    filenames = [e.name for e in items if e.is_file()]
    is_env, env_type, python_version, packages = inspect_folder(path, dirnames, filenames)
    if not is_env:
        console.print(f"'{path}' is not an environment: no pyvenv.cfg and no conda-meta folder.", markup=False, highlight=False)
        return False
    # the saved environments, as the tuples build_env_list takes, without the entry for this path
    found = [(env.path, env.type, env.python_version, env.packages) for env in snapshot.envs if Path(env.path) != path]
    updated = len(found) != len(snapshot.envs)
    found.append((str(path), env_type, python_version, packages))
    envs = build_env_list(found)  # names are rebuilt for the whole list, so a collision is still resolved
    save_envs(envs, root, scanned_at=snapshot.scanned_at)
    name = next(env.name for env in envs if Path(env.path) == path)
    verb = "Updated" if updated else "Added"
    console.print(f"{verb} {name}: {env_type}, Python {python_version}, {plural(len(packages), 'package', 'packages')}.", markup=False, highlight=False)
    return True


def default_scan(target_path: Path, refresh: bool) -> None:
    snapshot = None if refresh else load_envs()  # --refresh ignores whatever was saved
    # the saved scan can be reused only if it covered the requested folder (the same one, or a parent of it)
    if snapshot is not None and target_path.is_relative_to(Path(snapshot.root)):
        # keep only the environments inside the requested folder
        inside = [env for env in snapshot.envs if Path(env.path).is_relative_to(target_path)]
        # drop the ones deleted since the scan, so the list does not show environments that are gone
        found_envs = [env.path for env in inside if Path(env.path).exists()]
        removed = len(inside) - len(found_envs)  # how many saved environments no longer exist
        # calculated the removed enviroments but they are still in the .json file
        header = f"Loaded {plural(len(found_envs), 'environment', 'environments')} from the scan of {snapshot.root} made on {snapshot.scanned_at}."
        if removed:
            header += f" {removed} no longer exist."
        header += " Use --refresh to scan again."
    else:
        results = discover(target_path)
        found_envs, scanned = show_scan_progress(results, target_path)  # run the scan while showing the spinner
        # save the envs, together with the folder that was scanned
        save_envs(build_env_list(found_envs), target_path)
        found_envs = [path for path, *_ in found_envs]  # the scan gives (path, type, version) triples, printing needs only the paths
        header = f"Scanned {scanned:,} folders."
    # both branches give a list of path strings, so one function can print either
    print_results(found_envs, header)  # print the summary and the environment paths


def main():
    parser = argparse.ArgumentParser(prog="envmap", description="Find and map Python virtual environments on your machine.")
    # Create subcommands
    subparsers = parser.add_subparsers(dest="command", required=True, help="Available commands")
    # Define the `scan` subcommand
    scan_parser = subparsers.add_parser("scan", help="Scan a directory for virtual environments")
    scan_parser.add_argument("path", nargs="?", type=Path, default=home_dir, help="Folder to scan (defaults to your home folder if omitted)")
    # a flag with no value: True when given, False otherwise
    scan_parser.add_argument("--refresh", action="store_true", help="Ignore the saved scan and scan again")
    scan_parser.add_argument("--update", action="store_true", help="Rescan the folder of the saved scan, show what changed and ask before saving it (the path is ignored)")
    # Define the `register` subcommand: add one environment without scanning
    register_parser = subparsers.add_parser("register", help="Add one environment inside the scanned folder to the saved scan")
    register_parser.add_argument("path", type=Path, help="Folder of the environment")
    # Define the `path` subcommand: print the folder of one environment
    path_parser = subparsers.add_parser("path", help="Print the folder of an environment")
    path_parser.add_argument("name", help="Name of the environment as shown by `list` (or its path)")
    # Define the `list` subcommand: it takes no arguments
    subparsers.add_parser("list", help="List the environments from the saved scan")
    # Define the `gpu` subcommand: it takes no arguments
    subparsers.add_parser("gpu", help="List the libraries built for the GPU, from the saved scan")
    # Define the `show` subcommand: one environment with everything installed in it
    show_parser = subparsers.add_parser("show", help="Show one environment and its installed libraries")
    show_parser.add_argument("name", help="Name of the environment as shown by `list` (or its path)")
    # Define the `find` subcommand: which environments contain these libraries
    find_parser = subparsers.add_parser("find", help="Find the environments that contain libraries, optionally at a version")
    find_parser.add_argument("specs", nargs="+", metavar="LIBRARY[==VERSION]", help="e.g. torch, or numpy==1.26; with several, an environment must contain all of them")
    args = parser.parse_args()

    if args.command == "list":
        if not print_env():
            sys.exit(1)
    elif args.command == "gpu":
        if not gpu_search():
            sys.exit(1)
    elif args.command == "register":
        if not register_env(args.path):
            sys.exit(1)
    elif args.command == "path":
        if not path_env(args.name):
            sys.exit(1)  # so `cd "$(...)"` and && chains stop on a failed lookup
    elif args.command == "show":
        if not show_env(args.name):
            sys.exit(1)
    elif args.command == "find":
        if not find_packages(args.specs):
            sys.exit(1)
    elif args.command == "scan" and args.update:
        if args.refresh:
            parser.error("--update and --refresh cannot be used together")
        result = update_scan()
        if result is None:
            sys.exit(1)
        changes, new_envs, root = result
        if not changes.has_changes:
            console.print("No changes since the saved scan.", markup=False)
            return
        print_changes(changes)
        # anything but a clear yes leaves the saved scan untouched
        if confirm("Save these changes?"):
            save_envs(new_envs, root)
            console.print("Saved.", markup=False)
        else:
            console.print("Nothing was saved.", markup=False)
    elif args.command == "scan":
        target_path = args.path.expanduser().resolve()
        if not target_path.is_dir():
            reason = "is not a folder" if target_path.exists() else "does not exist"
            print(f"Error: '{target_path}' {reason}.", file=sys.stderr)
            sys.exit(1)
        default_scan(target_path, args.refresh)  # pass the flag along


if __name__ =="__main__":
    main()
