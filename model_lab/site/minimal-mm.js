'use strict';

// Browser and Node share the same research implementation. Dates are UTC milliseconds.
const MinimalMM = (()=>{
  const schema='fpl.model-lab.minute-observations/1.0';
  const day=86400000;
  const models={A:[null],B:[0,.1,.25,.5,.75,.9,.95,1],
    C:[0,.01,.025,.05,.1,.2,.3,.4,.5,.6,.7,.8,.85,.9,.95,.975,.99,1],
    D:[0,1,2,3,5,7,10,14,21,30,45,60,90,180,'infinite']};
  const metrics=['start','play','sixty'];
  function require(ok, message){if(!ok) throw new Error(message);}
  const key=r=>`${r.season}/${r.fixture}/${r.player}`;
  const mean=a=>a.length?a.reduce((n,x)=>n+x,0)/a.length:null;
  function rng(seed){
    let x=seed>>>0;
    return ()=>{x=(x+0x9e3779b9)>>>0;let z=x;z=Math.imul(z^(z>>>16),0x21f0aaad);z=Math.imul(z^(z>>>15),0x735a2d97);return ((z^(z>>>15))>>>0)/4294967296;};
  }
  function checkRows(rows){
    require(rows.length>0&&rows.length<=250000,'Vælg mellem 1 og 250.000 observationer.');
    const seen=new Set();
    for(const r of rows){
      require(typeof r.player==='string'&&r.player&&typeof r.fixture==='string'&&r.fixture&&typeof r.season==='string'&&
        Number.isInteger(r.gw)&&r.gw>0&&Number.isFinite(r.kickoff)&&Number.isFinite(r.cutoff)&&r.cutoff<=r.kickoff&&
        Number.isFinite(r.known)&&r.known>=r.kickoff&&Number.isInteger(r.minutes)&&r.minutes>=0&&r.minutes<=90&&
        [null,0,1].includes(r.started),'Ugyldig spiller–kamp observation eller tidskontrakt.');
      require(!seen.has(key(r)),'Dublet i spiller–kamp-identiteten.');seen.add(key(r));
    }
  }
  function subset(rows, filters={}){
    const {seasons,team,player,position,role,start=-Infinity,end=Infinity,fromGW=1,toGW=100,requireFields=[],kind}=filters;
    return rows.filter(r=>(!seasons?.length||seasons.includes(r.season))&&(!team||team===r.team)&&(!player||player===r.player)&&
      (!position||position===r.position)&&(!role||role===r.role)&&r.kickoff>=start&&r.kickoff<=end&&r.gw>=fromGW&&r.gw<=toGW&&
      (!kind||kind===r.kind)&&requireFields.every(field=>r[field]!==null&&r[field]!==undefined));
  }
  function sample(rows,{method='all',count=1,seed=1}={}){
    require(Number.isInteger(seed)&&seed>=0&&seed<=0xffffffff,'Seed skal være et heltal mellem 0 og 2³²−1.');
    require(['all','row','player','block'].includes(method)&&Number.isInteger(count)&&count>0,'Ugyldig stikprøve.');
    if(method==='all') return rows;
    const random=rng(seed);
    function choose(items){
      const a=[...items];
      for(let i=a.length-1;i>0;i--){const j=Math.floor(random()*(i+1));[a[i],a[j]]=[a[j],a[i]];}
      return new Set(a.slice(0,count));
    }
    if(method==='row'){const selected=choose(rows.map(key).sort());return rows.filter(r=>selected.has(key(r)));}
    if(method==='player'){const selected=choose([...new Set(rows.map(r=>r.player))].sort());return rows.filter(r=>selected.has(r.player));}
    const byBlock=new Map();
    for(const r of rows){const block=`${r.season}/${r.gw}`;byBlock.set(block,Math.min(byBlock.get(block)??Infinity,r.cutoff));}
    const units=[...byBlock].sort((a,b)=>a[1]-b[1]).map(([block])=>block);
    const starts=units.map((_,i)=>i).filter(i=>i+count<=units.length&&units[i].split('/')[0]===units[i+count-1].split('/')[0]&&
      units.slice(i,i+count).every((id,j)=>Number(id.split('/')[1])===Number(units[i].split('/')[1])+j));
    require(starts.length,'Ingen sammenhængende GW-blok med den valgte længde.');
    const offset=starts[Math.floor(random()*starts.length)];const selected=new Set(units.slice(offset,offset+count));
    return rows.filter(r=>selected.has(`${r.season}/${r.gw}`));
  }
  function weight(model,param,history,i){
    if(model==='A') return Number(i===0);
    if(model==='B') return history.length===1?1:i===0?param:i===1?1-param:0;
    if(model==='C') return i===0?1:param**i;
    if(param==='infinite') return 1;
    if(param===0) return Number(history[0].kickoff===history[i].kickoff);
    return 2**(-(history[0].kickoff-history[i].kickoff)/(day*param));
  }
  function prediction(model,param,history,distribution=false){
    require(Object.hasOwn(models,model)&&models[model].includes(param)&&history.length,'Model, parameter eller historik er ugyldig.');
    let total=0, minutes=0; const masses=distribution?new Float64Array(91):null;
    for(let i=0;i<history.length;i++){
      const w=weight(model,param,history,i);
      total+=w; minutes+=w*history[i].minutes;
      if(masses) masses[history[i].minutes]+=w;
      if(model==='A'||model==='B'&&i===1)break;
    }
    return masses?{mean:minutes/total,pmf:masses.map(p=>p/total)}:{mean:minutes/total};
  }
  function fold(ranges,t){return ranges.findIndex(range=>t>=range[0]&&t<=range[1]);}
  function validateRanges(ranges){
    require(Array.isArray(ranges)&&ranges.length===4&&ranges.every((r,i)=>r.length===2&&r.every(Number.isFinite)&&r[0]<=r[1]&&
      (!i||ranges[i-1][1]<r[0])),'Brug fire adskilte, kronologiske perioder: træning, validering, kalibrering og test.');
  }
  function walk(pool,targets,ranges){
    const historySort=(a,b)=>a.kickoff-b.kickoff||key(a).localeCompare(key(b));
    const available=[...pool].sort((a,b)=>a.known-b.known||historySort(a,b));
    const ordered=[...targets].sort((a,b)=>a.cutoff-b.cutoff||historySort(a,b));
    let index=0;
    const prior=new Map(),output=[];
    for(const row of ordered){
      while(index<available.length&&available[index].known<row.cutoff){
        const x=available[index++];
        // Season-scoped histories avoid relying on unverified cross-season joins.
        const id=`${x.season}/${x.player}`;
        if(!prior.has(id)) prior.set(id,[]);
        prior.get(id).push(x);
      }
      const group=fold(ranges,row.cutoff);
      if(group<0)continue;
      const previous=prior.get(`${row.season}/${row.player}`);
      if(previous?.length) output.push({row,group,history:[...previous].sort((a,b)=>historySort(b,a))});
    }
    return output;
  }
  function defaultRanges(rows){
    const times=[...new Set(rows.map(r=>r.cutoff))].sort((a,b)=>a-b);
    require(times.length>=8,'Der kræves mindst otte forskellige cutoffs til det foreslåede split.');
    const parts=[0,.24,.47,.61,1].map(f=>Math.floor(f*times.length));
    return parts.slice(0,-1).map((lo,i)=>[times[lo],times[parts[i+1]-1]]);
  }
  function probabilities(pmf,start){
    let pStart=0,play=0,sixty=0;
    for(let m=0;m<91;m++){
      if(start)pStart+=pmf[m]*start[m];
      if(m>0)play+=pmf[m];if(m>=60)sixty+=pmf[m];
    }
    return {start:start?Math.max(0,Math.min(1,pStart)):null,play:Math.max(0,Math.min(1,play)),sixty:Math.max(0,Math.min(1,sixty))};
  }
  const labels=r=>({start:r.started,play:Number(r.minutes>0),sixty:Number(r.minutes>=60)});
  const loss=(p,y)=>{const clipped=Math.min(1-1e-6,Math.max(1e-6,p));return -Math.log(y?clipped:1-clipped);};
  function scores(pmf,y){
    let cumulative=0,crps=0,median=null;
    for(let i=0;i<91;i++){cumulative+=pmf[i];if(cumulative>=.5&&median===null) median=i;
      if(i<90)crps+=(cumulative-Number(y<=i))**2;}
    return {crps,median};
  }
  function training(rows,ranges){
    const caps=ranges[0], totals=new Float64Array(91), bins=new Float64Array(91), starts=new Float64Array(91);
    const fit=rows.filter(r=>r.cutoff>=caps[0]&&r.cutoff<=caps[1]&&r.known<ranges[1][0]);
    require(fit.length,'Træningen har ingen labels kendt før validering.');
    for(const r of fit){totals[r.minutes]++;if(r.started!==null){bins[r.minutes]++;starts[r.minutes]+=r.started;}}
    const n=bins.reduce((a,b)=>a+b,0), marginal=starts.reduce((a,b)=>a+b,0);
    return {population:totals.map(x=>x/fit.length),start:n?bins.map((x,m)=>(starts[m]+5*marginal/n)/(x+5)):null,count:fit.length};
  }
  function summarize(records){
    const ret={rows:records.length,mae:mean(records.map(r=>Math.abs(r.error))),
      rmse:Math.sqrt(mean(records.map(r=>r.error**2))),bias:mean(records.map(r=>r.error)),
      median_mae:mean(records.filter(r=>r.median!==null).map(r=>r.median)),
      crps:mean(records.filter(r=>r.crps!==null).map(r=>r.crps)),events:{}};
    for(const name of metrics){
      const rows=records.filter(r=>r.y[name]!==null&&r.p[name]!==null&&r.p[name]!==undefined);
      if(!rows.length)continue;
      const bins=Array.from({length:10},()=>({n:0,p:0,y:0}));
      for(const row of rows){const p=row.p[name];const bin=bins[Math.min(9,Math.floor(p*10))];bin.n++;bin.p+=p;bin.y+=row.y[name];}
      ret.events[name]={n:rows.length,brier:mean(rows.map(r=>(r.p[name]-r.y[name])**2)),
        log_loss:mean(rows.map(r=>loss(r.p[name],r.y[name]))),
        reliability:bins.filter(b=>b.n).map(b=>({n:b.n,forecast:b.p/b.n,observed:b.y/b.n}))};
    }
    return ret;
  }
  function uncertainty(records,baseline,seed){
    const groups=new Map();
    for(let i=0;i<records.length;i++){
      const r=records[i],k=`${r.row.season}/${r.row.gw}`;
      if(!groups.has(k))groups.set(k,{sum:0,n:0,week:r.row.gw,season:r.row.season,cutoff:r.row.cutoff});
      const g=groups.get(k);g.sum+=Math.abs(r.error)-Math.abs(baseline[i].error);g.n++;
    }
    const order=[...groups.values()].sort((a,b)=>a.cutoff-b.cutoff), random=rng(seed);
    const strata=[...new Set(order.map(g=>g.season))].map(season=>order.filter(g=>g.season===season));
    const blocks=strata.map(s=>s.map((_,i)=>s.slice(i,i+4)).filter(b=>b.length===4&&b.every((g,j)=>g.week===b[0].week+j)));
    if(groups.size<8||blocks.some(b=>!b.length))return null;
    const draws=[];
    for(let j=0;j<600;j++){
      let sum=0,n=0;
      for(let s=0;s<strata.length;s++)for(let left=strata[s].length;left>0;){
        const b=blocks[s][Math.floor(random()*blocks[s].length)];
        const used=b.slice(0,left);for(const g of used){sum+=g.sum;n+=g.n;} left-=used.length;
      }
      draws.push(sum/n);
    }
    draws.sort((a,b)=>a-b);
    return {delta_mae:mean(records.map((r,i)=>Math.abs(r.error)-Math.abs(baseline[i].error))),low:draws[14],high:draws[584],blocks:groups.size};
  }
  function information(visits,validation,test,ranges,parameter,seed){
    const features={
      start:v=>v.history[0].started,
      availability:v=>v.row.availability_at<v.row.cutoff?v.row.availability:null,
      role:v=>v.history[0].role,
      performance:v=>Number.isFinite(v.history[0].past_performance)?
        (v.history[0].past_performance<=0?'low':v.history[0].past_performance>=6?'high':'middle'):null,
    };
    const scope=(values,feature)=>values.flatMap(v=>{
      const state=feature(v);
      return state===null||state===undefined?[]:[{...v,state,forecast:prediction('C',parameter,v.history).mean}];
    });
    const fit=visits.filter(v=>v.group===0&&v.row.known<ranges[1][0]);
    const offsetForecast=(v,offset,weight)=>Math.min(90,Math.max(0,v.forecast+weight*offset));
    return Object.fromEntries(Object.entries(features).flatMap(([name,feature])=>{
      const training=scope(fit,feature), grouped=new Map();
      for(const row of training){
        if(!grouped.has(row.state))grouped.set(row.state,[]);
        grouped.get(row.state).push(row.row.minutes-row.forecast);
      }
      const offsets=new Map([...grouped].filter(([,values])=>values.length>=20).map(([state,values])=>[state,mean(values)]));
      const comparable=items=>scope(items,feature).filter(v=>offsets.has(v.state));
      const tune=comparable(validation), held=comparable(test);
      if(offsets.size<2||tune.length<40||held.length<40)return [];
      const select=[0,.25,.5,.75,1].map(weight=>[weight,mean(tune.map(v=>(offsetForecast(v,offsets.get(v.state),weight)-v.row.minutes)**2))]);
      select.sort((a,b)=>a[1]-b[1]);
      const weight=select[0][0];
      const baseline=held.map(v=>({row:v.row,error:v.forecast-v.row.minutes}));
      const adjusted=held.map(v=>({row:v.row,error:offsetForecast(v,offsets.get(v.state),weight)-v.row.minutes}));
      const error=rows=>({mae:mean(rows.map(v=>Math.abs(v.error))),rmse:Math.sqrt(mean(rows.map(v=>v.error**2)))});
      return [[name,{n:held.length,weight,train:training.length,validation:tune.length,baseline:error(baseline),candidate:error(adjusted),
        paired:uncertainty(adjusted,baseline,seed)}]];
    }));
  }
  function evaluate(rows,{ranges=defaultRanges(rows),filters={},sampling={method:'all',count:1,seed:1},fixed={}}={}){
    checkRows(rows);validateRanges(ranges);
    require(new Set(rows.map(r=>r.kind)).size===1,'Syntetiske og empiriske rækker skal evalueres separat.');
    require(Object.keys(fixed).every(m=>Object.hasOwn(models,m)&&models[m].includes(fixed[m])),'Vælg en registreret parameter.');
    const pool=subset(rows,{seasons:filters.seasons,kind:filters.kind});
    const selected=sample(subset(rows,filters),sampling);
    const visits=walk(pool,selected,ranges);
    const validation=visits.filter(v=>v.group===1&&v.row.known<ranges[2][0]);
    const calibration=visits.filter(v=>v.group===2&&v.row.known<ranges[3][0]);
    const test=visits.filter(v=>v.group===3);
    require(validation.length&&calibration.length&&test.length,'Der mangler fælles rækker med forhistorie i validering, kalibrering eller test.');
    const trained=training(pool,ranges), population=probabilities(trained.population,trained.start);
    const results={}, raw={};
    const groupCounts=Array.from({length:4},(_,i)=>visits.filter(v=>v.group===i).length);
    for(const [model,grid] of Object.entries(models)){
      const errors=grid.map(param=>({param,rmse:Math.sqrt(mean(validation.map(v=>(prediction(model,param,v.history).mean-v.row.minutes)**2)))}));
      const sorted=[...errors].sort((a,b)=>a.rmse-b.rmse);
      const param=Object.hasOwn(fixed,model)?fixed[model]:sorted[0].param;
      const calRows=calibration.map(v=>({y:labels(v.row),p:probabilities(prediction(model,param,v.history,true).pmf,trained.start)}));
      const calibrated=(p,f)=>Object.fromEntries(metrics.map(name=>[name,p[name]===null?null:(1-f)*p[name]+f*population[name]]));
      const shrink=[0,.025,.05,.1,.2].map(f=>{
        const terms=calRows.flatMap(v=>{const p=calibrated(v.p,f);return metrics.flatMap(name=>v.y[name]===null||p[name]===null?[]:[loss(p[name],v.y[name])]);});
        return {f,loss:mean(terms)};
      }).sort((a,b)=>a.loss-b.loss)[0].f;
      const records=test.map(v=>{
        const result=prediction(model,param,v.history,true), distribution=scores(result.pmf,v.row.minutes);
        return {row:v.row,error:result.mean-v.row.minutes,median:Math.abs(distribution.median-v.row.minutes),
          crps:distribution.crps,p:calibrated(probabilities(result.pmf,trained.start),shrink),y:labels(v.row)};
      });
      results[model]={parameter:param,grid:errors,shrink,...summarize(records)};raw[model]=records;
    }
    for(const model of ['B','C','D']) results[model].paired=uncertainty(raw[model],raw.A,sampling.seed??1);
    const shared=test.map((v,i)=>[v.row,i]).filter(([r])=>r.reference&&r.reference.minutes===r.minutes&&r.reference.cutoff===r.cutoff);
    const reference=shared.length?Object.fromEntries([
      ...Object.keys(models).map(model=>[model,summarize(shared.map(([,i])=>raw[model][i]))]),
      ['reference',summarize(shared.map(([r])=>({row:r,error:r.reference.expected-r.minutes,median:null,crps:null,p:r.reference.p,y:labels(r)})))],
    ]):null;
    const supplemental=rows[0].kind==='empirical'?information(visits,validation,test,ranges,results.C.parameter,sampling.seed??1):{};
    return {schema:'fpl.model-lab.minimal-mm-result/1.0',selected:selected.length,train:trained.count,
      validation:validation.length,calibration:calibration.length,test:test.length,groupCounts,ranges,results,reference,supplemental,
      requestedRowIds:selected.map(key).sort(),scoredRowIds:test.map(v=>key(v.row)).sort(),
      coverage:Object.fromEntries(['minutes','started','position','role','age','formation','sub_on','sub_off','availability','injury_duration','return_state','suspension',
        'club_change','registration','rest_days','extra_competitions','international','manager_change','past_performance'].map(field=>[
        field,selected.filter(r=>r[field]!==undefined&&r[field]!==null).length]))};
  }
  return {schema,day,key,rng,models,subset,sample,defaultRanges,checkRows,evaluate,prediction};
})();
if(typeof module!=='undefined')module.exports=MinimalMM;
