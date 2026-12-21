# Offline Docker latency report

[Per-candidate timings and memory measurements](doc/benchmarks/fresh-a3e6bf7/latency.csv) cover all six organizer candidates in copilot and AI-only modes with the shared job description and the organizer demo script. The demo script is separate from the [fresh repository interviews](doc/benchmarks/fresh-a3e6bf7/README.md).

The submission uses the rules runtime by default. Both images passed 12 interviews and two rankings each, with zero harness violations. The table shows maxima across the 12 runs per image.

| Image | Preparation | Slowest suggestion | Peak Python RSS | Highest sampled VRAM |
|---|---:|---:|---:|---:|
| submission | 5.110 s | 4.553 ms | 23,936 KiB | CPU only |
| asysment-gpu | 8.659 s | 5.366 ms | 1,391,772 KiB | 1,375 MiB |

Measured in Ubuntu WSL2 on a Windows laptop with 16 GB RAM and an NVIDIA GeForce RTX 3050 Laptop GPU with 6 GB VRAM. WSL reported 7.4 GiB of RAM. Docker Engine 28.5.2 ran one interview container at a time with networking disabled, the candidate data mounted read-only and GPU access enabled. Other local work can affect timings. No T4 measurement was taken.

The organizer harness includes container startup in preparation time. The CSV includes suggestion counts, means and maxima. Peak RSS comes from Linux getrusage for the Python process at exit and excludes short-lived Git subprocesses and the Docker daemon. GPU memory is device-wide usage sampled every 250 ms with nvidia-smi and can miss brief peaks. The rules runtime loads no CUDA model. Its zero denotes no GPU allocation by the application.

The validation used cached Docker images with the pinned dependencies and checksum-verified Qwen2.5 1.5B model. An offline rebuild copied the runtime at `a3e6bf7` onto those images. Hashes of main.py and all Python files under src matched the workspace for both images. This run did not repeat a clean dependency build. The default image passed a read-only protocol test. The GPU container loaded the model and classified a comparison with read-only storage and networking disabled. The organizer reproducibility check returned identical replies on two AI-only runs of candidate_01 for each image.
