# Offline Docker latency report

[Per-candidate timings and memory measurements](doc/benchmarks/stress/latency.csv) cover all six organizer candidates in copilot and AI-only modes with the shared job description and the organizer demo script. The demo script is separate from the [cross-candidate interviews](doc/benchmarks/stress/README.md).

The submission uses the rules runtime by default. Both images passed 12 interviews and two rankings each, with zero harness violations. The table shows maxima across the 12 runs per image.

| Image | Preparation | Slowest suggestion | Peak Python RSS | Highest sampled VRAM |
|---|---:|---:|---:|---:|
| submission | 2.245 s | 1.304 ms | 23,956 KiB | CPU only |
| asysment-gpu | 4.480 s | 1.532 ms | 1,392,208 KiB | 1,375 MiB |

Measured in Ubuntu WSL2 on a Windows laptop with 16 GB RAM and an NVIDIA GeForce RTX 3050 Laptop GPU with 6 GB VRAM. WSL reported 7.4 GiB of RAM. Docker Engine 28.5.2 ran one interview container at a time with networking disabled, the candidate data mounted read-only and GPU access enabled. Other local work can affect timings. No T4 measurement was taken.

The organizer harness includes container startup in preparation time. The CSV includes suggestion counts, means and maxima. Peak RSS comes from Linux getrusage for the Python process at exit and excludes short-lived Git subprocesses and the Docker daemon. GPU memory is device-wide usage sampled every 250 ms with nvidia-smi and can miss brief peaks. The rules runtime loads no CUDA model. Its zero denotes no GPU allocation by the application.

The clean GPU build downloaded the pinned CPython 3.11 dependencies and checksum-verified Qwen2.5 1.5B model. A final offline rebuild reused those layers and copied the revised scoring code. Both images matched the workspace runtime files. The default BuildKit image passed a read-only protocol test and the GPU container loaded the model with read-only storage and networking disabled. The organizer reproducibility check returned identical replies on two AI-only runs of candidate_01 for each image.
