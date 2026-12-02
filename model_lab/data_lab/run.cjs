'use strict';

const fs=require('node:fs');
const path=require('node:path');
const zlib=require('node:zlib');
const crypto=require('node:crypto');
const MM=require('../site/minimal-mm.js');
const G=require('../site/mm-generator.js');
const hash=data=>crypto.createHash('sha256').update(data).digest('hex');

function run(bundle, options={}){
  const result=MM.evaluate(bundle.rows,options);
  const {requestedRowIds,scoredRowIds,...scores}=result;
  return {dataset:bundle.dataset,kind:bundle.kind,generator:bundle.generator??null,audit:bundle.audit??null,
    requested_sha256:hash(JSON.stringify(requestedRowIds)),scored_sha256:hash(JSON.stringify(scoredRowIds)),
    ...scores};
}
function read(root,filename){
  const data=fs.readFileSync(path.join(root,filename));
  const payload=JSON.parse(zlib.gunzipSync(data));
  if(payload.schema!==MM.schema) throw new Error('Unsupported data schema');
  return [payload,hash(data)];
}
function main(root,out){
  const registry=JSON.parse(fs.readFileSync(path.join(root,'registry.json')));
  const empirical=registry.datasets.map(dataset=>{
    const [payload,sha]=read(root,dataset.projected_file);
    if(sha!==dataset.sha256)throw new Error('Data registry checksum mismatch');
    const sampling={method:'all',count:1,seed:1729};
    const evaluated=run(payload,{sampling});
    const early=payload.rows.filter(row=>row.cutoff<evaluated.ranges[3][0]);
    console.log(dataset.season,evaluated.test,Object.fromEntries(Object.entries(evaluated.results).map(([m,v])=>[m,{
      parameter:v.parameter,rmse:Number(v.rmse.toFixed(5)),mae:Number(v.mae.toFixed(5)),crps:Number(v.crps.toFixed(5))}])));
    const fold=result=>({ranges:result.ranges,test:result.test,scored_sha256:result.scored_sha256,
      models:Object.fromEntries(Object.entries(result.results).map(([m,{parameter,rmse,mae}])=>[m,{parameter,rmse,mae}]))});
    const rolling=new Set(early.map(row=>row.cutoff)).size>=8?[fold(run({...payload,rows:early},{sampling}))]:[];
    return {...evaluated,rolling:[...rolling,fold(evaluated)],source_sha256:sha};
  });
  const development=G.generate({regime:'G6',seed:70378});
  const syntheticCalibration=run(development);
  const fixed=Object.fromEntries(['B','C','D'].map(model=>[model,syntheticCalibration.results[model].parameter]));
  const synthetic=Object.keys(G.regimes).map((regime,i)=>run(G.generate({regime,seed:200011+i,stress:true}),{
    fixed,sampling:{method:'all',count:1,seed:1729}}));
  const document={schema:'fpl.model-lab.data-laboratory-report/1.0',seed:1729,empirical,
    synthetic_development:{dataset:development.dataset,fixed},synthetic};
  fs.writeFileSync(out,JSON.stringify(document,null,2)+'\n');
}
if(require.main===module)main(...process.argv.slice(2));
module.exports={run,read};
