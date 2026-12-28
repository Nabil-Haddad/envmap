import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from factories import POSIX_ONLY, make_conda, make_venv

if sys.platform != "win32":
    import pty

SRC = Path(__file__).resolve().parent.parent / "src"
CLI = f"{sys.executable} -m envmap"


def environment(home):
    return {**os.environ, "ENVMAP_HOME": str(home), "COLUMNS": "200", "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(SRC)}


def run(home, *args):
    return subprocess.run([sys.executable, "-m", "envmap", *args], capture_output=True, encoding="utf-8",
                          env=environment(home), stdin=subprocess.DEVNULL, timeout=120)


def run_with_terminal(home, answer, *args):
    master, slave = pty.openpty()
    try:
        proc = subprocess.Popen([sys.executable, "-m", "envmap", *args], stdin=slave, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, encoding="utf-8", env=environment(home))
        os.write(master, answer.encode())
        out, err = proc.communicate(timeout=120)
    finally:
        os.close(master)
        os.close(slave)
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    return folder


@pytest.fixture
def ws(tmp_path):
    root = tmp_path / "ws"
    make_venv(root / "proj_a" / ".venv", ["numpy-1.26.4", "torch-2.6.0+cu124"], cfg="version = 3.11.4\n")
    make_venv(root / "proj_b" / ".venv", ["torch-2.5.1", "pandas-2.0.0"], cfg="uv = 0.4.0\nversion_info = 3.12.1\n")
    make_conda(root / "conda" / "ai_app", ["zlib-1.2.13-h0_0", "numpy-1.26.4-py310_0"], python="3.10.20")
    return root


@pytest.fixture
def scanned(home, ws):
    assert run(home, "scan", str(ws)).returncode == 0
    return home, ws


def saved(home):
    return json.loads((home / "env.json").read_text())


def names(home):
    return sorted(env["name"] for env in saved(home)["envs"])


def test_scan_finds_environments_and_saves_them(home, ws):
    result = run(home, "scan", str(ws))
    assert result.returncode == 0
    assert result.stdout.count("Found:") == 3
    assert names(home) == ["ai_app", "proj_a/.venv", "proj_b/.venv"]
    assert saved(home)["root"] == str(ws)


def test_second_scan_loads_the_saved_result(scanned):
    home, ws = scanned
    out = run(home, "scan", str(ws)).stdout
    assert "Loaded 3 environments" in out and "--refresh" in out


def test_scan_refresh_scans_again(scanned):
    home, ws = scanned
    out = run(home, "scan", str(ws), "--refresh").stdout
    assert "Scanned" in out and "Loaded" not in out


def test_scan_of_a_subfolder_reuses_the_saved_scan_and_keeps_only_its_environments(scanned):
    home, ws = scanned
    out = run(home, "scan", str(ws / "conda")).stdout
    assert "Loaded 1 environment" in out
    assert "ai_app" in out and "proj_a" not in out


def test_scan_hides_environments_deleted_since_the_scan(scanned):
    home, ws = scanned
    shutil.rmtree(ws / "proj_b")
    out = run(home, "scan", str(ws)).stdout
    assert "Loaded 2 environments" in out and "1 no longer exist" in out
    assert "proj_b" not in out.split("\n", 1)[1]


def test_scan_of_a_folder_that_does_not_exist_fails(home, tmp_path):
    result = run(home, "scan", str(tmp_path / "nope"))
    assert result.returncode != 0
    assert not (home / "env.json").exists()


def test_scan_of_a_file_fails_and_saves_nothing(home, tmp_path):
    f = tmp_path / "file.txt"
    f.write_text("x")
    result = run(home, "scan", str(f))
    assert result.returncode != 0
    assert not (home / "env.json").exists()


def test_scan_of_an_empty_folder_reports_none(home, tmp_path):
    (tmp_path / "empty").mkdir()
    result = run(home, "scan", str(tmp_path / "empty"))
    assert "No virtual environments found." in result.stdout
    assert saved(home)["envs"] == []


def test_scan_of_a_wider_folder_rescans_instead_of_reusing_a_narrow_scan(home, ws):
    run(home, "scan", str(ws / "conda"))
    out = run(home, "scan", str(ws)).stdout
    assert "Scanned" in out
    assert names(home) == ["ai_app", "proj_a/.venv", "proj_b/.venv"]


def test_list_shows_the_saved_environments(scanned):
    home, _ = scanned
    out = run(home, "list").stdout
    for text in ["ai_app", "proj_a/.venv", "proj_b/.venv", "conda", "uv", "venv", "3.10.20", "3.12.1"]:
        assert text in out


def test_list_without_a_saved_scan(home):
    result = run(home, "list")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "No saved scan yet" in result.stderr


def test_show_prints_one_environment(scanned):
    home, _ = scanned
    out = run(home, "show", "ai_app").stdout
    assert "zlib" in out and "1.2.13" in out and "numpy" in out
    assert "pandas" not in out and "proj_a" not in out


def test_show_requires_a_name(scanned):
    home, _ = scanned
    assert run(home, "show").returncode == 2


def test_show_rejects_the_removed_all_flag(scanned):
    home, _ = scanned
    assert run(home, "show", "--all").returncode == 2


def test_show_with_an_unknown_name_fails(scanned):
    home, _ = scanned
    result = run(home, "show", "nope")
    assert result.returncode != 0
    assert result.stdout == ""
    assert "No environment named 'nope'" in result.stderr


def test_show_with_a_name_matching_an_environment_by_path(scanned):
    home, ws = scanned
    assert "pandas" in run(home, "show", str(ws / "proj_b" / ".venv")).stdout


def test_find_lists_environments_with_the_library(scanned):
    home, _ = scanned
    out = run(home, "find", "torch").stdout
    assert "proj_a/.venv" in out and "proj_b/.venv" in out and "ai_app" not in out


def test_find_with_a_version(scanned):
    home, _ = scanned
    out = run(home, "find", "torch==2.5").stdout
    assert "proj_b/.venv" in out and "proj_a/.venv" not in out


def test_find_with_several_libraries_needs_all(scanned):
    home, _ = scanned
    out = run(home, "find", "numpy", "torch").stdout
    assert "proj_a/.venv" in out and "ai_app" not in out and "proj_b" not in out


def test_find_without_arguments_is_a_usage_error(scanned):
    home, _ = scanned
    assert run(home, "find").returncode == 2


def test_find_without_a_saved_scan(home):
    result = run(home, "find", "torch")
    assert "No saved scan yet" in result.stdout + result.stderr


def test_path_prints_only_the_folder(scanned):
    home, ws = scanned
    result = run(home, "path", "ai_app")
    assert result.returncode == 0
    assert result.stdout == f"{ws / 'conda' / 'ai_app'}\n"
    assert result.stderr == ""


@POSIX_ONLY
def test_path_can_be_used_to_change_directory(scanned):
    home, ws = scanned
    result = subprocess.run(["bash", "-c", f'cd "$({CLI} path ai_app)" && pwd'],
                            capture_output=True, encoding="utf-8", env=environment(home), timeout=120)
    assert result.stdout.strip() == str(ws / "conda" / "ai_app")


def test_path_failure_prints_nothing_on_stdout_and_exits_with_one(scanned):
    home, _ = scanned
    result = run(home, "path", "nope")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "nope" in result.stderr


@POSIX_ONLY
def test_a_failed_path_does_not_run_the_cd(scanned, tmp_path):
    home, _ = scanned
    start = tmp_path
    result = subprocess.run(["bash", "-c", f'cd "{start}" && cd "$({CLI} path nope 2>/dev/null)" ; pwd'],
                            capture_output=True, encoding="utf-8", env=environment(home), timeout=120)
    assert result.stdout.strip() == str(start)


def test_path_without_a_saved_scan(home):
    result = run(home, "path", "x")
    assert result.returncode == 1 and result.stdout == ""


def test_path_of_a_very_long_path_is_not_wrapped(home, tmp_path):
    deep = tmp_path
    for _ in range(6):
        deep = deep / ("d" * 45)
    make_venv(deep / "env")
    run(home, "scan", str(tmp_path))
    result = run(home, "path", str(deep / "env"))
    assert result.stdout == f"{deep / 'env'}\n"


def test_unknown_command_is_a_usage_error(home):
    assert run(home, "frobnicate").returncode == 2


def test_no_command_is_a_usage_error(home):
    assert run(home).returncode == 2


def test_update_with_refresh_is_rejected(scanned):
    home, ws = scanned
    assert run(home, "scan", "--update", "--refresh").returncode == 2


def test_update_without_a_saved_scan(home):
    result = run(home, "scan", "--update")
    assert result.returncode == 1
    assert "No saved scan yet" in result.stderr
    assert not (home / "env.json").exists()


def test_update_with_no_changes_says_so(scanned):
    home, _ = scanned
    result = run(home, "scan", "--update")
    assert "No changes since the saved scan." in result.stdout


def change_the_tree(ws):
    (ws / "proj_a" / ".venv" / "lib" / "python3.11" / "site-packages" / "scipy-1.0.dist-info").mkdir()
    shutil.rmtree(ws / "proj_b")
    make_venv(ws / "proj_c" / ".venv", ["rich-13.0.0"])


def test_update_shows_the_changes_and_saves_nothing_without_a_terminal(scanned):
    home, ws = scanned
    before = (home / "env.json").read_bytes()
    change_the_tree(ws)
    result = run(home, "scan", "--update")
    for text in ["New environment: proj_c/.venv", "Deleted environment: proj_b/.venv", "Changed: proj_a/.venv", "+ scipy 1.0",
                 "1 new, 1 deleted, 1 changed environments.", "Nothing was saved."]:
        assert text in result.stdout
    assert (home / "env.json").read_bytes() == before


@POSIX_ONLY
def test_update_saves_after_a_yes(scanned):
    home, ws = scanned
    change_the_tree(ws)
    result = run_with_terminal(home, "y\n", "scan", "--update")
    assert "Saved." in result.stdout
    assert names(home) == ["ai_app", "proj_a/.venv", "proj_c/.venv"]
    assert run(home, "scan", "--update").stdout.strip().endswith("No changes since the saved scan.")


@pytest.mark.parametrize("answer", ["n\n", "\n", "no\n", "maybe\n", "yy\n"])
@POSIX_ONLY
def test_update_saves_nothing_after_anything_but_a_yes(scanned, answer):
    home, ws = scanned
    before = (home / "env.json").read_bytes()
    change_the_tree(ws)
    result = run_with_terminal(home, answer, "scan", "--update")
    assert "Nothing was saved." in result.stdout
    assert (home / "env.json").read_bytes() == before


@POSIX_ONLY
def test_update_keeps_the_scanned_folder(scanned):
    home, ws = scanned
    change_the_tree(ws)
    run_with_terminal(home, "y\n", "scan", "--update")
    assert saved(home)["root"] == str(ws)


def test_update_ignores_the_path_argument(scanned, tmp_path):
    home, ws = scanned
    change_the_tree(ws)
    other = tmp_path / "other"
    other.mkdir()
    result = run(home, "scan", str(other), "--update")
    assert "Deleted environment: proj_b/.venv" in result.stdout


def test_update_when_the_scanned_folder_is_gone(scanned):
    home, ws = scanned
    shutil.rmtree(ws)
    result = run(home, "scan", "--update")
    assert result.returncode == 1
    assert "no longer exists" in result.stderr
    assert (home / "env.json").exists()


def test_update_reports_a_changed_package_version(scanned):
    home, ws = scanned
    site = ws / "proj_a" / ".venv" / "lib" / "python3.11" / "site-packages"
    shutil.rmtree(site / "numpy-1.26.4.dist-info")
    (site / "numpy-2.0.0.dist-info").mkdir()
    out = run(home, "scan", "--update").stdout
    assert "~ numpy 1.26.4 -> 2.0.0" in out


def test_register_adds_an_environment_inside_the_scanned_folder(scanned):
    home, ws = scanned
    make_venv(ws / "proj_d" / ".venv", ["rich-13.0.0"])
    result = run(home, "register", str(ws / "proj_d" / ".venv"))
    assert result.returncode == 0
    assert "Added proj_d/.venv" in result.stdout
    assert "proj_d/.venv" in names(home)
    assert len(names(home)) == 4


def test_register_twice_updates_instead_of_duplicating(scanned):
    home, ws = scanned
    make_venv(ws / "proj_d" / ".venv", ["rich-13.0.0"])
    run(home, "register", str(ws / "proj_d" / ".venv"))
    second = run(home, "register", str(ws / "proj_d" / ".venv"))
    assert "Updated proj_d/.venv" in second.stdout
    assert len(names(home)) == 4


def test_register_picks_up_new_packages(scanned):
    home, ws = scanned
    env = ws / "proj_a" / ".venv"
    (env / "lib" / "python3.11" / "site-packages" / "scipy-1.0.dist-info").mkdir()
    run(home, "register", str(env))
    assert "scipy" in run(home, "show", "proj_a/.venv").stdout


def test_register_keeps_the_scan_time_and_root(scanned):
    home, ws = scanned
    before = saved(home)
    make_venv(ws / "proj_d" / ".venv")
    run(home, "register", str(ws / "proj_d" / ".venv"))
    after = saved(home)
    assert (after["scanned_at"], after["root"]) == (before["scanned_at"], before["root"])


def test_register_leaves_the_other_environments_untouched(scanned):
    home, ws = scanned
    before = {e["path"]: e for e in saved(home)["envs"]}
    make_venv(ws / "proj_d" / ".venv")
    run(home, "register", str(ws / "proj_d" / ".venv"))
    after = {e["path"]: e for e in saved(home)["envs"]}
    for path, env in before.items():
        assert after[path] == env


def test_register_resolves_dot_dot_so_one_folder_is_one_entry(scanned):
    home, ws = scanned
    run(home, "register", str(ws / "proj_a" / ".venv" / ".." / ".venv"))
    assert len(names(home)) == 3


def test_register_accepts_a_conda_environment(scanned):
    home, ws = scanned
    make_conda(ws / "conda" / "second", ["zlib-1.2.13-h0_0"], python="3.11.2")
    result = run(home, "register", str(ws / "conda" / "second"))
    assert "Added second: conda, Python 3.11.2" in result.stdout


def test_register_refuses_a_folder_outside_the_scanned_one(scanned, tmp_path):
    home, _ = scanned
    outside = make_venv(tmp_path / "outside" / ".venv")
    before = (home / "env.json").read_bytes()
    result = run(home, "register", str(outside))
    assert "outside the scanned folder" in result.stdout
    assert result.returncode != 0
    assert (home / "env.json").read_bytes() == before


def test_register_refuses_a_folder_that_is_not_an_environment(scanned):
    home, ws = scanned
    (ws / "plain").mkdir()
    result = run(home, "register", str(ws / "plain"))
    assert "is not an environment" in result.stdout
    assert result.returncode != 0
    assert len(names(home)) == 3


def test_register_refuses_a_missing_folder(scanned):
    home, ws = scanned
    result = run(home, "register", str(ws / "nope"))
    assert "is not a folder" in result.stdout
    assert result.returncode != 0


def test_register_refuses_a_file(scanned):
    home, ws = scanned
    (ws / "file").write_text("")
    assert run(home, "register", str(ws / "file")).returncode != 0


def test_register_without_a_saved_scan(home, ws):
    result = run(home, "register", str(ws / "proj_a" / ".venv"))
    assert "No saved scan yet" in result.stdout + result.stderr
    assert result.returncode != 0
    assert not (home / "env.json").exists()


def test_register_requires_a_path(scanned):
    home, _ = scanned
    assert run(home, "register").returncode == 2


def test_register_a_sibling_folder_with_the_same_prefix_as_the_root_is_outside(home, tmp_path):
    root = tmp_path / "ws"
    make_venv(root / "a" / ".venv")
    run(home, "scan", str(root))
    sibling = make_venv(tmp_path / "ws2" / "b" / ".venv")
    result = run(home, "register", str(sibling))
    assert "outside the scanned folder" in result.stdout
    assert len(names(home)) == 1


def test_register_keeps_names_unique_when_adding_a_colliding_environment(home, tmp_path):
    root = tmp_path / "ws"
    make_venv(root / "a" / "api" / ".venv")
    run(home, "scan", str(root))
    make_venv(root / "b" / "api" / ".venv")
    run(home, "register", str(root / "b" / "api" / ".venv"))
    assert len(set(names(home))) == 2


def test_saved_file_has_the_documented_layout(scanned):
    home, ws = scanned
    data = saved(home)
    assert set(data) == {"version", "root", "scanned_at", "envs"}
    assert set(data["envs"][0]) == {"name", "path", "python_version", "type", "packages"}


def test_a_corrupt_saved_file_is_treated_as_no_saved_scan_and_rebuilt(scanned):
    home, ws = scanned
    (home / "env.json").write_text("{broken")
    assert "No saved scan yet" in run(home, "list").stderr
    assert run(home, "scan", str(ws)).returncode == 0
    assert len(names(home)) == 3


class FakeInput:
    def __init__(self, tty, answer=None):
        self.tty, self.answer = tty, answer

    def isatty(self):
        return self.tty


@pytest.mark.parametrize("answer,expected", [("y\n", True), ("YES", True), (" yes ", True), ("n", False), ("", False), ("maybe", False)])
def test_confirm_reads_the_answer(monkeypatch, answer, expected):
    from envmap.cli import confirm
    monkeypatch.setattr(sys, "stdin", FakeInput(True))
    monkeypatch.setattr("builtins.input", lambda prompt="": answer)
    assert confirm("Go on?") is expected


def test_confirm_without_a_terminal_never_asks(monkeypatch):
    from envmap.cli import confirm
    monkeypatch.setattr(sys, "stdin", FakeInput(False))
    monkeypatch.setattr("builtins.input", lambda prompt="": pytest.fail("asked"))
    assert confirm("Go on?") is False


def test_confirm_with_a_closed_input_is_a_no(monkeypatch):
    from envmap.cli import confirm
    def closed(prompt=""):
        raise EOFError
    monkeypatch.setattr(sys, "stdin", FakeInput(True))
    monkeypatch.setattr("builtins.input", closed)
    assert confirm("Go on?") is False
