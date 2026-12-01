'use strict';

const ExperimentContracts=(()=>{
  const hash=async raw=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(raw))),
    b=>b.toString(16).padStart(2,'0')).join('');
  const checksum=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
  const closed=['complete','rejected','failed','timeout','cancelled','not_run'];
  const transitions={none:['planned'],planned:['running','rejected','not_run'],running:['complete','failed','timeout','cancelled']};
  const sourceKeys=['gw','origin','cutoff','deadline','inputs','cohort','forecast','eligible','matched'];
  const historicalTargets=['start','zero','minutes','points'];
  const metrics={start:['brier','log_loss'],zero:['probability','brier','log_loss'],minutes:['mae','rmse','bias'],points:['mae','rmse','bias']};
  const response=['transfers','hits','free_transfers','squad_changes','xp','uncertainty'];
  const average=rows=>rows.length?rows.reduce((total,x)=>total+x,0)/rows.length:null;
  const near=(a,b)=>a===b||Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=1e-10+Math.abs(a)*1e-14;
  function rowsOf(history,weeks) {
    return history.rows.filter(row=>weeks.includes(row[history.row_fields.indexOf('gw')]))
      .map((row,i)=>({...Object.fromEntries(history.row_fields.map((key,j)=>[key,row[j]])),i}));
  }
  async function log(data) {
    if(data?.schema!=='fpl.model-lab.experiment-log/1.0'||!checksum(data.id)||typeof data.manifest!=='string'||
      data.manifest.length>150000||await hash(data.manifest)!==data.id||!Array.isArray(data.events)||data.events.length>10000)
      throw new Error('Eksperimentets manifest stemmer ikke med kvitteringen.');
    const spec=JSON.parse(data.manifest);
    if(spec.schema!=='fpl.model-lab.experiment/1.0'||spec.track!=='model_lab'||
      !['mm','ts'].includes(spec.proposal?.kind)||!Array.isArray(spec.attempts)||
      spec.attempts.length<2||spec.attempts.length>12||spec.reference!==spec.attempts[0].request_id||
      spec.attempts.some((arm,i)=>arm.ordinal!==i||!checksum(arm.request_id))||
      new Set(spec.attempts.map(a=>a.request_id)).size!==spec.attempts.length)
      throw new Error('Forsøgsmanifestet har en ukendt model, reference eller konfigurationsliste.');
    const latest=new Map(),events=[];
    const digests=await Promise.all(data.events.map(hash));
    for(const [i,raw] of data.events.entries()) {
      const row=JSON.parse(raw);
      const old=latest.get(row.ordinal);
      const planned=spec.attempts[row.ordinal];
      const retry=Boolean(old&&row.status==='planned'&&closed.includes(old.status)&&old.status!=='complete');
      if(!planned||row.schema!=='fpl.model-lab.experiment-event/1.0'||row.experiment!==data.id||
        row.sequence!==i||row.previous!==(old?digests[old.sequence]:null)||row.request_id!==planned.request_id||
        row.try!==(old?.try??0)+Number(retry)||!retry&&!transitions[old?.status||'none']?.includes(row.status)||
        (row.status==='complete')!==checksum(row.artifact))
        throw new Error('Forsøgsloggens rækkefølge eller kørselsidentiteter afviger.');
      latest.set(row.ordinal,row);events.push(row);
    }
    const keys=Object.keys(data.output||{});
    if(latest.size!==spec.attempts.length||[...latest.values()].some(e=>!closed.includes(e.status))||
      data.evaluation?.schema!=='fpl.model-lab.experiment-evaluation/1.0'||data.evaluation.experiment!==data.id||
      !checksum(data.evaluation.id)||keys.length!==[...latest.values()].filter(e=>e.status==='complete').length||
      keys.some(key=>latest.get(Number(key))?.status!=='complete'||
        data.evaluation.artifacts?.[key]!==latest.get(Number(key)).artifact))
      throw new Error('Loggen mangler resultater eller afsluttende status for et planlagt forsøg.');
    return {data,spec,latest,events};
  }
  const score=(metric,p,y,epsilon)=>{
    if(metric==='probability') return p;
    const residual=p-y;
    if(metric==='brier'||metric==='rmse') return residual**2;
    if(metric==='mae') return Math.abs(residual);
    if(metric==='bias') return residual;
    const q=Math.min(1-epsilon,Math.max(epsilon,p));
    return -(y*Math.log(q)+(1-y)*Math.log1p(-q));
  };
  function summarize(doc,cohort,origins,name,epsilon) {
    const {data,spec}=doc;
    const [target,metric]=name.split('.');
    const axis=data.targets.indexOf(target);
    const arms=Object.keys(data.output);
    const prediction=(id,row)=>data.output[id]?.probabilities_and_means[row.i]?.[axis];
    const available=(id,row)=>row.values?.[target]&&Number.isFinite(prediction(id,row));
    const eligible=cohort.filter(row=>available('0',row));
    const common=eligible.filter(row=>arms.every(id=>available(id,row)));
    const n=origins.map(gw=>({gw,eligible:eligible.filter(row=>row.gw===gw).length,common:common.filter(row=>row.gw===gw).length}));
    const minimum=spec.proposal.minimum_coverage;
    const adequate=common.length>0&&n.every(row=>row.eligible>0&&row.common/row.eligible>=minimum);
    const full=arms.length===spec.attempts.length;
    const resultFor=(id,rows)=>{
      const value=average(rows.map(row=>score(metric,prediction(id,row),row.values[target].y,epsilon)));
      return value!==null&&metric==='rmse'?Math.sqrt(value):value;
    };
    const byWeek=Object.fromEntries(arms.map(id=>[id,origins.map(gw=>resultFor(id,common.filter(row=>row.gw===gw)))]));
    const scores=Object.fromEntries(arms.map(id=>[id,
      spec.proposal.aggregation==='micro'?resultFor(id,common):average(byWeek[id].filter(v=>v!==null))]));
    const counts=Object.fromEntries(arms.map(id=>[id,cohort.filter(row=>available(id,row)).length]));
    return {scores,byWeek,counts,n,eligible:eligible.length,common:common.length,adequate,full};
  }
  return {hash,checksum,log,rowsOf,summarize,near,sourceKeys,historicalTargets,metrics,response};
})();
