// node tests/auto.test.js — checks automatic recognition on synthetic audio.
const fs=require('fs'),path=require('path'),assert=require('assert');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const core=html.split('// CORE_START')[1].split('// CORE_END')[0];
const {autoDecode,codes}=new Function(core+';return {autoDecode,codes};')();
const morse=Object.fromEntries(Object.entries(codes).map(([k,v])=>[v,k]));
let seed=1;const rnd=()=>(seed=(seed*48271)%2147483647)/2147483647-.5;
function synth(text,{unit,freq,amp=.3,noise=0,letter=3,word=7,jitter=0,lead=.4}){
  const out=[];const add=(units,on)=>{const n=Math.round(units*unit*(1+jitter*rnd()*2)*16000);for(let i=0;i<n;i++)out.push((on?amp*Math.sin(2*Math.PI*freq*out.length/16000):0)+noise*rnd()*2);};
  add(lead/unit,false);
  text.split(' ').forEach((w,wi)=>{if(wi)add(word,false);[...w].forEach((ch,ci)=>{if(ci)add(letter,false);[...morse[ch]].forEach((s,si)=>{if(si)add(1,false);add(s==='-'?3:1,true);});});});
  add(lead/unit,false);return Float32Array.from(out);
}
const msg='BALINT KESZ VAN A VACSORA';
const cases=[
  ['fast file',msg,{unit:.045,freq:700}],
  ['medium',msg,{unit:.08,freq:610}],
  ['Boffin pace',msg,{unit:.2,freq:610,letter:2.4}],
  ['slow',"SOS SOS",{unit:.4,freq:900}],
  ['high tone',msg,{unit:.07,freq:2800}],
  ['quiet with noise',msg,{unit:.1,freq:610,amp:.04,noise:.01}],
  ['hand keyed',msg,{unit:.18,freq:610,jitter:.15}],
  ['dashes only',"MOTTO",{unit:.12,freq:600}],
  ['dots only',"HESSE",{unit:.12,freq:600}],
  ['one word, slow letters',"SOS",{unit:.15,freq:610,letter:6}],
];
let failed=0;
for(const [name,text,o] of cases){
  const r=autoDecode(synth(text,o),true),got=r?r.text.trim():null;
  const ok=got===text;if(!ok)failed++;
  console.log(ok?'ok  ':'FAIL',name,ok?'':JSON.stringify({got,want:text,unit:r&&r.unit,freq:r&&r.freq}));
}
for(const [name,x] of [['silence',new Float32Array(48000)],['white noise',Float32Array.from({length:48000},()=>rnd()*.3)]]){
  const r=autoDecode(x,true);if(r){failed++;console.log('FAIL',name,JSON.stringify(r.text));}else console.log('ok  ',name);
}
assert.strictEqual(failed,0,failed+' case(s) failed');
