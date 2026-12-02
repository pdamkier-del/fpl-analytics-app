"""Project completed Experiment Lab runs using the existing archived scorers."""

import argparse
from collections import Counter
import json
from pathlib import Path

from model_lab.engine import builder
from model_lab.engine.archive import file_sha
from model_lab.engine.contracts import canonical, digest, require
from model_lab.engine.operators import MATCH, WEEK
from model_lab.engine.weight_expression import FROZEN_V3, compile_weights
from model_lab.engine.workspace import signed_result
from model_lab.experiments import manifest
from model_lab.experiments.compare import freeze_common, sufficient_coverage, summarize
from model_lab.experiments.design import ablation
from model_lab.experiments.log import FINAL, Log, put, read_record
from model_lab.experiments.sensitivity import score_curve
from model_lab.experiments.uncertainty import intervals
from model_lab.site.evaluation import RETROSPECTIVE_PAIR, pair_losses

SCHEMA = 'fpl.model-lab.experiment-log/1.0'
EVALUATION = 'fpl.model-lab.experiment-evaluation/1.0'
TARGETS = tuple(manifest.METRICS)
MODULES = ('compare.py','design.py','sensitivity.py','uncertainty.py','report.py',
           '../site/evaluation.py','../site/historical_scores.py')


def code_hashes():
    root=Path(__file__).parent
    return {name:file_sha(root/name) for name in MODULES}


def historical_projection(spec, completed, anchor):
    weeks=spec['proposal']['weeks']
    roster,original=manifest.fixed_population(anchor,weeks)
    require(spec['dataset']['roster_sha256']==digest(roster),'Changed historical roster')
    prior={s['origin']:s for s in anchor['sources'] if s['gw'] in weeks}
    projections,scored={},{}
    for arm,result in completed:
        data=result['scores']
        identity=str(arm['ordinal'])
        require(all(data[k]==anchor[k] for k in ('row_fields','targets','evaluator','season','split','class','label_revision',
                                                  'review','log_loss_epsilon','label_observed_at')),
                'Historical experiment mixes scorers, evidence classes, or outcomes')
        require([row[:-1] for row in data['rows']]==[row[:-1] for row in original],
                'Candidate rows do not share the verified reference roster, outcomes and forecasts')
        sources=[]
        for source in data['sources']:
            baseline=prior[source['origin']]
            receipt=source.get('candidate_receipt')
            require({k:v for k,v in source.items() if k!='candidate_receipt'}==baseline,
                    'Candidate inputs, cutoff or final labels changed')
            if receipt is not None:
                require(receipt['configuration']==arm['request']['configuration'] and
                        receipt['runtime']==spec['binding']['runtime'] and receipt['reference_replay']==baseline['receipt']['id'],
                        'Candidate configuration or runtime differs')
                active=receipt
            else:
                branch='reference' if result['side']=='values' else 'no-joint-roles'
                active=baseline['receipt']['arms'][branch]
                require(active['configuration']=={k:v for k,v in arm['request']['configuration'].items() if k!='operator'},
                        'Only the two archival configurations can be reused without a candidate receipt')
            sources.append({'gw':source['gw'],'origin':source['origin'],'receipt':active.get('id',baseline['receipt']['id']),
                            **{k:active[k] for k in ('configuration_sha256','forecast_sha256','scenario_sha256','audit_sha256')}})
        require([s['origin'] for s in sources]==list(prior),'Incomplete set of historical origin receipts')
        cells=[r[data['row_fields'].index(result['side'])] for r in data['rows']]
        scored[identity]=cells
        projections[identity]={'sources':sources,'probabilities_and_means':[
            None if row is None else [row[t]['p'] if t in row else None for t in TARGETS] for row in cells]}
    return roster,prior,projections,scored


def _loss_rows(roster,scored,truth,sources,metric,target,selected):
    result=[]
    field='mse' if metric=='rmse' else 'p' if metric=='probability' else metric
    source_metric='mse' if metric=='rmse' else metric
    for i in selected:
        row=roster[i]
        source=sources[row['origin']]
        cell=(scored[i] or {}).get(target)
        observation=(truth[i] or {}).get(target)
        require(cell is None or observation is not None and cell['y']==observation['y'],
                'Scored outcome differs from the frozen observation')
        result.append({'season':source['season'],'origin':row['origin'],'fixture':row['fixture'],'uuid':row['uuid'],
                       'target':target,'unit':source['target_ports'][target]['unit'],'metric':source_metric,
                       'class':source['class'],'split':'development_diagnostic','grain':source['grain'],
                       'label_revision':source['label_revision'],'cohort':source['cohort'],'inputs':source['inputs'],
                       'cutoff':source['cutoff'],'deadline':source['deadline'],'target_spec':source['targets'],
                       'lead':source['lead'],'actual':observation['y'] if observation else None,
                       'loss':cell[field] if cell else None})
    return result


def historical_analysis(spec,roster,sources,scored,anchor):
    proposal=spec['proposal']
    limit=proposal['minimum_coverage']
    agg=proposal['aggregation']
    selected=[i for i,row in enumerate(roster) if manifest.population_match(row,proposal['filters'])]
    require(digest([roster[i] for i in selected])==spec['dataset']['population_sha256'],
            'Changed selected historical cohort')
    sources={key:{**value,'target_ports':anchor['targets']} for key,value in sources.items()}
    offsets=list(sources)
    if '0' not in scored or len(scored)<2:
        return {'status':'reference_or_candidate_missing','metrics':{},'intervals':{},'factorial':'blocked_no_combined_operator'}
    complete=len(scored)==len(spec['attempts'])
    breakdown={}
    for target,metrics in manifest.METRICS.items():
        for metric in metrics:
            name=f'{target}.{metric}'
            ref=_loss_rows(roster,scored['0'],scored['0'],sources,metric,target,selected)
            pairs={arm:pair_losses(ref,_loss_rows(roster,rows,scored['0'],sources,metric,target,selected),
                                  contract=RETROSPECTIVE_PAIR) for arm,rows in scored.items() if arm!='0'}
            summary=summarize(pairs,metric=metric,aggregation=agg)
            # Blank summary scores on an inadequate intersection. Counts remain visible.
            covers=all(origin in summary['origin_eligible'] for origin in offsets) and sufficient_coverage(summary,limit)
            info={'status':'descriptive' if covers and complete else 'insufficient_coverage' if not covers else 'incomplete_grid',
                  'summary':summary}
            if name==proposal['metric'] and covers and complete:
                common=freeze_common(pairs)
                numeric={str(a['ordinal']):a['value'] for a in spec['attempts'][1:] if a['value'] is not None}
                disabled={str(a['ordinal']):'fælles rolletildeling' for a in spec['attempts'][1:] if a['value'] is None}
                if numeric:
                    info['sensitivity']=score_curve({k:common[k] for k in numeric},parameter='strength',
                        reference_value=.5,candidate_values=numeric,metric=metric,aggregation=agg,minimum_coverage=limit)
                if disabled:
                    info['ablation']=ablation({k:common[k] for k in disabled},removed_terms=disabled,
                        metric=metric,aggregation=agg,minimum_coverage=limit)
                settings=spec['policy']['uncertainty']
                if proposal['weeks']!=list(range(proposal['weeks'][0],proposal['weeks'][-1]+1)):
                    info['uncertainty']={'status':'nonconsecutive_origins','intervals':{}}
                else:
                    status=intervals(pairs,metric=metric,origin_order=offsets,aggregation=agg,minimum_coverage=limit,
                                     **{k:settings[k] for k in ('block','seed','draws','alpha')})
                    info['uncertainty']={k:v for k,v in status.items() if k!='summary'}
            breakdown[name]=info
    return {'status':'descriptive' if complete else 'incomplete_grid','metrics':breakdown,
            'factorial':'blocked_no_combined_operator',
            'manual_conclusion':'Udviklingsdiagnostik på oktoberorigins. En fremadrettet evaluering kræver nye data.'}


def ts_projection(spec,completed):
    result={}
    start=spec['dataset']['start_players']
    baseline=None
    for arm,run in completed:
        compiled=compile_weights(arm['request']['function'])
        plan=run['plan']
        require(run['schema']==builder.RESULT and run['runtime']==spec['binding']['runtime']
                and plan['forecast']==spec['dataset']['origin'] and plan['manager']==spec['dataset']['start_sha256']
                and plan['horizon']==spec['dataset']['weeks'] and plan['weights']==list(compiled['weights'])
                and run['function_id']==compiled['sha256'] and run['id']==digest({k:v for k,v in run.items() if k!='id'}),
                'Unexpected TS experiment result identity')
        require(len(run['shortlist'])==len(FROZEN_V3) and all(t['weights']==list(FROZEN_V3[i:])
                    for i,t in enumerate(run['shortlist'])),'TS shortlist changed')
        if baseline is None:
            baseline=run
        require(run['shortlist']==baseline['shortlist'] and all(run['artifacts'][key]==baseline['artifacts'][key]
                for key in (MATCH,WEEK)), 'TS arm changed upstream stages or shortlist')
        roster=set(start)
        entries=[]
        for row,penalty in zip(plan['path'],run['uncertainty_penalties'],strict=True):
            require(set(row['outgoing'])<=roster and not set(row['incoming']) & roster and
                    len(row['outgoing'])==len(row['incoming'])==row['transfers'],'Invalid squad transition')
            roster=(roster-set(row['outgoing']))|set(row['incoming'])
            require(len(roster)==15,'TS roster has wrong size')
            entries.append({**row,'squad':sorted(roster),'uncertainty':penalty})
        result[str(arm['ordinal'])]={'run':run,'path':entries}
    return result


def ts_analysis(spec,projections):
    ref=projections.get('0')
    complete=len(projections)==len(spec['attempts'])
    stability={}
    decisions=lambda row: (row['outgoing'],row['incoming'])
    if complete and ref is not None:
        numeric=sorted((a['value'],str(a['ordinal'])) for a in spec['attempts'] if a['value'] is not None)
        for key,arm in projections.items():
            pair=list(zip(ref['path'],arm['path'],strict=True))
            stability[key]={'same_actions':sum(decisions(a)==decisions(b) for a,b in pair),
                            'same_squads':sum(a['squad']==b['squad'] for a,b in pair),
                            'changed_gws':[b['gw'] for a,b in pair if decisions(a)!=decisions(b)],
                            'transfers':sum(x['transfers'] for x in arm['path']),
                            'hits':sum(x['official_hit_points'] for x in arm['path']),
                            'uncertainty':sum(x['uncertainty'] for x in arm['path'])}
        adjacent=[{'left':x1,'right':x2,'same_actions':sum(decisions(a)==decisions(b) for a,b in
                    zip(projections[k1]['path'],projections[k2]['path'],strict=True))}
                  for (x1,k1),(x2,k2) in zip(numeric,numeric[1:])]
    else:
        adjacent=[]
    return {'status':'forecast_response_only' if complete else 'incomplete_grid','stability':stability,'adjacent':adjacent,
            'settlement':'blocked_missing_rolling_ts_inputs',
            'manual_conclusion':'Følsomhed på ét arkiveret forecast og syntetisk starttrup. Forslaget er chipfrit.'}


def document(log,history_path=None):
    spec=log.manifest
    require(spec['schema']==manifest.SCHEMA and len(log.latest)==len(spec['attempts']) and
            all(e['status'] in FINAL for e in log.latest.values()),'The experiment still has unrecorded attempts')
    completed=[(a,log.result(log.latest[a['ordinal']])) for a in spec['attempts']
               if log.latest[a['ordinal']]['status']=='complete']
    if spec['proposal']['kind']=='mm':
        require(history_path is not None,'The original October score archive is required')
        history=manifest.history_anchor(history_path)
        roster,sources,projections,scored=historical_projection(spec,completed,history)
        analysis=historical_analysis(spec,roster,sources,scored,history)
    else:
        projections=ts_projection(spec,completed)
        analysis=ts_analysis(spec,projections)
    requests={str(i):e['artifact'] for i,e in log.latest.items() if e['status']=='complete'}
    evaluation={'schema':EVALUATION,'experiment':log.identity,'artifacts':requests,'analysis':analysis,
                'code_sha256':code_hashes()}
    benchmark=log.path/'cache-measurement.json'
    body={'schema':SCHEMA,'id':log.identity,'manifest':canonical(spec).decode(),
          'events':[canonical(e).decode() for e in log.events],'output':projections,'targets':list(TARGETS),
          'evaluation':{**evaluation,'id':digest(evaluation)},'cache':read_record(benchmark) if benchmark.is_file() else None}
    return body


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--history',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--signing-key',type=Path)
    args=parser.parse_args()
    log=Log(args.run,read_record(args.run/'manifest.json'))
    report=document(log,args.history)
    put(args.out,signed_result(report,args.signing_key) if args.signing_key else report)
    print(json.dumps({'experiment':report['id'],'evaluation':report['evaluation']['id'],'attempts':dict(Counter(
        event['status'] for event in log.latest.values()))},sort_keys=True),flush=True)


if __name__=='__main__':
    main()
