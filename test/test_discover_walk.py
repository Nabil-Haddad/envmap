import os
from pathlib import Path

import pytest

from envmap.config import is_junction, is_skipped_name
from envmap.discover import discover, inspect_folder
from factories import POSIX_ONLY, make_conda, make_venv


def environments(path):
    return {Path(d): (t, v) for d, is_env, t, v, _ in discover(path) if is_env}


def visited(path):
    return {Path(d) for d, *_ in discover(path)}


def test_finds_venv_and_conda_with_types_and_versions(tmp_path):
    make_venv(tmp_path / "proj" / ".venv", cfg="version = 3.12.1\n")
    make_conda(tmp_path / "miniconda" / "envs" / "ai", python="3.10.20")
    found = environments(tmp_path)
    assert found[tmp_path / "proj" / ".venv"] == ("venv", "3.12.1")
    assert found[tmp_path / "miniconda" / "envs" / "ai"] == ("conda", "3.10.20")


def test_non_environment_folders_have_no_type_version_or_packages(tmp_path):
    (tmp_path / "plain").mkdir()
    rows = {Path(d): rest for d, *rest in discover(tmp_path)}
    assert rows[tmp_path / "plain"] == [False, None, None, None]


def test_a_folder_named_venv_without_a_marker_is_not_an_environment(tmp_path):
    (tmp_path / "venv").mkdir()
    (tmp_path / ".venv").mkdir()
    assert environments(tmp_path) == {}


def test_the_walk_does_not_enter_a_venv(tmp_path):
    env = make_venv(tmp_path / "e", ["numpy-1.26.4"])
    assert not any(env / "lib" in p.parents or p == env / "lib" for p in visited(tmp_path))


def test_a_venv_inside_a_venv_is_not_reported(tmp_path):
    outer = make_venv(tmp_path / "outer")
    make_venv(outer / "inner")
    assert list(environments(tmp_path)) == [outer]


def test_conda_base_reports_itself_and_the_environments_in_envs(tmp_path):
    base = make_conda(tmp_path / "miniconda")
    make_conda(base / "envs" / "one")
    make_conda(base / "envs" / "two")
    assert set(environments(tmp_path)) == {base, base / "envs" / "one", base / "envs" / "two"}


def test_conda_base_does_not_walk_its_other_folders(tmp_path):
    base = make_conda(tmp_path / "miniconda")
    (base / "pkgs" / "cache").mkdir(parents=True)
    make_venv(base / "pkgs" / "cache" / "hidden")
    visited_paths = visited(tmp_path)
    assert base / "pkgs" not in visited_paths
    assert base / "lib" not in visited_paths


def test_a_conda_environment_under_a_plain_folder_named_envs_is_found(tmp_path):
    make_conda(tmp_path / "stuff" / "envs" / "x")
    assert tmp_path / "stuff" / "envs" / "x" in environments(tmp_path)


@pytest.mark.parametrize("skipped", [".git", "node_modules", "__pycache__", ".cache", ".npm", ".cargo", ".rustup", ".gradle", ".m2", ".mozilla", ".var", "Trash", "snap", ".docker"])
def test_skipped_folder_names_are_never_entered(tmp_path, skipped):
    make_venv(tmp_path / skipped / "deep" / ".venv")
    assert environments(tmp_path) == {}


def test_skipped_names_are_skipped_at_any_depth(tmp_path):
    make_venv(tmp_path / "a" / "b" / "node_modules" / ".venv")
    assert environments(tmp_path) == {}


def test_similar_but_not_skipped_names_are_entered(tmp_path):
    make_venv(tmp_path / "node_modules2" / ".venv")
    make_venv(tmp_path / "my.git" / ".venv")
    assert len(environments(tmp_path)) == 2


@POSIX_ONLY
def test_skip_check_is_case_sensitive_on_linux():
    assert is_skipped_name("node_modules")
    assert not is_skipped_name("Node_Modules")
    assert not is_skipped_name("src")


def test_start_folder_that_is_itself_an_environment(tmp_path):
    env = make_venv(tmp_path / "e")
    assert list(environments(env)) == [env]


def test_missing_start_folder_yields_nothing(tmp_path):
    assert list(discover(tmp_path / "nope")) == []


def test_start_folder_that_is_a_file_yields_nothing(tmp_path):
    f = tmp_path / "file"
    f.write_text("")
    assert list(discover(f)) == []


def test_pyvenv_cfg_that_is_a_folder_is_not_a_marker(tmp_path):
    (tmp_path / "e" / "pyvenv.cfg").mkdir(parents=True)
    assert environments(tmp_path) == {}


def test_conda_meta_that_is_a_file_is_not_a_marker(tmp_path):
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "conda-meta").write_text("")
    assert environments(tmp_path) == {}


def test_symlinked_folders_are_not_followed(tmp_path):
    make_venv(tmp_path / "real" / ".venv")
    (tmp_path / "link").symlink_to(tmp_path / "real", target_is_directory=True)
    assert list(environments(tmp_path)) == [tmp_path / "real" / ".venv"]


def test_symlink_loop_terminates(tmp_path):
    make_venv(tmp_path / "a" / ".venv")
    (tmp_path / "a" / "back").symlink_to(tmp_path, target_is_directory=True)
    assert len(list(discover(tmp_path))) < 50


def test_every_folder_is_yielded_once(tmp_path):
    make_venv(tmp_path / "a" / ".venv")
    (tmp_path / "b" / "c").mkdir(parents=True)
    paths = [d for d, *_ in discover(tmp_path)]
    assert len(paths) == len(set(paths))


def test_the_environment_row_carries_its_packages(tmp_path):
    make_venv(tmp_path / "e", ["numpy-1.26.4", "rich-13.0.0"])
    rows = [row for row in discover(tmp_path) if row[1]]
    assert [p["name"] for p in rows[0][4]] == ["numpy", "rich"]


@POSIX_ONLY
def test_unreadable_folder_does_not_stop_the_scan(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root ignores permissions")
    locked = tmp_path / "locked"
    locked.mkdir()
    make_venv(tmp_path / "ok" / ".venv")
    locked.chmod(0)
    try:
        assert tmp_path / "ok" / ".venv" in environments(tmp_path)
    finally:
        locked.chmod(0o755)


def test_inspect_folder_on_a_venv(tmp_path):
    env = make_venv(tmp_path, ["rich-13.0.0"], cfg="version = 3.12.0\n")
    is_env, kind, version, packages = inspect_folder(env, ["lib"], ["pyvenv.cfg"])
    assert (is_env, kind, version) == (True, "venv", "3.12.0")
    assert [p["name"] for p in packages] == ["rich"]


def test_inspect_folder_on_conda(tmp_path):
    env = make_conda(tmp_path, ["zlib-1.2.13-h0_0"])
    is_env, kind, version, packages = inspect_folder(env, ["conda-meta", "lib"], [])
    assert (is_env, kind, version) == (True, "conda", "3.10.20")
    assert "zlib" in {p["name"] for p in packages}


def test_inspect_folder_on_something_else(tmp_path):
    assert inspect_folder(tmp_path, ["src"], ["README.md"]) == (False, None, None, None)


def test_inspect_folder_prefers_pyvenv_cfg_when_both_markers_exist(tmp_path):
    make_conda(tmp_path)
    (tmp_path / "pyvenv.cfg").write_text("version = 3.11.0\n")
    assert inspect_folder(tmp_path, ["conda-meta"], ["pyvenv.cfg"])[1] == "venv"


def test_inspect_folder_does_not_look_inside_the_given_names_only(tmp_path):
    make_venv(tmp_path)
    assert inspect_folder(tmp_path, [], [])[0] is False


def test_junction_check_is_false_on_linux(tmp_path):
    assert is_junction(tmp_path) is False
