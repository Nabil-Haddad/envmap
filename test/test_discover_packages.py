import os

import pytest

from envmap.discover import (find_site_packages, installer_of, list_dist_info, list_egg_info, normalize_name,
                      read_conda_packages, read_venv_packages, version_key)
from factories import POSIX_ONLY, as_dict, make_conda, make_venv


@pytest.mark.parametrize("raw, expected", [
    ("Scikit_Learn", "scikit-learn"),
    ("zope.interface", "zope-interface"),
    ("a__b..c--d", "a-b-c-d"),
    ("a-_.b", "a-b"),
    ("Pillow", "pillow"),
    ("PyYAML", "pyyaml"),
    ("already-normal", "already-normal"),
    ("", ""),
])
def test_normalize_name(raw, expected):
    assert normalize_name(raw) == expected


def test_normalize_name_is_idempotent():
    once = normalize_name("Foo_Bar.Baz")
    assert normalize_name(once) == once


@pytest.mark.parametrize("low, high", [
    ("2.9.0", "2.19.1"),
    ("2.19.1", "2.20.0"),
    ("9.0", "10.0"),
    ("1.26.4", "1.26.10"),
    ("1.0", "1.0.1"),
])
def test_version_key_orders_numerically(low, high):
    assert version_key(low) < version_key(high)


def test_prerelease_is_older_than_the_release():
    assert version_key("2.0.0rc1") < version_key("2.0.0")


def test_dev_release_is_older_than_the_release():
    assert version_key("2.0.0.dev3") < version_key("2.0.0")


def test_equal_versions_have_equal_keys():
    assert version_key("1.2.3") == version_key("1.2.3")


def test_version_key_of_text_without_numbers_ranks_below_any_version():
    assert version_key("unknown") < version_key("0.0.1")


def test_version_key_ignores_the_local_label_when_ranking_releases():
    assert version_key("2.6.0+cu124") >= version_key("2.5.9")


def test_find_site_packages_on_linux_layout(tmp_path):
    env = make_venv(tmp_path / "e")
    assert find_site_packages(env) == env / "lib" / "python3.11" / "site-packages"


def test_find_site_packages_on_windows_layout(tmp_path):
    site = tmp_path / "Lib" / "site-packages"
    site.mkdir(parents=True)
    assert find_site_packages(tmp_path) == site


def test_find_site_packages_missing(tmp_path):
    assert find_site_packages(tmp_path) is None


def test_find_site_packages_ignores_a_file_with_that_name(tmp_path):
    (tmp_path / "Lib").mkdir()
    (tmp_path / "Lib" / "site-packages").write_text("")
    assert find_site_packages(tmp_path) is None


def test_list_dist_info_keeps_only_dist_info_folders(tmp_path):
    site = tmp_path
    for name in ["numpy-1.26.4.dist-info", "numpy", "numpy.libs", "__pycache__", "distutils-precedence.pth", "foo-1.0.egg-info"]:
        if name.endswith(".pth"):
            (site / name).write_text("")
        else:
            (site / name).mkdir()
    assert [item[2] for item in list_dist_info(site)] == ["numpy-1.26.4.dist-info"]


def test_list_dist_info_splits_on_the_last_dash_and_normalises(tmp_path):
    (tmp_path / "Scikit_Learn-1.3.0.dist-info").mkdir()
    (tmp_path / "python_dateutil-2.9.0.post0.dist-info").mkdir()
    assert sorted((n, v) for n, v, _ in list_dist_info(tmp_path)) == [("python-dateutil", "2.9.0.post0"), ("scikit-learn", "1.3.0")]


def test_list_dist_info_skips_folders_without_a_version_part(tmp_path):
    (tmp_path / "broken.dist-info").mkdir()
    assert list_dist_info(tmp_path) == []


def test_list_dist_info_on_a_missing_folder(tmp_path):
    assert list_dist_info(tmp_path / "nope") == []


def test_list_dist_info_on_a_file(tmp_path):
    f = tmp_path / "file"
    f.write_text("")
    assert list_dist_info(f) == []


def test_venv_packages_are_sorted_and_labelled_pip(tmp_path):
    env = make_venv(tmp_path, ["zeta-1.0", "alpha-2.0", "Mid_Pkg-3.0"])
    assert read_venv_packages(env) == [
        {"name": "alpha", "version": "2.0", "source": "pip"},
        {"name": "mid-pkg", "version": "3.0", "source": "pip"},
        {"name": "zeta", "version": "1.0", "source": "pip"},
    ]


def test_venv_without_site_packages_has_no_packages(tmp_path):
    (tmp_path / "pyvenv.cfg").write_text("version = 3.11\n")
    assert read_venv_packages(tmp_path) == []


def test_venv_duplicate_keeps_the_highest_numeric_version(tmp_path):
    env = make_venv(tmp_path, ["numpy-1.9.0", "numpy-1.10.0"])
    assert as_dict(read_venv_packages(env)) == {"numpy": ("1.10.0", "pip")}


def test_venv_duplicate_with_differently_spelled_names_is_one_package(tmp_path):
    env = make_venv(tmp_path, ["My_Pkg-1.0", "my-pkg-2.0"])
    assert as_dict(read_venv_packages(env)) == {"my-pkg": ("2.0", "pip")}


def test_venv_duplicate_prefers_the_release_over_a_stale_prerelease(tmp_path):
    env = make_venv(tmp_path, ["tool-2.0.0rc1", "tool-2.0.0"])
    assert as_dict(read_venv_packages(env)) == {"tool": ("2.0.0", "pip")}


def test_venv_with_windows_layout(tmp_path):
    site = tmp_path / "Lib" / "site-packages"
    (site / "rich-13.0.0.dist-info").mkdir(parents=True)
    assert as_dict(read_venv_packages(tmp_path)) == {"rich": ("13.0.0", "pip")}


def test_installer_conda(tmp_path):
    (tmp_path / "INSTALLER").write_text("conda\n")
    assert installer_of(tmp_path) == "conda"


@pytest.mark.parametrize("content", ["pip\n", "", "Conda\n", "conda-forge\n", "poetry\n"])
def test_installer_other_values_are_pip(tmp_path, content):
    (tmp_path / "INSTALLER").write_text(content)
    assert installer_of(tmp_path) == "pip"


def test_installer_uv(tmp_path):
    (tmp_path / "INSTALLER").write_text("uv")
    assert installer_of(tmp_path) == "uv"


def test_installer_that_is_not_text_is_pip(tmp_path):
    (tmp_path / "INSTALLER").write_bytes(b"\xff\xfe\x00")
    assert installer_of(tmp_path) == "pip"


def test_installer_missing_is_pip(tmp_path):
    assert installer_of(tmp_path) == "pip"


def test_conda_records_are_split_from_the_right(tmp_path):
    env = make_conda(tmp_path, ["python-dateutil-2.9.0.post0-pyhe01879c_2", "numpy-1.26.4-py310_0", "_libgcc_mutex-0.1-conda_forge"])
    result = as_dict(read_conda_packages(env))
    assert result["python-dateutil"] == ("2.9.0.post0", "conda")
    assert result["numpy"] == ("1.26.4", "conda")
    assert result["_libgcc_mutex"] == ("0.1", "conda")


def test_conda_history_and_non_json_files_are_ignored(tmp_path):
    env = make_conda(tmp_path, ["numpy-1.26.4-py310_0"])
    (env / "conda-meta" / "notes.txt").write_text("")
    (env / "conda-meta" / "README").write_text("")
    assert sorted(as_dict(read_conda_packages(env))) == ["numpy", "python"]


def test_conda_malformed_record_names_are_skipped(tmp_path):
    env = make_conda(tmp_path, ["nodashes", "one-dash"], python=None)
    assert read_conda_packages(env) == []


def test_conda_packages_are_sorted_by_name(tmp_path):
    env = make_conda(tmp_path, ["zlib-1.2-h0_0", "abc-1.0-h0_0", "mid-2.0-h0_0"], python=None)
    names = [p["name"] for p in read_conda_packages(env)]
    assert names == sorted(names)


def test_conda_without_conda_meta_has_no_packages(tmp_path):
    assert read_conda_packages(tmp_path) == []


def test_conda_with_empty_conda_meta_has_no_packages(tmp_path):
    (tmp_path / "conda-meta").mkdir()
    assert read_conda_packages(tmp_path) == []


def test_conda_without_site_packages_still_lists_records(tmp_path):
    meta = tmp_path / "conda-meta"
    meta.mkdir()
    (meta / "zlib-1.2.13-h0_0.json").write_text("{}")
    assert as_dict(read_conda_packages(tmp_path)) == {"zlib": ("1.2.13", "conda")}


def test_pip_only_package_is_added_with_source_pip(tmp_path):
    env = make_conda(tmp_path, ["numpy-1.26.4-py310_0"], dist_infos=[("requests-2.31.0", "pip", True)])
    assert as_dict(read_conda_packages(env))["requests"] == ("2.31.0", "pip")


def test_uv_installed_package_in_conda_is_labelled_uv(tmp_path):
    env = make_conda(tmp_path, dist_infos=[("httpx-0.27.0", "uv", True)])
    assert as_dict(read_conda_packages(env))["httpx"] == ("0.27.0", "uv")


def venv_with_installers(root, entries):
    env = make_venv(root)
    site = next((env / "lib").glob("python3*/site-packages"))
    for folder, installer in entries:
        info = site / f"{folder}.dist-info"
        info.mkdir()
        if installer is not None:
            (info / "INSTALLER").write_text(installer)
    return env, site


def test_venv_packages_carry_the_tool_that_installed_them(tmp_path):
    env, _ = venv_with_installers(tmp_path / "v", [("httpx-0.27.0", "uv"), ("rich-13.0.0", "pip\n"), ("old-1.0", None)])
    assert as_dict(read_venv_packages(env)) == {"httpx": ("0.27.0", "uv"), "rich": ("13.0.0", "pip"), "old": ("1.0", "pip")}


def test_venv_duplicate_keeps_the_source_of_the_winning_version(tmp_path):
    env, _ = venv_with_installers(tmp_path / "v", [("httpx-0.26.0", "pip\n"), ("httpx-0.27.0", "uv")])
    assert as_dict(read_venv_packages(env)) == {"httpx": ("0.27.0", "uv")}


@pytest.mark.parametrize("entry,expected", [
    ("munkres-1.1.4-py3.9.egg-info", ("munkres", "1.1.4")),
    ("PyQt5_sip-12.17.0-py3.10.egg-info", ("pyqt5-sip", "12.17.0")),
    ("six-1.16.0.egg-info", ("six", "1.16.0")),
    ("foo_2fa-1.0-py3.8.egg-info", ("foo-2fa", "1.0")),
])
def test_egg_info_names_and_versions(tmp_path, entry, expected):
    (tmp_path / entry).mkdir()
    assert list_egg_info(tmp_path) == [expected]


@pytest.mark.parametrize("entry", ["mypkg.egg-info", "egg-info", "-1.0.egg-info", "pkg-1.0.dist-info", "pkg-abc.egg-info"])
def test_egg_info_entries_without_a_version_are_ignored(tmp_path, entry):
    (tmp_path / entry).mkdir()
    assert list_egg_info(tmp_path) == []


def test_egg_info_may_be_a_file(tmp_path):
    (tmp_path / "munkres-1.1.4-py3.9.egg-info").write_text("Metadata-Version: 1.1\n")
    assert list_egg_info(tmp_path) == [("munkres", "1.1.4")]


def test_egg_info_highest_version_wins(tmp_path):
    (tmp_path / "pkg-1.0-py3.9.egg-info").mkdir()
    (tmp_path / "pkg-2.0-py3.9.egg-info").mkdir()
    assert list_egg_info(tmp_path) == [("pkg", "2.0")]


def test_egg_info_in_a_missing_folder(tmp_path):
    assert list_egg_info(tmp_path / "gone") == []


def test_venv_lists_a_package_that_only_has_an_egg_info(tmp_path):
    env, site = venv_with_installers(tmp_path / "v", [("rich-13.0.0", "pip")])
    (site / "legacy-0.9-py3.11.egg-info").mkdir()
    assert as_dict(read_venv_packages(env)) == {"legacy": ("0.9", "pip"), "rich": ("13.0.0", "pip")}


def test_venv_dist_info_beats_an_egg_info_of_the_same_name(tmp_path):
    env, site = venv_with_installers(tmp_path / "v", [("rich-13.0.0", "uv")])
    (site / "rich-12.0.0-py3.11.egg-info").mkdir()
    assert as_dict(read_venv_packages(env)) == {"rich": ("13.0.0", "uv")}


def test_conda_lists_an_egg_info_the_record_does_not_know(tmp_path):
    env = make_conda(tmp_path, ["zlib-1.2.13-h0_0"], python=None)
    (next((env / "lib").glob("python3*/site-packages")) / "legacy-0.9-py3.10.egg-info").mkdir()
    assert as_dict(read_conda_packages(env)) == {"zlib": ("1.2.13", "conda"), "legacy": ("0.9", "pip")}


def test_conda_record_beats_its_own_egg_info(tmp_path):
    env = make_conda(tmp_path, ["pyqt5-sip-12.17.0-py310_0"], python=None)
    (next((env / "lib").glob("python3*/site-packages")) / "PyQt5_sip-12.17.0-py3.10.egg-info").mkdir()
    assert as_dict(read_conda_packages(env)) == {"pyqt5-sip": ("12.17.0", "conda")}


def test_conda_dist_info_beats_an_egg_info(tmp_path):
    env = make_conda(tmp_path, dist_infos=[("rich-13.0.0", "uv", True)], python=None)
    (next((env / "lib").glob("python3*/site-packages")) / "rich-12.0.0-py3.10.egg-info").mkdir()
    assert as_dict(read_conda_packages(env)) == {"rich": ("13.0.0", "uv")}


def test_conda_installed_dist_info_without_a_record_is_labelled_conda(tmp_path):
    env = make_conda(tmp_path, dist_infos=[("PyQt5-5.15.9", "conda", True)])
    assert as_dict(read_conda_packages(env))["pyqt5"] == ("5.15.9", "conda")


def test_conda_record_stands_when_its_own_dist_info_has_another_version(tmp_path):
    env = make_conda(tmp_path, ["pdfminer.six-20251230-pyhd8ed1ab_0"], dist_infos=[("pdfminer.six-0.0.0", "conda", True)])
    assert as_dict(read_conda_packages(env))["pdfminer.six"] == ("20251230", "conda")


def test_conda_record_stands_against_a_stale_higher_pip_copy(tmp_path):
    env = make_conda(tmp_path, ["pillow-10.0.1-py310_0"], dist_infos=[("pillow-10.0.1", "conda", True), ("pillow-11.3.0", "pip", True)])
    assert as_dict(read_conda_packages(env))["pillow"] == ("10.0.1", "conda")


def test_pip_upgrade_replaces_the_conda_record_when_conda_copy_is_gone(tmp_path):
    env = make_conda(tmp_path, ["tensorflow-2.19.1-py310_0"], dist_infos=[("tensorflow-2.19.1", None, False), ("tensorflow-2.20.0", "pip", True)])
    assert as_dict(read_conda_packages(env))["tensorflow"] == ("2.20.0", "pip")


def test_pip_package_with_conda_record_and_no_conda_dist_info(tmp_path):
    env = make_conda(tmp_path, ["torch-2.5.1-py310_0"], dist_infos=[("torch-2.6.0", "pip", True)])
    assert as_dict(read_conda_packages(env))["torch"] == ("2.6.0", "pip")


def test_old_environment_without_installer_but_complete_metadata_keeps_conda(tmp_path):
    env = make_conda(tmp_path, ["six-1.16.0-pyh_0"], dist_infos=[("six-1.16.0", None, True)])
    assert as_dict(read_conda_packages(env))["six"] == ("1.16.0", "conda")


def test_conda_and_dist_info_with_differently_spelled_names_are_one_package(tmp_path):
    env = make_conda(tmp_path, ["python-dateutil-2.9.0-py_0"], dist_infos=[("python_dateutil-2.9.0", "conda", True)])
    matches = [p for p in read_conda_packages(env) if normalize_name(p["name"]) == "python-dateutil"]
    assert len(matches) == 1


def test_every_package_has_the_three_fields(tmp_path):
    env = make_conda(tmp_path, ["numpy-1.26.4-py310_0"], dist_infos=[("requests-2.31.0", "pip", True)])
    for package in read_conda_packages(env):
        assert set(package) == {"name", "version", "source"}
        assert package["source"] in {"conda", "pip"}


@POSIX_ONLY
def test_unreadable_conda_meta_does_not_raise(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root ignores permissions")
    env = make_conda(tmp_path, ["numpy-1.26.4-py310_0"])
    (env / "conda-meta").chmod(0)
    try:
        assert read_conda_packages(env) == []
    finally:
        (env / "conda-meta").chmod(0o755)
