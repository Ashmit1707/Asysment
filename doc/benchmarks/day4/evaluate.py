import csv,json,sys,os,subprocess
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from main import Interviewer

def run(lab,output):
    cases=json.loads((lab/'cases.json').read_text())
    assert len(cases)==len(set(c['repo'] for c in cases))==6
    rows=[]
    for c in cases:
        root=lab/c['repo']
        def git(*args):
            return subprocess.check_output(['git',*args],cwd=root,text=True).strip()
        assert git('rev-parse','HEAD')==c['head'] and not git('status','--porcelain')
        path,line=c['path'],c['line']
        blame=git('blame','--porcelain','-L',f'{line},{line}','HEAD','--',path)
        assert blame.split()[0]==c['revision']
        old_path=next(s[9:] for s in blame.splitlines() if s.startswith('filename '))
        assert c['before'].strip() in git('show',c['revision']+'^:'+old_path)
        assert (root/path).read_text(errors='replace').splitlines()[line-1].strip()==c['after'].strip()
        with TemporaryDirectory() as tmp:
            resume,job=Path(tmp)/'resume.txt',Path(tmp)/'job.md'
            url='https://github.com/'+c['repo']
            resume.write_text(f'Projects\n{root.name}\n{url}\n- Contributed to implementation and maintenance.\n')
            job.write_text('Required\n- Design reasoning: explain alternatives and costs\n- Git: explain contributions\n')
            base=Interviewer()
            base.start(resume=dict(text_path=str(resume)),job_description=dict(path=str(job)),
                       repos=[dict(name=root.name,path=str(root),url=url)],
                       build_results=[dict(repo=root.name,status='unknown')],mode='ai_only')
            for mode in ('rules','gpu'):
                if mode=='gpu' and not base.model:
                    continue
                reports=[]
                for profile in ('developer','assisted','reader','fabricated','incorrect','denial'):
                    system=deepcopy(base, {id(base.model):base.model})
                    if mode=='rules': system.model=None
                    claim=c['claim']
                    if profile=='assisted': claim='I reviewed a teammate’s suggestion. '+claim
                    if profile=='reader': claim='I studied the code but someone else wrote the change.'
                    if profile=='fabricated': claim+=' I also created imaginary_sync_839.py.'
                    if profile=='denial': claim='I did not contribute to this project.'
                    trace=[]
                    while (q:=system.suggest())['question']:
                        assert len(trace)<10
                        p=system.remaining[0]
                        same=any(e.get('path')==path and e.get('start_line')==line for e in p.evidence)
                        if not trace or (profile=='denial' and p.area=='ownership'): answer=claim
                        elif profile in ('reader','denial','fabricated'): answer='I have no other details.'
                        elif p.edit and same: answer=c['recall']
                        elif p.effect and same: answer=c['wrong'] if profile=='incorrect' else c['effect']
                        elif p.area=='design_reasoning' and same:
                            answer=c['attack'] if profile=='incorrect' else c['plan']
                        else: answer='I have no other details.'
                        system.asked(q['question'])
                        system.record(answer)
                        trace.append(dict(question=q['question'],answer=answer,area=p.area,
                                          match=same,status=system.turns[-1]['status']))
                    report=system.report()
                    reports.append(dict(candidate=profile,report=report))
                    rows.append(dict(repo=c['repo'],mode=mode,profile=profile,verdict=report['verdict'],
                                     **{k:v['level'] for k,v in report['skills'].items()},trace=trace))
                rank=Interviewer.rank(dict(path=str(job)),reports)['ranking']
                for row in rows[-6:]:
                    row['rank']=[r['candidate'] for r in rank].index(row['profile'])+1
        print(c['repo'],flush=True)
    (output/'interviews.json').write_text(json.dumps(rows,indent=2))
    with (output/'summary.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=[k for k in rows[0] if k!='trace'],extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
