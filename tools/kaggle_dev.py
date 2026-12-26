"""Build a private Kaggle script from the runtime and development files only."""
import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from src.inference.local import QWEN_14B_FIRST

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".local/kaggle-dev-14b"
MODEL_DATASET = "ziadmdtahzeeb/qwen25-14b-gguf"
PARSER_DATA = ROOT / ".local/kaggle-parser-data"
PARSER_DATASET = "ashmit1707/asysment-parser-wheels"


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


def package_parsers():
    PARSER_DATA.mkdir(parents=True, exist_ok=True)
    (PARSER_DATA / "dataset-metadata.json").write_text(json.dumps({
        "id": PARSER_DATASET, "title": "Asysment Parser Wheels", "licenses": [{"name": "other"}],
    }))
    bundle = PARSER_DATA / "parser-wheels.bin"
    with TemporaryDirectory() as folder:
        subprocess.run([sys.executable, "-m", "pip", "download", "--quiet", "--only-binary=:all:",
                        "--platform", "manylinux2014_x86_64", "--platform", "manylinux_2_28_x86_64",
                        "--python-version", "3.11", "--implementation", "cp", "--dest", folder,
                        "-r", ROOT / "requirements-parser.txt"], check=True)
        with zipfile.ZipFile(bundle, "w") as archive:
            for wheel in sorted(Path(folder).glob("*.whl")):
                archive.writestr(zipfile.ZipInfo(wheel.name), wheel.read_bytes())
    with bundle.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(payload, parser_digest, model_filename):
    import hashlib
    import os
    import shutil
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
        parser_libs = root / "parser-libs"
        parser_bundle, = inputs.rglob("parser-wheels.bin")
        with parser_bundle.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != parser_digest:
                raise ValueError("Parser wheel bundle checksum mismatch")
        wheels = root / "parser-wheels"
        with zipfile.ZipFile(parser_bundle) as archive:
            archive.extractall(wheels)
        for wheel in sorted(wheels.glob("*.whl")):
            with zipfile.ZipFile(wheel) as archive:
                archive.extractall(parser_libs)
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
        model, = inputs.rglob(model_filename)
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", OPENBLAS_NUM_THREADS="1",
                   PYTHONPATH=os.pathsep.join(map(str, (parser_libs, runtime))),
                   PYTHONHOME=str(runtime), PYTHONNOUSERSITE="1",
                   LD_LIBRARY_PATH=f"{runtime}:{runtime}/lib:" + os.environ.get("LD_LIBRARY_PATH", ""),
                   PATH=f"{runtime}/bin:" + os.environ["PATH"], ASYSMENT_MODEL=str(model),
                   ASYSMENT_SIMULATOR_MODEL=str(model))
        gpu = subprocess.check_output(["nvidia-smi", "-i", "0", "--query-gpu=name",
                                       "--format=csv,noheader"], text=True).strip()
        if "T4" not in gpu:
            raise RuntimeError(gpu)
        print(gpu, flush=True)

        def execute(*args, stdout=None):
            subprocess.run([python, *args], cwd=project, env=env, check=True, stdout=stdout)

        execute("--version")
        with (output / "design-controls.csv").open("w") as stream:
            execute("-m", "tools.benchmark_design", stdout=stream)
        with (output / "effect-controls.csv").open("w") as stream:
            execute("-m", "tools.benchmark_edit_effect", stdout=stream)
        execute("-m", "tools.development_interviews", lab, output / "paired.csv")

        shutil.make_archive(str(output / "development-responses"), "zip", lab / "development-responses")

        with (output / "edits.csv").open("w") as stream:
            execute("-m", "tools.check_edit_controls", lab, stdout=stream)
        execute("-m", "unittest", "discover", "-s", "tests", "-q")


if __name__ == "__main__":
    import inspect

    OUTPUT.mkdir(parents=True, exist_ok=True)
    metadata = dict(id="ashmit1707/asysment-development-t4", title="Asysment Development T4",
                    code_file="run.py", language="python", kernel_type="script", is_private=True,
                    enable_gpu=True, enable_internet=False, machine_shape="NvidiaTeslaT4",
                    dataset_sources=["ashmit1707/asysment-offline-runtime",
                                     "ashmit1707/asysment-development-inputs",
                                     MODEL_DATASET,
                                     PARSER_DATASET])
    (OUTPUT / "kernel-metadata.json").write_text(json.dumps(metadata))
    imports = "import base64, io, zipfile\nfrom pathlib import Path\n"
    digest = package_parsers()
    (OUTPUT / "run.py").write_text(imports + inspect.getsource(run) +
                                   f"\npayload = {package()!r}\nrun(payload, {digest!r}, {QWEN_14B_FIRST!r})\n")
