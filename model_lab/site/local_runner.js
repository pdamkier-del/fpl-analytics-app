'use strict';

window.LabRunner=(()=>{
  // The token is issued in the local terminal. Keep it out of request URLs
  // and strip the fragment before the application starts routing.
  const localhost=location.hostname==='127.0.0.1'&&location.protocol==='http:';
  const fragment=localhost?location.hash.match(/^#runner=([A-Za-z0-9_-]{43})$/):null;
  if(fragment){
    sessionStorage.setItem('fpl.model-lab.runner',fragment[1]);
    history.replaceState(history.state,'',location.pathname+location.search);
  }
  const token=localhost?sessionStorage.getItem('fpl.model-lab.runner'):null;
  const supports=Boolean(token&&globalThis.crypto?.subtle);

  async function fetchRunner(path,method='GET',body){
    const reply=await fetch('/model-lab-runner/v1/'+path,{method,cache:'no-store',
      headers:{'Authorization':'Bearer '+token,...(body?{'Content-Type':'application/json'}:{})},
      body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(15000)});
    const result=await reply.json();
    if(!reply.ok) throw new Error(reply.status===401?'Åbn adressen fra den lokale runner igen.':
      reply.status===409?'En anden beregning kører i dit arbejdsområde.':result.error);
    return result;
  }

  async function verifiedResult(job,info){
    if(job.status!=='complete')throw new Error('Forsøget har ingen fuldført beregning.');
    const receipt={envelope:job.envelope,publicKey:info.publicKey};
    return [await ModelWorkspace.restoreSigned(receipt),receipt,job.id];
  }
  async function readJob(id){
    if(!/^[a-f0-9]{64}$/.test(id))throw new Error('Ugyldig kørselsidentitet.');
    const [job,info]=await Promise.all([fetchRunner('jobs/'+id),fetchRunner('info')]);
    return verifiedResult(job,info);
  }
  function notes(id,note){
    return fetchRunner('jobs/'+id+'/notes',note?'POST':'GET',note);
  }
  function controls(method,makeRequest,accept,{label='Kør beregning',historical=false}={}){
    if(!supports) return null;
    const message=el('span','','run-state');
    message.setAttribute('role','status');
    let active=null,retry=false;
    const stop=button('Afbryd',async()=>{
      if(!active)return;
      stop.disabled=true;
      try{await fetchRunner('jobs/'+active,'DELETE');}
      catch(error){message.textContent=error.message;stop.disabled=false;}
    });
    stop.hidden=true;
    const go=button(label,async()=>{
      go.disabled=true;
      try{
        const request=makeRequest();
        const info=await fetchRunner('info');
        if(historical&&!info.historical)throw new Error('Tilføj de verificerede oktoberarkiver i runnerens opsætning.');
        let job=await fetchRunner('jobs','POST',{method,request,retry});
        const cached=job.status==='complete';
        active=job.id;
        while(job.status==='running'){
          stop.hidden=false;
          message.textContent='Beregner på denne computer …';
          await new Promise(resolve=>setTimeout(resolve,750));
          job=await fetchRunner('jobs/'+job.id);
        }
        retry=job.status!=='complete';
        if(retry){
          const states={failed:'Beregningen fejlede.',cancelled:'Beregningen blev afbrudt.',
            interrupted:'Den tidligere beregning blev afbrudt.',timeout:'Beregningen nåede tidsgrænsen.'};
          throw new Error((states[job.status]||'Ingen gyldig kvittering.')+' Tryk igen for at prøve på ny.');
        }
        await accept(...await verifiedResult(job,info));
        message.textContent=(cached?'Gemte resultater genindlæst':'Beregning gennemført')+' · signatur verificeret.';
      } catch(error){message.textContent=error.message;}
      finally{active=null;stop.hidden=true;stop.disabled=false;go.disabled=false;}
    });
    go.classList.add('primary');
    return add(el('div',undefined,'actions runner-actions'),go,stop,message);
  }
  return {supports,controls,readJob,notes,experiments:()=>fetchRunner('jobs')};
})();
