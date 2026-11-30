"""Executable ports for the Phase 1C frozen reference and one-fixture experiment."""
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
import json
import math
import re
from types import MappingProxyType

SCHEMA = 'fpl.model-lab.port/1.0'
DRAWS = 400
BASE_SEED = 93_000_000
REFERENCE_RNG = 'b.pcg64.fixture-interleaved-mm-pm/1.0'
CHECKSUM = re.compile(r'^[a-f0-9]{64}$')
FIXTURE = re.compile(r'^live-\d{4}-\d{2}-fpl-[1-9]\d*$')
FORBIDDEN_LABELS = frozenset({'actual_minutes', 'actual_points', 'official_outcomes', 'final_labels',
                              'result_observed_at', 'ts.actual.minutes', 'ts.actual.points'})


class ContractError(ValueError):
    """An input violates the frozen operator's declared contract."""


def require(condition, message):
    if not condition:
        raise ContractError(message)


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
    except (ValueError, TypeError) as error:
        raise ContractError('Inputs must be finite JSON') from error


def digest(value):
    return sha256(canonical(value)).hexdigest()


def checksum(value):
    return isinstance(value, str) and bool(CHECKSUM.fullmatch(value))


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ContractError('Expected timezone-aware ISO-8601 timestamp') from error
    require(parsed.utcoffset() is not None, 'Timestamp must have timezone')
    return parsed


def keys(value, expected, what):
    require(isinstance(value, dict) and set(value) == set(expected), f'Invalid {what} fields')


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def real(value, low, high):
    return type(value) in (float, int) and low <= value <= high and math.isfinite(value)


def no_future_fields(value, cutoff):
    """Keep event outcomes out of forecast/configuration envelopes."""
    if isinstance(value, dict):
        for key, member in value.items():
            require(key not in FORBIDDEN_LABELS, 'Actual outcome field in a forecast input')
            if key in {'available_at','known_at','evidence_at','observed_at'} and member is not None:
                require(timestamp(member) <= cutoff, 'Future source label')
            no_future_fields(member, cutoff)
    elif isinstance(value, (list, tuple)):
        for member in value:
            if isinstance(member, (dict, list, tuple)):
                no_future_fields(member, cutoff)


@dataclass(frozen=True)
class Port:
    mathematical_type: str
    unit: str
    dtype: str
    dimensions: tuple[str, ...]
    domain: str
    identity: tuple[str, ...]
    cutoff: str
    scenario_order: str

    def document(self):
        # JSON is also the canonical representation on the IPC boundary.
        return json.loads(canonical(asdict(self)))


ORIGIN_KEY = ('season', 'origin_forecast_sha256')
FIXTURE_KEY = (*ORIGIN_KEY, 'fixture_uuid', 'club_id', 'player_uuid')
WEEK_KEY = (*FIXTURE_KEY, 'gameweek', 'fpl_element')
ORDINAL_ORDER = 'original sorted fixture UUID ordinal, draws 0 through 399 in shared sequential PCG64 order'
PORTS = MappingProxyType({
    'archive_forecast': Port('forecast', 'mixed by field', 'json', ('player','gameweek','draw'),
                             'pinned original', WEEK_KEY, 'original evidence <= cutoff < deadline', ORDINAL_ORDER),
    'mm_timeline': Port('joint intervals', 'physical_minute', 'int', ('draw','fixture player','minutes,entry,exit'),
                       '0 <= entry <= exit <= 90; minutes=exit-entry; 10 outfield and 1 goalkeeper per team at each instant',
                       FIXTURE_KEY, 'same archived cutoff', ORDINAL_ORDER),
    'pm_events': Port('ordered event ledger', 'physical_minute', 'json', ('draw','event'),
                      'finite event time in [0,90); known club/scorer IDs',
                      FIXTURE_KEY, 'simulated conditional on original inputs', ORDINAL_ORDER),
    'fixture_samples': Port('paired fixture vectors', 'physical_minute + fpl_point', 'int',
                            ('fixture player','draw','minute and point vectors'),
                            '[0,90] minute; integer points; zero minutes implies zero points',
                            FIXTURE_KEY, 'same archived cutoff', ORDINAL_ORDER),
    'weekly_samples': Port('paired weekly vectors', 'physical_minute + fpl_point + gbp_tenths_million', 'json',
                           ('player','gameweek','draw'),
                           'one explicit paired vector per player and week; frozen identity and price',
                           WEEK_KEY, 'same archived cutoff', ORDINAL_ORDER),
    'manager_state': Port('owned squad', 'gbp_tenths_million + free_transfer_count', 'json', ('15 owned players',),
                          '2/5/5/3 positions; <=3 same club; integer price, bank and FT',
                          (*ORIGIN_KEY,'team_state_sha256','fpl_element','club_id','player_uuid'),
                          'manager observed <= decision < deadline; forecast cutoff <= decision', 'inherits weekly sample batch'),
    'recommendation': Port('transfer path', 'fpl_point + gbp_tenths_million', 'json', ('gameweek','actions'),
                           'legal squads, transfer/hit counts, integer bank and FT', (*WEEK_KEY,'team_state_sha256'),
                           'historical lab decision at verified origin', 'inherits weekly sample batch'),
    'reference_receipt': Port('replay evaluation', 'digest + count', 'json', (),
                              'frozen GW13–18 reference', ORIGIN_KEY, 'original cutoff', ORDINAL_ORDER),
})


def validate_port(value, name):
    require(name in PORTS and value == PORTS[name].document(), 'Incompatible port type, unit, shape or scope')


def validate_vector(minutes, points, max_minutes=90):
    require(isinstance(minutes, list) and isinstance(points, list) and len(minutes) == len(points) == DRAWS,
            'Paired draw vector must contain exactly 400 entries')
    require(all(integer(m, 0, max_minutes) and type(p) is int and (m or not p)
                for m, p in zip(minutes, points, strict=True)),
            'Invalid physical minutes or FPL points')


def fixture_coordinates(known_fixtures, fixture_id, ordinal):
    require(isinstance(fixture_id, str) and FIXTURE.fullmatch(fixture_id) and fixture_id in known_fixtures,
            'Fixture is not in the authoritative origin')
    require(type(ordinal) is int and ordinal == known_fixtures[fixture_id], 'Unverified fixture ordinal')


def validate_intervals(timeline, match):
    # Exact scalar types matter: floats that happen to truncate are invalid.
    require(set(timeline) == {p.player_id for p in match.players}, 'Incomplete physical timeline')
    for window in timeline.values():
        require(len(window) == 3 and all(integer(v, 0, 90) for v in window), 'Expected [minute, entry, exit] integer tuple')
        minutes, start, end = window
        require(end-start == minutes, 'Invalid physical minute interval')


def validate_event_times(events, match):
    clubs = {match.home_team, match.away_team}
    ids = {p.player_id: p.team for p in match.players}
    require(all(real(event.time, 0, 90) and event.time < 90 and event.team in clubs and
                (event.scorer is None or ids.get(event.scorer) == event.team) and
                (event.assister is None or ids.get(event.assister) == event.team) and
                (event.own_goal_committer is None or ids.get(event.own_goal_committer) in clubs - {event.team})
                for event in events), 'Invalid event ledger identity or physical clock')
    require(all(a.time <= b.time for a,b in zip(events, events[1:])), 'Event time order changed')


def validate_manager(state, forecast, decision_at):
    keys(state, ('season','gw','observed_at','source','validation_only','bank_tenths','free_transfers','squad','chips_used'),
         'manager state')
    players = {row['id']: row for row in forecast['players']}
    cutoff, decision = timestamp(forecast['data_asof']), timestamp(decision_at)
    require(cutoff <= decision <= datetime.now(decision.tzinfo) and
            timestamp(state['observed_at']) <= decision < timestamp(forecast['origin_deadline']),
            'Manager state or decision is outside the origin cutoff')
    require(state['season'] == forecast['season'] and type(state['gw']) is int and state['gw'] == min(forecast['gws']) and
            state['validation_only'] is True and isinstance(state['source'], str) and state['source'],
            'Manager state must be a synthetic snapshot of this origin')
    require(integer(state['bank_tenths'],0,1000) and integer(state['free_transfers'],0,5), 'Invalid bank or free transfers')
    from collections import Counter
    require(isinstance(state['squad'], list) and len(state['squad']) == 15, 'Expected 15 owned player records')
    for row in state['squad']:
        keys(row, ('id','purchase_price_tenths'), 'owned player')
        require(type(row['id']) is int and row['id'] in players and integer(row['purchase_price_tenths'],1,1000),
                'Invalid owned player key or price')
    ids = {r['id'] for r in state['squad']}
    require(len(ids) == 15 and Counter(players[i]['position'] for i in ids) == {1:2,2:5,3:5,4:3}
            and max(Counter(players[i]['team_id'] for i in ids).values()) <= 3, 'Illegal squad')
    keys(state['chips_used'], ('free_hit','wildcard','bench_boost','triple_captain'), 'chip history')
    for games in state['chips_used'].values():
        require(isinstance(games,list) and all(integer(g,1,state['gw']-1) for g in games) and
                len(set(g <= 19 for g in games)) == len(games), 'Invalid prior chip history')
