"""Build a private Kaggle script from the runtime and development files only."""
import base64
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".local/kaggle-dev"


def package():
    files = [ROOT / "main.py", ROOT / "starter-kit/ranking/job_description.md"]
    for folder in ("src", "tests", "tools"):
        files.extend((ROOT / folder).rglob("*.py"))
    data = ROOT / "doc/benchmarks"
    files.extend((data / "answer-controls").glob("*.csv"))
    files.append(data / "guard-audit/results.csv")
    for name in ("development.csv", "profiles.csv", "phrasing.csv"):
        files.append(data / "baseline-634c501" / name)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(ROOT))
        manifest = "doc/benchmarks/baseline-634c501/repositories.txt"
        lines = (ROOT / manifest).read_text().splitlines()
        dev = [line for line in lines if line.split()[2] == "dev"]
        assert len(dev) == 14
        archive.writestr(manifest, "\n".join(dev) + "\n")
    return base64.b64encode(buffer.getvalue()).decode()


def run(payload):
    import hashlib
    import os
    import subprocess
    import tarfile
    import tempfile

    inputs = Path("/kaggle/input")
    output = Path("/kaggle/working")

    def unpack(filename, digest, folder):
        source, = inputs.rglob(filename)
        with source.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(filename)
        with tarfile.open(source) as archive:
            archive.extractall(folder, filter="data")

    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        project, runtime, lab = root / "project", root / "runtime", root / "dev"
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(payload))) as archive:
            archive.extractall(project)
        unpack("development.bin", "db8287a5b357e60583fada0ded8efcd497ea3fec10fa3753738d451e9242349b", lab)
        # The tar data filter normalizes relative symlinks. Restore Git's exact bytes
        # in these disposable checkouts before the interviewer's clean-tree check.
        manifest = project / "doc/benchmarks/baseline-634c501/repositories.txt"
        for line in manifest.read_text().splitlines():
            _, repo, _, revision = line.split()
            subprocess.run(["git", "restore", "--source", revision, "--worktree", "--", "."],
                           cwd=lab / repo, check=True)
        unpack("runtime.tgz.bin", "d6ed4db546a1b522490c35e91802fb3df1f2bcdb50f09f70a24f706d5e3bab07", runtime)
        (runtime / "lib/python3.11/site-packages/nvidia").symlink_to(runtime / "nvidia")
        python = runtime / "bin/python3.11"
        python.chmod(0o755)
        model, = inputs.rglob("qwen.gguf")
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", OPENBLAS_NUM_THREADS="1",
                   PYTHONPATH=str(runtime), PYTHONHOME=str(runtime), PYTHONNOUSERSITE="1",
                   LD_LIBRARY_PATH=f"{runtime}:{runtime}/lib:" + os.environ.get("LD_LIBRARY_PATH", ""),
                   PATH=f"{runtime}/bin:" + os.environ["PATH"], ASYSMENT_MODEL=str(model))
        gpu = subprocess.check_output(["nvidia-smi", "-i", "0", "--query-gpu=name",
                                       "--format=csv,noheader"], text=True).strip()
        if "T4" not in gpu:
            raise RuntimeError(gpu)
        print(gpu, flush=True)

        def execute(*args, stdout=None):
            subprocess.run([python, *args], cwd=project, env=env, check=True, stdout=stdout)

        execute("--version")
        with (output / "effect-controls.csv").open("w") as stream:
            execute("-m", "tools.benchmark_edit_effect", stdout=stream)
        execute("-m", "tools.development_interviews", lab, output / "paired.csv")
        with (output / "edits.csv").open("w") as stream:
            execute("-m", "tools.check_edit_controls", lab, stdout=stream)
        execute("-m", "unittest", "discover", "-s", "tests", "-q")


if __name__ == "__main__":
    import inspect

    OUTPUT.mkdir(parents=True, exist_ok=True)
    metadata = dict(id="ashmit1707/asysment-development-t4", title="Asysment Development T4",
                    code_file="run.py", language="python", kernel_type="script", is_private=True,
                    enable_gpu=True, enable_internet=False,
                    dataset_sources=["ashmit1707/asysment-offline-runtime", "ashmit1707/asysment-development-inputs"])
    (OUTPUT / "kernel-metadata.json").write_text(json.dumps(metadata))
    imports = "import base64, io, zipfile\nfrom pathlib import Path\n"
    (OUTPUT / "run.py").write_text(imports + inspect.getsource(run) + f"\npayload = {package()!r}\nrun(payload)\n")
