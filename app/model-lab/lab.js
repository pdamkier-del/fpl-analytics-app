'use strict';

const repository = 'https://github.com/pdamkier-del/fpl-analytics-app';
const $ = (id) => document.getElementById(id);
const root = document.body.dataset.root;
const pageScope = document.body.dataset.scope;
const requestedView = new URL(location.href).searchParams.get('view');
const state = {scope: pageScope === 'all' && requestedView === 'shared' ? 'shared' : pageScope,
  selection: '', limit: 18};

const labels = Object.freeze({
  probability: 'Sandsynlighed', proportion: 'Andel', distribution: 'Fordeling',
  joint_distribution: 'Fælles fordeling', boolean: 'Indikator', scalar: 'Skalar',
  identifier: 'Identitet', integer: 'Heltal', timestamp: 'Tidspunkt',
  categorical: 'Kategori', array: 'Vektor eller matrix', structured: 'Struktureret', unknown: 'Ukendt',
  observed: 'Observeret', derived: 'Afledt', dynamic: 'Dynamisk', piecewise: 'Stykvist konstant',
  estimated: 'Estimeret', stable: 'Stabil', fixed: 'Fast', estimated_frozen: 'Estimeret, frosset',
  player: 'Spiller', observed_player_fixture: 'Observeret spiller–kamp', player_fixture: 'Spiller–kamp',
  team_fixture: 'Hold–kamp', player_role: 'Spiller–rolle', fixture: 'Kamp', forecast_origin: 'Forecast-origin',
  dataset: 'Datasæt', function: 'Funktion', event: 'Hændelse', definition: 'Matematisk definition',
  active: 'Aktiv', decision: 'Besluttet', simulated: 'Simuleret', diagnostic: 'Diagnostik', legacy_diagnostic: 'Historisk diagnostik',
  optional_inactive: 'Valgfri, inaktiv', unsupported: 'Ukendt eller utilgængelig', frozen: 'Frossen',
});
const display = (value) => labels[value] || value || 'Ukendt';
const count = new Intl.NumberFormat('da-DK');
let library;
let variables;
let consumers;
let groups;

function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  if (className) node.className = className;
  return node;
}
function append(parent, ...nodes) {
  parent.append(...nodes);
  return parent;
}
function link(label, href) {
  const node = element('a', label);
  node.href = href;
  return node;
}
function sourceLink(source) {
  const url = new URL(repository + '/blob/' + (source.revision || library.source_revision) + '/' + source.file);
  url.hash = 'L' + source.lines[0] + '-L' + source.lines[1];
  return link(source.file + ' · ' + source.symbol, url.href);
}
function toggleButton(label, action, className) {
  const node = element('button', label, className);
  node.type = 'button';
  node.addEventListener('click', action);
  return node;
}
function selectVariable(id, focus = true) {
  state.selection = id;
  renderDetail();
  for (const row of $('results').querySelectorAll('button')) {
    if (row.dataset.variable === id) row.setAttribute('aria-current', 'true');
    else row.removeAttribute('aria-current');
  }
  if (focus) $('detail').focus({preventScroll: false});
}
function validateSearchText(text) {
  return String(text).toLocaleLowerCase('da-DK');
}
function belongs(row) {
  return state.scope === 'all' || (state.scope === 'shared' ? row.shared : row.model_groups[state.scope]);
}
function drawResults() {
  const words = validateSearchText($('query').value).split(/\s+/).filter(Boolean);
  const available = library.variables.filter(belongs);
  const results = available.filter((row) => {
    const exactGroup = !$('group').value || Object.values(row.model_groups).includes($('group').value);
    const exactType = !$('type').value || row.mathematical_type === $('type').value;
    const exactLifecycle = !$('lifecycle').value || row.lifecycle === $('lifecycle').value;
    const text = validateSearchText([row.id, row.meaning, row.source.file, row.source.symbol, row.legacy_id, row.code_name].join(' '));
    return exactGroup && exactType && exactLifecycle && words.every((word) => text.includes(word));
  });
  $('hits').textContent = count.format(results.length) + ' af ' + count.format(available.length);
  $('more').hidden = results.length <= state.limit;
  if (!results.some((row) => row.id === state.selection)) state.selection = results[0]?.id || '';
  const items = results.slice(0, state.limit).map((row) => {
    const button = toggleButton(undefined, () => selectVariable(row.id), 'variable-row');
    button.dataset.variable = row.id;
    if (row.id === state.selection) button.setAttribute('aria-current', 'true');
    return append(element('li'), append(button, element('strong', row.id), element('small', row.meaning)));
  });
  $('results').replaceChildren(...items);
  renderDetail();
}
function dependencyButton(edge) {
  const button = toggleButton(undefined, () => selectVariable(edge.id), 'graph-button');
  button.dataset.dependency = edge.id;
  button.append(element('code', edge.id));
  if (edge.layer) button.append(element('small', edge.layer.replaceAll('_', ' ')));
  return button;
}
function graphList(title, edges, empty) {
  return append(element('div', undefined, 'graph-column'), element('h4', title),
    ...(edges.length ? edges.map(dependencyButton) : [element('small', empty, 'muted')]));
}
function dependencyGraph(row) {
  const direct = row.direct_dependencies || [];
  const downstream = consumers.get(row.id) || [];
  const graph = append(element('section', undefined, 'graph'), element('h3', 'Afhængighedsgraf'));
  const arrow = () => {
    const node = element('span', '→', 'graph-arrow');
    node.setAttribute('aria-hidden', 'true');
    return node;
  };
  const current = append(element('div', undefined, 'graph-column graph-focus'), element('h4', 'Valgt variabel'), element('code', row.id));
  graph.append(append(element('div', undefined, 'graph-row'),
    graphList('Direkte input', direct, row.direct_dependencies === null ? 'Ukendt' : 'Ingen registrerede'),
    arrow(), current, arrow(), graphList('Direkte forbrugere', downstream, 'Ingen registrerede')));
  if (row.indirect_dependencies?.length) {
    const indirect = append(element('details'), element('summary', 'Indirekte input (' + row.indirect_dependencies.length + ')'));
    indirect.append(...row.indirect_dependencies.map((id) => dependencyButton({id})));
    graph.append(indirect);
  }
  return graph;
}
function formula(row) {
  const block = element('div', undefined, 'formula');
  const xml = new DOMParser().parseFromString(row.mathml || '', 'text/html');
  const math = xml.querySelector('math');
  if (math) block.append(document.importNode(math, true));
  else block.append(element('code', row.latex));
  if (math) block.append(append(element('details'), element('summary', 'LaTeX-kilde'), element('code', row.latex)));
  return block;
}
function renderDetail() {
  const row = variables.get(state.selection);
  if (!row) {
    $('detail').replaceChildren(element('p', 'Ingen variabler matcher de valgte filtre.'));
    return;
  }
  const good = row.status === 'source_verified';
  const facts = [
    ['Gruppe', groups.get(row.model_groups[state.scope] || row.group)], ['Type', display(row.mathematical_type)],
    ['Enhed', display(row.unit)], ['Entitet', display(row.entity)],
    ['Oprindelse', display(row.origin)], ['Tid', display(row.time)],
  ];
  const readout = append(element('dl', undefined, 'readout'), ...facts.map(([name, value]) =>
    append(element('div'), element('dt', name), element('dd', value))));
  const content = [
    element('span', good ? 'Kildeverificeret' : 'Ukendt', 'badge' + (good ? '' : ' unknown')),
    element('h2', row.id), element('p', row.meaning), readout,
    element('p', library.time_layers[row.information_set], 'muted'),
  ];
  if (row.latex) content.push(formula(row));
  if (row.lifecycle !== 'active' || row.shared) {
    content.push(element('p', [row.shared ? 'Fælles definition' : null,
      row.lifecycle === 'active' ? null : display(row.lifecycle)].filter(Boolean).join(' · '), 'muted'));
  }
  if (row.note) content.push(element('p', row.note));
  content.push(append(element('p', undefined, 'source'), sourceLink(row.source)));
  content.push(dependencyGraph(row));
  $('detail').replaceChildren(...content);
}
function openEntry(id) {
  $('query').value = '';
  $('group').value = '';
  $('type').value = '';
  $('lifecycle').value = '';
  openView('variables');
  selectVariable(id);
}
function rowList(items) {
  return append(element('ul', undefined, 'rows'), ...items.map(([key, value]) =>
    append(element('li'), element('code', key), element('span', value))));
}
function contextPanel(title, ...children) {
  return append(element('article', undefined, 'panel'), element('h2', title), ...children);
}
function operatorView() {
  const selected = library.operators.filter((row) => ['all', 'shared'].includes(state.scope) || row.id.startsWith(state.scope + '.'));
  const panels = selected.map((operator) => {
    const stages = operator.stages.map((stage) => {
      const source = {file: stage.source, symbol: stage.symbol, lines: stage.lines, revision: stage.revision};
      return append(element('details'), element('summary', stage.label),
        element('p', stage.definition), append(element('p', undefined, 'source'), sourceLink(source)),
        ...(stage.typed_inputs || []).map((row) => element('p', row.name + ' · ' + row.type + ' · ' + row.contract)),
        ...stage.outputs.map((id) => toggleButton(id, () => openEntry(id), 'graph-button')));
    });
    const versions = (operator.components || []).map((row) => append(element('li'),
      element('code', row.id + '@' + row.version),
      element('span', Object.entries(row.parameters).map(([key, value]) => key + ' ' + value).join(' · '))));
    return contextPanel(operator.id.split('.')[0].toUpperCase() + '-operator',
      element('p', operator.id + '@' + operator.version),
      ...(versions.length ? [append(element('ul', undefined, 'rows'), ...versions)] : []), ...stages);
  });
  const constraints = library.constraints.map((constraint) => append(element('details'),
    element('summary', constraint.definition),
    ...constraint.entries.map((id) => toggleButton(id, () => openEntry(id), 'graph-button'))));
  return [...panels,
    contextPanel('Statistiske komponenter', ...library.statistical_components
      .filter((component) => belongs(variables.get(component.entry)))
      .map((component) => toggleButton(component.definition, () => openEntry(component.entry), 'graph-button'))),
    contextPanel('Matematiske begrænsninger', ...constraints)];
}
function functionsView() {
  return [
    contextPanel('Fælles matematiske funktioner', ...library.variables
      .filter((row) => row.shared && row.mathematical_type === 'function')
      .map((row) => toggleButton(row.meaning, () => openEntry(row.id), 'graph-button'))),
    contextPanel('Kildefunktioner', ...library.functions.map((row) =>
      ({...row, entries: row.entries.filter((id) => belongs(variables.get(id)))}))
      .filter((row) => row.entries.length).map((row) =>
        append(element('details'), element('summary', row.source.symbol), sourceLink(row.source),
          ...row.entries.map((id) => toggleButton(id, () => openEntry(id), 'graph-button')))))
  ];
}
function parametersView() {
  const rows = library.parameters.filter((row) => ['all', 'shared'].includes(state.scope) || row.model === state.scope);
  const items = rows.map((row) => append(element('li'), element('code', row.id),
    element('span', String(row.value) + ' · ' + display(row.kind)),
    ...(row.source ? [link('Frossen parameterkilde', repository + '/blob/' + library.source_revision + '/' + row.source)] : [])));
  return [contextPanel('Parametre og koefficienter', append(element('ul', undefined, 'rows'), ...items))];
}
function homeView() {
  const destinations = [
    ['MM · Minutmodellen', 'Fælles startopstillinger og fysiske minutfordelinger.', 'mm/'],
    ['PM · Pointmodellen', 'Mål, assists, redninger, forsvarsaktioner og fælles pointtræk.', 'pm/'],
    ['TS · Transferstrategier', 'TS v3 og v4.1, opstillinger, transferøkonomi og chipvurdering.', 'ts/'],
    ['Fælles variabelbibliotek', 'Identiteter, observationer og afledte variable på tværs af modellerne.', '?view=shared'],
    ['Fælles funktionsbibliotek', 'Vægtning, shrinkage, standardisering og sandsynligheder.', '?view=functions'],
    ['Operatorbibliotek', 'Frosne operatorkontrakter, delkomponenter og matematiske begrænsninger.', '?view=operator'],
    ['Samlet komposition', 'Følg MM → PM → TS fra original prognose til anbefalet handling.', '?view=composition'],
    ['Forskningslog', 'Åbne spørgsmål om data og modelstruktur.', '?view=research'],
    ['Reproduktionskvitteringer', 'Originale arkiver, replaydækning og kendte datamangler.', '?view=evidence'],
  ];
  return [append(element('div', undefined, 'destinations'), ...destinations.map(([title, description, href]) =>
    contextPanel(title, element('p', description), link('Åbn ' + title, root + href))))];
}
function compositionView() {
  const current = library.compositions.at(-1);
  return [
    contextPanel('MM → PM → TS → anbefaling',
      ...current.flow.map((step) => append(element('details'), element('summary', step.id.toUpperCase()),
        rowList([['Input', step.input], ['Output', step.output]]),
        toggleButton(step.entry, () => openEntry(step.entry), 'graph-button')))),
    contextPanel('Originale input', rowList([
      ['Informations-cutoff', current.information_cutoff],
      ['Scenariekontrakt', current.scenario_configuration.version + ' · ' + current.scenario_configuration.draws + ' træk'],
      ['Prognose', current.forecast_sha256],
      ['Manager', current.external_inputs.manager.rule],
      ['Starttilstandens checksum', current.external_inputs.manager.sha256],
      ['Kompositionens checksum', current.composition_sha256],
    ])),
  ];
}
function evidenceView() {
  const receipt = library.evidence;
  const replay = library.replay;
  const measurements = [
    ['Spiller–kamp-rækker', count.format(receipt.comparisons.player_fixtures)],
    ['Målmandsrækker', count.format(receipt.comparisons.gk_player_fixtures)],
    ['Repræsentative XI', count.format(receipt.comparisons.representative_xis)],
    ['Fælles træk pr. kamp', count.format(receipt.comparisons.draws)],
    ['Største forskel mellem publicerede MM-felter', String(Math.max(...Object.values(receipt.archived_mm_moments_max_abs)))],
    ['Største afvigelse i betinget minutberegning', receipt.pmf_internal_max_abs.conditional_mean.toExponential(3)],
  ];
  const coverage = library.statistics;
  const ts = library.ts_replay;
  return [
    contextPanel('Verificeret GW13-arkiv', rowList(measurements),
      link('Original forecast og kvittering', repository + '/releases/tag/' + receipt.forecast_reference)),
    contextPanel('PM og fælles scenarier', rowList([
      ['Kampe', count.format(library.pm_replay.fixtures)],
      ['Fælles kampscenarier', count.format(library.pm_replay.pm.coverage.draws)],
      ['Identiske deltager-, hændelses- og scorefelter', count.format(library.pm_replay.pm.identical_fields)],
      ['Største arkivafvigelse', String(Math.max(...Object.values(library.pm_replay.pm.archived_max_abs)))],
    ]), link('Permanent originalt inputarkiv', repository + '/releases/tag/' + library.input_archive.release_tag)),
    contextPanel('TS og managerbeslutninger', rowList([
      ['TS v3 · målscore', String(ts.cases.ts_v3.objective)],
      ['TS v4.1 · målscore', String(ts.cases.ts_v4_1.objective)],
      ['Autosub-træk kontrolleret', count.format(ts.active_autosub_draws)],
      ['Afregningskontroller fra arkiverede simulerede træk', count.format(ts.historical_scorer_draw_checks)],
      ['TC', 'Originale full-half scenarier og matchende kvittering mangler for denne origin'],
    ]), element('p', 'Begge arme bruger samme syntetiske starttilstand og originale PM-scenarier. Målscorerne har forskellige vægte.')),
    contextPanel('Katalogets dækning',
      element('p', count.format(coverage.status.source_verified) + ' kildeverificerede poster og '
        + count.format(coverage.status.unknown) + ' ukendte. ' + coverage.stages + ' beregningsstadier.')),
    contextPanel('Genberegning på originalt input', element('p',
      (replay.archive_reproduction_passed ? 'Arkivkontrol bestået. ' : 'Arkivkontrol har afvigelser. ')
        + count.format(replay.fixtures) + ' kampe fra PR9 og frem blev kørt i den frosne kæde og via adapteren.'),
      rowList([['Identiske tidslinjer', count.format(replay.shared_trace.draws)],
        ['Største forskel for adapterens minut-PMF', String(replay.adapter_minus_original_max_abs.minute_pmf)],
        ['Afvigende arkiverede minuttræk', count.format(replay.archived_scenario_values_differing.minutes)],
        ['Afvigende arkiverede pointtræk', count.format(replay.archived_scenario_values_differing.points)]]),
      element('p', 'De tidligere v2-, PR4- og PR8-stadier leverer de arkiverede input til genberegningen.')),
  ];
}
function researchView() {
  return [contextPanel('Forskningslog', ...library.research_log.map((row) => append(element('details'),
    element('summary', row.question), element('p', 'Status · Ikke undersøgt', 'muted'),
    ...row.references.map((id) => toggleButton(id, () => openEntry(id), 'graph-button')))))];
}
function openView(name) {
  for (const tab of document.querySelectorAll('[data-view]')) {
    if (tab.dataset.view === name) tab.setAttribute('aria-current', 'page');
    else tab.removeAttribute('aria-current');
  }
  $('variables').hidden = name !== 'variables';
  $('other').hidden = name === 'variables';
  if (name === 'variables') drawResults();
  else {
    const views = {home: homeView, operator: operatorView, functions: functionsView, parameters: parametersView,
      evidence: evidenceView, research: researchView, composition: compositionView};
    $('other').replaceChildren(...views[name]());
  }
}
async function load() {
  const response = await fetch(root + 'library.json');
  if (!response.ok) throw new Error('Missing catalogue');
  library = await response.json();
  if (library.schema !== 'fpl.model-lab.library/2.0') throw new Error('Unsupported catalogue');
  variables = new Map(library.variables.map((row) => [row.id, row]));
  groups = new Map(library.groups.map((row) => [row.id, row.name]));
  consumers = new Map();
  for (const row of variables.values()) {
    for (const dependency of row.direct_dependencies || []) {
      if (!consumers.has(dependency.id)) consumers.set(dependency.id, []);
      consumers.get(dependency.id).push({id: row.id, layer: dependency.layer});
    }
  }
  function addOption(select, key, name) {
    const option = element('option', name);
    option.value = key;
    select.append(option);
  }
  const available = library.variables.filter(belongs);
  const visibleGroups = new Set(available.flatMap((row) =>
    ['all', 'shared'].includes(state.scope) ? Object.values(row.model_groups) : [row.model_groups[state.scope]]));
  for (const [group, name] of groups) if (visibleGroups.has(group)) addOption($('group'), group, name);
  for (const type of new Set([...variables.values()].map((row) => row.mathematical_type))) {
    addOption($('type'), type, display(type));
  }
  for (const stage of new Set(available.map((row) => row.lifecycle))) addOption($('lifecycle'), stage, display(stage));
  for (const id of ['query', 'group', 'type', 'lifecycle']) $(id).addEventListener(id === 'query' ? 'input' : 'change', () => {
    state.limit = 18;
    drawResults();
  });
  $('more').addEventListener('click', () => {
    state.limit += 18;
    drawResults();
  });
  for (const tab of document.querySelectorAll('[data-view]')) tab.addEventListener('click', () => openView(tab.dataset.view));
  const revision = state.scope === 'ts' ? library.manager_revision : library.source_revision;
  $('revision').href = repository + '/tree/' + revision;
  $('revision').textContent = 'Kilde ' + revision.slice(0, 8) + ' ↗';
  $('revision').hidden = false;
  $('load').hidden = true;
  const content = {
    mm: ['Minutmodellen', 'Fra kendte kampdata til fælles startopstillinger og spilleres minutfordelinger.', 'minute_pmf'],
    pm: ['Pointmodellen', 'Fra fælles minutter og kamphændelser til FPL-point, bonus og scenarier.', 'pm.xPts'],
    ts: ['Transferstrategier', 'Oprindelige transferstier, opstillinger og chipberegninger fra den fælles prognose.', 'ts.recommended_action'],
    shared: ['Fælles variabelbibliotek', 'Definitioner med samme betydning og enhed på tværs af modellerne.', 'math.shrinkage'],
  }[state.scope];
  if (content) {
    const [title, description, selection] = content;
    $('lab-title').textContent = title;
    $('lab-description').textContent = description;
    state.selection = selection;
    openView('variables');
  } else {
    openView(['functions', 'operator', 'parameters', 'evidence', 'research'].includes(requestedView) ? requestedView : 'home');
  }
}
load().catch(() => {
  $('load').textContent = 'Kataloget kunne ikke åbnes. Prøv at genindlæse siden.';
});
