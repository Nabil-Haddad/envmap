import json
import os
import subprocess
import sys

import pytest

from envmap.discover import read_cuda_build
from factories import POSIX_ONLY, make_env, make_venv, pkg
from envmap.inspector import find_gpu_envs, find_gpu_libraries
from test_cli import environment, home, run, run_with_terminal

if sys.platform != "win32":
    import pty


def torch_file(env, text):
    site = next((env / "lib").glob("python3*/site-packages"))
    (site / "torch").mkdir(exist_ok=True)
    (site / "torch" / "version.py").write_text(text)


def tf_file(env, text):
    site = next((env / "lib").glob("python3*/site-packages"))
    folder = site / "tensorflow" / "python" / "platform"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "build_info.py").write_text(text)


def libs(packages, path="/x"):
    return find_gpu_libraries(make_env("e", path, packages))


@pytest.mark.parametrize("version,cuda", [("2.6.0+cu124", "12.4"), ("2.13.0+cu130", "13.0"), ("1.13.1+cu118", "11.8")])
def test_suffix_gives_cuda_version(version, cuda):
    [finding] = libs([pkg("torch", version)])
    assert finding.cuda == cuda
    assert "suffix" in finding.evidence


def test_cpu_suffix_is_never_listed_even_with_nvidia_packages():
    assert libs([pkg("torch", "2.14.0+cpu"), pkg("nvidia-cudnn-cu12", "9.1")]) == []


def test_rocm_suffix():
    [finding] = libs([pkg("torch", "2.5.0+rocm6.2")])
    assert finding.cuda == "ROCm"


def test_a_single_companion_is_not_plural():
    [finding] = libs([pkg("torch", "2.13.0"), pkg("nvidia-cudnn-cu12", "9.1")])
    assert finding.evidence == "1 CUDA package"


def test_companions_decide_without_suffix():
    [finding] = libs([pkg("torch", "2.13.0"), pkg("nvidia-cudnn-cu12", "9.1"), pkg("nvidia-nccl-cu13", "2.2")])
    assert finding.cuda == "12, 13"
    assert finding.evidence == "2 CUDA packages"


def test_conda_cuda_version_wins_over_names():
    [finding] = libs([pkg("tensorflow", "2.20.0"), pkg("cuda-version", "12.9", "conda"), pkg("nvidia-cudnn-cu12", "9")])
    assert finding.cuda == "12.9"


@pytest.mark.parametrize("name", ["cudnn", "libcublas", "nccl", "cudatoolkit", "cuda-cudart", "nvidia-nccl-cu12"])
def test_each_companion_counts(name):
    assert len(libs([pkg("torch", "2.0.0"), pkg(name, "1", "conda")])) == 1


def test_no_companion_no_disk_means_not_listed():
    assert libs([pkg("torch", "2.0.0")]) == []


def test_environment_without_a_library_is_skipped():
    assert libs([pkg("numpy", "1.26"), pkg("nvidia-cudnn-cu12", "9")]) == []


def test_onnxruntime_needs_its_gpu_package_even_with_nvidia_packages():
    assert libs([pkg("onnxruntime", "1.20"), pkg("nvidia-cudnn-cu12", "9")]) == []
    assert len(libs([pkg("onnxruntime-gpu", "1.20")])) == 1


def test_jax_needs_the_cuda_plugin():
    assert libs([pkg("jax", "0.4"), pkg("nvidia-cudnn-cu12", "9")]) == []
    [finding] = libs([pkg("jax", "0.4"), pkg("jax-cuda12-plugin", "0.4")])
    assert finding.evidence == "jax-cuda12-plugin"


def test_gpu_named_packages():
    assert libs([pkg("tensorflow-gpu", "2.10.0")])[0].evidence == "package name"
    assert libs([pkg("cupy-cuda12x", "13.0")])[0].library == "cupy-cuda12x"


def test_names_are_normalized():
    assert len(libs([pkg("Torch", "2.0.0"), pkg("NVIDIA_cudnn_cu12", "9")])) == 1


def test_one_row_per_family():
    findings = libs([pkg("tensorflow", "2.20.0"), pkg("tensorflow-base", "2.19.1", "conda"), pkg("cuda-version", "12.9", "conda")])
    assert [f.library for f in findings] == ["tensorflow"]


def test_cpu_family_blocks_its_twin():
    assert libs([pkg("torch", "2.0.0+cpu"), pkg("pytorch", "2.0.0", "conda"), pkg("nvidia-cudnn-cu12", "9")]) == []


def test_find_gpu_envs_flattens_in_order():
    envs = [make_env("a", "/a", [pkg("torch", "2+cu124")]), make_env("b", "/b", [pkg("numpy", "1")]), make_env("c", "/c", [pkg("tensorflow-gpu", "2")])]
    assert [f.env.name for f in find_gpu_envs(envs)] == ["a", "c"]


def test_disk_is_not_read_when_the_saved_data_decides(monkeypatch):
    from envmap import inspector
    monkeypatch.setattr(inspector, "read_cuda_build", lambda *a: pytest.fail("disk was read"))
    assert len(libs([pkg("torch", "2.6.0+cu124")])) == 1
    assert len(libs([pkg("torch", "2.6.0"), pkg("nvidia-cudnn-cu12", "9")])) == 1
    assert libs([pkg("torch", "2.6.0+cpu")]) == []


def test_disk_decides_torch_without_evidence(tmp_path):
    env = make_venv(tmp_path / "v")
    torch_file(env, "__version__ = '2.9.1+cu128'\ncuda: Optional[str] = '12.8'\nhip: Optional[str] = None\n")
    [finding] = find_gpu_libraries(make_env("v", env, [pkg("torch", "2.9.1")]))
    assert finding.cuda == "12.8"
    assert finding.evidence == "build file of the library"


def test_disk_cpu_torch_is_not_listed(tmp_path):
    env = make_venv(tmp_path / "v")
    torch_file(env, "cuda: Optional[str] = None\nhip: Optional[str] = None\n")
    assert find_gpu_libraries(make_env("v", env, [pkg("torch", "2.9.1")])) == []


def test_disk_tensorflow(tmp_path):
    env = make_venv(tmp_path / "v")
    tf_file(env, "build_info = OrderedDict([('cuda_version', '12.5.1'), ('is_cuda_build', True)])\n")
    [finding] = find_gpu_libraries(make_env("v", env, [pkg("tensorflow", "2.20.0")]))
    assert finding.cuda == "12.5.1"


def test_disk_read_once_per_family(tmp_path, monkeypatch):
    from envmap import inspector
    calls = []
    monkeypatch.setattr(inspector, "read_cuda_build", lambda path, family: calls.append(family) or "12.5")
    findings = libs([pkg("torch", "2"), pkg("pytorch", "2", "conda")])
    assert len(findings) == 1 and calls == ["torch"]


def test_read_cuda_build_torch_values(tmp_path):
    env = make_venv(tmp_path / "v")
    torch_file(env, "cuda: Optional[str] = '13.0'\n")
    assert read_cuda_build(env, "torch") == "13.0"
    torch_file(env, "cuda = None\nhip = '6.2'\n")
    assert read_cuda_build(env, "torch") == "rocm"
    torch_file(env, "cuda = None\nhip = None\n")
    assert read_cuda_build(env, "torch") == "cpu"
    torch_file(env, "nothing useful\n")
    assert read_cuda_build(env, "torch") is None


def test_read_cuda_build_tensorflow_values(tmp_path):
    env = make_venv(tmp_path / "v")
    tf_file(env, "x = [('is_cuda_build', False)]")
    assert read_cuda_build(env, "tensorflow") == "cpu"
    tf_file(env, "x = [('is_cuda_build', True)]")
    assert read_cuda_build(env, "tensorflow") == "?"
    tf_file(env, "garbage")
    assert read_cuda_build(env, "tensorflow") is None


def test_read_cuda_build_missing_or_unreadable(tmp_path):
    env = make_venv(tmp_path / "v")
    assert read_cuda_build(env, "torch") is None
    assert read_cuda_build(env, "tensorflow") is None
    assert read_cuda_build(env, "jax") is None
    assert read_cuda_build(tmp_path / "gone", "torch") is None
    torch_file(env, "")
    (next((env / "lib").glob("python3*/site-packages")) / "torch" / "version.py").write_bytes(b"\xff\xfe cuda = '1.0'")
    assert read_cuda_build(env, "torch") in (None, "1.0")


def test_read_cuda_build_version_file_is_a_folder(tmp_path):
    env = make_venv(tmp_path / "v")
    site = next((env / "lib").glob("python3*/site-packages"))
    (site / "torch" / "version.py").mkdir(parents=True)
    assert read_cuda_build(env, "torch") is None


def saved_home(home, tmp_path, with_gpu=True):
    root = tmp_path / "proj"
    make_venv(root / "a" / ".venv", ["torch-2.6.0+cu124"] if with_gpu else ["numpy-1.26.0"])
    run(home, "scan", str(root))
    return root


def test_cli_gpu_lists_the_saved_environments(home, tmp_path):
    saved_home(home, tmp_path)
    result = run(home, "gpu")
    assert result.returncode == 0
    assert "torch" in result.stdout and "12.4" in result.stdout and "suffix" in result.stdout
    assert "from the scan of" in result.stdout
    assert "1 library built for the GPU in 1 environment," in " ".join(result.stdout.split())


def test_cli_gpu_with_no_gpu_libraries(home, tmp_path):
    saved_home(home, tmp_path, with_gpu=False)
    result = run(home, "gpu")
    assert result.returncode == 0
    assert "No environment has a library built for the GPU" in result.stdout


def test_cli_gpu_without_scan_and_no_terminal_fails_without_scanning(home):
    result = run(home, "gpu")
    assert result.returncode == 1
    assert "No saved scan yet" in result.stderr and "Nothing was scanned" in result.stderr
    assert not (home / "env.json").exists()


@POSIX_ONLY
def test_cli_gpu_without_scan_and_a_no_answer(home):
    result = run_with_terminal(home, "n\n", "gpu")
    assert result.returncode == 1
    assert "Nothing was scanned" in result.stderr
    assert not (home / "env.json").exists()


@POSIX_ONLY
def test_cli_gpu_without_scan_and_a_yes_scans_then_searches(home, tmp_path):
    fake_home = tmp_path / "fakehome"
    make_venv(fake_home / "a" / ".venv", ["torch-2.6.0+cu124"])
    env = {**environment(home), "HOME": str(fake_home), "USERPROFILE": str(fake_home)}
    master, slave = pty.openpty()
    try:
        proc = subprocess.Popen([sys.executable, "-m", "envmap", "gpu"], stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", env=env)
        os.write(master, b"y\n")
        out, err = proc.communicate(timeout=120)
    finally:
        os.close(master)
        os.close(slave)
    assert proc.returncode == 0, err
    assert "torch" in out and "12.4" in out
    assert json.loads((home / "env.json").read_text())["envs"]
