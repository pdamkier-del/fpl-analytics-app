'use strict';

window.LabRunner=(()=>{
  // The token is issued in the local terminal. Keep it out of request URLs
  // and strip the fragment before the application starts routing.
  const localhost=location.hostname==='127.0.0.1'&&location.protocol==='http:';
  const configured=document.querySelector('meta[name="model-lab-hosted-api"]')?.content;
  const hosted=!localhost&&/^https:\/\/[a-z0-9][a-z0-9-]*\.onrender\.com$/.test(configured||'');
  const hostedKey='fpl.model-lab.hosted-credential';
  const fragment=localhost?location.hash.match(/^#runner=([A-Za-z0-9_-]{43})$/):null;
  if(fragment){
    sessionStorage.setItem('fpl.model-lab.runner',fragment[1]);
    history.replaceState(history.state,'',location.pathname+location.search);
  }
  const token=localhost?sessionStorage.getItem('fpl.model-lab.runner'):hosted?sessionStorage.getItem(hostedKey):null;
  const supports=Boolean(token&&globalThis.crypto?.subtle);

  async function fetchRunner(path,method='GET',body){
    const reply=await fetch((hosted?configured:'')+'/model-lab-runner/v1/'+path,{method,cache:'no-store',credentials:'omit',
      headers:{'Authorization':'Bearer '+token,...(body?{'Content-Type':'application/json'}:{})},
      body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(15000)});
    const result=await reply.json();
    if(!reply.ok) throw new Error(reply.status===401?(hosted?'Kontrollér din forskeradgang.':'Åbn adressen fra den lokale runner igen.'):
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
        while(['running','queued'].includes(job.status)){
          stop.hidden=false;
          message.textContent=job.status==='queued'?'Afventer en ledig beregningsproces …':hosted?'Hosted beregning kører …':'Beregner på denne computer …';
          await new Promise(resolve=>setTimeout(resolve,hosted?4000:750));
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
  if(hosted){
    const mount=document.querySelector('#lab-hosted-access');
    mount.hidden=false;
    const action=document.createElement('button');
    if(supports){
      action.textContent='Log af forskerarkivet';
      action.onclick=()=>{
        sessionStorage.removeItem(hostedKey);
        sessionStorage.removeItem('fpl.model-lab.experiment-builder-function/1.0');
        location.reload();
      };
      mount.append(action);
    }else{
      const box=document.createElement('details'), summary=document.createElement('summary');
      summary.textContent='Forskeradgang til beregning';
      const input=document.createElement('input');
      input.type='password';input.autocomplete='off';input.setAttribute('aria-label','Forskeradgangsnøgle');
      const status=document.createElement('p');status.setAttribute('role','status');
      action.textContent='Forbind forskerarkiv';
      action.onclick=async()=>{
        const key=input.value.trim();
        if(!/^[A-Za-z0-9_-]{43}$/.test(key)){status.textContent='Indtast din forskeradgangsnøgle.';return;}
        const preview=document.body.classList.contains('formula-design');
        action.disabled=true;
        if(preview) status.textContent='Forbinder med forskerarkivet …';
        let response;
        try{
          response=await fetch(configured+'/model-lab-runner/v1/info',{credentials:'omit',cache:'no-store',
            headers:{Authorization:'Bearer '+key},signal:AbortSignal.timeout(preview?70000:15000)});
          if(!response.ok)throw new Error();
          sessionStorage.setItem(hostedKey,key);
          location.reload();
        }catch{
          status.textContent=preview&&response?.status!==401?'Forskerarkivet svarer ikke. Prøv forbindelsen igen.':
            'Forskerarkivet kunne ikke godkende forbindelsen.';
        }finally{action.disabled=false;}
      };
      box.append(summary,input,action,status);mount.append(box);
    }
  }
  const records=(kind,value)=>fetchRunner('records/'+kind,value?'POST':'GET',value);
  return {supports,hosted,controls,readJob,notes,records,experiments:()=>fetchRunner('jobs')};
})();
