import json
from datetime import datetime
from pathlib import Path

import pytest

from envmap import config
from factories import make_env, pkg
from envmap.store import FORMAT_VERSION, load_envs, save_envs


def sample():
    return [
        make_env("a/.venv", "/w/a/.venv", [pkg("numpy", "1.26.4"), pkg("torch", "2.6.0+cu124")]),
        make_env("ai_app", "/c/ai_app", [pkg("zlib", "1.2", "conda")], type="conda", python="3.10.20"),
    ]


def test_round_trip(tmp_path):
    target = tmp_path / "env.json"
    save_envs(sample(), Path("/w"), target)
    snapshot = load_envs(target)
    assert snapshot.root == str(Path("/w"))
    assert snapshot.envs == sample()


def test_round_trip_of_an_empty_scan(tmp_path):
    target = tmp_path / "env.json"
    save_envs([], tmp_path, target)
    snapshot = load_envs(target)
    assert snapshot.envs == []
    assert snapshot.root == str(tmp_path)


def test_non_ascii_names_survive(tmp_path):
    target = tmp_path / "env.json"
    env = make_env("projét/.venv", "/w/projét/.venv", [pkg("naïve", "1.0")])
    save_envs([env], Path("/w"), target)
    assert load_envs(target).envs == [env]


def test_scan_time_defaults_to_now_in_iso_format(tmp_path):
    target = tmp_path / "env.json"
    before = datetime.now().replace(microsecond=0)
    save_envs([], tmp_path, target)
    stamp = datetime.fromisoformat(load_envs(target).scanned_at)
    assert before <= stamp <= datetime.now()


def test_scan_time_can_be_kept(tmp_path):
    target = tmp_path / "env.json"
    save_envs([], tmp_path, target, scanned_at="2020-02-02T02:02:02")
    assert load_envs(target).scanned_at == "2020-02-02T02:02:02"


def test_the_file_records_its_format_version(tmp_path):
    target = tmp_path / "env.json"
    save_envs([], tmp_path, target)
    assert json.loads(target.read_text())["version"] == FORMAT_VERSION


def test_save_creates_missing_folders(tmp_path):
    target = tmp_path / "a" / "b" / "env.json"
    save_envs([], tmp_path, target)
    assert target.exists()


def test_save_overwrites_the_previous_scan(tmp_path):
    target = tmp_path / "env.json"
    save_envs(sample(), Path("/w"), target)
    save_envs(sample()[:1], Path("/w2"), target)
    snapshot = load_envs(target)
    assert snapshot.root == str(Path("/w2"))
    assert len(snapshot.envs) == 1


def test_no_temporary_files_are_left_behind(tmp_path):
    target = tmp_path / "env.json"
    save_envs(sample(), Path("/w"), target)
    save_envs(sample(), Path("/w"), target)
    assert [p.name for p in tmp_path.iterdir()] == ["env.json"]


def test_a_failed_save_keeps_the_old_file_and_leaves_no_temporary_file(tmp_path):
    target = tmp_path / "env.json"
    save_envs(sample(), Path("/w"), target)
    before = target.read_bytes()
    broken = make_env("x", "/x", [pkg("n", object())])
    with pytest.raises(TypeError):
        save_envs([broken], Path("/w"), target)
    assert target.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["env.json"]


def test_save_works_with_a_relative_file_name(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    save_envs([], tmp_path, Path("env.json"))
    assert load_envs(Path("env.json")) is not None


def test_save_accepts_a_string_path(tmp_path):
    target = tmp_path / "env.json"
    save_envs([], tmp_path, str(target))
    assert load_envs(str(target)) is not None


def test_missing_file_is_no_saved_scan(tmp_path):
    assert load_envs(tmp_path / "nope.json") is None


def test_empty_file_is_no_saved_scan(tmp_path):
    target = tmp_path / "env.json"
    target.write_text("")
    assert load_envs(target) is None


def test_truncated_file_is_no_saved_scan(tmp_path):
    target = tmp_path / "env.json"
    save_envs(sample(), Path("/w"), target)
    target.write_text(target.read_text()[:60])
    assert load_envs(target) is None


@pytest.mark.parametrize("content", ["[]", "{}", "null", "42", '"text"', "[1, 2]"])
def test_unexpected_json_is_no_saved_scan(tmp_path, content):
    target = tmp_path / "env.json"
    target.write_text(content)
    assert load_envs(target) is None


def test_old_format_version_is_ignored(tmp_path):
    target = tmp_path / "env.json"
    target.write_text(json.dumps({"version": FORMAT_VERSION - 1, "root": "/w", "scanned_at": "x", "envs": []}))
    assert load_envs(target) is None


def test_newer_format_version_is_ignored(tmp_path):
    target = tmp_path / "env.json"
    target.write_text(json.dumps({"version": FORMAT_VERSION + 1, "root": "/w", "scanned_at": "x", "envs": []}))
    assert load_envs(target) is None


def test_old_list_style_file_is_ignored(tmp_path):
    target = tmp_path / "env.json"
    target.write_text(json.dumps(["/a/.venv", "/b/.venv"]))
    assert load_envs(target) is None


@pytest.mark.parametrize("missing", ["root", "scanned_at", "envs"])
def test_missing_top_level_key_is_no_saved_scan(tmp_path, missing):
    data = {"version": FORMAT_VERSION, "root": "/w", "scanned_at": "x", "envs": []}
    del data[missing]
    target = tmp_path / "env.json"
    target.write_text(json.dumps(data))
    assert load_envs(target) is None


def test_envs_set_to_null_is_no_saved_scan(tmp_path):
    target = tmp_path / "env.json"
    target.write_text(json.dumps({"version": FORMAT_VERSION, "root": "/w", "scanned_at": "x", "envs": None}))
    assert load_envs(target) is None


def test_environment_entry_missing_a_field_is_no_saved_scan(tmp_path):
    target = tmp_path / "env.json"
    entry = {"name": "a", "path": "/a", "python_version": "3", "type": "venv"}
    target.write_text(json.dumps({"version": FORMAT_VERSION, "root": "/w", "scanned_at": "x", "envs": [entry]}))
    assert load_envs(target) is None


def test_environment_entry_with_an_unknown_field_is_no_saved_scan(tmp_path):
    target = tmp_path / "env.json"
    entry = {"name": "a", "path": "/a", "python_version": "3", "type": "venv", "packages": [], "extra": 1}
    target.write_text(json.dumps({"version": FORMAT_VERSION, "root": "/w", "scanned_at": "x", "envs": [entry]}))
    assert load_envs(target) is None


def test_environment_entry_that_is_not_an_object_is_no_saved_scan(tmp_path):
    target = tmp_path / "env.json"
    target.write_text(json.dumps({"version": FORMAT_VERSION, "root": "/w", "scanned_at": "x", "envs": ["oops"]}))
    assert load_envs(target) is None


def test_file_that_is_a_folder_is_no_saved_scan(tmp_path):
    assert load_envs(tmp_path) is None


def test_binary_garbage_is_no_saved_scan(tmp_path):
    target = tmp_path / "env.json"
    target.write_bytes(b"\xff\xfe\x00garbage\x80")
    assert load_envs(target) is None


def test_data_dir_honours_envmap_home(monkeypatch, tmp_path):
    monkeypatch.setenv("ENVMAP_HOME", str(tmp_path))
    assert config.data_dir() == tmp_path


def test_data_dir_on_linux_follows_xdg(monkeypatch, tmp_path):
    monkeypatch.delenv("ENVMAP_HOME")
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert config.data_dir() == tmp_path / "envmap"


def test_data_dir_on_linux_defaults_under_home(monkeypatch):
    monkeypatch.delenv("ENVMAP_HOME")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setattr("sys.platform", "linux")
    assert config.data_dir() == config.home_dir / ".local" / "share" / "envmap"


def test_data_dir_on_windows_uses_local_app_data(monkeypatch, tmp_path):
    monkeypatch.delenv("ENVMAP_HOME")
    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert config.data_dir() == tmp_path / "envmap"


def test_data_dir_on_windows_without_local_app_data(monkeypatch):
    monkeypatch.delenv("ENVMAP_HOME")
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr("sys.platform", "win32")
    assert config.data_dir() == config.home_dir / "AppData" / "Local" / "envmap"


def test_data_dir_on_macos(monkeypatch):
    monkeypatch.delenv("ENVMAP_HOME")
    monkeypatch.setattr("sys.platform", "darwin")
    assert config.data_dir() == config.home_dir / "Library" / "Application Support" / "envmap"
