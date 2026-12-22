import argparse
from discover import discover
from pathlib import Path
from config import home_dir
from render import show_scan_progress, print_results
from store import save_envs , load_envs
from models import build_env_list
from inspector import print_env, show_env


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
        header = f"Loaded {len(found_envs)} environments from the scan of {snapshot.root} made on {snapshot.scanned_at}."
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
    # Define the `list` subcommand: it takes no arguments
    subparsers.add_parser("list", help="List the environments from the saved scan")
    # Define the `show` subcommand: one environment with everything installed in it
    show_parser = subparsers.add_parser("show", help="Show an environment and its installed libraries")
    show_parser.add_argument("name", nargs="?", help="Name of the environment as shown by `list` (or its path)")
    show_parser.add_argument("--all", action="store_true", help="Show every environment instead of one")
    show_parser.add_argument("--package", metavar="TEXT", help="Only show packages whose name contains TEXT; with --all, only the environments that have one")
    show_parser.add_argument("--pkg-version", metavar="TEXT", help="Only show packages at this version (2.6 matches 2.6.0 but not 2.60); can be combined with --package")
    args = parser.parse_args()

    if args.command == "list":
        print_env()
    elif args.command == "show":
        if args.all and args.name:  # the two ways of choosing environments exclude each other
            show_parser.error("give an environment name or use --all, not both")
        if not args.all and not args.name:
            show_parser.error("give an environment name or use --all")
        show_env(args.name, args.all, args.package, args.pkg_version)
    elif args.command == "scan":
        target_path = args.path.expanduser().resolve()
        if not target_path.exists():
              print(f"Error: Directory '{target_path}' does not exist.")
              return
        default_scan(target_path, args.refresh)  # pass the flag along


if __name__ =="__main__":
    main()
