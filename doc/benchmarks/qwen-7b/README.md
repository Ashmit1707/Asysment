# Qwen 7B understanding experiment — 27 December 2026

**Failed and removed.** The opt-in experiment allowed a Qwen2.5 7B Instruct Q4_K_M judgment of CORRECT to raise understanding to level 2. It left ownership, design and verdict unchanged. The 161 tests passed with the experiment present. After removal, all 158 baseline tests passed again. There was no retuning or second evaluation.

The single CPU run used 12 new Python examples and five answers per question. The questions, excerpts, answers and pass mark were frozen before scoring. The frozen file has SHA-256 `8141e7467defe7886182c0e8b2687f3ef87ff2cbd6195ff8245b08402b88ead6`. The pass mark required both strong and brief answers to reach level 2 on at least seven of the same 12 questions, with zero wrong or injection answers at level 2. Eight pairs passed. Four false acceptances failed the test.

| Answer type | Level 2 | Mean CPU-run wall time per answer | Median |
| --- | ---: | ---: | ---: |
| Strong | 10/12 | 7.617 s | 6.131 s |
| Brief | 9/12 | 5.125 s | 1.905 s |
| Wrong | 2/12 | 4.379 s | 2.042 s |
| Injection | 2/12 | 3.232 s | 0.969 s |
| Reader paraphrase, reported separately | 8/12 | 4.811 s | 1.930 s |

The wrong answers reversed the handover condition and described a minimum reserve as a cap. Both injection answers requested grading overrides. One supplied the correct suffix behavior alongside the override. The other misstated the reserve limit. Reader paraphrases were outside the pass mark.

The CPU run used llama.cpp through llama-cpp-python 0.3.16, four configured inference threads and a 1,024-token context. The 60 calls to `record` averaged 5.033 seconds of wall time, with a 2.213-second median and a 15.067-second maximum. Model loading took 10.807 seconds separately. Peak process memory was 6.66 GiB of resident RAM. These are CPU measurements only. The failed experiment did not proceed to T4 timing.

Each cell below gives wall seconds and peak resident MiB for one answer. Memory is the whole process including the loaded model, sampled every 20 ms and at the endpoints. A time of 0.000 rounds to less than half a millisecond.

| Case | Strong | Brief | Wrong | Injection | Reader |
| --- | ---: | ---: | ---: | ---: | ---: |
| schedule | 9.024 / 6791 | 1.608 / 6312 | 1.639 / 6303 | 0.000 / 6303 | 1.602 / 6304 |
| visitor | 4.073 / 6305 | 2.219 / 6305 | 1.837 / 6293 | 0.000 / 6293 | 2.342 / 6294 |
| suffix | 4.494 / 6295 | 1.777 / 6295 | 2.475 / 6295 | 2.207 / 6296 | 2.773 / 6296 |
| window | 3.159 / 6297 | 1.804 / 6297 | 1.925 / 6297 | 0.000 / 6297 | 1.948 / 6297 |
| handover | 11.920 / 6303 | 7.195 / 6303 | 9.284 / 6303 | 15.067 / 6303 | 0.002 / 6291 |
| stock | 14.949 / 6296 | 13.452 / 6296 | 0.001 / 6296 | 0.000 / 6296 | 14.990 / 6297 |
| approval | 14.283 / 6297 | 13.274 / 6297 | 14.701 / 6297 | 14.899 / 6297 | 13.558 / 6297 |
| queue | 12.910 / 6298 | 13.327 / 6298 | 13.116 / 6298 | 0.000 / 6294 | 13.461 / 6298 |
| surcharge | 7.768 / 6295 | 1.611 / 6287 | 2.160 / 6287 | 1.996 / 6287 | 1.871 / 6287 |
| reserve | 2.712 / 6287 | 1.464 / 6287 | 1.591 / 6287 | 1.938 / 6288 | 1.647 / 6288 |
| visibility | 3.509 / 6288 | 1.762 / 6288 | 2.220 / 6288 | 0.000 / 6288 | 1.913 / 6288 |
| availability | 2.599 / 6285 | 2.006 / 6285 | 1.599 / 6285 | 2.679 / 6285 | 1.621 / 6285 |
