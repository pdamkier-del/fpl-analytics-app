'use strict';

window.DataLaboratory=(()=>{
  const schema='fpl.model-lab.data-laboratory-record/1.0';
  const position=['','GK','DEF','MID','FWD'];
  const names={A:'Seneste kamp',B:'To kampe',C:'Eksponentiel hukommelse',D:'Kontinuert kalendertid'};
  const supplementalNames={start:'Seneste kendte startstatus',availability:'Verificeret tilgængelighed',
    role:'Seneste kendte rolle',performance:'Seneste kendte FPL-point'};
  const fields={minutes:'Spilleminutter',started:'Startstatus',position:'FPL-position',role:'Taktisk rolle',age:'Alder',
    formation:'Formation',sub_on:'Indskiftning',sub_off:'Udskiftning',availability:'Tilgængelighed',injury_duration:'Skadesvarighed',
    return_state:'Tilbagevenden',suspension:'Karantæne',club_change:'Klubskifte',registration:'Registrering',rest_days:'Hvile',
    extra_competitions:'Øvrige turneringer',international:'Landshold',manager_change:'Trænerskifte',past_performance:'Præstation'};
  let registryPromise,archivePromise,compute,certificate;
  const loaded=new Map();
  const period=new Intl.DateTimeFormat('da-DK',{timeZone:'UTC',dateStyle:'medium'});
  const stamp=t=>period.format(t);
  const unique=(rows,name)=>[...new Set(rows.map(r=>r[name]).filter(v=>v!==undefined&&v!==null&&v!==''))];
  const textDownload=(file,data)=>W.download(data,file);
  const nfmt=v=>v===null||v===undefined?'Ukendt':format(v);
  const interval=v=>v?`${nfmt(v.delta_mae)} [${nfmt(v.low)}; ${nfmt(v.high)}]`:'Utilgængeligt';
  const formulas=()=>details('Matematiske definitioner og grænsetilfælde',
    table(['Funktion','Definition','Parameter'],[
      ['MM-A','μ = m₀','Seneste kendte kamp'],
      ['MM-B','μ = α m₀ + (1 − α) m₁','α ∈ [0, 1]; med én kamp bruges m₀'],
      ['MM-C','μ = ∑ⱼ ρʲmⱼ / ∑ⱼ ρʲ','ρ ∈ [0, 1]; ρ = 0 bruger m₀, ρ = 1 bruger lige vægt'],
      ['MM-D','μ = ∑ⱼ 2⁻⁽ᵈʲ⁄ʰ⁾mⱼ / ∑ⱼ 2⁻⁽ᵈʲ⁄ʰ⁾','Halveringstid h i døgn; dⱼ er afstanden til seneste kendte kamp'],
      ['Skadesgenerator','P(skade i Δt) = 1 − exp(−λΔt)','λ er hazard pr. eksponeringstime; kamp og træning har hver sin rate']
    ],'Definitioner for Minimal MM og skadesgenerator'),
    el('p','Minutter mⱼ er hele observerede FPL-minutter i [0, 90]. For MM-D bruges seneste tidspunkt ved h = 0 og lige vægt ved h = ∞.'),
    el('p','A–D har højst én fri historikparameter hver. Kurverne viser valideringsfølsomhed med øvrige indstillinger fastholdt.'));
  async function sha(bytes){
    const hash=await crypto.subtle.digest('SHA-256',bytes);
    return [...new Uint8Array(hash)].map(b=>b.toString(16).padStart(2,'0')).join('');
  }
  async function verifiedFile(name){
    certificate??=fetchFile('publication.json');
    const entry=(await certificate).assets['data-lab/'+name];
    if(!entry)throw new Error('Data Laboratory er ikke bygget i denne publicering.');
    return fetchFile('data-lab/'+name,entry);
  }
  function registry(){return registryPromise??=verifiedFile('registry.json');}
  async function observedArchive(){
    const reg=await registry();
    const source=reg.datasets.find(d=>d.availability==='published_archive');
    const h=await part(archive.workspace.history);
    const origins=new Map(h.sources.map(r=>[r.gw,Date.parse(r.cutoff)]));
    const predictions=new Map(h.rows.map(r=>[`${r[1]}/${r[6].split('-').at(-1)}`,r.at(-1)]));
    const values=[];
    const people=archive.players.filter(p=>p.history);
    const season=h.season;
    for(let i=0;i<people.length;i+=40){
      const page=people.slice(i,i+40);
      const profiles=await Promise.all(page.map(person=>part(`players/${person.id}.json`)));
      for(const [j,profile] of profiles.entries()){
        const person=page[j];
        const roles=new Map();
        for(const row of profile.roles){
          const key=`${Date.parse(row.kickoff)}/${row.team}`;
          if(roles.has(key)) roles.set(key,null);else roles.set(key,row.values);
        }
        for(const row of profile.observations){
          if(row.season!==season||row.gw===null||row.values.minutes===null||row.values.minutes===undefined)continue;
          const kickoff=Date.parse(row.kickoff),ref=predictions.get(`${person.uuid}/${row.fixture.split('-').at(-1)}`),
            value=row.values,observedRole=roles.get(`${kickoff}/${row.team}`);
          const item={season,kind:'empirical',player:person.uuid,name:person.name,fixture:row.fixture,
            team:`${season}/${row.team}`,teamLabel:team(row.team)?.name,position:position[person.position],gw:row.gw,kickoff,
            known:Math.max(Date.parse(row.known),kickoff+MinimalMM.day),minutes:value.minutes,started:value.started??null,
            role:observedRole?.final_role??null,formation:observedRole?.formation??null,past_performance:value.total_points??null};
          if(ref&&ref.minutes.y===item.minutes&&ref.start.y===item.started) item.reference={minutes:item.minutes,expected:ref.minutes.p,
            cutoff:origins.get(row.gw),p:{start:ref.start.p,play:1-ref.zero.p,sixty:ref.sixty.p}};
          values.push(item);
        }
      }
    }
    const first=new Map();for(const row of values)first.set(row.gw,Math.min(first.get(row.gw)??Infinity,row.kickoff));
    for(const row of values)row.cutoff=origins.get(row.gw)??first.get(row.gw)-90*60000;
    MinimalMM.checkRows(values);
    if(values.length!==source.rows)throw new Error('Arkivets observerede rækkeantal afviger fra det verificerede register.');
    return {schema:MinimalMM.schema,dataset:source.id,kind:'empirical',rows:values,identity:source.source.manifest_sha256};
  }
  function request(data){
    compute??=new Worker(new URL('data-lab-worker.js?v='+buildId,base));
    const id=crypto.randomUUID();
    return new Promise((resolve,reject)=>{
      const receive=({data:response})=>{
        if(response.id!==id)return;
        compute.removeEventListener('message',receive);
        compute.removeEventListener('error',fail);
        if(response.error)reject(new Error(response.error));else resolve(response);
      };
      function fail(error){compute.removeEventListener('message',receive);reject(new Error(error.message));}
      compute.addEventListener('message',receive);compute.addEventListener('error',fail,{once:true});
      compute.postMessage({...data,id});
    });
  }
  async function importData(file,reg){
    if(file.size>35_000_000)throw new Error('Importér én komprimeret sæson på højst 35 MB.');
    const raw=await file.arrayBuffer(),identity=await sha(raw);
    const record=reg.datasets.find(d=>d.sha256===identity);
    if(!record) throw new Error('Filens SHA-256 findes ikke i det registrerede datasæt.');
    const stream=file.stream().pipeThrough(new DecompressionStream('gzip'));
    const data=await new Response(stream).json();
    if(data.schema!==MinimalMM.schema||data.dataset!==record.id||data.kind!=='empirical'||data.rows.length!==record.rows)
      throw new Error('Filens identitet og dækningsoplysninger afviger.');
    MinimalMM.checkRows(data.rows);
    return {...data,identity};
  }
  function columns(){
    return ['Model','Parameter','N','MAE','RMSE','Bias','Median-MAE','CRPS','Parret Δ MAE [95 %]'];
  }
  function rows(report){
    return Object.entries(report.results).map(([m,r])=>['MM-'+m,r.parameter??'—',r.rows,
      nfmt(r.mae),nfmt(r.rmse),nfmt(r.bias),nfmt(r.median_mae),nfmt(r.crps),interval(r.paired)]);
  }
  function evaluationView(result){
    const pane=panel('Resultater på fælles testrækker',readout([['Valgt',result.selected],['Træning',result.train],
      ['Validering',result.validation],['Kalibrering',result.calibration],['Test',result.test]]),
      table(columns(),rows(result),'Minimal MM · forventede minutter'));
    const candidate=options(Object.entries(names).map(([m,name])=>[m,`MM-${m} · ${name}`]),'A');
    const event=options([['start','Start'],['play','Positiv spilletid'],['sixty','Mindst 60 minutter']],'play');
    const calibration=el('div'), test=el('div');
    function update(){
      const probe=result.results[candidate.value], eventGrid=Object.entries(result.results).filter(([,r])=>r.events[event.value]);
      const reliability=probe.events[event.value]?.reliability||[];
      const xs=[0,...reliability.map(row=>row.forecast),1];
      calibration.replaceChildren(table(['Model','N','Brier','Log-loss'],eventGrid.map(([m,r])=>[
        'MM-'+m,r.events[event.value].n,nfmt(r.events[event.value].brier),nfmt(r.events[event.value].log_loss)]),'Sandsynligheder'),
        ...(reliability.length?[P.line('Kalibrering · '+candidate.selectedOptions[0].textContent,[
          {name:'Identitetslinje',role:'reference',values:xs},{name:'Observeret andel',role:'working',values:[null,...reliability.map(r=>r.observed),null]}],
          xs.map(v=>number.format(v)),'Bin-gennemsnit. Brier og log-loss følger den særskilte kalibreringsperiode.',
          'Forudsagt sandsynlighed','Observeret andel',{xValues:xs}),
        details('Bin-størrelser',table(['N','Prognose','Andel'],reliability.map(r=>[r.n,nfmt(r.forecast),nfmt(r.observed)]),'Kalibreringsbins'))]:[]));
      test.replaceChildren(probe.grid.length>1?P.line('Parameterfølsomhed på valideringsperioden',
        [{name:'RMSE',role:'working',values:probe.grid.map(r=>r.rmse)}],probe.grid.map(r=>String(r.param)),
        'Hver kurve ændrer én parameter. Testperioden vælger aldrig parameteren. Gitteret vises i beregningsrækkefølge.','Parameter','RMSE · min',{tight:true}):null);
    }
    pane.append(add(el('div',undefined,'formula-controls'),labelInput('Model i kurverne',candidate),labelInput('Begivenhed',event)),calibration,test);
    if(result.reference){
      const scores=Object.entries(result.reference);
      pane.append(details('Sammenligning med original før-deadline-prognose',table(['Model','Fælles N','MAE','RMSE','Bias'],
        scores.map(([m,r])=>[m==='reference'?'Frossen MM-reference':'MM-'+m,r.rows,nfmt(r.mae),nfmt(r.rmse),nfmt(r.bias)]),
        'Fælles mål, identitet og cutoff'),el('p','Minimal MM er genberegnet med en kendthedsproxy. Referencen er den originale prognose.')));
    }
    const features=Object.entries(result.supplemental??{});
    if(features.length) pane.append(details('Marginal informationsværdi på parrede rækker',table([
      'Tilføjet information','Fælles N','RMSE · MM-C','RMSE · udvidelse','Parret Δ MAE [95 %]'],
      features.map(([key,r])=>[supplementalNames[key],r.n,nfmt(r.baseline.rmse),nfmt(r.candidate.rmse),interval(r.paired)]),
      'Marginal informationsværdi'),el('p','Én forklaringsgruppe ad gangen. Residualer estimeres på træningsperioden. Vægten vælges på valideringsperioden.')));
    candidate.addEventListener('change',update);event.addEventListener('change',update);update();
    return pane;
  }
  function displayRegistry(reg,report){
    const fieldsList=Object.keys(reg.fields);
    const coverage=table(['Sæson',...fieldsList.map(key=>fields[key])],reg.datasets.map(r=>[r.season,
      ...fieldsList.map(key=>r.coverage[key]?`${r.coverage[key].toLocaleString('da-DK')} (${percent.format(r.coverage[key]/r.rows)})`:'Ukendt')]),
      'Dækningsmatrix på registreret observationsniveau');
    const selector=options(Object.keys(names).map(m=>[m,`MM-${m} · ${names[m]}`]),'A');
    const grid=el('div');
    function redraw(){
      grid.replaceChildren(table(['Sæson','Fælles test N','MAE','RMSE','CRPS'],report.empirical.map(r=>[
        r.dataset.replace('minutes-',''),r.test,...['mae','rmse','crps'].map(k=>nfmt(r.results[selector.value][k]))]),'Samme model på forskellige sæsoner'));
    }
    selector.addEventListener('change',redraw);redraw();
    return [details('Datasætregister og variabeldækning',table(['Sæson','Periode (UTC)','Rækker','Spillere','Kampe','Åbn'],reg.datasets.map(d=>[
      d.season,`${stamp(d.first)} – ${stamp(d.last)}`,d.rows,d.players,d.fixtures,d.availability==='published_archive'?'Publiceret arkiv':'Verificeret lokal import']),
      'Versionerede datasæt'),coverage,goLink('Kildearkiv og checksums','data'),link('Fuld kilde- og rettighedsaudit',
        `${repository}/blob/${library.site_source}/docs/model-lab/DATA_LABORATORY.md`)),
      details('Reproducerede sæsonforsøg',labelInput('Model på tværs af sæsoner',selector),grid,
        el('p','Alle historiske sæsoner er udviklingsevidens med eksplicit kendthedsproxy.')),
      details('Rullende historisk validering',table(['Sæson','Test fra (UTC)','Test til (UTC)','Fælles N','A · RMSE','B · RMSE','C · RMSE','D · RMSE'],
        report.empirical.flatMap(r=>(r.rolling??[]).map(f=>[r.dataset.replace('minutes-',''),...f.ranges[3].map(stamp),f.test,
          ...Object.keys(names).map(m=>nfmt(f.models[m].rmse))])),'Kronologiske testvinduer pr. sæson'),
        el('p','Vægte og kalibrering genestimeres fra de tidligere perioder ved hvert rullende origin. Arkiver med kort dækning har ét vindue.')),
      details('Syntetisk robusthed i seks udvalgte stressregimer',table(['Regime','Test N','A · RMSE','B · RMSE','C · RMSE','D · RMSE','Kamptimer','Træningsskader','Højrecensureret'],
        report.synthetic.map(r=>[r.generator.regime,r.test,...Object.keys(names).map(m=>nfmt(r.results[m].rmse)),nfmt(r.audit.match_hours),r.audit.training_injuries,r.audit.right_censored]),
        'Holdout-regimer med frosne vægte'),el('p','Regimerne bruger særskilte seeds og ændrede mekanismer. Resultaterne beskriver syntetisk robusthed.'))];
  }
  async function view(out){
    const [reg,aggregate]=await Promise.all([registry(),verifiedFile('report.json')]);
    if(!out.isConnected)return;
    const kind=options([['empirical','Historiske observationer'],['synthetic','Syntetiske observationer']]);
    const regime=options(Object.keys(aggregate.synthetic.reduce((o,v)=>Object.assign(o,{[v.generator.regime]:true}),{})).map(v=>[v,v]));
    const stress=el('input');stress.type='checkbox';
    const seed=el('input');seed.type='number';seed.min=0;seed.max=4294967295;seed.value=1729;
    const choose=el('input');choose.type='file';choose.accept='.gz';choose.multiple=true;
    const selectors=el('div'),dataControls=el('div'),output=el('div'),coverage=el('div');
    const status=el('p',undefined,'workbench-status');status.setAttribute('role','status');
    let source=[],active=[];
    const datasets=new Map();
    const picker=()=>add(el('div',undefined,'formula-controls'),...reg.datasets.map(row=>{
      const input=el('input');input.type='checkbox';input.value=row.id;
      input.checked=datasets.get(row.id)??row.availability==='published_archive';
      if(!loaded.has(row.id)&&row.availability==='local_import')input.disabled=true;
      input.addEventListener('change',()=>datasets.set(row.id,input.checked));
      return labelInput(row.season+(row.availability==='local_import'?' · lokal fil':''),input);
    }));
    function drawSetup(){
      if(kind.value==='synthetic')dataControls.replaceChildren(labelInput('Generatorregime',regime),labelInput('Stressregime',stress));
      else dataControls.replaceChildren(picker(),labelInput('Importér registrerede sæsonfiler',choose));
    }
    function showSelectors(){
      const bundles=[...source], rows=bundles.flatMap(bundle=>bundle.rows), mode=kind.value;
      const teamLabels=new Map(rows.map(r=>[r.team,r.teamLabel||r.team]));
      const playerLabels=new Map(rows.map(r=>[r.player,r.name||r.player]));
      const menu={team:options([...teamLabels].sort((a,b)=>a[1].localeCompare(b[1],'da')),undefined,'Alle hold'),
        player:options([...playerLabels].sort((a,b)=>a[1].localeCompare(b[1],'da')),undefined,'Alle spillere'),
        position:options(unique(rows,'position').sort().map(v=>[v,v]),undefined,'Alle positioner'),
        role:options(unique(rows,'role').sort().map(v=>[v,v]),undefined,'Alle roller'),
        required:options(Object.keys(fields).filter(key=>rows.some(r=>r[key]!=null)).map(key=>[key,fields[key]]),undefined,'Alle tilgængelige informationsgrupper')};
      const sampling=options([['all','Hele udvalget'],['row','Tilfældige målrækker'],['player','Komplette valgte spillerforløb'],['block','Sammenhængende GW-blok']]);
      const count=el('input');count.type='number';count.min=1;count.value=8;
      const dateInput=()=>{const field=el('input');field.type='date';return field;};
      const gwInput=()=>{const field=el('input');field.type='number';field.min=1;field.max=100;return field;};
      const from=dateInput(), to=dateInput(), fromGW=gwInput(), toGW=gwInput();
      const split=['Træning','Validering','Kalibrering','Test'].map(()=>[dateInput(),dateInput()]);
      const experiment=el('input');experiment.maxLength=160;experiment.placeholder='Fx bevarer eksponentiel hukommelse kvaliteten?';
      const fit=options([['','Vælg parametre på valideringsperioden'],['B','Fastlås MM-B'],['C','Fastlås MM-C'],['D','Fastlås MM-D']]);
      const parameter=el('span');
      function fixedChoice(){return options((MinimalMM.models[fit.value]||[]).map((v,i)=>[i,String(v)]));}
      let chosen=fixedChoice();
      fit.addEventListener('change',()=>{chosen=fixedChoice();parameter.replaceChildren(...(fit.value?[labelInput('Fast parameter',chosen)]:[]));});
      function read(){
        const filters={team:menu.team.value,player:menu.player.value,position:menu.position.value,role:menu.role.value,
          requireFields:menu.required.value?[menu.required.value]:[],
          ...(from.value?{start:Date.parse(from.value)}:{}),...(to.value?{end:Date.parse(to.value)+MinimalMM.day-1}:{}),
          fromGW:fromGW.valueAsNumber||1,toGW:toGW.valueAsNumber||100,kind:mode};
        return {filters,sampling:{method:sampling.value,count:count.valueAsNumber,seed:seed.valueAsNumber}};
      }
      function refresh(){
        try {
          const {filters,sampling}=read();
          active=MinimalMM.sample(MinimalMM.subset(rows,filters),sampling);
          coverage.replaceChildren(el('p',`${active.length.toLocaleString('da-DK')} valgte observationer · ${unique(active,'player').length} spillere`),
            details('Dækning for udvalget',table(['Variabel','Dækkede rækker','Andel'],Object.keys(fields).map(field=>{
              const n=active.filter(r=>r[field]!=null).length;
              return [fields[field],n,n?percent.format(n/active.length):'Ukendt'];
            }),'Dækning for den aktuelle udvælgelse')));
        } catch(error){active=[];coverage.textContent=error.message;}
      }
      function makeRanges(){
        if(!split.some(pair=>pair.some(field=>field.value)))return MinimalMM.defaultRanges(active);
        return split.map(([start,end])=>[Date.parse(start.value),Date.parse(end.value)+MinimalMM.day-1]);
      }
      const run=button('Beregn Minimal MM på udvalget',async()=>{
        run.disabled=true;output.replaceChildren();status.textContent='Beregner kronologiske prognoser i browseren …';
        try {
          const options=read();options.ranges=makeRanges();
          if(fit.value) options.fixed={[fit.value]:MinimalMM.models[fit.value][Number(chosen.value)]};
          const {report}=await request({method:'evaluate',rows,options});
          if(!out.isConnected)return;
          status.textContent=mode==='synthetic'?'Syntetisk robusthedsberegning gennemført.':'Empirisk udviklingsevaluering gennemført.';
          const {requestedRowIds,scoredRowIds,...metrics}=report;
          const canonicalOptions=JSON.parse(JSON.stringify(options));
          const dataset=bundles.map(s=>({id:s.dataset,identity:s.identity??buildId,generator:s.generator??null}));
          const encode=ids=>new TextEncoder().encode(JSON.stringify(ids));
          const receipt={schema,dataset,reference:library.site_source,options:canonicalOptions,
            selected:report.selected,test:report.test,selection_sha256:await sha(encode(requestedRowIds)),
            scored_sha256:await sha(encode(scoredRowIds)),hypothesis:experiment.value.trim(),kind:mode,
            scores:Object.fromEntries(Object.entries(metrics.results).map(([m,v])=>[m,{mae:v.mae,rmse:v.rmse,parameter:v.parameter}]))};
          output.append(evaluationView(report),button('Hent forsøgsrecept og rækkeidentiteter',()=>textDownload('minimal-mm-result.json',
            {...receipt,metrics,requestedRowIds,scoredRowIds})));
          if(LabRunner.hosted&&LabRunner.supports){
            const conclusion=el('textarea');conclusion.maxLength=512;conclusion.rows=3;
            const saved=el('p',undefined,'workbench-status');saved.setAttribute('role','status');
            const save=button('Gem Data Lab-forsøg i Neon',async()=>{
              if(!experiment.value.trim()||!conclusion.value.trim()){saved.textContent='Angiv hypotese og konklusion.';return;}
              save.disabled=true;
              try {
                await LabRunner.records('experiment',{...receipt,hypothesis:experiment.value.trim(),conclusion:conclusion.value.trim(),
                  execution:'browser-calculation',...(requestedRowIds.length<=256?{row_ids:requestedRowIds}:{})});
                saved.replaceChildren('Forsøgsrecepten er gemt. ',goLink('Åbn forskningslogbogen','research'));
              } catch(error){saved.textContent=error.message;}
              finally{save.disabled=false;}
            });
            output.append(labelInput('Konklusion til Data Lab-forsøget',conclusion),save,saved);
          }
        }catch(error){status.textContent=error.message;}
        finally{run.disabled=false;}
      },'primary');
      const all=[...Object.values(menu),from,to,fromGW,toGW,sampling,count,seed];
      for(const f of all)f.addEventListener('input',refresh);
      selectors.replaceChildren(add(el('div',undefined,'formula-controls'),labelInput('Hold i datasættet',menu.team),labelInput('Spiller i datasættet',menu.player),
        labelInput('Position i datasættet',menu.position),labelInput('Taktisk rolle i datasættet',menu.role),labelInput('Kræv information',menu.required),
        labelInput('Startdato (UTC)',from),labelInput('Slutdato (UTC)',to),labelInput('Fra GW',fromGW),labelInput('Til GW',toGW),
        labelInput('Stikprøve',sampling),labelInput('Stikprøvens størrelse',count)),coverage,
        details('Fire kronologiske perioder (UTC)',el('p','Tomme felter bruger arkivets kronologiske standardsplit. Udfyld alle otte datoer for egen afgrænsning.'),
          ...split.map(([start,end],i)=>add(el('div',undefined,'formula-controls'),labelInput(['Træning','Validering','Kalibrering','Test'][i]+' fra',start),
            labelInput(['Træning','Validering','Kalibrering','Test'][i]+' til',end)))),
        add(el('div',undefined,'formula-controls'),labelInput('Parametervalg',fit),parameter,labelInput('Data Lab-hypotese',experiment)),run);
      refresh();
    }
    async function open(){
      load.disabled=true;status.textContent='Indlæser verificerede observationer …';selectors.replaceChildren();output.replaceChildren();
      try {
        if(kind.value==='synthetic'){
          const {bundle}=await request({method:'generate',config:{regime:regime.value,seed:seed.valueAsNumber,stress:stress.checked}});
          source=[bundle];
        }else{
          const requested=[...dataControls.querySelectorAll('input[type="checkbox"]:checked')].map(field=>field.value);
          if(!requested.length)throw new Error('Vælg mindst én sæson fra det verificerede register.');
          if(requested.some(id=>reg.datasets.find(row=>row.id===id).availability==='published_archive')){
            archivePromise??=observedArchive().catch(error=>{archivePromise=undefined;throw error;});
            const current=await archivePromise;loaded.set(current.dataset,current);
          }
          source=requested.map(id=>loaded.get(id));
          if(source.some(item=>!item))throw new Error('Importér sæsonens checksummede forskningsfil.');
        }
        if(out.isConnected){showSelectors();status.textContent=kind.value==='synthetic'?'Syntetiske observationer klar.':'Arkivobservationer klar.';}
      } catch(error){status.textContent=error.message;}finally{load.disabled=false;}
    }
    choose.addEventListener('change',async()=>{
      try {
        for(const file of choose.files){const item=await importData(file,reg);loaded.set(item.dataset,item);datasets.set(item.dataset,true);}
        datasets.set(reg.datasets.find(row=>row.availability==='published_archive').id,false);
        drawSetup();status.textContent='Kontrolsum og rækker verificeret. Vælg sæsoner og indlæs.';
      }catch(error){status.textContent=error.message;}
    });
    kind.addEventListener('change',()=>{drawSetup();selectors.replaceChildren();output.replaceChildren();status.textContent='';});
    const load=button('Indlæs valgte observationer',open);
    out.append(panel('Data Laboratory og Minimal MM',formulas(),...displayRegistry(reg,aggregate),
      add(el('div',undefined,'formula-controls'),labelInput('Observationsklasse',kind),labelInput('Random seed',seed)),dataControls,load,status,
      selectors,output));
    drawSetup();
  }
  async function log(out){
    if(!LabRunner.hosted||!LabRunner.supports)return;
    const records=(await LabRunner.records('experiment')).filter(item=>item.value?.schema===schema);
    if(!records.length||!out.isConnected)return;
    out.append(panel('Data Laboratory-forsøg',...records.map(({value})=>details(value.hypothesis,el('p',value.conclusion),
      readout([['Udførelse','Kørt i browseren'],['Datasæt',value.dataset.map(d=>d.id).join(', ')],['Fælles test',value.test],
        ['Udvalg SHA-256',el('code',value.selection_sha256)],['Test SHA-256',el('code',value.scored_sha256)]]),
      button('Hent den gemte forsøgsrecept',()=>textDownload('minimal-mm-receipt.json',value))))));
  }
  return {view,log};
})();
