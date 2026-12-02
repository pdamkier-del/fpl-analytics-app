'use strict';

window.ModelExperiments=(()=>{
  const C=ExperimentContracts;
  const labels={start:'Start',zero:'Nul minutter',minutes:'FPL-minutter',points:'FPL-point',probability:'Gennemsnitlig sandsynlighed',
    brier:'Brier',log_loss:'Log-loss',mae:'MAE',rmse:'RMSE',bias:'Bias',
    transfers:'Transfers',hits:'Hitpoint',free_transfers:'Gratis transfers efter',squad_changes:'Spillere skiftet i truppen',
    xp:'Forventede point',uncertainty:'Usikkerhedsstraf'};
  const state={planned:'Planlagt',running:'Kører',complete:'Gennemført',rejected:'Afvist',failed:'Fejl',timeout:'Tidsgrænse',
    cancelled:'Afbrudt',not_run:'Ikke kørt'};
  const errors={invalid_config:'Konfigurationen bryder operatorens matematiske domæne.',
    worker_time_budget:'Workerens beregningstid overskred budgettet.',interrupted_by_user:'Kørslen blev afbrudt.',
    interrupted_process_recovered:'Den forrige proces blev afbrudt.',reference_unavailable:'Referencekørslen blev afvist eller fejlede.',
    cancelled_batch:'Tidligere kørsel i forsøget blev afbrudt.'};
  const draftKey='fpl.model-lab.experiment-builder-function/1.0';
  const hostedSession=new Map();
  const displayMetric=name=>name.split('.').map(key=>labels[key]||key).join(' · ');
  const metricOptions=kind=>(kind==='mm'?Object.entries(C.metrics).flatMap(([target,items])=>items.map(item=>target+'.'+item)):C.response)
    .map(name=>[name,displayMetric(name)]);
  const source=(label)=>link(label,repository+'/blob/'+library.site_source+'/docs/model-lab/EXPERIMENT_LAB.md');
  const field=(tag,value,type=null)=>{
    const node=el(tag);if(type) node.type=type;
    node.value=value;return node;
  };
  const studyLink=(name,params,style)=>goLink(name,document.body.dataset.activeView==='research'&&!params.new?'research':'experiments',params,style);

  function database() {
    return new Promise((resolve,reject)=>{
      const request=indexedDB.open('fpl.model-lab.experiments',1);
      request.onupgradeneeded=()=>request.result.createObjectStore('records',{keyPath:'key'});
      request.onsuccess=()=>resolve(request.result);
      request.onerror=()=>reject(request.error);
    });
  }
  async function storage(method,key) {
    if(LabRunner.hosted&&LabRunner.supports){
      if(method==='add'){hostedSession.set(key.key,key);return key.key;}
      if(method==='getAll')return [...hostedSession.values()];
      return hostedSession.get(key);
    }
    const db=await database();
    try {
      return await new Promise((resolve,reject)=>{
        const tx=db.transaction('records',method==='add'?'readwrite':'readonly');
        const request=tx.objectStore('records')[method](key);
        tx.oncomplete=()=>resolve(request.result);
        tx.onerror=()=>reject(tx.error);
        tx.onabort=()=>reject(tx.error);
      });
    } finally {db.close();}
  }

  function fromBuilder(fn,formula) {
    sessionStorage.setItem(draftKey,JSON.stringify({fn,formula}));
    navigate(address('experiments',{new:'ts',function:'builder'}));
  }
  const filtersFor=controls=>Object.fromEntries(Object.entries(controls).map(([k,node])=>[k,node.value]));
  const profile=(selection)=>Object.fromEntries(Object.entries(selection).map(([key,value])=>[key,value===null?'':String(value)]));
  const functionPower=rho=>({schema:'fpl.model-lab.weight-function/1.0',expression:{op:'pow',args:[
    {op:'symbol',name:'rho'},{op:'symbol',name:'k'}]},parameters:{rho},units:{rho:{}}});

  function readGrid(input,range) {
    const raw=input.trim();
    if(raw) {
      const values=raw.split(/[\s,]+/);
      if(values.some(s=>!/^[-+]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(s)||!Number.isFinite(Number(s))))
        throw new Error('Angiv tal med punktum som decimaltegn.');
      return values.map(Number);
    }
    const [start,end,step]=range.map(node=>node.valueAsNumber);
    if(![start,end,step].every(Number.isFinite)||start>end||step<=0) throw new Error('Udfyld intervallet med positivt trin.');
    const n=Math.floor((end-start)/step+1e-10)+1;
    if(n>11) throw new Error('Intervallet må give højst 11 kandidatværdier.');
    return Array.from({length:n},(_,i)=>Number((start+i*step).toPrecision(13)));
  }

  function editor(out,kind,history,example,working,accept) {
    const metric=options(metricOptions(kind),example.metric);
    const hypothesis=field('textarea',example.hypothesis);
    hypothesis.rows=2;hypothesis.maxLength=384;
    const values=field('input',kind==='mm'?'0 0.25 0.75 1':'0.4 0.75 0.9 1','text');
    values.maxLength=384;
    const range=[0,1,.25].map(x=>{const node=field('input',x,'number');node.step='any';return node;});
    const budget=field('input',example.budget_seconds,'number');
    budget.min=1;budget.max=420;budget.step=1;
    const minimum=field('input',example.minimum_coverage,'number');
    minimum.min=.01;minimum.max=1;minimum.step='any';
    const aggregation=options([['micro','Vægt rækker ens · micro'],['macro_origin','Vægt origins ens · macro']],example.aggregation);
    const periods=kind==='mm'?history.sources.map(s=>[s.gw,Object.assign(el('input'),{type:'checkbox',checked:true})]):[];
    const roles=Object.assign(el('input'),{type:'checkbox',checked:true});
    const blend=Object.assign(el('input'),{type:'checkbox',checked:!working});
    const cohort=kind==='mm'?W.populationControls(history,C.rowsOf(history,history.sources.map(s=>s.gw)),new URLSearchParams()):{};
    const symbol=working?options(Object.keys(working.fn.parameters).map(name=>[name,name])):null;
    const status=el('p','','workbench-status');status.id='experiment-proposal-status';status.setAttribute('role','status');
    if(working) {
      const param=symbol.value?working.fn.parameters[symbol.value]:null;
      values.value=param===null?'':String(param);
      symbol.addEventListener('change',()=>{values.value=String(working.fn.parameters[symbol.value]);update();});
    }
    function proposal() {
      const typed=working&&!symbol.value?[null]:readGrid(values.value,range);
      const numeric=typed.filter(value=>working||value!==(kind==='mm'?.5:.6));
      const candidates=kind==='mm'?[...numeric,...(roles.checked?['disabled']:[])]:numeric.map(value=>({
        label:working?(value===null?working.formula.slice(0,96):symbol.value+' = '+value):'ρ = '+value,
        value,
        function:working?{...working.fn,parameters:value===null?working.fn.parameters:{...working.fn.parameters,[symbol.value]:value}}:functionPower(value)}));
      if(kind==='ts'&&blend.checked&&!working) candidates.push(...example.candidates.filter(x=>x.value===null));
      if(new Set(numeric).size!==numeric.length||candidates.length<1||candidates.length>11)
        throw new Error('Brug én til elleve forskellige kandidater ud over referencen.');
      const weeks=periods.filter(([,input])=>input.checked).map(([gw])=>gw);
      if(kind==='mm'&&!weeks.length) throw new Error('Vælg mindst én verificeret origin.');
      if(!hypothesis.value.trim()||!budget.value||!budget.checkValidity()||!minimum.value||!minimum.checkValidity())
        throw new Error('Udfyld hypotese, dækningsgrænse og et gyldigt tidsbudget.');
      const population=filtersFor(cohort);
      return {...example,hypothesis:hypothesis.value.trim(),budget_seconds:budget.valueAsNumber,
        minimum_coverage:minimum.valueAsNumber,weeks,metric:metric.value,aggregation:kind==='mm'?aggregation.value:'micro',
        filters:Object.fromEntries(Object.keys(W.populationLabels).map(key=>[key,population[key]?
          (key==='role'?population[key]:Number(population[key])):null])),
        axis:working?(symbol.value||'weight'):example.axis,candidates};
    }
    function update() {
      try {
        const planned=proposal();
        status.textContent=(planned.candidates.length+1)+' konfigurationer inklusive reference · '+planned.budget_seconds+' sekunder pr. workertrin.';
        download.disabled=false;
      } catch(error) {status.textContent=error.message;download.disabled=true;}
    }
    const download=button('Hent forsøgsforslag',()=>W.download(proposal(),'experiment-proposal.json'));
    const execution=LabRunner.controls('experiment',proposal,accept,{label:'Kør forsøg',historical:kind==='mm'});
    const controls=[hypothesis,metric,values,...range,budget,minimum,aggregation,...periods.map(([,input])=>input),roles,blend,...Object.values(cohort)];
    controls.forEach(node=>node.addEventListener('input',update));
    const grid=working&&!symbol.value?null:add(el('div'),labelInput('Kandidatværdier',values),
      el('small','Adskil værdier med mellemrum. Ryd feltet for at bruge intervallet.'),
      details('Parameterinterval',add(el('div',undefined,'workbench'),...range.map((node,i)=>labelInput(['Fra','Til','Trin'][i],node)))));
    out.append(panel('Nyt forsøg',labelInput('Hypotese',hypothesis),
      readout([['Reference',kind==='mm'?'Oktober-B · styrke 0,50':'TS v3 · ρ = 0,60'],
        ['Datagrundlag',kind==='mm'?'Verificerede oktoberorigins GW6–8':'Arkiveret seks-GW-prognose og syntetisk starttrup']]),
      working?labelInput('Parameter fra '+working.formula,symbol):null,grid,
      kind==='mm'?add(el('div'),add(el('div',undefined,'workbench'),...periods.map(([gw,input])=>labelInput('GW'+gw,input)),
        ...Object.entries(cohort).map(([key,node])=>labelInput(W.populationLabels[key],node))),
        labelInput('Medtag kontrolarmen uden rolletildeling',roles)):working?null:labelInput('Medtag blandingen med to eksponentialfunktioner',blend),
      add(el('div',undefined,'workbench'),labelInput('Primært evalueringsmål',metric),labelInput('Workerbudget i sekunder',budget),
        kind==='mm'?labelInput('Aggregering af historiske scores',aggregation):null,
        kind==='mm'?labelInput('Minimumsdækning pr. origin',minimum):null),
      status,execution,add(el('div',undefined,'actions'),download,source('Kør og signér manifest/resultat')),
      el('p','Den lokale runner fastlåser input, udfald og alle konfigurationer i et manifest, før den starter beregningen.')));
    update();
  }

  async function verify(data,index,history,builderIndex,baseline) {
    const doc=await C.log(data);
    const {spec,latest}=doc;
    if(spec.proposal.kind==='ts') {
      if(spec.purpose!=='forecast_response_only'||spec.dataset.origin!==builderIndex.reference.origin||
        spec.binding.runtime!==builderIndex.runtime||spec.dataset.start_sha256!==baseline.plan.manager||
        !W.same(spec.dataset.weeks,baseline.plan.horizon)||!W.same(spec.dataset.start_players,index.synthetic_start))
        throw new Error('TS-forsøget bruger et andet forecast, en anden runtime eller starttrup.');
      for(const [key,output] of Object.entries(data.output)) {
        const expected=spec.attempts[Number(key)].request,fn=expected.function;
        const compiled=BuilderMath.compile(fn.expression,fn.parameters,fn.units);
        B.validateTs(output.run,expected,compiled,builderIndex,baseline);
        if(!W.same(output.run.plan.horizon,output.path.map(row=>row.gw))) throw new Error('Ufuldstændig TS-sti.');
        let squad=spec.dataset.start_players;
        output.run.plan.path.forEach((row,i)=>{
          const {squad:recorded,uncertainty,...path}=output.path[i];
          if(!row.outgoing.every(id=>squad.includes(id))||row.incoming.some(id=>squad.includes(id)))
            throw new Error('TS-transferen bruger en anden trup.');
          squad=[...squad.filter(id=>!row.outgoing.includes(id)),...row.incoming].sort((a,b)=>a-b);
          if(!W.same(path,row)||squad.length!==15||!W.same(recorded,squad)||uncertainty!==output.run.uncertainty_penalties[i])
            throw new Error('TS-trup eller omkostninger afviger fra det verificerede runneroutput.');
        });
      }
      return doc;
    }
    const origins=history.sources.filter(s=>spec.proposal.weeks.includes(s.gw));
    const scope=origins.map(s=>Object.fromEntries(C.sourceKeys.map(key=>[key,s[key]])));
    if(spec.purpose!=='historical_accuracy'||spec.dataset.split!=='development_diagnostic'||
      spec.dataset.class!==history.class||spec.dataset.label_revision!==history.label_revision||spec.dataset.evaluator!==history.evaluator||
      spec.dataset.source!==archive.assets[archive.workspace.replay].sha256||
      !W.same(spec.dataset.origins,scope)||!W.same(spec.proposal.weeks,origins.map(s=>s.gw))||
      !W.same(spec.binding,index.historical_binding)||!W.same(data.targets,C.historicalTargets))
      throw new Error('Forsøget har andre historiske input, labels eller scorer.');
    doc.rows=C.rowsOf(history,spec.proposal.weeks);
    const selected=doc.rows.filter(row=>W.inPopulation(row,profile(spec.proposal.filters)));
    if(selected.length!==spec.dataset.population_n) throw new Error('Forkert frossen population.');
    for(const [key,output] of Object.entries(data.output)) {
      if(!W.same(output.sources.map(s=>s.origin),origins.map(s=>s.origin))||
        output.sources.some(s=>!['receipt','configuration_sha256','forecast_sha256','scenario_sha256','audit_sha256'].every(k=>C.checksum(s[k])))||
        output.probabilities_and_means.length!==doc.rows.length)
        throw new Error('Historisk resultat mangler verificerbare originlinjer.');
      const cfg=spec.attempts[Number(key)].request.configuration;
      for(const [i,row] of doc.rows.entries()) {
        const p=output.probabilities_and_means[i];
        if(p===null&&key!=='0') continue;
        if(!Array.isArray(p)||p.length!==data.targets.length||p.some((v,j)=>v!==null&&
          (!Number.isFinite(v)||j<=1&&(v<0||v>1)||j===2&&(v<0||v>90))))
          throw new Error('Ugyldig forecastværdi i den signerede kørsel.');
        if(key==='0'||cfg.joint_role_assignment===false) {
          const columns=key==='0'?row.values:row.working;
          if(!W.same(p,data.targets.map(target=>columns[target].p))) throw new Error('Arkiveret reference eller ablation afviger.');
        }
      }
    }
    if(latest.get(0)?.status==='complete') {
      for(const [name,stat] of Object.entries(data.evaluation.analysis.metrics)) {
        const verified=C.summarize(doc,selected,spec.proposal.weeks,name,history.log_loss_epsilon);
        if(verified.common!==stat.summary.common_n||!C.near(verified.scores['0'],stat.summary.reference)||
          Object.entries(stat.summary.candidates).some(([id,arm])=>!C.near(verified.scores[id],arm.score)))
          throw new Error('Scorer afviger efter afstemning mod de frosne officielle udfald.');
      }
    }
    return doc;
  }

  function historicalView(doc,history) {
    const {spec,data}=doc;
    const pinned=doc.rows.filter(row=>W.inPopulation(row,profile(spec.proposal.filters)));
    const population=W.populationControls(history,pinned,new URLSearchParams());
    const week=options(spec.proposal.weeks.map(gw=>[gw,'GW'+gw]),'','Alle origins');
    const metric=options(metricOptions('mm'),spec.proposal.metric);
    const content=el('div'),count=el('p');count.id='experiment-common';
    const evaluationId=el('code',data.evaluation.id);
    let revision=0;
    function update() {
      const filters=filtersFor(population),origins=week.value?[Number(week.value)]:spec.proposal.weeks;
      const selected=pinned.filter(row=>origins.includes(row.gw)&&W.inPopulation(row,filters));
      const summary=C.summarize(doc,selected,origins,metric.value,history.log_loss_epsilon);
      const ready=summary.adequate&&summary.full;
      count.textContent=integer.format(summary.common)+' fælles af '+integer.format(summary.eligible)+' referenceberettigede rækker for '+origins.map(g=>'GW'+g).join(', ')+'.';
      count.dataset.n=summary.common;
      const viewRevision=++revision;
      if(week.value||Object.values(filters).some(Boolean)||metric.value!==spec.proposal.metric) {
        evaluationId.textContent='Validerer udsnit …';
        C.hash(JSON.stringify({parent:data.evaluation.id,origins,filters,metric:metric.value})).then(value=>{
          if(viewRevision===revision) evaluationId.textContent=value;
        });
      } else evaluationId.textContent=data.evaluation.id;
      const armRows=spec.attempts.map(({ordinal,label,value})=>{
        const score=ready?summary.scores[ordinal]:null, base=summary.scores['0'];
        const result=el('span',score==null?'–':number.format(score));result.dataset.estimate=ordinal;
        if(score!=null) result.dataset.value=score;
        return [label,value===null?'Ablation':number.format(value),summary.counts[ordinal]??'–',result,
          score==null||base==null?'–':number.format(score-base)];
      });
      const sections=[table(['Kørsel','Styrke','Individuel N','Score på fælles rækker','Forskel fra reference'],armRows,'MM-sammenligning'),
        table(['Origin','Berettigede','Fælles','Dækning'],summary.n.map(n=>[n.gw,n.eligible,n.common,
          n.eligible?percent.format(n.common/n.eligible):'–']),'Dækning pr. origin')];
      if(ready) {
        const numeric=spec.attempts.filter(a=>a.value!==null).sort((a,b)=>a.value-b.value);
        const decision=spec.attempts.find(a=>a.value===null);
        const series=spec.attempts.map(a=>({name:a.label,role:a.ordinal?undefined:'reference',values:summary.byWeek[a.ordinal]}));
        sections.push(P.line('Score ved hver parameterstyrke',[{name:'Fælles kohorte',role:'reference',
            values:numeric.map(a=>summary.scores[a.ordinal])}],numeric.map(a=>number.format(a.value)),
          'Faste observationer for alle styrker.','Styrke','Score',{xValues:numeric.map(a=>a.value),tight:true}),
          P.line('Historiske scores pr. GW',series,origins.map(gw=>'GW'+gw),'Fælles rækker inden for hver origin.',
            'Origin',displayMetric(metric.value),{tight:true}));
        if(numeric.length>1) sections.push(details('Følsomhed mellem naboværdier',table(['Fra styrke','Til styrke','Ændring i score pr. enhed'],
          numeric.slice(1).map((b,i)=>{const a=numeric[i];return [number.format(a.value),number.format(b.value),
            number.format((summary.scores[b.ordinal]-summary.scores[a.ordinal])/(b.value-a.value))];}),'MM-følsomhed')));
        if(decision) sections.push(el('p','Ablation · '+displayMetric(metric.value)+' ændres med '+number.format(summary.scores[decision.ordinal]-summary.scores['0'])+
          ' ved at slå fælles rolletildeling fra.'));
      } else sections.push(notice(summary.full?'Dækningen er utilstrækkelig i det valgte udsnit.':'Den planlagte serie er ufuldstændig. Se forsøgsloggen.'));
      sections.push(el('p',origins.length+' origins · For få tidsblokke til parrede usikkerhedsintervaller. Faktoriel eksekvering afventer en godkendt kombineret historisk operator.'));
      content.replaceChildren(...sections);
    }
    const selectors={...population};
    [...Object.values(selectors),week,metric].forEach(node=>node.addEventListener('change',update));
    update();
    return panel('Fælles historisk evaluering',el('p','Retrospektiv udviklingsdiagnostik · '+(spec.proposal.aggregation==='micro'?'Samme vægt pr. række':'Samme vægt pr. origin')+'.'),
      add(el('div',undefined,'workbench'),labelInput('Evalueringsmål',metric),labelInput('Origin',week),
        ...Object.entries(selectors).map(([key,node])=>labelInput(W.populationLabels[key],node))),count,content,
      details('Identiteter for dette udsnit',readout([['Evaluerings-ID',evaluationId],['Officiel udfaldsrevision',el('code',spec.dataset.label_revision)],
        ['Scorer',el('code',spec.dataset.evaluator)],['Omfang','Spiller–kamp · Origin-GW']]),
        table(['GW','Forecast-cutoff','Kohorte'],spec.dataset.origins.map(s=>[s.gw,date(s.cutoff),el('code',s.cohort)]),'Historiske kilder')));
  }

  function transferView(doc) {
    const {spec,data}=doc, output=data.output, proof=data.evaluation.analysis;
    const names=spec.attempts.filter(a=>output[a.ordinal]);
    if(!output['0']) return notice('Referencekørslen er utilgængelig. Se forsøgsloggen.');
    const horizon=spec.dataset.weeks, reference=output['0'];
    const measure=options(metricOptions('ts'),spec.proposal.metric);
    const variant=options(names.map(a=>[a.ordinal,a.label]),names.at(-1).ordinal);
    const target=el('div');
    const value=(metric,row,i)=>({
      transfers:row.transfers,hits:row.official_hit_points,free_transfers:row.free_transfers_after,
      squad_changes:row.squad.filter(id=>!reference.path[i].squad.includes(id)).length,xp:row.projected_manager_score,
      uncertainty:row.uncertainty})[metric];
    const totals=names.map((a)=>{
      const row=proof.stability[a.ordinal];
      return [a.label,row?.transfers??'–',row?.hits??'–',row?.uncertainty??'–',
        row?row.same_actions+' / '+horizon.length:'–',row?row.changed_gws.join(', ')||'Samme valg':'–'];
    });
    function update() {
      const series=names.map(a=>({name:a.label,role:a.ordinal?undefined:'reference',
        values:output[a.ordinal].path.map((row,i)=>value(measure.value,row,i))}));
      const active=output[variant.value];
      const squad=table(['GW','FT før','FT efter','Trup efter beslutningen'],active.path.map(row=>[
        row.gw,row.free_transfers_before,row.free_transfers_after,row.squad.map(id=>player(id)?.name||id).join(', ')]),'Trup pr. gameweek');
      target.replaceChildren(P.line(displayMetric(measure.value)+' pr. gameweek',series,horizon.map(gw=>'GW'+gw),
        'Samme prognose og syntetiske starttilstand for alle scenariebaserede planer.','GW',displayMetric(measure.value)),
        details('Transfersti, startopstilling og trup pr. GW',W.planPanel(reference.run,active.run,{builder:true}),squad));
    }
    measure.addEventListener('change',update);variant.addEventListener('change',update);update();
    return panel('TS · Følsomhed i transferplan',el('p','Forventet respons på den arkiverede prognose for GW13–18. Fuld historisk afregning afventer komplette input og armtilstande.'),
      proof.status==='incomplete_grid'?notice('Den planlagte serie er ufuldstændig. Se forsøgsloggen.'):null,
      table(['Funktion','Transfers','Hitpoint','Usikkerhedsbuffer','Samme valg som reference','Ændrede GW'],totals,'Transferrespons'),
      add(el('div',undefined,'workbench'),labelInput('Responsmål',measure),labelInput('Vis transfersti for',variant)),target,
      details('Tidsvægte',P.line('Vægtfunktion pr. GW',names.map(a=>({name:a.label,role:a.ordinal?undefined:'reference',
        values:output[a.ordinal].run.plan.weights})),horizon.map(gw=>'GW'+gw),'Vægtene bruges i hver arms målfunktion.','GW','Vægt')),
      proof.adjacent.length?details('Beslutningsstabilitet mellem naboværdier',table(['Fra','Til','Ens transferbeslutninger'],
        proof.adjacent.map(p=>[number.format(p.left),number.format(p.right),p.same_actions+' / '+horizon.length]),'TS-følsomhed')):null);
  }

  async function researchLog(out,doc,recordKey,remembered,runnerJob) {
    const {spec,data,events,latest}=doc;
    const notes=remembered.filter(row=>row.type==='note'&&row.experiment===data.id);
    const decisions={further:'Afprøv på nye data',continue:'Fortsæt undersøgelse',stop:'Afvis kandidaten'};
    const noteList=el('ul');
    const stored=runnerJob&&LabRunner.supports?await LabRunner.notes(runnerJob).catch(()=>[]):[];
    const combined=new Map(notes.map(note=>[note.key,note]));
    for(const note of stored) combined.set(note.key,{...note,decision:decisions[note.decision]});
    for(const note of combined.values()) noteList.append(el('li',note.decision+' · '+note.text));
    const conclusion=field('textarea','');conclusion.rows=2;conclusion.maxLength=512;
    const decision=options([['further','Afprøv på nye data'],['continue','Fortsæt undersøgelse'],['stop','Afvis kandidaten']],'further');
    const status=el('p','','workbench-status');
    const persist=button('Tilføj konklusion',async()=>{
      const text=conclusion.value.trim();
      if(!text) {status.textContent='Skriv en konklusion.';return;}
      try {
        const key=crypto.randomUUID();
        const note={key,type:'note',experiment:data.id,decision:decision.selectedOptions[0].text,text};
        if(runnerJob&&LabRunner.supports) await LabRunner.notes(runnerJob,{key,text,decision:decision.value});
        await storage('add',note);
        noteList.append(el('li',note.decision+' · '+note.text));
        conclusion.value='';
        status.textContent=runnerJob&&LabRunner.supports?'Konklusionen er gemt i det lokale forskningsarkiv.':
          'Konklusionen er gemt i denne browser.';
      } catch(error) {status.textContent=error.message;}
    });
    const attemptRows=spec.attempts.map(arm=>{
      const event=latest.get(arm.ordinal);
      return [arm.label,state[event.status],event.elapsed_seconds==null?'–':number.format(event.elapsed_seconds)+' s',
        event.reason?errors[event.reason]||event.reason:event.artifact?el('code',event.artifact.slice(0,14)):'–'];
    });
    out.append(panel('Forskningslog',el('p',spec.proposal.hypothesis),
      readout([['Manifest',el('code',data.id)],['Evaluering',el('code',data.evaluation.id)],
        ['Operator',el('code',spec.binding.operator)],['Formål',spec.purpose==='historical_accuracy'?'Retrospektiv udviklingsdiagnostik':'Respons på forecast'],
        ['Lokal workergrænse',spec.proposal.budget_seconds+' s pr. trin'],['Reference',el('code',spec.reference)]]),
      table(['Konfiguration','Status','Kørselstid','Resultat eller årsag'],attemptRows,'Forsøgsloggens status'),
      data.cache?readout([['Samme reference · kold',data.cache.cold_seconds+' s'],['Samme reference · varm',data.cache.warm_seconds+' s'],
        ['Modelberegninger',Object.entries(data.cache.numerical_starts).map(([k,n])=>k+' × '+n).join(' · ')]]):null,
      details('Alle forsøgshændelser',table(['Nr.','Forsøg','Kørsel','Hændelse','Tidspunkt'],events.map(e=>[
        e.sequence,spec.attempts[e.ordinal].label,e.try+1,state[e.status],date(e.recorded_at)]),'Forsøgshændelser')),
      details('Kilde- og funktionsidentiteter',readout([['Frossent arkiv',el('code',spec.dataset.source||spec.dataset.origin)],
        ['Numerisk runtime',el('code',typeof spec.binding.runtime==='string'?spec.binding.runtime:spec.binding.runtime.commit)],
        ['RNG-profil',typeof spec.dataset.rng==='string'?spec.dataset.rng:JSON.stringify(spec.dataset.rng)]]),
        table(['Konfiguration','Anmodning'],spec.attempts.map(arm=>[arm.label,el('code',arm.request_id)]),'Anmodningsidentiteter')),
      el('p',data.evaluation.analysis.manual_conclusion||'Forsøget indeholder et afvist eller afbrudt trin.'),
      add(el('div',undefined,'actions'),button('Hent manifest',()=>W.download(spec,'experiment-manifest.json')),
        button('Hent forslag til reproduktion',()=>W.download(spec.proposal,'experiment-proposal.json')),
        recordKey?button('Hent signeret log',async()=>W.download((await storage('get',recordKey)).receipt.envelope,'experiment-signed.json')):null),
      details('Manuel forskningskonklusion',noteList,add(el('div',undefined,'workbench'),labelInput('Beslutning',decision)),
        labelInput('Konklusion og begrænsning',conclusion),persist,status)));
  }

  async function view(out,params,{embedded=false}={}) {
    if(!embedded) out.append(heading(window.FormulaWorkspace?'Eksperimenter':'Experiment Lab','Afprøv godkendte modelparametre på frosne input og genåbn kørsler fra forskningsloggen.'));
    if(!archive.experiments) {out.append(notice('Forsøg er ikke tilgængelige i denne publicering.'));return;}
    const [index,history,builderIndex,saved]=await Promise.all([
      part(archive.experiments.index),part(archive.workspace.replay),part(archive.builder.index),storage('getAll').catch(()=>[])]);
    const baseline=await part(builderIndex.examples.reference.path);
    if(!out.isConnected) return;
    const kind=params.get('new');
    const record=params.get('record');
    const preset=params.get('study')||'mm';
    const activeRecord=record?saved.find(row=>row.type==='run'&&row.key===record):null;
    const choices=add(el('div',undefined,'actions'),studyLink('MM-forsøg · GW6–8',{study:'mm'},'button'),
      studyLink('TS-forsøg · GW13–18',{study:'ts'},'button'),studyLink('Afvist kontrolforsøg',{study:'invalid'}),
      studyLink('Nyt MM-forsøg',{new:'mm'}),studyLink('Nyt TS-forsøg',{new:'ts'}));
    async function accept(data,receipt,runnerJob){
      const doc=await verify(data,index,history,builderIndex,baseline);
      const key=await C.hash(receipt.envelope.payload);
      const existing=await storage('get',key);
      if(!existing) await storage('add',{key,type:'run',receipt,runnerJob,hypothesis:doc.spec.proposal.hypothesis});
      if(out.isConnected) navigate(address(embedded?'research':'experiments',{record:key}));
    }
    const imported=W.signedFiles(accept,8_000_000);
    out.append(panel('Forsøg',choices,details('Gem en signeret lokal kørsel',el('p','Vælg din offentlige Ed25519-nøgle og den signerede forsøgslog.'),
      imported,source('Lokal runner og signering')),
      add(el('ul'),...saved.filter(row=>row.type==='run').map(row=>add(el('li'),studyLink(row.hypothesis,{record:row.key}))))));
    const localJob=params.get('job');
    if(localJob&&LabRunner.supports){
      try{await accept(...await LabRunner.readJob(localJob));}
      catch(error){out.append(notice(error.message));}
      return;
    }
    if(LabRunner.supports){
      const disk=await LabRunner.experiments().catch(()=>[]);
      if(disk.length&&out.isConnected) out.append(details('Genåbn fra det lokale forskningsarkiv',
        add(el('ul'),...disk.map(job=>add(el('li'),studyLink(job.hypothesis,{job:job.id}))))));
    }
    if(['mm','ts'].includes(kind)) {
      const working=kind==='ts'&&params.get('function')==='builder'?
        JSON.parse(sessionStorage.getItem(draftKey)||'null'):null;
      editor(out,kind,history,index.proposals[kind],working,accept);return;
    }
    if(record&&!activeRecord) {out.append(notice('Denne browser har ikke den valgte signerede log.'));return;}
    const item=index.examples[preset]||index.examples.mm;
    const data=activeRecord?await W.restoreSigned(activeRecord.receipt):await part(item.file);
    if(!activeRecord&&data.id!==item.id) throw new Error('Den publicerede log har en anden identitet.');
    const doc=await verify(data,index,history,builderIndex,baseline);
    if(!out.isConnected) return;
    out.append(doc.spec.proposal.kind==='mm'?historicalView(doc,history):transferView(doc));
    await researchLog(out,doc,activeRecord?.key,saved,activeRecord?.runnerJob);
  }
  return {view,fromBuilder};
})();
