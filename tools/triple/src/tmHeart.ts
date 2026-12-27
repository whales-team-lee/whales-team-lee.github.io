import {read,tr} from './wallet'
/** 하트가 떨어진 창(두 게임 같이): 다음 하트까지 남은 시간과 5개가 다 차는 시각. 하나가 차면 ready */
export function heartWait(sheet:HTMLElement,ready:()=>void){
 const p=document.createElement('p');p.className='heartWait';p.style.cssText='text-align:center;white-space:pre-line;font-variant-numeric:tabular-nums';sheet.append(p)
 const paint=()=>{const w=read(),now=Date.now()
  if(w.hearts>0){clearInterval(t);p.remove();ready();return}
  const s=Math.max(0,Math.ceil((w.at+600000-now)/1000)),full=new Date(w.at+(5-w.hearts)*600000)
  p.textContent=tr('다음 하트까지 ','Next heart in ')+Math.floor(s/60)+':'+String(s%60).padStart(2,'0')+'\n'+tr('5개가 다 차는 시각 ','All 5 full at ')+full.toLocaleTimeString(tr('ko-KR','en-US'),{hour:'numeric',minute:'2-digit'})}
 const t=setInterval(()=>{if(!p.isConnected){clearInterval(t);return}paint()},1000);paint()
}
