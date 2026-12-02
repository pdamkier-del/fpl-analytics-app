'use strict';

// Synthetic calendar and squad process. It never calls a forecasting model.
const MinuteGenerator=(()=>{
  const lab=typeof module==='undefined'?MinimalMM:require('./minimal-mm.js');
  const day=lab.day;
  const regimes={G1:[.07,0,0,0],G2:[.65,0,0,0],G3:[.21,1,0,0],G4:[.12,0,1,0],G5:[.23,0,0,1],G6:[.55,1,1,1]};
  const slots=[['GK',2],['DEF',7],['MID',8],['FWD',6]];
  const formations=[[1,4,4,2],[1,4,3,3],[1,3,5,2]];
  const exposure={match:0.020,training:0.003}; // Scenario hazards per exposure hour, not player estimates.
  const risk=(lambda,hours)=>-Math.expm1(-lambda*hours);
  function generate({regime='G1',seed=1,weeks=38,stress=false}={}){
    if(!Object.hasOwn(regimes,regime)||!Number.isInteger(weeks)||weeks<12||weeks>60||
       !Number.isInteger(seed)||seed<0||seed>0xffffffff||typeof stress!=='boolean') throw new Error('Ugyldig generatoropsætning.');
    const [rotation,breaks,injuries,load]=regimes[regime], random=lab.rng(seed);
    const audit={fixtures:0,match_injuries:0,training_injuries:0,right_censored:0,brackets:0,forced_shortage:0,
      manager_breaks:0,suspensions:0,match_hours:0,training_hours:0,illegal:0};
    const season=`synt-${regime}-${seed}-${stress?'holdout':'base'}`;
    const clubs=Array.from({length:8},(_,team)=>({id:String(team+1),players:slots.flatMap(([pos,n])=>Array.from({length:n},(_,i)=>({
      id:`${season}/${team+1}/${pos}${i+1}`,position:pos,ability:1-i/Math.max(1,n-1),bias:0,
      rosterOrder:0,hurt:-Infinity,suspended:0,minutes:0,lastPlay:-Infinity,yellows:0}))),formation:0}));
    const order=clubs.slice(), rows=[]; let now=Date.UTC(2030,7,10,14), last=now-7*day;
    function injury(p,type){
      audit[type==='match'?'match_injuries':'training_injuries']++;
      p.hurt=now+Math.round(2-9*Math.log(1-random())*(stress?1.5:1))*day;
    }
    function play(club,gw,fixture){
      const rest=Math.round((now-last)/day);
      if(breaks&&(gw===Math.round(weeks*(stress?.62:.46)))){
        club.formation=(club.formation+1)%formations.length;
        for(const p of club.players)p.bias=(random()-.5)*(stress?1.1:.88);
        audit.manager_breaks++;
      }
      for(const p of club.players){
        p.bias=.96*p.bias+(random()-.5)*.032;
        p.rosterOrder=p.ability+p.bias+rotation*(random()-.5)*(stress?1.42:1)-
          (load?.18*Math.min(1,p.minutes/90)*Math.max(0,6-rest):0)-(injuries&&now-p.hurt<7*day?.12:0);
        if(injuries&&p.hurt<=now){
          const trainingHours=Math.max(0,rest-2)*1.25;
          audit.training_hours+=trainingHours;
          if(random()<risk(exposure.training,trainingHours*(stress?1.3:1)))injury(p,'training');
        }
      }
      const eligible=p=>p.hurt<=now&&p.suspended===0;
      const eleven=[],reserve=[];
      for(const [i,[position]] of slots.entries()){
        const members=club.players.filter(p=>p.position===position&&eligible(p)).sort((a,b)=>b.rosterOrder-a.rosterOrder);
        const quantity=formations[club.formation][i];
        // Youth registration under extreme synthetic shortages. No injured player is marked fit.
        for(let n=members.length;n<quantity;n++){
          audit.forced_shortage++;
          members.push({id:`${season}/${club.id}/academy-${position}-${n}`,position,minutes:0,yellows:0,hurt:-Infinity,suspended:0});
        }
        eleven.push(...members.slice(0,quantity));reserve.push(...members.slice(quantity));
      }
      const minutes=new Map(eleven.map(p=>[p,90]));
      const subs=new Map();const replaceable=eleven.filter(p=>p.position!=='GK').sort((a,b)=>a.rosterOrder-b.rosterOrder);
      const windows=[57,68,80];let substitutions=0;
      for(const [i,window] of windows.entries()) for(let n=0;n<(i===2?1:2);n++){
        if(random()>.86)continue;
        const target=replaceable.find(p=>reserve.some(q=>q.position===p.position));
        if(!target) continue;
        const index=reserve.findIndex(q=>q.position===target.position);
        const [incoming]=reserve.splice(index,1);
        replaceable.splice(replaceable.indexOf(target),1);
        minutes.set(target,window);minutes.set(incoming,90-window);
        subs.set(target,{sub_off:window});subs.set(incoming,{sub_on:window});substitutions++;
      }
      if(eleven.length!==11||substitutions>5||[...minutes.values()].reduce((a,b)=>a+b,0)!==990) throw new Error('Generatorbrud på holdrestriktion.');
      for(const p of new Set([...club.players,...eleven])){
        const observed=minutes.get(p)||0, started=Number(eleven.includes(p));
        rows.push({season,kind:'synthetic',fixture,player:p.id,name:p.id.split('/').at(-1),team:club.id,
          position:p.position,gw,kickoff:now,cutoff:now-90*60000,known:now+4*3600000,minutes:observed,started,
          rest_days:rest,...subs.get(p)});
        if(p.suspended>0)p.suspended--;
        p.minutes=observed;
        if(observed){
          p.lastPlay=now;audit.match_hours+=observed/60;
          if(injuries&&random()<risk(exposure.match,observed/60*(stress?1.28:1))) injury(p,'match');
          if(injuries&&random()<.16*observed/90){
            p.yellows++;
            if(p.yellows===5){p.suspended=1;p.yellows=0;audit.suspensions++;}
          }
        }
      }
    }
    for(let gw=1;gw<=weeks;gw++){
      for(let p=0;p<4;p++){
        const id=`${season}/match-${gw}-${p}`;play(order[p],gw,id);play(order[7-p],gw,id);audit.fixtures++;
      }
      order.splice(1,0,order.pop());last=now;
      now+=(load&&gw%3===0?(stress?2:3):7)*day;
    }
    audit.right_censored=clubs.flatMap(c=>c.players).filter(p=>p.hurt>last).length;
    return {schema:lab.schema,dataset:season,kind:'synthetic',generator:{regime,seed,weeks,stress,exposure},audit,rows};
  }
  return {generate,risk,regimes};
})();
if(typeof module!=='undefined')module.exports=MinuteGenerator;
