"""Authenticate data lineage and execute one pinned worker per numerical job."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha256
import hmac
import json
from math import isclose
import os
from pathlib import Path
from secrets import token_bytes
import signal
import subprocess
import sys
from tempfile import TemporaryFile
from types import MappingProxyType

from model_lab.engine.archive import Original
from model_lab.engine.contracts import (DRAWS, PORTS, REFERENCE_RNG, SCHEMA, canonical, checksum,
                                        digest, integer, real, require, validate_manager, validate_port)
from model_lab.engine.operators import (MATCH, OPERATORS, PLAN, PM_REFERENCE, TS_REFERENCE, WEEK, WEIGHTED_PLAN,
                                       configuration, validate_composition)
from model_lab.engine.weight_expression import FROZEN_V3, compile_weights

ROOT = Path(__file__).resolve().parents[2]


class WorkerError(RuntimeError):
    """An isolated numerical process failed or was cancelled."""


@dataclass(frozen=True)
class Artifact:
    """A byte envelope authenticated by the creating dispatcher."""

    body: bytes = field(repr=False)
    proof: str = field(repr=False)

    @property
    def identity(self):
        return sha256(self.body).hexdigest()


class Pending:
    def __init__(self, process, finish):
        self._process = process
        self._finish = finish

    @property
    def pid(self):
        return self._process.pid

    def cancel(self):
        if self._process.poll() is None:
            try:
                os.killpg(self.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
        self._process.wait()

    def result(self, timeout=None):
        try:
            stdout, stderr = self._process.communicate(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            self.cancel()
            self._process.communicate()
            raise
        if self._process.returncode:
            reason = stderr.decode(errors='replace').strip().splitlines()[-1:]
            detail = reason[0] if reason else 'cancelled or terminated'
            raise WorkerError(f'Worker exited ({self._process.returncode}): {detail}')
        try:
            return self._finish(json.loads(stdout))
        except json.JSONDecodeError as error:
            raise WorkerError('Worker returned an invalid result') from error


def worker_env(runtime):
    # Numerical packages are installed in the selected interpreter. Keep
    # credentials and import resolution from the parent outside the worker.
    env = {key:os.environ[key] for key in ('PATH','LANG','LC_ALL','LC_CTYPE','SYSTEMROOT') if key in os.environ}
    env.update(PYTHONHASHSEED='0', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
               MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1', TZ='UTC')
    if runtime == 'mm_pm':
        env.update(OPENBLAS_CORETYPE='NEHALEM', NPY_DISABLE_CPU_FEATURES=
                   'AVX,AVX2,FMA3,AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL')
    return env


class Dispatcher:
    def __init__(self, paths, *, interpreter=None):
        self._original = Original(paths)
        self._interpreter = Path(interpreter or sys.executable).absolute()
        self._key = token_bytes(32)

    @property
    def origin(self):
        """Read-only coordinates suitable for building a manifest."""
        return MappingProxyType(dict(self._original.fixtures))

    def manifest(self, **parameters):
        from model_lab.engine.operators import composition
        return composition(self._original,**parameters)

    def _sign(self, *, producer, name, parameters, parents, value):
        envelope = {'schema':SCHEMA,'producer':producer,'name':name,
                    'origin_forecast_sha256':self._original.sha, 'cutoff':self._original.cutoff,
                    'rng_profile':REFERENCE_RNG,'port':PORTS[name].document(),
                    'parameters':parameters,'parents':[p.identity for p in parents],'value':value}
        body = canonical(envelope)
        return Artifact(body,hmac.digest(self._key,body,'sha256').hex())

    def read(self, artifact, name):
        require(type(artifact) is Artifact and type(artifact.body) is bytes and checksum(artifact.proof)
                and hmac.compare_digest(artifact.proof,hmac.digest(self._key,artifact.body,'sha256').hex()),
                'Artifact producer is not authenticated by this dispatcher')
        envelope = json.loads(artifact.body)
        require(envelope['schema'] == SCHEMA and envelope['name'] == name and
                envelope['origin_forecast_sha256'] == self._original.sha and envelope['cutoff'] == self._original.cutoff
                and envelope['rng_profile'] == REFERENCE_RNG, 'Artifact scope or scenario lineage differs')
        validate_port(envelope['port'],name)
        if name == 'archive_forecast':
            require(envelope['producer'] == 'verified-original-gw13/1.0' and envelope['parents'] == [],
                    'Invalid archive provenance')
        elif name == 'manager_state':
            require(envelope['producer'] == 'synthetic-state/1.0' and envelope['parents'] == [],
                    'Invalid synthetic state provenance')
        else:
            producer = OPERATORS.get(envelope['producer'])
            require(producer is not None and name in producer.outputs and
                    len(envelope['parents']) == len(producer.inputs) and all(checksum(x) for x in envelope['parents']),
                    'Unexpected producing operator or upstream lineage')
        return envelope['value']

    def archived(self, forecast=None):
        forecast = self._original.forecast if forecast is None else json.loads(canonical(forecast))
        self._original.verify_import(forecast)
        return self._sign(producer='verified-original-gw13/1.0',name='archive_forecast',
                          parameters={},parents=(),value=forecast)

    def manager_state(self, state, decision_at):
        state = json.loads(canonical(state))
        validate_manager(state,self._original.forecast,decision_at)
        return self._sign(producer='synthetic-state/1.0',name='manager_state',
                          parameters={},parents=(),value={'state':state,'decision_at':decision_at})

    def start(self, operator, config, *inputs):
        cfg = configuration(operator,json.loads(canonical(config)),self._original)
        spec = OPERATORS[operator]
        require(spec.runtime != 'dispatcher', 'This operator executes in the composition dispatcher')
        require(len(inputs) == len(spec.inputs), 'Wrong number of operator inputs')
        values = [self.read(item,name) for item,name in zip(inputs,spec.inputs,strict=True)]
        if operator in (PLAN,WEIGHTED_PLAN):
            forecast = values[0]
            self._original.validate_weekly(forecast)
            validate_manager(values[1]['state'],forecast,values[1]['decision_at'])
            payload = {'forecast':forecast,**values[1]}
        else:
            self._original.verify_import(values[0])
            payload = None
        request = {'operator':operator,'config':cfg,'paths':self._original.paths.document(),'payload':payload}

        def finish(result):
            if operator == MATCH:
                self._original.validate_fixture_sample(result)
                require((result['fixture_uuid'],result['ordinal'],result['override'],result['appearance_bonus']) ==
                        (cfg['fixture_uuid'],cfg['ordinal'],cfg['mm_override'],cfg['appearance_bonus'])
                        and result['rng_profile'] == REFERENCE_RNG and
                        all(checksum(result[k]) for k in ('timeline_sha256','events_sha256','bonus_bps_sha256')),
                        'Worker fixture receipt disagrees with requested lineage')
            elif operator in (PLAN,WEIGHTED_PLAN):
                self._validate_recommendation(result,payload,cfg)
            else:
                require(result['forecast_sha256'] == self._original.sha, 'Reference receipt differs from the original')
            return self._sign(producer=operator,name=spec.outputs[0],parameters=cfg,parents=inputs,value=result)

        with TemporaryFile() as request_file:
            request_file.write(canonical(request))
            request_file.seek(0)
            process = subprocess.Popen([str(self._interpreter),'-m','model_lab.engine.worker'],cwd=ROOT,
                                       stdin=request_file,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                       start_new_session=True,env=worker_env(spec.runtime))
        return Pending(process,finish)

    def _validate_recommendation(self, result, payload, config):
        forecast = payload['forecast']
        compiled = compile_weights(config['function']) if 'function' in config else None
        if compiled:
            chip_free = (result.get('schema')==WEIGHTED_PLAN and result.get('status')=='complete' and
                         result.get('chips_enabled') is False and result.get('shortlist_rho')==.6 and
                         result.get('function_id')==compiled['sha256'])
        elif config['rho'] == .6:
            chip_free = result.get('ts_ran') is True and result.get('chips_ran') is False
        else:
            chip_free = (result.get('status') == 'complete' and result.get('chips_enabled') is False and
                         result.get('rho') == .9 and result.get('shortlist_rho') == .6)
        require(result['forecast_sha256'] == forecast['forecast_sha256'] and
                result['manager_state_sha256'] == digest(payload['state']) and
                chip_free and result['gw'] == forecast['gws'][0],
                'Recommendation lost forecast or manager identity')
        plan = result['plan']
        gws = forecast['gws']
        wanted = list(compiled['weights'] if compiled else FROZEN_V3 if config['rho']==.6 else (.9**i for i in range(6)))
        require(plan['horizon_gws'] == gws and plan['weights'] == wanted[:len(gws)] and
                [a['gw'] for a in plan['path']] == gws and real(plan['objective'],-1_000_000,1_000_000),
                'Invalid recommendation time axis or objective')
        state = payload['state']
        all_players = {p['id']:p for p in forecast['players']}
        squad = {p['id']:p['purchase_price_tenths'] for p in state['squad']}
        bank, ft = state['bank_tenths'], state['free_transfers']
        for row in plan['path']:
            outgoing, incoming = row['outgoing'], row['incoming']
            require(all(type(pid) is int for pid in [*outgoing,*incoming]) and
                    set(outgoing) <= squad.keys() and set(incoming) <= all_players.keys()-squad.keys() and
                    len(set(outgoing)) == len(outgoing) == len(set(incoming)) == len(incoming) == row['transfers'] and
                    integer(row['transfers'],0,5), 'Invalid recommendation player transition')
            require(type(row['bank_before']) is int and row['bank_before'] == bank and
                    type(row['free_transfers_before']) is int and row['free_transfers_before'] == ft and
                    integer(row['bank_after'],0,3000) and integer(row['free_transfers_after'],0,5) and
                    type(row['official_hit_points']) is int and
                    row['official_hit_points'] == 4*max(0,row['transfers']-ft) and
                    row['free_transfers_after'] == min(5,1+max(0,ft-row['transfers'])), 'Invalid recommendation economics')
            sales = []
            for player in outgoing:
                paid, now = squad.pop(player), all_players[player]['price_tenths']
                sales.append(now if now <= paid else paid+(now-paid)//2)
            buys = {pid:all_players[pid]['price_tenths'] for pid in incoming}
            bank += sum(sales)-sum(buys.values())
            ft = row['free_transfers_after']
            require(bank == row['bank_after'], 'Recommendation bank does not balance')
            squad.update(buys)
            require(Counter(all_players[pid]['position'] for pid in squad) == {1:2,2:5,3:5,4:3}
                    and max(Counter(all_players[pid]['team_id'] for pid in squad).values()) <= 3, 'Invalid recommended squad')
        if compiled:
            trace = result['shortlist']
            require(len(trace)==len(gws) and all(
                row['gw']==gw and row['weights']==list(FROZEN_V3[i:len(gws)]) and checksum(row['targets_sha256'])
                for i,(gw,row) in enumerate(zip(gws,trace,strict=True))), 'Unverified shortlist preparation')
            value = 0.
            for weight, action in zip(wanted,plan['path'],strict=True):
                paid = action['official_hit_points']//4
                score = action['projected_manager_score']
                require(action['uncertainty_penalty']==paid and real(score,-1_000_000,1_000_000),
                        'Invalid plan score or paid-transfer buffer')
                value += weight*score - 4*paid - paid
            require(isclose(value,plan['objective'],rel_tol=0,abs_tol=1e-10),'TS objective does not reconcile')

    def weekly(self, archived, fixture):
        reference = self.read(archived,'archive_forecast')
        sample = self.read(fixture,'fixture_samples')
        self._original.validate_fixture_sample(sample)
        parents = json.loads(fixture.body)['parents']
        require(parents == [archived.identity], 'Fixture belongs to a different archive artifact')
        fx = sample['fixture_uuid']
        rows = {p['player_uuid']:p for p in sample['players']}
        forecast = deepcopy(reference)
        updated = 0
        for player in forecast['players']:
            if player['player_uuid'] not in rows:
                continue
            row = rows[player['player_uuid']]
            week = next(week for week in player['weeks'] if week['gw'] == sample['gameweek'])
            require([record['fixture_uuid'] for record in week['fixtures']] == [fx],
                    'The first typed composition requires one fixture in each affected player week')
            # This is the precise TS projection boundary. Exclude publishing
            # estimates whose original components are not recomputed here.
            if not sample['override'] and not sample['appearance_bonus']:
                require(week['scenarios'] == {'minutes':row['minute'],'points':row['point']} and
                        abs(week['xmins']-row['analytic_minute']) <= 1e-8,
                        'Default input failed archive parity')
            else:
                kickoff = week['fixtures'][0]['kickoff']
                xp = sum(row['point'])/DRAWS
                xmins = min(90.,max(0.,row['analytic_minute']))
                p_play = min(1.,max(0.,row['p_play']))
                week.update(scenarios={'minutes':row['minute'],'points':row['point']},xpts=xp,
                            xmins=xmins,pm_analytic_minutes=xmins,p_play=p_play,
                            fixtures=[{'fixture_uuid':fx,'kickoff':kickoff,'xmins':xmins,
                                       'pm_analytic_minutes':xmins,'xpts':xp}])
            updated += 1
        require(updated == len(rows), 'Incomplete fixture join')
        if sample['override'] or sample['appearance_bonus']:
            forecast['model_lab_only'] = True
            del forecast['forecast_sha256']
            forecast['forecast_sha256'] = digest(forecast)
        self._original.validate_weekly(forecast)
        return self._sign(producer=WEEK,name='weekly_samples',parameters={},parents=(archived,fixture),value=forecast)

    def execute(self, manifest, state_artifact, *, timeout=180):
        stages = validate_composition(json.loads(canonical(manifest)),self._original)
        self.read(state_artifact,'manager_state')  # Fail before starting any worker.
        archived = self.archived()
        fixture = self.start(MATCH,stages[0]['parameters'],archived).result(timeout)
        weekly = self.weekly(archived,fixture)
        result = self.start(stages[2]['operator'],stages[2]['parameters'],weekly,state_artifact).result(timeout)
        return fixture, weekly, result

    def certify(self, manifest, artifacts):
        """Report hashes for one authenticated, ordered execution."""
        stages = validate_composition(manifest,self._original)
        require(isinstance(artifacts,tuple) and len(artifacts) == 3, 'Expected the three execution artifacts')
        fixture, weekly, result = artifacts
        self.read(fixture,'fixture_samples')
        projection = self.read(weekly,'weekly_samples')
        plan = self.read(result,'recommendation')
        receipts = [json.loads(a.body) for a in artifacts]
        require(all((r['producer'],r['parameters']) == (s['operator'],s['parameters'])
                    for r,s in zip(receipts,stages,strict=True)), 'Result does not implement this composition')
        require(receipts[1]['parents'] == [receipts[0]['parents'][0],fixture.identity] and
                receipts[2]['parents'][0] == weekly.identity and plan['forecast_sha256'] == projection['forecast_sha256'],
                'Execution artifacts are from different compositions')
        return {'recommendation_sha256':result.identity,'manager_state_sha256':plan['manager_state_sha256'],
                'forecast_sha256':plan['forecast_sha256'],'gw':plan['gw']}

    def start_reference(self, operator):
        require(operator in {PM_REFERENCE,TS_REFERENCE}, 'Expected a pinned reference replay operator')
        return self.start(operator,{},self.archived())
