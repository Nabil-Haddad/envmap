import copy
import time
from pathlib import Path

import pytest

from factories import make_env, make_snapshot, pkg
from inspector import (diff_scans, find_env, find_packages, package_matches, parse_spec, path_env,
                       print_env, show_env, version_matches)
from store import save_envs


@pytest.mark.parametrize("version, wanted, expected", [
    ("2.6.0+cu124", "2.6", True),
    ("2.6.0+cu124", "2.6.0", True),
    ("2.6.0+cu124", "2.6.0+cu124", True),
    ("2.60.1", "2.6", False),
    ("2.6", "2.6", True),
    ("2.6.0", "2", True),
    ("12.0", "1", False),
    ("0.1.2", "1.2", False),
    ("2.6.0+CU124", "2.6.0+cu124", True),
    ("2.6.0", " 2.6 ", True),
    ("2.6.0.post1", "2.6.0", True),
    ("2.6.0-1", "2.6", True),
    ("2.6.0rc1", "2.6.0", False),
    ("2.5.9", "2.6", False),
    ("2.6", "2.6.0", False),
    ("", "1", False),
    ("1.0", "", False),
])
def test_version_matches(version, wanted, expected):
    assert version_matches(version, wanted) is expected


def test_version_matches_never_raises_on_odd_input():
    for version in ["", "1", "1.", ".", "+", "unknown"]:
        for wanted in ["1", "1.", ".", "+", "x"]:
            version_matches(version, wanted)


@pytest.mark.parametrize("name, wanted, expected", [
    ("torch", "torch", True),
    ("torchvision", "torch", True),
    ("TORCH", "torch", True),
    ("scikit-learn", "scikit_learn", True),
    ("scikit-learn", "Scikit.Learn", True),
    ("numpy", "torch", False),
    ("pytorch-lightning", "torch", True),
])
def test_package_matches_by_name(name, wanted, expected):
    assert package_matches(pkg(name, "1.0"), wanted, None) is expected


def test_package_matches_requires_both_conditions_on_the_same_package():
    assert package_matches(pkg("torch", "2.6.0"), "torch", "2.6")
    assert not package_matches(pkg("torch", "2.5.1"), "torch", "2.6")
    assert not package_matches(pkg("numpy", "2.6.0"), "torch", "2.6")


def test_package_matches_with_only_a_version():
    assert package_matches(pkg("anything", "2.6.0"), None, "2.6")
    assert not package_matches(pkg("anything", "3.0"), None, "2.6")


def test_package_matches_with_no_conditions_matches_everything():
    assert package_matches(pkg("x", "1"), None, None)


@pytest.mark.parametrize("spec, expected", [
    ("torch", ("torch", None)),
    ("numpy==1.26", ("numpy", "1.26")),
    ("numpy==", ("numpy", None)),
    ("  numpy == 1.26 ", ("numpy", "1.26")),
    ("numpy==1.26==2", ("numpy", "1.26==2")),
])
def test_parse_spec(spec, expected):
    assert parse_spec(spec) == expected


def test_parse_spec_rejects_unsupported_operators_instead_of_searching_for_them():
    with pytest.raises(ValueError):
        parse_spec("numpy>=1.26")


def test_parse_spec_rejects_an_empty_name():
    with pytest.raises(ValueError):
        parse_spec("==1.26")


@pytest.fixture
def three(store_file):
    envs = [
        make_env("ai_app", "/c/ai_app", [pkg("torch", "2.6.0+cu124"), pkg("numpy", "1.26.4"), pkg("torchvision", "0.21.0")], type="conda"),
        make_env("api/.venv", "/w/api/.venv", [pkg("torch", "2.5.1"), pkg("pandas", "2.0.0")]),
        make_env("web/.venv", "/w/web/.venv", [pkg("flask", "3.0.0"), pkg("numpy", "2.0.0")]),
    ]
    save_envs(envs, Path("/"), store_file)
    return envs


def flat(text):
    return " ".join(text.split())


def test_find_one_library_lists_every_environment_that_has_it(three, capsys):
    find_packages(["torch"])
    out = capsys.readouterr().out
    assert "ai_app" in out and "api/.venv" in out
    assert "web/.venv" not in out
    assert "2 of 3 environments contain torch" in flat(out)


def test_find_matches_part_of_a_name_and_shows_each_match(three, capsys):
    find_packages(["torch"])
    out = capsys.readouterr().out
    assert "torchvision" in out and "2.6.0+cu124" in out and "2.5.1" in out


def test_find_with_a_version_keeps_only_that_version(three, capsys):
    find_packages(["torch==2.6"])
    out = capsys.readouterr().out
    assert "ai_app" in out and "api/.venv" not in out
    assert "1 of 3 environments contain torch==2.6" in flat(out)


def test_find_version_is_matched_by_whole_parts(three, capsys):
    find_packages(["numpy==1.2"])
    out = capsys.readouterr().out
    assert "ai_app" not in out
    assert "No environment contains numpy==1.2." in flat(out)


def test_find_with_several_libraries_requires_all_of_them(three, capsys):
    find_packages(["torch", "numpy"])
    out = capsys.readouterr().out
    assert "ai_app" in out
    assert "api/.venv" not in out and "web/.venv" not in out


def test_find_with_several_libraries_and_versions(three, capsys):
    find_packages(["numpy==2.0", "flask"])
    out = capsys.readouterr().out
    assert "web/.venv" in out and "ai_app" not in out


def test_find_does_not_mix_name_and_version_across_packages(three, capsys):
    find_packages(["numpy==2.6"])
    out = capsys.readouterr().out
    assert "ai_app" not in out
    assert "No environment contains" in out


def test_find_with_no_match_says_so_on_stdout(three, capsys):
    find_packages(["tensorflow"])
    captured = capsys.readouterr()
    assert "No environment contains tensorflow." in flat(captured.out)


def test_find_without_a_saved_scan(capsys):
    find_packages(["torch"])
    captured = capsys.readouterr()
    assert "No saved scan yet" in captured.out + captured.err


def test_find_lists_the_environment_name_once_per_group(three, capsys):
    find_packages(["torch"])
    assert capsys.readouterr().out.count("ai_app") == 1


def test_find_does_not_list_the_same_package_twice(three, capsys):
    find_packages(["torch", "torch==2.6"])
    out = capsys.readouterr().out
    assert out.count("2.6.0+cu124") == 1


def test_find_rejects_a_range_operator_with_a_message(three, capsys):
    find_packages(["numpy>=1.26"])
    captured = capsys.readouterr()
    assert "not supported" in (captured.out + captured.err).lower()


def snapshot_of(*envs):
    return make_snapshot(envs)


def test_find_env_by_exact_name_ignoring_case():
    snap = snapshot_of(make_env("ai_app", "/c/ai_app"), make_env("ragas", "/v/ragas"))
    assert find_env(snap, "AI_APP").name == "ai_app"


def test_find_env_by_path():
    snap = snapshot_of(make_env("ai_app", "/c/ai_app"), make_env("ragas", "/v/ragas"))
    assert find_env(snap, "/v/ragas").name == "ragas"


def test_find_env_by_path_with_trailing_slash():
    snap = snapshot_of(make_env("ragas", "/v/ragas"))
    assert find_env(snap, "/v/ragas/").name == "ragas"


def test_find_env_by_path_with_tilde(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    snap = snapshot_of(make_env("ragas", str(tmp_path / "v" / "ragas")))
    assert find_env(snap, "~/v/ragas").name == "ragas"


def test_find_env_unknown_name_returns_none_and_suggests_on_stderr(capsys):
    snap = snapshot_of(make_env("ai_app", "/c/ai_app"))
    assert find_env(snap, "ai_ap") is None
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "No environment named 'ai_ap'" in captured.err
    assert "Did you mean: ai_app" in captured.err


def test_find_env_unknown_without_suggestions(capsys):
    snap = snapshot_of(make_env("ai_app", "/c/ai_app"))
    assert find_env(snap, "zzz") is None
    assert "Did you mean" not in capsys.readouterr().err


def test_find_env_ambiguous_lists_the_paths_on_stderr(capsys):
    snap = snapshot_of(make_env("proj", "/a/proj"), make_env("proj", "/b/proj"))
    assert find_env(snap, "proj") is None
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "/a/proj" in captured.err and "/b/proj" in captured.err


def test_find_env_ambiguous_name_can_be_resolved_by_path():
    snap = snapshot_of(make_env("proj", "/a/proj"), make_env("proj", "/b/proj"))
    assert find_env(snap, "/b/proj").path == "/b/proj"


def test_find_env_with_an_empty_name_is_not_a_match(capsys):
    snap = snapshot_of(make_env("ai_app", "/c/ai_app"))
    assert find_env(snap, "") is None


def test_find_env_on_an_empty_scan(capsys):
    assert find_env(snapshot_of(), "x") is None


def test_path_env_prints_only_the_path(three, capsys):
    assert path_env("ai_app") is True
    captured = capsys.readouterr()
    assert captured.out == "/c/ai_app\n"
    assert captured.err == ""


def test_path_env_does_not_wrap_a_long_path(store_file, capsys):
    long_path = "/" + "/".join(["a" * 40] * 8)
    save_envs([make_env("long", long_path)], Path("/"), store_file)
    path_env("long")
    assert capsys.readouterr().out == long_path + "\n"


def test_path_env_keeps_brackets_and_spaces(store_file, capsys):
    odd = "/my files/[bold]env/.venv"
    save_envs([make_env("odd", odd)], Path("/"), store_file)
    path_env("odd")
    assert capsys.readouterr().out == odd + "\n"


def test_path_env_failure_prints_nothing_on_stdout(three, capsys):
    assert path_env("nope") is False
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "nope" in captured.err


def test_path_env_without_a_saved_scan(capsys):
    assert path_env("x") is False
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "No saved scan yet" in captured.err


def test_path_env_for_a_deleted_environment_warns_on_stderr(store_file, tmp_path, capsys):
    gone = tmp_path / "gone"
    save_envs([make_env("gone", gone)], tmp_path, store_file)
    path_env("gone")
    assert capsys.readouterr().err != ""


def test_show_env_prints_the_environment_and_its_packages(three, capsys):
    show_env("ai_app")
    out = capsys.readouterr().out
    assert "ai_app" in out and "conda" in out and "torchvision" in out and "0.21.0" in out
    assert "flask" not in out


def test_show_env_unknown_prints_nothing_on_stdout(three, capsys):
    show_env("nope")
    assert capsys.readouterr().out == ""


def test_show_env_without_a_saved_scan(capsys):
    show_env("x")
    captured = capsys.readouterr()
    assert "No saved scan yet" in captured.out + captured.err


def test_print_env_lists_every_environment(three, capsys):
    print_env()
    out = capsys.readouterr().out
    for name in ["ai_app", "api/.venv", "web/.venv", "conda"]:
        assert name in out
    assert "3 environments" in flat(out)


def test_print_env_without_a_saved_scan(capsys):
    print_env()
    assert "No saved scan yet" in capsys.readouterr().out


def envs_with(packages_by_path):
    return [make_env(Path(p).name, p, pk) for p, pk in packages_by_path.items()]


def test_identical_scans_have_no_changes():
    old = envs_with({"/a": [pkg("x", "1")], "/b": []})
    assert not diff_scans(old, copy.deepcopy(old)).has_changes


def test_two_empty_scans_have_no_changes():
    assert not diff_scans([], []).has_changes


def test_new_and_deleted_environments():
    old = envs_with({"/a": [], "/b": []})
    new = envs_with({"/b": [], "/c": []})
    changes = diff_scans(old, new)
    assert [e.path for e in changes.new_envs] == ["/c"]
    assert [e.path for e in changes.deleted_envs] == ["/a"]
    assert changes.changed_envs == []


def test_everything_new_when_the_old_scan_is_empty():
    changes = diff_scans([], envs_with({"/a": [], "/b": []}))
    assert len(changes.new_envs) == 2 and not changes.deleted_envs


def test_everything_deleted_when_the_new_scan_is_empty():
    changes = diff_scans(envs_with({"/a": [], "/b": []}), [])
    assert len(changes.deleted_envs) == 2 and not changes.new_envs


def test_package_added_removed_and_changed():
    old = envs_with({"/a": [pkg("keep", "1"), pkg("gone", "1"), pkg("up", "1.0")]})
    new = envs_with({"/a": [pkg("keep", "1"), pkg("fresh", "2"), pkg("up", "2.0")]})
    change = diff_scans(old, new).changed_envs[0]
    assert [p["name"] for p in change.added] == ["fresh"]
    assert [p["name"] for p in change.removed] == ["gone"]
    assert change.changed == [("up", "1.0", "2.0")]


def test_unchanged_environments_are_not_reported():
    old = envs_with({"/a": [pkg("x", "1")], "/b": [pkg("y", "1")]})
    new = envs_with({"/a": [pkg("x", "1")], "/b": [pkg("y", "2")]})
    assert [c.path for c in diff_scans(old, new).changed_envs] == ["/b"]


def test_python_version_change_is_reported():
    old = [make_env("a", "/a", python="3.10.1")]
    new = [make_env("a", "/a", python="3.11.0")]
    change = diff_scans(old, new).changed_envs[0]
    assert change.python_version == ("3.10.1", "3.11.0")
    assert change.type is None


def test_type_change_is_reported():
    old = [make_env("a", "/a", type="venv")]
    new = [make_env("a", "/a", type="uv")]
    assert diff_scans(old, new).changed_envs[0].type == ("venv", "uv")


def test_environments_are_matched_by_path_not_by_name():
    old = [make_env("same", "/a/same", [pkg("x", "1")])]
    new = [make_env("same", "/b/same", [pkg("x", "1")])]
    changes = diff_scans(old, new)
    assert [e.path for e in changes.new_envs] == ["/b/same"]
    assert [e.path for e in changes.deleted_envs] == ["/a/same"]


def test_a_renamed_environment_at_the_same_path_is_not_new():
    old = [make_env("old-name", "/a", [pkg("x", "1")])]
    new = [make_env("new-name", "/a", [pkg("x", "1")])]
    assert not diff_scans(old, new).new_envs


def test_the_changed_environment_carries_its_current_name():
    old = [make_env("old-name", "/a", [pkg("x", "1")])]
    new = [make_env("new-name", "/a", [pkg("x", "2")])]
    assert diff_scans(old, new).changed_envs[0].name == "new-name"


def test_results_are_sorted_for_stable_output():
    old = envs_with({"/z": [], "/m": [], "/a": []})
    new = envs_with({"/b": [pkg("q", "1"), pkg("c", "1")], "/y": [], "/d": []})
    changes = diff_scans(old, new)
    assert [e.name for e in changes.new_envs] == ["b", "d", "y"]
    assert [e.name for e in changes.deleted_envs] == ["a", "m", "z"]


def test_package_lists_are_sorted():
    old = [make_env("a", "/a", [])]
    new = [make_env("a", "/a", [pkg("zeta", "1"), pkg("alpha", "1"), pkg("mid", "1")])]
    assert [p["name"] for p in diff_scans(old, new).changed_envs[0].added] == ["alpha", "mid", "zeta"]


def test_the_inputs_are_not_modified():
    old = envs_with({"/a": [pkg("x", "1")]})
    new = envs_with({"/a": [pkg("x", "2")], "/b": []})
    old_copy, new_copy = copy.deepcopy(old), copy.deepcopy(new)
    diff_scans(old, new)
    assert old == old_copy and new == new_copy


def test_a_source_change_with_the_same_version_is_reported():
    old = [make_env("a", "/a", [pkg("x", "1.0", "conda")])]
    new = [make_env("a", "/a", [pkg("x", "1.0", "pip")])]
    assert diff_scans(old, new).has_changes


def test_diff_is_fast_on_a_large_scan():
    old = [make_env(f"e{i}", f"/e{i}", [pkg(f"p{j}", "1") for j in range(300)]) for i in range(200)]
    new = [make_env(f"e{i}", f"/e{i}", [pkg(f"p{j}", "2" if j == 0 else "1") for j in range(300)]) for i in range(200)]
    start = time.perf_counter()
    changes = diff_scans(old, new)
    assert time.perf_counter() - start < 1.0
    assert len(changes.changed_envs) == 200
