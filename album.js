/* 단체사진 앨범 (2026-12-28). 공식 사진에서 '아쿠아빌라에 남기기'를 누른 것만 이 휴대폰에 담아 두고 아쿠아빌라 › 사진첩에서 봄 (index.html albView)
   - 사진은 브라우저 저장 공간(IndexedDB)에: 회원 기록(localStorage → player_saves)과 자리가 달라 저장을 막지 않음. 서버로 보내지 않음
   - 목록용 작은 그림(t)과 큰 사진(p)을 따로 둠: 목록을 열 때 큰 사진을 모두 읽지 않게
   - 계정마다 따로(o): 한 휴대폰을 둘이 써도 남의 앨범이 안 보임. 계정마다 MAX장, 넘치면 오래된 것부터 지움
   - wr_album = 담은 사진을 찍은 때만(인원도, 다른 회원 닉네임도 없음). 공식 사진은 찍은 때를 공식 시각(08:50·12:50)으로 맞춰, 같은 회차를 두 번 담아도 한 장. 회원이면 계정에 함께 저장되어 다른 휴대폰에서도 언제 찍었는지 보임(합치기는 account.js MGL) */
(function(){
const MAX=100,KEY='wr_album',LOGMAX=200,AREA=780*1688,who=()=>window.AC&&AC.uid||'guest',L=localStorage;
let dbp=null;
const open=()=>dbp||(dbp=new Promise((ok,no)=>{const r=indexedDB.open('wr_album',1);
  r.onupgradeneeded=()=>{r.result.createObjectStore('t',{keyPath:'id'}).createIndex('o','o');r.result.createObjectStore('p')};
  r.onsuccess=()=>{const d=r.result;d.onversionchange=()=>{d.close();dbp=null};d.onclose=()=>{dbp=null};ok(d)};r.onerror=r.onblocked=()=>no(r.error||new Error('idb'))}).catch(e=>{dbp=null;throw e}));
/* 휴대폰을 오래 덮어 두면 연결이 끊겨 있을 수 있어 한 번 더 엶. 저장 공간이 답을 안 하면 8초 뒤 포기 */
const tx=(m,f,again)=>Promise.race([(async()=>{const d=await open();return new Promise((ok,no)=>{const t=d.transaction(['t','p'],m),o={};t.oncomplete=()=>ok(o.v);t.onerror=t.onabort=()=>no(t.error||new Error('idb'));f(t.objectStore('t'),t.objectStore('p'),o)})})(),
  new Promise((_,no)=>setTimeout(()=>no(new Error('slow')),8000))]).catch(e=>{if(again||e&&/Quota|slow/.test(e.name+e.message))throw e;dbp=null;return tx(m,f,true)});
const fit=(c,area,w)=>{const k=Math.min(1,w?w/c.width:Math.sqrt(area/(c.width*c.height))),o=document.createElement('canvas');o.width=Math.max(1,Math.round(c.width*k));o.height=Math.max(1,Math.round(c.height*k));const x=o.getContext('2d');x.imageSmoothingQuality='high';x.fillStyle='#fff';x.fillRect(0,0,o.width,o.height);x.drawImage(c,0,0,o.width,o.height);return o};
const jpg=(c,q)=>new Promise((ok,no)=>c.toBlob(b=>b?b.arrayBuffer().then(ok,no):no(new Error('blob')),'image/jpeg',q));
const log=()=>{try{const a=JSON.parse(L.getItem(KEY)||'[]');return Array.isArray(a)?a.filter(x=>x&&+x.at>0):[]}catch(e){return[]}},mine=()=>!window.AC||!AC.stop&&(L.getItem('ac_uid')||null)===(AC.uid||null)/* 다른 창에서 로그아웃하거나 계정이 바뀌었으면 찍은 때를 쓰지 않음: 남의 기록에 섞임 (AC.own과 같은 확인, 2026-12-29) */,setLog=a=>{if(mine())try{L.setItem(KEY,JSON.stringify(a.sort((x,y)=>y.at-x.at).slice(0,LOGMAX)))}catch(e){}};
const metas=o=>tx('readonly',(t,p,v)=>{t.index('o').getAll(o).onsuccess=e=>v.v=e.target.result}).then(a=>a.sort((x,y)=>y.at-x.at));
/* 탈퇴한 계정의 사진을 이 휴대폰에서 지움(account.js clear). 지울 계정을 먼저 적어 두고(ac_drop) 다 지운 뒤에 뺌: 못 지웠거나 도중에 꺼졌으면 다음에 열 때 다시 */
const DK='ac_drop',left=()=>{try{const a=JSON.parse(L.getItem(DK)||'[]');return Array.isArray(a)?a:[]}catch(e){return[]}},mark=a=>{try{if(a.length)L.setItem(DK,JSON.stringify(a));else L.removeItem(DK)}catch(e){}};
const drop=async o=>{mark([...left().filter(x=>x!==o),o]);const a=await metas(o);await tx('readwrite',(t,p)=>a.forEach(x=>{t.delete(x.id);p.delete(x.id)}))};/* 적어 둔 것은 다음에 열 때 한 번 더 지우고 뺌: 그사이 만들던 사진이 늦게 담기지 않게 (2026-12-29) */
left().forEach(o=>drop(o).then(()=>mark(left().filter(x=>x!==o))).catch(()=>{}));
const ALB=window.ALB={MAX,log,ok:()=>!!window.indexedDB,
  /* 담기: 캔버스는 부르는 순간 바로 베껴 둠. 담았으면 {ok,cut:지운 장수}, 못 담았으면 {ok:false}. 찍은 때(wr_album)는 담았을 때만 적음 */
  async add(c,{at,off}){try{const o=who();const big=fit(c,AREA),sm=fit(c,0,240);/* 여기까지는 기다림 없이. 캔버스 오류도 {ok:false}로 */
    const [p,t]=await Promise.all([jpg(big,.86),jpg(sm,.72)]);big.width=sm.width=0;const id=o+'|'+at;if(!await tx('readwrite',(T,P,v)=>{if(left().includes(o))return;/* 탈퇴한 계정 */T.put({id,o,at,off:!!off,t});P.put(p,id);v.v=1}))return{ok:false};if(o===who())setLog([{at},...log().filter(x=>x.at!==at)]);
      try{navigator.storage&&navigator.storage.persist&&navigator.storage.persist().catch(()=>{})}catch(e){}/* 휴대폰이 마음대로 비우지 않게 부탁(들어줄지는 휴대폰이 정함) */
      const old=(await metas(o)).slice(MAX).map(x=>x.id);if(old.length)await tx('readwrite',(T,P)=>old.forEach(i=>{T.delete(i);P.delete(i)}));return{ok:true,cut:old.length}}catch(e){return{ok:false}}},
  /* 목록: 새것부터 {id,at,off,t(작은 그림)} */list:()=>metas(who()),
  /* 읽기·지우기: 지금 계정의 사진일 때만 */get:(id,o=who())=>tx('readonly',(t,p,v)=>{t.get(id).onsuccess=m=>{if(m.target.result&&m.target.result.o===o)p.get(id).onsuccess=e=>v.v=e.target.result}}).then(b=>b?new Blob([b],{type:'image/jpeg'}):null),
  del:(id,at,o=who())=>tx('readwrite',(t,p,v)=>{t.get(id).onsuccess=m=>{if(m.target.result&&m.target.result.o===o){t.delete(id);p.delete(id);v.v=1}}}).then(y=>{if(y&&o===who())setLog(log().filter(x=>x.at!==at))}),
  /* 사진 없이 남은 기록 지우기 */forget:a=>setLog(log().filter(x=>!a.includes(x.at))),
  drop:o=>drop(o||who())}})();
