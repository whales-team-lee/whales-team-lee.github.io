import {preferences} from './preferences'
/** 마린커넥트와 같은 효과음(./audio/sfx) 재생 */
let ctx:AudioContext|null=null;const bank=new Map<string,Promise<AudioBuffer|null>>()
const load=(n:string)=>{let p=bank.get(n);if(!p){p=fetch(new URL('./audio/sfx/'+n+'.mp3',location.href).href).then(r=>r.ok?r.arrayBuffer():Promise.reject()).then(a=>ctx!.decodeAudioData(a)).catch(()=>{bank.delete(n);return null});bank.set(n,p)}return p}
export function sfx(n:string,delay=0){
 if(!window.AudioContext||!preferences().sfx)return
 ctx??=new AudioContext();if(ctx.state==='suspended')void ctx.resume()
 const c=ctx;void load(n).then(b=>{if(!b)return;const s=c.createBufferSource(),g=c.createGain();g.gain.value=.9*preferences().sfx/100;s.buffer=b;s.connect(g).connect(c.destination);s.start(c.currentTime+delay)})
}
export function preload(){if(!window.AudioContext)return;ctx??=new AudioContext();for(const n of ['tap','match1','match2','match3','match4','match5','locked','shuffle','bomb','hammer','ice','reveal','star1','star2','star3','pearl','combo','readystart','tick','win','fail','click','newfish','collect'])void load(n)}
