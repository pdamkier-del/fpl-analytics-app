"""Offline response-sweep prototype for PR83 WorkspaceRunner; no fitting or scoring."""
import hashlib
import json
import re
import subprocess
import time

SCHEMA = 'model-lab.response-sweep/0.1'
REQUEST = 'fpl.model-lab.workspace-request/1.0'
RESULT = 'fpl.model-lab.workspace-run/1.0'
MAX_ATTEMPTS = 12


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      allow_nan=False, separators=(',', ':')).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def checksum(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def plan(reference_id, origin, fixture_uuid, changes, *, timeout=360):
    """Plan an ordered, bounded sensitivity experiment, not an efficacy study.

    The runner remains the authority for intervention validation. Invalid
    candidate configurations are kept for explicit failed-attempt reporting.
    timeout is passed to the runner per stage, not a whole-batch time limit.
    """
    if not checksum(reference_id) or not checksum(origin):
        raise ValueError('Expected immutable reference and origin digests')
    if type(fixture_uuid) is not str or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', fixture_uuid):
        raise ValueError('Invalid fixture identifier')
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise ValueError('Invalid per-stage timeout')
    if type(changes) is not list or not 1 <= len(changes) < MAX_ATTEMPTS:
        raise ValueError('Sweep exceeds attempt budget or is empty')
    requests = []
    seen = set()
    for change in [{'kind': 'reference'}, *changes]:
        if type(change) is not dict or change.get('kind') not in ('reference', 'ts', 'mm', 'pm'):
            raise ValueError('Unsupported intervention family')
        request = {'schema': REQUEST, 'reference': reference_id, 'origin': origin,
                   'fixture_uuid': fixture_uuid, 'intervention': change}
        raw = canonical(request)
        if len(raw) > 4096:
            raise ValueError('Request exceeds size budget')
        key = digest(request)
        if key in seen:
            raise ValueError('Duplicate sweep request')
        seen.add(key)
        requests.append({'request_id': key, 'request': json.loads(raw)})
    families = {r['request']['intervention']['kind'] for r in requests[1:]}
    if 'reference' in families or len(families) != 1:
        raise ValueError('One intervention family per sweep')
    body = {'schema': SCHEMA, 'purpose': 'forecast_response_only',
            'reference': reference_id, 'origin': origin, 'fixture_uuid': fixture_uuid,
            'timeout_per_stage_seconds': timeout, 'attempts': requests}
    return {**body, 'id': digest(body)}


def attempts(runner, manifest):
    """Yield each attempt promptly; caller owns persistence and signing.

    Uses one existing WorkspaceRunner, so its authenticated stage cache is
    reused. A failed reference stops the batch. An interrupted attempt is
    recorded and stops subsequent work. No live manager or holdout input.
    """
    # Rebuild from the allowed shape; a self-hash alone is not validation.
    spec = plan(manifest['reference'], manifest['origin'], manifest['fixture_uuid'],
                [r['request']['intervention'] for r in manifest['attempts'][1:]],
                timeout=manifest['timeout_per_stage_seconds'])
    if spec != manifest:
        raise ValueError('Manifest differs from validated plan')
    if (runner.reference['id'], runner.reference['origin']) != (spec['reference'], spec['origin']):
        raise ValueError('Runner uses another reference')
    for index, item in enumerate(spec['attempts']):
        start = time.monotonic()
        record = {'experiment_id': spec['id'], 'index': index, 'request_id': item['request_id']}
        stop = False
        try:
            result, reused = runner.run(item['request'], timeout=spec['timeout_per_stage_seconds'])
            body = {k: v for k, v in result.items() if k != 'id'}
            if (result.get('schema') != RESULT or result.get('request') != item['request'] or
                    result.get('id') != digest(body)):
                raise RuntimeError('Unexpected result identity')
            record.update(status='complete', run_id=result['id'], reuse=reused)
            # Keep full output separately; do not score or compare unlike TS objectives.
        except KeyboardInterrupt:
            record.update(status='cancelled', reason='KeyboardInterrupt')
            result = None
            stop = True
        except subprocess.TimeoutExpired:
            record.update(status='timeout', reason='TimeoutExpired')
            result = None
        except ValueError as exc:
            record.update(status='rejected', reason=type(exc).__name__)
            result = None
        except RuntimeError as exc:
            record.update(status='failed', reason=type(exc).__name__)
            result = None
        record['elapsed_seconds'] = time.monotonic() - start
        yield record, result
        if stop or (index == 0 and record['status'] != 'complete'):
            return
