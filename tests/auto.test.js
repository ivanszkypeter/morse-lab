// node tests/auto.test.js — checks automatic recognition on synthetic audio.
const fs=require('fs'),path=require('path'),assert=require('assert');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const core=html.split('// CORE_START')[1].split('// CORE_END')[0];
const {autoDecode,codes,LiveDecoder}=new Function(core+';return {autoDecode,codes,LiveDecoder};')();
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
  ['dashes only',"MOTTO",{unit:.12,freq:600}],
  ['dots only',"HESSE",{unit:.12,freq:600}],
  ['one word, slow letters',"SOS",{unit:.15,freq:610,letter:6}],
];
// A buzzer like the toy: many harmonics, mains hum, and loud wavering voices around the keying.
function toy(text,o){
  const key=synth(text,{unit:o.unit,freq:610,amp:1,lead:2.5});
  const x=new Float32Array(key.length);let on=0;
  for(let i=0;i<x.length;i++){
    if(i%32===0){let m=0;for(let j=i;j<Math.min(i+32,x.length);j++)m=Math.max(m,Math.abs(key[j]));on=m>.3?1:0;}
    const t=i/16000;let v=.012*Math.sin(2*Math.PI*250*t)+.002*rnd();
    if(on)for(const[h,a]of[[2,.01],[3,.04],[4,.015],[6,.012],[10,.02],[12,.03]])v+=a*Math.sin(2*Math.PI*204*h*t);
    if(t<1.5||i>x.length-24000){const f=300+90*Math.sin(2*Math.PI*3*t);const ph=2*Math.PI*(300*t-90/(2*Math.PI*3)*Math.cos(2*Math.PI*3*t));for(let h=1;h<9;h++)v+=.25/h*Math.sin(h*ph);}
    x[i]=v;
  }
  return x;
}
let failed=0;
for(const [name,unit] of [['toy buzzer with voices',.2],['fast toy buzzer',.1]]){
  const r=autoDecode(toy(msg,{unit}),true),got=r?r.text.trim():null;
  if(got!==msg){failed++;console.log('FAIL',name,JSON.stringify({got,unit:r&&r.unit,freq:r&&r.freq}));}else console.log('ok  ',name);
}
for(const [name,text,o] of cases){
  const r=autoDecode(synth(text,o),true),got=r?r.text.trim():null;
  const ok=got===text;if(!ok)failed++;
  console.log(ok?'ok  ':'FAIL',name,ok?'':JSON.stringify({got,want:text,unit:r&&r.unit,freq:r&&r.freq}));
}
// Hand keying as recorded from a child: pauses inside a letter stretch to .45 s, between letters .9-2.8 s.
{
  const times=[[2.3,3.1],[3.4,3.55],[3.75,3.9],[4.1,4.25],[6.3,6.5],[6.85,7.6],[10.4,10.6],[10.8,11.2],[11.65,11.85],[12.2,12.4],[14.7,14.9],[15.25,15.5],[16.4,16.9],[17.35,17.55],[19.2,20.05]];
  const x=Float32Array.from({length:21*16000},(_,i)=>times.some(([a,b])=>i>=a*16000&&i<b*16000)?.3*Math.sin(2*Math.PI*610*i/16000):0);
  const r=autoDecode(x,true),got=r&&r.text.trim();if(got!=='BALINT'){failed++;console.log('FAIL uneven hand keying',JSON.stringify(got));}else console.log('ok   uneven hand keying');
}
// Live: audio arrives in small blocks and the letter must be there right after it was keyed.
for(const [name,o] of [['live, toy speed',{unit:.18,freq:610}],['live, other tone and speed',{unit:.1,freq:800}]]){
  const x=synth('SZIA BALINT',{...o,lead:1}),live=new LiveDecoder();let got='',firstAt=null;
  const full=new Float32Array(x.length+3*16000);full.set(x);
  for(let i=0;i<full.length;i+=683){const r=live.push(full.subarray(i,i+683));got=r.text.trim();if(firstAt===null&&got)firstAt=(i+683)/16000;}
  // 'S' is three dots and two gaps (5 units) after a 1 s lead, then it needs the letter pause.
  // Machine-regular keying is recognised after a few signals; until then the child pause (.7 s) applies.
  const due=1+o.unit*5+Math.max(.5,o.unit*3)+(o.freq===610?1:4);
  const ok=got==='SZIA BALINT'&&firstAt<due;if(!ok){failed++;console.log('FAIL',name,JSON.stringify({got,firstAt,due}));}else console.log('ok  ',name,'first letter at',firstAt.toFixed(2),'s');
}
// Learn a non-toy tone quickly enough to catch an SOS sent with 50 ms dots.
{
  const tone=(text,{unit,freq})=>{const out=[];let n=0;const add=(u,on)=>{for(let i=0,count=Math.round(u*unit*16000);i<count;i++,n++){let v=.001*rnd()+.005*Math.sin(2*Math.PI*250*n/16000);if(on)for(const[h,a]of[[1,.15],[2,.04],[3,.08]])v+=a*Math.sin(2*Math.PI*freq*h*n/16000);out.push(v);}};add(1,false);text.split(' ').forEach((word,wi)=>{if(wi)add(7,false);[...word].forEach((ch,ci)=>{if(ci)add(3,false);[...morse[ch]].forEach((s,si)=>{if(si)add(1,false);add(s==='-'?3:1,true);});});});add(5,false);return Float32Array.from(out);};
  const x=tone('SOS',{unit:.05,freq:800}),live=new LiveDecoder();
  for(let i=0;i<x.length;i+=683)live.push(x.subarray(i,i+683));
  const got=live.result(true).text.trim();if(got!=='SOS'){failed++;console.log('FAIL fast, unfamiliar tone live SOS',JSON.stringify(got));}else console.log('ok   fast, unfamiliar tone live SOS');
}
{
  const live=new LiveDecoder(),x=synth('K',{unit:.18,freq:610,lead:.5});let seen=[];
  for(let i=0;i<x.length;i+=683){const r=live.push(x.subarray(i,i+683));if(r.code&&seen[seen.length-1]!==r.code)seen.push(r.code);}
  // Each beep shows up as soon as it ends: dash, then dash dot, then dash dot dash.
  const ok=JSON.stringify(seen)==='["-","-.","-.-"]';if(!ok){failed++;console.log('FAIL live symbols',JSON.stringify(seen));}else console.log('ok   live symbols appear one by one');
}
// SOS keyed by hand with very short dots (timings of a real toy recording): the O must stay one letter.
// The last S was keyed with a long middle signal and a half second pause, so it really reads as "A E".
{
  const times=[[1.27,1.33],[1.44,1.525],[1.61,1.69],[2.09,2.6],[2.915,3.395],[3.735,4.075],[4.78,4.86],[4.99,5.28],[5.815,5.93]];
  const x=Float32Array.from({length:7*16000},(_,i)=>times.some(([a,b])=>i>=a*16000&&i<b*16000)?.3*Math.sin(2*Math.PI*610*i/16000):0);
  const r=autoDecode(x,true),file=r&&r.text.trim();
  const live=new LiveDecoder();for(let i=0;i<x.length;i+=683)live.push(x.subarray(i,i+683));const mic=live.result(true).text.trim();
  if(file!=='SOAE'||mic!=='SOAE'){failed++;console.log('FAIL fast hand keyed SOS',JSON.stringify({file,mic}));}else console.log('ok   fast hand keyed SOS, file and microphone');
}
// Every punctuation mark and symbol of the printed Morse chart, with the chart's codes.
{
  const chart={'.':'.-.-.-',',':'--..--','?':'..--..',"'":'.----.','!':'-.-.--','/':'-..-.','(':'-.--.',')':'-.--.-','&':'.-...',':':'---...',';':'-.-.-.','=':'-...-','+':'.-.-.','-':'-....-','_':'..--.-','"':'.-..-.','$':'...-..-','@':'.--.-.'};
  const wrong=Object.entries(chart).filter(([ch,code])=>codes[code]!==ch).map(([ch])=>ch);
  if(wrong.length){failed++;console.log('FAIL chart codes missing',wrong.join(' '));}else{
    const text=Object.keys(chart).join(''),r=autoDecode(synth('SOS '+text,{unit:.08,freq:610}),true),got=r&&r.text.trim();
    if(got!=='SOS '+text){failed++;console.log('FAIL chart symbols from audio',JSON.stringify(got));}else console.log('ok   every chart symbol');
  }
}
// A raspy contact: the tone smears into a crackle that is just as loud, mostly in the middle of a press.
{
  const text='BALINT';let bad=[];
  for(let k=1;k<=10;k++){seed=k*613;
    const key=synth(text,{unit:.2,freq:610,amp:1,lead:1}),x=new Float32Array(key.length);
    const on=new Uint8Array(key.length);for(let i=0;i<key.length;i+=32){let m=0;for(let j=i;j<Math.min(i+32,key.length);j++)m=Math.max(m,Math.abs(key[j]));if(m>.3)on.fill(1,i,i+32);}
    let sign=1,until=0,left=0,rasp=false;
    for(let i=0;i<x.length;i++){
      if(on[i]&&!on[i-1]){let n=0;while(on[i+n])n++;left=n;rasp=rnd()>-.3;}
      if(i>=until){until=i+24+Math.floor((rnd()+.5)*64);sign=rnd()>0?1:-1;}
      let v=.0003*rnd();
      if(on[i]){left--;const t=i/16000;let tone=0;for(const[h,a]of[[3,.012],[10,.006],[12,.008],[15,.006]])tone+=a*Math.sin(2*Math.PI*203*h*t);
        let age=0;while(age<640&&on[i-age-1])age++;
        v+=tone*(rasp&&age>=640&&left>320?sign:1);}
      x[i]=v;
    }
    const r=autoDecode(x,true),file=r&&r.text.trim();const live=new LiveDecoder();for(let i=0;i<x.length;i+=683)live.push(x.subarray(i,i+683));const mic=live.result(true).text.trim();
    if(file!==text||mic!==text)bad.push({k,file,mic});
  }
  if(bad.length){failed++;console.log('FAIL raspy buzzer',bad.length+'/10',JSON.stringify(bad.slice(0,3)));}else console.log('ok   raspy buzzer 10/10 file and microphone');
}
// The same buzzer with a loose contact: mid-message its strength moves to the higher harmonics
// (amplitudes follow what was measured on the real recording).
{
  const sound=(text,set,lead)=>{const key=synth(text,{unit:.2,freq:610,amp:1,lead});return Array.from(key,(v,i)=>{const near=key.subarray(Math.max(0,i-16),i+16).some(k=>Math.abs(k)>.3);let out=.0003*rnd();if(near)for(const[h,a]of set)out+=a*Math.sin(2*Math.PI*203*h*i/16000);return out;});};
  const usual=[[3,.01],[10,.008],[12,.007],[13,.003],[15,.004]];
  const shifted=[[3,.0093],[4,.003],[5,.0033],[6,.0037],[7,.0041],[8,.004],[9,.0042],[10,.0046],[11,.0017],[12,.0016],[13,.0051],[14,.005],[15,.0094],[16,.01],[17,.0066],[18,.0048],[19,.0035]];
  const x=Float32Array.from([...sound('BALINT',usual,1),...sound('ANYA',shifted,2)]),live=new LiveDecoder();for(let i=0;i<x.length;i+=683)live.push(x.subarray(i,i+683));const got=live.result(true).text.trim();
  if(got!=='BALINT ANYA'){failed++;console.log('FAIL tone shifting mid-message, microphone',JSON.stringify(got));}else console.log('ok   tone shifting mid-message, microphone');
}
// Stopping for minutes after a letter: the few beeps must not drown in the silence of a recording.
for(const [unit,gap] of [[.1,60],[.2,180],[.1,180]]){
  const quiet=n=>Array.from({length:n*16000},()=>.0006*rnd()),parts=[];
  [...'BALINT'].forEach((ch,i)=>{if(i)parts.push(quiet(gap));parts.push(Array.from(synth(ch,{unit,freq:610,noise:.0003})));});
  const r=autoDecode(Float32Array.from(parts.flat()),true),got=r&&r.text.trim();
  if(got!=='BALINT'){failed++;console.log('FAIL long silences',unit,gap,JSON.stringify(got));}else console.log('ok   long silences',gap,'s, dot',unit);
}
// A child keying: every length is random. Within a letter pauses reach .55 s, between letters 1-2.8 s.
{
  const between=(a,b)=>a+(rnd()+.5)*(b-a);
  const child=text=>{const out=[];const add=(s,on)=>{for(let i=0,n=Math.round(s*16000);i<n;i++)out.push(on?.3*Math.sin(2*Math.PI*610*out.length/16000):0);};add(1,false);
    text.split(' ').forEach((w,wi)=>{if(wi)add(between(5,7),false);[...w].forEach((ch,ci)=>{if(ci)add(between(1,2.8),false);[...morse[ch]].forEach((sym,si)=>{if(si){if(rnd()>.3){add(.1,false);add(.04,true);add(.08,false);}else add(between(.12,.55),false);}add(sym==='-'?between(.45,1.2):between(.1,.24),true);});});});add(2,false);return Float32Array.from(out);};
  const text='BALINT ANYA APA';let file=0,mic=0,wrong=[];
  for(let k=1;k<=20;k++){seed=k*977;const x=child(text);const r=autoDecode(x,true);if(r&&r.text.trim()===text)file++;else wrong.push(r&&r.text);
    const live=new LiveDecoder();for(let i=0;i<x.length;i+=683)live.push(x.subarray(i,i+683));const got=live.result(true).text.trim();if(got===text)mic++;else wrong.push(got);}
  const ok=file===20&&mic===20;if(!ok){failed++;console.log('FAIL child keying',{file,mic,wrong:wrong.slice(0,4)});}else console.log('ok   child keying 20/20 file and microphone');
}
for(const [name,x] of [['silence',new Float32Array(48000)],['white noise',Float32Array.from({length:48000},()=>rnd()*.3)]]){
  const r=autoDecode(x,true);if(r){failed++;console.log('FAIL',name,JSON.stringify(r.text));}else console.log('ok  ',name);
}
assert.strictEqual(failed,0,failed+' case(s) failed');
