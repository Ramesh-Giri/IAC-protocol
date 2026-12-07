#!/usr/bin/env python3
"""Cross-provider grade benchmark answers and bind every grade to its answer hash."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess, time
from pathlib import Path


def digest(answer: str) -> str:
    return hashlib.sha256(answer.encode('utf-8')).hexdigest()


def run_claude(prompt: str, model: str, budget: float, timeout: float) -> tuple[dict, int]:
    binary=shutil.which('claude')
    if not binary: raise RuntimeError('claude CLI not found')
    command=[binary,'-p','--model',model,'--effort','high','--system-prompt',
      'You are a strict senior engineering evaluator. Apply only the supplied rubric. Do not use tools or browse. Return valid JSON only.',
      '--output-format','json','--no-session-persistence','--permission-prompts','none',
      '--max-budget-usd',f'{budget:.2f}',prompt]
    t=time.monotonic(); proc=subprocess.run(command,text=True,capture_output=True,timeout=timeout,cwd="/private/tmp")
    ms=int((time.monotonic()-t)*1000)
    try: payload=json.loads(proc.stdout); result=json.loads(payload.get('result',''))
    except (ValueError,AttributeError): payload,result={},{}
    if proc.returncode or payload.get('is_error') or not result.get('grades'):
      raise RuntimeError(json.dumps({'error':payload.get('errors') or proc.stderr or 'no grades', 'cost_usd':payload.get('total_cost_usd'),'wall_ms':ms}))
    return {'grades':result['grades'],'usage':payload.get('modelUsage',{}).get(model,{}), 'cost_usd':payload.get('total_cost_usd'),'wall_ms':ms},ms


def run_codex(prompt: str, model: str, timeout: float) -> tuple[dict,int]:
    binary=shutil.which('codex')
    if not binary: raise RuntimeError('codex CLI not found')
    env=os.environ.copy()
    root=Path(__file__).resolve().parents[3]
    local_home=root/'local/codex-home'
    env['CODEX_HOME']=str(local_home if local_home.exists() else Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex'))
    command=[binary,'exec','--model',model,'-c','model_reasoning_effort="high"','--sandbox','read-only','--skip-git-repo-check','--ephemeral','-C','/private/tmp','--json','-']
    t=time.monotonic(); proc=subprocess.run(command,input=prompt,text=True,capture_output=True,env=env,timeout=timeout,cwd='/private/tmp')
    ms=int((time.monotonic()-t)*1000); answer=''; usage={}
    for line in proc.stdout.splitlines():
      try: ev=json.loads(line)
      except ValueError: continue
      if ev.get('type')=='item.completed' and ev.get('item',{}).get('type')=='agent_message': answer+=ev['item'].get('text','')
      if ev.get('type')=='turn.completed': usage=ev.get('usage',{})
    try: result=json.loads(answer)
    except ValueError: result={}
    if proc.returncode or not result.get('grades'):
      raise RuntimeError(json.dumps({'error':proc.stderr or answer[-1000:] or 'no grades','usage':usage,'wall_ms':ms}))
    return {'grades':result['grades'],'usage':usage,'cost_usd':None,'wall_ms':ms},ms


def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument('--target-provider',choices=['codex','claude'],required=True)
    ap.add_argument('--questions',type=Path,required=True); ap.add_argument('--rubric',type=Path,required=True)
    ap.add_argument('--results',type=Path,required=True); ap.add_argument('--grades',type=Path,required=True)
    ap.add_argument('--batch-size',type=int,default=12); ap.add_argument('--claude-budget-usd',type=float,default=.35)
    ap.add_argument('--timeout',type=float,default=240)
    args=ap.parse_args()
    questions={q['id']:q for q in json.loads(args.questions.read_text())}
    rubric=json.loads(args.rubric.read_text())['questions']
    rows=[json.loads(x) for x in args.results.read_text().splitlines() if x.strip()]
    targets=[r for r in rows if r.get('provider')==args.target_provider and r.get('status')=='ok' and r.get('answer')]
    existing=[]
    if args.grades.exists(): existing=[json.loads(x) for x in args.grades.read_text().splitlines() if x.strip()]
    graded={(x['provider'],x['model'],x['question_id'],x['answer_sha256']) for x in existing}
    todo=[]
    for r in targets:
      h=digest(r['answer']); key=(r['provider'],r['model'],r['question_id'],h)
      if key in graded: continue
      item_key=hashlib.sha256('|'.join(key).encode()).hexdigest()[:20]
      qid=r['question_id']
      todo.append({'key':item_key,'answer_sha256':h,'provider':r['provider'],'model':r['model'],'question_id':qid,
        'question':questions[qid]['question'],'context':questions[qid].get('context',''),'answer':r['answer'],'criteria':rubric[qid]})
    if not todo: print(json.dumps({'graded':0,'pending':0,'status':'already-complete'})); return 0
    grader_provider='claude' if args.target_provider=='codex' else 'codex'
    grader_model='claude-opus-5-5' if grader_provider=='claude' else 'gpt-6.2-sol'
    args.grades.parent.mkdir(parents=True,exist_ok=True)
    with args.grades.open('a') as out:
      for start in range(0,len(todo),args.batch_size):
        batch=todo[start:start+args.batch_size]
        public=[{k:v for k,v in x.items() if k in {'key','question_id','question','context','answer','criteria'}} for x in batch]
        prompt=('Grade each answer independently against its listed criteria. Score every criterion 0 or 1. '
          'Return JSON only in this exact shape: {"grades":[{"key":"...","criteria":[0,1,1,0,1]}]}. '
          'Do not infer model identity from answer style; do not reward verbosity.\nPACKET:\n'+json.dumps(public,ensure_ascii=False))
        if grader_provider=='claude': response,_=run_claude(prompt,grader_model,args.claude_budget_usd,args.timeout)
        else: response,_=run_codex(prompt,grader_model,args.timeout)
        by_key={x.get('key'):x for x in response['grades']}
        if set(by_key)!=set(x['key'] for x in batch): raise RuntimeError('grader key coverage mismatch')
        for target in batch:
          g=by_key[target['key']]; criteria=g.get('criteria')
          if not isinstance(criteria,list) or len(criteria)!=len(target['criteria']) or any(type(v) is not int or v not in (0,1) for v in criteria): raise RuntimeError(f"invalid criteria for {target['key']}")
          out.write(json.dumps({'provider':target['provider'],'model':target['model'],'question_id':target['question_id'],
            'answer_sha256':target['answer_sha256'],'criteria':criteria,'score':sum(criteria),
            'grader_provider':grader_provider,'grader_model':grader_model,
            'grader_cost_usd':response.get('cost_usd'),'grader_usage':response.get('usage',{}),
            'grader_wall_ms':response.get('wall_ms')},sort_keys=True)+'\n'); out.flush()
        print(json.dumps({'grader':grader_model,'graded_batch':len(batch),'target_provider':args.target_provider,
          'cost_usd':response.get('cost_usd'),'usage':response.get('usage',{}),'wall_ms':response.get('wall_ms')}),flush=True)
    print(json.dumps({'graded':len(todo),'status':'complete','grades_file':str(args.grades)}))
    return 0
if __name__=='__main__': raise SystemExit(main())
