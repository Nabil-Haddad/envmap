from collections.abc import Iterable 
from pathlib import Path 
from rich.console import Console  
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from collections import Counter
from rich.panel import Panel
from rich.table import Table
from rich.text import Text  # a cell made from Text is printed as is, never read as markup
from .models import EnvInfo, ScanChanges, GpuFinding


# one console shared by the spinner and all the output
console = Console()
err_console = Console(stderr=True)  # messages that must not end up in the output of `$(...)`  


def plural(count: int, one: str, many: str) -> str:
    # "1 package", "2 packages"
    return f"{count} {one if count == 1 else many}"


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


def print_env_details(env: EnvInfo) -> None:
    # a panel with the facts about the environment, then the table of the packages installed in it
    packages = env.packages
    count = str(len(packages))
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
    caption = f"{len(packages)} {'package' if len(packages) == 1 else 'packages'} (" + ", ".join(f"{count} {source}" for source, count in sorted(sources.items())) + ")"
    table = Table(caption=caption)
    table.add_column("Library")
    table.add_column("Version")
    table.add_column("Source")
    for package in packages:
        table.add_row(Text(package["name"]), Text(package["version"]), Text(package["source"]))
    console.print(table)


def print_matches(found: list[tuple[EnvInfo, list[dict]]], caption: str) -> None:
    # one row per matching package, grouped by environment
    table = Table(caption=caption)
    for column in ("Environment", "Type", "Library", "Version", "Source"):
        table.add_column(column)
    for index, (env, packages) in enumerate(found):
        if index:
            table.add_section()
        for position, package in enumerate(packages):
            first = position == 0  # the environment is written on its first row only
            table.add_row(Text(env.name if first else ""), Text(env.type if first else ""),
                          Text(package["name"]), Text(package["version"]), Text(package["source"]))
    console.print(table)


def print_gpu(findings: list[GpuFinding], caption: str) -> None:
    # one row per library, grouped by environment
    table = Table(caption=caption)
    for column in ("Environment", "Library", "Version", "CUDA", "Evidence"):
        table.add_column(column)
    previous = None
    for finding in findings:
        if previous is not None and finding.env.path != previous:
            table.add_section()
        first = finding.env.path != previous  # the environment is written on its first row only
        table.add_row(Text(finding.env.name if first else ""), Text(finding.library), Text(finding.version),
                      Text(finding.cuda), Text(finding.evidence))
        previous = finding.env.path
    console.print(table)


def print_changes(changes: ScanChanges) -> None:
    # what a scan found different from the saved one; every value is plain Text, never read as markup
    def line(sign: str, style: str, text: str) -> None:
        console.print(Text(f"  {sign} {text}", style=style))

    for env in changes.new_envs:
        console.print(Text(f"New environment: {env.name}", style="bold green"))
        line("+", "green", f"{env.type}, Python {env.python_version}, {plural(len(env.packages), 'package', 'packages')}, {env.path}")
    for env in changes.deleted_envs:
        console.print(Text(f"Deleted environment: {env.name}", style="bold red"))
        line("-", "red", env.path)
    for change in changes.changed_envs:
        console.print(Text(f"Changed: {change.name}", style="bold yellow"))
        if change.type:
            line("~", "yellow", f"type {change.type[0]} -> {change.type[1]}")
        if change.python_version:
            line("~", "yellow", f"Python {change.python_version[0]} -> {change.python_version[1]}")
        for p in change.added:
            line("+", "green", f"{p['name']} {p['version']}")
        for p in change.removed:
            line("-", "red", f"{p['name']} {p['version']}")
        for name, before, after in change.changed:
            line("~", "yellow", f"{name} {before} -> {after}")
    console.print(Text(f"{len(changes.new_envs)} new, {len(changes.deleted_envs)} deleted, {len(changes.changed_envs)} changed environments."))


def print_results(found_envs: list[str], header: str) -> None:  # header says where the results came from
    console.print(header, markup=False, highlight=False)  # markup=False so brackets in paths are printed as they are
    if not found_envs:
        console.print("No virtual environments found.") 
        return 
    for env in found_envs:  
        console.print(f"Found: {env}", markup=False, highlight=False)  
