'use strict';

window.ModelBuilder = (() => {
  const match='b.mm-pm.fixture@1.0.0', weekly='b.pm.weekly@1.0.0', ts='b.ts.weight-function@1.0.0';
  const tsRequest='fpl.model-lab.builder-ts-request/1.0', tsRun='fpl.model-lab.builder-ts-run/1.0';
  const roles='b.mm-pm.historical-role-strength@1.0.0';
  const savedKey='fpl.model-lab.builder-models/1.0';
  const versionKey=reference=>savedKey+':'+reference;
  const localRuns=[];
  const power=rho=>({formula:'rho^k',parameters:[{name:'rho',value:rho,unit:''}]});
  const blend={formula:'a * exp(-k / tau1) + (1 - a) * exp(-k / tau2)',
    parameters:[{name:'a',value:.4,unit:''},{name:'tau1',value:2,unit:''},{name:'tau2',value:12,unit:''}]};
  const source=name=>link(name,repository+'/blob/'+library.site_source+'/docs/model-lab/MATHEMATICAL_BUILDER.md');
  const labelUnit={physical_minute:'Fysisk minut',official_minute:'Officielt FPL-minut',gw:'Gameweek',
    fpl_point:'FPL-point',gbp_tenths_million:'£0,1 m',goal:'Mål',assist:'Assist',match:'Kamp'};
  const checksum=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
  const control=(tag,value,type=null)=>{
    const node=el(tag);
    if(type) node.type=type;
    node.value=value;
    return node;
  };
  function stored(reference) {
    try {
      const doc=JSON.parse(localStorage.getItem(versionKey(reference))||localStorage.getItem(savedKey)||'null');
      return doc?.reference===reference&&Array.isArray(doc.versions)?doc:{reference,versions:[]};
    } catch {return {reference,versions:[]};}
  }
  function versions(reference,snapshot,restore,reset) {
    const status=el('p','','workbench-status');
    status.setAttribute('role','status');
    const select=el('select');
    const synced=LabRunner.hosted&&LabRunner.supports;
    let register=synced?{reference,versions:[]}:stored(reference);
    async function readSynced() {
      const saved=await LabRunner.records('model');
      register.versions=saved.reverse().filter(row=>row.value.schema==='fpl.model-lab.saved-model/1.0'&&
        row.value.reference===reference).map((row,i)=>({...row.value,id:row.id,version:i+1}));
      refresh();
    }
    function refresh() {
      select.replaceChildren(...options(register.versions.map(row=>[row.version,'Version '+row.version+' · '+row.label]),
        '', 'Vælg og indlæs version').childNodes);
    }
    refresh();
    if(synced)readSynced().catch(error=>{status.textContent=error.message;});
    select.addEventListener('change',()=>{
      const record=register.versions.find(row=>String(row.version)===select.value);
      if(record) restore(record.state);
    });
    const save=button('Gem ny version',async()=>{
      try {
        const {state,label}=snapshot();
        if(synced){
          const saved=await LabRunner.records('model',{schema:'fpl.model-lab.saved-model/1.0',reference,state,label});
          await readSynced();
          const row=register.versions.find(record=>record.id===saved.id);
          if(row)select.value=String(row.version);
          status.textContent='Konfigurationen er gemt i forskerarkivet.';
          return;
        }
        register=stored(reference);
        const version=(register.versions.at(-1)?.version||0)+1;
        const next={reference,versions:[...register.versions,{version,state,label}]};
        localStorage.setItem(versionKey(reference),JSON.stringify(next));
        register=next;
        refresh();
        select.value=String(version);
        status.textContent='Version '+version+' er gemt i denne browser.';
      } catch(error) {status.textContent=error.message;}
    });
    return details('Versioner og reference',
      labelInput('Gemt modelversion',select),
      add(el('div',undefined,'actions workbench-actions'),save,
        button('Gendan reference',()=>{select.value='';reset();status.textContent='Reference er gendannet.';})),
      status,el('small',synced?'Gemte konfigurationer kan hentes med samme forskeradgang.':
        'Gemte konfigurationer gælder denne browser. Signerede beregninger importeres i den aktuelle fane.'));
  }
  function validateTs(run,expected,compiled,index,baseline) {
    const {plan}=run, proof=run.proof, manifest=run.manifest;
    const weights=plan?.weights;
    const want=baseline.request;
    const compare=(a,b)=>a.length===b.length&&a.every((value,i)=>Math.abs(value-b[i])<=1e-12);
    if(run.schema!==tsRun||!W.same(run.request,expected)||run.runtime!==index.runtime||
      run.workspace_runtime!==index.workspace_runtime||!checksum(run.id)||!checksum(run.function_id)||
      !W.same(run.shortlist,baseline.shortlist)||run.artifacts?.[match]!==baseline.artifacts[match]||
      run.artifacts[weekly]!==baseline.artifacts[weekly]||!checksum(run.artifacts[ts])||
      plan?.manager!==baseline.plan.manager||plan?.forecast!==baseline.plan.forecast||
      !W.same(plan.horizon,baseline.plan.horizon)||!Array.isArray(weights)||!compare(weights,compiled.weights)||
      !W.same(plan.path?.map(row=>row.gw),baseline.plan.horizon)||!Array.isArray(plan.lineup)||plan.lineup.length!==15||
      manifest?.schema!=='fpl.model-lab.composition/builder-ts-1.0'||manifest.origin_forecast_sha256!==want.origin||
      manifest.rng_profile!==index.reference.rng||manifest.stages?.[2]?.operator!==ts||
      !W.same(manifest.stages[2].parameters.function,expected.function)||manifest.stages[2].parameters.shortlist_rho!==.6||
      proof?.manager_state_sha256!==plan.manager||proof.forecast_sha256!==plan.forecast||
      proof.recommendation_sha256!==run.artifacts[ts]||proof.gw!==plan.horizon[0]||
      !Array.isArray(run.uncertainty_penalties)||run.uncertainty_penalties.length!==6)
      throw new Error('Resultatet har en anden funktion, runtime, starttrup eller oprindelig prognose.');
    let objective=0;
    for(const [i,row] of plan.path.entries()) {
      if(!['bank_before','bank_after','free_transfers_before','free_transfers_after','official_hit_points','transfers']
        .every(key=>Number.isSafeInteger(row[key]))||!Array.isArray(row.incoming)||!Array.isArray(row.outgoing)||
        row.incoming.length!==row.transfers||row.outgoing.length!==row.transfers||row.transfers<0||row.transfers>5||
        !Number.isFinite(row.projected_manager_score)||row.bank_after<0||row.free_transfers_before<0||
        row.free_transfers_before>5||run.uncertainty_penalties[i]!==Math.max(0,row.transfers-row.free_transfers_before)||
        row.official_hit_points!==4*run.uncertainty_penalties[i]||row.free_transfers_after!==Math.min(5,1+Math.max(0,
          row.free_transfers_before-row.transfers))||i&&(row.bank_before!==plan.path[i-1].bank_after||
          row.free_transfers_before!==plan.path[i-1].free_transfers_after))
        throw new Error('Transferstiens regnskab afviger fra det låste TS-regelsæt.');
      objective+=weights[i]*row.projected_manager_score-row.official_hit_points-run.uncertainty_penalties[i];
    }
    if(!Number.isFinite(plan.objective)||Math.abs(objective-plan.objective)>1e-10||
      plan.path[0].bank_before!==baseline.plan.path[0].bank_before||
      plan.path[0].free_transfers_before!==baseline.plan.path[0].free_transfers_before)
      throw new Error('Målfunktion eller starttilstand stemmer ikke med beregningskvitteringen.');
    return run;
  }
  function structure(index,slot) {
    if(slot==='role') return panel('Afhængigheder',
      table(['Trin','Version og grundlag','Konsekvens'],[
        ['Oktoberinput',source('Verificerede inputkapsler og cutoff'),'Samme Core, historik og spillere i begge arme'],
        ['MM · Fælles rolletildeling',el('code',roles),'Styrken kan ændre rollefordeling, spilletid og sandsynligheder'],
        ['PM · Fælles træk',el('code',index.reference.rng),'Spillerpoint genberegnes sammen med de koblede minutter'],
        ['Historisk scorer',goLink('Endelige udfald og fælles filtre','evaluation',{dataset:'role'}),'Udfald bruges efter beregningen'],
        ['TS',goLink('Seks-GW-dækning','evaluation',{dataset:'replay'}),'Oktoberkapslerne dækker origin-GW. Ingen TS-plan fra disse kørsler.'],
      ],'Struktur for historisk rolletildeling'));
    const {stages,ports}=index.graph;
    return panel('Afhængigheder',
      table(['Trin','Operatorversion','Input','Output og status'],[
        ['MM → PM · Kamp',el('code',stages.fixture.operator),stages.fixture.inputs.map(([,source])=>source).join(', '),'Koblede minutter og point · genbruges'],
        ['PM · Uge',el('code',stages.weekly.operator),stages.weekly.inputs.map(([,source])=>source).join(', '),'Seks ugers scenarier · genbruges'],
        ['TS · Horisont',el('code',stages.plan.operator),stages.plan.inputs.map(([,source])=>source).join(', '),'Transfers, bank og opstilling · kan genberegnes'],
      ],'Godkendte operatorporte'),
      details('Typer, enheder, identiteter og scenarier',table(['Port','Matematisk type','Enhed','Dimensioner','Informations-cutoff','Identitet og scenarier'],
        ports.map(([name,spec])=>[name,spec.mathematical_type,spec.unit,spec.dimensions.join(' × '),spec.cutoff,
          spec.identity.join(', ')+' · '+spec.scenario_order]),'Typed operatorporte')),
      goLink('Referencekomposition i Model Explorer','composition'));
  }
  function tsEditor(out,index,presets,rho) {
    const baseline=presets.reference;
    const result=el('div'), preview=el('div'), params=el('div'), offline=el('div');
    result.id='builder-ts-result';
    const formula=control('textarea','');
    formula.rows=2;formula.maxLength=600;formula.spellcheck=false;formula.id='builder-expression';
    const preset=options([['reference','Reference · rho^k, 0,60'],['v41','TS v4.1 · rho^k, 0,90'],
      ['blend','To eksponentialfunktioner'],['custom','Egen funktion']],'reference');
    const error=el('p','','workbench-status');
    error.id='builder-validation';
    error.setAttribute('role','status');
    const status=el('p','','workbench-status');
    status.id='builder-run-status';
    status.setAttribute('role','status');
    const rows=[];
    function appendParameter({name='',value=0,unit=''}={}) {
      if(rows.length>=16) return;
      const row={name:control('input',name,'text'),value:control('input',value,'number'),
        unit:options([['','Dimensionsløs'],...Object.entries(labelUnit)],unit)};
      row.name.maxLength=32;row.value.step='any';row.value.required=true;
      row.node=add(el('div',undefined,'workbench builder-parameter'),labelInput('Parameternavn',row.name),
        labelInput('Parameterværdi',row.value),labelInput('Parameterenhed',row.unit),button('Fjern parameter',()=>{
          rows.splice(rows.indexOf(row),1);row.node.remove();edited();
        }));
      params.append(row.node);rows.push(row);
      for(const field of [row.name,row.value,row.unit]) field.addEventListener('input',edited);
    }
    function makeState() {
      return {formula:formula.value,parameters:rows.map(row=>({name:row.name.value,value:row.value.valueAsNumber,unit:row.unit.value}))};
    }
    function validated() {
      const state=makeState();
      if(new Set(state.parameters.map(row=>row.name)).size!==state.parameters.length) throw new Error('Parameternavne skal være entydige.');
      return BuilderMath.compile(BuilderMath.parse(state.formula),
        Object.fromEntries(state.parameters.map(row=>[row.name,row.value])),
        Object.fromEntries(state.parameters.map(row=>[row.name,row.unit?{[row.unit]:1}:{}])));
    }
    function resultView(run,local) {
      status.textContent=run?(local?'Faktisk TS-kørsel · lokal signatur verificeret':'Faktisk TS-kørsel · publiceret replaykvittering'):
        'Kun matematisk forhåndsvisning · Anvend funktionen for at se en afstemt beregning.';
      status.dataset.kind=run?(local?'signed':'published'):'preview';
      result.replaceChildren(W.planPanel(baseline,run,{builder:true}));
      if(run) {
        result.append(panel('Beregningskvittering',details('Kontrollér model, scenarie og shortlist',readout([
          ['Reference',el('code',index.reference.id)],['Modelkonfiguration',el('code',run.function_id)],
          ['Beregning',el('code',run.id)],['Forecast og cutoff',el('code',run.plan.forecast+' · '+date(index.reference.cutoff))],
          ['Identisk MM/PM-kampartefakt',el('code',run.artifacts[match])],
          ['Identisk seks-GW-prognose',el('code',run.artifacts[weekly])],
          ['Identisk syntetisk starttilstand',el('code',run.plan.manager)]]),
          table(['GW','Vægt i målfunktionen','Vægte i shortlistens resterende horisont','Shortlist-checksum'],
            run.shortlist.map((row,i)=>[row.gw,number.format(run.plan.weights[i]),row.weights.map(v=>number.format(v)).join(' · '),
              el('code',row.targets_sha256)]),'Shortlist og beregnede vægte'))));
      }
    }
    function update() {
      window.FormulaWorkspace?.clear('ts');
      window.FormulaWorkspace?.refreshRecord();
      preview.replaceChildren();offline.replaceChildren();runButton.disabled=true;
      experimentButton.disabled=true;
      resultView(null,false);
      try {
        const compiled=validated();
        const tree=compiled.function.expression;
        error.textContent='Gyldig dimensionsløs funktion · 6 diskrete gameweek-offsets.';
        runButton.disabled=false;
        experimentButton.disabled=false;
        preview.append(panel('Matematisk forhåndsvisning',add(el('div',undefined,'formula'),BuilderMath.mathML(tree),
          details('LaTeX',el('code','w(k) = '+BuilderMath.mathLabel(tree)))),
          P.line('Tidsvægte på samme akse',[
          {name:'Reference · 0,60',role:'reference',values:baseline.plan.weights},
          {name:'Arbejdskonfiguration',role:'working',values:compiled.weights}],baseline.plan.weights.map((_,k)=>String(k)),
          'Diskrete offset fra arkivets første GW.','Gameweek-offset k','Vægt'),
          table(['k','Reference','Arbejdskonfiguration','Forskel'],compiled.weights.map((w,k)=>[
            k,number.format(baseline.plan.weights[k]),number.format(w),number.format(w-baseline.plan.weights[k])]),
          'Numeriske tidsvægte')));
      } catch(problem) {error.textContent=problem.message;}
    }
    function apply() {
      const compiled=validated();
      const expected={...baseline.request,schema:tsRequest,function:compiled.function};
      const found=Object.values(presets).find(run=>W.same(run.request,expected));
      if(found) {
        validateTs(found,expected,compiled,index,baseline);
        resultView(found,false);offline.replaceChildren();
        return;
      }
      const cached=localRuns.find(run=>W.same(run.request,expected));
      resultView(cached||null,Boolean(cached));
      if(!cached) status.textContent=window.FormulaWorkspace&&LabRunner.hosted?'Gyldig funktion · Afventer signeret beregning.':
        'Gyldig modellering · Afventer faktisk genberegning fra den lokale Python-runtime.';
      function accept(run,receipt,job){
        if(!out.isConnected||!W.same(compiled.function,validated().function)) throw new Error('Åbn samme funktion før import.');
        validateTs(run,expected,compiled,index,baseline);
        localRuns.push(run);
        if(localRuns.length>8) localRuns.shift();
        resultView(run,true);
        window.FormulaWorkspace?.capture(job,run);
        window.FormulaWorkspace?.refreshRecord();
      }
      const files=W.signedFiles(accept);
      const compute=LabRunner.controls('ts-function',()=>expected,accept);
      offline.replaceChildren(...(compute?[compute]:[]),details('Lokal TS-beregning og signeret import',
        el('p','Hent anmodningen, kør den isolerede planner lokalt og importér den signerede kvittering.'),
        add(el('div',undefined,'actions workbench-actions'),button('Hent TS-anmodning',()=>W.download(expected)),source('Beregningskommandoer')),
        files));
      offline.querySelector('details').open=!compute;
    }
    const runButton=button('Anvend funktionen på TS',()=>{
      try {apply();} catch(problem) {error.textContent=problem.message;}
    });
    const experimentButton=button('Brug funktionen i et forsøg',()=>{
      window.ModelExperiments.fromBuilder(validated().function,formula.value);
    });
    function setState(state,selection='custom') {
      formula.value=state.formula;
      params.replaceChildren();rows.length=0;
      for(const row of state.parameters) appendParameter(row);
      preset.value=selection;update();
    }
    function edited() {preset.value='custom';update();}
    formula.addEventListener('input',edited);
    preset.addEventListener('change',()=>{
      if(preset.value!=='custom') setState(preset.value==='blend'?blend:power(preset.value==='v41'?.9:.6),preset.value);
      else formula.focus();
    });
    const controlPanel=panel('TS · Tidsvægt',
      labelInput('Godkendt funktion eller egen kombination',preset),
      labelInput('Funktion w(k)',formula),
      el('small','Brug k = 0…5, tal, navngivne parametre, parenteser, +, −, *, /, ^, exp og log. Skriv decimaltal med punktum.'),
      params,button('Tilføj parameter',()=>{appendParameter();edited();}),error,
      add(el('div',undefined,'actions workbench-actions'),runButton,archive.experiments?experimentButton:null),
      versions(index.reference.id+'-ts',()=>{validated();return {state:makeState(),label:formula.value};},
        state=>setState(state),()=>{setState(power(.6),'reference');apply();}));
    out.append(controlPanel,preview,status,offline,result);
    setState(power(rho??.6),rho===undefined||rho===.6?'reference':rho===.9?'v41':'custom');
    apply();
  }
  function roleEditor(out,index,history) {
    const strength=control('input','.5','number');
    strength.min=0;strength.max=1;strength.step='any';strength.required=true;
    const status=el('p','','workbench-status');
    status.id='builder-role-status';status.setAttribute('role','status');
    const actions=el('div',undefined,'actions workbench-actions');
    const tableNode=el('div');
    function checked() {
      if(!strength.checkValidity()) throw new Error('Styrken skal ligge mellem 0 og 1.');
      return strength.valueAsNumber;
    }
    function update() {
      actions.replaceChildren();
      tableNode.replaceChildren();
      try {
        const value=checked(), published=history.analysis.configuration.strength;
        status.textContent=value===published?'Faktisk genberegning og fælles scores er tilgængelige for GW6–8.':
          value===.5?'Arkiveret reference. Åbn de fælles scores for at sammenligne med styrke 0,75.':
            'Parameteren er gyldig · Historisk genberegning af denne styrke udføres lokalt.';
        const spec={...history.analysis,configuration:{...history.analysis.configuration,strength:value}};
        actions.append(goLink(value===published?'Se denne beregnings Brier score og log-loss':'Åbn publicerede scores · 0,50 og 0,75','evaluation',{dataset:'role'},'button'),
          button('Hent MM-anmodning',()=>W.download(spec)),source('Lokal genberegning og import'));
        tableNode.append(readout([['Reference',.5],['Working Model',value],
          ['Fælles udfald',history.scored+' spiller–kamp-rækker i GW6–8'],
          ['Kørselsprofil',el('code',spec.configuration.operator)]]));
      } catch(error) {status.textContent=error.message;}
    }
    strength.addEventListener('input',update);
    out.append(panel('MM · Styrken af fælles rolletildeling',
      add(el('div',undefined,'workbench'),labelInput('Styrke',strength),
        button('Indlæs beregnet kandidat · 0,75',()=>{strength.value='.75';update();})),
      status,tableNode,actions,goLink('Se kontrolarmen uden fælles rolletildeling','evaluation',{dataset:'replay'}),
      el('p','Styrke 0 bruger den aktive rolletildeling med en neutral vægt. Kontrolarmen deaktiverer rolletildelingen. Kørslerne er forskellige.'),
      versions(index.reference.id+'-role',()=>({state:checked(),label:'Styrke '+checked()}),
        value=>{strength.value=value;update();},()=>{strength.value=.5;update();})));
    update();
  }
  async function view(out,params,{embedded=false}={}) {
    if(!embedded) out.append(heading('Mathematical Builder','Redigér funktioner og kør afgrænsede ændringer mod den frosne reference.',
      goLink('Model Workspace','workspace',{},'button')));
    if(!archive.builder) {out.append(notice('Builder er ikke tilgængelig i denne publicering.'));return;}
    const current=params.get('slot')==='role'?'role':'ts';
    const slot=options([['ts','TS · Funktion for tidshorisonten'],['role','MM · Historisk rolletildeling']],current);
    slot.addEventListener('change',()=>navigate(address('builder',{slot:slot.value})));
    const index=await part(archive.builder.index);
    if(!out.isConnected) return;
    if(index.schema!=='fpl.model-lab.builder/1.0'||!W.same(index.reference,archive.workspace.reference)) throw new Error('Builder har en anden låst reference.');
    if(!embedded) out.append(panel(null,labelInput('Godkendt udskiftningspunkt',slot)));
    if(current==='role') {
      const history=await part(archive.builder.role_scores);
      if(!out.isConnected) return;
      if(history.analysis.configuration.operator!==roles) throw new Error('Ukendt historisk researchoperator.');
      roleEditor(out,index,history);
    } else {
      const presets=Object.fromEntries(await Promise.all(Object.entries(index.examples).map(async([name,entry])=>{
        const run=await part(entry.path);
        if(run.id!==entry.id) throw new Error('Den publicerede kvittering afviger fra arkivets indeks.');
        return [name,run];
      })));
      if(!out.isConnected) return;
      const rho=params.has('rho')&&params.get('rho').trim()?Number(params.get('rho')):NaN;
      tsEditor(out,index,presets,embedded&&rho>=0&&rho<=1?rho:undefined);
    }
    out.append(structure(index,current));
  }
  function definitionLink(id) {
    if(!archive.builder) return null;
    if(['math.power_discount','ts.weights','ts.weights_v41'].includes(id))
      return goLink('Åbn funktionen i Mathematical Builder','builder',{},'button');
    return null;
  }
  return {view,definitionLink,validateTs};
})();
