#!/usr/bin/env python3
"""Summarize benchmark answers with SHA-256-bound cross-provider grades."""
from __future__ import annotations
import argparse, hashlib, json
from collections import defaultdict
from pathlib import Path


def sha(answer: str) -> str:
    return hashlib.sha256(answer.encode('utf-8')).hexdigest()


def main() -> int:
    ap=argparse.ArgumentParser(); ap.add_argument('--results',type=Path,required=True)
    ap.add_argument('--grades',type=Path,action='append',default=[]); ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    rows=[json.loads(x) for x in args.results.read_text().splitlines() if x.strip()]
    grade_rows=[json.loads(x) for f in args.grades for x in f.read_text().splitlines() if x.strip()]
    grades={}
    for g in grade_rows:
      key=(g.get('provider'),g.get('model'),g.get('question_id'),g.get('answer_sha256'))
      if key in grades: raise SystemExit('duplicate grade key')
      grades[key]=g
    per_model=defaultdict(dict); totals=defaultdict(lambda:{'attempts':0,'answers':0,'graded':0,'score_sum':0,'score_count':0,'wall_ms_sum':0,'cost_usd':0.0,'cost_reported':0,'input_tokens':0,'output_tokens':0,'cached_input_tokens':0,'token_rows':0})
    unmatched=[]; result_keys=set()
    for row in rows:
      provider,model,qid=row.get('provider'),row.get('model'),row.get('question_id')
      if not provider or not model or not qid: continue
      usage=row.get('usage') or {}; answer=row.get('answer')
      key=(provider,model,qid,sha(answer) if isinstance(answer,str) else None)
      result_keys.add(key); grade=grades.get(key)
      if grade and isinstance(answer,str) and grade.get('answer_sha256')!=sha(answer): raise SystemExit('answer hash mismatch')
      if grade is None and row.get('status')=='ok': unmatched.append({'provider':provider,'model':model,'question_id':qid,'answer_sha256':key[3]})
      score=grade.get('score') if grade else None
      item={'status':row.get('status'),'score':score,'wall_ms':row.get('wall_ms'),'reported_cost_usd':usage.get('cost_usd'),
        'answer_sha256':key[3],'grader':f"{grade.get('grader_provider')}|{grade.get('grader_model')}" if grade else None,
        'codex_token_cost_proxy':None}
      ti=usage.get('input_tokens'); to=usage.get('output_tokens'); tc=usage.get('cached_input_tokens')
      if provider=='codex' and all(isinstance(v,(int,float)) for v in (ti,to)):
        item['codex_token_cost_proxy']={'input_tokens':ti,'output_tokens':to,'cached_input_tokens':tc or 0,'uncached_input_plus_output_tokens':ti-(tc or 0)+to}
      per_model.setdefault(provider,{}).setdefault(model,{})[qid]=item
      total=totals[(provider,model)]; total['attempts']+=1; total['answers']+=int(row.get('status')=='ok'); total['graded']+=int(grade is not None); total['wall_ms_sum']+=int(row.get('wall_ms') or 0)
      if score is not None: total['score_sum']+=int(score); total['score_count']+=1
      cost=usage.get('cost_usd')
      if cost is not None: total['cost_usd']+=float(cost); total['cost_reported']+=1
      if isinstance(ti,(int,float)) and isinstance(to,(int,float)):
        total['input_tokens']+=ti; total['output_tokens']+=to; total['cached_input_tokens']+=tc or 0; total['token_rows']+=1
    stale=[{'provider':g.get('provider'),'model':g.get('model'),'question_id':g.get('question_id'),'answer_sha256':g.get('answer_sha256')} for g in grade_rows if (g.get('provider'),g.get('model'),g.get('question_id'),g.get('answer_sha256')) not in result_keys]
    summary={'question_ids':sorted({r.get('question_id') for r in rows if r.get('question_id')}),
      'by_provider_model_question':per_model,
      'by_provider_model_totals':{f'{p}|{m}':{**d,'mean_score':d['score_sum']/d['score_count'] if d['score_count'] else None,'mean_wall_ms':d['wall_ms_sum']/d['attempts'] if d['attempts'] else None,'reported_cost_usd':d['cost_usd'] if d['cost_reported'] else None,'codex_token_cost_proxy':{'input_tokens':d['input_tokens'],'output_tokens':d['output_tokens'],'cached_input_tokens':d['cached_input_tokens'],'uncached_input_plus_output_tokens':d['input_tokens']-d['cached_input_tokens']+d['output_tokens']} if d['token_rows'] else None} for (p,m),d in totals.items()},
      'grade_join':{'grade_rows':len(grade_rows),'unmatched_successful_answers':unmatched,'grades_without_matching_result':stale},
      'cost_note':'Codex token usage is reported as a token-count proxy; it is not converted to USD. Grades join only by provider, model, question ID, and SHA-256 of the exact answer.'}
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'models':len(summary['by_provider_model_totals']),'grade_join':summary['grade_join'],'output':str(args.output)},indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
