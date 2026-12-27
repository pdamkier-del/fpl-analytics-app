"""Refresh supplementary match context or retain the last verified observations."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess


PREFIX = 'app/mm-preview/match-context/'
OUTAGE = 'No verified match context'


def timestamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.utcoffset() is None:
        raise ValueError('Match context timestamp must have an offset')
    return result


def refresh(collect, out, cache, read_blob, roster, revision, now):
    try:
        collect(out, cache)
    except ValueError as exc:
        if str(exc) != OUTAGE:
            raise
    else:
        return {'state': 'refreshed'}

    index = json.loads(read_blob(PREFIX+'index.json'))
    raw = read_blob(PREFIX+'player-matches.json')
    if (index['schema'] != 'fpl-player-match-context-index-v1'
            or index['file'] != 'player-matches.json' or sha256(raw).hexdigest() != index['sha256']):
        raise ValueError('Previously published match context checksum or index differs')
    data = json.loads(raw)
    observed = timestamp(index['observed_at'])
    year = int(roster['events'][0]['deadline_time'][:4])
    ids = {p['id']: p['code'] for p in roster['players']}
    rows = data['rows']
    identities = {(r['player_id'], r['provider_match_id']) for r in rows}
    if (data['schema'] != 'fpl-player-match-context-v1' or data['observed_at'] != index['observed_at']
            or data['season'] != index['season'] or data['season'] != f'{year}/{year+1}'
            or observed > now or not rows or len(identities) != len(rows) or len(rows) != index['player_rows']
            or not data['sources'] or any(ids.get(r['player_id'], r['fpl_code']) != r['fpl_code'] for r in rows)
            or any(timestamp(r['kickoff']) > observed for r in rows)):
        raise ValueError('Previously published match context has incompatible observations')
    prior = index.get('refresh', {})
    source = prior.get('source_commit', revision)
    if not re.fullmatch(r'[0-9a-f]{40}', source):
        raise ValueError('Invalid match context source commit')
    status = {'state': 'retained', 'source_commit': source, 'attempted_at': now.isoformat(),
              'reason': OUTAGE}
    out.mkdir(parents=True, exist_ok=True)
    (out/'player-matches.json').write_bytes(raw)
    (out/'index.json').write_text(json.dumps({**index, 'refresh': status}, sort_keys=True)+'\n')
    return {**status, 'observed_at': index['observed_at'], 'sha256': index['sha256'], 'rows': len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.revision):
        parser.error('Expected an exact previously published asset revision')
    from collect_player_match_context import collect
    roster = json.loads(Path('app/mm-preview/current/existing-app-data.json').read_text())
    proof = refresh(collect, Path(PREFIX), Path('.cache/player-match-context'),
                    lambda name: subprocess.check_output(['git', 'show', f'{args.revision}:{name}']),
                    roster['documents']['current-players.json'], args.revision, datetime.now(timezone.utc))
    Path('unified-match-context-refresh.json').write_text(json.dumps(proof, sort_keys=True)+'\n')
    print(json.dumps(proof, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
