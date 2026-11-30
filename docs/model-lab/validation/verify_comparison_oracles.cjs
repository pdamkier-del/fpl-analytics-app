'use strict';
// Self-checks synthetic test data with an independent, deliberately small oracle.
// This is not a production evaluator and does not test the actual Model Lab integration.
const fs = require('node:fs');
const path = require('node:path');
function verify(f) {
 const assert=(cond,msg)=>{if(!cond)throw Error(msg)};
 const near=(a,b,msg)=>assert(a===null||b===null?a===b:Math.abs(a-b)<1e-12,msg+": "+a+" != "+b);
 const clone=x=>JSON.parse(JSON.stringify(x));
 const key=r=>JSON.stringify([r.season,r.origin_id,r.target_gw,r.entity_scope,r.player,r.fixture,r.target_id]);
 const labelKey=r=>JSON.stringify([r.label_id,r.label_revision]);
 const counts={paired:0,negative:0,scenario:0};
 function checkPairs(reference,working,labels,filter={}) {
  const idx=rows=>{const m=new Map();for(const r of rows){const k=key(r);assert(!m.has(k),"duplicate");assert(r.unit==="probability","unit");assert(r.entity_scope==="player_fixture","grain");assert(typeof r.prediction==="number"&&Number.isFinite(r.prediction)&&r.prediction>=0&&r.prediction<=1,"probability");m.set(k,r)}return m};
  const lhs=idx(reference),rhs=idx(working),ys=new Map(labels.map(r=>[labelKey(r),r]));
  const pairs=[];for(const [k,a] of lhs){if(!Object.entries(filter).every(([p,v])=>a[p]===v))continue;const b=rhs.get(k);if(!b)continue;const y=ys.get(labelKey(a));if(!y||!y.final||labelKey(a)!==labelKey(b))continue;pairs.push([a,b,y.value]);}
  const out={n:pairs.length};
  for(const metric of ["brier","log_loss"]){const score=(r,y)=>{const p=r.prediction;if(metric==="brier")return (p-y)*(p-y);const q=Math.min(1-1e-6,Math.max(1e-6,p));return -y*Math.log(q)-(1-y)*Math.log1p(-q)};
    const mean=i=>pairs.length?pairs.reduce((acc,p)=>acc+score(p[i],p[2]),0)/pairs.length:null;
    const a=mean(0),b=mean(1);out[metric]={reference:a,working:b,delta:a===null?null:b-a};}
  return {ids:pairs.map(p=>p[0].id),scores:out};
 }
 for(const c of f.cases){
  let a=clone(f.reference),b=clone(f.working);
  if(c.mutation?.remove_id)b=b.filter(r=>r.id!==c.mutation.remove_id);
  if(c.mutation?.copy_reference_predictions)b=b.map(r=>({...r,prediction:a.find(x=>x.id===r.id).prediction}));
  const result=checkPairs(a,b,f.labels,c.filter);
  assert(JSON.stringify(result.ids.slice().sort())===JSON.stringify(c.matched_ids.slice().sort()),c.id+" IDs");
  assert(result.scores.n===c.expected.n,c.id+" N");
  for(const metric of ["brier","log_loss"])for(const field of ["reference","working","delta"])near(result.scores[metric][field],c.expected[metric][field],c.id+" "+metric+" "+field);
  if(c.coverage!==undefined){const eligible=a.filter(r=>Object.entries(c.filter).every(([p,v])=>r[p]===v)).length;assert(eligible===c.eligible,c.id+" eligible");near(result.scores.n/eligible,c.coverage,c.id+" coverage");assert(eligible-result.scores.n===c.excluded,c.id+" excluded");}
  counts.paired++;
 }
 for(const c of f.invalid_cases){
  const a=clone(f.reference),b=clone(f.working),labels=clone(f.labels),m=c.mutation;
  if(m.duplicate_id)b.push(clone(b.find(r=>r.id===m.duplicate_id)));
  else if(m.label)Object.assign(labels.find(r=>r.label_id===m.label),m.replace);
  else Object.assign(b.find(r=>r.id===m.row),m.replace);
  let result,error;try{result=checkPairs(a,b,labels,{origin_gw:6})}catch(e){error=e.message}
  if(["duplicate","unit_mismatch","grain_mismatch","invalid_probability"].includes(c.id)){
    const expected={duplicate:"duplicate",unit_mismatch:"unit",grain_mismatch:"grain",invalid_probability:"probability"}[c.id];assert(error===expected,c.id+" rejection");
  }else if(c.id==="cohort_drift"){const subset=checkPairs(a,b,labels,{origin_gw:6,role:"rotation"});assert(subset.ids.includes("r2")&&subset.scores.n===2,c.id+" fixed cohort");}
  else {assert(!error&&result.scores.n===2&&!result.ids.includes("r1"),c.id+" exclusion");}
  counts.negative++;
 }
 const s=f.scenario_cases,j=s.joint_team_total;
 const sums=j.player_A.map((x,i)=>x+j.player_B[i]);
 const mean=x=>x.reduce((a,b)=>a+b,0)/x.length;
 const variance=x=>mean(x.map(v=>(v-mean(x))**2));
 assert(JSON.stringify(sums)===JSON.stringify(j.expected.sum_draws),"joint sums");near(mean(sums),j.expected.mean,"joint mean");near(variance(sums),j.expected.population_variance,"joint variance");near(variance(j.player_A)+variance(j.player_B),j.expected.incorrect_independence_variance,"independent variance");counts.scenario++;
 const e=s.empirical_law;
 near(mean(e.draws),e.expected.mean,"empirical mean");const p=mean(e.draws.map(v=>Number(v>=5)));near(p,e.expected.p_ge_5,"threshold");near((p-1)**2,e.expected.brier_ge_5,"threshold Brier");near(mean(e.draws.map(v=>Math.abs(v-e.outcome)))-.5*mean(e.draws.flatMap(v=>e.draws.map(w=>Math.abs(v-w)))),e.expected.crps,"CRPS");counts.scenario++;
 near(s.double_gw.fixture_points.reduce((a,b)=>a+b,0),s.double_gw.expected_week_points,"DGW");assert(s.double_gw.weekly_record_count===1,"DGW single aggregate");counts.scenario++;
 assert(s.blank_gw.fixture_ids.length===s.blank_gw.fixture_record_count&&s.blank_gw.eligible_start_labels===0&&s.blank_gw.expected_week_points===0,"BGW");counts.scenario++;
 assert(s.missing_fixture.fixture_points.some(v=>v===null)&&s.missing_fixture.expected_week_points===null,"missing fixture");counts.scenario++;
 const d=s.probability_delta,delta=d.working-d.reference;near(delta,d.expected.absolute,"absolute delta");near(100*delta,d.expected.percentage_points,"pp");near(100*delta/d.reference,d.expected.relative_percent,"relative delta");counts.scenario++;
 assert(s.zero_ref.reference===0&&s.zero_ref.expected.relative_percent===null,"zero denominator");near(s.zero_ref.working-s.zero_ref.reference,s.zero_ref.expected.absolute,"zero delta");counts.scenario++;
 assert(s.paired_eligibility.same_seed&&!s.paired_eligibility.compatible_draw_identity&&s.paired_eligibility.expected==="marginal_only_no_paired_draw_delta","draw pairing policy");counts.scenario++;
 assert(JSON.stringify(s.different_objectives.reference_weights)!==JSON.stringify(s.different_objectives.working_weights)&&s.different_objectives.expected==="display_separately_no_performance_delta","TS comparison policy");counts.scenario++;
 return counts;
}
const fixture=JSON.parse(fs.readFileSync(path.join(__dirname,'comparison_oracles.json'),'utf8'));
console.log(JSON.stringify(verify(fixture)));
