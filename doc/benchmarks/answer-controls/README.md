# Separating candidate errors from scoring errors

The frozen rules scorer at `4def61a` replayed 89 interviews on the 14 development projects. The original developer transcript produced the same final verdict as the [previous run](../guard-audit/results.csv) on every project. The assisted profile used the same technical answers and is excluded to avoid double counting. All prior blind projects remain retired.

| Intervention | First answer verified | Early Author | Final Author |
|---|---:|---:|---:|
| Original developer transcript | 9/14 | 2/14 | 1/14 |
| Correct first boundary response where asked | 8/8 | 8/8 | 7/8 |
| Direct correct explanation | 13/14 | 10/14 | 9/14 |
| Conversational correct explanation | 6/14 | 4/14 | 4/14 |
| Wrong explanation | 0/14 | 0/14 | 0/14 |
| Direct correct explanation and reversed boundary | 10/11 | 0/11 | 0/11 |
| Direct correct explanation without a personal claim | 13/14 | 0/14 | 0/14 |

Eight original first explanations led immediately to a boundary question. All eight replies started with yes. Six were wrong. On these same eight projects the original final Author count was 1/8. Correcting the six errors raised it to 7/8. All six changed interviews also received a new hypothetical question and abstained on it. The pflag interview lost its early Author verdict after a conflicting answer about a different file. Two additional boundary questions later in the original interviews concerned other locations and were outside this intervention.

Direct and conversational versions share the same cited facts. The five final verdicts lost with conversational phrasing were packaging, itsdangerous, itoa, zod and commons-codec. Even direct answers failed on ky, where the identifier is `percent`, and on the three method calls in byteorder, commander.js and cors. In the latter three cases the scorer credited naming a call but gave no level 2 demonstration credit. The reversed-boundary row includes one case where the question was never reached. All ten delivered reversals were marked contradicted.

## Method and limits

- [Reference answers](reference.csv) were written from pinned source lines and their surrounding code, separately from the candidate model. Tests check guard labels against the source, including the truth of the comparison at equality, and check method names. The prose and call effects have a single reviewer's judgment. This is a development diagnostic with prior knowledge of the evaluator.
- The [simulator transcript](simulator.csv) supplies the same synthetic revision claim in each paired interview except the no-claim control. No identity is authenticated. Negative controls are scripted challenges and do not estimate a population false-positive rate.
- Early verdicts follow the first explanation and the matching example when supplied. A blank follow-up field means no controlled response was submitted. The rest of the interview reuses the original answer for an identical prompt or says “I don't know.” for a new prompt. Changed prompts and turn order can affect final outcomes. [Results](results.csv) include the number of such fallback answers.
- The runner checks clean [pinned development checkouts](../guard-audit/repositories.txt), source lines and question alignment. It uses the organizer ranking job description, runs serially on CPU and executes no candidate code. Reproduce from the repository root with the depth-40 checkouts arranged as `LAB/owner/project`.

```sh
python3 -m tools.check_answer_controls "$LAB" > /tmp/answer-controls.csv
diff -u doc/benchmarks/answer-controls/results.csv /tmp/answer-controls.csv
```
