'use strict';

// Model Workspace shares the Explorer's archive reader, definitions and charts.
window.ModelWorkspace = (() => {
  const requestSchema='fpl.model-lab.workspace-request/1.0';
  const runSchema='fpl.model-lab.workspace-run/1.0';
  const stageNames={'b.mm-pm.fixture@1.0.0':'MM → PM · kamp', 'b.pm.weekly@1.0.0':'PM · uge', 'b.ts.plan@1.0.0':'TS · plan'};
  const names={mm:'MM · Startvarighed',pm:'PM · Fremmødepoint',ts:'TS · Tidsvægt','mm-pm':'MM + PM · Startvarighed og fremmøde'};
  const fields={
    xp:{name:'Forventede point',unit:'FPL-point',group:'weekly',field:'xpts',project:(p)=>p.weekly.xpts},
    xmin:{name:'Forventede fysiske minutter',unit:'Minutter',group:'weekly',field:'xmins',project:(p)=>p.weekly.xmins},
    play:{name:'Sandsynlighed for spilletid',unit:'Sandsynlighed',group:'weekly',field:'p_play',project:(p)=>p.weekly.p_play},
    sampled:{name:'Middel af minuttræk',unit:'Minutter',group:'forecast',field:'mean_minutes',project:(p)=>mean(p.minutes)},
  };
  const signedRuns=new Map();
  let trustedKey=null, signedHistory=null, signedRoleScores=null;
  const short=(value)=>value.slice(0,12);
  const mean=(values)=>values.length?values.reduce((total,x)=>total+x,0)/values.length:null;
  const digestText=(bytes)=>Array.from(new Uint8Array(bytes),(byte)=>byte.toString(16).padStart(2,'0')).join('');
  const finiteDelta=(ref,work)=>Number.isFinite(ref)&&Number.isFinite(work)?work-ref:null;
  const byName=(a,b)=>a[1].localeCompare(b[1],'da');
  const optionRows=(values,label)=>[...new Set(values)].map(value=>[value,label(value)]).sort(byName);
  const role=(row)=>row.role||'ukendt';
  const populationLabels={player:'Spiller',team:'Hold ved prognosen',position:'Position',role:'Rolle ved prognosen'};

  function populationControls(data,rows,params) {
    return {
      player:options(Object.entries(data.players).map(([id,p])=>[id,p.name]).sort(byName),params.get('player'),'Alle spillere'),
      team:options(optionRows(rows.map(r=>r.team),id=>team(id)?.name||String(id)),params.get('team'),'Alle hold'),
      position:options(optionRows(rows.map(r=>r.position),id=>archive.positions[id]||String(id)),params.get('position'),'Alle positioner'),
      role:options(optionRows(rows.map(role),id=>id==='ukendt'?'Ukendt rolle':id),params.get('role'),'Alle roller'),
    };
  }
  function inPopulation(row,filters) {
    return Object.keys(populationLabels).every(key=>!filters[key]||
      filters[key]===String(key==='player'?row.id:key==='role'?role(row):row[key]));
  }

  function same(a,b) {
    if(a===b) return true;
    if(!a||!b||typeof a!=='object'||typeof b!=='object') return false;
    const keys=Object.keys(a);
    return keys.length===Object.keys(b).length&&keys.every(key=>Object.hasOwn(b,key)&&same(a[key],b[key]));
  }
  function carry(url) {
    const active=new URLSearchParams(location.search).get('ws');
    if(active && active.length<=700 && !url.searchParams.has('ws')) url.searchParams.set('ws',active);
    if(url.searchParams.get('ws')==='') url.searchParams.delete('ws');
    return url;
  }
  function reference() {return archive.workspace?.reference;}
  function request(fixture,intervention) {
    const ref=reference();
    return {schema:requestSchema,reference:ref.id,origin:ref.origin,fixture_uuid:fixture,intervention};
  }
  function selected(params) {
    try {
      const raw=params.get('ws');
      if(!raw) return {spec:null};
      if(raw.length>700) throw new Error();
      const spec=JSON.parse(raw), change=spec.intervention;
      if(!reference()||!fixtureByUuid.has(spec.fixture_uuid)||!change||!Object.hasOwn(names,change.kind)) throw new Error();
      let checked;
      if(change.kind==='mm'||change.kind==='mm-pm') {
        const p=archive.players.find(row=>row.uuid===change.player_uuid);
        if(!p||p.position===1||!p.fixtures.includes(spec.fixture_uuid)||!Number.isFinite(change.start_minutes_mean)||
          change.start_minutes_mean<1||change.start_minutes_mean>90) throw new Error();
        checked={kind:change.kind,player_uuid:p.uuid,start_minutes_mean:change.start_minutes_mean};
        if(change.kind==='mm-pm'){
          if(change.appearance_bonus!==1)throw new Error();
          checked.appearance_bonus=1;
        }
      }
      if(change.kind==='pm'&&change.appearance_bonus===1) checked={kind:'pm',appearance_bonus:1};
      if(change.kind==='ts'&&change.rho===.9) checked={kind:'ts',rho:.9};
      if(!checked||!same(spec,request(spec.fixture_uuid,checked))) throw new Error();
      return {spec:request(spec.fixture_uuid,checked)};
    } catch {return {spec:null,error:'Arbejdskonfigurationen er ugyldig for denne reference.'};}
  }
  function changeLabel(change) {
    if(!change) return 'Referencekonfiguration';
    if(change.kind==='mm') return 'MM · '+number.format(change.start_minutes_mean)+' fysiske minutter';
    if(change.kind==='pm') return 'PM · +1 ved fremmøde';
    if(change.kind==='mm-pm') return 'MM + PM · '+number.format(change.start_minutes_mean)+' min. og +1 ved fremmøde';
    return 'TS · ρ = '+number.format(change.rho);
  }
  function workspaceLink(label,spec,extra={},style='button') {
    return goLink(label,'workspace',{ws:spec?JSON.stringify(spec):'',...extra},style);
  }
  function showContext(params) {
    const box=$('model-context');
    box.hidden=!reference();
    if(!reference()) return;
    const ref=reference();
    const refLink=workspaceLink('Reference · '+short(ref.id),null,{},'');
    refLink.dataset.model='reference';
    const working=el('span'); working.dataset.model='working'; working.setAttribute('role','status');
    const {spec,error}=selected(params);
    box.className='model-context';
    box.replaceChildren(refLink,working,el('span','GW'+ref.gws[0]+'–'+ref.gws.at(-1)+' · cutoff '+date(ref.cutoff)));
    working.textContent=error||'Working Model · '+changeLabel(spec?.intervention);
    if(spec) resolution(spec).then(({run})=>{
      working.textContent=changeLabel(spec.intervention)+(run?' · '+short(run.id):' · Afventer beregning');
    }).catch(()=>{working.textContent='Working Model · resultat utilgængeligt';});
  }
  async function resolution(spec) {
    const index=await part(archive.workspace.index);
    if(!same(index.reference,reference())) throw new Error('Publicerede kørslers reference afviger.');
    const base=index.examples.find(row=>row.request.intervention.kind==='reference');
    const original=await part(base.file);
    const bundled=spec&&index.examples.find(row=>same(row.request,spec));
    const imported=spec&&signedRuns.get(JSON.stringify(spec));
    const run=imported||(bundled?await part(bundled.file):null);
    if(original.id!==base.run||run&&(!same(run.request,spec)||bundled&&!imported&&run.id!==bundled.run))
      throw new Error('Beregningsresultatet har en anden konfiguration.');
    return {index,original,run,receipt:imported?null:bundled,imported:Boolean(imported)};
  }
  function updatedSpec(kind,fixture,index,previous) {
    if(kind==='reference') return null;
    const sample=index.examples.find(row=>row.request.intervention.kind===(kind==='mm-pm'?'mm':kind)).request;
    if(kind==='ts') return request(sample.fixture_uuid,sample.intervention);
    if(kind==='pm') return request(fixture,sample.intervention);
    const roster=archive.players.filter(p=>p.position!==1&&p.fixtures.includes(fixture));
    const chosen=roster.find(p=>p.uuid===previous?.player_uuid)||roster.find(p=>p.uuid===sample.intervention.player_uuid)||roster[0];
    return request(fixture,{kind,player_uuid:chosen.uuid,start_minutes_mean:previous?.start_minutes_mean??sample.intervention.start_minutes_mean,
      ...(kind==='mm-pm'?{appearance_bonus:1}:{})});
  }
  function apply(spec,extra={}) {navigate(address('workspace',{ws:spec?JSON.stringify(spec):'',...extra}));}
  function download(spec,filename='model-lab-request.json') {
    const object=URL.createObjectURL(new Blob([JSON.stringify(spec,null,2)+'\n'],{type:'application/json'}));
    const anchor=link('Hent',object);
    anchor.download=filename;
    anchor.click();
    setTimeout(()=>URL.revokeObjectURL(object),1000);
  }
  function fileInput(accept) {const input=el('input'); input.type='file'; input.accept=accept; return input;}
  function binary(value) {return Uint8Array.from(atob(value),(ch)=>ch.charCodeAt(0));}
  async function signingKey(encoded) {
    const spki=binary(encoded);
    const key=await crypto.subtle.importKey('spki',spki,{name:'Ed25519'},false,['verify']);
    return {key,encoded,sha:digestText(await crypto.subtle.digest('SHA-256',spki))};
  }
  async function verifyEnvelope(envelope,signer) {
    if(envelope.schema!=='fpl.model-lab.workspace-signed/1.0'||envelope.key_sha256!==signer.sha)
      throw new Error('Signeringsnøglen matcher ikke resultatet.');
    const bytes=binary(envelope.payload);
    if(!await crypto.subtle.verify('Ed25519',signer.key,binary(envelope.signature),bytes))
      throw new Error('Signaturen kunne ikke verificeres.');
    return JSON.parse(new TextDecoder().decode(bytes));
  }
  async function restoreSigned({envelope,publicKey}) {
    return verifyEnvelope(envelope,await signingKey(publicKey));
  }
  function signedFiles(accept,limit=4_000_000) {
    const keyFile=fileInput('.pem'), resultFile=fileInput('.json');
    const message=el('p',trustedKey?'Betroet nøgle: '+trustedKey.sha:'', 'workbench-status');
    message.setAttribute('role','status');
    keyFile.addEventListener('change',async()=>{
      try {
        const file=keyFile.files[0];
        if(!file||file.size>512) throw new Error('Vælg en Ed25519 public key i PEM-format.');
        const match=(await file.text()).trim().match(/^-----BEGIN PUBLIC KEY-----\s+([A-Za-z0-9+/=\s]+)-----END PUBLIC KEY-----$/);
        if(!match) throw new Error('Vælg en Ed25519 public key i PEM-format.');
        trustedKey=await signingKey(match[1].replace(/\s/g,''));
        message.textContent='Betroet nøgle: '+trustedKey.sha;
      } catch(error) {trustedKey=null;message.textContent=error.message;}
    });
    resultFile.addEventListener('change',async()=>{
      try {
        const file=resultFile.files[0], signer=trustedKey;
        if(!signer) throw new Error('Vælg først din lokale offentlige signeringsnøgle.');
        if(!file||file.size>limit) throw new Error('Vælg et signeret Model Lab-resultat under '+(limit/1_000_000)+' MB.');
        const envelope=JSON.parse(await file.text());
        const data=await verifyEnvelope(envelope,signer);
        if(trustedKey!==signer) throw new Error('Vælg den offentlige nøgle igen.');
        await accept(data,{envelope,publicKey:signer.encoded});
      } catch(error) {message.textContent=error.message;}
    });
    return add(el('div'),add(el('div',undefined,'workbench'),labelInput('Offentlig Ed25519-nøgle',keyFile),
      labelInput('Signeret beregningsresultat',resultFile)),message);
  }
  function offlinePanel(spec,original) {
    function accept(run,receipt,job) {
        if(run.schema!==runSchema||run.class!=='hypothetical'||!same(run.request,spec)||
            ![original.runtime,archive.builder?.workspace_runtime].includes(run.runtime)||!run.runtime||
            !/^[a-f0-9]{64}$/.test(run.id)||run.plan.manager!==original.plan.manager||run.clock!==original.clock||
            !same(run.plan.horizon,reference().gws)||run.fixture.uuid!==spec.fixture_uuid||
            run.fixture.draws!==origin().scenario.draws||run.proof.recommendation_sha256!==run.artifacts['b.ts.plan@1.0.0']||
            !same(selected(new URLSearchParams(location.search)).spec,spec))
          throw new Error('Resultatet matcher ikke den viste konfiguration og låste runtime.');
        signedRuns.set(JSON.stringify(spec),run);
        window.FormulaWorkspace?.capture(job,run);
        render();
    }
    const files=signedFiles(accept);
    const compute=LabRunner.controls('workspace',()=>spec,accept);
    const source=link('Opsætning og beregningskommando',repository+'/blob/'+library.site_source+'/docs/model-lab/WORKSPACE.md');
    return add(el('div'),compute,details('Lokal beregning og signeret import',
      el('p','Hent anmodningen, kør den isolerede Python-runtime og vælg derefter resultatet samt den offentlige nøgle fra din egen kørsel. Importen læses i browseren og gælder i den åbne fane.'),
      add(el('div',undefined,'actions workbench-actions'),button('Hent beregningsanmodning',()=>download(spec)),source),
      files));
  }
  function editor(result,params,spec) {
    const {index,original,run,imported}=result;
    const kind=spec?.intervention.kind||'reference';
    const fixture=spec?.fixture_uuid||fixtureByUuid.get(params.get('fixture'))?.uuid||original.fixture.uuid;
    const modelField=options([['reference','Referencekonfiguration'],...Object.entries(names)],kind);
    const inputs=[labelInput('Godkendt ændring',modelField)];
    const status=run?(imported?'Importeret, signaturverificeret beregning':'Publiceret, faktisk genberegning'):
      spec?(window.FormulaWorkspace&&LabRunner.hosted?'Afventer signeret beregning. Graferne viser den frosne reference.':
        'Afventer lokal beregning for denne version. Graferne viser den frosne reference.'):'Frosset reference · TS v3, ρ = 0,60';
    const state=el('p',status);
    state.id='workspace-run-status';state.setAttribute('role','status');
    const update=(next,extra)=>apply(next,{...extra,player:params.get('player'),value:params.get('value')});
    modelField.addEventListener('change',()=>update(updatedSpec(modelField.value,fixture,index),{fixture}));
    if(['mm','pm','mm-pm'].includes(kind)) {
      const matchField=options(archive.fixtures.map(row=>[row.uuid,`GW${row.gw} · ${matchName(row,true)}`]),fixture);
      matchField.addEventListener('change',()=>update(updatedSpec(kind,matchField.value,index,spec.intervention)));
      inputs.push(labelInput('Kamp for ændring',matchField));
    }
    if(kind==='mm'||kind==='mm-pm') {
      const roster=archive.players.filter(p=>p.position!==1&&p.fixtures.includes(fixture)).map(p=>[p.uuid,p.name]).sort(byName);
      const playerField=options(roster,spec.intervention.player_uuid);
      const duration=el('input'); duration.type='number'; duration.min='1'; duration.max='90'; duration.step='any'; duration.required=true;
      duration.value=spec.intervention.start_minutes_mean;
      const commit=()=>{
        if(!duration.reportValidity()) return;
        const change={kind,player_uuid:playerField.value,start_minutes_mean:duration.valueAsNumber,
          ...(kind==='mm-pm'?{appearance_bonus:1}:{})};
        if(!same(change,spec.intervention)) apply(request(fixture,change),{value:params.get('value')});
      };
      playerField.addEventListener('change',commit);
      duration.addEventListener('change',commit);
      duration.addEventListener('input',()=>{
        state.textContent=duration.valueAsNumber===spec.intervention.start_minutes_mean?status:
          'Varigheden redigeres. Tryk Enter for at opdatere. '+(run?'De viste resultater tilhører kørsel '+short(run.id)+'.':'Graferne viser referencen.');
      });
      duration.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();duration.blur();}});
      inputs.push(labelInput('Spiller for ændring',playerField),labelInput('Startvarighed i fysiske minutter',duration));
    }
    if(kind==='pm'||kind==='ts') {
      const choices=kind==='pm'?[[1,'+1 ved spilletid'],[0,'0 · officiel regel']]:[[.9,'0,90 · TS v4.1'],[.6,'0,60 · TS v3']];
      const control=options(choices,choices[0][0]);
      control.addEventListener('change',()=>update(null,{fixture}));
      inputs.push(labelInput(kind==='pm'?'Ekstra point':'ρ i objektiv og beam-rangering',control));
    }
    const examples=add(el('div',undefined,'actions workbench-actions'),...index.examples.filter(row=>row.request.intervention.kind!=='reference').map(row=>
      workspaceLink(changeLabel(row.request.intervention),row.request)));
    const definition=index.capabilities[kind]?.definition;
    const inspector=definition?defLink(definition,'Matematisk definition og kildespor'):null;
    return panel('Working Model',add(el('div',undefined,'workbench'),...inputs),state,
      add(el('div',undefined,'actions workbench-actions'),inspector,spec?workspaceLink('Gendan reference',null):null),
      details('Vælg en udført genberegning',examples),spec?offlinePanel(spec,original):null);
  }
  function series(ref,work) {
    return [{name:'Reference',role:'reference',values:ref},work?{name:'Working Model',role:'working',values:work}:null].filter(Boolean);
  }
  function numberWithUnit(value,field,delta=false) {
    if(!Number.isFinite(value)) return '–';
    const prefix=delta&&value>0?'+':'';
    if(field==='play') return prefix+(delta?number.format(value*100)+' pp':percent.format(value));
    return prefix+number.format(value);
  }
  function projection(run,match,profile,p) {
    if(!run) return null;
    if(match.uuid!==run.fixture.uuid||!run.fixture.rows.length) return {};
    const row=run.fixture.rows.find(item=>item.id===p.id);
    if(!row||row.uuid!==p.uuid) throw new Error('Spilleridentitet i genberegningen afviger.');
    return row;
  }
  function projectedValue(key,profile,change) {
    if(!change) return null;
    const f=fields[key];
    if(key==='sampled'&&change.minutes) return mean(change.minutes);
    return change[key]??f.project(profile);
  }
  function playerComparison(p,weeks,run,field) {
    const f=fields[field], step=weeks.map(({match,profile})=>projection(run,match,profile,p));
    const ref=weeks.map(({profile})=>f.project(profile)), work=run?weeks.map(({profile},i)=>projectedValue(field,profile,step[i])):null;
    const gw=weeks.map(({match})=>'GW'+match.gw), delta=work?.map((value,i)=>finiteDelta(ref[i],value));
    const values=table(['GW','Reference','Working Model','Ændring'],weeks.map(({match},i)=>[matchLink(match,true),
      linkValue(ref[i],f.group,f.field,{player:p.id,match:match.id}),numberWithUnit(work?.[i],field),
      numberWithUnit(delta?.[i],field,true)]),'Prognosesammenligning');
    const side=add(el('div',undefined,'grid'),P.line(f.name,series(ref,work),gw,'Samme spiller, kampakse og cutoff.','GW',f.unit),
      delta?P.line('Ændring fra reference',[{name:'Working Model − reference',role:'delta',values:field==='play'?delta.map(v=>v*100):delta}],gw,
        'Numerisk forskel mellem de to prognoser.','GW',field==='play'?'Procentpoint':f.unit):null);
    return [side,values];
  }
  function marginalComparison(p,fixture,profile,run) {
    const change=projection(run,fixture,profile,p);
    const show=(key,label,unit)=>{
      const ref=P.frequencies(profile[key]), work=change?P.frequencies(change[key]??profile[key]):null;
      const masses=new Map(ref), other=new Map(work||[]);
      const bins=[...new Set([...masses.keys(),...other.keys()])].sort((a,b)=>a-b);
      return add(el('div'),P.distribution(label,series(ref,work),'Empiriske andele fra '+profile[key].length+' scenarier pr. model.',unit),
        details('Andele og ændringer pr. værdi',table([unit,'Reference','Working Model','Ændring'],bins.map(value=>[
          value,percent.format(masses.get(value)??0),work?percent.format(other.get(value)??0):'–',
          work?numberWithUnit((other.get(value)??0)-(masses.get(value)??0),'play',true):'–']),label)));
    };
    return panel('Scenariefordelinger · '+matchName(fixture,true),
      el('p','Fordelingerne sammenlignes på samme akse. Ændringerne gælder andelene i hver gruppe af værdier.'),
      add(el('div',undefined,'grid'),show('minutes','Fysiske minuttræk','Minutter'),show('points','FPL-pointtræk','FPL-point')));
  }
  function affectedPanel(run,pack) {
    if(!run?.fixture.rows.length) return null;
    const byId=new Map(pack.players.map(row=>[row.id,row]));
    const result=new Map(run.fixture.rows.map(row=>[row.id,row]));
    if(result.size!==run.fixture.rows.length||result.size!==byId.size) throw new Error('Trupaksen er ikke entydig.');
    const keys=run.fixture.affected;
    const rows=keys.map(id=>{
      const p=player(id), profile=byId.get(id), changed=projection(run,pack.fixture,profile,p);
      const deltaX=(key)=>numberWithUnit(finiteDelta(fields[key].project(profile),projectedValue(key,profile,changed)),key,true);
      return [playerLink(id),team(p.team).name,archive.positions[p.position],profile.assignment.primary_role||'Ukendt',deltaX('xmin'),deltaX('xp'),deltaX('play')];
    });
    return panel('Konsekvenser for kampens spillere',el('p',keys.length+' af '+result.size+' spillere med ændrede scenarier eller forventninger.'),
      details('Se alle berørte spillere',table(['Spiller','Hold','Position','Rolle i reference','Δ xM','Δ xP','Δ spilletid'],rows,'Alle berørte spillere')));
  }
  function planPanel(original,run,{builder=false}={}) {
    const a=original.plan,b=run?.plan;
    if(b&&(a.manager!==b.manager||!same(a.horizon,b.horizon))) throw new Error('TS-planerne har forskelligt startpunkt.');
    const armNames=b?['Reference','Working Model']:['Reference'];
    const net=(arm)=>arm.path.map(row=>row.projected_manager_score-row.official_hit_points);
    const chart=P.line('Forventede nettopoint pr. GW',series(net(a),b?net(b):null),a.horizon.map(gw=>'GW'+gw),
      'Forventet holdscore efter de uvejede hitpoint i hver plans egne transfers.','GW','FPL-point');
    const transfers=(ids)=>ids.map(id=>player(id)?.name||id).join(', ')||'Rul';
    const teams=[a,b].filter(Boolean);
    const rows=a.horizon.flatMap((gw,i)=>teams.map((arm,j)=>{
      const result=arm.path[i];
      return [gw,armNames[j],transfers(result.incoming),transfers(result.outgoing),number.format(result.projected_manager_score),
        result.official_hit_points,...(builder?[(j?run:original).uncertainty_penalties[i]]:[]),
        number.format(result.bank_after/10),result.free_transfers_after];
    }));
    return panel('Konsekvens for TS · seks-GW-plan',el('p','Chipfri beregning fra samme syntetiske hold og samme priser. Planen viser forslag og forventede point.'),chart,
      b&&same(a.path,b.path)?el('p','De to kørsler giver samme seks-GW-sti og samme forventede holdscore i hver GW.'):null,
      readout(teams.map((arm,i)=>[armNames[i]+(builder?' · Egen målfunktionsværdi':' · Planværdi (ρ = '+number.format(arm.weights[1])+')'),
        number.format(arm.objective)])),
      builder?el('p','Målfunktionsværdier bruger modellernes egne vægte. Tabellen viser forventede point og transferbeslutninger for hver GW. Historiske FPL-point er ikke afregnet.'):null,
      table(['GW','Model','Køb','Salg','xP før hits','Hitpoint',...(builder?['Hitbuffer']:[]),'Bank (£m)','FT efter'],rows,'Seks-GW-plan'),
      details('Startopstilling, kaptajn og bænk i første GW',table(['Model','Spiller','Rolle'],teams.flatMap((arm,i)=>arm.lineup.map(row=>[
        armNames[i],playerLink(row.id),row.role==='C'?'Kaptajn':row.role==='VC'?'Vicekaptajn':row.role])),'Holdets startopstilling')),
      defLink('ts.projected_manager_score','Definition af holdets forventede point'));
  }
  function receiptPanel(original,run,receipt,imported) {
    const stageRows=Object.entries(stageNames).map(([id,label])=>[
      label,el('code',original.artifacts[id]),run?el('code',run.artifacts[id]):'–',
      run?(run.artifacts[id]===original.artifacts[id]?'Identisk output':receipt?.reused[id]?'Genbrugt inputtrin':'Andet output'):'–']);
    const hashes=run&&run.fixture.uuid===original.fixture.uuid?table(['Kontrol i kampen','Reference og Working Model'],
      [['Fysiske tidslinjer','timeline'],['Simulerede kamphændelser','events'],['BPS og bonus','bonus_bps']].map(([label,key])=>[
        label,original.fixture[key]===run.fixture[key]?'Identisk kontrolsum':'Ændret kontrolsum']),'Fælles scenariekontroller'):null;
    return panel('Beregningsspor',details('Kvitteringer, kodeversioner og identiteter',
      readout([['Reference',el('code',reference().id)],['Oprindelig prognose',el('code',reference().origin)],
        ['Working Model',run?el('code',run.id):'Afventer beregning'],['Version i denne visning',imported?'Lokal signeret kørsel':'Publiceret arkiv'],
        ['Syntetisk managerstate',el('code',original.plan.manager)],['Scenarieprofil',reference().rng],
        ['MM/PM-commit',el('code',reference().mm_pm_source)],['TS-commit',el('code',reference().manager_source)]]),
      hashes,table(['Stadie','Referenceartefakt','Working Model','Status'],stageRows,'Artefakter for genberegningen'),
      el('small','Genberegnede spillerfelter dækker fysiske minutter, spilletid og point. Detaljer om hændelser og pointkomponenter kan læses for den originale prognose.'),
      goLink('Referencearkiv','data',{id:'forecast'})));
  }
  function previewPanel() {
    const range=el('input'); range.type='number'; range.min='0'; range.max='1'; range.step='.01'; range.value='.9'; range.required=true;
    const target=el('div');
    const update=()=>{
      const rho=range.valueAsNumber;
      if(!range.checkValidity()) {target.replaceChildren(notice('Vælg ρ mellem 0 og 1.'));return;}
      const weights=(value)=>reference().gws.map((_,k)=>value**k);
      target.replaceChildren(P.line('Vægte ρᵏ',[
        {name:'Reference · 0,60',role:'reference',values:weights(.6)},
        {name:'Forhåndsvisning · '+number.format(rho),role:'working',values:weights(rho)}],
      reference().gws.map((_,k)=>String(k)),'Ren vægtfunktion. Beregningen omfatter ingen transfers eller prognoser.','Ugeoffset','Vægt'));
    };
    range.addEventListener('input',update);update();
    return panel('Matematisk forhåndsvisning',details('Undersøg tidsvægten ρᵏ',
      add(el('div',undefined,'workbench'),labelInput('ρ til forhåndsvisning',range),defLink('ts.weights_v41','Åbn vægtens definition')),target));
  }
  async function view(out,params,{embedded=false}={}) {
    if(!embedded) out.append(heading('Model Workspace','Frosset reference og kontrollerede genberegninger af MM, PM og TS.',
      add(el('div',undefined,'actions'),goLink('Historisk evaluering','evaluation',{},'button'),
        archive.builder?goLink('Mathematical Builder','builder',{},'button'):null)));
    if(!reference()) {out.append(notice('Model Workspace er ikke tilgængelig i denne publicering.'));return;}
    let {spec,error}=selected(params);
    if(!spec&&!error&&Object.hasOwn(names,params.get('intervention'))) {
      const index=await part(archive.workspace.index);
      spec=index.examples.find(row=>row.request.intervention.kind===params.get('intervention')).request;
      if(!out.isConnected) return;
      const url=new URL(location.href);
      url.searchParams.delete('intervention');url.searchParams.set('ws',JSON.stringify(spec));
      history.replaceState(history.state,'',url);render();return;
    }
    const result=await resolution(spec);
    const {run,original}=result;
    if(error) out.append(notice(error));
    out.append(editor(result,params,spec));
    const fixture=fixtureByUuid.get(spec?.fixture_uuid)||fixtureByUuid.get(params.get('fixture'))||fixtureByUuid.get(original.fixture.uuid);
    const pack=await part(`matches/${fixture.id}.json`);
    const current=player(params.get('player'))||archive.players.find(p=>p.uuid===spec?.intervention.player_uuid)||player(pack.players.find(p=>p.weekly.xpts>0).id);
    const field=Object.hasOwn(fields,params.get('value'))?params.get('value'):'xp';
    const playersField=options(archive.players.map(p=>[p.id,p.name]).sort(byName),current.id);
    const valueField=options(Object.entries(fields).map(([key,f])=>[key,f.name]),field);
    const filters=()=>{
      const url=new URL(location.href);
      url.searchParams.set('player',playersField.value);url.searchParams.set('value',valueField.value);
      history.replaceState(history.state,'',url);render();
    };
    playersField.addEventListener('change',filters);valueField.addEventListener('change',filters);
    const weeks=await playerWeeks(current), where=weeks.find(row=>row.match.uuid===fixture.uuid);
    const graph=panel('Prognosesammenligning · '+current.name,
      add(el('div',undefined,'workbench'),labelInput('Spiller i sammenligning',playersField),labelInput('Prognoseværdi',valueField)),
      ...playerComparison(current,weeks,run,field),add(el('div',undefined,'actions workbench-actions'),playerLink(current.id),
        matchLink(fixture),goLink('Historisk evaluering af spilleren','evaluation',{player:current.id})));
    out.append(add(el('div',undefined,'workspace-results'),graph,where?marginalComparison(current,where.match,where.profile,run):null,
      affectedPanel(run,pack),planPanel(original,run),receiptPanel(original,run,result.receipt,result.imported),previewPanel()));
  }
  function scoreMean(rows,key) {
    const value=mean(rows.map(row=>row[key==='rmse'?'mse':key]));
    return key==='rmse'&&value!==null?Math.sqrt(value):value;
  }
  function scoreCard(label,value,key) {
    const element=el('div',undefined,'kpi');
    element.dataset.metric=key;
    if(value!==null) element.dataset.value=value;
    return add(element,el('strong',value===null?'–':number.format(value)),el('span',label));
  }
  function historyLink(row,history) {
    const p=player(row.id), label=history.players[row.id].name;
    return p?.uuid===row.uuid?goLink(label,'players',{id:row.id}):label;
  }
  function comparisonLabels(data) {
    return data.analysis?['B · styrke 0,50','B · styrke '+strengthLabel(data.analysis.configuration.strength)]:
      ['B · fælles rolletildeling','B · uden fælles rolletildeling'];
  }
  const strengthLabel=value=>value.toLocaleString('da-DK',{minimumFractionDigits:2,maximumFractionDigits:16});
  function replayProvenance(source,labels) {
    const receipt=source.receipt;
    const arms=source.candidate_receipt?[receipt.arms.reference,source.candidate_receipt]:
      [receipt.arms.reference,receipt.arms['no-joint-roles']];
    return details('GW'+source.gw+' · '+short(receipt.id),readout([
      ['Reference-kernel',el('code',receipt.runtime.model)],['Oktober-runtime',el('code',receipt.runtime.commit)],
      ['Fælles input',el('code',source.inputs)],['Fælles kohorte',el('code',source.cohort)],
      ['Forecast-cutoff',date(source.cutoff)],['Udfaldsrevision',el('code',source.label_revision)]]),
    table(['Model','Konfiguration','Forecast','400 træk pr. spiller–kamp'],arms.map((arm,i)=>[
      labels[i],el('code',arm.configuration_sha256),el('code',arm.forecast_sha256),el('code',arm.scenario_sha256)]),
    'Genberegningens checksums'));
  }
  function historicalView(data) {
    const paired=data.class==='retrospective_replay';
    return details(paired?'Genberegninger, endelige udfald og scorerversion':'Originale prognoser, endelige udfald og scorerversion',
      paired?add(el('div'),...data.sources.map(s=>replayProvenance(s,comparisonLabels(data)))):
        table(['GW','Forecast-cutoff','Deadline','Prognose'],data.sources.map(source=>[
          source.gw,date(source.cutoff),date(source.deadline),link(short(source.forecast),repository+'/tree/'+source.commit+'/app/mm-preview/current')]),'Originale prognoseversioner'),
      readout([['Udfald hentet',date(data.label_observed_at)],['Udfaldsrevision',el('code',data.label_revision)],
        ['Scorer',link(short(data.evaluator),repository+'/blob/'+data.evaluator+'/research/mm_pm_live/metrics.py')],
        ['Log-loss · afgrænsning',data.log_loss_epsilon],['Roundoff',data.roundoff.normalized+' værdier · maks. '+data.roundoff.max_correction.toExponential(3)],
        ['Ekskluderet i datakilden',Object.values(data.exclusions).reduce((a,b)=>a+b,0)]]),
      link('Ugentlig rapports kilde',repository+'/blob/'+data.review+'/app/mm-preview/weekly-review/report.json'));
  }
  function coveragePanel(coverage) {
    const rows=coverage.origins.flatMap(origin=>origin.targets.map(target=>[
      origin.class==='original_as_issued'?'Original':'Retrospektiv',origin.gw,target.target_gw,
      target.player_rows==null?'–':target.player_rows+' / '+target.players,
      target.forecast_fixtures==null?'–':target.forecast_fixtures+' / '+target.fixtures,
      target.price_matches+' / '+target.players,target.roster_matches+' / '+target.players,target.draws??'–',
      target.target_gw!==origin.gw?'–':origin.matched||'Afventer udfald',date(origin.cutoff)]));
    const legacy=coverage.legacy_2025_26;
    return panel('Arkivdækning og seks-GW TS',
      el('p','Originalerne har afstemte trupper, priser og kampe for seks uger fra hver vist origin. Historisk afregning af en rullende TS-strategi kræver sammenhængende armtilstande, tidligere beslutninger og endelige udfald.'),
      details('Dækning pr. origin og mål-GW',table(['Kilde','Origin','Mål-GW','Spillere med forecast','Kampe med forecast','Priser','Trup','Træk','Evaluerede rækker','Cutoff'],rows,'Arkivets origin–mål-GW-matrix')),
      el('p','Den retrospektive genberegning dækker origin-GW. GW'+coverage.warmup_gws[0]+'–'+coverage.warmup_gws.at(-1)+' afventer en valideret sæsonstart for målmandsmodellen.'),
      el('p','Det særskilte 2025/26-v4-arkiv har '+legacy.present_origin_target_cells+' af '+legacy.required_origin_target_cells+' nødvendige origin–mål-GW-par.'),
      link('Kilder og TS-blokeringer',repository+'/blob/'+library.site_source+'/docs/model-lab/HISTORICAL_ENGINE.md'));
  }
  function historicalImport(out,published) {
    const files=signedFiles(data=>{
      const origins=new Set(data.sources?.map(s=>s.origin));
      const sources=published.sources.filter(source=>origins.has(source.origin));
      if(data.schema!==published.schema||data.class!==published.class||data.season!==published.season||
          data.label_revision!==published.label_revision||!same(data.row_fields,published.row_fields)||
          !same(data.targets,published.targets)||!sources.length||!same(data.sources,sources)||
          !same(data.rows,published.rows.filter(row=>origins.has(row[published.row_fields.indexOf('origin')])))) {
        throw new Error('Resultatet kan ikke afstemmes til de publicerede replaykvitteringer og scorerækker.');
      }
      if(!out.isConnected) return;
      signedHistory={...published,sources,rows:data.rows};
      const url=new URL(location.href);
      url.searchParams.set('dataset','local');
      for(const field of ['from','to','historical_origin']) url.searchParams.delete(field);
      navigate(url.href);
    },8_000_000);
    return details('Importér lokalt reproduceret replay',el('p',
      'Vælg en lokal signeret gentagelse af de publicerede GW6–8-kørsler. Browseren afstemmer udfald og scorerækker til den publicerede kvittering.'),files);
  }
  function validateRoleScores(data,published) {
    const request=data.analysis, config=request?.configuration;
    const strength=config?.strength;
    const checksum=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
    const fields=['schema','class','split','season','review','report_sha256','label_revision','label_observed_at',
      'evaluator','log_loss_epsilon','roundoff_tolerance','row_fields','targets','metrics'];
    const originIds=new Set(request?.origins?.map(s=>s.id));
    const available=published.sources.filter(source=>originIds.has(source.origin));
    const expectedOrigins=available.map(s=>({gw:s.gw,id:s.origin}));
    if(fields.some(key=>!same(data[key],published[key]))||request?.schema!=='fpl.model-lab.role-strength-request/1.0'||
      !Number.isFinite(strength)||strength<0||strength>1||config.joint_role_assignment!==true||
      config.operator!==published.analysis.configuration.operator||!available.length||!same(request.origins,expectedOrigins)||
      !Array.isArray(data.sources)||data.sources.length!==available.length)
      throw new Error('Rollekørslen bruger et andet inputsæt, en anden scorer eller en ukendt operator.');
    const originIndex=published.row_fields.indexOf('origin');
    const reference=published.rows.filter(row=>originIds.has(row[originIndex]));
    const goodNumber=(got,want)=>Number.isFinite(got)&&Math.abs(got-want)<=1e-12+Math.abs(want)*1e-14;
    const compatible=(prediction,prior)=>{
      if(prior===null) return prediction===null;
      if(!prediction||!same(Object.keys(prediction).sort(),Object.keys(data.targets).sort())) return false;
      return Object.entries(data.targets).every(([target,descriptor])=>{
        const row=prediction[target];
        if(!row||row.y!==prior[target].y||!Number.isFinite(row.p)) return false;
        const {p,y}=row, residual=p-y, epsilon=data.log_loss_epsilon;
        if(descriptor.kind==='binary') {
          const q=Math.min(1-epsilon,Math.max(epsilon,p));
          return p>=0&&p<=1&&row.bin===Math.min(9,Math.floor(p*10))&&goodNumber(row.brier,residual**2)&&
            goodNumber(row.log_loss,-(y*Math.log(q)+(1-y)*Math.log1p(-q)));
        }
        return (target!=='minutes'||p>=0&&p<=90)&&goodNumber(row.mae,Math.abs(residual))&&
          goodNumber(row.bias,residual)&&goodNumber(row.mse,residual**2);
      });
    };
    if(available.some(({candidate_receipt:anchor,...base},i)=>{
      const {candidate_receipt:receipt,...provided}=data.sources[i]||{};
      return !same(provided,base)||!receipt||receipt.schema!=='fpl.model-lab.role-strength-replay/1.0'||
        !same(receipt.request,request)||!same(receipt.configuration,config)||!same(receipt.runtime,anchor.runtime)||
        !same(receipt.origin,anchor.origin)||!same(receipt.keeper_sources,anchor.keeper_sources)||
        !same(receipt.rng,anchor.rng)||receipt.draws!==anchor.draws||receipt.reference_replay!==base.receipt.id||
        !['id','forecast_sha256','audit_sha256','scenario_sha256','configuration_sha256'].every(key=>checksum(receipt[key]))||
        (strength===.5&&receipt.forecast_sha256!==base.forecast);
    })||!Array.isArray(data.rows)||reference.length!==data.rows.length||
      data.rows.some((row,i)=>!Array.isArray(row)||row.length!==published.row_fields.length||
        !same(row.slice(0,-1),reference[i].slice(0,-1))||!compatible(row.at(-1),reference[i].at(-2)))||
      data.scored!==available.reduce((total,row)=>total+row.matched,0))
      throw new Error('Kandidaten afviger fra det verificerede referencegrundlag eller de scorede udfald.');
    return {...published,...data,players:published.players};
  }
  function roleImport(out,published) {
    const files=signedFiles(data=>{
      const checked=validateRoleScores(data,published);
      if(!out.isConnected) return;
      signedRoleScores=checked;
      const url=new URL(location.href);
      url.searchParams.set('dataset','role-local');
      for(const field of ['from','to','historical_origin','role']) url.searchParams.delete(field);
      navigate(url.href);
    },8_000_000);
    return details('Importér signeret rollekørsel',el('p',
      'Browseren verificerer signaturen med din valgte nøgle og kontrollerer operatorversion, frosne referenceværdier, udfald og scoreregler.'),files);
  }
  async function evaluation(out,params) {
    out.append(heading('Historisk evaluering','Prognoser og verificerede genberegninger målt mod endelige FPL-udfald.',goLink('Model Workspace','workspace',{},'button')));
    if(!archive.workspace) {out.append(notice('Historiske scores er utilgængelige i denne publicering.'));return;}
    const current=params.get('dataset');
    const canReplay=Boolean(archive.workspace.replay);
    const hasRole=Boolean(archive.builder?.role_scores);
    const dataset=current==='role-local'&&signedRoleScores?'role-local':hasRole&&['role','role-local'].includes(current)?'role':
      current==='local'&&signedHistory?'local':canReplay&&['replay','local'].includes(current)?'replay':'original';
    const [data,coverage]=await Promise.all([
      dataset==='role-local'?signedRoleScores:dataset==='local'?signedHistory:part(
        dataset==='role'?archive.builder.role_scores:dataset==='replay'?archive.workspace.replay:archive.workspace.history),
      archive.workspace.coverage?part(archive.workspace.coverage):null]);
    if(!out.isConnected) return;
    const paired=data.class==='retrospective_replay';
    const labels=comparisonLabels(data);
    if(canReplay) {
      const originalGws=coverage?.origins.filter(row=>row.class==='original_as_issued'&&row.evaluation==='complete').map(row=>row.gw)||[];
      const range=originalGws.length?' · GW'+originalGws[0]+'–'+originalGws.at(-1):'';
      const list=[['original','Originale prognoser'+range],['replay','Retrospektiv sammenligning · GW6–8']];
      if(signedHistory) list.push(['local','Lokalt importeret gentagelse']);
      if(hasRole) list.push(['role','MM-rolletildeling · styrke 0,50 og 0,75 · GW6–8']);
      if(signedRoleScores) list.push(['role-local','Lokal MM-rolletildeling · styrke '+strengthLabel(signedRoleScores.analysis.configuration.strength)]);
      const select=options(list,dataset);
      select.addEventListener('change',()=>{
        const url=new URL(location.href);url.searchParams.set('dataset',select.value);
        for(const key of ['from','to','historical_origin','role']) url.searchParams.delete(key);
        navigate(url.href);
      });
      out.append(panel('Datagrundlag',add(el('div',undefined,'workbench'),labelInput('Prognoseserie',select)),
        el('p',paired?'Retrospektiv udviklingsdiagnostik · Fælles input og udfald · Origin-GW (lead 0)':'Originale før-deadline-prognoser · Origin-GW (lead 0)'),
        dataset==='local'?el('p','Signaturen og de publicerede replaykvitteringer er afstemt i denne fane.'):null,
        dataset==='role-local'?el('p','Lokal genberegning · Signatur, fælles reference og scorerækker verificeret i denne fane.'):null,
        data.analysis?goLink('Åbn styrkeparameteren i Mathematical Builder','builder',{slot:'role'}):null));
    }
    const rows=data.rows.map(values=>Object.fromEntries(data.row_fields.map((key,i)=>[key,values[i]])));
    const gws=data.sources.map(row=>row.gw), gwOptions=gws.map(gw=>[gw,'GW'+gw]);
    const controls={
      target:options(Object.entries(data.targets).map(([id,t])=>[id,t.label]),params.get('target')),
      metric:el('select'),
      ...populationControls(data,rows,params),
      from:options(gwOptions,params.get('from')||gws[0]),
      to:options(gwOptions,params.get('to')||gws.at(-1)),
      historical_origin:options(data.sources.map(s=>[s.origin||s.forecast,'GW'+s.gw+' · '+short(s.forecast)]),params.get('historical_origin'),'Alle origins'),
    };
    const captions={target:'Målvariabel',metric:'Målemetode',...populationLabels,
      from:'Fra gameweek',to:'Til gameweek',historical_origin:'Forecast-origin'};
    const stats=el('section');stats.id='historical-scores';
    const chart=el('div',undefined,'grid');
    const ledger=el('div');
    const title=el('h2','Scoring på valgt udsnit');
    const targetLink=el('div',undefined,'actions workbench-actions');
    const availability=el('p','', 'muted');availability.setAttribute('role','status');
    function switchMetrics(preferred) {
      const keys=data.targets[controls.target.value].kind==='binary'?['brier','log_loss']:['mae','rmse','bias'];
      controls.metric.replaceChildren(...options(keys.map(key=>[key,data.metrics[key]]),preferred).childNodes);
      controls.metric.value=keys.includes(preferred)?preferred:keys[0];
    }
    function update() {
      const filters=Object.fromEntries(Object.entries(controls).map(([key,node])=>[key,node.value]));
      const {target,metric}=filters, info=data.targets[target];
      const keys=info.kind==='binary'?['brier','log_loss']:['mae','rmse','bias'];
      const from=Number(filters.from), to=Number(filters.to);
      const originByWeek=new Map(data.sources.map(s=>[s.gw,s.origin||s.forecast]));
      const cohort=rows.filter(row=>row.gw>=from&&row.gw<=to&&(!filters.historical_origin||filters.historical_origin===(row.origin||originByWeek.get(row.gw)))&&
        inPopulation(row,filters));
      const compatible=cohort.filter(row=>row.values?.[target]&&(!paired||row.working?.[target]));
      const scores=compatible.map(row=>row.values[target]);
      const working=paired?compatible.map(row=>row.working[target]):null;
      const coverage=el('p',integer.format(scores.length)+' matchede spiller–kamp-rækker · '+
        integer.format(new Set(compatible.map(row=>row.fixture)).size)+' kampe · '+integer.format(cohort.length-scores.length)+' rækker uden match.');
      if(paired) coverage.append(' Af '+integer.format(cohort.length)+' rækker har '+
        integer.format(cohort.filter(row=>row.values?.[target]).length)+' en referencescore og '+
        integer.format(cohort.filter(row=>row.working?.[target]).length)+' en score for den alternative model.');
      coverage.id='evaluation-coverage';coverage.dataset.n=scores.length;
      title.textContent=(paired?'To B-konfigurationer':'Reference')+' · '+info.label;
      targetLink.replaceChildren(defLink(info.definition,'Matematisk definition'));
      if(['minutes','sixty','ninety'].includes(target)) targetLink.append(el('small','Forecastet bruger den fysiske minutmodel. Udfald følger FPL’s officielle minutur.'));
      const metricCell=(metric,arm,value)=>{
        const cell=el('span',value===null?'–':number.format(value));
        cell.dataset.metric=metric;cell.dataset.arm=arm;
        if(value!==null) cell.dataset.value=value;
        return cell;
      };
      const metrics=paired?table(['Score',...labels,'Forskel'],keys.map(key=>{
        const ref=scoreMean(scores,key),run=scoreMean(working,key);
        return [data.metrics[key],metricCell(key,'reference',ref),metricCell(key,'working',run),metricCell(key,'delta',finiteDelta(ref,run))];
      }),'Parrede historiske scores'):add(el('div',undefined,'kpis'),...keys.map(key=>scoreCard(data.metrics[key],scoreMean(scores,key),key)));
      stats.replaceChildren(metrics,coverage);
      chart.replaceChildren();ledger.replaceChildren();
      if(!scores.length) {
        availability.textContent=from>to?'Slutperioden skal være efter eller lig med startperioden.':'Der er ingen matchede rækker for filtrene.';
      } else {
        availability.textContent=paired?'Forskel er alternativ score minus referencescore på samme udsnit. Målingen er udviklingsdiagnostik.':
          'Grundlaget er de originale publicerede prognoser. GW12 og GW13 afventer endelige udfald i denne arkivrevision.';
        const last=gws.filter(gw=>gw>=from&&gw<=to);
        const byWeek=(key)=>last.map(gw=>scoreMean(compatible.filter(r=>r.gw===gw).map(r=>r[key][target]),metric));
        const curves=series(byWeek('values'),paired?byWeek('working'):null);
        if(paired) curves.forEach((row,i)=>{row.name=labels[i];});
        chart.append(P.line(data.metrics[metric]+' pr. GW',curves,last.map(gw=>'GW'+gw),
          'Gennemsnit på de samme spiller–kamp-rækker pr. GW.','GW','Score'));
        if(info.kind==='binary') {
          const groups=Array.from({length:10},(_,i)=>scores.filter(row=>row.bin===i));
          const other=working?Array.from({length:10},(_,i)=>working.filter(row=>row.bin===i)):null;
          chart.append(add(el('div'),P.line('Kalibrering',[
            {name:'Gennemsnitlig prognose',role:'reference',values:groups.map(group=>mean(group.map(row=>row.p)))},
            {name:'Observeret andel · reference',values:groups.map(group=>mean(group.map(row=>row.y)))},
            ...(other?[{name:'Gennemsnitlig alternativ prognose',role:'working',values:other.map(group=>mean(group.map(row=>row.p)))},
              {name:'Observeret andel · alternativ',values:other.map(group=>mean(group.map(row=>row.y)))}]:[])],groups.map((_,i)=>String(i/10)),
          'Ti lige brede sandsynlighedsintervaller. Tomme intervaller har ingen værdi.','Intervalstart','Andel'),
          details('Kalibreringstal',table(['Sandsynlighed','N','Prognose','Observeret',...(other?['N · alternativ','Prognose · alternativ','Observeret · alternativ']:[])],groups.map((group,i)=>{
            const bin=(rows)=>[rows.length,rows.length?percent.format(mean(rows.map(row=>row.p))):'–',rows.length?percent.format(mean(rows.map(row=>row.y))):'–'];
            return [number.format(i/10)+'–'+number.format((i+1)/10),...bin(group),...(other?bin(other[i]):[])];
          }),
          'Kalibrering efter sandsynlighedsinterval'))));
        }
        ledger.append(details('Prognose, udfald og score pr. række',catalogueResults(compatible,page=>
          table(['GW','Spiller','Hold','Kamp',paired?'Prognose · reference':'Prognose',...(paired?['Prognose · alternativ']:[]),
            'Udfald',data.metrics[metric],...(paired?[data.metrics[metric]+' · alternativ']:[]),'Udfaldskilde'],page.map(row=>{
            const v=row.values[target];
            const prediction=(r)=>info.kind==='binary'?percent.format(r.p):number.format(r.p);
            const loss=(r)=>number.format(metric==='rmse'?Math.sqrt(r.mse):r[metric]);
            return [row.gw,historyLink(row,data),team(row.team)?.name||row.team,row.fixture,
              prediction(v),...(paired?[prediction(row.working[target])]:[]),number.format(v.y),loss(v),
              ...(paired?[loss(row.working[target])]:[]),row.label_basis];
          }),'Detaljeret historisk scoring'),null,32)));
      }
      const url=new URL(location.href);
      for(const [key,value] of Object.entries(filters)) {
        if(value) url.searchParams.set(key,value);else url.searchParams.delete(key);
      }
      history.replaceState(history.state,'',url);
    }
    switchMetrics(params.get('metric'));
    Object.entries(controls).forEach(([key,node])=>node.addEventListener('change',()=>{
      if(key==='target') switchMetrics(controls.metric.value);
      update();
    }));
    out.append(panel('Population og mål',add(el('div',undefined,'workbench'),...Object.entries(controls).map(([key,node])=>labelInput(captions[key],node)))),
      add(el('div',undefined,'panel workspace-results'),title,targetLink,stats,availability,chart,ledger,historicalView(data)));
    if(coverage) out.append(coveragePanel(coverage));
    if(dataset==='replay') out.append(panel('Lokal reproduktion',historicalImport(out,data)));
    if(data.analysis) {
      const published=dataset==='role'?data:await part(archive.builder.role_scores);
      if(out.isConnected) out.append(panel('Lokal MM-genberegning',roleImport(out,published)));
    }
    if(controls.target.options.length) update();
  }
  async function playerPanel(p,weeks,params) {
    if(!reference()) return null;
    const {spec}=selected(params);
    const actions=add(el('div',undefined,'actions workbench-actions'),goLink('Historisk evaluering af spilleren','evaluation',{player:p.id}),
      goLink('Åbn Model Workspace','workspace',{player:p.id}));
    if(!spec) return actions;
    const {run}=await resolution(spec);
    return panel('Reference og Working Model',...playerComparison(p,weeks,run,'xp'),actions);
  }
  async function matchPanel(pack,params) {
    if(!reference()) return null;
    const {spec}=selected(params);
    const workspace=goLink('Undersøg kampen i Model Workspace','workspace',{fixture:pack.fixture.uuid});
    if(spec?.fixture_uuid===pack.fixture.uuid) {
      const {run}=await resolution(spec);
      const changes=affectedPanel(run,pack);
      if(changes) return add(changes,workspace);
    }
    return add(el('div',undefined,'actions workbench-actions'),workspace);
  }
  async function tracePanel(p,where,group,field,params) {
    const {spec}=selected(params);
    const key=Object.keys(fields).find(key=>fields[key].group===group&&fields[key].field===field);
    if(!spec||!where?.profile||!key) return null;
    const {run}=await resolution(spec);
    const before=fields[key].project(where.profile), after=projectedValue(key,where.profile,projection(run,where.match,where.profile,p));
    return panel('Kontrolleret sammenligning',readout([['Reference',numberWithUnit(before,key)],
      ['Working Model',numberWithUnit(after,key)],['Ændring',numberWithUnit(finiteDelta(before,after),key,true)]]),
      goLink('Sammenlign i Model Workspace','workspace',{player:p.id,value:key}));
  }
  function interventionLink(id) {
    if(!reference()) return null;
    const kind={'pm.mm.start_minutes_mean':'mm','pm.appearance_pts':'pm','ts.weights_v41':'ts'}[id];
    return kind?goLink('Åbn godkendt ændring i Model Workspace','workspace',{intervention:kind},'button'):null;
  }
  return {carry,showContext,selected,view,evaluation,playerPanel,matchPanel,tracePanel,interventionLink,
    signedFiles,restoreSigned,same,download,planPanel,populationControls,populationLabels,inPopulation};
})();
