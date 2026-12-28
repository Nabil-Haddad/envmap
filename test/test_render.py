from pathlib import Path

import pytest

from factories import make_env, pkg
from envmap.models import EnvChange, ScanChanges
from envmap.render import (plural, print_changes, print_env_details, print_matches, print_results, print_table,
                    show_scan_progress)


def flat(text):
    return " ".join(text.split())


def test_env_details_show_the_facts_and_every_package(capsys):
    env = make_env("ai_app", "/c/ai_app", [pkg("numpy", "1.26.4", "conda"), pkg("torch", "2.6.0", "pip")], type="conda", python="3.10.20")
    print_env_details(env)
    out = capsys.readouterr().out
    for text in ["ai_app", "conda", "3.10.20", "/c/ai_app", "numpy", "1.26.4", "torch", "2.6.0"]:
        assert text in out
    assert "2 packages (1 conda, 1 pip)" in flat(out)


def test_env_details_with_a_single_package_use_the_singular(capsys):
    print_env_details(make_env("a", "/a", [pkg("only", "1.0")]))
    out = flat(capsys.readouterr().out)
    assert "1 package " in out or "1 package(" in out
    assert "1 packages" not in out


def test_env_details_without_packages_say_so(capsys):
    print_env_details(make_env("a", "/a", []))
    assert "No installed packages were found." in capsys.readouterr().out


def test_markup_looking_text_is_printed_as_it_is(capsys):
    env = make_env("[red]weird[/red]", "/[bold]x", [pkg("[blue]lib", "[1]")])
    print_env_details(env)
    out = capsys.readouterr().out
    assert "[red]weird[/red]" in out and "[bold]x" in out and "[blue]lib" in out and "[1]" in out


def test_table_lists_name_type_version_count_and_path(capsys):
    envs = [make_env("a", "/w/a", [pkg("x", "1"), pkg("y", "1")], type="uv", python="3.12.1")]
    print_table(envs, "caption text")
    out = capsys.readouterr().out
    for text in ["a", "uv", "3.12.1", "2", "/w/a", "caption text"]:
        assert text in out


def test_table_of_nothing_still_prints_its_caption(capsys):
    print_table([], "0 environments")
    assert "0 environments" in capsys.readouterr().out


def test_matches_group_by_environment_and_write_each_name_once(capsys):
    found = [
        (make_env("one", "/1"), [pkg("torch", "2.6.0"), pkg("torchvision", "0.21.0")]),
        (make_env("two", "/2"), [pkg("torch", "2.5.1")]),
    ]
    print_matches(found, "2 of 5 environments contain torch")
    out = capsys.readouterr().out
    assert out.count("one") == 1 and out.count("two") == 1
    for text in ["torchvision", "0.21.0", "2.5.1", "2 of 5 environments contain torch"]:
        assert text in out


def test_changes_print_signs_names_and_a_summary(capsys):
    changes = ScanChanges(
        new_envs=[make_env("fresh", "/f", [pkg("a", "1")])],
        deleted_envs=[make_env("old", "/o")],
        changed_envs=[EnvChange("kept", "/k", ("venv", "uv"), ("3.10", "3.11"), [pkg("added", "1")], [pkg("removed", "2")], [("up", "1.0", "2.0")])],
    )
    print_changes(changes)
    out = capsys.readouterr().out
    for text in ["New environment: fresh", "Deleted environment: old", "Changed: kept", "+ added 1", "- removed 2", "~ up 1.0 -> 2.0",
                 "venv -> uv", "3.10 -> 3.11", "1 new, 1 deleted, 1 changed environments."]:
        assert text in out


def test_changes_with_markup_looking_names_are_printed_as_they_are(capsys):
    changes = ScanChanges([make_env("[red]x[/red]", "/[b]")], [], [])
    print_changes(changes)
    out = capsys.readouterr().out
    assert "[red]x[/red]" in out and "/[b]" in out


def test_results_print_header_and_paths_as_they_are(capsys):
    print_results(["/w/[x]/.venv", "/w/b"], "Scanned 5 folders [done].")
    out = capsys.readouterr().out
    assert "Scanned 5 folders [done]." in out
    assert "Found: /w/[x]/.venv" in out and "Found: /w/b" in out


def test_results_with_no_environments(capsys):
    print_results([], "Scanned 0 folders.")
    assert "No virtual environments found." in capsys.readouterr().out


def test_scan_progress_returns_environments_and_the_folder_count(tmp_path, capsys):
    rows = [
        (str(tmp_path / "a"), False, None, None, None),
        (str(tmp_path / "b"), True, "venv", "3.11.4", [pkg("x", "1")]),
        (str(tmp_path / "c"), False, None, None, None),
        (str(tmp_path / "d"), True, "conda", "3.10.1", []),
    ]
    found, scanned = show_scan_progress(iter(rows), tmp_path)
    assert scanned == 4
    assert found == [(str(tmp_path / "b"), "venv", "3.11.4", [pkg("x", "1")]), (str(tmp_path / "d"), "conda", "3.10.1", [])]


def test_scan_progress_over_nothing(tmp_path):
    assert show_scan_progress(iter([]), tmp_path) == ([], 0)


@pytest.mark.parametrize("count,expected", [(0, "0 packages"), (1, "1 package"), (2, "2 packages")])
def test_plural(count, expected):
    assert plural(count, "package", "packages") == expected


def test_plural_with_an_irregular_word():
    assert plural(1, "library", "libraries") == "1 library"
    assert plural(3, "library", "libraries") == "3 libraries"
