"""Read the pinned public GW13–18 archive without accepting caller provenance."""
from dataclasses import dataclass
import gzip
from hashlib import file_digest, sha256
import json
from pathlib import Path

from model_lab.engine.contracts import DRAWS, digest, fixture_coordinates, keys, no_future_fields, real, require, timestamp, validate_vector

LAB = Path(__file__).resolve().parents[1]
MANIFEST_SHA256 = '3bc8d053e2dd4534b7169c2f57ac7b93a1369021974fcb3fc1960e5614e3300a'
PUBLICATION_SHA256 = 'e121617aa05d6e1df13f63d184d423614cc37a9299b81564b935f71dcfb43c4a'


def read(path):
    return json.loads(path.read_bytes())


def file_sha(path):
    with path.open('rb') as source:
        return file_digest(source, 'sha256').hexdigest()


@dataclass(frozen=True)
class RuntimePaths:
    frozen: Path
    manager: Path
    release: Path
    origin: Path
    companion: Path

    def document(self):
        return {name: str(Path(value).resolve()) for name,value in vars(self).items()}

    @classmethod
    def from_document(cls, value):
        return cls(**{name: Path(path) for name,path in value.items()})


class Original:
    """Authority derives from audited Git pins, independently of a supplied hash."""

    def __init__(self, paths):
        self.paths = paths
        evidence = read(LAB/'mm/evidence.json')
        manifest_path = paths.release/'manifest.json'
        require(file_sha(manifest_path) == MANIFEST_SHA256, 'Release manifest differs from the audited original')
        manifest = read(manifest_path)
        publication_path = paths.companion/'publication.json'
        require(file_sha(publication_path) == PUBLICATION_SHA256, 'Unverified original publication receipt')
        publication = read(publication_path)
        for name, expected in manifest['files'].items():
            require(file_sha(paths.release/name) == expected, 'Original release asset differs: ' + name)
        raw = gzip.decompress((paths.release/'forecast.json.gz').read_bytes())
        require(sha256(raw).hexdigest() == evidence['forecast_file_sha256'] and
                raw == (paths.companion/'forecast.json').read_bytes(), 'Archive forecast bytes differ')
        require(file_sha(paths.companion/'gk-mm.json') == evidence['pmf_file_sha256'] and
                file_sha(paths.companion/'evidence.json') == evidence['companion_evidence_sha256'],
                'Original minute evidence differs')
        self.forecast = json.loads(raw)
        self.sha = evidence['forecast_sha256']
        self.cutoff = self.forecast['data_asof']
        self.season = self.forecast['season']
        require(timestamp(self.cutoff) <= timestamp(publication['publication_at']) < timestamp(self.forecast['origin_deadline'])
                and publication['forecast_sha256'] == self.sha, 'Original cutoff and publication mismatch')
        self.verify_import(self.forecast)
        self.players = {p['player_uuid']: (p['id'], p['team_id'], p['position']) for p in self.forecast['players']}
        bootstrap = json.loads(gzip.decompress((paths.release/'official-bootstrap.json.gz').read_bytes()))
        official_players = {row['id']:row for row in bootstrap['elements']}
        require(len(self.players) == len(self.forecast['players']) == len({row['id'] for row in self.forecast['players']}),
                'Original forecast player axis is not unique')
        for player in self.forecast['players']:
            row = official_players.get(player['id'])
            require(row is not None and (player['team_id'],player['position'],player['price_tenths']) ==
                    (row['team'],row['element_type'],row['now_cost']), 'Original roster or price differs from official source')
        self.weeks, self.rosters = {}, {}
        for player in self.forecast['players']:
            uid = player['player_uuid']
            for week in player['weeks']:
                for fixture in week['fixtures']:
                    fixture_id = fixture['fixture_uuid']
                    gw = week['gw']
                    require(self.weeks.setdefault(fixture_id, gw) == gw and timestamp(fixture['kickoff']) > timestamp(self.cutoff),
                            'Fixture identity crosses forecast cutoff')
                    self.rosters.setdefault(fixture_id,set()).add(uid)
        self.fixtures = {fixture_id:i for i,fixture_id in enumerate(sorted(self.weeks))}
        official = json.loads(gzip.decompress((paths.release/'official-fixtures.json.gz').read_bytes()))
        self.clubs = {f'live-{self.season}-fpl-{row["id"]}': (row['team_h'],row['team_a']) for row in official
                      if f'live-{self.season}-fpl-{row["id"]}' in self.fixtures}
        require(self.clubs.keys() == self.fixtures.keys() and len(self.fixtures) == self.forecast['fixtures'],
                'Original fixture roster differs')
        require(all({self.players[p][1] for p in roster} == set(self.clubs[fixture])
                    for fixture,roster in self.rosters.items()), 'Club keys do not align with the original schedule')

    def verify_import(self, value):
        require(isinstance(value,dict), 'Expected original forecast object')
        require(value.get('forecast_sha256') == self.sha and
                digest({key:member for key,member in value.items() if key != 'forecast_sha256'}) == self.sha,
                'Forecast differs from independently pinned original scenario bytes')
        no_future_fields(value,timestamp(self.cutoff))

    def verify_prepared(self):
        receipt = read(LAB/'pm/input-archive.json')
        for name, record in receipt['files'].items():
            require(file_sha(self.paths.origin/name) == record['sha256'], 'Recovered original input differs: ' + name)
        checkpoint = read(self.paths.frozen/'model/checkpoints/phase5e_core/PARTS_MANIFEST.json')
        require(file_sha(self.paths.origin/'work/core.sqlite3') == checkpoint['sqlite_sha256'],
                'Original historical goalkeeper checkpoint differs')

    def validate_weekly(self, forecast):
        """Verify original IDs and declared shapes even for trusted child output."""
        original = self.forecast
        for field in ('season','gws','data_asof','origin_deadline','scenario_contract','minute_sampler_audit'):
            require(forecast[field] == original[field], f'Weekly anchor differs: {field}')
        require(forecast['scenario_contract']['draws'] == DRAWS, 'Original count is 400 draws')
        require(isinstance(forecast['players'],list) and len(forecast['players']) == len(original['players']),
                'Incomplete weekly player dimension')
        for new, old in zip(forecast['players'], original['players'], strict=True):
            for field in ('id','player_uuid','team_id','position','price_tenths'):
                require(new[field] == old[field], f'Weekly player identity changed: {field}')
            require(len(new['weeks']) == len(old['weeks']), 'Incomplete week dimension')
            for week, archived in zip(new['weeks'],old['weeks'],strict=True):
                require(week['gw'] == archived['gw'], 'Week order differs')
                ids = [row['fixture_uuid'] for row in week['fixtures']]
                require(ids == [row['fixture_uuid'] for row in archived['fixtures']], 'Fixture membership changed')
                minutes, points = (week['scenarios'][key] for key in ('minutes','points'))
                validate_vector(minutes,points,max_minutes=90*len(ids))
                require(real(week['p_play'],0,1) and real(week['xmins'],0,90*len(ids)) and
                        real(week['xpts'],-1_000_000,1_000_000) and abs(sum(points)/DRAWS-week['xpts']) <= 1e-9 and
                        week['xmins'] == week['pm_analytic_minutes'], 'Invalid weekly numerical projection')

    def validate_fixture_sample(self, sample):
        keys(sample, ('fixture_uuid','ordinal','gameweek','season','cutoff','original_forecast_sha256','rng_profile',
                      'timeline_sha256','events_sha256','bonus_bps_sha256','players','override','appearance_bonus'), 'fixture batch')
        fixture_id = sample['fixture_uuid']
        fixture_coordinates(self.fixtures,fixture_id,sample['ordinal'])
        require((sample['gameweek'],sample['season'],sample['cutoff'],sample['original_forecast_sha256']) ==
                (self.weeks[fixture_id],self.season,self.cutoff,self.sha), 'Fixture origin differs')
        require([p['player_uuid'] for p in sample['players']] == sorted(self.rosters[fixture_id]), 'Fixture axis must use original players')
        for row in sample['players']:
            keys(row,('player_uuid','club_id','minute','point','analytic_minute','p_play'), 'player sample')
            require(row['club_id'] == self.players[row['player_uuid']][1] and
                    real(row['analytic_minute'],-1e-12,90+1e-12) and real(row['p_play'],-1e-12,1+1e-12),
                    'Invalid fixture player or analytic moments')
            validate_vector(row['minute'],row['point'])
