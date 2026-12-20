import argparse
from discover import discover
from pathlib import Path
from config import home_dir
from render import show_scan_progress, print_results 
from middleware import build_env_list
from store import save_envs


def main():
    parser = argparse.ArgumentParser(prog="envmap", description="Find and map Python virtual environments on your machine.")
    # Create subcommands
    subparsers = parser.add_subparsers(dest="command", required=True, help="Available commands")
    # Define the `scan` subcommand
    scan_parser = subparsers.add_parser("scan", help="Scan a directory for virtual environments")
    scan_parser.add_argument("path", nargs="?", type=Path, default=home_dir, help="Folder to scan (defaults to your home folder if omitted)")
    args = parser.parse_args()

    if args.command == "scan":
        target_path = args.path.expanduser().resolve()

    if not target_path.exists():
      print(f"Error: Directory '{target_path}' does not exist.")
      return

    results = discover(target_path)
    found_envs, scanned = show_scan_progress(results, target_path)  # run the scan while showing the spinner
    # save the envs to a json folder
    save_envs(build_env_list(found_envs))
    print_results(found_envs, scanned)  # print the summary and the environment paths


if __name__ =="__main__":
    main()