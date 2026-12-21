from render import print_table, console
from store import load_envs


def print_env() -> None:
    snapshot = load_envs()
    if snapshot is None:  # nothing saved yet, so there is nothing to list
        console.print("No saved scan yet. Run `scan` first.", markup=False)
        return
    caption = f"{len(snapshot.envs)} environments from the scan of {snapshot.root} made on {snapshot.scanned_at}"
    print_table(snapshot.envs, caption)
