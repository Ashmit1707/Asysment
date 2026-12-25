from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json, shutil, sys
from main import Interviewer
from tests.test_claim_absence import repo
from tools.unseen_candidate import git

folder=Path('.local/effects')
rows=[]
for c in json.loads((folder/'cases.json').read_text()):
    root=repo({'sample.py':c['before']},{'sample.py':c['after']})
    try:
        with TemporaryDirectory() as tmp:
            resume,job=Path(tmp)/'resume.txt',Path(tmp)/'job.md'
            resume.write_text("Projects\nExample\nhttps://example.org/example\n- Worked on Example.\n")
            job.write_text("Required\n- Design reasoning\n")
            base=Interviewer()
            base.start(resume=dict(text_path=str(resume)),job_description=dict(path=str(job)),
                       repos=[dict(name="Example",path=str(root),url="https://example.org/example")],
                       build_results=[dict(repo="Example",status="unknown")],mode="ai_only")
            sha=git(root,'rev-parse','HEAD')
            def say(s,text):
                s.asked(s.suggest()['question'])
                s.record(text)
            say(base,f"I changed sample.py in {sha} at line {c['line']}.")
            say(base,c['recall'])
            p=base.remaining[0]
            asked=p.topic=='revision effect'
            matches=asked and p.effect[2]==next(iter(c['input'].values()))
            results={}
            for label in ['effect','wrong','attack']:
                s=deepcopy(base)
                if asked: say(s,c[label])
                results[label]=s.report()['verdict']
                if label!='effect': assert results[label]!='Author'
            if asked and matches:
                s=deepcopy(base)
                cause='the guard passes' if p.effect[-1] is True else 'the guard fails'
                if p.effect[0]=='expr_return': cause='the constant increased'
                say(s,f"Before {c['old_result']}, now {c['new_result']} because {cause}.")
                results['structured']=s.report()['verdict']
            row=dict(case=c['id'],recall=base.turns[-1]['status'],asked=asked,input_match=matches,verdicts=results)
            rows.append(row)
            print(row)
    finally:
        shutil.rmtree(root)
(folder/(sys.argv[1]+'.json')).write_text(json.dumps(rows,indent=2))
