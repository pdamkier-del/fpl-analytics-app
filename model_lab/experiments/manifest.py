"""Bind a bounded Experiment Lab proposal to the established archive and runner."""

import re
from copy import deepcopy

from model_lab.engine import builder, historical_role
from model_lab.engine.archive import file_sha, read
from model_lab.engine.contracts import canonical, digest, integer, keys, real, require, timestamp
from model_lab.engine.historical import GWS, MODEL, RUNTIME
from model_lab.engine.historical_worker import ROLE_OPERATOR, role_configuration
from model_lab.engine.operators import WEIGHTED_PLAN
from model_lab.engine.weight_expression import SCHEMA as FUNCTION_SCHEMA, blend, power
from model_lab.engine.workspace import runtime_key
from model_lab.site.evaluation import EVALUATOR

REQUEST = 'fpl.model-lab.experiment-proposal/1.0'
SCHEMA = 'fpl.model-lab.experiment/1.0'
HISTORY_SHA = '69c2cdbee1a517b52016dfa166f65c56fecf2b0da899313b15759e549feb823f'
HISTORY_FIELDS = ('gw','origin','cutoff','deadline','inputs','cohort','forecast','eligible','matched')
METRICS = {'start':('brier','log_loss'), 'zero':('probability','brier','log_loss'),
           'minutes':('mae','rmse','bias'), 'points':('mae','rmse','bias')}
RESPONSE = ('transfers','hits','free_transfers','squad_changes','xp','uncertainty')
FILTERS = ('player','team','position','role')
LIMIT = 12


def history_anchor(path):
    require(file_sha(path)==HISTORY_SHA,'Expected the previously verified October scoring projection')
    return read(path)


def population_match(row, selection):
    return all(value is None or (row['role'] or 'ukendt' if key=='role' else row['id' if key=='player' else key])==value
               for key,value in selection.items())


def fixed_population(history, weeks):
    axes = history['row_fields'][:-2]
    selected = [row for row in history['rows'] if row[axes.index('gw')] in weeks]
    return [dict(zip(axes,row[:-2],strict=True)) for row in selected], selected


def weight_arm(value, function=None, *, label=None):
    return {'label':label or f'ρ = {value:g}', 'value':value, 'function':power(value) if function is None else function}


def fixed_function(function, axis):
    return {**function,'parameters':{name:value for name,value in function['parameters'].items() if name!=axis}}


def example(kind):
    common = {'schema':REQUEST,'kind':kind,'aggregation':'micro',
              'budget_seconds':240,'minimum_coverage':1,'filters':dict.fromkeys(FILTERS)}
    if kind=='mm':
        return {**common,'hypothesis':'Fælles rolletildeling ændrer kalibrering og præcision i oktoberreplayet.',
                'weeks':list(GWS),'metric':'start.brier','axis':'strength',
                'candidates':[0,.25,.75,1,'disabled']}
    return {**common,'hypothesis':'Vægten på sene gameweeks ændrer den chipfri transfersti ved fast shortlist.',
            'weeks':[],'metric':'xp','axis':'rho',
            'candidates':[weight_arm(v) for v in (.4,.75,.9,1.)]+[weight_arm(None,blend(),label='To eksponentialfunktioner')]}


def _validate(proposal):
    keys(proposal,('schema','kind','hypothesis','weeks','metric','aggregation','axis','minimum_coverage',
                   'budget_seconds','filters','candidates'),'experiment proposal')
    kind=proposal['kind']
    require(proposal['schema']==REQUEST and kind in ('mm','ts'),'Unsupported experiment/operator family')
    require(type(proposal['hypothesis']) is str and 0<len(proposal['hypothesis'].strip())<=384,
            'Enter a bounded experiment hypothesis')
    require(proposal['aggregation'] in ('micro','macro_origin') and real(proposal['minimum_coverage'],.01,1)
            and integer(proposal['budget_seconds'],1,420),'Invalid aggregation, coverage or worker deadline')
    selection=proposal['filters']
    keys(selection,FILTERS,'population filter')
    for key in FILTERS[:-1]:
        require(selection[key] is None or integer(selection[key],1,100_000),'Invalid FPL filter ID')
    require(selection['role'] is None or type(selection['role']) is str and 0<len(selection['role'])<=48,'Invalid role filter')
    rows=proposal['candidates']
    require(type(rows) is list and 1<=len(rows)<LIMIT,'Use one to eleven candidates plus the reference')
    require(type(proposal['weeks']) is list and type(proposal['axis']) is str and
            bool(re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',proposal['axis'])),'Invalid origins or parameter axis')
    require(len(canonical(proposal))<=65_536,'Experiment proposal exceeds size budget')
    return kind


def plan(proposal, *, history=None, historical_runtime=None, origin_objects=(), runner=None):
    """Match the prototype's ordered validation, exact request identities and cap."""
    proposal=deepcopy(proposal)
    kind=_validate(proposal)
    weeks=proposal['weeks']
    if kind=='mm':
        require(bool(weeks) and all(type(gw) is int and gw in GWS for gw in weeks) and weeks==sorted(set(weeks)) and
                list(weeks)==[o.gw for o in origin_objects],'Choose ordered verified October origins')
        require(proposal['axis']=='strength' and proposal['metric'] in [f'{t}.{m}' for t,ms in METRICS.items() for m in ms],
                'Invalid historical evaluation target')
        source_rows=[s for s in history['sources'] if s['gw'] in weeks]
        require(history['class']=='retrospective_replay' and history['evaluator']==EVALUATOR and
                [s['origin'] for s in source_rows]==[o.metadata['id'] for o in origin_objects],'Historical source scope differs')
        origins=[{key:s[key] for key in HISTORY_FIELDS} for s in source_rows]
        require(all(timestamp(o['cutoff'])<timestamp(o['deadline']) for o in origins),'Historical cutoff follows deadline')
        roster,_=fixed_population(history,weeks)
        cohort=[row for row in roster if population_match(row,proposal['filters'])]
        require(cohort,'The chosen population is empty at these origins')
        dataset={'name':'october-b-role','split':'development_diagnostic','class':'retrospective_replay',
                 'source':HISTORY_SHA,'label_revision':history['label_revision'],'evaluator':EVALUATOR,
                 'season':history['season'],'origins':origins,'lead':0,'grain':'player_fixture',
                 'population_n':len(cohort),'population_sha256':digest(cohort),'roster_sha256':digest(roster),
                 'rng':source_rows[0]['receipt']['rng'],'draws':source_rows[0]['receipt']['draws']}
        require(all(s['receipt']['runtime']['commit']==RUNTIME and s['receipt']['runtime']['model']==MODEL and
                    (s['receipt']['rng'],s['receipt']['draws'])==(dataset['rng'],dataset['draws'])
                    for s in source_rows),'Historical replay runtime or RNG changed')
        cutoff_inputs={'operator':ROLE_OPERATOR,'runtime':historical_runtime}
        ref=historical_role.request(.5,origin_objects)
        entries=[('Reference · styrke 0,50',.5,ref)]
        for value in proposal['candidates']:
            if value=='disabled':
                off={**ref,'schema':'fpl.model-lab.role-ablation-request/1.0',
                     'configuration':{'operator':ROLE_OPERATOR,'joint_role_assignment':False,'strength':None}}
                entries.append(('Uden fælles rolletildeling',None,off))
            else:
                require(type(value) in (float,int),'A role-strength candidate must be a scalar')
                value=float(value)
                # Out-of-domain values remain identifiable and are rejected before the worker.
                spec={**ref,'configuration':{**ref['configuration'],'strength':value}}
                entries.append((f'Styrke {value:g}',value,spec))
    else:
        require(not weeks and all(v is None for v in proposal['filters'].values()) and proposal['metric'] in RESPONSE and
                proposal['aggregation']=='micro','TS response uses the full synthetic squad and fixed six-GW origin')
        ref=runner.reference
        raw=runner.engine.read(runner.state,'manager_state')['state']
        dataset={'name':'gw13-18-synthetic','split':'response_only','class':'forecast_response_only',
                 'season':ref['season'],'origin':ref['origin'],'cutoff':ref['cutoff'],'weeks':ref['gws'],
                 'rng':ref['rng'],'start_sha256':digest(raw),'start_players':sorted(p['id'] for p in raw['squad'])}
        cutoff_inputs={'operator':WEIGHTED_PLAN,'runtime':builder.builder_runtime(runtime_key(runner.paths,ref)),
                       'mm_pm_revision':ref['mm_pm_source'],'ts_revision':ref['manager_source'],'shortlist_rho':.6}
        axis=proposal['axis']
        baseline=power(.6)
        fixed=None
        coordinates=set()
        entries=[]
        for item in proposal['candidates']:
            keys(item,('label','value','function'),'TS candidate')
            label, value, function = item['label'],item['value'],item['function']
            require(type(label) is str and 1<=len(label)<=96 and (value is None or type(value) in (int,float)),
                    'Invalid candidate label or axis coordinate')
            keys(function,('schema','expression','parameters','units'),'experiment weight function')
            require(function['schema']==FUNCTION_SCHEMA and len(canonical(function))<=8192,'Invalid weight function/version or size')
            require(type(function['parameters']) is dict and (value is None or function['parameters'].get(axis)==value),
                    'Candidate axis differs from its proposed function')
            if value is not None:
                scope=fixed_function(function,axis)
                require((fixed is None or fixed==scope) and value not in coordinates,
                        'One numerical axis requires the same function and fixed parameters')
                fixed=scope
                coordinates.add(value)
            entries.append((label,value,builder.request(ref,function)))
        coordinate=.6 if axis=='rho' and fixed==fixed_function(baseline,axis) else None
        entries.insert(0,('Reference · ρ = 0,60',coordinate,builder.request(ref,baseline)))
    attempts=[{'ordinal':i,'label':label,'value':value,'request':spec,'request_id':digest(spec)}
              for i,(label,value,spec) in enumerate(entries)]
    require(len({a['request_id'] for a in attempts})==len(attempts),'Remove duplicate configurations, including the reference')
    data={'schema':SCHEMA,'track':'model_lab','proposal':proposal,'dataset':dataset,'binding':cutoff_inputs,
          'purpose':'historical_accuracy' if kind=='mm' else 'forecast_response_only','attempts':attempts,
          'reference':attempts[0]['request_id'],
          'policy':{'cohort':'intersection_of_all_planned_completed_arms','minimum_coverage_per_origin':True,
                    'stop':'reference_failure_or_cancel','promotion':'manual_research_review_only',
                    'uncertainty':{'method':'paired_non_circular_moving_block_percentile_marginal','block':3,
                                   'seed':20261130,'draws':2000,'alpha':.05,'family_adjustment':None}}}
    return data


def admit(arm):
    spec=arm['request']
    if spec['schema']==historical_role.REQUEST:
        role_configuration(spec['configuration']['strength'])
    elif spec['schema']==builder.REQUEST:
        from model_lab.engine.weight_expression import compile_weights
        compile_weights(spec['function'])
    else:
        require(spec['schema']=='fpl.model-lab.role-ablation-request/1.0','Unknown experiment execution request')
