from datetime import datetime, timezone
from hashlib import sha256
import json

import pytest

from scripts.refresh_player_match_context import OUTAGE, PREFIX, refresh


def archived_context():
    observed = '2026-11-30T22:06:40+00:00'
    data = {'schema': 'fpl-player-match-context-v1', 'season': '2026/2027', 'observed_at': observed,
            'sources': ['original source'], 'rows': [{'player_id': 2, 'fpl_code': 30,
            'provider_match_id': '42', 'kickoff': '2026-11-29T22:06:40+00:00'}]}
    raw = json.dumps(data).encode()
    index = {'schema': 'fpl-player-match-context-index-v1', 'observed_at': observed, 'season': data['season'],
             'sha256': sha256(raw).hexdigest(), 'file': 'player-matches.json', 'player_rows': len(data['rows'])}
    return {PREFIX+'index.json': json.dumps(index).encode(), PREFIX+'player-matches.json': raw}


def outage(*args):
    raise ValueError(OUTAGE)


def test_retains_original_rows_and_cutoff(tmp_path):
    assets = archived_context()
    roster = {'events': [{'deadline_time': '2026-08-15'}], 'players': [{'id': 2, 'code': 30}]}
    proof = refresh(outage, tmp_path, tmp_path, assets.__getitem__, roster, 'a'*40,
                    datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert (tmp_path/'player-matches.json').read_bytes() == assets[PREFIX+'player-matches.json']
    index = json.loads((tmp_path/'index.json').read_bytes())
    assert index['observed_at'] == proof['observed_at'] == '2026-11-30T22:06:40+00:00'
    assert index['refresh']['source_commit'] == 'a'*40
    assert index['refresh']['state'] == 'retained'


def test_rejects_tampering_and_wrong_season(tmp_path):
    assets = archived_context()
    roster = {'events': [{'deadline_time': '2025-08-15'}], 'players': [{'id': 2, 'code': 30}]}
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    with pytest.raises(ValueError, match='incompatible observations'):
        refresh(outage, tmp_path, tmp_path, assets.__getitem__, roster, 'a'*40, now)
    assets[PREFIX+'player-matches.json'] += b' '
    with pytest.raises(ValueError, match='checksum'):
        refresh(outage, tmp_path, tmp_path, assets.__getitem__, roster, 'a'*40, now)
