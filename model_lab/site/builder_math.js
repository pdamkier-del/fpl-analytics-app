'use strict';

const BuilderMath = (() => {
  const schema='fpl.model-lab.weight-function/1.0';
  const unitBases=['physical_minute','official_minute','gw','fpl_point','gbp_tenths_million','goal','assist','match'];
  const name=/^[A-Za-z][A-Za-z0-9_]{0,31}$/;
  const reserved=['k','exp','log','ln'];
  const functions={exp:'exp',log:'log',ln:'log'};
  const operations={'+':'add','-':'sub','*':'mul','/':'div','^':'pow'};
  const priorities={'+':1,'-':1,'*':2,'/':2,'^':4};
  const arity={add:2,sub:2,mul:2,div:2,pow:2,exp:1,log:1};
  const frozen=[1,.6,.36,.216,.1296,.07776];
  const constant=value=>({op:'const',value});
  const operation=(op,...args)=>({op,args});

  function parse(source) {
    if(source.length>600) throw new Error('Udtrykket er for langt.');
    const tokens=source.trim().match(/(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|[A-Za-z][A-Za-z0-9_]*|[^\s]/g)||[];
    if(tokens.length>192) throw new Error('Udtrykket har for mange symboler.');
    let next=0;
    function consume(expected) {
      if(tokens[next++]!==expected) throw new Error('Forventede '+expected+'.');
    }
    function expression(min,depth) {
      if(depth>32) throw new Error('Udtrykket er indlejret for dybt.');
      const token=tokens[next++];
      let tree;
      if(token==='(') {
        tree=expression(0,depth+1);
        consume(')');
      } else if(token==='-') {
        const value=expression(3,depth+1);
        tree=value.op==='const'?constant(-value.value):operation('sub',constant(0),value);
      } else if(token&&/^\d|^\.\d/.test(token)) {
        tree=constant(Number(token));
      } else if(Object.hasOwn(functions,token)) {
        consume('(');
        tree=operation(functions[token],expression(0,depth+1));
        consume(')');
      } else if(token&&name.test(token)) {
        tree={op:'symbol',name:token};
      } else {
        throw new Error('Forventede et tal, et symbol eller en matematisk funktion.');
      }
      while(Object.hasOwn(priorities,tokens[next])&&priorities[tokens[next]]>=min) {
        const op=tokens[next++];
        tree=operation(operations[op],tree,expression(priorities[op]+(op==='^'?0:1),depth+1));
      }
      return tree;
    }
    const result=expression(0,0);
    if(next!==tokens.length) throw new Error('Uventet symbol '+tokens[next]+'.');
    return result;
  }

  function unit(obj) {
    if(!obj||typeof obj!=='object'||Array.isArray(obj)) throw new Error('Ugyldig enhed.');
    const pairs=Object.entries(obj);
    if(pairs.some(([key,n])=>!unitBases.includes(key)||!Number.isInteger(n)||Math.abs(n)>16))
      throw new Error('Ukendt enhed eller for stor dimensionseksponent.');
    return Object.fromEntries(pairs.filter(([,power])=>power).sort());
  }
  const dimensionless=u=>Object.keys(u).length===0;
  function combine(a,b,sign) {
    const result={...a};
    for(const [key,n] of Object.entries(b)) result[key]=(result[key]||0)+sign*n;
    return unit(result);
  }
  function compile(expression,parameters,units) {
    const names=Object.keys(parameters);
    if(names.length>16||names.length!==Object.keys(units).length||
      names.some(key=>!name.test(key)||reserved.includes(key)||!Number.isFinite(parameters[key])||!Object.hasOwn(units,key)))
      throw new Error('Angiv højst 16 forskellige parametre med gyldige navne, tal og enheder.');
    const checked=Object.fromEntries(names.map(key=>[key,unit(units[key])]));
    const used=new Set();
    let nodes=0;
    function infer(node,depth) {
      if(++nodes>64||depth>12) throw new Error('Udtrykket er for stort eller for dybt.');
      const {op,value,name,args}=node;
      if(op==='const') {
        if(!Number.isFinite(value)||Math.abs(value)>1e100) throw new Error('Ugyldig konstant.');
        return {};
      }
      if(op==='symbol') {
        if(name==='k') return {};
        if(!Object.hasOwn(checked,name)) throw new Error('Ukendt symbol '+name+'.');
        used.add(name);
        return checked[name];
      }
      if(!Object.hasOwn(arity,op)||args?.length!==arity[op]) throw new Error('Ukendt funktion.');
      const [a,b]=args.map(arg=>infer(arg,depth+1));
      if(op==='add'||op==='sub') {
        if(JSON.stringify(a)!==JSON.stringify(b)) throw new Error('Addition og subtraktion kræver samme enhed.');
        return a;
      }
      if(op==='exp'||op==='log') {
        if(!dimensionless(a)) throw new Error('Eksponentialfunktion og logaritme kræver et dimensionsløst argument.');
        return {};
      }
      if(op==='mul'||op==='div') return combine(a,b,op==='mul'?1:-1);
      if(!dimensionless(b)) throw new Error('Eksponenten skal være dimensionsløs.');
      if(dimensionless(a)) return {};
      const n=args[1].value;
      if(args[1].op!=='const'||!Number.isInteger(n)||Math.abs(n)>8)
        throw new Error('Potenser af enheder kræver en heltallig eksponent fra −8 til 8.');
      return unit(Object.fromEntries(Object.entries(a).map(([key,v])=>[key,n*v])));
    }
    if(!dimensionless(infer(expression,0))) throw new Error('TS-vægten skal være dimensionsløs.');
    if(used.size!==names.length) throw new Error('Fjern ubrugte parametre.');
    const calculate={add:(a,b)=>a+b,sub:(a,b)=>a-b,mul:(a,b)=>a*b,div:(a,b)=>a/b,
      pow:(a,b)=>a**b,exp:Math.exp,log:Math.log};
    function value(node,k) {
      if(node.op==='const') return node.value;
      if(node.op==='symbol') return node.name==='k'?k:parameters[node.name];
      const result=calculate[node.op](...node.args.map(child=>value(child,k)));
      if(!Number.isFinite(result)) throw new Error('Ugyldigt numerisk domæne ved k = '+k+'.');
      return result===0?0:result;
    }
    let weights=frozen.map((_,k)=>value(expression,k));
    if(weights[0]!==1||weights.some((w,k)=>w<0||w>1||k&&w>weights[k-1]))
      throw new Error('Vægtene skal starte præcis ved 1 og være ikke-stigende i intervallet [0, 1].');
    if(weights.every((w,k)=>w===.6**k)&&expression.op==='pow'&&expression.args[0].name==='rho'&&expression.args[1].name==='k')
      weights=frozen.slice();
    return {function:{schema,expression,parameters,units:checked},weights};
  }

  function mathLabel(node) {
    const {op,value,name,args}=node;
    if(op==='const') return String(value);
    if(op==='symbol') return name.replaceAll('_','\\_');
    const [a,b]=args.map(mathLabel);
    if(op==='pow') return String.raw`\left(${a}\right)^{${b}}`;
    if(op==='div') return String.raw`\frac{${a}}{${b}}`;
    if(op==='exp'||op==='log') return (op==='exp'?'\\exp':'\\ln')+String.raw`\left(${a}\right)`;
    const sign={add:'+',sub:'-',mul:'\\cdot'}[op];
    return String.raw`\left(${a}${sign} ${b}\right)`;
  }
  function mathML(node) {
    const create=(tag,...children)=>{
      const result=document.createElementNS('http://www.w3.org/1998/Math/MathML',tag);
      result.append(...children);
      return result;
    };
    const operator=text=>create('mo',text);
    const grouped=content=>create('mrow',operator('('),content,operator(')'));
    function item({op,value,name,args}) {
      if(op==='const') return create('mn',String(value));
      if(op==='symbol') return create('mi',name);
      const [a,b]=args.map(item);
      if(op==='div') return create('mfrac',a,b);
      if(op==='pow') return create('msup',a,b);
      if(op==='exp'||op==='log') return create('mrow',create('mi',op==='exp'?'exp':'ln'),grouped(a));
      const sign={add:'+',sub:'−',mul:'·'}[op];
      return grouped(create('mrow',a,operator(sign),b));
    }
    return create('math',create('mi','w'),operator('('),create('mi','k'),operator(')'),operator('='),item(node));
  }
  return {parse,compile,mathLabel,mathML,unitBases};
})();
if(typeof module!=='undefined') module.exports=BuilderMath;
