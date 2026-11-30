"""Display metadata and reviewed lineage for the catalogue's executable edges."""
from model_lab.engine.contracts import PORTS

# These are the active fields where a well-formed graph alone can silently
# drop the mathematical input. Keep each rule next to the port descriptors.
REQUIRED_FIELDS = {
    'pm.appearance_pts': ('points', {'timeline'}),
    'pm.regular_save_lambda': ('saves', {'timeline','pm.lambda_saves','pm.lambda_pen','pm.conditional_penalty_conversion','pm.p_penalty_save_given_miss'}),
    'pm.ordinary_intensity': ('goals/match', {'pm.lambda_home_goals','pm.lambda_away_goals','pm.lambda_pen','pm.conditional_penalty_conversion','pm.own_goal_expected_mass'}),
    'ts.data_asof': ('UTC', {'cutoff','ts.goalkeeper_evidence_at'}),
    'ts.position': ('category', {'official_element_type'}),
    'ts.snapshot.valid': ('bool', {'ts.data_asof','ts.manager.observed_at','ts.origin_deadline','ts.snapshot.decision_at','ts.forecast_sha256','ts.snapshot.validation_now'}),
    'ts.guard.virtual_team': ('state', set()),
    'weekly.minutes': ('physical_minute', {'physical.shared_minutes','fixture_uuid','player_uuid'}),
    'weekly.points': ('fpl_point', {'pm.scenarios','fixture_uuid','player_uuid'}),
}

PORT_LINKS = {
    'timeline':('mm_timeline','[draw, identified player, interval]'),
    'physical.shared_minutes':('fixture_samples','players[].minute'),
    'pm.scenarios':('fixture_samples','players[].minute and players[].point'),
    'pm.goal_event':('pm_events','[draw, ordered event]'),
    'weekly.minutes':('weekly_samples','players[].weeks[].scenarios.minutes'),
    'weekly.points':('weekly_samples','players[].weeks[].scenarios.points'),
    'ts.recommended_action':('recommendation','plan.path on the chip-free Lab path'),
}

SHAPES = {
    'minute_pmf': ('real64', [91], 'nonnegative probability mass for minute 0 through 90 with total 1'),
    'official_element_type': ('integer', [], '{1, 2, 3, 4} in the official origin roster'),
    'xmins': ('real64', [], '[0, 90], expected physical minutes per fixture'),
    'pm.expected_minutes': ('real64', [], '[0, 90], arithmetic mean of physical minute draws'),
    'pm.control.expected_minutes': ('real64', [], '[0, 90], upstream exposure for rates'),
    'ts.play': ('boolean', [400,15], 'true iff simulated physical minutes are positive'),
    'ts.captain_matrix': ('real64', [11,11], 'finite except the excluded diagonal, equal to negative infinity'),
    'ts.weights': ('real64', ['horizon'], 'positive weights indexed by same-GW offset, maximum length 6'),
    'ts.weights_v41': ('real64', ['horizon'], 'positive objective weights indexed by same-GW offset, maximum length 6'),
}

# Version and selector pairs for the fixed read-only TS catalogue. The
# executable operator registry is separate and uses a direct call allowlist.
TS_SELECTORS = {
    'ts.b.v3': ('3.0.0','plan_chip_free','0.plan'),
    'ts.b.v4_1': ('4.1.0','plan_chip_free','1.plan'),
    'ts.b.scorer': ('1.0.0','score_shared',''),
    'ts.b.fh': ('1.0.0','recommend','chip_assessment.candidate_lineups.free_hit'),
    'ts.b.wc': ('1.0.0','recommend','chip_assessment.candidate_lineups.wildcard'),
    'ts.b.bb': ('1.0.0','recommend','chip_assessment.bb_gain'),
    'ts.b.tc': ('2.0.0','assess_tc',''),
    'ts.b.chip_coordinator': ('1.0.0','recommend','chip_assessment'),
    'ts.b.wc_bb_followup': ('1.0.0','recommend','wildcard_followup.bench_boost'),
    'ts.settle': ('1.0.0','settled_points',''),
    'ts.state_transition': ('1.0.0','apply_squad',''),
}

ORIGINS = frozenset({'observed','derived','estimated','simulated','decision','parameter','frozen','definition','unknown'})

SCALAR = {
    'scalar': ('real','finite'),
    'probability': ('real','closed interval [0,1]'),
    'proportion': ('real','closed interval [0,1]'),
    'integer': ('integer','integral'),
    'boolean': ('boolean','true or false'),
    'timestamp': ('UTC timestamp','timezone-aware'),
    'categorical': ('category','vocabulary from the declared entity or operator'),
    'identifier': ('key','entity-scoped; scope in identity metadata'),
}


def validate_lineage(row, dependencies, layers):
    if row['origin'] not in ORIGINS:
        raise ValueError('Choose one origin classification: ' + row['id'])
    if row['id'] in REQUIRED_FIELDS:
        unit, expected = REQUIRED_FIELDS[row['id']]
        if row['unit'] != unit or set(dependencies) != expected:
            raise ValueError('Incompatible mathematical unit or dependency: ' + row['id'])
    if 'ts_outcome' in layers and row['information_set'] not in {'ts_outcome','ts_observation'}:
        raise ValueError('Future outcome label in forecast lineage: ' + row['id'])


def describe(row):
    if row['id'] in PORT_LINKS:
        name, member = PORT_LINKS[row['id']]
        return {'status':'executable_port','port':name,'member':member,'contract':PORTS[name].document()}

    kind = row['mathematical_type']
    item = dict(status='descriptive', mathematical_type=kind, unit=row['unit'], entity=row['entity'],
                time_layer=row['information_set'], origin=row['origin'])
    if row['id'] in SHAPES:
        dtype, shape, domain = SHAPES[row['id']]
        item.update(value_type=dtype, mathematical_shape=shape, domain=domain)
    elif kind in SCALAR:
        dtype, domain = SCALAR[kind]
        item.update(value_type=dtype, mathematical_shape=[], domain=domain)
    else:
        # A vector label lacks a storage type or axis schema. Evidence must
        # be established before an unresolved definition is used as a port.
        item.update(value_type=None, mathematical_shape=None, domain=None)
    if row['status'] == 'unknown':
        item['status'] = 'blocked'
    return item
