from collections.abc import Iterable 
from pathlib import Path 
from rich.console import Console  
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from collections import Counter
from rich.panel import Panel
from rich.table import Table
from rich.text import Text  # a cell made from Text is printed as is, never read as markup
from models import EnvInfo


# one console shared by the spinner and all the output
console = Console()  


def show_scan_progress(folders: Iterable[tuple[str, bool, str | None, str | None, list[dict] | None]], target_path: Path) -> tuple[list[tuple[str, str, str, list[dict]]], int]:
    found_envs = []  # paths of the environments found so far
    scanned = 0  # number of folders visited so far

    with Progress(SpinnerColumn(), TextColumn("{task.description}"), TimeElapsedColumn(), console=console, transient=True) as progress:
        task = progress.add_task(f"Scanning {target_path}", total=None) 
        for dirpath, is_env , env_type, python_version, packages in folders:  # the generator gives one folder at a time
            scanned += 1
            if is_env:
                found_envs.append((dirpath , env_type, python_version, packages))  # if it is an env keep it
            # Refreshing the text on every folder would slow the scan, so refresh every 200 folders or on each find
            if scanned % 200 == 0 or is_env:
                progress.update(task, description=f"Scanned {scanned:,} folders, found {len(found_envs)} environments")

    return found_envs, scanned 


def print_table(envs: list[EnvInfo], caption: str) -> None:
    table = Table(caption=caption)
    table.add_column("Name")
    table.add_column("Type")
    table.add_column("Python")
    table.add_column("Packages", justify="right")
    table.add_column("Path", overflow="fold")  # fold long paths onto the next line instead of cutting them
    for env in envs:
        table.add_row(Text(env.name), Text(env.type), Text(env.python_version), Text(str(len(env.packages))), Text(env.path))
    console.print(table)


def print_env_details(env: EnvInfo, packages: list[dict] | None = None, package_filter: str | None = None) -> None:
    # a panel with the facts about the environment, then the table of the packages installed in it.
    # `packages` is the part of env.packages to show (all of them when omitted); package_filter is the text that selected them
    if packages is None:
        packages = env.packages
    count = f"{len(packages)} of {len(env.packages)} match '{package_filter}'" if package_filter else str(len(env.packages))
    info = Table.grid(padding=(0, 2))  # a table without borders: label, value
    info.add_row(Text("Type", style="bold"), Text(env.type))
    info.add_row(Text("Python", style="bold"), Text(env.python_version))
    info.add_row(Text("Path", style="bold"), Text(env.path))
    info.add_row(Text("Packages", style="bold"), Text(count))
    console.print(Panel(info, title=Text(env.name, style="bold"), title_align="left", expand=False))
    if not packages:
        console.print("No installed packages were found.")
        return
    sources = Counter(package["source"] for package in packages)  # how many came from conda and how many from pip
    caption = f"{len(packages)} packages (" + ", ".join(f"{count} {source}" for source, count in sorted(sources.items())) + ")"
    table = Table(caption=caption)
    table.add_column("Library")
    table.add_column("Version")
    table.add_column("Source")
    for package in packages:
        table.add_row(Text(package["name"]), Text(package["version"]), Text(package["source"]))
    console.print(table)


def print_results(found_envs: list[str], header: str) -> None:  # header says where the results came from
    console.print(header, markup=False, highlight=False)  # markup=False so brackets in paths are printed as they are
    if not found_envs:
        console.print("No virtual environments found.") 
        return 
    for env in found_envs:  
        console.print(f"Found: {env}", markup=False, highlight=False)  
