#!/usr/bin/env python3
"""Build advisory tier preferences from hash-joined hard benchmark scores."""
from __future__ import annotations
import argparse,json,time
from pathlib import Path

CODEX_MODELS=["gpt-6.2-sol","gpt-6.2-astra","gpt-6.1-sol","gpt-6.1-terra","gpt-6-sol","gpt-6-astra","gpt-6-luna","gpt-5.6-sol","gpt-5.6-terra","gpt-5.6-luna","gpt-reserve","codex-auto-review"]
CLAUDE_MODELS=["claude-opus-5-5","claude-fable-5-2","claude-sonnet-5-5","claude-haiku-5-5","claude-fable-5-1","claude-haiku-4-5-20251001","claude-sonnet-5","claude-opus-5","claude-fable-5","claude-opus-4-8","claude-opus-4-7","claude-opus-4-6","claude-sonnet-4-6"]
QUESTION_BY_TIER={"mechanical":["Q1h"],"routine":["Q3h"],"host-tools":[],"strong":["Q2h","Q4h"],"security-critical":["Q5h"]}
POLICY={
 "mechanical":{"codex":"gpt-6-sol","claude":"claude-haiku-5-5"},
 "routine":{"codex":"gpt-6-luna","claude":"claude-sonnet-5-5"},
 "host-tools":{"codex":"gpt-6-sol","claude":"claude-sonnet-5-5"},
 "strong":{"codex":"gpt-6.1-sol","claude":"claude-opus-5-5"},
 "security-critical":{"codex":"gpt-6.1-sol","claude":"claude-opus-5-5"},
}
SECURITY_FLOOR={
 "codex":{"gpt-6.1-sol","gpt-6.2-sol","gpt-6.2-astra"},
 "claude":{"claude-opus-5-5"},
}
SCORE_TOLERANCE=0.2


def main()->int:
    ap=argparse.ArgumentParser(); ap.add_argument('--summary',type=Path,required=True); ap.add_argument('--output-dir',type=Path,required=True)
    args=ap.parse_args(); s=json.loads(args.summary.read_text()); qdata=s['by_provider_model_question']; out={}
    for tier,qids in QUESTION_BY_TIER.items():
        out[tier]={}
        for provider,inventory in [('codex',CODEX_MODELS),('claude',CLAUDE_MODELS)]:
            candidates=[]
            for model in inventory:
                questions=qdata.get(provider,{}).get(model,{})
                scores=[questions.get(q,{}).get('score') for q in qids]
                scores=[float(x) for x in scores if x is not None]
                if not scores: continue
                score=sum(scores)/len(scores)
                if provider=='codex':
                    usages=[questions.get(q,{}).get('codex_token_cost_proxy') or {} for q in qids]
                    token_cost=sum(float(u.get('uncached_input_plus_output_tokens',0) or 0) for u in usages)
                    cost={'token_proxy_uncached_input_plus_output':int(token_cost)}
                    cost_key=token_cost
                else:
                    cost=sum(float(questions.get(q,{}).get('reported_cost_usd') or 0) for q in qids)
                    cost={'answer_cost_usd':round(cost,6)}
                    cost_key=cost
                candidates.append({'model':model,'mean_score':score,'questions_scored':len(scores),'cost':cost,'cost_key':cost_key})
            ranked=sorted(candidates,key=lambda x:(-x['mean_score'],x['cost_key'] if isinstance(x['cost_key'],(int,float)) else x['cost_key'].get('answer_cost_usd',0),x['model']))
            benchmark_top=ranked[0] if ranked else None
            within_tolerance=[x for x in ranked if benchmark_top and benchmark_top['mean_score']-x['mean_score']<=SCORE_TOLERANCE]
            policy=POLICY[tier][provider]
            policy_available=policy in inventory
            eligible=within_tolerance
            if tier=='security-critical':
                eligible=[x for x in eligible if x['model'] in SECURITY_FLOOR[provider]]
            selected_row=min(eligible,key=lambda x:(x['cost_key'] if isinstance(x['cost_key'],(int,float)) else x['cost_key'].get('answer_cost_usd',float('inf')),x['model'])) if eligible else None
            selected=selected_row['model'] if selected_row else (policy if policy_available else None)
            basis='lowest measured cost within 0.2 points of best; security floor applied' if qids and selected_row and tier=='security-critical' else 'lowest measured cost within 0.2 points of best' if qids and selected_row else 'fixed policy floor/default; benchmark evidence insufficient'
            note='Ranks use one synthetic answer per question; they are exploratory, not a minimum-capability guarantee.' if qids else 'No benchmark item for this tier; retain the fixed policy default.'
            if tier=='security-critical': note+=' Selection is restricted to the declared security floor allowlist.'
            if tier=='host-tools': note+=' No source-only answer establishes host-tool capability; require a host-tools-capable seat separately.'
            out[tier][provider]={'model':selected,'basis':basis,
              'benchmark_top':({k:v for k,v in benchmark_top.items() if k!='cost_key'} if benchmark_top else None),
              'ranked_candidates':[{k:v for k,v in x.items() if k!='cost_key'} for x in ranked],
              'within_0_2_of_best':[x['model'] for x in within_tolerance],
              'eligible_after_security_floor':[x['model'] for x in eligible],
              'selection_rule':{'score_tolerance_points':SCORE_TOLERANCE,'cost_metric':'uncached input + output tokens; not USD' if provider=='codex' else 'reported answer USD','security_floor':sorted(SECURITY_FLOOR[provider]) if tier=='security-critical' else None},
              'questions':qids,'note':note}
    args.output_dir.mkdir(parents=True,exist_ok=True)
    stamp=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    catalog={'captured_at':stamp,'codex':{'source':'seat-corrected 12-model inventory from task roster/addendum','ids':CODEX_MODELS},'claude':{'source':'13-model account inventory from task roster/addendum','ids':CLAUDE_MODELS}}
    model_map={'generated_at':stamp,'benchmark_summary':'bench/summary-hard.json','benchmark_coverage':{'codex_models':12,'codex_questions_each':5,'claude_models':4,'claude_questions_each':5,'grade_join':s.get('grade_join')},'tiers':out,
      'selection_inputs':{'summary':args.summary.name,'selection_rule':'per provider and tier, choose the lowest measured cost among models with mean score within 0.2 points of the best; security-critical candidates must meet the listed floor','security_floor':{k:sorted(v) for k,v in SECURITY_FLOOR.items()}},
      'policy_note':'Suggestions only. Roster model pins, model_guard, host-tool requirements, provider headroom, and human rules decide the actual launch. The final calibration artifact retains identity parameters when fitted calibration does not improve family-holdout minority metrics.'}
    (args.output_dir/'catalogues.json').write_text(json.dumps(catalog,indent=2,sort_keys=True)+'\n')
    (args.output_dir/'model-tiers.json').write_text(json.dumps(model_map,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'catalogue_counts':{'codex':12,'claude':13},'tiers':{t:{p:{'model':x['model'],'benchmark_top':x['benchmark_top']} for p,x in d.items()} for t,d in out.items()}},indent=2,sort_keys=True))
    return 0
if __name__=='__main__':raise SystemExit(main())
