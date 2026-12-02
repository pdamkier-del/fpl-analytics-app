'use strict';

// The plot layer consumes explicit archive vectors or registered function values.
// Tables in the Explorer expose their underlying values independently of Canvas.
window.LabPlots = (() => {
  const colours = ['#286951','#a5582d','#79588b','#6f6540','#a53258','#345b60',
    '#334482','#6b542d','#49712a','#7f5044','#526a76','#655c80'];
  const comparisonColours = {reference:'#235d99',working:'#ad531b',delta:'#187e77'};
  const fmt = new Intl.NumberFormat('da-DK',{maximumFractionDigits:2});
  function setup(title, legend, description, draw) {
    const figure = document.createElement('figure'); figure.className = 'chart';
    const heading = document.createElement('h3'); heading.textContent = title;
    const chart = document.createElement('canvas');
    chart.setAttribute('role','img'); chart.setAttribute('aria-label',title+' · '+description);
    chart.textContent = title + '. ' + description;
    const names = document.createElement('div'); names.className = 'plot-legend';
    for (const [index,{name,role}] of legend.entries()) {
      const item = document.createElement('span'); item.className='plot-key'; item.textContent=name;
      if(role) item.dataset.series=role;
      else item.style.setProperty('--plot-key-color',colours[index%colours.length]);
      names.append(item);
    }
    const caption = document.createElement('figcaption'); caption.textContent = description;
    figure.append(heading,names,chart,caption);
    let last = 0;
    const observer = new ResizeObserver(() => {
      if (!chart.isConnected) {observer.disconnect(); return;}
      const width = Math.floor(chart.clientWidth);
      if (width < 60 || width === last) return;
      last = width;
      const height = chart.clientHeight, ratio = Math.min(window.devicePixelRatio || 1, 2);
      chart.width = width*ratio; chart.height = height*ratio;
      const context = chart.getContext('2d'); context.scale(ratio,ratio);
      context.font = '10px system-ui';
      draw(context,width,height);
    });
    observer.observe(chart);
    return figure;
  }
  function scale(ctx,w,h, min,max,xCaption,yCaption,ticks,formatTick=fmt) {
    const grid=Array.from({length:5},(_,i)=>min+(max-min)*i/4);
    const labels=grid.map(v=>formatTick.format(v));
    const left=Math.max(38,Math.ceil(Math.max(...labels.map(label=>ctx.measureText(label).width)))+7);
    const right=w-20, top=17, bottom=h-29;
    const y = (v) => bottom - (v-min)/(max-min)*(bottom-top);
    const x = (v) => left + v*(right-left);
    ctx.strokeStyle='#d9e5d9'; ctx.fillStyle='#426055'; ctx.textAlign='right';
    for (const [i,v] of grid.entries()) {
      const py=y(v);
      ctx.beginPath();ctx.moveTo(left,py);ctx.lineTo(right,py);ctx.stroke();
      ctx.fillText(labels[i],left-4,py+3);
    }
    ctx.textAlign='left';ctx.fillText(yCaption,left,9);
    ctx.textAlign='center';
    for (const [v,label] of ticks) ctx.fillText(label,x(v),bottom+13);
    ctx.fillText(xCaption,(left+right)/2,h-2);
    return {x,y,top,bottom,left,right};
  }
  function line(title, series, labels, description, xLabel='GW', yLabel='Værdi', {xValues,tight=false}={}) {
    const values = series.flatMap(row=>row.values).filter(Number.isFinite);
    if (!values.length) return null;
    const low=Math.min(...values), high=Math.max(...values);
    const padding=Math.max((high-low)*.08,Math.abs(high)*1e-4,1e-6);
    const min=tight?low-padding:Math.min(0,low), max=tight?high+padding:Math.max(1,high);
    return setup(title,series,description,(ctx,w,h)=>{
      const last=Math.max(labels.length-1,1);
      const position=xValues&&xValues.length>1?
        i=>(xValues[i]-xValues[0])/(xValues.at(-1)-xValues[0]):i=>i/last;
      const ticks=labels.map((v,i)=>[position(i),v]).filter((_,i)=>!(i%Math.max(1,Math.ceil(labels.length/5))) || i===last);
      const precision=tight?new Intl.NumberFormat('da-DK',{maximumFractionDigits:Math.min(7,Math.max(2,
        Math.ceil(-Math.log10(max-min))+1))}):fmt;
      const plot=scale(ctx,w,h,min,max,xLabel,yLabel,ticks,precision);
      series.forEach((row,index)=>{
        ctx.strokeStyle=ctx.fillStyle=comparisonColours[row.role]||colours[index%colours.length];ctx.lineWidth=2;
        ctx.setLineDash(row.role==='working'?[6,4]:row.role==='delta'?[2,3]:[]);
        ctx.beginPath();let open=false;
        row.values.forEach((v,i)=>{
          if (!Number.isFinite(v)) {open=false;return;}
          const x=plot.x(position(i)), y=plot.y(v);
          if (open) ctx.lineTo(x,y); else ctx.moveTo(x,y);
          open=true;
        });
        ctx.stroke();
        row.values.forEach((v,i)=>{if(Number.isFinite(v)){ctx.beginPath();ctx.arc(plot.x(position(i)),plot.y(v),2.6,0,Math.PI*2);ctx.fill();}});
      });
      ctx.setLineDash([]);
    });
  }
  function distribution(title, series, description, xLabel) {
    const nonempty = series.filter(s=>s.values.some(v=>Number.isFinite(v[1])));
    if (!nonempty.length) return null;
    const range = nonempty.flatMap(r=>r.values.map(v=>v[0]));
    const low=Math.min(...range), high=Math.max(...range), span=Math.max(high-low,1);
    const max=Math.max(.01,...nonempty.flatMap(r=>r.values.map(v=>v[1])));
    return setup(title,nonempty,description,(ctx,w,h)=>{
      const ticks = [...new Set([low,Math.round(low+.25*span),Math.round(low+.5*span),Math.round(low+.75*span),high])];
      const plot=scale(ctx,w,h,0,max,xLabel,'Andel',ticks.map(v=>[(v-low+.5)/(span+1),fmt.format(v)]));
      const bar=(plot.right-plot.left)/(span+1)/nonempty.length;
      nonempty.forEach((row,index)=>{
        ctx.fillStyle=comparisonColours[row.role]||colours[index%colours.length];
        row.values.forEach(([key,mass])=>{
          const x=plot.x((key-low)/(span+1))+bar*index, y=plot.y(mass);
          if(mass>0) ctx.fillRect(x,y,Math.max(1,bar-.4),plot.bottom-y);
        });
      });
    });
  }
  function frequencies(draws) {
    const counts = new Map();
    for(const value of draws) counts.set(value,(counts.get(value)||0)+1);
    return [...counts].sort((a,b)=>a[0]-b[0]).map(([v,n])=>[v,n/draws.length]);
  }
  function scatter(title, pairs, description, xLabel, yLabel) {
    if(!pairs.length) return null;
    const xAll=pairs.map(r=>r[0]), yAll=pairs.map(r=>r[1]);
    const xLow=Math.min(0,...xAll), xHigh=Math.max(1,...xAll), xSpan=xHigh-xLow;
    return setup(title,[],description,(ctx,w,h)=>{
      const plot=scale(ctx,w,h,Math.min(0,...yAll),Math.max(1,...yAll),xLabel,yLabel,
        [0,.25,.5,.75,1].map(f=>[f,fmt.format(xLow+f*xSpan)]));
      const counts=new Map();
      for(const row of pairs){const key=JSON.stringify(row);counts.set(key,(counts.get(key)||0)+1);}
      ctx.fillStyle='#2a6b55b5';
      for(const [key,n] of counts){const [x,y]=JSON.parse(key);ctx.beginPath();ctx.arc(plot.x((x-xLow)/xSpan),plot.y(y),2+Math.min(7,Math.sqrt(n)),0,Math.PI*2);ctx.fill();}
    });
  }
  function correlation(a,b) {
    if(a.length!==b.length || a.length<2) return null;
    const mean = (v)=>v.reduce((sum,value)=>sum+value,0)/v.length;
    const x = mean(a), y = mean(b);
    let xx=0,yy=0,xy=0;
    a.forEach((value,i)=>{const u=value-x,v=b[i]-y;xx+=u*u;yy+=v*v;xy+=u*v;});
    return xx && yy ? xy/Math.sqrt(xx*yy) : null;
  }
  function surface(title,grid,xValues,yValues,description,xLabel,yLabel,unit,contours=false) {
    const values=grid.flat().filter(Number.isFinite);
    const min=Math.min(...values),max=Math.max(...values);
    const levels=contours&&max>min?[.25,.5,.75].map(fraction=>min+fraction*(max-min)):[];
    return setup(title,[{name:`${fmt.format(min)}–${fmt.format(max)} ${unit}`},
      ...(levels.length?[{name:'Konturer · '+levels.map(v=>fmt.format(v)).join(' / ')}]:[])],description,(ctx,w,h)=>{
      const axis=scale(ctx,w,h,yValues[0],yValues.at(-1),xLabel,yLabel,
        [0,Math.floor(xValues.length/2),xValues.length-1].map(i=>[(i+.5)/xValues.length,fmt.format(xValues[i])]));
      const dx=(axis.right-axis.left)/xValues.length,dy=(axis.bottom-axis.top)/yValues.length;
      const point=(i,j)=>[axis.left+(i+.5)*dx,axis.bottom-(j+.5)*dy];
      for(const [j,row] of grid.entries()) for(const [i,value] of row.entries()) {
        const [x,y]=point(i,j);
        const fraction=Number.isFinite(value)?(value-min)/(max-min||1):null;
        ctx.fillStyle=fraction===null?'#e1e5eb':`hsl(208 55% ${94-60*fraction}%)`;
        ctx.fillRect(x-dx/2,y-dy/2,dx+.5,dy+.5);
      }
      ctx.strokeStyle='#293c52';ctx.lineWidth=1.2;
      for(const level of levels) for(let j=0;j<yValues.length-1;j++) for(let i=0;i<xValues.length-1;i++) {
        const corners=[[i,j],[i+1,j],[i+1,j+1],[i,j+1]];
        const zs=corners.map(([x,y])=>grid[y][x]);
        if(!zs.every(Number.isFinite)) continue;
        const intersections=[];
        for(let side=0;side<4;side++) {
          const next=(side+1)%4;
          if((zs[side]<level)===(zs[next]<level)) continue;
          const start=point(...corners[side]),end=point(...corners[next]);
          const t=(level-zs[side])/(zs[next]-zs[side]);
          intersections.push(start.map((value,axis)=>value+t*(end[axis]-value)));
        }
        for(let k=0;k+1<intersections.length;k+=2) {
          ctx.beginPath();ctx.moveTo(...intersections[k]);ctx.lineTo(...intersections[k+1]);ctx.stroke();
        }
      }
    });
  }
  return {line,distribution,frequencies,scatter,correlation,surface};
})();
