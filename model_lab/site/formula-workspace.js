'use strict';

// The formula view composes the existing catalogue, workspaces and signed runner.
window.FormulaWorkspace = (() => {
  const models = {
    mm:{label:'MM',title:'Minutmodel',root:'xmins',nodes:['minute_pmf','p60','p90','physical.p','new_p_start','medical_return_cap']},
    pm:{label:'PM',title:'Pointmodel',root:'pm.xPts',nodes:['pm.points','pm.appearance_pts','pm.bps','pm.clean_sheet','pm.ordinary_intensity']},
    ts:{label:'TS',title:'Transferstrategi',root:'ts.objective_increment',nodes:['math.power_discount','ts.weights_v41','ts.rank_score','ts.bank_after','ts.free_transfers_after','ts.path']},
    system:{label:'MM → PM → TS',title:'Samlet system',root:'xmins',nodes:['physical.shared_minutes','timeline','pm.scenarios','weekly.points','ts.path']},
  };
  const lenses = {math:'Matematisk adfærd',quality:'Statistisk kvalitet',effect:'Systemeffekt'};
  const recordSchema = 'fpl.model-lab.formula-entry/1.0';
  const drafts = new Map(), signed = new Map(), opened = new Set();
  const pointComponents = {appearance_points:'Fremmøde',goal_points:'Mål',assist_points:'Assists',cs_points:'Clean sheet',
    save_points:'Redninger',penalty_save_points:'Strafferedning',dc_points:'Defensive bidrag',gc_points:'Indkasserede mål',
    negative_points:'Negative hændelser',expected_bonus:'Bonus'};
  const formulaUnits={xmins:'fysiske minutter',p60:'sandsynlighed',p90:'sandsynlighed'};
  const formulaSymbols={xmins:{minute_pmf:'π'},'pm.xPts':{'pm.points':'P'},
    'ts.objective_increment':{'ts.weights':'w','ts.weights_v41':'w','math.power_discount':'w',
      'ts.projected_manager_score':'S','ts.official_hit_points':'H','ts.uncertainty_penalty':'U'}};
  const definitionNames={xmins:'Forventede minutter',minute_pmf:'Minutfordeling',p60:'Mindst 60 minutter',p90:'90 minutter',
    'pm.xPts':'Forventede point','pm.points':'Point pr. træk','ts.objective_increment':'Bidrag til målfunktionen',
    'math.power_discount':'Tidshorisontens vægt','physical.shared_minutes':'Fælles minuttræk','ts.path':'Transferforløb'};
  const title = row => definitionNames[row.id] || row.meaning;
  const modelKey = params => Object.hasOwn(models,params.get('model')) ? params.get('model') : 'mm';
  const lensKey = params => Object.hasOwn(lenses,params.get('lens')) ? params.get('lens') : 'math';
  const rowFor = (params,model) => entry(params.get('term')||models[model].root)||entry(models[model].root);
  const formulaLink = (label,params,changes={},className='') => {
    const values=Object.fromEntries(params);
    delete values.view;
    return goLink(label,'formula',{...values,...changes},className);
  };

  function area(view) {
    if(view==='research') return 'research';
    if(view==='experiments') return 'experiments';
    if(['formula','models','workspace','builder','composition','evaluation'].includes(view)) return 'models';
    return 'library';
  }

  function mathNode(row) {
    const math=new DOMParser().parseFromString(row.mathml||'','text/html').querySelector('math');
    return math ? document.importNode(math,true) : el('code',row.latex||row.id);
  }

  function ribbon(model,row,params) {
    const roots=model==='system'?['mm','pm','ts']:[model];
    const items=roots.map(key=>{
      const spec=models[key], output=entry(spec.root);
      const node=formulaLink('',params,{term:spec.root},'formula-chip');
      if(output.id===row.id) node.setAttribute('aria-current','true');
      const math=mathNode(output);
      const symbol=formulaSymbols[output.id]?.[row.id];
      for(const token of math.querySelectorAll('mi')) if(symbol&&token.textContent===symbol) token.classList.add('formula-focus');
      return add(node,el('span',spec.label),math);
    });
    const current=items.some(item=>item.hasAttribute('aria-current'))?null:
      add(el('div',undefined,'formula-chip selected-term'),el('span','Valgt led'),mathNode(row));
    const bar=add(el('section',undefined,'formula-ribbon'),add(el('div',undefined,'formula-chain'),...items),current);
    bar.setAttribute('aria-label','Fast formelvisning');
    return bar;
  }

  function outline(model,row,params) {
    function branch(item,trail=[]) {
      const itemLink=formulaLink(title(item),params,{term:item.id},'formula-node');
      if(item.id===row.id) itemLink.setAttribute('aria-current','true');
      const use=add(el('div',undefined,'formula-tree-label'),itemLink,el('small',display(item.origin)));
      const children=(item.direct_dependencies||[]).map(edge=>entry(edge.id)).filter(Boolean);
      if(!children.length||trail.includes(item.id)) return use;
      const disclosure=details(title(item));
      const key=[model,...trail,item.id].join('/');
      disclosure.open=opened.has(key);
      disclosure.firstChild.setAttribute('aria-label','Fold afhængigheder ud for '+title(item));
      disclosure.firstChild.replaceChildren(el('span','Afhængigheder · '+children.length));
      disclosure.addEventListener('toggle',()=>{
        if(disclosure.open) opened.add(key); else opened.delete(key);
        if(disclosure.open&&disclosure.children.length===1)
          disclosure.append(add(el('div',undefined,'formula-branches'),...children.map(dep=>branch(dep,[...trail,item.id]))));
      });
      return add(el('div',undefined,'formula-branch'),use,disclosure);
    }
    const scope=models[model];
    const trees=[scope.root,...scope.nodes,...(model==='system'?['pm.xPts','ts.objective_increment']:[])];
    const panel=details('Formelhierarki',add(el('div',undefined,'formula-tree'),...trees.map(id=>branch(entry(id)))));
    panel.className='formula-outline';
    panel.open=matchMedia('(min-width: 760px)').matches;
    return panel;
  }

  function termDetails(row,params,model) {
    const contract=row.mathematical_contract;
    const parameter=library.parameters.find(item=>[item.id,item.entry,item.definition].includes(row.id));
    const detailsRows=[['Størrelse',display(row.origin)],['Enhed',display(row.unit)],
      ['Tidslag',display(row.information_set||row.time)],['Domæne',contract?.domain?JSON.stringify(contract.domain):null],
      ['Referenceparameter',parameter?.value===undefined?null:format(parameter.value,row.unit)]];
    const studies=library.research_log.filter(question=>question.references.includes(row.id));
    return details('Definition, kilde og afgrænsning',
      formula(row),el('p',row.note ?? ''),readout(detailsRows.filter(([,value])=>value!==null)),
      row.source?sourceLink(row.source,'Kildekode · '+row.source.symbol):null,
      provenanceByField.has(row.id)?definitionValues(row):null,
      add(el('p'),defLink(row.id,'Fuld definition, afledning og datakilder')),
      studies.length?add(el('ul'),...studies.map(study=>el('li',study.question))):null,
      add(el('div',undefined,'actions'),formulaLink('Åbn statistisk kvalitet',params,{lens:'quality'},'button'),
        ['mm','ts'].includes(model)?goLink('Se publicerede '+model.toUpperCase()+'-forsøg','experiments',{study:model},'button'):null));
  }

  const series = (baseline,candidate) => [{name:'Reference',role:'reference',values:baseline},
    {name:'Kandidat',role:'working',values:candidate}];
  const steps = max => Array.from({length:13},(_,i)=>i*max/12);
  const valuesTable = (headers,rows,caption) => details('Numeriske værdier',table(headers,rows,caption));
  function digits(input,value,min,max,step='any') {
    input.type='number'; input.value=value; input.min=min; input.max=max; input.step=step; input.required=true;
    return input;
  }

  function minutes(out,pick,row) {
    const metric=Object.hasOwn(formulaUnits,row.id)?row.id:'xmins';
    const select=options(Object.entries(formulaUnits).map(([id])=>[id,title(entry(id))]),metric);
    const pmf=pick.pmf;
    const sorted=pmf.map((p,i)=>[i,p]).sort((a,b)=>b[1]-a[1]);
    const from=digits(el('input'),pmf[0]>1e-10?0:sorted[0][0],0,90,1);
    const to=digits(el('input'),from.valueAsNumber===60?90:60,0,90,1);
    const amount=digits(el('input'),0,0,100);
    const chart=el('div'), status=el('p',undefined,'workbench-status');
    status.setAttribute('role','status');
    function redraw() {
      chart.replaceChildren();
      try {
        if(![from,to,amount].every(field=>field.checkValidity())) throw new Error('Angiv hele minutter og en tilladt sandsynlighedsmasse.');
        const law=FormulaAnalysis.minutes(pmf,select.value,from.valueAsNumber,[to.valueAsNumber]);
        const unit=formulaUnits[select.value], candidate=law.at(amount.valueAsNumber/100);
        amount.max=String(100*law.available);
        if(candidate===null) throw new Error('Flyt højst '+number.format(100*law.available)+' procentpoint fra det valgte udfald.');
        const x=steps(law.available), y=x.map(mass=>law.at(mass));
        const displayed=entry(select.value);
        const summary=readout([['Reference',format(law.baseline)],['Ved valgt flytning',format(candidate)],
          ['Eksakt hældning pr. procentpoint',format(law.slopes[0]/100)+' '+unit],
          ['Relativ ændring pr. procentpoint',law.baseline?percent.format(law.slopes[0]/100/law.baseline):'Utilgængelig ved reference 0']]);
        chart.append(law.available>0?P.line(title(displayed),series(x.map(()=>law.baseline),y),
          x.map(mass=>number.format(100*mass)),'Øvrige udfald beholder deres masse.','Flyttet masse (procentpoint)',unit,{tight:true}):el('p','Donorudfaldet har ingen masse.'),summary,
          valuesTable(['Procentpoint',unit],x.map((mass,i)=>[format(100*mass),format(y[i])]),title(displayed)));
        status.textContent='Forhåndsvisning på den arkiverede marginal · masse bevaret.';
        if(law.available>0) {
          const spare=[90,60,30,0].find(value=>value!==from.valueAsNumber&&value!==to.valueAsNumber);
          const second=FormulaAnalysis.minutes(pmf,select.value,from.valueAsNumber,[to.valueAsNumber,spare]);
          const grid=x.map(a=>x.map(b=>second.at(b,a)));
          const axes=x.map(mass=>100*mass);
          chart.append(details('Todimensionel variation og konturer',P.surface(title(displayed),grid,axes,axes,
            'Grå felter kræver mere masse end donorudfaldet har. Konturer viser lige værdier på gyldige celler.',
            'Til '+to.value+' min. (pp)','Til '+spare+' min. (pp)',unit,true)));
        }
      } catch(error) {status.textContent=error.message;}
    }
    for(const input of [select,from,to,amount]) input.addEventListener('input',()=>{
      if(input===from) amount.max='100';
      redraw();
    });
    out.append(el('h3','Flyt sandsynlighedsmasse'),add(el('div',undefined,'formula-controls'),labelInput('MM-resultatmål',select),
      labelInput('Fra minut',from),labelInput('Til minut',to),labelInput('Flytning (procentpoint)',amount)),status,chart);
    redraw();
  }

  function points(out,pick) {
    const m=FormulaAnalysis.points(pick.minutes,pick.points);
    const bands=values=>FormulaAnalysis.interval(values).map(format).join(' / ');
    const rows=Object.entries(pointComponents).map(([key,label])=>[label,format(pick.score[key])]);
    out.append(el('h3','Pointbidrag og fremmøde'),readout([['Reference · gennemsnit',format(m.baseline)+' FPL-point'],
      ['Fremmødeprøve · +1 ved spilletid',format(FormulaAnalysis.mean(m.candidate))+' FPL-point'],
      ['Diskret forskel',format(m.played)+' FPL-point'],['Fælles træk',pick.points.length]]),
      P.distribution('Pointfordeling',series(P.frequencies(pick.points),P.frequencies(m.candidate)),
        'Empirisk fordeling fra samme ordnede kamptræk. De øvrige hændelser holdes faste.','FPL-point'),
      readout([['5 / 50 / 95-percentil · reference',bands(pick.points)],['5 / 50 / 95-percentil · fremmødeprøve',bands(m.candidate)]]),
      details('Dekomponering af arkiverede point',table(['Led','Bidrag i FPL-point'],rows,'PM-pointkomponenter')));
  }

  async function weights(out,params) {
    const index=await part(archive.builder.index);
    const baseline=(await part(index.examples.reference.path)).plan.weights;
    if(!out.isConnected) return;
    const seed=params.get('rho')??'.90';
    const input=digits(el('input'),seed,0,1,.01);
    const result=el('div'),status=el('p',undefined,'workbench-status');
    status.setAttribute('role','status');
    const offsets=baseline.map((_,k)=>String(k));
    function redraw() {
      result.replaceChildren();
      try {
        if(!input.checkValidity()) throw new Error('Vælg en tidsvægt fra 0 til 1.');
        const rho=input.valueAsNumber,current=FormulaAnalysis.weights(rho,baseline);
        const link=formulaLink('Anvend ρ i funktion og plan',params,{model:'ts',lens:'effect',rho},'button primary');
        result.append(P.line('Seks tidsvægte',series(baseline,current.values),offsets,'Vægte på diskrete ugeoffsets.','Ugeoffset k','Vægt'),
          table(['k','Reference','Kandidat','∂w/∂ρ','Elasticitet'],current.values.map((w,k)=>[k,format(baseline[k]),format(w),
            format(current.derivatives[k]),current.elasticities[k]===null?'Udefineret':format(current.elasticities[k])]),'Tidsvægt og analytisk følsomhed'),
          link,details('Todimensionel visning af ρ og k',P.surface('Tidsvægt',baseline.map((_,k)=>steps(1).map(r=>FormulaAnalysis.weights(r,baseline).values[k])),
            steps(1),baseline.map((_,k)=>k),'Ugeoffset er diskret. Hver celle viser vægten for sit ρ og k.','Tidsvægt ρ','Ugeoffset k','vægt')));
        status.textContent='Analytisk afledt i ρ med fast ugeoffset · shortlist ændres kun via den godkendte planport.';
      } catch(error) {status.textContent=error.message;}
    }
    input.addEventListener('input',redraw);
    out.append(labelInput('Kandidatens tidsvægt ρ',input),status,result);redraw();
  }

  async function samplePanel(out,row,params,model,combined=false) {
    const work=await part(archive.workspace.index);
    if(!out.isConnected) return;
    const mm=work.examples.find(item=>item.request.intervention.kind==='mm').request;
    const names=archive.fixtures.filter(match=>archive.assets[`matches/${match.id}.json`]);
    const selected=options(names.map(match=>[match.id,`GW${match.gw} · ${matchName(match)}`]),
      fixtureByUuid.get(params.get('fixture')||mm.fixture_uuid)?.id);
    const people=el('select'), plots=el('div'), foot=el('div');
    let generation=0, pack;
    const displayName=item=>player(item.id)?.name||String(item.id);
    function draw() {
      const pick=pack.players.find(item=>String(item.id)===people.value);
      plots.replaceChildren(); foot.replaceChildren();
      if(!pick) return;
      try {
        if(model==='pm') points(plots,pick); else minutes(plots,pick,row);
        const spec=model==='pm'?{...mm,fixture_uuid:pack.fixture.uuid,intervention:{kind:'pm',appearance_bonus:1}}:
          {...mm,fixture_uuid:pack.fixture.uuid,intervention:{...mm.intervention,player_uuid:player(pick.id)?.uuid,
            ...(combined?{kind:'mm-pm',appearance_bonus:1}:{})}};
        const action=model==='pm'?'Kør fremmødeprøven i modellen':combined?'Klargør et samlet MM/PM-forsøg':'Åbn kontrolleret ændring af startervarighed';
        if(model==='pm'||player(pick.id)?.position>1) foot.append(formulaLink(action,
          params,{lens:'effect',ws:JSON.stringify(spec),player:pick.id,fixture:pack.fixture.uuid},'button primary'));
        foot.append(goLink('Kampdata og fælles træk','matches',{id:pack.fixture.id}));
      } catch(error) {plots.replaceChildren(notice(error.message));}
    }
    async function load() {
      const request=++generation;
      plots.replaceChildren(el('p','Indlæser verificerede kampdata …'));
      foot.replaceChildren(); people.disabled=true;
      try {
        const next=await part(`matches/${selected.value}.json`);
        if(request!==generation||!out.isConnected) return;
        pack=next;
        const preferred=pack.players.find(item=>String(item.id)===params.get('player'))||
          pack.players.find(item=>player(item.id)?.uuid===mm.intervention.player_uuid)||pack.players[0];
        people.replaceChildren(...options([...pack.players].sort((a,b)=>displayName(a).localeCompare(displayName(b),'da'))
          .map(item=>[item.id,displayName(item)]),preferred?.id).children);
        if(preferred) people.value=String(preferred.id);
        people.disabled=false; draw();
      } catch(error) {if(request===generation) plots.replaceChildren(notice(error.message));}
    }
    selected.addEventListener('change',load);people.addEventListener('change',draw);
    out.append(add(el('div',undefined,'formula-controls'),labelInput('Referencekamp',selected),labelInput('Spiller i formelanalysen',people)),plots,
      foot);foot.className='actions';await load();
  }

  function capture(job,result) {
    if(job&&document.body.dataset.activeView==='formula') signed.set(modelKey(new URLSearchParams(location.search)),{job,result});
  }
  function clear(model) {
    if(document.body.dataset.activeView==='formula') signed.delete(model);
  }
  function recordEditor(model,params) {
    const panel=el('div',undefined,'formula-record');
    panel.id='formula-receipt';
    const hypothesis=el('input');hypothesis.maxLength=160;hypothesis.value=drafts.get(model)||'';
    hypothesis.addEventListener('input',()=>drafts.set(model,hypothesis.value));
    panel.append(labelInput('Hypotese',hypothesis));
    if(!LabRunner.hosted||!LabRunner.supports) return panel;
    const receipt=signed.get(model);
    if(!receipt||model!=='ts'&&!W.same(receipt.result.request,W.selected(params).spec)) return panel;
    const note=el('textarea');note.rows=2;note.maxLength=512;
    const status=el('p',undefined,'workbench-status');status.setAttribute('role','status');
    const save=button('Gem version og konklusion',async()=>{
      const text=note.value.trim(),question=hypothesis.value.trim();
      if(!text||!question) {status.textContent='Angiv hypotese og konklusion.';return;}
      save.disabled=true;
      try {
        const {job,result}=receipt;
        const verified=(await LabRunner.readJob(job))[0];
        if(!W.same(verified,result)) throw new Error('Den signerede kvittering har ændret identitet.');
        const version=await LabRunner.records('model',{schema:'fpl.model-lab.saved-model/1.0',
          reference:archive.workspace.reference.id+'-formula',label:question,state:result.request});
        await LabRunner.notes(job,{key:result.id,decision:'continue',text});
        await LabRunner.records('experiment',{schema:recordSchema,model,job,result:result.id,version:version.id,
          ref:archive.workspace.reference.id,hypothesis:question,conclusion:text});
        status.replaceChildren('Gemt i forskningslogbogen. ',goLink('Åbn logbogen','research'));
      } catch(error) {status.textContent=error.message;}
      finally {save.disabled=false;}
    });
    panel.append(labelInput('Konklusion',note),save,status);
    return panel;
  }
  function refreshRecord() {
    const panel=$('formula-receipt');
    if(!panel) return;
    const params=new URLSearchParams(location.search);
    panel.replaceWith(recordEditor(modelKey(params),params));
  }
  async function log(out) {
    if(!LabRunner.hosted||!LabRunner.supports) return;
    const rows=(await LabRunner.records('experiment')).filter(item=>item.value.schema===recordSchema);
    if(!out.isConnected||!rows.length) return;
    out.append(panel('Beregningsjournal',...rows.map(({value})=>{
      const output=el('div');
      return details(value.hypothesis,el('p',value.conclusion),button('Verificér signeret resultat',async()=>{
        try {
          const [result]=await LabRunner.readJob(value.job);
          if(result.id!==value.result||result.request.reference!==value.ref) throw new Error('Resultatets identitet afviger.');
          const workspace=result.schema==='fpl.model-lab.workspace-run/1.0';
          const index=await part(workspace?archive.workspace.index:archive.builder.index);
          const original=await part(workspace?index.examples.find(item=>item.request.intervention.kind==='reference').file:
            index.examples.reference.path);
          output.replaceChildren(readout([['Verificeret resultat',el('code',result.id)],['Modelversion',el('code',value.version)]]),
            workspace?goLink('Åbn konfigurationen','formula',{
              model:value.model,lens:'effect',ws:JSON.stringify(result.request)}):el('p','Funktionen fremgår af den signerede TS-kvittering.'),
            W.planPanel(original,result,{builder:!workspace}));
        } catch(error) {output.textContent=error.message;}
      }),output);
    })));
  }

  async function view(out,params) {
    const model=modelKey(params), lens=lensKey(params), selected=rowFor(params,model);
    const header=add(el('div',undefined,'formula-heading'),el('h1',models[model].title));
    const picker=add(el('nav',undefined,'formula-models'),...Object.entries(models).map(([key,item])=>{
      const a=formulaLink(key==='system'?'Samlet system':item.label,params,{model:key,term:item.root,lens:'math'},'formula-model');
      if(key===model) a.setAttribute('aria-current','page');
      return a;
    }));
    picker.setAttribute('aria-label','Vælg model');header.append(picker);
    const tabs=add(el('nav',undefined,'formula-lenses'),...Object.entries(lenses).map(([key,label])=>{
      const a=formulaLink(label,params,{lens:key});
      if(key===lens) a.setAttribute('aria-current','page');
      return a;
    }));
    tabs.setAttribute('aria-label','Analytisk perspektiv');
    const analysis=add(el('section',undefined,'formula-analysis'),tabs);
    const pane=add(el('div',undefined,'formula-pane'),el('h2',title(selected)),termDetails(selected,params,model));
    analysis.append(pane);
    out.append(header,ribbon(model,selected,params),add(el('div',undefined,'formula-grid'),outline(model,selected,params),analysis));
    if(lens==='quality') {
      if(model==='mm'&&window.DataLaboratory) {
        if(params.get('data')==='1') {
          pane.append(formulaLink('Tilbage til historiske prognosescores',params,{data:null}));
          await window.DataLaboratory.view(pane);return;
        }
        pane.append(formulaLink('Åbn Data Laboratory og Minimal MM',params,{data:1},'button primary'));
      }
      if(model==='ts') {
        pane.append(notice('Historiske TS-anbefalinger har ingen fuld kampafregning i arkivet.'),
          goLink('Se TS-forsøg og seksugers sammenligning','experiments',{study:'ts'},'button'));
        return;
      }
      const fields=new URLSearchParams(params);
      if(model==='mm'&&!fields.has('dataset')) fields.set('dataset','role');
      if(model==='mm') pane.append(add(el('div',undefined,'actions'),
        formulaLink('Ablation af fælles rolletildeling',params,{dataset:'replay'},'button'),
        formulaLink('Sammenlign rolletildelingens styrke',params,{dataset:'role'},'button')));
      await W.evaluation(pane,fields);return;
    }
    if(lens==='effect') {
      pane.append(recordEditor(model,params));
      if(model==='ts') await B.view(pane,params,{embedded:true});
      else await W.view(pane,params,{embedded:true});
      return;
    }
    if(model==='ts'||model==='system'&&selected.model_groups.ts&&!selected.model_groups.mm&&!selected.model_groups.pm) {
      pane.append(el('h3','Tidsvægtens følsomhed'));
      await weights(pane,params);return;
    }
    const dataModel=model==='system'&&selected.model_groups.pm&&!selected.model_groups.mm?'pm':model;
    if(dataModel!=='pm'&&!Object.hasOwn(formulaUnits,selected.id))
      pane.append(el('small','Minutanalysen nedenfor bruger den publicerede slutmarginal.'));
    await samplePanel(pane,selected,params,dataModel,model==='system'&&dataModel!=='pm');
  }
  return {area,view,capture,clear,refreshRecord,log};
})();
