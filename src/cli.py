import argparse
from discover import discover
from pathlib import Path
from config import home_dir
from render import show_scan_progress, print_results 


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

    found_envs, scanned = show_scan_progress(discover(target_path), target_path)  # run the scan while showing the spinner
    print_results(found_envs, scanned)  # print the summary and the environment paths


if __name__ =="__main__":
    main()