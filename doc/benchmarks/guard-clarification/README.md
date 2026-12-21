# Clarification after an ambiguous explanation

The [paired results](pairs.csv) cover six small Python guards in the synthetic Git fixture. Each interview began with a claim linked to the fixture revision and an ambiguous explanation. Each explanation was paired with one correct and one incorrect follow-up. Both versions ran serially with rules alone and with the optional Qwen 1.5B classifier.

| Result per configuration | Rules | GPU |
|---|---:|---:|
| First answers left unclear | 12/12 | 12/12 |
| Correct predictions followed by Author | 6/6 | 6/6 |
| Incorrect predictions followed by Author | 0/6 | 0/6 |

The classifier sometimes selected a misleading category. For example, it described an exact half-dozen as an exclusion. The label only steered the follow-up. The deterministic checker required the candidate to supply the trigger and outcomes. Both configurations reached the same verdicts. These cases informed prompt development. They show that the check works when a candidate follows the format. They do not show that a real candidate will answer it correctly or that GPU inference improves recognition.

The 89 earlier development replays kept the same final verdicts. The number of prompts without a recorded answer rose from 42 to 45. Run `python3 -m tools.check_answer_controls --adaptive "$LAB"` using the [original setup](../answer-controls/README.md) to count new prompts as unanswered. The strict replay at the original revision still checks exact question order. The 36 adversarial and 108 stress rows matched the saved organizer baselines. These regressions do not measure transfer to fresh projects.
