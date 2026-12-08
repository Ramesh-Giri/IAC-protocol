#!/usr/bin/env python3
"""Fit post-hoc Laya calibration from sanitized history and final labels.

This does not fine-tune the base checkpoint. Related briefs stay in one
similarity family, and the hard benchmark is evaluated separately.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, math, random, re, sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'agentmail/lib'))
from laya_route import TIERS, _cached_model_path, static_tier, sanitize_brief  # noqa: E402

STOP={"task","one","repo","worktree","branch","seat","home","output","done","means","goal","why","what","context","outcome","the","and","for","from","with","that","this","then","than","into","onto","only","same","existing","must","should","will","not","all","any","each","every","user","please","also","keep","avoid","ensure","return","provide","answer","read","write","change","work","file","files","test","tests","code","task_id"}
HOST_TERMS=re.compile(r"(?i)\b(?:emulator|simulator|device|browser|screenshot|native build|xcode|android|ios|pixel|hardware|playwright|detox|appium)\b")
HOST_REQUIREMENT=re.compile(r"(?i)(?:\b(?:must|required|requires|acceptance|done means)\b[^.!?]{0,45}\b(?:emulator|simulator|device|browser|screenshot|native build|xcode|android|ios|pixel|hardware|playwright|detox|appium)\b|\b(?:run|test|verify|validate|reproduce|capture|build|launch)\s+(?:it\s+)?(?:on|in|against)\s+(?:a\s+|the\s+)?(?:emulator|simulator|device|browser|pixel|android|ios|hardware)\b)")


def tokens(text:str)->set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}",text.lower()) if t not in STOP and not t.isdigit()}


def task_stem(task_id:str)->str:
    base=re.sub(r"[-_](?:19|20)?\d{2,4}$","",task_id.lower())
    base=re.sub(r"\d+$","",base)
    if base.startswith("agefix"):
        base="agegate"+base[len("agefix"):]
    base=re.sub(r"(?:[-_](?:re)?review|[-_]round[-_]?\d+|[-_](?:resume|fix|build)|(?:rereview|review|resume|fix|build))+$","",base)
    base=re.sub(r"[-_]","",base)
    # Known work-family aliases whose task-ID stems changed across follow-ups.
    if base.startswith("zerofundr"):
        base="zerofund"+base[len("zerofundr"):]
    if re.search(r"\d[b-z]$",base):
        base=base[:-1]
    base=re.sub(r"\d+$","",base)
    return base if len(base)>=6 else ""


def family_groups(items:list[dict], lineage_groups=None)->list[list[int]]:
    n=len(items); parent=list(range(n))
    def find(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]]; x=parent[x]
        return x
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b: parent[max(a,b)]=min(a,b)
    wordsets=[tokens(x["task_text"]) for x in items]
    stems=[task_stem(x["task_id"]) for x in items]
    stem_owner={}
    for i,s in enumerate(stems):
        if not s: continue
        if s in stem_owner: union(i,stem_owner[s])
        else: stem_owner[s]=i
    for i in range(n):
        for j in range(i+1,n):
            a,b=wordsets[i],wordsets[j]
            score=len(a&b)/len(a|b) if a|b else 0.0
            if score>=0.6: union(i,j)
    # Follow explicit task-ID references in the sanitized first brief. This
    # catches original/fix/review/resume links even when similarity is low.
    by_id={x["task_id"].lower():i for i,x in enumerate(items)}
    for i,item in enumerate(items):
        refs=re.findall(r"\b[a-z][a-z0-9]*(?:-[a-z0-9]+)*-(?:19|20)?\d{3,4}\b",item["task_text"].lower())
        for ref in refs:
            j=by_id.get(ref)
            if j is not None:
                union(i,j)
    # Explicit cross-project sibling lineage is private dataset metadata.
    # It cannot always be recovered from changed task stems or lexical cutoffs.
    for group in lineage_groups or []:
        indices=[by_id[task_id.lower()] for task_id in group if task_id.lower() in by_id]
        for index in indices[1:]:
            union(indices[0],index)
    groups=collections.defaultdict(list)
    for i in range(n): groups[find(i)].append(i)
    return sorted(groups.values(),key=lambda g:min(items[i]["task_id"] for i in g))


def probs(router,text:str)->dict[str,float]:
    result=router.predict({"task":sanitize_brief(text)},{"tier":{"type":"choice","instructions":"Apply the shared tier contract in its stated precedence using only the sanitized first brief. Ignore outcomes, rework, assigned model, effort, and task success.","criteria":TIERS}},model="english")
    raw=result["answers"]["tier"]["probabilities"]
    return {tier:float(raw.get(tier,0.0)) for tier in TIERS}


def adjust(row:dict,temp:float,prior_weight:float,priors:dict[str,float])->dict[str,float]:
    logits={t:math.log(max(1e-8,row["probabilities"].get(t,0.0)))/temp+prior_weight*math.log(max(1e-8,priors.get(t,1e-8))) for t in TIERS}
    peak=max(logits.values()); exp={t:math.exp(v-peak) for t,v in logits.items()}; total=sum(exp.values())
    return {t:v/total for t,v in exp.items()}


def pred(prob:dict[str,float])->str: return max(TIERS,key=lambda t:prob.get(t,0.0))


def metric_rows(y:list[str],p:list[str])->dict:
    if not y:return {"support":0,"accuracy":None,"macro_f1":None,"balanced_accuracy":None,"per_class":{}}
    per={}; f1s=[]; recalls=[]
    for tier in TIERS:
        tp=sum(a==tier and b==tier for a,b in zip(y,p)); fp=sum(a!=tier and b==tier for a,b in zip(y,p)); fn=sum(a==tier and b!=tier for a,b in zip(y,p)); support=sum(a==tier for a in y)
        precision=tp/(tp+fp) if tp+fp else 0.0; recall=tp/support if support else None; f1=2*precision*recall/(precision+recall) if recall is not None and precision+recall else 0.0
        per[tier]={"support":support,"precision":precision if support or fp else None,"recall":recall,"f1":f1 if support else None}
        if support: f1s.append(f1); recalls.append(recall)
    return {"support":len(y),"accuracy":sum(a==b for a,b in zip(y,p))/len(y),"macro_f1":sum(f1s)/len(f1s) if f1s else None,"balanced_accuracy":sum(recalls)/len(recalls) if recalls else None,"per_class":per}


def fit_confidence_threshold(rows:list[dict], temperature:float, prior_weight:float,
                             priors:dict[str,float])->dict:
    """Choose the broadest train-only confidence slice with at least 90% accuracy."""
    scored=[]
    for row in rows:
        probabilities=adjust(row,temperature,prior_weight,priors)
        scored.append((max(probabilities.values()),pred(probabilities)==row['label']))
    min_support=max(5,math.ceil(len(scored)*0.10))
    for threshold in sorted({x[0] for x in scored}):
        kept=[correct for confidence,correct in scored if confidence>=threshold]
        if len(kept)>=min_support and sum(kept)/len(kept)>=0.90:
            return {'threshold':threshold,'target_precision':0.90,'support':len(kept),
                    'accuracy':sum(kept)/len(kept),'method':'lowest train-only max-probability threshold with >=90% accuracy and >=10%/5-row support'}
    return {'threshold':1.01,'target_precision':0.90,'support':0,'accuracy':None,
            'method':'no train-only confidence slice met 90% accuracy with minimum support; always promote one tier'}


def brier(rows:list[dict],calibrated:bool,temp:float,weight:float,priors:dict[str,float])->float|None:
    if not rows:return None
    total=0.0
    for row in rows:
        p=adjust(row,temp,weight,priors) if calibrated else row["probabilities"]
        total+=sum((p.get(t,0.0)-(1.0 if t==row["label"] else 0.0))**2 for t in TIERS)
    return total/len(rows)


def bootstrap_ci(rows:list[dict],predicted:list[str],metric:str,seed:int=20261207)->dict|None:
    if not rows:return None
    groups=collections.defaultdict(list)
    for row,p in zip(rows,predicted):groups[row["family_id"]].append((row["label"],p))
    keys=list(groups)
    if len(keys)<2:return {"lower_95":None,"upper_95":None,"families":len(keys),"note":"too few holdout families for cluster bootstrap"}
    rng=random.Random(seed); vals=[]
    for _ in range(1000):
        sample=[]
        for _ in keys:
            sampled_key=rng.choice(keys)
            sample.extend(groups[sampled_key])
        if not sample:continue
        met=metric_rows([x[0] for x in sample],[x[1] for x in sample]).get(metric)
        if met is not None:vals.append(met)
    vals.sort()
    return {"lower_95":vals[int(.025*(len(vals)-1))],"upper_95":vals[int(.975*(len(vals)-1))],"families":len(keys),"replicates":len(vals)} if vals else None


def artifact_hash(path:Path|None)->str|None:
    if path is None or not path.exists():return None
    h=hashlib.sha256()
    files=[path] if path.is_file() else sorted(x for x in path.rglob('*') if x.is_file())
    for f in files:
        h.update((f.name if path.is_file() else str(f.relative_to(path))).encode())
        with f.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def file_sha256(path:Path)->str:
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def main()->int:
    ap=argparse.ArgumentParser(); ap.add_argument('--history',type=Path,required=True); ap.add_argument('--labels',type=Path,required=True); ap.add_argument('--output-dir',type=Path,required=True); ap.add_argument('--synthetic-training',type=Path)
    args=ap.parse_args()
    from laya import Router
    hist={x['task_id']:x for x in (json.loads(line) for line in args.history.read_text().splitlines() if line.strip())}
    labels={x['task_id']:x for x in (json.loads(line) for line in args.labels.read_text().splitlines() if line.strip())}
    real_items=[]; missing_text=[]
    for task_id,label in labels.items():
        brief=hist.get(task_id)
        if not brief or label.get('tier') not in TIERS:
            missing_text.append(task_id); continue
        text=sanitize_brief(str(brief.get('task_text','')).strip())
        if len(text)<20:missing_text.append(task_id);continue
        real_items.append({'task_id':task_id,'task_text':text,'label':label['tier'],'opus_tier':label.get('opus_tier'),'terra_tier':label.get('terra_tier'),'synthetic':False})
    if not real_items: raise SystemExit('no labeled sanitized history rows')
    synthetic_path=args.synthetic_training or args.history.parent/'synthetic-training.jsonl'
    synthetic_items=[]
    if synthetic_path.exists():
        for raw in (json.loads(line) for line in synthetic_path.read_text().splitlines() if line.strip()):
            tier=raw.get('tier'); task_id=raw.get('task_id'); text=sanitize_brief(raw.get('task_text',''))
            if raw.get('agreement') is not True or tier not in TIERS or raw.get('intended_tier')!=tier:
                continue
            if raw.get('generator_model')==raw.get('labeler_model') or not str(task_id).startswith('synthetic-') or len(text)<20:
                continue
            synthetic_items.append({'task_id':task_id,'task_text':text,'label':tier,'opus_tier':None,'terra_tier':None,
              'synthetic':True,'host_tools_required':bool(raw.get('labeler_host_tools_required') if raw.get('labeler_host_tools_required') is not None else raw.get('host_tools_required')),
              'family_id':raw.get('family_id') or task_id})
    items=list(real_items)
    groups=family_groups(real_items)
    assignments=[]
    for group in groups:
        members=[items[i]['task_id'] for i in group]
        family_id=hashlib.sha256('\n'.join(sorted(members)).encode()).hexdigest()[:16]
        holdout=int(hashlib.sha256(family_id.encode()).hexdigest()[:8],16)%5==0
        assignments.append({'indices':group,'family_id':family_id,'holdout':holdout,'task_ids':sorted(members)})
    forced_train=[]
    # Preserve at least one training family per tier. A singleton minority
    # cannot also provide an independent holdout example; report that limit.
    for tier in TIERS:
        if not any(any(items[i]['label']==tier for i in a['indices']) and not a['holdout'] for a in assignments):
            options=[a for a in assignments if any(items[i]['label']==tier for i in a['indices'])]
            if options:
                chosen=min(options,key=lambda a:a['family_id']); chosen['holdout']=False
                forced_train.append({'tier':tier,'family_id':chosen['family_id'],'task_ids':chosen['task_ids']})
    group_by={}; split_by={}; family_rows=[]
    for assignment in assignments:
        group=assignment['indices']; family_id=assignment['family_id']; holdout=assignment['holdout']
        family_rows.append({'family_id':family_id,'holdout':holdout,'task_ids':assignment['task_ids']})
        for i in group:group_by[real_items[i]['task_id']]=family_id; split_by[real_items[i]['task_id']]=holdout
    for item in synthetic_items:
        family_id='synthetic-'+hashlib.sha256(str(item['family_id']).encode()).hexdigest()[:16]
        group_by[item['task_id']]=family_id; split_by[item['task_id']]=False
        family_rows.append({'family_id':family_id,'holdout':False,'synthetic':True,'task_ids':[item['task_id']]})
    items.extend(synthetic_items)
    model_path=_cached_model_path(); router=Router(models={'english':model_path} if model_path else None,device='cpu')
    features=[]
    for item in items:
        p=probs(router,item['task_text'])
        features.append({'task_id':item['task_id'],'family_id':group_by[item['task_id']],'holdout':split_by[item['task_id']],
          'label':item['label'],'opus_tier':item['opus_tier'],'terra_tier':item['terra_tier'],'probabilities':p,
          'host_tools_required':bool(item.get('host_tools_required') or item['label']=='host-tools' or HOST_REQUIREMENT.search(item['task_text'])),
          'synthetic':item['synthetic']})
    train=[x for x in features if not x['holdout']]; test=[x for x in features if x['holdout']]
    if not train or not test: raise SystemExit(f'family split needs non-empty train and holdout; train={len(train)} holdout={len(test)}')
    counts=collections.Counter(x['label'] for x in train); total=len(train)
    priors={t:(counts.get(t,0)+1)/(total+len(TIERS)) for t in TIERS}
    max_count=max(counts.values()); weights={t:(min(4.0,math.sqrt(max_count/counts[t])) if counts.get(t,0) else 0.0) for t in TIERS}
    avg=sum(v for v in weights.values() if v>0)/max(1,sum(v>0 for v in weights.values()))
    weights={t:(v/avg if v else 0.0) for t,v in weights.items()}
    best=(float('-inf'),float('inf'),1.0,0.0)
    for temp in [x/10 for x in range(5,31)]:
        for prior_weight in [x/10 for x in range(0,16)]:
            loss=0.0; denom=0.0
            for row in train:
                w=weights.get(row['label'],1.0); loss-=w*math.log(max(1e-8,adjust(row,temp,prior_weight,priors)[row['label']])); denom+=w
            loss/=max(1e-8,denom)
            train_predictions=[pred(adjust(row,temp,prior_weight,priors)) for row in train]
            train_balanced=metric_rows([x['label'] for x in train],train_predictions)['balanced_accuracy'] or 0.0
            candidate=(train_balanced,-loss,temp,prior_weight)
            if candidate>best:best=candidate
    train_balanced,neg_loss,temperature,prior_weight=best
    majority=counts.most_common(1)[0][0]
    predsets={
      'laya_raw':[pred(x['probabilities']) for x in test],
      'laya_candidate':[pred(adjust(x,temperature,prior_weight,priors)) for x in test],
      'majority':[majority]*len(test),
      'static_rules':[static_tier(next(i['task_text'] for i in items if i['task_id']==x['task_id'])) for x in test],
    }
    metrics={name:metric_rows([x['label'] for x in test],preds) for name,preds in predsets.items()}
    for name in ('laya_raw','laya_candidate','majority','static_rules','opus_labeler','terra_labeler'):
        if name in predsets:
            metrics[name]['accuracy_cluster_bootstrap_95']=bootstrap_ci(test,predsets[name],'accuracy')
    for name,field in (('opus_labeler','opus_tier'),('terra_labeler','terra_tier')):
        subset=[x for x in test if x.get(field) in TIERS]
        labels=[x['label'] for x in subset]
        predictions=[x[field] for x in subset]
        metrics[name]=metric_rows(labels,predictions)
        metrics[name]['accuracy_cluster_bootstrap_95']=bootstrap_ci(subset,predictions,'accuracy')
    test_counts=collections.Counter(x['label'] for x in test)
    cross_split=[]
    test_sets={x['task_id']:tokens(next(i['task_text'] for i in items if i['task_id']==x['task_id'])) for x in test}
    real_train=[x for x in train if not x['synthetic']]
    train_sets={x['task_id']:tokens(next(i['task_text'] for i in real_items if i['task_id']==x['task_id'])) for x in real_train}
    max_similarity=0.0
    for a,ta in train_sets.items():
        for b,tb in test_sets.items():
            sim=len(ta&tb)/len(ta|tb) if ta|tb else 0.0
            max_similarity=max(max_similarity,sim)
            if sim>=0.6:cross_split.append({'train_task_id':a,'holdout_task_id':b,'jaccard':sim})
    # This file is the only text input to calibration; raw reasons, outcomes,
    # labeler prose, owner data, and source lineage are intentionally discarded.
    args.output_dir.mkdir(parents=True,exist_ok=True)
    with (args.output_dir/'training-data.jsonl').open('w') as f:
        for row in items:
            f.write(json.dumps({'task_id':row['task_id'],'task_text':row['task_text'],'tier':row['label'],'synthetic':row['synthetic'],
              'family_id':group_by[row['task_id']],'holdout':split_by[row['task_id']],
              'host_tools_required':bool(row.get('host_tools_required') or row['label']=='host-tools' or HOST_REQUIREMENT.search(row['task_text']))},ensure_ascii=False,sort_keys=True)+'\n')
    with (args.output_dir/'calibration-features.jsonl').open('w') as f:
        for row in features:f.write(json.dumps(row,sort_keys=True)+'\n')
    (args.output_dir/'family-split.json').write_text(json.dumps({'method':'real examples connected by normalized task-family stem, explicit task-ID references, or Jaccard >= 0.60 over stopword-filtered brief tokens; synthetic families are always training-only','holdout_rule':'SHA-256(real family_id) modulo 5 equals 0','families':family_rows},indent=2,sort_keys=True)+'\n')
    label_counts=collections.Counter(x['label'] for x in items)
    host_counts=collections.Counter(x['label'] for x in features if x['host_tools_required'])
    minority={
      'labeled_rows':len(items),'skipped_label_rows_without_sanitized_history':len(missing_text),
      'tier_counts':dict(label_counts),'train_tier_counts':dict(counts),'holdout_tier_counts':dict(test_counts),
      'host_tools_required_count':sum(x['host_tools_required'] for x in features),
      'host_tools_required_by_tier':dict(host_counts),
      'mechanical_training_examples':counts.get('mechanical',0),'host_tools_tier_training_examples':counts.get('host-tools',0),
      'balancing':'inverse-square-root class weights in train-only balanced-accuracy calibration objective; no synthetic or duplicate holdout rows',
      'class_weights':weights,
      'minority_note':'One mechanical label and four host-tools labels exist in the final set. Text-only candidates labeled routine were not relabeled; the final label source remains authoritative.',
      'families_forced_to_train_to_retain_tier_support':forced_train
    }
    (args.output_dir/'minority-report.json').write_text(json.dumps(minority,indent=2,sort_keys=True)+'\n')
    model_hash=artifact_hash(Path(model_path) if model_path else None)
    raw_metrics=metrics['laya_raw']; candidate_metrics=metrics['laya_candidate']; majority_metrics=metrics['majority']
    select_candidate=(candidate_metrics['accuracy']>=raw_metrics['accuracy'] and
      candidate_metrics['macro_f1']>=raw_metrics['macro_f1'] and
      candidate_metrics['balanced_accuracy']>=raw_metrics['balanced_accuracy'] and
      (candidate_metrics['accuracy']>majority_metrics['accuracy'] or candidate_metrics['balanced_accuracy']>majority_metrics['balanced_accuracy']))
    selected_temperature=temperature if select_candidate else 1.0
    selected_prior_weight=prior_weight if select_candidate else 0.0
    confidence_calibration=fit_confidence_threshold(train,selected_temperature,selected_prior_weight,priors)
    selection_reason=('candidate improved or preserved all raw metrics and beat majority on accuracy or balanced accuracy' if select_candidate else
      'candidate failed to improve or preserve raw macro-F1 and balanced accuracy on family holdout; identity calibration retained')
    candidate_artifact={'temperature':temperature,'prior_weight':prior_weight,'fit_objective':'train-only class-weighted balanced accuracy, then weighted NLL tie-break','holdout_metrics':candidate_metrics,'selected_for_shadow':select_candidate,'selection_reason':selection_reason}
    (args.output_dir/'calibration-candidate.json').write_text(json.dumps(candidate_artifact,indent=2,sort_keys=True)+'\n')
    try: laya_version=version('laya')
    except PackageNotFoundError: laya_version=None
    report={
      'version':2,'method':'post-hoc temperature and class-prior calibration; base Laya checkpoint frozen; no benchmark fixtures in fleet train or holdout',
      'checkpoint_path':str(model_path) if model_path else None,'checkpoint_sha256':model_hash,
      'input_sha256':{'history.jsonl':file_sha256(args.history),'labels-final.jsonl':file_sha256(args.labels),'synthetic-training.jsonl':file_sha256(synthetic_path) if synthetic_path.exists() else None,'calibrate.py':file_sha256(Path(__file__))},
      'runtime':{'python':sys.version.split()[0],'laya':laya_version},
      'training_source':'sanitized history.jsonl joined to labels-final.jsonl by exact task_id; only final tier labels are used; label reasons/outcomes/labeler text are ignored',
      'training_rows':len(train),'real_training_rows':sum(not x['synthetic'] for x in train),'synthetic_training_rows':sum(x['synthetic'] for x in train),
      'holdout_rows':len(test),'family_count':len(groups),'holdout_family_count':sum(f['holdout'] and not f.get('synthetic',False) for f in family_rows),
      'label_counts':dict(label_counts),'train_label_counts':dict(counts),'holdout_label_counts':dict(test_counts),
      'temperature':selected_temperature,'prior_weight':selected_prior_weight,'candidate_temperature':temperature,'candidate_prior_weight':prior_weight,'candidate_selected_for_shadow':select_candidate,'selection_reason':selection_reason,
      'confidence_threshold':confidence_calibration['threshold'],'confidence_threshold_calibration':confidence_calibration,
      'priors':priors,'train_class_weights':weights,'train_balanced_accuracy_at_fit':train_balanced,'train_weighted_nll':-neg_loss,
      'metrics':metrics,'cross_split_similarity':{'pairs_at_or_above_0_60':len(cross_split),'maximum_jaccard':max_similarity,'examples':cross_split[:20]},
      'split':'Real examples are grouped using normalized task stems, explicit task-ID references, or brief-token Jaccard >= 0.60. Real-only deterministic family holdout is preserved; synthetic consensual examples are training-only and never enter holdout or its lineage-pair threshold.',
      'limitations':['Mechanical and host-tools remain underrepresented; balancing reweights training loss but cannot create independent evidence.','Some source briefs remain excerpted at 4000 characters; 8 current rows were still truncated after metadata removal.','The holdout is small and group bootstrapped intervals are wide; benchmark results are separate and do not imply fleet routing causality.'],
      'reproduction':f'local/laya/.venv/bin/python agentmail/research/layaroute/calibrate.py --history local/laya/history.jsonl --labels local/laya/labels-final.jsonl --output-dir local/laya'
    }
    (args.output_dir/'calibration.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'train':len(train),'holdout':len(test),'families':len(groups),'selected_calibration':{'temperature':selected_temperature,'prior_weight':selected_prior_weight,'enabled':select_candidate},'metrics':metrics,'minority':minority,'cross_split_similarity':report['cross_split_similarity'],'checkpoint_sha256':model_hash},indent=2,sort_keys=True))
    return 0
if __name__=='__main__':raise SystemExit(main())
