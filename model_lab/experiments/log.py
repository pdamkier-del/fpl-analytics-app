"""Canonical, append-only files for an offline experiment and its attempts."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from model_lab.engine.contracts import canonical, checksum, digest, require

EVENT = 'fpl.model-lab.experiment-event/1.0'
FINAL = {'complete','rejected','failed','timeout','cancelled','not_run'}
TRANSITIONS = {None:{'planned'}, 'planned':{'running','rejected','not_run'},
               'running':{'complete','failed','timeout','cancelled'}}


def read_record(path, identity=None, *, scoring_result=False):
    raw=Path(path).read_bytes()
    record=json.loads(raw)
    if identity is not None:
        require(sha256(raw).hexdigest()==identity,'Experiment record checksum mismatch')
    expected=canonical(record)
    if scoring_result and expected!=raw and 'scores' in record:
        # The existing scorer returns integer player IDs before JSON roundtrip.
        score=record['scores']
        expected=canonical({**record,'scores':{**score,'players':{int(k):v for k,v in score['players'].items()}}})
    require(expected==raw,'Experiment record is not canonical')
    return record


def put(path, record):
    """Atomically link completed bytes under an immutable name."""
    raw=canonical(record)
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=path.parent) as stage:
        stage.write(raw)
        stage.flush()
        os.fsync(stage.fileno())
        try:
            os.link(stage.name,path)
        except FileExistsError:
            require(path.read_bytes()==raw,'An immutable experiment record already exists')
    return sha256(raw).hexdigest()


class Log:
    def __init__(self, path, manifest):
        self.path=path
        self.manifest=manifest
        self.identity=put(path/'manifest.json',manifest)
        self.events=[]
        self.latest={}
        for sequence, file in enumerate(sorted((path/'events').glob('*.json'))):
            prefix, _, identity=file.stem.partition('-')
            require(prefix==f'{sequence:05d}' and checksum(identity),'Missing or invalid attempt event')
            self._apply(read_record(file,identity))

    def _apply(self, event):
        ordinal=event['ordinal']
        require(type(ordinal) is int and 0<=ordinal<len(self.manifest['attempts']),'Unknown attempt ordinal')
        previous=self.latest.get(ordinal)
        prior=previous['status'] if previous else None
        retry=previous['try'] if previous else 0
        status=event['status']
        if status=='planned' and prior in FINAL-{'complete'}:
            retry+=1
        else:
            require(status in TRANSITIONS.get(prior,set()),'Invalid attempt state transition')
        require(event['schema']==EVENT and event['experiment']==self.identity and event['sequence']==len(self.events)
                and event['try']==retry and event['previous']==(digest(previous) if previous else None)
                and event['request_id']==self.manifest['attempts'][ordinal]['request_id'],
                'Attempt event is detached from its manifest or predecessor')
        require((status=='complete')==checksum(event.get('artifact')),'Completed attempt requires a result identity')
        self.events.append(event)
        self.latest[ordinal]=event

    def append(self, arm, status, **facts):
        ordinal=arm['ordinal']
        previous=self.latest.get(ordinal)
        retry=0 if previous is None else previous['try']+int(status=='planned')
        value={'schema':EVENT,'sequence':len(self.events),'experiment':self.identity,'ordinal':ordinal,
               'request_id':arm['request_id'],'try':retry,'previous':digest(previous) if previous else None,
               'status':status,'recorded_at':datetime.now(timezone.utc).isoformat(timespec='milliseconds'),**facts}
        self._apply(value)
        put(self.path/'events'/f'{value["sequence"]:05d}-{digest(value)}.json',value)
        return value

    def save_result(self,result):
        result=json.loads(canonical(result))
        identity=digest(result)
        put(self.path/'results'/f'{identity}.json',result)
        return identity

    def result(self,event):
        identity=event['artifact']
        return read_record(self.path/'results'/f'{identity}.json',identity,scoring_result=True)
