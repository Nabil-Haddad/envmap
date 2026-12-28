from pathlib import Path

from envmap.models import EnvChange, ScanChanges, build_env_list
from factories import make_env, pkg


def build(*paths, kind="venv", version="3.11.4"):
    return build_env_list([(str(p), kind, version, []) for p in paths])


def test_generic_names_get_their_parent_prepended():
    envs = build("/w/api/.venv", "/w/web/venv", "/w/x/env", "/w/y/.env")
    assert [e.name for e in envs] == ["api/.venv", "web/venv", "x/env", "y/.env"]


def test_named_environments_keep_their_own_name():
    envs = build("/home/u/miniconda/envs/ai_app", "/home/u/.venvs/ragas")
    assert [e.name for e in envs] == ["ai_app", "ragas"]


def test_fields_and_order_are_preserved():
    found = [("/a/x", "conda", "3.10.1", [pkg("n", "1")]), ("/b/y", "uv", "3.12.0", [])]
    envs = build_env_list(found)
    assert [(e.path, e.type, e.python_version, e.packages) for e in envs] == [
        (str(Path("/a/x")), "conda", "3.10.1", [pkg("n", "1")]),
        (str(Path("/b/y")), "uv", "3.12.0", []),
    ]


def test_empty_input_gives_empty_list():
    assert build_env_list([]) == []


def test_same_name_in_different_folders_gets_a_distinguishing_parent():
    envs = build("/w/a/api/.venv", "/w/b/api/.venv")
    names = [e.name for e in envs]
    assert len(set(names)) == 2


def test_same_conda_name_in_two_places_is_distinguished():
    envs = build("/a/envs/x", "/b/envs/x")
    assert len({e.name for e in envs}) == 2


def test_names_stay_unique_when_the_grandparent_is_also_equal():
    envs = build("/x/a/proj/api/.venv", "/x/b/proj/api/.venv")
    assert len({e.name for e in envs}) == 2


def test_names_stay_unique_for_three_identical_tails():
    envs = build("/p/one/same/api/.venv", "/p/two/same/api/.venv", "/p/three/same/api/.venv")
    assert len({e.name for e in envs}) == 3


def test_environment_directly_under_the_root_has_a_clean_name():
    envs = build("/.venv")
    assert not envs[0].name.startswith("/")


def test_collision_near_the_root_has_clean_unique_names():
    envs = build("/api/.venv", "/other/api/.venv")
    assert len({e.name for e in envs}) == 2
    assert not any(e.name.startswith("/") for e in envs)


def test_names_never_contain_a_leading_or_double_separator():
    envs = build("/a/b/.venv", "/c/d/.venv", "/e/f/env")
    assert all("//" not in e.name and not e.name.startswith("/") for e in envs)


def test_building_twice_gives_the_same_names():
    found = [(f"/w/{i}/api/.venv", "venv", "3.11", []) for i in range(3)]
    assert [e.name for e in build_env_list(found)] == [e.name for e in build_env_list(found)]


def test_input_order_does_not_change_the_name_of_an_environment():
    a = ("/w/a/api/.venv", "venv", "3.11", [])
    b = ("/w/b/api/.venv", "venv", "3.11", [])
    first = {e.path: e.name for e in build_env_list([a, b])}
    second = {e.path: e.name for e in build_env_list([b, a])}
    assert first == second


def test_accepts_path_objects_and_stores_strings():
    envs = build_env_list([(Path("/a/b"), "venv", "3.11", [])])
    assert envs[0].path == str(Path("/a/b"))


def test_scan_changes_without_anything_has_no_changes():
    assert ScanChanges([], [], []).has_changes is False


def test_scan_changes_with_each_kind_has_changes():
    env = make_env("e", "/e")
    change = EnvChange("e", "/e", None, None, [], [], [])
    assert ScanChanges([env], [], []).has_changes
    assert ScanChanges([], [env], []).has_changes
    assert ScanChanges([], [], [change]).has_changes
