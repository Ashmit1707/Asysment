# Offline Docker latency report

[Per-candidate timings and memory measurements](doc/benchmarks/adversarial/latency.csv) cover all six organizer candidates in copilot and AI-only modes with the shared job description and the organizer demo script. The demo script is separate from the [adversarial interviews](doc/benchmarks/adversarial/README.md).

The submission uses the rules runtime by default. Both images passed 12 interviews and two rankings each, with zero harness violations. The table shows maxima across the 12 runs per image.

| Image | Preparation | Slowest suggestion | Peak Python RSS | Highest sampled VRAM |
|---|---:|---:|---:|---:|
| submission | 4.625 s | 2.736 ms | 23,992 KiB | CPU only |
| asysment-gpu | 11.872 s | 1.479 ms | 1,391,936 KiB | 1,375 MiB |

Measured in Ubuntu WSL2 on a Windows laptop with 16 GB RAM and an NVIDIA GeForce RTX 3050 Laptop GPU with 6 GB VRAM. WSL reported 7.4 GiB of RAM. Docker Engine 28.5.2 ran one interview container at a time with networking disabled, the candidate data mounted read-only and GPU access enabled. Other local work can affect timings. No T4 measurement was taken.

The organizer harness includes container startup in preparation time. The CSV includes suggestion counts, means and maxima. Peak RSS comes from Linux getrusage for the Python process at exit and excludes short-lived Git subprocesses and the Docker daemon. GPU memory is device-wide usage sampled every 250 ms with nvidia-smi and can miss brief peaks. The rules runtime loads no CUDA model. Its zero denotes no GPU allocation by the application.

The GPU comparison used the pinned Python base, Git and libgomp layers with locally cached CPython 3.11 packages matching requirements-gpu.txt and the checksum-verified Qwen2.5 1.5B model. A slow wheel download interrupted the clean GPU build. Offline inference and GPU detection were verified in the cached image. The default BuildKit build and a read-only container smoke test also passed.
