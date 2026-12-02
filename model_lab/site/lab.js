'use strict';

const repository = 'https://github.com/pdamkier-del/fpl-analytics-app';
const base = new URL(document.body.dataset.root, location.href);
const buildId = document.body.dataset.build;
const P = window.LabPlots;
const W = window.ModelWorkspace;
const B = window.ModelBuilder;
const X = window.ModelExperiments;
const F = window.FormulaWorkspace;
const integer = new Intl.NumberFormat('da-DK');
const number = new Intl.NumberFormat('da-DK',{maximumFractionDigits:4});
const percent = new Intl.NumberFormat('da-DK',{style:'percent',maximumFractionDigits:2});
const localTime = new Intl.DateTimeFormat('da-DK',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Copenhagen'});
const localDay = new Intl.DateTimeFormat('da-DK',{day:'numeric',month:'short',timeZone:'Europe/Copenhagen'});
const routeNames = {home:'Forside',variables:'Variabler',functions:'Funktioner',parameters:'Parametre',operator:'Operatorer',
  models:'Model Explorer',players:'Spillere',teams:'Hold',matches:'Kampe',data:'Data og arkiver',workspace:'Model Workspace',
  builder:'Mathematical Builder',experiments:'Experiment Lab',evaluation:'Historisk evaluering',
  evidence:'Verifikation',research:'Forskningslog',formula:'Modeller',composition:'Komposition',compare:'Spillersammenligning',search:'Søgning',trace:'Numerisk spor'};
const routes = {home:'',variables:'library/',models:'models/',players:'players/',teams:'teams/',matches:'matches/',data:'data/',
  workspace:'workspace/',builder:'builder/',experiments:'experiments/',evaluation:'evaluation/'};
const captions = {mm:'MM · Minutter',pm:'PM · Point',ts:'TS · Transfers',shared:'Fælles'};
const names = {source_verified:'Kildeverificeret',observed:'Observeret',derived:'Afledt',estimated:'Estimeret',simulated:'Simuleret',
  decision:'Besluttet',parameter:'Parameter',frozen:'Frossen',active:'Aktiv',legacy_diagnostic:'Historisk diagnostik',
  diagnostic:'Diagnostik',experimental:'Eksperimentel',optional_inactive:'Valgfri, inaktiv',unsupported:'Utilgængelig',unknown:'Ukendt',
  probability:'Sandsynlighed',distribution:'Fordeling',proportion:'Andel',array:'Vektor/matrix',integer:'Heltal',
  scalar:'Skalar',boolean:'Indikator',timestamp:'Tidspunkt',identifier:'Identitet',categorical:'Kategori',structured:'Struktureret',
  player:'Spiller',player_fixture:'Spiller–kamp',observed_player_fixture:'Observeret spiller–kamp',team_fixture:'Hold–kamp',
  player_role:'Spiller–rolle',forecast_origin:'Prognoseorigin',fixture:'Kamp',dataset:'Datasæt',function:'Funktion',
  'PASS':'PASS','FAIL':'FAIL','BLOCKED':'BLOCKED','NOT TESTED':'NOT TESTED'};
const $ = (id) => document.getElementById(id);
const display = (value) => names[value] || value || 'Ukendt';
const normalized = (text) => String(text ?? '').toLocaleLowerCase('da-DK').normalize('NFD').replace(/\p{Diacritic}/gu,'');
const date = (timestamp, short=false) => timestamp ? (short ? localDay : localTime).format(new Date(timestamp)) : 'Utilgængelig';
const format = (value,unit) => {
  if (value === null || value === undefined || (typeof value === 'number' && !Number.isFinite(value))) return 'Utilgængelig';
  if (typeof value === 'boolean') return value ? 'Ja' : 'Nej';
  if (typeof value === 'number') return ['probability','fraction'].includes(unit) ? percent.format(value) : number.format(value);
  return String(value);
};
let library, archive, fieldById, playerById, teamById, fixtureByUuid, checks, stageById, stagesByField, groupById, forward, provenanceByField;
const pending = new Map();

function el(tag, value, className) {
  const node=document.createElement(tag);
  if(value!==undefined && value!==null) node.textContent=value;
  if(className) node.className=className;
  return node;
}
function add(node,...children) {
  node.append(...children.filter((child)=>child!==null && child!==undefined));
  return node;
}
function link(label, href, className, local=false) {
  const node=el('a',label,className);
  node.href=href;
  if(local) node.dataset.route='';
  return node;
}
function address(view, values={}) {
  const {scope,...parameters}=values;
  const location = scope && ['mm','pm','ts'].includes(scope) ? `${scope}/` : (routes[view] ?? '');
  const url = new URL(location,base);
  if(scope==='shared') url.searchParams.set('view','shared');
  else if(view!=='home'&&(!routes[view]||scope&&scope!=='all'&&view!=='variables')) url.searchParams.set('view',view);
  for(const [key,value] of Object.entries(parameters)) if((value!==''||key==='ws') && value!==undefined && value!==null) url.searchParams.set(key,value);
  return W.carry(url).href;
}
function goLink(label,view,parameters={},className) {return link(label,address(view,parameters),className,true);}
function defLink(id,label=id,className='') {return goLink(label,'variables',{var:id},className);}
function sourceLink(source, label) {
  const url=new URL(repository+'/blob/'+(source.revision||library.source_revision)+'/'+source.file);
  if(source.lines) url.hash='L'+source.lines[0]+'-L'+source.lines[1];
  return link(label || source.file+' · '+source.symbol,url.href);
}
function sourceFile(name) {return link(name,repository+'/blob/'+(library.site_source||'model-lab/library-explorer')+'/model_lab/'+name);}
function entry(id) {return fieldById.get(library.aliases[id] || id);}
function button(label,callback,className) {
  const node=el('button',label,className);node.type='button';node.addEventListener('click',callback);return node;
}
function labelInput(label,input) {
  input.setAttribute('aria-label',label);
  return add(el('label'),el('span',label),input);
}
function options(items, selected, all='') {
  const field=el('select');
  if(all) {const option=el('option',all);option.value='';field.append(option);}
  for(const [value,name] of items) {const option=el('option',name ?? value);option.value=value;field.append(option);}
  if(selected!==undefined && [...field.options].some(option=>option.value===String(selected))) field.value=selected;
  return field;
}
function textInput(label,value='') {const node=el('input'); node.type='search';node.value=value;node.placeholder=label;return node;}
function readout(items) {
  return add(el('dl',undefined,'readout'),...items.map(([name,value])=>add(el('div'),el('dt',name),add(el('dd'),value ?? 'Ukendt'))));
}
function panel(title,...children) {return add(el('section',undefined,'panel'),title?el('h2',title):null,...children);}
function notice(message) {return add(el('div',undefined,'notice'),el('p',message));}
function details(title,...children) {return add(el('details'),el('summary',title),...children);}
function badge(text,style='') {return el('span',text,'badge '+style);}
function formula(row) {
  if(!row.latex) return null;
  const parsed=new DOMParser().parseFromString(row.mathml || '','text/html');
  const math=parsed.querySelector('math');
  return add(el('div',undefined,'formula'),math ? document.importNode(math,true) : el('code',row.latex),
    details('LaTeX',el('code',row.latex)));
}
function table(columns, rows, description='', className='') {
  const headers=columns.map((label)=>{const th=add(el('th'),label);th.scope='col';return th;});
  const node=add(el('table',undefined,className),add(el('thead'),add(el('tr'),...headers)),
    add(el('tbody'),...rows.map((row)=>add(el('tr'),...row.map((cell)=>add(el('td'),cell ?? 'Utilgængelig'))))));
  const wrap=add(el('div',undefined,'table-wrap'),node);wrap.tabIndex=0;
  if(description) {wrap.setAttribute('role','region');wrap.setAttribute('aria-label',description);}
  return wrap;
}
function heading(title, description='', after=null) {
  return add(el('div',undefined,'heading'),add(el('div'),el('h1',title),description?el('p',description):null),after);
}
function sectionHead(title,...children) {return add(el('div',undefined,'section-head'),el('h2',title),...children);}
function kpis(values) {
  return add(el('div',undefined,'kpis'),...values.map(([value,label])=>
    add(el('div',undefined,'kpi'),el('strong',value),el('span',label))));
}
function card(title, view, parameters, description) {
  const node=goLink('',view,parameters,'card');return add(node,el('h3',title),el('p',description));
}
function headingRef(section,subsection) {
  const nodes=[goLink('Model Lab','home')];
  if(section && section!=='home') nodes.push(el('span','/'),subsection?goLink(routeNames[section],section):el('span',routeNames[section]));
  if(subsection) nodes.push(el('span','/'),el('span',subsection));
  $('crumbs').replaceChildren(...nodes);
}
function backLink(fallback,label='Tilbage') {
  const node=goLink(label,fallback,{},'button');
  if(history.state?.labDepth>0) node.addEventListener('click',(event)=>{
    if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey) return;
    event.preventDefault();event.stopPropagation();history.back();
  });
  return node;
}
function navigate(url) {
  if(F&&context().view==='formula') {
    const target=new URL(url,base);
    const pathname=target.pathname.slice(base.pathname.length);
    if(['workspace/','builder/','evaluation/'].includes(pathname)&&!target.searchParams.has('view')) {
      const current=context().params;
      const transfer=pathname==='builder/'&&target.searchParams.get('slot')!=='role';
      if(pathname!=='builder/'||transfer) url=address('formula',{model:transfer?'ts':current.get('model'),
        term:transfer?null:current.get('term'),lens:pathname==='evaluation/'?'quality':'effect',...Object.fromEntries(target.searchParams)});
    }
  }
  history.pushState({labDepth:(history.state?.labDepth||0)+1},'',url);
  window.scrollTo(0,0);
  render();
}
async function fetchFile(relative, expected) {
  const url=new URL(relative,base);
  if(buildId) url.searchParams.set('v',buildId);
  const response=await fetch(url);
  if(!response.ok) throw new Error('Kan ikke indlæse '+relative+' (HTTP '+response.status+')');
  if(!expected) return response.json();
  const bytes=await response.arrayBuffer();
  const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
  if([...digest].map((item)=>item.toString(16).padStart(2,'0')).join('')!==expected.sha256 || bytes.byteLength!==expected.bytes) {
    throw new Error('Kontrolsum afviger for '+relative);
  }
  return JSON.parse(new TextDecoder().decode(bytes));
}
function part(relative) {
  const expected=archive.assets[relative];
  if(!expected) return Promise.reject(new Error('Data findes ikke i denne origin'));
  const key=origin().sha256+':'+expected.sha256+':'+relative;
  if(!pending.has(key)) pending.set(key,fetchFile('archive/'+relative,expected).catch((error)=>{pending.delete(key);throw error;}));
  return pending.get(key);
}
function player(id) {return playerById.get(Number(id));}
function team(id) {return teamById.get(Number(id));}
function playerLink(id) {return goLink(player(id)?.name || 'Spiller '+id,'players',{id});}
function teamLink(id) {return goLink(team(id)?.name || 'Hold '+id,'teams',{id});}
function matchName(match,short=false) {
  const key=short?'short':'name';
  return (team(match.home)?.[key]||match.home)+' – '+(team(match.away)?.[key]||match.away);
}
function matchLink(match,short=false) {return goLink(matchName(match,short),'matches',{id:match.id});}
function origin() {return archive.origins[0];}
function sourceRef(id, known=archive.sources[id]?.cutoff) {
  const row=archive.sources[id];
  if(!row) return el('span','Kilde utilgængelig');
  const source=goLink(row.label,'data',{id});
  return add(el('span'),source, known?' · '+date(known):'');
}
function prepareIndexes() {
  fieldById=new Map(library.variables.map((row)=>[row.id,row]));
  playerById=new Map(archive.players.map((row)=>[row.id,row]));
  teamById=new Map(archive.teams.map((row)=>[row.id,row]));
  fixtureByUuid=new Map(archive.fixtures.map((row)=>[row.uuid,row]));
  checks=new Map(library.audit.checks.map((row)=>[row.id,row]));
  groupById=new Map(library.groups.map((row)=>[row.id,row.label||row.name||row.id]));
  forward=new Map();stageById=new Map();stagesByField=new Map();provenanceByField=new Map();
  for(const [index,op] of library.operators.entries()) {
    const model=op.id.split('.')[0];
    for(const stage of op.stages) {
      const key=model+'.'+stage.id;
      stageById.set(key,{...stage,model,key,op,index});
      for(const row of library.variables) {
        if(!stage.outputs.includes(row.id) && !Object.values(row.model_groups).some((group)=>stage.groups.includes(group))) continue;
        if(!stagesByField.has(row.id)) stagesByField.set(row.id,[]);
        stagesByField.get(row.id).push(key);
      }
    }
  }
  for(const row of library.variables) {
    for(const dep of row.direct_dependencies ?? []) {
      if(!forward.has(dep.id)) forward.set(dep.id,[]);
      forward.get(dep.id).push({id:row.id,layer:dep.layer});
    }
  }
  for(const [source,details] of Object.entries(archive.sources)) {
    for(const group of details.groups) for(const [field,meta] of Object.entries(archive.fields[group])) {
      if(!provenanceByField.has(meta.definition)) provenanceByField.set(meta.definition,[]);
      provenanceByField.get(meta.definition).push({source,group,field,label:meta.label});
    }
  }
}

function home(out) {
  const stats=library.statistics, cover=archive.coverage;
  const intro=add(el('div'),el('h1','Matematisk bibliotek & Model Explorer'),
    el('p','Undersøg, hvordan observationer, modeller og fælles scenarier bliver til FPL-anbefalinger.'),
    goLink('Åbn biblioteket','variables',{},'button'));
  const comp=library.compositions.find((row)=>row.flow);
  const chain=add(el('div',undefined,'chain'),el('h3','Beregningskæde'),...comp.flow.map((step)=>
    add(defLink(step.entry,'',undefined),el('strong',captions[step.id] || entry(step.entry)?.id),el('span','→'))));
  out.append(add(el('section',undefined,'hero'),intro,chain),
    kpis([[integer.format(stats.variables),'Definitioner'],[integer.format(stats.direct_edges),'Direkte relationer'],
      [integer.format(cover.players),'Spillere i arkivet'],[integer.format(cover.matches),'Kampe med fælles draws']]),
    ...(archive.workspace?[sectionHead('Forskningsarbejde'),
      add(el('div',undefined,'grid research-start'),
        card('MM og PM','workspace',{},'Undersøg spilletid, pointregler og deres konsekvenser på de fælles kamptræk.'),
        archive.builder?card('TS','builder',{},'Redigér vægte og sammenlign transferplaner på samme starttilstand.'):null),
      add(el('div',undefined,'grid'),
        card('Historisk evaluering','evaluation',{},'Sammenlign prognoser og officielle udfald for fælles populationer.'),
        archive.experiments?card('Experiment Lab','experiments',{},'Fastlæg kandidater, sammenlign resultater og gem konklusionen i forsøgsloggen.'):null),
      library.site_source?add(el('p'),link('Start egne beregninger',repository+'/blob/'+library.site_source+
        '/docs/model-lab/RELEASE_READINESS.md#start-egne-beregninger')):null]:[]),
    sectionHead('Undersøg arkivet',goLink(origin().label+'–'+origin().gws.at(-1),'data',{id:'forecast'},'pill')),
    add(el('div',undefined,'cards'),
      card('Spillere','players',{},'Historiske observationer, minutter, point og seksugersprognoser.'),
      card('Hold','teams',{},'Historik, målintensiteter, formationsfordelinger og opstillinger.'),
      card('Kampe','matches',{},'Følg de samme minut- og pointtræk for begge hold.'),
      card('Model Explorer','models',{},'Gennemgå MM, PM, TS og chipoperatorernes faktiske trin.'),
      card('Data og arkiver','data',{},'Kilder, checksums, dækning og søgbare datatabeller.'),
      card('Verifikation','evidence',{},'Semantisk dækning, eksekverbare porte og replaykvitteringer.')),
    panel('Reference',el('p',origin().label+' · Cutoff '+date(origin().cutoff)+' · publiceret '+date(origin().publication)),
      goLink('Se originalt arkiv og afgrænsninger','data',{id:'forecast'})));
}

function rankSearch(rows,query) {
  const q=normalized(query).trim(), words=q.split(/\s+/).filter(Boolean);
  return rows.filter((row)=>words.every((word)=>row.search.includes(word)))
    .sort((a,b)=>{const score=(r)=>r.keys[0]===q?0:r.keys.includes(q)?1:r.keys[0]?.startsWith(q)?2:3;
      return score(a)-score(b) || a.title.localeCompare(b.title,'da');});
}
function searchRow(title, info, aliases, view, parameters) {
  const keys=[title,...aliases].map(normalized);
  return {title,info,keys,search:[...keys,normalized(info)].join(' '),view,parameters};
}
function definitionSearch(row) {
  return searchRow(row.id,row.meaning,[row.id.split('.').at(-1),row.source.symbol,row.source.file,row.legacy_id,row.code_name,row.unit,
    ...Object.keys(library.aliases).filter((alias)=>library.aliases[alias]===row.id)],'variables',{var:row.id});
}
function catalogueResults(records,destination,sortTitle,limit=20) {
  const rows=el('div');let offset=0;
  const previous=button('Forrige',()=>{offset-=limit;draw();});
  const next=button('Næste',()=>{offset+=limit;draw();});
  const counter=el('span',undefined,'muted');counter.setAttribute('role','status');
  const nav=add(el('div',undefined,'pagination'),previous,counter,next);
  function draw() {
    const entries=records.slice(offset,offset+limit);
    previous.disabled=offset===0;next.disabled=offset+limit>=records.length;
    counter.textContent=records.length ? `${offset+1}–${offset+entries.length} af ${integer.format(records.length)}` : 'Ingen resultater';
    rows.replaceChildren(entries.length ? destination(entries):el('p','Ingen poster matcher søgningen.','muted'));
    nav.hidden=records.length===0;
  }
  draw();
  return add(el('div'),sortTitle?el('h3',sortTitle):null,rows,nav);
}
function linkRows(rows) {
  return add(el('ul'),...rows.map((row)=>add(el('li'),add(goLink('',row.view,row.parameters,'item'),el('strong',row.title),el('small',row.info)))));
}
function statusFor(row) {
  return add(el('div',undefined,'badges'),badge(row.status==='source_verified'?'Kildeverificeret':'Kilde ukendt',row.status==='source_verified'?'pass':'blocked'),
    badge('Semantik · '+row.semantic_status,row.semantic_status.toLowerCase()),
    row.mathematical_contract?.status==='executable_port' ? badge('Eksekverbar port','port') : null);
}
function uniqueOptions(rows, accessor, labeling=display) {
  return [...new Set(rows.flatMap(accessor).filter(Boolean))].sort((a,b)=>labeling(a).localeCompare(labeling(b),'da')).map((value)=>[value,labeling(value)]);
}
function filterGroup(labels, optionsFor, render) {
  const box=el('div',undefined,'filters');
  const objects={};
  for(const [key,label] of Object.entries(labels)) {
    const selector=options(optionsFor(key),undefined,'Alle');selector.dataset.filter=key;
    selector.addEventListener('change',()=>render());objects[key]=selector;box.append(labelInput(label,selector));
  }
  return {box, values:()=>Object.fromEntries(Object.entries(objects).map(([key,node])=>[key,node.value]))};
}
function variables(out,params,scope) {
  const selected=entry(params.get('var') || params.get('id') || '');
  headingRef('variables',selected?.id);
  const rowList=library.variables.filter((row)=>scope==='all' || (scope==='shared'?row.shared:Boolean(row.model_groups[scope])));
  const headline=scope==='all'?'Variabler':captions[scope]+' · Variabler';
  out.append(heading(headline,'Definitioner, matematik og tovejssporbarhed fra det kanoniske bibliotek.'));
  out.append(add(el('nav',undefined,'scope-nav'),...[['all','Alle'],...Object.entries(captions)].map(([key,label])=>{
    const node=goLink(label,'variables',{scope:key},'pill');if(scope===key)node.setAttribute('aria-current','true');return node;})));
  const search=textInput('Navn, symbol eller kildefunktion',params.get('q')||'');search.id='query';
  const labels={entity:'Entitet',model:'Model',stage:'Beregningsstadium',mathematical_type:'Matematisk type',unit:'Enhed',origin:'Oprindelse',
    information_set:'Tidslag',semantic_status:'Matematisk evidens',status:'Kildestatus',lifecycle:'Livscyklus',version:'Kildeversion', group:'Gruppe'};
  const get=(row,key)=>key==='model'?Object.keys(row.model_groups):key==='stage'?stagesByField.get(row.id)||[]:
    key==='version'?[row.source.revision||library.source_revision]:key==='group'?Object.values(row.model_groups):[row[key]];
  const describe=(key,value)=>key==='model'?captions[value]||value:key==='stage'?stageById.get(value).label:
    key==='version'?value.slice(0,12):key==='group'?groupById.get(value)||value:display(value);
  const list=el('div',undefined,'search-list panel'), result=el('div');
  const target=el('article',undefined,'panel detail');target.id='detail';target.tabIndex=-1;
  const filter=filterGroup(labels,(key)=>uniqueOptions(rowList,(row)=>get(row,key),(v)=>describe(key,v)),refresh);
  out.append(panel(null,labelInput('Søg i definitioner',search),details('Filtrér efter enhed, model, stadie og status',filter.box)),
    add(el('div',undefined,'catalog'),add(list,el('h2','Definitioner'),result),target));
  const index=rowList.map((row)=>({...definitionSearch(row),row}));
  function refresh() {
    const filters = filter.values();
    const rows=rankSearch(index.filter(({row})=>Object.entries(filters).every(([key,v])=>!v||get(row,key).includes(v))),search.value);
    result.replaceChildren(catalogueResults(rows,(page)=>add(el('ul'),...page.map((record)=>{
      const anchor=goLink('',record.view,{...record.parameters,q:search.value},'item');
      anchor.dataset.variable=record.row.id;
      if(selected?.id===record.row.id) anchor.setAttribute('aria-current','true');
      return add(el('li'),add(anchor,el('strong',record.title),el('small',record.info)));
    })),null,16));
    showDefinition(target,selected || rows[0]?.row);
  }
  search.addEventListener('input',refresh);
  refresh();
}

function edges(id,direction) {return direction==='in' ? entry(id)?.direct_dependencies || [] : forward.get(id)||[];}
function lineage(start,direction) {
  const related=new Map();const queue=[start];
  for(let i=0;i<queue.length;i++) for(const edge of edges(queue[i],direction)) {
    if(edge.id===start || related.has(edge.id)) continue;
    related.set(edge.id,{...edge,parent:queue[i],depth:(related.get(queue[i])?.depth || 0)+1});queue.push(edge.id);
  }
  return related;
}
function shortestPath(start,target,related) {
  if(!related.has(target)) return null;
  const path=[target];
  while(path.at(-1)!==start) path.push(related.get(path.at(-1)).parent);
  return path.reverse();
}
function relationBlock(edge) {
  const node=defLink(edge.id,'','graph-node');node.dataset.dependency=edge.id;
  return add(node,el('code',edge.id),edge.layer ? el('small',edge.layer):null);
}
function rankedRelations(relations,allow) {return [...relations.values()].filter((row)=>row.depth>1&&allow(row.id)).sort((a,b)=>a.depth-b.depth||a.id.localeCompare(b.id));}
function linkage(row) {
  const model=options([['mm','MM'],['pm','PM'],['ts','TS'],['shared','Fælles']],undefined,'Alle modeller');
  const stage=options([...stageById].map(([key,v])=>[key,captions[v.model]+' · '+v.label]),undefined,'Alle stadier');
  const graph=el('div',undefined,'graph');const graphBody=el('div');
  const inputs=lineage(row.id,'in'), uses=lineage(row.id,'out');
  function branch(found,direction,trail) {
    const rest=edges(found.id,direction).filter((edge)=>!trail.has(edge.id));
    const tree=details('Udvid '+found.id,relationBlock(found));tree.className='detail-tree';
    tree.addEventListener('toggle',()=>{
      if(!tree.open||tree.hasAttribute('data-loaded')) return;
      tree.dataset.loaded='';
      if(rest.length) tree.append(...rest.map((edge)=>branch(edge,direction,new Set([...trail,found.id]))));
      else tree.append(el('small','Ingen yderligere relationer i denne retning.'));
    });
    return tree;
  }
  function pathDisplay(path,heading) {
    if(!path) return null;
    return add(el('div'),el('h4',heading),add(el('div',undefined,'pills'),...path.flatMap((id,i)=>
      i?[el('span','→'),defLink(id,id,'pill')]:[defLink(id,id,'pill')])));
  }
  function redraw() {
    const allow=(id)=>Boolean((!model.value||entry(id)?.model_groups[model.value])&&(!stage.value||(stagesByField.get(id)||[]).includes(stage.value)));
    function column(label,all) {
      const records=all.filter((edge)=>allow(edge.id));
      return add(el('div',undefined,'graph-col'),el('h4',label),...(records.length?records.map(relationBlock):[el('small',row.direct_dependencies===null?'Ukendt':'Ingen i filteret')]));
    }
    function indirect(label,tree) {
      const related=rankedRelations(tree,allow);
      return details(label+' ('+integer.format(related.length)+')',
        related.length?catalogueResults(related,(rows)=>add(el('div',undefined,'rel-list'),...rows.map(relationBlock)),null,30):el('p','Ingen i filteret.','muted'));
    }
    const ins=edges(row.id,'in'),outs=edges(row.id,'out');
    graphBody.replaceChildren(add(el('div',undefined,'graph-grid'),column('Direkte input',ins),
      add(el('div',undefined,'graph-focus'),el('code',row.id)),column('Direkte forbrugere',outs)),
      indirect('Indirekte input',inputs),indirect('Indirekte forbrugere',uses));
    if(ins.length||outs.length) graphBody.append(details('Udvid grafen trin for trin',
      add(el('div',undefined,'grid'),add(el('div'),el('h4','Mod kilder'),...ins.filter(edge=>allow(edge.id)).map(edge=>branch(edge,'in',new Set([row.id])))),
        add(el('div'),el('h4','Mod output'),...outs.filter(edge=>allow(edge.id)).map(edge=>branch(edge,'out',new Set([row.id])))))));
  }
  model.addEventListener('change',redraw);stage.addEventListener('change',redraw);redraw();
  graph.append(el('h3','Afhængighedsgraf'),el('small','Retningen følger bibliotekets dokumenterede relationer. Numeriske spor knyttes til en bestemt arkivværdi.'),
    add(el('div',undefined,'graph-controls'),labelInput('Filtrér relationer efter model',model),labelInput('Filtrér relationer efter stadie',stage)),graphBody);
  const comp=library.compositions.find((v)=>v.flow);
  const targets=comp.flow.filter((step)=>step.id==='pm'||step.id==='action').map((step)=>step.entry);
  for(const id of targets) {
    const path=shortestPath(row.id,id,uses);
    if(path) graph.append(pathDisplay(path,'Registreret vej til '+id));
  }
  if(inputs.size||uses.size) {
    const all=[...new Set([...inputs.keys(),...uses.keys()])].sort();
    const chooser=options(all.map(id=>[id,id]),undefined,'Vælg en registreret definition');
    const pathBlock=el('div');
    chooser.addEventListener('change',()=>{
      const inPath=shortestPath(row.id,chooser.value,inputs),outPath=shortestPath(row.id,chooser.value,uses);
      const card=pathDisplay(outPath || inPath?.reverse(),'Korteste registrerede vej');pathBlock.replaceChildren(...(card?[card]:[]));
    });
    graph.append(details('Find vej mellem definitioner',labelInput('Definition',chooser),pathBlock));
  }
  return graph;
}
function definitionValues(row) {
  const known=provenanceByField.get(row.id)||[];
  if(!known.length) return notice('Numeriske værdier er utilgængelige i de registrerede datasæt for denne definition.');
  const previews=known.filter((v)=>proofSource(v.group));
  const sourceLinks=add(el('div',undefined,'pills'),...[...new Set(known.map(v=>v.source))]
    .map((source)=>goLink(archive.sources[source].label,'data',{id:source},'pill')));
  if(!previews.length) return add(el('section'),el('h3','Registerede værdier'),sourceLinks);
  const field=options(previews.map((v)=>[`${v.group}.${v.field}`,v.label+' · '+archive.sources[v.source].label]));
  const who=options([...archive.players].sort((a,b)=>a.name.localeCompare(b.name,'da')).map(v=>[v.id,v.name]));
  const value=goLink('Åbn arkivværdi','trace',{},'button');
  function update() {value.href=address('trace',{player:who.value,field:field.value});}
  who.addEventListener('change',update);field.addEventListener('change',update);update();
  return add(el('section'),el('h3','Arkivværdier'),sourceLinks,
    details('Slå en numerisk værdi op',add(el('div',undefined,'entity-toolbar'),labelInput('Spiller',who),labelInput('Arkivfelt',field),value)));
}
function verifiedFunctionChart(row) {
  if(row.id!=='math.power_discount'||row.semantic_status!=='PASS') return null;
  const arms=library.operators.flatMap(op=>op.components||[]).filter(op=>Number.isFinite(op.parameters?.rho));
  if(!arms.length) return null;
  const steps=origin().gws.map((gw,i)=>i);
  return P.line('Diskonteringsfunktion',arms.map(op=>({name:op.id+' · ρ = '+format(op.parameters.rho),values:steps.map(i=>op.parameters.rho**i)})),
    steps.map(String),'Evalueret fra den registrerede funktion og hver arms rho.','Horisont k','Vægt');
}
function showDefinition(out,row) {
  if(!row) {out.replaceChildren(el('p','Ingen definitioner matcher søgningen.'));return;}
  const contract=row.mathematical_contract;
  const schema=contract?.contract;
  const shape=schema?.dimensions || contract?.mathematical_shape;
  const branches=stagesByField.get(row.id)||[];
  const status=checks.get(row.semantic_check);
  const officialDate=origin().cutoff;
  const model=Object.keys(row.model_groups).map((id)=>captions[id]||id).join(', ');
  const alias=Object.keys(library.aliases).filter((key)=>library.aliases[key]===row.id);
  const facts=[['Matematisk navn',row.id],['Symbol',row.code_name||row.source.symbol],['Matematisk type',display(row.mathematical_type)],
    ['Enhed',format(row.unit)],['Entitet',display(row.entity)],['Datatype',schema?.dtype||contract?.value_type||'Ikke specificeret'],
    ['Dimension',shape===undefined||shape===null?'Ikke specificeret':shape.length?shape.join(' × '):'Skalar'],
    ['Definitionsmængde',schema?.domain||contract?.domain||'Ikke verificeret'],['Oprindelse',display(row.origin)],['Tidslag',row.information_set],
    ['Livscyklus',display(row.lifecycle)],['Modeller',model],['Kildeversion',el('code',(row.source.revision||library.source_revision).slice(0,12))],
    ['Arkivcutoff',date(officialDate)]];
  const evidence=status?add(el('div'),el('p',status.evidence),el('small',status.consequence)):el('p','Der er ingen sidestillet semantisk kontrollinje for denne definition.');
  const stageLinks=branches.map((id)=>goLink(stageById.get(id).label,'models',{id:stageById.get(id).op.id,stage:id},'pill'));
  out.replaceChildren(...[statusFor(row),el('h2',row.id),el('p',row.meaning),
    alias.length?el('small','Alias: '+alias.join(', ')):null,formula(row),verifiedFunctionChart(row),readout(facts),
    add(el('div',undefined,'doc-links'),sourceLink(row.source),sourceFile('PHASE_1C_AUDIT.json')),W.interventionLink(row.id),B.definitionLink(row.id),
    stageLinks.length?details('Anvendelse i beregningsstadier',add(el('div',undefined,'pills'),...stageLinks)):null,
    details('Matematisk evidens og begrænsninger',evidence,row.note?el('p',row.note):null,
      schema?el('p','Port '+contract.port+' · '+schema.scenario_order):null),definitionValues(row),linkage(row)].filter(Boolean));
}

function dimensionLibrary(out,params,view) {
  const functions = view==='functions';
  const id=params.get('id');
  const selected=functions?library.functions.find((r)=>r.id===id):library.parameters.find((r)=>r.id===id);
  headingRef(view,selected?.id);
  const title=routeNames[view];
  out.append(heading(title,functions?'Matematiske funktioner og registrerede kildefunktioner.':'Versionslåste konfigurationer, estimerede koefficienter og modelparametre.'));
  const input=textInput('Navn, definition eller kode',params.get('q')||'');
  const selection=options([['mm','MM'],['pm','PM'],['ts','TS'],['shared','Fælles']],undefined,'Alle modeller');
  const rows=el('div',undefined,'search-list');
  const dataset=functions?library.functions.map((item)=>({value:item,model:[...new Set(item.entries.flatMap(id=>Object.keys(entry(id)?.model_groups||{})))],
    title:item.source.symbol, info:item.source.file,aliases:item.entries})):library.parameters.map((item)=>({value:item,model:[item.model],title:item.id,
    info:item.kind||'parameter',aliases:[item.source?.file,item.entry]}));
  const mathematical=library.variables.filter((row)=>row.mathematical_type==='function');
  const selectedVar=entry(params.get('var')||'');
  function redraw() {
    const list=dataset.filter(row=>!selection.value||row.model.includes(selection.value));
    const matches=rankSearch(list.map(row=>searchRow(row.title,row.info,row.aliases,view,{id:row.value.id})),input.value);
    rows.replaceChildren(catalogueResults(matches,linkRows,null,18));
  }
  input.addEventListener('input',redraw);selection.addEventListener('change',redraw);redraw();
  out.append(panel(null,add(el('div',undefined,'entity-toolbar'),labelInput('Søg i '+title.toLowerCase(),input),labelInput('Model',selection)),rows));
  if(functions && selectedVar) {const chosen=panel(null); showDefinition(chosen,selectedVar);out.append(chosen);}
  if(functions && !id && !selectedVar) out.append(panel('Registrerede matematiske funktioner',add(el('div',undefined,'pills'),...mathematical.map((row)=>
    goLink(row.id,'functions',{var:row.id},'pill')))));
  if(selected&&functions) out.append(panel(selected.source.symbol,sourceLink(selected.source),
    el('h3','Definitioner og forbrugere'),add(el('div',undefined,'pills'),...selected.entries.map((i)=>defLink(i,i,'pill')))));
  if(selected&&!functions) out.append(panel(selected.id,readout([['Model',captions[selected.model]||selected.model],['Anvendelse',display(selected.kind)]]),
    el('pre',JSON.stringify(selected.value,null,2)),selected.source?.file?sourceLink(selected.source):null,
    selected.entry&&entry(selected.entry)?defLink(selected.entry):null));
}

function modelIndex() {
  const roots=library.operators.map((op)=>({id:op.id,title:op.id.startsWith('mm.')?'MM B':op.id.startsWith('pm.')?'PM vFinal · B':'TS-manager',
    version:op.version,op,source:op.source_revision}));
  const short={'ts.b.v3':'TS v3','ts.b.v4_1':'TS v4.1','ts.b.fh':'Free Hit · FH','ts.b.wc':'Wildcard · WC',
    'ts.b.bb':'Bench Boost · BB','ts.b.tc':'Triple Captain · TC'};
  const components=library.operators.flatMap((op)=>(op.components||[]).map((v)=>({...v,op,title:short[v.id]||v.id,source:op.source_revision})));
  const comp=library.compositions.find((v)=>v.flow);
  return [...roots,...components,{id:comp.composition_sha256,title:'MM → PM → TS',version:comp.schema,comp}];
}
function modelStages(model) {
  const layers=new Map(model.op.stages.map((s)=>[s.id,s]));
  if(!model.stage) return model.op.stages;
  const keep=new Set();
  function visit(id) {if(keep.has(id))return;keep.add(id);for(const p of layers.get(id).requires)visit(p);}
  visit(model.stage);
  return model.op.stages.filter((s)=>keep.has(s.id));
}
function stagePanel(stage,model) {
  const key=model.op.id.split('.')[0]+'.'+stage.id;
  const entries=library.variables.filter(row=>(stagesByField.get(row.id)||[]).includes(key));
  const fields=new Set(entries.map(r=>r.id));
  const inputs=new Set(entries.flatMap(r=>(r.direct_dependencies||[]).map(v=>v.id)).filter(id=>!fields.has(id)));
  const parameters=library.parameters.filter(r=>fields.has(r.entry)||fields.has(r.definition));
  const outputs=stage.outputs.map((id)=>defLink(id,id,'pill'));
  const source=sourceLink({revision:stage.revision||model.source,file:stage.source,symbol:stage.symbol,lines:stage.lines});
  const recorded=entries.filter(row=>provenanceByField.has(row.id));
  const math=stage.outputs.map(id=>entry(id)).find(item=>item?.latex);
  const previous=stage.requires.map((id)=>{const k=model.op.id.split('.')[0]+'.'+id;return goLink(stageById.get(k)?.label||id,'models',{id:model.id,stage:k},'pill');});
  const available=recorded.slice(0,12).flatMap((record)=>[defLink(record.id,record.id,'pill')]);
  return panel(stage.label,el('p',stage.definition),source,
    previous.length?add(el('div'),el('h3','Foregående trin'),add(el('div',undefined,'pills'),...previous)):null,
    el('h3','Output'),add(el('div',undefined,'pills'),...outputs), math?formula(math):null,
    stage.typed_inputs?.length?details('Typed input',table(['Navn','Type','Kontrakt'],stage.typed_inputs.map(r=>[r.name,r.type,r.contract]))):null,
    details('Grundvariable og funktioner ('+entries.length+')',add(el('div',undefined,'rel-list'),...entries.map(r=>defLink(r.id,r.id,'pill')))),
    details('Input fra andre trin ('+inputs.size+')',add(el('div',undefined,'rel-list'),...[...inputs].map(id=>defLink(id,id,'pill')))),
    parameters.length?details('Parametre',add(el('div',undefined,'pills'),...parameters.map(r=>goLink(r.id,'parameters',{id:r.id},'pill')))):null,
    available.length?details('Definitioner med tilgængelige arkivværdier',add(el('div',undefined,'pills'),...available)):null);
}
function modelView(out,params,operatorView=false) {
  const models=modelIndex();
  const model=models.find((item)=>item.id===params.get('id'));
  const focus=params.get('stage');
  headingRef(operatorView?'operator':'models',model?.title);
  out.append(heading(model?.title||(operatorView?'Operatorer':'Model Explorer'),model?`${model.id} · ${model.version}`:
    'Følg de registrerede modeller fra input gennem beregningsstadier til arkiveret output.'));
  if(!model) {
    const list = operatorView?models.filter(row=>row.op):models.filter(row=>row.comp||!row.stage||['v3','v41','fh','wc','bb','tc'].includes(row.stage));
    out.append(add(el('div',undefined,'cards'),...list.map(row=>card(row.title,operatorView?'operator':'models',{id:row.id},row.id+' · '+row.version))));
    if(operatorView) out.append(panel('Eksekverbare offline-operatorer',
      table(['Operatorversion','Inputporte','Outputporte'],Object.entries(library.audit.ports.operator_versions).map(([v,s])=>[el('code',v),s.inputs.join(', '),s.outputs.join(', ')])),
      goLink('Verifierede porte og godkendelsesgrænser','evidence')));
    return;
  }
  out.append(add(el('div',undefined,'actions'),backLink('models'),goLink('Referencekvitteringer','evidence',{},'button'),goLink('Arkivdata','data',{id:'forecast'},'button')));
  if(model.comp) {
    const comp=model.comp;
    out.append(panel('Beregningsrækkefølge',add(el('ol',undefined,'stage-track'),...comp.flow.map((s)=>
      add(el('li'),defLink(s.entry),el('span',s.input+' → '+s.output)))),
      readout([['Manifest',el('code',comp.composition_sha256)],['Cutoff',date(comp.information_cutoff)],['Forecast',el('code',comp.forecast_sha256)]]),
      sourceFile('ts/composition-gw13.json')));
    return;
  }
  const op=model.op,
    scopedStages=modelStages(model),
    selected=scopedStages.find(s=>op.id.split('.')[0]+'.'+s.id===focus)||scopedStages.find(s=>s.id===model.stage)||scopedStages[0];
  if(model.stage==='tc') out.append(notice('BLOCKED · Det originale cutoff-matchede full-half-arkiv gennem GW'+library.ts_replay.tc.required_gws.at(-1)+' mangler.'));
  if(model.parameters) out.append(panel('Konfiguration',table(['Parameter','Værdi'],Object.entries(model.parameters).map(([k,v])=>[el('code',k),format(v)])),
    add(el('p'),el('code',model.entrypoint))));
  const parts=op.components||[];
  if(parts.length&&!model.stage) out.append(panel('Deloperatorer',add(el('div',undefined,'pills'),...parts.map(item=>
    goLink(modelIndex().find(row=>row.id===item.id)?.title||item.id,'models',{id:item.id},'pill')))));
  out.append(panel('Beregningsrækkefølge',add(el('ol',undefined,'stage-track'),...scopedStages.map((s)=>
    add(el('li'),goLink(s.label,'models',{id:model.id,stage:op.id.split('.')[0]+'.'+s.id}),
      add(el('div',undefined,'pills'),...s.outputs.slice(0,4).map(id=>defLink(id,id,'pill'))))))),stagePanel(selected,model));
}

function metric(group,key) {return archive.fields[group]?.[key];}
function metricName(group,key) {const item=metric(group,key);return item?defLink(item.definition,item.label):el('span',key);}
function linkValue(value,group,field,coordinates={}) {
  const item=metric(group,field);
  if(!item) return el('span',format(value));
  const definition=entry(item.definition);
  const shown=Array.isArray(value)?`${value.length} værdier`:format(value,definition?.unit);
  if(value===undefined||value===null) return el('span','Utilgængelig','muted');
  if(coordinates.player) return goLink(shown,'trace',{...coordinates,field:`${group}.${field}`});
  return defLink(item.definition,shown);
}
function metricTable(group,values,source,clock,coordinates={}) {
  return table(['Arkivfelt','Værdi','Enhed','Kilde / kendt-tid'],Object.entries(archive.fields[group]).map(([key,item])=>
    [metricName(group,key),linkValue(values[key],group,key,coordinates),format(entry(item.definition)?.unit),sourceRef(source,clock)]),
    'Værdier fra '+archive.sources[source].label);
}
function distributionRows(value) {return Object.entries(value||{}).filter(([,v])=>Number.isFinite(v)).sort((a,b)=>b[1]-a[1]);}
function roleTable(label,value,definition,source,time) {
  const rows=distributionRows(value);
  return rows.length?panel(label,table(['Rolle','Andel','Kilde / kendt-tid'],rows.map(([key,p])=>
    [defLink(definition,key),percent.format(p),sourceRef(source,time)]),label)):panel(label,notice('Utilgængelig i arkivet.'));
}
function playerWeeks(row) {
  return Promise.all(row.fixtures.map(async (uuid)=>{
    const fi=fixtureByUuid.get(uuid);
    const data=await part(`matches/${fi.id}.json`);
    const profile=data.players.find((r)=>r.id===row.id);
    if(!profile||data.origin!==origin().sha256) throw new Error('Spiller, kamp og origin har forskellige nøgler');
    return {match:fi,data,profile};
  }));
}
function originChoice(selected,handler) {
  const input=options(archive.origins.map((o)=>[o.id,o.label]),selected);
  input.addEventListener('change',()=>handler(input.value));
  return labelInput('Prognoseorigin',input);
}
function sourceNote(source,known) {return add(el('p',undefined,'muted'),sourceRef(source,known));}
function playerDirectory(out,params) {
  const compare=goLink('Sammenlign spillere','compare',{},'button');
  out.append(heading('Spillere','Spillere i den verificerede prognose og dens historiske observationer.',compare));
  const query=textInput('Navn, klub eller spiller-ID',params.get('q')||'');query.id='player-query';
  const club=options(archive.teams.map(t=>[t.id,t.name]),undefined,'Alle hold');
  const pos=options(Object.entries(archive.positions),undefined,'Alle positioner');
  const ordering=options([['name','Spillernavn'],['points','xP i første GW'],['minutes','Minutter i første GW'],['price','Snapshotpris'],['history','Historiske kampe']]);
  const result=el('div');
  function update() {
    const words=normalized(query.value).split(/\s+/).filter(Boolean);
    const rows=archive.players.filter((p)=>(!club.value||p.team===Number(club.value))&&(!pos.value||p.position===Number(pos.value))&&
      words.every((word)=>normalized([p.name,p.id,team(p.team).name,archive.positions[p.position]].join(' ')).includes(word)));
    const sortKey={points:'first_points',minutes:'first_minutes',price:'price',history:'history'}[ordering.value];
    rows.sort((a,b)=>(sortKey?b[sortKey]-a[sortKey]:0)||a.name.localeCompare(b.name,'da'));
    result.replaceChildren(catalogueResults(rows,(page)=>table(['Spiller','Hold','Position','xP i GW'+origin().gws[0],
      'Fysiske min.','Pris £m','Historik'],page.map((p)=>[playerLink(p.id),teamLink(p.team),archive.positions[p.position],
      linkValue(p.first_points,'weekly','xpts',{player:p.id}),linkValue(p.first_minutes,'weekly','xmins',{player:p.id}),
      defLink('ts.price_tenths',format(p.price/10)),format(p.history)]),'Spillerbibliotek'),null,24));
  }
  for(const field of [query,club,pos,ordering]) field.addEventListener(field===query?'input':'change',update);
  update();
  out.append(panel(null,add(el('div',undefined,'control-bar'),labelInput('Søg spiller',query),labelInput('Hold',club),
    labelInput('Position',pos),labelInput('Sortér efter',ordering)),result));
}
function historyRowLink(value,key,id,index,group='observations') {return linkValue(value,group,key,{player:id,record:index});}
function playerHistory(record,profile) {
  const historical=profile.observations;
  if(!historical.length) return panel('Historiske observationer',notice('Observationer utilgængelige for denne spiller før cutoff.'));
  const variable=options(Object.entries(archive.fields.observations).filter(([key])=>key!=='started').map(([key,field])=>[key,field.label]),'xg');
  const chart=el('div');
  function update() {
    const field=metric('observations',variable.value);
    const figure=P.line(field.label,[{name:record.name,values:historical.map(r=>r.values[variable.value])}],
      historical.map(r=>r.gw ? String(r.gw) : date(r.kickoff,true)),
      'Observerede værdier fra verificeret historik før forecast-cutoff.','GW',field.label);
    chart.replaceChildren(figure || notice('Numeriske værdier utilgængelige for det valgte felt.'));
  }
  variable.addEventListener('change',update);update();
  const keys=['minutes','started','xg','xa','total_points','goals','fpl_assists','defcon_count','saves','bps','yellow_cards','fpl_red_cards','own_goals','penalties_saved','penalties_missed'];
  return panel('Historiske observationer',sourceNote('observations'),
    add(el('div',undefined,'entity-toolbar'),labelInput('Historisk variabel',variable)),chart,
    details('Officielle observationer pr. kamp ('+historical.length+')',table(['GW','Kampdato','Kendt',...keys.map(k=>metricName('observations',k))],
      historical.map((r,i)=>[format(r.gw),date(r.kickoff,true),date(r.known),...keys.map(k=>historyRowLink(r.values[k],k,record.id,i))]),'Historiske spillerobservationer')),
    details('Taktisk historik ('+profile.roles.length+')',profile.roles.length?table(['Kamp','Kendt','Formation','Klassificeret rolle'],profile.roles.map((r,i)=>
      [date(r.kickoff,true),date(r.known),historyRowLink(r.values.formation,'formation',record.id,i,'roles'),
        historyRowLink(r.values.final_role,'final_role',record.id,i,'roles')]),'Taktisk spillerhistorik'):
      notice('Klassificerede starterroller utilgængelige for denne spiller.')));
}
function playerFixturePanel(row, fixtures, where) {
  const index=Math.max(0,fixtures.findIndex((f)=>String(f.match.id)===where));
  const selector=options(fixtures.map((v)=>[v.match.id,'GW'+v.match.gw+' · '+matchName(v.match,true)]),fixtures[index].match.id);
  const block=el('div');
  function update() {
    const {match,profile}=fixtures.find(v=>String(v.match.id)===selector.value);
    const coordinates={player:row.id,match:match.id};
    const pmf=profile.pmf.map((v,i)=>[i,v]);
    const hist=P.frequencies(profile.points);
    const plot=add(el('div',undefined,'grid'),P.distribution('Fysisk minutfordeling',[{name:'Analytisk MM-PMF',values:pmf}],
      'Regulært kampur. Masse ved minut 0–90.','Fysiske minutter'),P.distribution('Empirisk pointfordeling',[{name:'Fælles PM-træk',values:hist}],
      profile.points.length+' draw-indeks fra det originale forecast.','FPL-point'));
    const archiveVectors=add(el('div',undefined,'pills'),goLink('Åbn analytisk minut-PMF','trace',{...coordinates,field:'pmf.mass'},'pill'),
      goLink('Åbn minutvektor','trace',{...coordinates,field:'scenarios.minutes'},'pill'),
      goLink('Åbn pointvektor','trace',{...coordinates,field:'scenarios.points'},'pill'),matchLink(match));
    block.replaceChildren(plot,archiveVectors,
      details('Minutmomenter og start/indskiftning',metricTable('moments',profile.moments,'minutes',undefined,coordinates)),
      details('Pointkomponenter og kvantiler',metricTable('forecast',profile.forecast,'forecast',undefined,coordinates),
        metricTable('score',profile.score,'forecast',undefined,coordinates)),
      details('Historiske performancefelter og rateinput',metricTable('estimates',profile.estimated,'estimates',profile.prepared_at,coordinates),
        metricTable('nonpenalty',profile.nonpenalty,'nonpenalty',profile.prepared_at,coordinates)),
      add(el('div',undefined,'grid'),roleTable('Upstream rolle-q',profile.upstream_role_q,'role.q_slow','estimates',profile.prepared_at),
        roleTable('Fælles rollefordeling',profile.assignment.role_probabilities,'lineup_components','formations')));
  }
  selector.addEventListener('change',update);update();
  return panel('Minut- og pointprognoser',add(el('div',undefined,'entity-toolbar'),labelInput('Kamp i seksugersvinduet',selector)),block);
}
async function playerView(out,params) {
  const current=player(params.get('id'));
  if(!current){playerDirectory(out,params);return;}
  headingRef('players',current.name);
  const [history,fixtures]=await Promise.all([part(`players/${current.id}.json`),playerWeeks(current)]);
  if(history.origin!==origin().sha256) throw new Error('Historik og prognose har forskellige origins');
  const horizon=fixtures.map(r=>'GW'+r.match.gw);
  const weekFields=['xpts','xmins','p_play','price_tenths','shortlist_value'];
  out.append(heading(current.name,`${team(current.team).name} · ${archive.positions[current.position]} · ${origin().label}`,backLink('players')),
    add(el('div',undefined,'actions'),teamLink(current.team),goLink('Sammenlign med en spiller','compare',{left:current.id},'button'),
      defLink('fpl_element','FPL-ID '+current.id),defLink('player_uuid','Spiller-UUID')),
    panel('Seks-GW-prognose',sourceNote('forecast'),
      add(el('div',undefined,'grid'),P.line('Forventede point', [{name:current.name,values:fixtures.map(v=>v.profile.weekly.xpts)}],horizon,
        'Middel af originale ugentlige PM-pointtræk.','GW','FPL-point'),
      P.line('Forventede fysiske minutter',[{name:current.name,values:fixtures.map(v=>v.profile.weekly.xmins)}],horizon,
        'Analytisk forventning af den fysiske MM-fordeling.','GW','Minutter')),
      table(['GW','Kamp',...weekFields.map(key=>metricName('weekly',key))],fixtures.map(({match,profile})=>
        [match.gw,matchLink(match,true),...weekFields.map(key=>linkValue(profile.weekly[key],'weekly',key,{player:current.id,match:match.id}))]),'Seksugersprognose')),
    playerFixturePanel(current,fixtures,params.get('match')),playerHistory(current,history));
  const comparison=await W.playerPanel(current,fixtures,params);
  if(comparison) out.insertBefore(comparison,out.children[3]);
}

function comparisonControls(params) {
  const roster=[...archive.players].sort((a,b)=>a.name.localeCompare(b.name,'da'));
  const names=roster.map(p=>[p.id,p.name+' · '+team(p.team).short]);
  const a=options(names,params.get('left'), 'Vælg første spiller');
  const b=options(names,params.get('right'), 'Vælg anden spiller');
  const go=goLink('Vis sammenligning','compare',{},'button primary');
  function update() {
    go.href=address('compare',{left:a.value,right:b.value});
    go.hidden=!a.value||!b.value||a.value===b.value;
  }
  a.addEventListener('change',update);b.addEventListener('change',update);update();
  return add(el('div',undefined,'entity-toolbar'),labelInput('Spiller A',a),labelInput('Spiller B',b),go);
}
async function compareView(out,params) {
  const a=player(params.get('left')),b=player(params.get('right'));
  headingRef('players','Sammenlign spillere');
  out.append(heading('Sammenlign spillere','Sammenstil original historik og forecast fra samme cutoff.',backLink('players')),
    panel(null,comparisonControls(params)));
  if(!a||!b||a.id===b.id) return;
  const [lhs,rhs,pastA,pastB]=await Promise.all([playerWeeks(a),playerWeeks(b),part(`players/${a.id}.json`),part(`players/${b.id}.json`)]);
  const metricSelector=options(['xg','xa','minutes','defcon_count','saves','bps','total_points'].map(key=>[key,metric('observations',key).label]),'xg');
  const graph=el('div');
  function drawHistory() {
    const key=metricSelector.value;
    const totals = (source)=>{
      const byWeek=new Map();
      for(const row of source.observations){
        if(!byWeek.has(row.gw))byWeek.set(row.gw,[]);
        byWeek.get(row.gw).push(row.values[key]);
      }
      return new Map([...byWeek].map(([gw,v])=>[gw,v.every(Number.isFinite)?v.reduce((sum,n)=>sum+n,0):null]));
    };
    const prev=[totals(pastA),totals(pastB)];
    const rounds=[...new Set(prev.flatMap(v=>[...v.keys()]))].filter(Number.isInteger).sort((x,y)=>x-y);
    graph.replaceChildren(...[P.line('Historiske '+metric('observations',key).label,
      [a,b].map((p,i)=>({name:p.name,values:rounds.map(gw=>prev[i].get(gw))})),rounds.map(String),
      'Officielle kampbidrag summeret pr. GW. Manglende værdier giver et hul i serien.','GW',metric('observations',key).label),
      table(['GW',a.name,b.name],rounds.map(gw=>[gw,...[0,1].map(i=>format(prev[i].get(gw)))]),'Historisk sammenligning')].filter(Boolean));
  }
  metricSelector.addEventListener('change',drawHistory);drawHistory();
  const same=options(origin().gws.map(gw=>[gw,'GW'+gw]));
  const distributions=el('div');
  function drawDistributions() {
    const gw=Number(same.value),selected=[lhs,rhs].map(v=>v.find(r=>r.match.gw===gw));
    distributions.replaceChildren(add(el('div',undefined,'grid'),
      P.distribution('Minutfordelinger',selected.map((r,i)=>({name:[a,b][i].name,values:r.profile.pmf.map((v,m)=>[m,v])})),
        'Analytiske MM-fordelinger i samme GW.','Fysiske minutter'),
      P.distribution('Pointfordelinger',selected.map((r,i)=>({name:[a,b][i].name,values:P.frequencies(r.profile.points)})),
        'Separate empiriske margener fra originalarkivet.','FPL-point')),
      table(['Spiller','Kamp',metricName('weekly','xpts'),metricName('weekly','xmins')],selected.map(({match,profile},i)=>
        [playerLink([a,b][i].id),matchLink(match),linkValue(profile.weekly.xpts,'weekly','xpts',{player:profile.id,match:match.id}),
          linkValue(profile.weekly.xmins,'weekly','xmins',{player:profile.id,match:match.id})]),'Spillernes forecast'));
  }
  same.addEventListener('change',drawDistributions);drawDistributions();
  out.append(panel('Historiske variable',sourceNote('observations'),labelInput('Sammenlign variabel',metricSelector),graph),
    panel('Sammenlign fordelinger',sourceNote('forecast'),labelInput('Vælg prognoseuge',same),distributions));
}
function scheduleTable(rows, showClub=false) {
  return table(['GW','Kamp','Kickoff',showClub?'Modstander':'Resultat'],rows.map(r=>[
    r.gw||'Utilgængelig',fixtureByUuid.has(r.uuid)||archive.fixtures.some(v=>v.id===r.id)?matchLink(r,true):matchName(r,true),
    date(r.kickoff),showClub?teamLink(r.opponent):r.score ? r.score.map(v=>format(v)).join(' – '):'Planlagt']),
  'Officielt kampprogram');
}
function teamDirectory(out) {
  const search=textInput('Holdnavn eller forkortelse');const result=el('div',undefined,'cards');
  function update() {result.replaceChildren(...archive.teams.filter(t=>normalized(t.name+' '+t.short).includes(normalized(search.value)))
    .map(t=>card(t.name,'teams',{id:t.id},archive.players.filter(p=>p.team===t.id).length+' spillere i arkivet')));}
  search.addEventListener('input',update);update();
  out.append(heading('Hold','Klubprofiler med historik, arkiveret kampinput og formationsfordelinger.'),panel(null,labelInput('Søg hold',search)),result);
}
function numericFormations(side) {
  return table(['Formation','Masse','Kendt før origin'],distributionRows(side.distribution).map(([name,value])=>
    [defLink('lineup_components',name),percent.format(value),sourceRef('formations',side.formation_known)]),'Fordeling over formationer');
}
function expectedXI(side, roster) {
  const selected=roster.filter(v=>v.assignment.expected_xi);
  return selected.length?table(['Spiller','Rolle',metricName('moments','p_start')],selected.map(v=>
    [playerLink(v.id),defLink('lineup_components',v.assignment.primary_role||'Ukendt'),
      linkValue(v.moments.p_start,'moments','p_start',{player:v.id,match:side.fixture})]),'Arkiveret fælles opstilling'):
    notice('Den arkiverede XI er utilgængelig for denne holdside.');
}
async function teamView(out,params) {
  const club=team(params.get('id'));
  if(!club){teamDirectory(out);return;}
  headingRef('teams',club.name);
  const rows=archive.fixtures.filter(row=>row.home===club.id||row.away===club.id);
  const history=archive.team_history[club.id]||[];
  const matches=await Promise.all(rows.map(row=>part(`matches/${row.id}.json`)));
  const ranges=rows.map(row=>'GW'+row.gw);
  const matchup=options(rows.map(row=>[row.id,'GW'+row.gw+' · '+matchName(row,true)]),params.get('match'));
  const formations=el('div');
  function activeMatch() {
    const item=matches.find(m=>String(m.fixture.id)===matchup.value);
    const side=item.teams[club.id];const forwards=item.fixture.home===club.id;
    const expected=side.rates[forwards?'lambda_home_goals':'lambda_away_goals'];
    const against=side.rates[forwards?'lambda_away_goals':'lambda_home_goals'];
    formations.replaceChildren(readout([['Angreb · mål pr. kamp',defLink(forwards?'pm.lambda_home_goals':'pm.lambda_away_goals',format(expected))],
      ['Forsvar · modstanderens mål pr. kamp',defLink(forwards?'pm.lambda_away_goals':'pm.lambda_home_goals',format(against))],
      ['Datakilde',sourceRef('estimates',side.known)]]),numericFormations(side),el('h3','Arkiveret forventet XI'),
      el('small','XI fra den største komponent i den arkiverede fordeling.'),expectedXI({...side,fixture:item.fixture.id},item.players.filter(p=>p.team===club.id)),matchLink(item.fixture));
  }
  matchup.addEventListener('change',activeMatch);activeMatch();
  const roster=archive.players.filter(row=>row.team===club.id);
  out.append(heading(club.name,`${origin().label} · ${roster.length} spillere`,backLink('teams')),
    ...(archive.workspace?[add(el('div',undefined,'actions workbench-actions'),goLink('Historisk evaluering af holdet','evaluation',{team:club.id}))]:[]),
    panel('Angreb og forsvar',sourceNote('estimates'),P.line('Inklusive målintensiteter',[
      {name:'Holdets målintensitet',values:matches.map(m=>m.teams[club.id].rates[m.fixture.home===club.id?'lambda_home_goals':'lambda_away_goals'])},
      {name:'Modstanderens målintensitet',values:matches.map(m=>m.teams[club.id].rates[m.fixture.home===club.id?'lambda_away_goals':'lambda_home_goals'])}],
      ranges,'Kampbetingede estimater fra den inklusive målmodel.','GW','Mål pr. kamp'),
      notice('De separate fittede attack- og defence-koefficienter er utilgængelige i arkivet.'),
      add(el('div',undefined,'pills'),defLink('pm.team.attack'),defLink('pm.team.defence'))),
    panel('Formationer og opstillinger',labelInput('Vælg kamp',matchup),formations),
    panel('Historiske holdobservationer',sourceNote('fixtures'),
      P.line('Mål i afsluttede kampe',[{name:'For',values:history.map(r=>r.for)},{name:'Imod',values:history.map(r=>r.against)}],
        history.map(row=>String(row.gw)),'Afsluttede kampe i det officielle snapshot.','GW','Mål'),
      table(['GW','Kickoff','Modstander','Mål for','Mål imod'],history.map(row=>[row.gw,date(row.kickoff,true),teamLink(row.opponent),
        defLink('source.fixtures',format(row.for)),defLink('source.fixtures',format(row.against))]),'Officielle slutresultater')),
    panel('Kampprogram',sourceNote('fixtures'),scheduleTable(rows)),panel('Holdets spillere',
      catalogueResults(roster,(page)=>table(['Spiller','Position','GW'+origin().gws[0]+' xP'],page.map(row=>[playerLink(row.id),
        archive.positions[row.position],linkValue(row.first_points,'weekly','xpts',{player:row.id})]),'Klubbens spillere'),null,20)));
}

function matchDirectory(out,params) {
  const query=textInput('Kamp, hold eller ID',params.get('q')||'');
  const gw=options(origin().gws.map(week=>[week,'GW'+week]),params.get('gw'),'Alle GW');
  const club=options(archive.teams.map(item=>[item.id,item.name]),params.get('team'),'Alle hold');
  const result=el('div');
  function update() {
    const matching=archive.fixtures.filter(row=>(!gw.value||row.gw===Number(gw.value))&&(!club.value||[row.home,row.away].includes(Number(club.value)))&&
      normalized(matchName(row)+' '+matchName(row,true)+' '+row.id).includes(normalized(query.value)));
    matching.sort((a,b)=>a.gw-b.gw||a.kickoff.localeCompare(b.kickoff));
    result.replaceChildren(catalogueResults(matching,(page)=>scheduleTable(page),null,24));
  }
  for(const field of [query,gw,club]) field.addEventListener(field===query?'input':'change',update);
  update();
  const choice=originChoice(params.get('origin')||origin().id,(val)=>navigate(address('matches',{origin:val})));
  out.append(heading('Kampe','Søg i det verificerede forecastvindue og åbn de fælles minut- og pointtræk.'),
    panel(null,add(el('div',undefined,'control-bar'),labelInput('Søg kamp',query),labelInput('Gameweek',gw),labelInput('Hold',club),choice),result));
}
function matchScenarios(match) {
  const pool=match.players.filter(p=>p.points.some(v=>v!==p.points[0])).sort((a,b)=>b.forecast.xpts-a.forecast.xpts||a.id-b.id);
  const players=pool.map(p=>[p.id,player(p.id).name]);
  const left=options(players,pool[0]?.id), right=options(players,pool[1]?.id);
  const plot=el('div');
  function update() {
    const a=pool.find(row=>row.id===Number(left.value)),b=pool.find(row=>row.id===Number(right.value));
    if(!a||!b || a.id===b.id) {plot.replaceChildren(notice('Vælg to forskellige spillere med variation i pointtrækkene.'));return;}
    const pairs=a.points.map((value,i)=>[value,b.points[i]]);
    const paired=table(['Draw',player(a.id).name,player(b.id).name],pairs.slice(0,20).map(([v,w],i)=>[i,v,w]),'Eksempel på fælles draw-par');
    plot.replaceChildren(...[P.scatter('Pointpar i samme kamp',pairs,
      match.draw_count+' par i original rækkefølge. Større markeringer viser flere sammenfaldende par.',player(a.id).name,player(b.id).name),
      readout([['Pearson r', format(P.correlation(a.points,b.points))],['Scenarieidentitet',defLink('physical.rng','Bundet til kampens ordinal')]]),
      details('Første 20 par i draw-orden',paired)].filter(Boolean));
  }
  left.addEventListener('change',update);right.addEventListener('change',update);update();
  const matrix=pool.slice(0,8);
  const matrixTable=table(['FPL-point',...matrix.map(p=>playerLink(p.id))],matrix.map(a=>[playerLink(a.id),...matrix.map(b=>{
    const value=P.correlation(a.points,b.points);
    return el('span',format(value),value>=0?'positive':'negative');})]),'Empiriske korrelationer fra fælles draws','matrix');
  const index=el('input');index.type='number';index.min=0;index.max=match.draw_count-1;index.step=1;index.value=0;
  const draw=el('div');
  function showDraw() {
    const offset=Number(index.value);
    if(index.value===''||!Number.isInteger(offset)||offset<0||offset>=match.draw_count) {draw.replaceChildren(notice('Vælg et helt draw-indeks fra 0 til '+(match.draw_count-1)+'.'));return;}
    const entries=[...match.players].sort((a,b)=>a.team-b.team||b.minutes[offset]-a.minutes[offset]||a.id-b.id);
    draw.replaceChildren(table(['Spiller','Hold',metricName('scenarios','minutes'),metricName('scenarios','points')],entries.map(row=>[
      playerLink(row.id),teamLink(row.team),linkValue(row.minutes[offset],'scenarios','minutes',{player:row.id,match:match.fixture.id,draw:offset}),
      linkValue(row.points[offset],'scenarios','points',{player:row.id,match:match.fixture.id,draw:offset})]),'Fælles minut- og pointtræk '+offset));
  }
  index.addEventListener('input',showDraw);showDraw();
  return [panel('Fælles scenarier',sourceNote('forecast'),el('p',match.draw_count+' sammenhængende minut- og pointtræk med samme draw-indeks inden for kampen.'),
    add(el('div',undefined,'entity-toolbar'),labelInput('Draw-indeks',index)),draw),
  panel('Statistiske afhængigheder',el('p','Pearson-korrelation beskriver samvariation i arkivets draws. Katalogets funktionelle afhængigheder findes i de linkede definitioner.'),
    add(el('div',undefined,'entity-toolbar'),labelInput('Point for spiller A',left),labelInput('Point for spiller B',right)),plot,
    details('Empirisk korrelationsmatrix · op til otte spillere med varierede træk',matrixTable))];
}
async function matchView(out,params) {
  const fixture=archive.fixtures.find(row=>String(row.id)===params.get('id'));
  if(!fixture){matchDirectory(out,params);return;}
  headingRef('matches',matchName(fixture));
  const pack=await part(`matches/${fixture.id}.json`);
  if(pack.origin!==origin().sha256||pack.fixture.ordinal!==fixture.ordinal||pack.draw_count!==origin().scenario.draws) throw new Error('Scenarieidentiteten matcher ikke origin');
  const choice=options(archive.fixtures.map(row=>[row.id,'GW'+row.gw+' · '+matchName(row,true)]),fixture.id);
  choice.addEventListener('change',()=>navigate(address('matches',{id:choice.value,origin:origin().id})));
  const matchOptions=add(el('div',undefined,'entity-toolbar'),originChoice(origin().id,(id)=>navigate(address('matches',{id:fixture.id,origin:id}))),
    labelInput('Vælg kamp',choice));
  const sides=[fixture.home,fixture.away];
  const goalFields=Object.keys(archive.fields.goal_rates),events=Object.keys(archive.fields.event_counts);
  const det=sides.map((club)=>{
    const side=pack.teams[club],rows=pack.players.filter(p=>p.team===club);
    return panel(team(club).name,teamLink(club),metricTable('goal_rates',side.rates,'estimates',side.known),
      details('Formationer og forventet XI',numericFormations(side),expectedXI({...side,fixture:fixture.id},rows)),
      details('Fordelinger pr. spiller',table(['Spiller',metricName('moments','xmins'),metricName('moments','p_start'),metricName('forecast','xpts')],rows.map(r=>[
        playerLink(r.id),linkValue(r.moments.xmins,'moments','xmins',{player:r.id,match:fixture.id}),
        linkValue(r.moments.p_start,'moments','p_start',{player:r.id,match:fixture.id}),
        linkValue(r.forecast.xpts,'forecast','xpts',{player:r.id,match:fixture.id})]),'Holdets MM/PM-output')));
  });
  const matchEvents=panel('Arkiverede målhændelser',sourceNote('forecast'),
    table(['Hold',...events.map(key=>metricName('event_counts',key))],sides.map(club=>
      [teamLink(club),...events.map(key=>linkValue(pack.teams[club].event_counts[key],'event_counts',key))]),'Målhændelser summeret over de fælles draws'),
    el('small','Totaler over '+pack.draw_count+' originale træk. Hændelsesrækkefølge og tid pr. draw er utilgængelige.'));
  const firstRate=pack.teams[fixture.home].rates[goalFields[0]];
  out.append(heading(matchName(fixture),'GW'+fixture.gw+' · '+date(fixture.kickoff),backLink('matches')),
    panel('Kampens prognoseorigin',matchOptions,readout([['Cutoff',date(origin().cutoff)],['Kampordinal',defLink('physical.rng',format(fixture.ordinal))],
      ['Scenarieversion',origin().scenario.version],['Fælles draws',pack.draw_count],['Hjemmeintensitet',linkValue(firstRate,'goal_rates',goalFields[0])]])),
    add(el('div',undefined,'grid'),...det),matchEvents,...matchScenarios(pack));
  const comparison=await W.matchPanel(pack,params);
  if(comparison) out.insertBefore(comparison,out.children[2]);
}

const sourceKinds = {
  observations:{groups:['observations'],history:true},roles:{groups:['roles'],history:true},
  minutes:{groups:['moments','pmf'],value:(r,key)=>key==='pmf'?{mass:r.pmf}:r.moments},formations:{groups:['formation'],team:true},
  estimates:{groups:['estimates'],value:(r)=>r.estimated},nonpenalty:{groups:['nonpenalty'],value:(r)=>r.nonpenalty},
  forecast:{groups:['weekly','forecast','score','scenarios','event_counts'],value:(r,key)=>key==='scenarios'?r:r[key]},
};
function dataDirectory(out) {
  const cards=Object.entries(archive.sources).map(([id,row])=>card(row.label,'data',{id},integer.format(row.rows)+' rækker · cutoff '+date(row.cutoff,true)));
  out.append(heading('Data og arkiver','Søg i publicerede snapshotværdier med kilde, coverage og kontrolsum.'),
    panel(origin().label,readout([['Periode','GW'+origin().gws[0]+'–'+origin().gws.at(-1)],['Information-cutoff',date(origin().cutoff)],
      ['Original publicering',date(origin().publication)],['Forecast-checksum',el('code',origin().sha256)]])),
    add(el('div',undefined,'cards'),...cards,card('Permanent replayinput','data',{id:'inputs'},
      integer.format(Object.keys(archive.input_archive.files).length)+' kontrollerede originalfiler')));
}
function datasetControls(root,sourceId) {
  const source=archive.sources[sourceId];
  const query=textInput('Søg i tabellens viste værdier');
  const tableOut=el('div');
  const spec=sourceKinds[sourceId];
  const controls=add(el('div',undefined,'control-bar'),labelInput('Søg i datasæt',query));
  const groupLabels={weekly:'Ugeprognose',forecast:'Kampprognose',score:'Pointkomponenter',scenarios:'Scenarieindeks',
    pmf:'Analytiske minut-PMF’er',moments:'Minutmomenter',event_counts:'Arkiverede målhændelser'};
  const fieldset=options((spec?.groups||[]).map(k=>[k,groupLabels[k]||source.label]));
  if(spec?.groups.length>1) controls.append(labelInput('Variable',fieldset));
  let input;
  if(spec?.history) {
    input=options([...archive.players].sort((a,b)=>a.name.localeCompare(b.name,'da')).map(p=>[p.id,p.name]),archive.players[0].id);
    controls.append(labelInput('Spiller',input));
  } else if(spec) {
    input=options(archive.fixtures.map(row=>[row.id,'GW'+row.gw+' · '+matchName(row,true)]));
    controls.append(labelInput('Kamp',input));
  }
  const column=el('div');controls.append(column);
  function columns(group) {
    const values=archive.fields[group];
    if(!values) return null;
    return options(Object.entries(values).map(([name,value])=>[name,value.label]),undefined,'Vis alle felter');
  }
  let activeColumn, request=0;
  async function redraw(reset=false) {
    const run=++request;
    const group=(spec?fieldset.value:source.groups[0]);
    if(!activeColumn||reset) {
      activeColumn=columns(group);column.replaceChildren(...(activeColumn?[labelInput('Felt',activeColumn)]:[]));
      if(activeColumn) activeColumn.addEventListener('change',()=>redraw());
    }
    const keys=activeColumn?.value?[activeColumn.value]:Object.keys(archive.fields[group]||{});
    const q=normalized(query.value).trim();
    tableOut.replaceChildren(el('p','Indlæser data …','muted'));
    let rows,headings,present,raw;
    try {
      if(sourceId==='fixtures') {
        rows=archive.schedule;
        headings=['Kamp',...keys.map(k=>metricName(group,k))];
        present=(row)=>[archive.fixtures.some(v=>v.id===row.id)?matchLink(row,true):matchName(row,true),...keys.map(k=>
          defLink(metric(group,k).definition,k==='kickoff'?date(row[k]):k==='score'&&row.score?row.score.join(' – '):format(row[k])))];
        raw=(row)=>[matchName(row),row.id,row.gw,row.kickoff,row.score];
      } else if(sourceId==='bootstrap') {
        rows=archive.players;headings=['Spiller',...keys.map(k=>metricName(group,k))];
        present=(row)=>[playerLink(row.id),...keys.map(k=>k==='team'?teamLink(row.team):k==='position'?
          defLink('official_element_type',archive.positions[row.position]):linkValue(row[k],group,k))];
        raw=(row)=>[row.name,...keys.map(k=>row[k]),team(row.team).name,archive.positions[row.position]];
      } else if(spec.history) {
        const history=await part(`players/${input.value}.json`);rows=history[group];
        headings=['Kampdato','Kendt',...keys.map(k=>metricName(group,k))];
        present=(row)=>[date(row.kickoff),date(row.known),...keys.map(k=>historyRowLink(row.values[k],k,history.id,rows.indexOf(row),group))];
        raw=(row)=>[row.gw,row.kickoff,row.known,...keys.map(k=>row.values[k])];
      } else if(spec.team) {
        const match=await part(`matches/${input.value}.json`);
        rows=Object.entries(match.teams).flatMap(([club,side])=>distributionRows(side.distribution).map(([name,share])=>[club,side,name,share]));
        headings=['Hold','Formation','Masse','Kendt'];
        present=([club,side,name,share])=>[teamLink(club),defLink('lineup_components',name),percent.format(share),date(side.formation_known)];
        raw=([club,side,name,share])=>[team(club).name,name,share];
      } else if(group==='event_counts') {
        const match=await part(`matches/${input.value}.json`);
        rows=Object.entries(match.teams);headings=['Hold',...keys.map(k=>metricName(group,k))];
        present=([club,side])=>[teamLink(club),...keys.map(k=>linkValue(side.event_counts[k],group,k))];
        raw=([club,side])=>[team(club).name,...keys.map(k=>side.event_counts[k])];
      } else {
        const match=await part(`matches/${input.value}.json`);rows=match.players;
        headings=['Spiller','Hold',...keys.map(k=>metricName(group,k))];
        present=(row)=>[playerLink(row.id),teamLink(row.team),...keys.map(k=>linkValue(spec.value(row,group)[k],group,k,{player:row.id,match:match.fixture.id}))];
        raw=(row)=>[player(row.id).name,team(row.team).name,...keys.map(k=>spec.value(row,group)[k])];
      }
      if(run!==request) return;
      const filtered=rows.filter(row=>normalized(raw(row).join(' ')).includes(q));
      tableOut.replaceChildren(catalogueResults(filtered,(page)=>table(headings,page.map(present),source.label),null,20));
      if(spec?.history&&filtered.length&&activeColumn?.value) {
        const key=activeColumn.value;
        const history=P.line(metric(group,key).label,[{name:player(input.value).name,values:filtered.map(row=>row.values[key])}],
          filtered.map(row=>row.gw?String(row.gw):date(row.kickoff,true)), 'Originale observationer i det valgte udsnit.','Kamp','Værdi');
        if(history) tableOut.prepend(history);
      }
    } catch(error) {
      if(run===request) tableOut.replaceChildren(notice(error.message));
    }
  }
  input?.addEventListener('change',()=>redraw());query.addEventListener('input',()=>redraw());fieldset.addEventListener('change',()=>redraw(true));
  redraw(true);
  root.append(controls,tableOut);
}
function dataView(out,params) {
  const id=params.get('id'),data=archive.sources[id];
  if(id==='inputs') {
    headingRef('data','Permanent replayinput');
    const archiveInfo=archive.input_archive;
    const search=textInput('Filnavn eller mappe');const matches=el('div');
    function update() {
      const files=Object.entries(archiveInfo.files).filter(([filename])=>normalized(filename).includes(normalized(search.value)));
      matches.replaceChildren(catalogueResults(files,(rows)=>table(['Originalfil','Bytes','SHA-256'],rows.map(([name,info])=>
        [el('code',name),integer.format(info.bytes),el('code',info.sha256)]),'Arkivets 34 originale medlemmer'),null,13));
    }
    search.addEventListener('input',update);update();
    out.append(heading('Permanent replayinput','Manifestet dokumenterer det oprindelige ZIP og hver medlemschecksum.',backLink('data')),
      panel('Kilde',readout([['Arkiv-checksum',el('code',archiveInfo.sha256)],['Størrelse',integer.format(archiveInfo.bytes)+' bytes'],
        ['Release',link('Åbn originaludgivelsen',archiveInfo.url)]]),labelInput('Find originalfil',search),matches));
    return;
  }
  if(!data){dataDirectory(out);return;}
  headingRef('data',data.label);
  const listing=panel('Datatabel');
  const missing=Object.entries(data.missing||{}).filter(([,n])=>n>0);
  const columns=data.groups.flatMap(group=>Object.entries(archive.fields[group]).map(([key,row])=>{
    const definition=entry(row.definition);return [defLink(row.definition,row.label),format(definition.unit),
      data.missing?.[key]===undefined?'Utilgængelig':integer.format(data.missing[key])];}));
  const scope=data.period.length?[date(data.period[0]),date(data.period.at(-1))].filter((v,i,a)=>i===0||v!==a[0]).join(' – '):'Punktobservation ved cutoff';
  out.append(heading(data.label,'Originalt, verificeret snapshot · '+origin().label,backLink('data')),
    panel('Dækning og proveniens',readout([['Observationer',integer.format(data.rows)],['Periode',scope],
      ['Cutoff',date(data.cutoff)],['Version',el('code',data.version)],['SHA-256',el('code',data.sha256)],['Kilde',link(data.asset,data.url)]]),
      missing.length?el('p','Felter med registrerede mangler: '+missing.map(([key,n])=>key+' ('+integer.format(n)+')').join(', ')+'.'):
        el('p','De viste arkivfelter har ingen registrerede null-værdier.'),
      details('Tilgængelige variable og manglende værdier',table(['Variabel','Enhed','Mangler'],columns,'Variabler i dataset'))),listing);
  datasetControls(listing,id);
}

function proofSource(group) {
  return {observations:'observations',roles:'roles',estimates:'estimates',nonpenalty:'nonpenalty',moments:'minutes',pmf:'minutes',
    score:'forecast',scenarios:'forecast',weekly:'forecast',forecast:'forecast'}[group];
}
function mathSteps(group,field,stored,row,all,coordinates) {
  if ((group==='forecast'||group==='weekly')&&field==='xpts') {
    const sum=row.points.reduce((count,v)=>count+v,0);
    return panel('Numeriske beregningstrin',table(['Input','Arkivværdi','Kilde'],[
      [defLink('weekly.points','Alineerede pointtræk'),goLink(String(row.points.length),'trace',{...coordinates,field:'scenarios.points'}),sourceRef('forecast')],
      [defLink('math.expectation','Summen af pointtræk'),format(sum),sourceRef('forecast')],
      [defLink('math.expectation','Middelværdi'),`${format(sum)} / ${row.points.length} = ${format(sum/row.points.length)}`,sourceRef('forecast')],
      [metricName(group,field),format(stored),sourceRef('forecast')]],'Numerisk xP-spor'),
      details('Afstemning af arkiverede pointkomponenter',metricTable('score',row.score,'forecast',undefined,coordinates),
        el('p','Den særskilte diagnosticering af strafmissere indgår allerede i negative point.')));
  }
  if ((group==='moments'||group==='weekly')&&field==='xmins') {
    const mean=row.pmf.reduce((sum,mass,i)=>sum+i*mass,0);
    return panel('Numeriske beregningstrin',table(['Trin','Værdi','Kilde'],[
      [defLink('minute_pmf'),goLink('91 masser','trace',{...coordinates,field:'pmf.mass'}),sourceRef('minutes')],
      [defLink('xmins','Σ m × P(M = m)'),format(mean),sourceRef('minutes')],
      [defLink('xmins','Arkiveret forventet minutværdi'),format(stored),sourceRef('minutes')]],'Numerisk XMin-spor'));
  }
  if(group==='weekly'&&field==='shortlist_value') {
    const i=all.findIndex(r=>r.match.id===coordinates.match);
    const components=all.slice(i).map((w,j)=>[w,archive.shortlist_weights[i+j]]);
    return panel('Numeriske beregningstrin',table(['GW',metricName('weekly','xpts'),defLink('ts.shortlist_weights','Frossen shortlist-vægt'),'Produkt'],
      components.map(([r,weight])=>[r.match.gw,linkValue(r.profile.weekly.xpts,'weekly','xpts',{...coordinates,match:r.match.id}),
        format(weight),format(weight*r.profile.weekly.xpts)]),'TS shortlistens vægtede spillerpoint'),
      add(el('p'),'Sum i denne shortlist: ',el('strong',format(stored))));
  }
  return null;
}
async function traceView(out,params) {
  const p=player(params.get('player'));
  const [group,field]=(params.get('field')||'').split('.');
  const binding=metric(group,field),source=proofSource(group);
  headingRef('trace',binding?.label);
  if(!p||!binding||!source) {out.append(heading('Numerisk spor'),notice('Vælg en spiller og et registreret arkivfelt.'));return;}
  const def=entry(binding.definition);
  const record=Number(params.get('record'));
  let value, rows, selected, stored, all=[], known=archive.sources[source].cutoff;
  if(group==='observations'||group==='roles') {
    const history=await part(`players/${p.id}.json`);
    rows=history[group];
    selected=params.has('record')?rows[record]:rows.at(-1);
    stored=selected?.values[field];
    known=selected?.known||known;
  } else {
    const matchId=Number(params.get('match'));
    if(group==='weekly'&&field==='shortlist_value' || !matchId) {
      all=await playerWeeks(p);
      selected=matchId?all.find(row=>row.match.id===matchId):all[0];
    } else {
      const pack=await part(`matches/${matchId}.json`);
      selected={match:pack.fixture,profile:pack.players.find(row=>row.id===p.id)};
    }
    const pack=selected?.profile;
    const sample={scenarios:pack,pmf:{mass:pack?.pmf},estimates:pack?.estimated}[group]||pack?.[group];
    stored=sample?.[field];
    if(['estimates','nonpenalty'].includes(group)) known=pack?.prepared_at||known;
  }
  const coords={player:p.id,match:selected?.match?.id,record:params.get('record')};
  let vectorPanel=null;
  if(Array.isArray(stored)) {
    const isPmf=group==='pmf';
    const index=Number(params.get('draw'));
    value=params.has('draw')&&!isPmf?format(stored[index]):`${stored.length} ${isPmf?'sandsynlighedsmasser':'draw-indeks'}`;
    const plot=isPmf?stored.map((v,i)=>[i,v]):P.frequencies(stored);
    vectorPanel=panel(isPmf?'Minutfordeling':'Scenarievektor',P.distribution(isPmf?'Fysisk minut-PMF':'Empirisk fordeling',
      [{name:p.name,values:plot}],isPmf?'Analytiske masser fra den originale MM-PMF.':'De publicerede draws i det valgte spiller–kamp-par.',isPmf?'Minut':binding.label),
      details('Se værdier i original rækkefølge',catalogueResults(stored.map((v,i)=>[i,v]),
        (page)=>table([isPmf?'Minut':'Draw',binding.label],page.map(([i,v])=>[i,isPmf?percent.format(v):format(v)]),'Det fulde arkivfelt'),null,32)));
  } else value=format(stored,def.unit);
  const deps=(def.direct_dependencies||[]).map(x=>relationBlock(x));
  const math=selected?.profile?mathSteps(group,field,stored,selected.profile,all,coords):null;
  out.append(heading(binding.label,p.name+(selected?.match?' · GW'+selected.match.gw+' · '+matchName(selected.match,true):''),
    backLink('players')),
    panel('Arkivværdi',readout([['Værdi',value],['Matematisk definition',defLink(def.id)],['Tidsreference',date(known)],
      ['Kilde',sourceRef(source,known)],['Oprindelse',display(def.origin)],['Forecast-origin',origin().label]]),statusFor(def),
      formula(def),add(el('div',undefined,'actions'),playerLink(p.id),selected?.match?matchLink(selected.match):null,
        goLink('Åbn matematisk definition','variables',{var:def.id},'button'))),
    vectorPanel || el('span',undefined,'sr-only'),
    math || panel('Numeriske beregningstrin',notice('Underliggende trin er utilgængelige som verificerbare tal for dette arkivfelt.')),
    panel('Dokumenterede direkte input',deps.length?add(el('div',undefined,'rel-list'),...deps):el('p','Ingen direkte input registreret.')));
  const comparison=await W.tracePanel(p,selected,group,field,params);
  if(comparison) out.insertBefore(comparison,out.children[2]);
}
function searchView(out,params) {
  const query=params.get('q')||'';
  headingRef('search');out.append(heading('Søgning',query?'Resultater for «'+query+'»':'Søg på tværs af Model Lab.'));
  if(!query.trim()) return;
  const groups=[['Matematiske definitioner',library.variables.map(definitionSearch)],
    ['Spillere',archive.players.map(v=>searchRow(v.name,team(v.team).name,[String(v.id),v.uuid],'players',{id:v.id}))],
    ['Hold',archive.teams.map(v=>searchRow(v.name,v.short,[v.short],'teams',{id:v.id}))],
    ['Kampe',archive.fixtures.map(v=>searchRow(matchName(v),'GW'+v.gw,[matchName(v,true),v.id],'matches',{id:v.id}))],
    ['Modeller og kompositioner',modelIndex().map(v=>searchRow(v.title,v.id,[v.id,v.version],'models',{id:v.id}))],
    ['Parametre',library.parameters.map(v=>searchRow(v.id,v.kind,[v.model],'parameters',{id:v.id}))],
    ['Datakilder',Object.entries(archive.sources).map(([id,v])=>searchRow(v.label,v.asset,[id,v.version],'data',{id}))]];
  for(const [label,records] of groups) {
    const matches=rankSearch(records,query);
    if(matches.length) out.append(panel(label,add(el('div',undefined,'search-list'),catalogueResults(matches,linkRows,null,12))));
  }
  if(out.children.length===1) out.append(notice('Ingen resultater. Prøv et spillernavn, model-ID eller symbol.'));
}
function evidenceView(out) {
  headingRef('evidence');
  const counts=library.audit.counts;
  const pm=library.pm_replay, ts=library.ts_replay;
  out.append(heading('Verifikation','Kildeankre, matematisk audit, bindende porte og arkivreplay for samme origin.'),
    kpis([[integer.format(counts.definitions.PASS),'Semantisk verificerede definitioner'],[integer.format(counts.edges.PASS),'Semantisk verificerede kanter'],
      [integer.format(counts.definitions['NOT TESTED']),'Definitioner uden selvstændigt bevis'],[counts.definitions.BLOCKED,'Blokerede definitioner']]),
    panel('GW13–18-reference',readout([['MM/PM-kampe',format(pm.fixtures)],['Fælles kamptræk',format(pm.shared_trace.draws)],
      ['Matchede spiller–kamp-rækker',format(pm.player_fixtures)],['TS-rangstadier',format(ts.rank_trace.ordered_candidate_sets)]]),
      el('p',pm.verification_boundary),link('MM-kvittering',sourceFile('mm/replay-evidence.json').href),' · ',
      sourceFile('pm/replay-evidence.json'),' · ',sourceFile('ts/replay-evidence.json')),
    panel('Eksekverbare porte',table(['Port','Enhed','Dimension','Cutoff'],Object.entries(library.audit.ports.port_types).map(([name,value])=>
      [el('code',name),value.unit,value.dimensions.join(' × ')||'Kvittering',value.cutoff])),
      goLink('Gå til operatorregistret','operator')),
    panel('Matematisk audit',catalogueResults(library.audit.checks,(rows)=>table(['Kontrol','Status','Evidens'],rows.map(row=>
      [el('code',row.id),badge(row.status,row.status.toLowerCase()),el('div',row.evidence,'muted')]),'Reproducerbare auditkontroller'),null,14),
      sourceFile('PHASE_1C_AUDIT.json')),
    panel('Åbne arkivgrænser',notice('TC · Originale full-half-scenarier gennem GW'+ts.tc.required_gws.at(-1)+' er utilgængelige.'),
      add(el('ul'),...library.gaps.map(item=>el('li',typeof item==='string'?item:item.definition||item.note||item.id))),
      sourceFile('PHASE_1_AUDIT.md')));
}
async function researchView(out,params) {
  headingRef('research');
  if(F) {
    out.append(heading('Forskningslogbog'));
    try {await F.log(out);} catch(error) {out.append(notice(error.message));}
    try {await window.DataLaboratory?.log(out);} catch(error) {out.append(notice(error.message));}
    if(archive.experiments) await X.view(out,params,{embedded:true});
    out.append(details('Registrerede forskningsspørgsmål',...library.research_log.map(row=>panel(row.question||row.label||row.id,
      el('p',row.status||row.definition||''),add(el('div',undefined,'pills'),...row.references.map(id=>defLink(id,id,'pill')))))));
    return;
  }
  out.append(heading('Forskningslog','Registrerede spørgsmål og deres matematiske referencepunkter.'));
  if(archive.experiments) out.append(goLink('Åbn forsøgsloggen','experiments',{},'button'));
  out.append(...library.research_log.map((row)=>panel(row.question||row.label||row.id,el('p',row.status||row.definition||''),
    add(el('div',undefined,'pills'),...row.references.map(id=>defLink(id,id,'pill'))))));
}
function context() {
  const url = new URL(location.href);
  const part=url.pathname.slice(base.pathname.length).split('/')[0];
  const scope=['mm','pm','ts'].includes(part)?part:'all';
  const defaults={library:'variables',players:'players',teams:'teams',matches:'matches',data:'data',models:'models',
    workspace:'workspace',builder:'builder',experiments:'experiments',evaluation:'evaluation'};
  const view=url.searchParams.get('view') || defaults[part] || (scope==='all'?(F?'formula':'home'):'variables');
  return {view:view==='shared'?'variables':view,scope:view==='shared'?'shared':scope,params:url.searchParams};
}
async function render() {
  if(!library||!archive) return;
  const {view,scope,params}=context();
  const out=el('div');$('view').replaceChildren(out);
  const routes={home,variables,functions:(o,p)=>dimensionLibrary(o,p,'functions'),parameters:(o,p)=>dimensionLibrary(o,p,'parameters'),
    operator:(o,p)=>modelView(o,p,true),models:(o,p)=>modelView(o,p),players:playerView,teams:teamView,matches:matchView,data:dataView,
    compare:compareView,trace:traceView,search:searchView,evidence:evidenceView,research:researchView,workspace:W.view,
    builder:B.view,experiments:X.view,evaluation:W.evaluation,formula:F?.view,
    composition:(o)=>modelView(o,new URLSearchParams({id:library.compositions.find(v=>v.flow).composition_sha256}))};
  const handler=routes[view] || home;
  const main=view==='compare'?'players':view==='composition'?'models':view;
  if(F) {
    document.body.dataset.activeView=view;
    document.body.dataset.activeArea=F.area(view);
    document.querySelectorAll('[data-area]').forEach(a=>{
      if(a.dataset.area===F.area(view)) a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
    });
  }
  document.querySelectorAll('[data-nav]').forEach(a=>{
    if(a.dataset.nav===main) {
      a.setAttribute('aria-current','page');
      const group=a.closest('.nav-library');
      if(group) group.open=true;
    } else a.removeAttribute('aria-current');
  });
  $('global-query').value=view==='search'?params.get('q')||'':'';
  $('crumbs').replaceChildren();
  document.title=(routeNames[view]||'Model Lab')+' · FPL Model Lab';
  if(view!=='home') headingRef(main);
  document.querySelectorAll('[data-nav-origin]').forEach(a=>{a.href=W.carry(new URL(a.dataset.navOrigin)).href;});
  W.showContext(params);
  try {await handler(out,params,scope);} catch(error) {
    out.replaceChildren(heading('Visning utilgængelig'),notice(error.message),goLink('Gå til forsiden','home',{},'button'));
    console.error(error);
  }
}
(async function start() {
  try {
    [library,archive]=await Promise.all([fetchFile('library.json'),fetchFile('archive/index.json')]);
    if(archive.schema!=='fpl.model-lab.explorer-data/1.0' || !library.compositions.some(c=>c.forecast_sha256===origin().sha256))
      throw new Error('Bibliotek og arkiv har forskellige origin-identiteter');
    prepareIndexes();
    document.querySelectorAll('[data-nav], [data-area], .brand, .footer a:first-child').forEach((a)=>{a.dataset.route='';a.dataset.navOrigin=a.href;});
    if(F) document.querySelector('.top-inner').append($('lab-hosted-access'));
    document.addEventListener('click',(event)=>{
      const anchor=event.target.closest('a[data-route]');
      if(!anchor||event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey) return;
      if(!anchor.href.startsWith(base.href)) return;
      event.preventDefault();navigate(anchor.href);
    });
    $('global-form').addEventListener('submit',(event)=>{event.preventDefault();const q=$('global-query').value.trim();if(q) navigate(address('search',{q}));});
    window.addEventListener('popstate',render);
    render();
  } catch(error) {$('load').textContent=error.message;console.error(error);}
})();
