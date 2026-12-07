#!/usr/bin/env python3
"""Validate exact cross-provider grade joins, rebuild the hard summary, and derive advisory choices.

Unchanged Q1h/Q5h grades are preserved; changed items come only from phase-2 grades.
Only bench artifacts and the explicitly owned model-tiers.json are written.
"""
from __future__ import annotations
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=None
SOURCE=Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]

def key(row):
    return (row['provider'],row['model'],row['question_id'],row['answer_sha256'])

def main():
    global HERE
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bench-dir',type=Path,required=True,help='private benchmark overlay directory')
    args=parser.parse_args()
    HERE=args.bench_dir
    results=load(HERE/'results-hard.jsonl')
    successful=[r for r in results if r['status']=='ok']
    answers={}
    for r in successful:
        k=(r['provider'],r['model'],r['question_id'],hashlib.sha256(r['answer'].encode()).hexdigest())
        if k in answers:
            raise ValueError('duplicate successful answer identity')
        answers[k]=r
    unchanged=[]
    for name in ('grades-opus-hard.jsonl','grades-codex-high-hard.jsonl'):
        unchanged.extend(r for r in load(HERE/name) if r['question_id'] in ('Q1h','Q5h'))
    changed=load(HERE/'grades-phase2-codex.jsonl')+load(HERE/'grades-phase2-claude.jsonl')
    assert Counter(r['provider'] for r in changed)=={'codex':36,'claude':12}
    assert all(r['question_id'] in ('Q2h','Q3h','Q4h') for r in changed)
    for r in changed:
        assert r['questions_sha256']==sha(HERE/'questions-hard.json')
        assert r['rubric_sha256']==sha(HERE/'rubric-hard.json')
        assert (r['grader_provider'],r['grader_model'])==(('claude','claude-opus-5-5') if r['provider']=='codex' else ('codex','gpt-6.1-sol'))
    grades=unchanged+changed
    assert len(grades)==len(answers)==80
    assert len({key(g) for g in grades})==80
    assert {key(g) for g in grades}==set(answers)
    for g in grades:
        assert g['provider']!=g['grader_provider']
        assert len(g['criteria'])==5 and all(type(v) is int and v in (0,1) for v in g['criteria'])
        assert sum(g['criteria'])==g['score']
        if g['question_id']=='Q4h' and len(answers[key(g)]['answer'].split())>=250:
            assert g['criteria'][4]==0
    grades.sort(key=key)
    final=HERE/'grades-final-hard.jsonl'
    final.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in grades))
    summary_path=HERE/'summary-hard.json'
    subprocess.run([sys.executable,'-B',str(SOURCE/'summarize_benchmark.py'),'--results',str(HERE/'results-hard.jsonl'),
        '--grades',str(final),'--output',str(summary_path)],check=True)
    summary=json.loads(summary_path.read_text())
    assert not summary['grade_join']['unmatched_successful_answers']
    assert not summary['grade_join']['grades_without_matching_result']
    receipts=load(HERE/'grading-phase2-codex-batches.jsonl')+load(HERE/'grading-phase2-claude-batches.jsonl')
    receipt_keys=[r['grading_batch_id'] for r in receipts]
    assert len(receipt_keys)==len(set(receipt_keys))
    assert Counter(g['grading_batch_id'] for g in changed)=={r['grading_batch_id']:r['answer_count'] for r in receipts}
    inputs=['questions-hard.json','rubric-hard.json','results-hard.jsonl','grades-opus-hard.jsonl',
        'grades-codex-high-hard.jsonl','grades-phase2-codex.jsonl','grades-phase2-claude.jsonl','grades-final-hard.jsonl',
        'grading-phase2-codex-batches.jsonl','grading-phase2-claude-batches.jsonl']
    summary['phase2_provenance']={
        'input_sha256':{name:sha(HERE/name) for name in inputs},
        'regraded_questions':['Q2h','Q3h','Q4h'], 'regrade_counts':dict(Counter(r['provider'] for r in changed)),
        'unchanged_grade_count':len(unchanged), 'unchanged_questions':['Q1h','Q5h'],
        'final_grade_file':'grades-final-hard.jsonl',
        'q3h_evidence_scope':'routine source-only; no host-tool capability evidence',
        'q4h_word_count_rule':'len(answer.split()) < 250, including headings and code; criterion five also requires explicit trade-off',
        'phase2_batch_costs':{
            p:{'batches':sum(r['grader_provider']==p for r in receipts),
               'graded_answers':sum(r['answer_count'] for r in receipts if r['grader_provider']==p),
               'reported_cost_usd':sum(r['grader_cost_usd'] for r in receipts if r['grader_provider']==p and r['grader_cost_usd'] is not None) if p=='claude' else None}
            for p in ('claude','codex')},
        'cost_note':'Sum each unique batch receipt once. Inherited unchanged grades retain historical per-row batch metadata; do not sum it per answer. Reported costs are usage metadata, not evidence of paid extra usage.',
        'source_script_sha256':{name:sha(SOURCE/name) for name in ('summarize_benchmark.py','build_model_map.py')},
    }
    summary_path.write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    with tempfile.TemporaryDirectory(prefix='model-map-',dir=HERE) as tmp:
        subprocess.run([sys.executable,'-B',str(SOURCE/'build_model_map.py'),'--summary',str(summary_path),'--output-dir',tmp],check=True,capture_output=True,text=True)
        model_map=json.loads((Path(tmp)/'model-tiers.json').read_text())
    model_map['selection_inputs'].update({'summary_sha256':sha(summary_path),'questions_sha256':sha(HERE/'questions-hard.json'),
        'rubric_sha256':sha(HERE/'rubric-hard.json'),'final_grades_sha256':sha(final),
        'source_script_sha256':sha(SOURCE/'build_model_map.py')})
    for tier,providers in model_map['tiers'].items():
        for provider,choice in providers.items():
            ranked=choice['ranked_candidates']
            metric='token_proxy_uncached_input_plus_output' if provider=='codex' else 'answer_cost_usd'
            eligible=choice['eligible_after_security_floor']
            if eligible:
                expected=min((r for r in ranked if r['model'] in eligible),key=lambda r:(r['cost'][metric],r['model']))
                assert choice['model']==expected['model']
                assert ranked[0]['mean_score']-expected['mean_score']<=.2+1e-12
            else:
                choice['fallback_reason']='No benchmark item for tier.' if not choice['questions'] else 'No model meets both the 0.2 score tolerance and the security floor; retain declared policy floor.'
            if tier=='security-critical':
                assert choice['model'] in model_map['selection_inputs']['security_floor'][provider]
    (HERE.parent/'model-tiers.json').write_text(json.dumps(model_map,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'regraded':len(changed),'preserved':len(unchanged),'grade_join':summary['grade_join'],
        'scores':{k:v['mean_score'] for k,v in summary['by_provider_model_totals'].items()},
        'models':{t:{p:d['model'] for p,d in providers.items()} for t,providers in model_map['tiers'].items()},
        'costs':summary['phase2_provenance']['phase2_batch_costs']},indent=2,sort_keys=True))

if __name__=='__main__':
    main()
