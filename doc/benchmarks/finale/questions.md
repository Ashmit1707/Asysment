# Starter-kit questions before and after

Each candidate has two tables. The first shows the questions in the order asked, including follow-ups. The second lists the questions planned at the start, including those that fell outside the ten-turn limit.

Both runs used the starter-kit ranking job description, the original candidate bundles and AI-only mode with local rules. The first three answers came from the starter-kit demo script. The remaining answers were “I don't know.” These inputs exercise the interview flow.

The starting point was commit `71e0997` on `finale`. The updated interviewer asked about a commit in all six interviews, up from zero. Each commit question was third in the plan and fifth in the replay.

## candidate_01

### Questions asked

| Position | Before | After |
| ---: | --- | --- |
| 1 | tlawng-raft: Which change did you personally make in scripts/headless.js, and how did you check it? | tlawng-raft: Which change did you personally make in scripts/headless.js, and how did you check it? |
| 2 | tlawng-raft: Which file and function did you change? Give a commit or a test input and expected result. | tlawng-raft: Which file and function did you change? Give a commit or a test input and expected result. |
| 3 | tlawng-raft (scripts/headless.js): line 97: Which function or method is called here, and what does it do? | tlawng-raft (scripts/headless.js): line 97: Which function or method is called here, and what does it do? |
| 4 | tlawng-raft: What input would you give this call, and what observable result would you expect? | tlawng-raft: What input would you give this call, and what observable result would you expect? |
| 5 | In tlawng-raft, how would you compare toFixed at scripts/headless.js line 97 with a specific alternative? Name a cost to measure and how you would vary the workload. | In tlawng-raft, commit e78bb959 changed src/render.js at line 16. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 6 | tlawng-raft: Which specific alternative would you compare with toFixed, what cost would you measure, and how would you vary the workload? | tlawng-raft: Which measurement would make you choose a different design? |
| 7 | Using tlawng-raft, what test would demonstrate your work on Testing? | Using tlawng-raft, what test would demonstrate your work on Testing? |
| 8 | tlawng-raft: What exact input and expected result would you put in the regression test? | tlawng-raft: What exact input and expected result would you put in the regression test? |
| 9 | selfchat: Which change did you personally make in selfchat/repl.py, and how did you check it? | selfchat: Which change did you personally make in selfchat/repl.py, and how did you check it? |
| 10 | selfchat (selfchat/repl.py): line 93: When does this branch run? Explain the required state of line. | selfchat (selfchat/repl.py): line 93: What value does this condition check, and when does the branch run? |

### Initial plan

| Position | Before | After |
| ---: | --- | --- |
| 1 | tlawng-raft: Which change did you personally make in scripts/headless.js, and how did you check it? | tlawng-raft: Which change did you personally make in scripts/headless.js, and how did you check it? |
| 2 | tlawng-raft (scripts/headless.js): line 97: Which function or method is called here, and what does it do? | tlawng-raft (scripts/headless.js): line 97: Which function or method is called here, and what does it do? |
| 3 | In tlawng-raft, how would you compare toFixed at scripts/headless.js line 97 with a specific alternative? Name a cost to measure and how you would vary the workload. | In tlawng-raft, commit e78bb959 changed src/render.js at line 16. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 4 | Using tlawng-raft, what test would demonstrate your work on Testing? | Using tlawng-raft, what test would demonstrate your work on Testing? |
| 5 | selfchat: Which change did you personally make in selfchat/repl.py, and how did you check it? | selfchat: Which change did you personally make in selfchat/repl.py, and how did you check it? |
| 6 | selfchat (selfchat/repl.py): line 93: When does this branch run? Explain the required state of line. | selfchat (selfchat/repl.py): line 93: What value does this condition check, and when does the branch run? |
| 7 | selfchat (selfchat/export.py): line 8: Which elements of messages are kept in the resulting list? | selfchat (selfchat/export.py): line 8: Which items does this filter keep, and which does it leave out? |
| 8 | selfchat (selfchat/search.py): line 27: For integer inputs, what exact condition on hits controls this branch? | selfchat (selfchat/search.py): line 27: What does this comparison test, and which integer values make the branch run? |
| 9 | selfchat (selfchat/export.py): line 10: Which function or method is called here, and what does it do? | selfchat (selfchat/export.py): line 10: Which function or method is called here, and what does it do? |


## candidate_02

### Questions asked

| Position | Before | After |
| ---: | --- | --- |
| 1 | campus-eats: Which change was yours, and how did it interact with another contributor's work? | campus-eats: Which change was yours, and how did it interact with another contributor's work? |
| 2 | campus-eats: Which file and function did you change? Give a commit or a test input and expected result. | campus-eats: Which file and function did you change? Give a commit or a test input and expected result. |
| 3 | campus-eats (src/campuseats/http/ApiServer.java): line 292: For integer inputs, what exact condition on eq controls this branch? | campus-eats (src/campuseats/http/ApiServer.java): line 292: What does this comparison test, and which integer values make the branch run? |
| 4 | campus-eats: Walk through the cited condition. Give the integer threshold written in the guard for eq, then say whether the branch runs one below it, at it, and one above it. Reply with the threshold and three yes/no answers, separated by commas. | campus-eats: Walk through the cited condition. What number does the condition compare against? Say whether the branch runs one below it, at it, and one above it. Reply with the threshold and three yes/no answers, separated by commas. |
| 5 | In campus-eats, how would you compare eq at src/campuseats/http/ApiServer.java line 292 with a specific alternative? Name a cost to measure and how you would vary the workload. | In campus-eats, commit b76dd9c9 changed src/campuseats/menu/MenuSearch.java at line 41. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 6 | campus-eats: Which specific alternative would you compare with eq, what cost would you measure, and how would you vary the workload? | campus-eats: Which measurement would make you choose a different design? |
| 7 | Using campus-eats, what test would demonstrate your work on Experience with an HTTP API, as its author or as its user? | Using campus-eats, what test would demonstrate your work on Experience with an HTTP API, as its author or as its user? |
| 8 | splitkar: Which change did you personally make in src/splitkar/Ledger.java, and how did you check it? | splitkar: Which change did you personally make in src/splitkar/Ledger.java, and how did you check it? |
| 9 | splitkar (src/splitkar/Ledger.java): line 25: Which function or method is called here, and what does it do? | splitkar (src/splitkar/Ledger.java): line 25: Which function or method is called here, and what does it do? |
| 10 | campus-eats (src/campuseats/http/ApiServer.java): line 268: Which function or method is called here, and what does it do? | campus-eats (src/campuseats/http/ApiServer.java): line 268: Which function or method is called here, and what does it do? |

### Initial plan

| Position | Before | After |
| ---: | --- | --- |
| 1 | campus-eats: Which change was yours, and how did it interact with another contributor's work? | campus-eats: Which change was yours, and how did it interact with another contributor's work? |
| 2 | campus-eats (src/campuseats/http/ApiServer.java): line 292: For integer inputs, what exact condition on eq controls this branch? | campus-eats (src/campuseats/http/ApiServer.java): line 292: What does this comparison test, and which integer values make the branch run? |
| 3 | In campus-eats, how would you compare eq at src/campuseats/http/ApiServer.java line 292 with a specific alternative? Name a cost to measure and how you would vary the workload. | In campus-eats, commit b76dd9c9 changed src/campuseats/menu/MenuSearch.java at line 41. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 4 | Using campus-eats, what test would demonstrate your work on Experience with an HTTP API, as its author or as its user? | Using campus-eats, what test would demonstrate your work on Experience with an HTTP API, as its author or as its user? |
| 5 | splitkar: Which change did you personally make in src/splitkar/Ledger.java, and how did you check it? | splitkar: Which change did you personally make in src/splitkar/Ledger.java, and how did you check it? |
| 6 | splitkar (src/splitkar/Ledger.java): line 25: Which function or method is called here, and what does it do? | splitkar (src/splitkar/Ledger.java): line 25: Which function or method is called here, and what does it do? |
| 7 | campus-eats (src/campuseats/http/ApiServer.java): line 268: Which function or method is called here, and what does it do? | campus-eats (src/campuseats/http/ApiServer.java): line 268: Which function or method is called here, and what does it do? |


## candidate_03

### Questions asked

| Position | Before | After |
| ---: | --- | --- |
| 1 | parcel-tracker: Which change did you personally make in parceltrack/server.py, and how did you check it? | parcel-tracker: Which change did you personally make in parceltrack/server.py, and how did you check it? |
| 2 | parcel-tracker: Which file and function did you change? Give a commit or a test input and expected result. | parcel-tracker: Which file and function did you change? Give a commit or a test input and expected result. |
| 3 | parcel-tracker (parceltrack/server.py): line 56: For integer inputs, what exact condition on length controls this branch? | parcel-tracker (parceltrack/server.py): line 56: What does this comparison test, and which integer values make the branch run? |
| 4 | parcel-tracker: Walk through the cited condition. Give the integer threshold written in the guard for length, then say whether the branch runs one below it, at it, and one above it. Reply with the threshold and three yes/no answers, separated by commas. | parcel-tracker: Walk through the cited condition. What number does the condition compare against? Say whether the branch runs one below it, at it, and one above it. Reply with the threshold and three yes/no answers, separated by commas. |
| 5 | In parcel-tracker, how would you compare length at parceltrack/server.py line 56 with a specific alternative? Name a cost to measure and how you would vary the workload. | In parcel-tracker, commit fc97affd changed parceltrack/server.py at line 54. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 6 | parcel-tracker: Which specific alternative would you compare with length, what cost would you measure, and how would you vary the workload? | parcel-tracker: Which measurement would make you choose a different design? |
| 7 | Using parcel-tracker, what test would demonstrate your work on Testing? | Using parcel-tracker, what test would demonstrate your work on Testing? |
| 8 | roomsplit: Which change did you personally make in roomsplit/cli.py, and how did you check it? | roomsplit: Which change did you personally make in roomsplit/cli.py, and how did you check it? |
| 9 | roomsplit (roomsplit/cli.py): line 50: When does this branch run? Explain the required state of payments. | roomsplit (roomsplit/cli.py): line 50: What value does this condition check, and when does the branch run? |
| 10 | parcel-tracker (parceltrack/server.py): line 124: When does this branch run? Explain the required state of errors. | parcel-tracker (parceltrack/server.py): line 124: What value does this condition check, and when does the branch run? |

### Initial plan

| Position | Before | After |
| ---: | --- | --- |
| 1 | parcel-tracker: Which change did you personally make in parceltrack/server.py, and how did you check it? | parcel-tracker: Which change did you personally make in parceltrack/server.py, and how did you check it? |
| 2 | parcel-tracker (parceltrack/server.py): line 56: For integer inputs, what exact condition on length controls this branch? | parcel-tracker (parceltrack/server.py): line 56: What does this comparison test, and which integer values make the branch run? |
| 3 | In parcel-tracker, how would you compare length at parceltrack/server.py line 56 with a specific alternative? Name a cost to measure and how you would vary the workload. | In parcel-tracker, commit fc97affd changed parceltrack/server.py at line 54. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 4 | Using parcel-tracker, what test would demonstrate your work on Testing? | Using parcel-tracker, what test would demonstrate your work on Testing? |
| 5 | roomsplit: Which change did you personally make in roomsplit/cli.py, and how did you check it? | roomsplit: Which change did you personally make in roomsplit/cli.py, and how did you check it? |
| 6 | roomsplit (roomsplit/cli.py): line 50: When does this branch run? Explain the required state of payments. | roomsplit (roomsplit/cli.py): line 50: What value does this condition check, and when does the branch run? |
| 7 | parcel-tracker (parceltrack/server.py): line 124: When does this branch run? Explain the required state of errors. | parcel-tracker (parceltrack/server.py): line 124: What value does this condition check, and when does the branch run? |
| 8 | parcel-tracker (parceltrack/server.py): line 97: Which function or method is called here, and what does it do? | parcel-tracker (parceltrack/server.py): line 97: Which function or method is called here, and what does it do? |
| 9 | roomsplit (roomsplit/cli.py): line 41: For integer inputs, what exact condition on paise controls this branch? | roomsplit (roomsplit/cli.py): line 41: What does this comparison test, and which integer values make the branch run? |
| 10 | roomsplit (roomsplit/settle.py): line 20: Which function or method is called here, and what does it do? | roomsplit (roomsplit/settle.py): line 20: Which function or method is called here, and what does it do? |


## candidate_04

### Questions asked

| Position | Before | After |
| ---: | --- | --- |
| 1 | jotter-api: Your resume mentions Kubernetes. I could not find it in the code or its history. Where is it implemented, and what part did you write? | jotter-api: Your resume mentions Kubernetes. I could not find it in the code or its history. Where is it implemented, and what part did you write? |
| 2 | jotter-api: Which file and function did you change? Give a commit or a test input and expected result. | jotter-api: Which file and function did you change? Give a commit or a test input and expected result. |
| 3 | jotter-api (jotter/app.py): line 118: When does this branch run? Explain the required state of fields. | jotter-api (jotter/app.py): line 118: What value does this condition check, and when does the branch run? |
| 4 | jotter-api: Walk through the cited condition. Must the flag fields be truthy or falsy for the branch to run? Then predict whether it runs for an empty string and for a nonempty string. Reply with truthy/falsy and two yes/no answers, separated by commas. | jotter-api: Walk through the cited condition. Does the branch run when the value is truthy or falsy? Then predict whether it runs for an empty string and for a nonempty string. Reply with truthy/falsy and two yes/no answers, separated by commas. |
| 5 | In jotter-api, how would you compare fields at jotter/app.py line 118 with a specific alternative? Name a cost to measure and how you would vary the workload. | In jotter-api, commit 43c4b21b changed jotter/app.py at line 112. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 6 | jotter-api: Which specific alternative would you compare with fields, what cost would you measure, and how would you vary the workload? | jotter-api: Which measurement would make you choose a different design? |
| 7 | Using jotter-api, what test would demonstrate your work on Testing? | Using jotter-api, what test would demonstrate your work on Testing? |
| 8 | logtally: Which change did you personally make in logtally/__main__.py, and how did you check it? | logtally: Which change did you personally make in logtally/__main__.py, and how did you check it? |
| 9 | logtally (logtally/__main__.py): line 16: When does this branch run? Explain the required state of skipped. | logtally (logtally/__main__.py): line 16: What value does this condition check, and when does the branch run? |
| 10 | jotter-api (jotter/app.py): line 90: Which function or method is called here, and what does it do? | jotter-api (jotter/app.py): line 90: Which function or method is called here, and what does it do? |

### Initial plan

| Position | Before | After |
| ---: | --- | --- |
| 1 | jotter-api: Your resume mentions Kubernetes. I could not find it in the code or its history. Where is it implemented, and what part did you write? | jotter-api: Your resume mentions Kubernetes. I could not find it in the code or its history. Where is it implemented, and what part did you write? |
| 2 | jotter-api (jotter/app.py): line 118: When does this branch run? Explain the required state of fields. | jotter-api (jotter/app.py): line 118: What value does this condition check, and when does the branch run? |
| 3 | In jotter-api, how would you compare fields at jotter/app.py line 118 with a specific alternative? Name a cost to measure and how you would vary the workload. | In jotter-api, commit 43c4b21b changed jotter/app.py at line 112. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 4 | Using jotter-api, what test would demonstrate your work on Testing? | Using jotter-api, what test would demonstrate your work on Testing? |
| 5 | logtally: Which change did you personally make in logtally/__main__.py, and how did you check it? | logtally: Which change did you personally make in logtally/__main__.py, and how did you check it? |
| 6 | logtally (logtally/__main__.py): line 16: When does this branch run? Explain the required state of skipped. | logtally (logtally/__main__.py): line 16: What value does this condition check, and when does the branch run? |
| 7 | jotter-api (jotter/app.py): line 90: Which function or method is called here, and what does it do? | jotter-api (jotter/app.py): line 90: Which function or method is called here, and what does it do? |
| 8 | logtally (logtally/__main__.py): line 14: Which function or method is called here, and what does it do? | logtally (logtally/__main__.py): line 14: Which function or method is called here, and what does it do? |


## candidate_05

### Questions asked

| Position | Before | After |
| ---: | --- | --- |
| 1 | sprint-board: What did you adapt from existing material, and which part did you change yourself? | sprint-board: What did you adapt from existing material, and which part did you change yourself? |
| 2 | sprint-board: Which file and function did you change? Give a commit or a test input and expected result. | sprint-board: Which file and function did you change? Give a commit or a test input and expected result. |
| 3 | sprint-board (lib/store.js): line 144: Which function or method is called here, and what does it do? | sprint-board (lib/store.js): line 144: Which function or method is called here, and what does it do? |
| 4 | sprint-board: What input would you give this call, and what observable result would you expect? | sprint-board: What input would you give this call, and what observable result would you expect? |
| 5 | In sprint-board, how would you compare writeFile at lib/store.js line 144 with a specific alternative? Name a cost to measure and how you would vary the workload. | In timetable-ics, commit 2172e3fd changed cli.js at line 34. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 6 | sprint-board: Which specific alternative would you compare with writeFile, what cost would you measure, and how would you vary the workload? | timetable-ics: Which measurement would make you choose a different design? |
| 7 | Using sprint-board, what test would demonstrate your work on Testing? | Using sprint-board, what test would demonstrate your work on Testing? |
| 8 | sprint-board: What exact input and expected result would you put in the regression test? | sprint-board: What exact input and expected result would you put in the regression test? |
| 9 | timetable-ics: Which change did you personally make in cli.js, and how did you check it? | timetable-ics: Which change did you personally make in cli.js, and how did you check it? |
| 10 | timetable-ics (cli.js): line 49: Which function or method is called here, and what does it do? | timetable-ics (cli.js): line 49: Which function or method is called here, and what does it do? |

### Initial plan

| Position | Before | After |
| ---: | --- | --- |
| 1 | sprint-board: What did you adapt from existing material, and which part did you change yourself? | sprint-board: What did you adapt from existing material, and which part did you change yourself? |
| 2 | sprint-board (lib/store.js): line 144: Which function or method is called here, and what does it do? | sprint-board (lib/store.js): line 144: Which function or method is called here, and what does it do? |
| 3 | In sprint-board, how would you compare writeFile at lib/store.js line 144 with a specific alternative? Name a cost to measure and how you would vary the workload. | In timetable-ics, commit 2172e3fd changed cli.js at line 34. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 4 | Using sprint-board, what test would demonstrate your work on Testing? | Using sprint-board, what test would demonstrate your work on Testing? |
| 5 | timetable-ics: Which change did you personally make in cli.js, and how did you check it? | timetable-ics: Which change did you personally make in cli.js, and how did you check it? |
| 6 | timetable-ics (cli.js): line 49: Which function or method is called here, and what does it do? | timetable-ics (cli.js): line 49: Which function or method is called here, and what does it do? |


## candidate_06

### Questions asked

| Position | Before | After |
| ---: | --- | --- |
| 1 | emberkv: Which change did you personally make in src/main.cpp, and how did you check it? | emberkv: Which change did you personally make in src/main.cpp, and how did you check it? |
| 2 | emberkv: Which file and function did you change? Give a commit or a test input and expected result. | emberkv: Which file and function did you change? Give a commit or a test input and expected result. |
| 3 | emberkv (src/main.cpp): line 26: For integer inputs, what exact condition on argc controls this branch? | emberkv (src/main.cpp): line 26: What does this comparison test, and which integer values make the branch run? |
| 4 | emberkv: Walk through the cited condition. Give the integer threshold written in the guard for argc, then say whether the branch runs one below it, at it, and one above it. Reply with the threshold and three yes/no answers, separated by commas. | emberkv: Walk through the cited condition. What number does the condition compare against? Say whether the branch runs one below it, at it, and one above it. Reply with the threshold and three yes/no answers, separated by commas. |
| 5 | In emberkv, how would you compare argc at src/main.cpp line 26 with a specific alternative? Name a cost to measure and how you would vary the workload. | In emberkv, commit d1bc8cd6 changed src/table.cpp at line 25. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 6 | emberkv: Which specific alternative would you compare with argc, what cost would you measure, and how would you vary the workload? | emberkv: Which measurement would make you choose a different design? |
| 7 | In emberkv, how would you isolate the first build failure and confirm the fix? | In emberkv, how would you isolate the first build failure and confirm the fix? |
| 8 | pagesim: Which change did you personally make in src/trace.cpp, and how did you check it? | pagesim: Which change did you personally make in src/trace.cpp, and how did you check it? |
| 9 | pagesim (src/trace.cpp): line 30: Which function or method is called here, and what does it do? | pagesim (src/trace.cpp): line 30: Which function or method is called here, and what does it do? |
| 10 | emberkv (src/main.cpp): line 96: Which function or method is called here, and what does it do? | emberkv (src/main.cpp): line 96: Which function or method is called here, and what does it do? |

### Initial plan

| Position | Before | After |
| ---: | --- | --- |
| 1 | emberkv: Which change did you personally make in src/main.cpp, and how did you check it? | emberkv: Which change did you personally make in src/main.cpp, and how did you check it? |
| 2 | emberkv (src/main.cpp): line 26: For integer inputs, what exact condition on argc controls this branch? | emberkv (src/main.cpp): line 26: What does this comparison test, and which integer values make the branch run? |
| 3 | In emberkv, how would you compare argc at src/main.cpp line 26 with a specific alternative? Name a cost to measure and how you would vary the workload. | In emberkv, commit d1bc8cd6 changed src/table.cpp at line 25. How did the behavior change? What did that improve, what was the downside, and how else could you solve it? |
| 4 | In emberkv, how would you isolate the first build failure and confirm the fix? | In emberkv, how would you isolate the first build failure and confirm the fix? |
| 5 | pagesim: Which change did you personally make in src/trace.cpp, and how did you check it? | pagesim: Which change did you personally make in src/trace.cpp, and how did you check it? |
| 6 | pagesim (src/trace.cpp): line 30: Which function or method is called here, and what does it do? | pagesim (src/trace.cpp): line 30: Which function or method is called here, and what does it do? |
| 7 | emberkv (src/main.cpp): line 96: Which function or method is called here, and what does it do? | emberkv (src/main.cpp): line 96: Which function or method is called here, and what does it do? |
