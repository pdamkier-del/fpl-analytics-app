'use strict';
importScripts('minimal-mm.js','mm-generator.js');
self.onmessage=({data})=>{
  try {
    if(data.method==='generate') self.postMessage({id:data.id,bundle:MinuteGenerator.generate(data.config)});
    else if(data.method==='evaluate') self.postMessage({id:data.id,report:MinimalMM.evaluate(data.rows,data.options)});
    else throw new Error('Ukendt beregningsmetode.');
  } catch(error) {self.postMessage({id:data.id,error:error.message});}
};
