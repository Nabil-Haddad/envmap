import argparse
from discover import discover
from pathlib import Path
from config import home_dir
from rich.console import Console  # prints through rich, so output does not clash with the spinner
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn  # building blocks of the spinner line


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

    console = Console()  # one console shared by the spinner and the final output
    found_envs = []  # paths of the environments found so far
    scanned = 0  # number of folders visited so far

    # The spinner line: animation, live text, elapsed time. transient=True removes it when the scan ends
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), TimeElapsedColumn(), console=console, transient=True) as progress:
        task = progress.add_task(f"Scanning {target_path}", total=None)  # total=None means no percentage, just a spinner
        for dirpath, is_env in discover(target_path):  # the generator gives one folder at a time
            scanned += 1  # count this folder
            if is_env:
                found_envs.append(dirpath)  # keep the environment's path
            # Refreshing the text on every folder would slow the scan, so refresh every 200 folders or on each find
            if scanned % 200 == 0 or is_env:
                progress.update(task, description=f"Scanned {scanned:,} folders, found {len(found_envs)} environments")

    console.print(f"Scanned {scanned:,} folders.")  # final summary, printed after the spinner is gone
    if found_envs:
      for env in found_envs:
        console.print(f"Found: {env}", markup=False, highlight=False)  # markup=False so brackets in paths are not read as styling
    else:
      console.print("No virtual environments found.")


if __name__ =="__main__":
    main()