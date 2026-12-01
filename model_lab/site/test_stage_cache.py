from hashlib import sha256

from model_lab.engine.stage_cache import StageCache
from model_lab.site.local import Jobs


def test_private_cache_is_bound_to_owner_environment_and_stage(tmp_path):
    writer = StageCache(tmp_path,b'owner-a',b'python environment')
    identity = sha256(b'model dependency').hexdigest()
    writer.put(identity,b'verified upstream result')
    assert StageCache(tmp_path,b'owner-a',b'python environment').get(identity)==b'verified upstream result'
    assert StageCache(tmp_path,b'owner-b',b'python environment').get(identity) is None
    assert StageCache(tmp_path,b'owner-a',b'new numerical versions').get(identity) is None
    file = tmp_path/identity
    file.write_bytes(file.read_bytes()+b'changed')
    assert writer.get(identity) is None


def test_private_cache_has_a_finite_storage_budget(tmp_path,monkeypatch):
    from model_lab.engine import stage_cache
    monkeypatch.setattr(stage_cache,'MAX_ENTRIES',2)
    cache=StageCache(tmp_path,b'owner-a',b'python environment')
    for i in range(3):
        identity=sha256(bytes([i])).hexdigest()
        cache.put(identity,bytes([i]))
    assert len(list(tmp_path.iterdir()))==2


def test_interrupted_job_is_recovered_as_interrupted(tmp_path):
    from model_lab.engine.contracts import digest
    from model_lab.experiments.log import put
    job={'method':'workspace','request':{},'runner':'test','schema':'fpl.model-lab.browser-job/1.0'}
    identity=digest(job)
    put(tmp_path/identity/'job.json',job)
    (tmp_path/identity/'attempts/000001').mkdir(parents=True)
    runner=Jobs(tmp_path,tmp_path/'config.json',tmp_path/'key.pem',None)
    assert runner.get(identity)=={'id':identity,'attempt':0,'started_at':None,'status':'interrupted'}
    put(tmp_path/identity/'attempts/000001/started.json',{'at':'test-recorded-time'})
    runner=Jobs(tmp_path,tmp_path/'config.json',tmp_path/'key.pem',None)
    assert runner.get(identity)['status']=='interrupted'
