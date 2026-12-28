import json

import pytest

from envmap.discover import read_conda_version, read_venv_version


def write_cfg(tmp_path, text):
    (tmp_path / "pyvenv.cfg").write_text(text)
    return tmp_path


def test_plain_venv_reports_version_and_venv(tmp_path):
    env = write_cfg(tmp_path, "home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.13.5\n")
    assert read_venv_version(env) == ("3.13.5", "venv")


def test_uv_environment_is_recognised_by_its_key(tmp_path):
    env = write_cfg(tmp_path, "home = /usr/bin\nimplementation = CPython\nuv = 0.4.18\nversion_info = 3.12.1\n")
    assert read_venv_version(env) == ("3.12.1", "uv")


def test_virtualenv_environment_is_recognised_by_its_key(tmp_path):
    env = write_cfg(tmp_path, "home = /usr/bin\nvirtualenv = 20.26.0\nversion_info = 3.11.4\n")
    assert read_venv_version(env) == ("3.11.4", "virtualenv")


def test_virtualenv_version_info_has_only_the_release_numbers(tmp_path):
    env = write_cfg(tmp_path, "virtualenv = 20.26.0\nversion_info = 3.11.4.final.0\n")
    assert read_venv_version(env)[0] == "3.11.4"


def test_version_wins_over_version_info(tmp_path):
    env = write_cfg(tmp_path, "version_info = 3.9.0\nversion = 3.10.1\n")
    assert read_venv_version(env)[0] == "3.10.1"


def test_empty_version_value_is_unknown(tmp_path):
    env = write_cfg(tmp_path, "home = /usr/bin\nversion =\n")
    assert read_venv_version(env) == ("Unknown", "venv")


def test_missing_cfg_is_unknown_venv(tmp_path):
    assert read_venv_version(tmp_path) == ("Unknown", "venv")


def test_empty_cfg_is_unknown_venv(tmp_path):
    env = write_cfg(tmp_path, "")
    assert read_venv_version(env) == ("Unknown", "venv")


def test_equals_sign_inside_a_value_does_not_break_parsing(tmp_path):
    env = write_cfg(tmp_path, "command = /usr/bin/python -m venv --prompt=x /e\nversion = 3.9.1\n")
    assert read_venv_version(env) == ("3.9.1", "venv")


def test_a_path_containing_uv_does_not_make_it_a_uv_environment(tmp_path):
    env = write_cfg(tmp_path, "home = /opt/uv/bin\nversion = 3.11.0\n")
    assert read_venv_version(env)[1] == "venv"


def test_windows_line_endings(tmp_path):
    (tmp_path / "pyvenv.cfg").write_bytes(b"home = C:\\Python\r\nuv = 0.4.0\r\nversion_info = 3.12.2\r\n")
    assert read_venv_version(tmp_path) == ("3.12.2", "uv")


def test_cfg_with_undecodable_bytes_still_gives_a_version(tmp_path):
    (tmp_path / "pyvenv.cfg").write_bytes(b"home = /caf\xe9\nversion = 3.8.2\n")
    assert read_venv_version(tmp_path) == ("3.8.2", "venv")


def test_keys_are_case_sensitive_not_substrings(tmp_path):
    env = write_cfg(tmp_path, "my-uv-tool = 1\nversion = 3.7.1\n")
    assert read_venv_version(env)[1] == "venv"


def conda_env(tmp_path, files):
    meta = tmp_path / "conda-meta"
    meta.mkdir()
    for name, content in files.items():
        (meta / name).write_text(content)
    return tmp_path


def test_conda_version_comes_from_the_python_record(tmp_path):
    env = conda_env(tmp_path, {"python-3.10.20-h741d88c_0.json": json.dumps({"version": "3.10.20"})})
    assert read_conda_version(env) == "3.10.20"


def test_python_dateutil_is_not_taken_for_python(tmp_path):
    env = conda_env(tmp_path, {
        "python-dateutil-2.9.0-pyhd8ed1ab_0.json": json.dumps({"version": "2.9.0"}),
        "python-3.11.5-h0_0.json": json.dumps({"version": "3.11.5"}),
    })
    assert read_conda_version(env) == "3.11.5"


@pytest.mark.parametrize("other", ["python-flatbuffers-24.3-py_0.json", "python_abi-3.10-2_cp310.json", "python-dateutil-2.9.0-py_0.json"])
def test_other_python_named_records_are_ignored(tmp_path, other):
    env = conda_env(tmp_path, {other: json.dumps({"version": "9.9.9"})})
    assert read_conda_version(env) == "Unknown"


def test_conda_without_python_is_unknown(tmp_path):
    env = conda_env(tmp_path, {"numpy-1.26.4-py_0.json": "{}"})
    assert read_conda_version(env) == "Unknown"


def test_conda_without_conda_meta_is_unknown(tmp_path):
    assert read_conda_version(tmp_path) == "Unknown"


def test_conda_python_record_that_is_not_json_is_unknown(tmp_path):
    env = conda_env(tmp_path, {"python-3.10.20-h0_0.json": "{not json"})
    assert read_conda_version(env) == "Unknown"


def test_conda_python_record_without_version_is_unknown(tmp_path):
    env = conda_env(tmp_path, {"python-3.10.20-h0_0.json": "{}"})
    assert read_conda_version(env) == "Unknown"


def test_conda_python_record_that_is_a_json_list_is_unknown(tmp_path):
    env = conda_env(tmp_path, {"python-3.10.20-h0_0.json": "[]"})
    assert read_conda_version(env) == "Unknown"


def test_a_broken_python_record_does_not_hide_a_good_one(tmp_path):
    env = conda_env(tmp_path, {
        "python-3.9.1-h0_0.json": "{broken",
        "python-3.10.2-h0_0.json": json.dumps({"version": "3.10.2"}),
    })
    assert read_conda_version(env) == "3.10.2"


def test_python_record_must_end_in_json(tmp_path):
    env = conda_env(tmp_path, {"python-3.10.20-h0_0.json.bak": json.dumps({"version": "3.10.20"})})
    assert read_conda_version(env) == "Unknown"


REAL_VIRTUALENV_CFG = """home = /usr/bin
implementation = CPython
python-version = 3.10
version_info = 3.10.20.final.0
version = 3.10.20
executable = /usr/bin/python3.10
command = /usr/bin/python3 -m virtualenv /work/env
virtualenv = 21.19.0
include-system-site-packages = false
base-prefix = /usr
base-exec-prefix = /usr
base-executable = /usr/bin/python3.10
"""


def test_pyvenv_cfg_written_by_virtualenv_itself(tmp_path):
    env = write_cfg(tmp_path, REAL_VIRTUALENV_CFG)
    assert read_venv_version(env) == ("3.10.20", "virtualenv")


def test_virtualenv_cfg_with_only_version_info(tmp_path):
    env = write_cfg(tmp_path, REAL_VIRTUALENV_CFG.replace("version = 3.10.20\n", ""))
    assert read_venv_version(env) == ("3.10.20", "virtualenv")
