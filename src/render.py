from collections.abc import Iterable 
from pathlib import Path 
from rich.console import Console  
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn 


# one console shared by the spinner and all the output
console = Console()  


def show_scan_progress(folders: Iterable[tuple[str, bool]], target_path: Path) -> tuple[list[str], int]:
    found_envs = []  # paths of the environments found so far
    scanned = 0  # number of folders visited so far

    with Progress(SpinnerColumn(), TextColumn("{task.description}"), TimeElapsedColumn(), console=console, transient=True) as progress:
        task = progress.add_task(f"Scanning {target_path}", total=None) 
        for dirpath, is_env in folders:  # the generator gives one folder at a time
            scanned += 1 
            if is_env:  
                found_envs.append(dirpath)  # if it is an env keep it
            # Refreshing the text on every folder would slow the scan, so refresh every 200 folders or on each find
            if scanned % 200 == 0 or is_env:
                progress.update(task, description=f"Scanned {scanned:,} folders, found {len(found_envs)} environments")

    return found_envs, scanned 


def print_results(found_envs: list[str], header: str) -> None:  # header says where the results came from
    console.print(header, markup=False, highlight=False)  # markup=False so brackets in paths are printed as they are
    if not found_envs:
        console.print("No virtual environments found.") 
        return 
    for env in found_envs:  
        console.print(f"Found: {env}", markup=False, highlight=False)  
