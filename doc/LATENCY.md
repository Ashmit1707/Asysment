# Offline Docker latency report

## Final CPU runtime at `29a8480`

The [per-interview measurements](benchmarks/finale/final-latency.csv) include preparation time, each of the three suggestion times, peak Python memory and sampled VRAM for all six starter-kit candidates in copilot and AI-only modes. Each run used the shared job description and the three-turn demo script. The checked-in Dockerfile built with `--no-cache` and network access. The protocol test and harness ran with `--network none` and read-only candidate data. All 28 runtime Python files matched the clean clone.

All seven protocol methods, 12 interviews and two rankings passed without timing violations. The two AI-only runs of candidate 01 produced identical briefs, suggestions, feedback, notes and reports.

| Method | Calls | Mean | Maximum |
| --- | ---: | ---: | ---: |
| `start()` | 12 | 1.197 s | 1.519 s |
| `suggest()` | 36 | 1.752 ms | 3.105 ms |
| `rank()` | 2 | 0.769 s | 0.780 s |

The slowest `asked()`, `record()`, `notes()` and `report()` calls took 3.350, 8.446, 3.456 and 1.980 ms respectively. The harness includes container startup in `start()`. The CSV repeats each mode's ranking time for its six candidates.

The test machine ran Ubuntu WSL2 with 7.4 GiB of available RAM, an AMD Ryzen 7 7840HS and an NVIDIA RTX 3050 Laptop GPU with 6 GiB of VRAM. The default image ran without GPU access. Device-wide VRAM samples taken every 100 ms during interviews showed **0 MiB**.

Peak Python resident memory was **29,644 KiB (28.95 MiB)**, measured with `getrusage` at process exit. This excludes Git subprocesses and the Docker daemon. The largest sampled container memory peak was 20,164 KiB (19.69 MiB). The container counter includes subprocesses and accounts for shared pages differently from process RSS.

## Conversational effect checks on December 26, 2026

The [offline CPU run](benchmarks/effects/conversational-latency.csv) passed all seven methods, 12 organizer interviews, two rankings and the repeatability check. All 28 runtime Python hashes matched. The temporary Docker build used the pinned local parser wheels and the cached base image. The harness disabled networking and mounted candidate data read-only.

No latency limits were exceeded. Maximum start time was 1.192960 s and ranking took at most 0.617999 s. Maxima in milliseconds were 6.347 for suggest, 2.060 for asked, 9.332 for record, 3.358 for notes and 2.290 for report.

## Default CPU runtime at e715828

The [offline run](benchmarks/effects/latency.csv) matched all 28 Python file hashes and passed the seven protocol methods, 12 organizer interviews, two rankings and repeatability check. No latency limits were exceeded. The maximum start time was 1.312249 s, and ranking took at most 0.797606 s. Maximum times in milliseconds were 2.155 for suggest, 2.374 for asked, 7.209 for record, 1.721 for notes and 2.095 for report.

## Default CPU runtime at ec6e631

The [earlier CPU measurements](benchmarks/day4/latency.csv) cover the six organizer candidates in both modes. The offline image matched all 28 runtime Python files. Seven protocol methods, 12 interviews, two rankings and repeatability passed with zero latency violations. Maximum start time was 1.476762 s and ranking took at most 0.813293 s. The slowest suggestion took 2.493 ms. Maxima for asked, record, notes and report were 1.743, 8.179, 2.470 and 2.047 ms respectively.

The [separate T4 evaluation](benchmarks/day4/README.md) compared the two graders. Its notebook log contains no per-method latency or peak memory measurements. The CPU figures above come from the offline Docker harness.

## Default CPU runtime at fd2bbe7

The [earlier run](benchmarks/finale/fallback-latency.csv) repeated the offline checks below after the [fallback design change](benchmarks/finale/fallback.md). All 28 Python files matched the image. The protocol test, 12 interviews, two rankings and repeatability check passed with zero latency violations. Maximum start time was 1.276577 s and maximum ranking time was 0.801240 s. The slowest suggestion took 2.396 ms. Maxima for asked, record, notes and report were 1.810, 8.073, 2.694 and 1.953 ms respectively.

## Default CPU runtime at 8507545

The [earlier measurements](benchmarks/finale/latency.csv) cover the six organizer candidates in both modes with the shared job description and demo script. Each interview ran in its own container with networking disabled and read-only candidate data. All 12 interviews passed the harness and a second validation of their outputs. Both rankings passed. There were zero time limit violations. Two AI-only runs of candidate_01 returned identical replies.

| Method | Maximum observed time |
| --- | ---: |
| start | 1.434684 s |
| suggest | 2.333 ms |
| asked | 2.729 ms |
| record | 7.266 ms |
| notes | 1.985 ms |
| report | 1.944 ms |
| rank | 0.785998 s |

The offline rebuild reused dependency layers on WSL2 with Docker Engine 28.5.2. The legacy builder used the default stage from the root Dockerfile with the optional GPU stage omitted. All 28 runtime Python files matched their source hashes. The separate protocol check passed with a read-only container filesystem. These timings cover the CPU image. This run did not sample process memory or GPU usage.

## Historical measurements at a3e6bf7

[Per-candidate timings and memory measurements](benchmarks/fresh-a3e6bf7/latency.csv) cover all six organizer candidates in copilot and AI-only modes with the shared job description and the organizer demo script. The demo script is separate from the [fresh repository interviews](benchmarks/fresh-a3e6bf7/README.md).

The submission uses the rules runtime by default. Both images passed 12 interviews and two rankings each, with zero harness violations. The table shows maxima across the 12 runs per image.

| Image | Preparation | Slowest suggestion | Peak Python RSS | Highest sampled VRAM |
|---|---:|---:|---:|---:|
| submission | 5.110 s | 4.553 ms | 23,936 KiB | CPU only |
| asysment-gpu | 8.659 s | 5.366 ms | 1,391,772 KiB | 1,375 MiB |

Measured in Ubuntu WSL2 on a Windows laptop with 16 GB RAM and an NVIDIA GeForce RTX 3050 Laptop GPU with 6 GB VRAM. WSL reported 7.4 GiB of RAM. Docker Engine 28.5.2 ran one interview container at a time with networking disabled, the candidate data mounted read-only and GPU access enabled. Other local work can affect timings. No T4 measurement was taken.

The organizer harness includes container startup in preparation time. The CSV includes suggestion counts, means and maxima. Peak RSS comes from Linux getrusage for the Python process at exit and excludes short-lived Git subprocesses and the Docker daemon. GPU memory is device-wide usage sampled every 250 ms with nvidia-smi and can miss brief peaks. The rules runtime loads no CUDA model. Its zero denotes no GPU allocation by the application.

The validation used cached Docker images with the pinned dependencies and checksum-verified Qwen2.5 1.5B model. An offline rebuild copied the runtime at `a3e6bf7` onto those images. Hashes of main.py and all Python files under src matched the workspace for both images. This run did not repeat a clean dependency build. The default image passed a read-only protocol test. The GPU container loaded the model and classified a comparison with read-only storage and networking disabled. The organizer reproducibility check returned identical replies on two AI-only runs of candidate_01 for each image.
