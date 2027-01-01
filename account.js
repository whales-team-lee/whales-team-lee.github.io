/* 카카오 로그인 + 진행 기록 서버 저장 (2026-12-17). 게임은 지금처럼 기기(localStorage)에 쓰고, 회원이면 그 기록을 통째로 Supabase player_saves 한 줄에 맞춘다.
   - 로그인: 회원 기록이 서버에 있으면 받아 오고, 처음이면 0부터 시작. 그 기기의 비회원 기록은 따로 두었다가 로그아웃하면 되돌림
   - 저장: 20초마다·화면을 떠날 때·인터넷이 돌아왔을 때, 바뀐 것이 있을 때만. 다른 기기에서 더 새로 저장했으면(rev) 두 기록을 합침(merge, 2026-12-26)
   - ac_base = 마지막으로 서버와 같았던 기록(합칠 때 무엇이 바뀌었는지 보는 기준), ac_try = 보냈는데 답을 못 받은 기록
   - KEY에는 공개 키(publishable/anon)만. service_role 키·카카오 시크릿은 절대 넣지 않는다. 공개 키는 원래 공개용이고 기록은 RLS(docs/supabase.sql)가 지킨다
   저장할 때 서버가 하루 진주·XP 증가와 한 번 받은 표시를 검사함(docs/supabase_econ.sql, 2026-12-23). 산 물건 목록도 서버 기록과 대조(V152) */
(function(){
const URL_='https://wbspqgciwsnqiiblmvzi.supabase.co',KEY='sb_publishable_MrWQBoPuaM4rrIolcGFfSQ_2hyu_8X0';
const L=localStorage,DEV=/^(wr_testopen|wr_wave3|wr_lang|wr_guide_lang|wr_sea_last)$/,/* 기기 설정: 건드리지 않음 */
  LOCAL=/^(wr_pos13|wr_posclub|wr_join|wr_shouts|wr_bugs|wr_wish|wr_payq|wr_sp|whales:(dev|art:v1:\d+|tmart:v1:\d+|bgm:pos|arena:resume:v1|qa|resort:lv|lang))$/,/* whales: 중 이 기기에만 = 마린커넥트 판 섞기 순번·음악 위치·대전 이어하기·시험 표시·리조트가 열 때 넣는 레벨·언어. whales:dev = 저장 표시(아래 stamp): 비교할 때 빼고 보낼 때만 붙임 */
/* 이 기기에만: 서버에 보내지 않음 (버그 사진은 너무 크고, 바라는 점은 이름 없이 남기는 글) */
  MINE=/^(wr_|static\.stopwatch\.|depth-rehearsal-|whales-|whales:)/,DAY=/_(\d{4}-\d{1,2}-\d{1,2})$/;
const g=k=>L.getItem(k),s=(k,v)=>L.setItem(k,v);
const keys=()=>{const a=[];for(let i=0;i<L.length;i++){const k=L.key(i);if(MINE.test(k)&&!DEV.test(k))a.push(k)}return a.sort()};
const today=()=>{const d=new Date();return d.getFullYear()+'-'+(d.getMonth()+1)+'-'+d.getDate()};
const kday=()=>new Date(Date.now()+(window.SRV_OFF||0)+324e5).toISOString().slice(0,10).split('-').map(Number).join('-');
const send=k=>{if(LOCAL.test(k))return false;const m=DAY.exec(k);return !m||m[1]===(/^wr_btday_/.test(k)?kday():today())};/* 지난 날짜 기록은 보내지 않음. 큰 쓰레기 횟수 칸만 한국 날짜(index.html btDk, 2027-01-01) */
const pick=f=>{const o={};for(const k of keys())if(f(k))o[k]=g(k);return o};
const canon=o=>JSON.stringify(Object.keys(o).sort().map(k=>[k,o[k]]));
const hash=o=>{const t=canon(o);let h=5381;for(let i=0;i<t.length;i++)h=(h*33^t.charCodeAt(i))>>>0;return t.length+'.'+h};
const wipe=()=>keys().forEach(k=>L.removeItem(k)),put=o=>{for(const k in o)if(MINE.test(k)&&!DEV.test(k)&&typeof o[k]==='string')s(k,o[k])};
/* 저장 표시 (2026-12-28): 보낸 뒤 답을 못 받았을 때 그 저장이 들어갔는지 아는 표. 이 기기에서 만든 뜻 없는 글자(ac_dev, 다른 회원이 들어오면 새로 만듦)와 저장마다 바뀌는 글자를 서버 기록에 함께 둠(whales:dev, 최근 로그인 8개).
   전에는 그사이 다른 곳이 또 저장하면 내 것이 들어간 줄 몰라 진주·XP가 두 번 더해졌음. 옛 게임은 이 칸을 받은 그대로 되돌려 보내고, whales:로 시작하는 칸은 '내가 보낸 것인가'를 볼 때 빼므로 섞여도 전과 같음 */
const DK='whales:dev';
const rnd=()=>Math.random().toString(36).slice(2,8),devs=x=>{try{const a=JSON.parse(x);return Array.isArray(a)?a.filter(v=>Array.isArray(v)&&v.length===2):[]}catch(e){return []}};
const stamp=(n=rnd())=>{let d=g('ac_dev');if(!d)keep('ac_dev',d=rnd());keep('ac_tn',n);/* 자리가 모자라도 저장은 이어 감 */return JSON.stringify([[d,n],...devs(g(DK)).filter(v=>v[0]!==d)].slice(0,8))};
const devIn=d=>{if(d&&typeof d[DK]==='string')keep(DK,d[DK]);else L.removeItem(DK)},tryOff=()=>{L.removeItem('ac_try');L.removeItem('ac_tn')};
/* 못 보낸 기록 (2026-12-28): 다른 곳에서 로그인해 로그아웃될 때나 로그인이 풀린 기기에 다른 회원이 들어올 때, 아직 서버에 없는 것이 있으면 그 회원 이름표로 이 기기에 남겼다가 같은 회원이 다시 로그인하면 돌려놓고 서버 기록과 합침. 다른 회원·비회원에게는 안 보이고 탈퇴하면 지움 */
const LV=['ac_rev','ac_sent','ac_base','ac_try','ac_tn','ac_dev'],leftKey=u=>'ac_left_'+u,owed=()=>!!g('ac_try')||g('ac_sent')!==hash(pick(send))||(g('wr_payq')||'[]')!=='[]';
/* 남기지 못했으면(자리가 끝내 모자람) 원래대로 되돌리고 false */
/* 기록을 지울 때는 늘 저장 번호·기준(LV)부터 지움 (2026-12-29 3차 점검): 지우는 도중 앱이 꺼져도 일부만 남은 기록이 서버를 덮지 않고, 다음에 열 때 서버 기록을 받음. 되돌리다 한 칸이라도 못 쓰면 번호·기준도 되돌리지 않음(그 칸을 지운 것으로 여겨 서버에서도 지우지 않게) */
const leftOut=()=>{const u=g('ac_uid');if(!u||!owed())return true;const all=pick(()=>true),v={t:Date.now(),d:pick(k=>send(k)||k==='wr_payq'||k===DK)},lv={};for(const k of LV)v[k]=lv[k]=g(k);const x=JSON.stringify(v);LV.forEach(k=>L.removeItem(k));wipe()/* 같은 것을 두 벌 두지 않게 자리부터 비움 */;
  try{s(leftKey(u),x);return true}catch(e){v.ac_base=v.ac_try=v.ac_tn=null;try{s(leftKey(u),JSON.stringify(v));return true}catch(e){}}/* 자리가 모자라면 기준 없이(합칠 때 더하지 않음) */
  let ok=true;for(const k in all)try{s(k,all[k])}catch(x){ok=false}if(ok)for(const k of LV)if(lv[k]!=null)keep(k,lv[k]);return false};
/* 돌려놓기: 다 쓴 뒤에 보관본을 지움. 두 벌 둘 자리가 없으면 먼저 지우고 쓰되, 그래도 안 되면 보관본을 되돌려 다음에 다시 */
const leftIn=u=>{const K=leftKey(u),x=g(K);let v=null;try{v=JSON.parse(x)}catch(e){}if(!v||!v.d){L.removeItem(K);return false}
  for(let i=0;i<2;i++){if(i)L.removeItem(K);try{for(const k in v.d)s(k,v.d[k]);for(const k of LV)if(v[k]!=null)s(k,v[k]);L.removeItem(K);return true}catch(e){for(const k in v.d)L.removeItem(k);LV.forEach(k=>L.removeItem(k))}}
  keep(K,x);return false};
/* 하던 보물찾기·고양이 찾기와 못 보낸 결과(wr_sp)는 로그아웃해도 그 회원 이름표로 이 기기에 남겼다가, 같은 회원이 다시 들어오면 돌려줌 (2026-12-28). 다른 회원·비회원에게는 안 보이고 탈퇴하면 지움 */
const spKey=u=>'ac_sp_'+u,spOut=()=>{const u=g('ac_uid'),v=g('wr_sp');if(!u)return;try{if(v&&JSON.parse(v).u===u)s(spKey(u),v)}catch(e){}},spIn=u=>{const v=g(spKey(u));if(v){s('wr_sp',v);L.removeItem(spKey(u))}};
for(const k of Object.keys(L))if(/^ac_sp_/.test(k))try{if(!(Date.now()-Date.parse(JSON.parse(g(k)).d)<9*864e5))L.removeItem(k)}catch(e){L.removeItem(k)}/* 7일이 지난 판은 서버도 안 받으므로 지움 */
for(const k of Object.keys(L))if(/^ac_left_/.test(k))try{if(!(Date.now()-JSON.parse(g(k)).t<30*864e5))L.removeItem(k)}catch(e){L.removeItem(k)}/* 못 보낸 기록도 30일이 지나면 지움: 다른 기기에서 탈퇴한 회원 것이 계속 남지 않게 (처리방침 1항) */
/* 비회원 기록 되돌리기: 다 쓴 뒤에 보관본을 지움. 두 벌 둘 자리가 없으면 먼저 지우고 쓰되, 그래도 안 되면 보관본을 되돌려 다음에 열 때 다시 (2026-12-29) */
const guestIn=()=>{const x=g('ac_guest');let o={};try{o=JSON.parse(x)||{}}catch(e){}for(let i=0;i<2;i++){if(i)L.removeItem('ac_guest');try{put(o);L.removeItem('ac_guest');return}catch(e){wipe()}}try{s('ac_guest',x)}catch(e){}};
const AC=window.AC={ok:!!KEY&&!!window.supabase,uid:null,busy:false,stop:false,msg:'',say(t){AC.msg=t},/* 게임이 준비되기 전 안내는 들고 있다가 게임이 띄움 */redraw(){},login,logout,leave,
  me:null,/* 채팅·정지 상태 {ban,adm,rep,dm,out} (docs/supabase_one.sql chat_me) */hold:()=>false,/* 물건 사기·보상 받기의 답을 기다리는 중이면 true (게임이 넣음) */rpc:(n,a)=>sb.rpc(n,a),sync:()=>one(push),
  run:()=>false,/* 훈련 중이면 true (게임이 넣음) */wait:()=>false,/* 훈련·오락실·로그북 중이면 true: 다른 기기 기록을 합치며 새로 고치는 것을 끝날 때까지 미룸 (게임이 넣음) */tok:async()=>{try{return (await sb.auth.getSession()).data.session?.access_token||''}catch(e){return ''}}/* 마린커넥트 실시간 대전 입장 확인용 (tools/mc-match) */};
let sb=null,live=false,warned=false,off=false,refix=false,job=Promise.resolve();
if(!g('ac_uid')&&g('ac_guest')!=null)try{const o=JSON.parse(g('ac_guest'))||{},n={};for(const k in o)if(g(k)==null)n[k]=o[k];put(n);L.removeItem('ac_guest')}catch(e){}/* 되돌리다 꺼졌음: 빠진 칸만 채움 */
AC.uid=g('ac_uid');try{AC.bye=sessionStorage.getItem('ac_bye')||'';sessionStorage.removeItem('ac_bye');AC.banned=JSON.parse(sessionStorage.getItem('ac_ban')||'null');sessionStorage.removeItem('ac_ban');AC.moved=!AC.uid&&!!sessionStorage.getItem('ac_moved');sessionStorage.removeItem('ac_moved')/* 다른 곳에서 로그인해 로그아웃됨 */;AC.age=!!sessionStorage.getItem('ac_age');sessionStorage.removeItem('ac_age')/* 만 19세 확인부터 */}catch(e){}
const reload=()=>{AC.stop=true;location.replace(location.pathname+(/[?&]go=wish(&|$)/.test(location.search)?'?go=wish':/[?&]go=(mc|tm)(&|$)/.test(location.search)?location.search:/[?&]map=club(&|$)/.test(location.search)?'?map=club':''))};/* ?go=wish(바라는 점 바로 가기)는 새로 고쳐도 남김 *//* stop: 새로 고치는 사이 게임이 옛 기록을 덮어쓰지 않게 */
/* 접속할 때 두 번 열리지 않게 (2026-12-28 대표 '한 번은 팅기고 다시 접속되는 느낌'): 게임은 그림을 다 받은 뒤 AC.begin()으로 로그인·서버 기록 확인을 기다렸다가 기록을 읽음.
   그 전(early)에 받은 서버 기록은 기기에 쓰기만 하고 그대로 이어 감. 게임이 이미 읽었으면(늦은 답) 전처럼 새로 고치되 로딩은 이어서(LD.keep).
   기다리는 시간: 평소 6초, 로그인하고 돌아온 길 15초, 인터넷이 없으면 안 기다림 */
/* 같은 브라우저의 다른 창이 로그아웃하거나 다른 회원으로 로그인했나 (2026-12-28 1차 감사): 저장 공간은 창끼리 함께 쓰므로, 이 창이 그대로 쓰면 비회원이나 다른 회원 기록에 섞임. 그렇다면 더 쓰지 않고 한 번 새로 엶(새로 열면 두 값이 같아져 되풀이되지 않음) */
AC.own=()=>{if(AC.stop)return false;if((g('ac_uid')||null)===(AC.uid||null))return true;if(!AC.run())reload();return false};/* 훈련 중이면 쓰지만 않고, 끝난 뒤에 새로 엶 */
addEventListener('storage',e=>{if(e.key==='ac_uid'||e.key===null)AC.own()});for(const n of['focus','pageshow'])addEventListener(n,()=>AC.own());document.addEventListener('visibilitychange',()=>{if(!document.hidden)AC.own()});
let early=!!(window.LD&&LD.keep)/* 게임이 AC.begin()으로 기다리는 새 화면에서만. 휴대폰에 남은 옛 index.html은 기록을 이미 읽었으므로 전처럼 새로 고침 (안 하면 옛 진주가 서버 기록을 덮음) */,done;const first=new Promise(r=>done=r),next=()=>{if(early){AC.stop=false;AC.uid=g('ac_uid');return}if(window.LD&&LD.keep)LD.keep();try{sessionStorage.setItem('ac_new','1')}catch(e){}reload()};
try{if(sessionStorage.getItem('ac_new')){sessionStorage.removeItem('ac_new');done()}}catch(e){}/* 방금 받아서 다시 연 것이면 또 기다리지 않음 */
AC.begin=async()=>{if(navigator.onLine!==false)await Promise.race([first,new Promise(r=>setTimeout(r,AC.busy?15000:6000))]);early=false};
const adult=()=>{const v=g('ac_adult');if(v&&!g('wr_adult'))s('wr_adult',v);L.removeItem('ac_adult')};/* 만 19세 이상 확인한 시각을 계정에 남김 */
const js=o=>JSON.stringify(o),jp=x=>{try{const v=JSON.parse(x);return v&&typeof v==='object'?v:null}catch(e){return null}};
const keep=(k,v)=>{try{s(k,v)}catch(e){L.removeItem(k)}};/* 자리가 모자라면 없이 감(합칠 때 지운 것만 구별 못 함) */
const clean=d=>{const o={};for(const k in d||{})if(MINE.test(k)&&!DEV.test(k)&&send(k)&&typeof d[k]==='string')o[k]=d[k];return o};
/* ==== 합치기 (2026-12-26 사용자): 인터넷 없이 훈련한 기기와 다른 기기의 기록이 둘 다 바뀌었을 때. B = 마지막으로 같았던 기록(모르면 null), M = 이 기기, T = 서버.
   한쪽만 바꾼 것은 바꾼 쪽, 둘 다 바꾼 것은 종류별로(목록은 모으고 지운 것은 지움, 진주·XP는 늘고 준 만큼 더함), 그 밖의 설정은 서버 것.
   마린커넥트는 서버 검사(docs/supabase_mcsave.sql)에 맞게: 한 단계의 보상은 한 번만 */
const MGL={'wr_album':[x=>x.at,(a,b)=>b.at-a.at,200]/* 단체사진을 찍은 때 (album.js) */,'wr_tlog':[x=>x.at+'|'+x.k,(a,b)=>b.at-a.at,100],'depth-rehearsal-records':[x=>x.at||x.date||x.summary],'whales-empty-lung-history-v01':[x=>x.date,(a,b)=>a.date<b.date?1:-1,100],'whales-full-lung-history-v01':[x=>x.date,(a,b)=>a.date<b.date?1:-1,100]};
const MGS=/^(wr_own2|wr_seen|wr_btgot|wr_sea_favs|wr_(trash13|oses|oyoga)_.*|whales:dex:(met|seen))$/,MGN=/^wr_(tp13|tn13)_/;
function merge(B,M,T){const nb=!B;B=B||{};const o={},num=v=>+v||0,arr=x=>{const v=jp(x);return Array.isArray(v)?v:[]},obj=x=>{const v=typeof x==='string'?jp(x):x;return v&&typeof v==='object'&&!Array.isArray(v)?v:{}};
  const pick3=(b,m,t)=>m===b?t:t===b?m:t;/* 한쪽만 바꿨으면 그쪽, 둘 다면 서버 */
  const list=(b,m,t,id)=>{const mp=a=>{const r=new Map();for(const x of a)if(x!=null)r.set(String(id(x)),x);return r},b1=mp(b),m1=mp(m),t1=mp(t),out=[],q=x=>x===undefined?undefined:js(x);
    for(const k of new Set([...m1.keys(),...t1.keys()])){const y=q(m1.get(k)),z=q(t1.get(k)),r=pick3(q(b1.get(k)),y,z);if(r!==undefined)out.push(r===y?m1.get(k):t1.get(k))}return out};
  const map=(b,m,t)=>{const r={};for(const k of new Set([...Object.keys(m),...Object.keys(t)])){const q=x=>x===undefined?undefined:js(x),v=pick3(q(b[k]),q(m[k]),q(t[k]));if(v!==undefined)r[k]=JSON.parse(v)}return r};
  const add=(b,m,t)=>Math.max(0,num(t)+num(m)-num(b));
  const tmOf=x=>{const v=obj(x);return v.done?1e6:num(v.L)*100+num(v.k)};
  const wallet=(b,m,t)=>{/* 마린커넥트 지갑: 받은 기록(claimed)을 모으고, 다른 기기에서 이미 깬 단계의 보상은 한 번만 */
    const TL=['hint','shuffle','bomb','time_plus','hammer'],bc=obj(b.claimed),mc=obj(m.claimed),tc=obj(t.claimed),cl={...tc},dO={},dI=[0,0,0,0,0];
    for(const k in mc){if(bc[k])continue;const u=/^tm:v1:(\d+):(.+)$/.exec(k);if(u){/* 트리플매치: 한 단계에 생물 1·아이템 1. 다른 기기에서 이미 받은 단계면 생물은 한 번만 */const cr=/^\d{3}$/.test(u[2]),same=x=>cr?/^\d{3}$/.test(x):/^(tm_|shuffle|bomb)/.test(u[2])?/^(tm_|shuffle|bomb)/.test(x):x===u[2];if(!Object.keys(tc).some(q=>{const w=/^tm:v1:(\d+):(.+)$/.exec(q);return w&&w[1]===u[1]&&same(w[2])}))cl[k]=mc[k];else if(cr)dO[u[2]]=(dO[u[2]]||0)+1;continue}
      const c=/^clear:v2:(\d+)(?::([^:]+):\d+)?$/.exec(k),had=c?tc['clear:v2:'+c[1]]||tc['clear'+c[1]]:tc[k];if(!had){cl[k]=mc[k];continue}
      if(c&&c[2]&&c[2]!=='pearl'){const i=TL.indexOf(c[2]);if(i>=0)dI[i]++;else dO[c[2]]=(dO[c[2]]||0)+1}}
    const bo=obj(b.owned),mo=obj(m.owned),to=obj(t.owned),ow={};for(const k of new Set([...Object.keys(mo),...Object.keys(to)])){const n=add(num(bo[k])+(dO[k]||0),mo[k],to[k]);if(n)ow[k]=n}
    const it=(t.items||[]).map((x,i)=>add(num((b.items||[])[i])+(dI[i]||0),(m.items||[])[i],x)),h=add(b.hearts,m.hearts,t.hearts);
    return {...t,claimed:cl,owned:ow,items:it,hearts:num(m.hearts)<=5&&num(t.hearts)<=5?Math.min(5,h):h,at:Math.max(num(m.at),num(t.at))}};
  const both=k=>M[k]!==B[k]&&T[k]!==B[k];
  for(const k of new Set([...Object.keys(B),...Object.keys(M),...Object.keys(T)])){const b=B[k],m=M[k],t=T[k];let r;
    if(!both(k)||m===t&&!/^wr_(pearl|exp|tm$|train_)/.test(k)/* 똑같이 늘었어도 각자 받은 것 */||m===undefined||t===undefined)r=!both(k)?pick3(b,m,t):m===undefined?t:t===undefined?m:t;/* 지운 것과 고친 것이 부딪히면 남김 */
    else if(MGL[k]){const [id,so,mx]=MGL[k];let a=list(arr(b),arr(m),arr(t),id);if(so)a.sort(so);if(mx)a=a.slice(0,mx);r=js(a)}
    else if(nb)r=MGN.test(k)?t:/^wr_train_/.test(k)?String(Math.max(num(m),num(t))):k==='wr_logbook'?js({...obj(t),logs:list([],arr(js(obj(m).logs)),arr(js(obj(t).logs)),x=>x.id)}):t;/* 기준을 모르면 더하지 않음(두 배가 되지 않게) */
    else if(MGS.test(k))r=js(list(arr(b),arr(m),arr(t),js));
    else if(k==='wr_logbook'){const y=obj(b),z=obj(m),w=obj(t),f=n=>list(arr(js(y[n])),arr(js(z[n])),arr(js(w[n])),x=>x.id||x.name);r=js({...w,logs:f('logs'),presets:f('presets')})}
    else if(k==='wr_paid')r=js(map(obj(b),obj(m),obj(t)));
    else if(k==='wr_pearl')r=String(add(b,m,t));
    else if(k==='wr_tm'){r=tmOf(m)>tmOf(t)?m:t;if(!obj(m).done&&!obj(t).done)r=js({...obj(r),bank:add(obj(b).bank,obj(m).bank,obj(t).bank)})}/* 튜토리얼 중에 모아 둔 XP(bank)는 두 기기 것을 더함 (2026-12-28 2차 감사) */
    else if(k==='wr_exp')r=obj(M.wr_tm).done&&obj(T.wr_tm).done&&obj(B.wr_tm).done?String(add(b,m,t)):String(Math.max(num(m),num(t)));
    else if(/^wr_train_/.test(k))r=String(Math.min(4,add(b,m,t)));
    else if(/^wr_btday_/.test(k))r=String(Math.max(num(m),num(t)));
    else if(MGN.test(k)){const y=obj(m),z=obj(t);r={};for(const q of new Set([...Object.keys(y),...Object.keys(z)]))r[q]=Math.max(num(y[q]),num(z[q]));r=js(r)}
    else if(k==='wr_qst'){const z=obj(m),w=obj(t),c={};for(const q in {...z.c,...w.c})c[q]=Math.max(num((z.c||{})[q]),num((w.c||{})[q]));r=z.d===w.d?js({d:w.d,c,p:[...new Set([...(w.p||[]),...(z.p||[])])]}):String(z.d)>String(w.d)?m:t}/* 오늘의 퀘스트 */
    else if(k==='wr_spl'){const y=obj(m),z=obj(t),n=String(y.d||'')>String(z.d||'')?y:z,f=q=>Math.max(num(y[q]),num(z[q]))||1;r=js({...n,chest:f('chest'),cat:f('cat')})}/* 보물찾기·고양이 찾기 단계 */
    else if(k==='wr_qd'){const y=obj(b),z=obj(m),w=obj(t);r=z.d===w.d?js({...w,n:Math.min(4,add(y.d===w.d?y.n:0,z.n,w.n)),seen:[...new Set([...(w.seen||[]),...(z.seen||[])])],fail:Math.max(num(z.fail),num(w.fail))}):t}
    else if(k==='whales:marine:guest:solo:v1'||k==='whales:triple:solo:v1'){const y=obj(m),z=obj(t);r={...z};for(const q in y)r[q]=z[q]?{...z[q],stars:Math.max(num(z[q].stars),num(y[q].stars)),score:Math.max(num(z[q].score),num(y[q].score))}:y[q];r=js(r)}
    else if(k==='whales:local:wallet:v1')r=js(wallet(obj(b),obj(m),obj(t)));
    else if(k==='whales:triple:items:v1'){const f=x=>x?arr(x):[3,3,3,3],y=f(b),z=f(m);r=js(f(t).map((n,i)=>add(y[i],z[i],n)))}
    else if(k==='whales:triple:ta:v1'){const y=obj(m);r={...obj(t)};for(const q in y)r[q]=r[q]?Math.min(r[q],y[q]):y[q];r=js(r)}
    else if(k==='whales:triple:daily:v1'){const y=obj(b),z=obj(m),w=obj(t),f=q=>add(y.day===w.day?y[q]:0,z[q],w[q]);r=z.day===w.day?js({...w,wins:f('wins'),discoveries:f('discoveries'),claimed:{...obj(z.claimed),...obj(w.claimed)}}):String(z.day)>String(w.day)?m:t}
    else if(k==='whales:aquarium:v1'){const y=obj(m),z=obj(t);r=js({...z,tier:Math.max(1,num(y.tier),num(z.tier)),seen:[...new Set([...(z.seen||[]),...(y.seen||[])])]})}
    else if(k==='whales:marine:release:v1'){const y=obj(b),z=obj(m),w=obj(t);r=js({...w,day:Math.max(num(z.day),num(w.day)),today:z.day===w.day?add(y.day===w.day?y.today:0,z.today,w.today):num(z.day)>num(w.day)?z.today:w.today,total:add(y.total,z.total,w.total),bonuses:add(y.bonuses,z.bonuses,w.bonuses)})}
    else r=t;
    if(r!==undefined)o[k]=r}
  /* 두 기기에서 같은 날 똑같이 받은 하루 한 번 보상은 한 번만 */
  {let p=0,x=0;
  /* 출석 진주 10·XP 20은 날마다 한 번 (2026-12-28 2차 감사). 출석한 날 = 날 목록 wr_ckd + 마지막 날 wr_checkin(옛 화면은 이것만 적음). 두 기기가 같은 날 받았으면 하루치씩 뺌(자정을 사이에 두어도, 튜토리얼 중이어도).
     기준(B)을 모르면 진주·XP는 서버 것이므로, 서버가 모르는 날에 이 기기에서 받은 것을 더함. 합친 뒤 마지막 날은 늦은 날 — 옛 날로 돌아가면 오늘 또 받게 됨 */
  const cf=d=>String(d).split('-').reduce((a,v)=>a*100+num(v),0),ck=q=>[...new Set([...arr(q.wr_ckd),q.wr_checkin].filter(d=>d&&typeof d==='string'))].sort((a,c)=>cf(a)-cf(c)),cb=ck(B),cm=ck(M),ct=ck(T),ca=ck({wr_ckd:js([...cm,...ct])});
  if(ca.length){o.wr_checkin=ca[ca.length-1];if(M.wr_ckd||T.wr_ckd)o.wr_ckd=js(ca.slice(-31))}
  const cn=nb?-cm.filter(d=>!ct.includes(d)&&(!ct.length||cf(d)>cf(ct[0]))).length:cm.filter(d=>ct.includes(d)&&!cb.includes(d)).length;if(!nb||T.wr_pearl!==undefined)p+=10*cn;if(!nb||T.wr_exp!==undefined)x+=20*cn;/* 기준도 서버 값도 없으면 이 기기 값을 그대로 쓰므로(출석까지 든 값) 다시 더하지 않음 */
  /* 큰 쓰레기 보상(받은 표시 '쪽-번호|진주|XP'): 두 기기가 같은 것을 받았으면 한 번만. 기준을 모르면 진주가 서버 것이므로 표시도 서버 것 — 아직 저장 안 된 보상은 서버가 다시 보냄 (2027-01-01) */
  {const gt=q=>arr(q.wr_btgot).map(String),gb=gt(B),gm=gt(M),gs=gt(T);if(!nb){for(const v of new Set(gm))if(gs.includes(v)&&!gb.includes(v)){const a=v.split('|');p+=num(a[1]);x+=num(a[2])}}else if(T.wr_pearl!==undefined){if(T.wr_btgot===undefined)delete o.wr_btgot;else o.wr_btgot=T.wr_btgot}}
  if(!nb){const td=today(),tr='wr_train_'+td,Q=o=>{const q=obj(o.wr_qst);return q.p||[]},bq=obj(B.wr_qst).d===obj(M.wr_qst).d?Q(B):[],q2=obj(M.wr_qst).d===obj(T.wr_qst).d?Q(M).filter(i=>Q(T).includes(i)&&!bq.includes(i)).length:0;
    p+=3*q2;x+=10*q2;
    const n=Math.max(0,Math.min(num(M[tr])-num(B[tr]),num(M[tr])+num(T[tr])-num(B[tr])-4));p+=10*n;x+=10*n}
    const tM=obj(M.wr_tm),tT=obj(T.wr_tm),tm=obj(o.wr_tm);if(p)o.wr_pearl=String(Math.max(0,num(o.wr_pearl)-p));
    if(x&&tM.done&&tT.done&&(nb||obj(B.wr_tm).done))o.wr_exp=String(Math.max(0,num(o.wr_exp)-x));else if(x&&tm.L&&!tM.done&&!tT.done)o.wr_tm=js({...tm,bank:Math.max(0,num(tm.bank)-x)})/* 튜토리얼 중에는 XP가 bank에 있음 */
    /* 한 기기는 졸업했고 다른 기기는 아직 튜토리얼이면(2026-12-28 2차 감사): 아직인 기기가 그사이 모은 XP(bank)를 졸업한 기록에 더함. 두 기기가 같이 받은 것(x)은 빼고, 졸업 때처럼 모두 370까지만 */
    if(!nb&&!!tM.done!==!!tT.done&&!obj(B.wr_tm).done){const d=tM.done?tM:tT,u=tM.done?tT:tM,bk=num(d.bank),n=u.L?Math.max(0,num(u.bank)-num(obj(B.wr_tm).bank)-x):0,e=Math.min(370,bk+n)-Math.min(370,bk);
      if(n){o.wr_tm=js({...tm,bank:bk+n});if(e>0)o.wr_exp=String(num(o.wr_exp)+e)}}}
  return o}
AC.mix=merge;/* 창 두 개 (index.html winMix): 이 창이 들고 있던 값과 다른 창이 저장한 값을 같은 규칙으로 합침 (2026-12-29) */
/* ==== 합치기 끝 */
/* 서버 기록을 받아 이 기기에 씀. fresh = 새로 로그인(합치지 않음). 이 기기에만 두는 것(LOCAL — 아직 못 받은 보상 wr_payq 등)은 그대로 */
/* 쓰다가 자리가 모자라면 쓰기 전으로 되돌리고 false (2026-12-29 2차 감사): 일부만 남은 기록이 서버 기록을 덮거나, 못 보낸 기록이 사라지지 않게. 자리가 나면 다음 확인에서 다시 받음 */
function take(row,base,fresh){if(!fresh&&AC.wait())return false;AC.stop=true;const T=clean(row.data),stay=keys().filter(k=>LOCAL.test(k)).map(k=>[k,g(k)]),o=fresh?T:merge(base,pick(send),T),all=pick(()=>true),lv=LV.map(k=>[k,g(k)]);
  L.removeItem('ac_rev');L.removeItem('ac_base');tryOff();
  try{wipe();put(o);stay.forEach(([k,v])=>s(k,v));devIn(row.data);s('ac_rev',row.rev);s('ac_sent',hash(T));adult()}
  catch(e){LV.forEach(k=>L.removeItem(k));wipe();let ok=true;for(const k in all)try{s(k,all[k])}catch(x){ok=false}if(ok)for(const [k,v] of lv)if(v!=null)keep(k,v);AC.stop=false;if(!fresh&&!warned){warned=true;AC.say('휴대폰 저장 공간이 부족해요')}return false}
  keep('ac_base',js(T));next();return true}
const table=()=>sb.from('player_saves');
/* 창끼리도 한 번에 하나씩 (2026-12-29): 한 창이 서버와 맞추는 동안 다른 창은 차례를 기다림. LKW만큼 기다려도 안 오면(그 창이 매달리거나 얼었음) 차례를 넘겨받아 그대로 함. 화면을 떠날 때(lkQ까지)는 기다리지 않음. navigator.locks가 없으면 전처럼 바로 */
const LKW=4000;let lkQ=0,lkGo=null;
const lk=f=>{const N=navigator.locks;if(!N||Date.now()<lkQ)return f();return new Promise((ok,no)=>{let p=null,t=0;
  const run=()=>{if(p)return p;clearTimeout(t);lkGo=null;p=Promise.resolve().then(f);p.then(ok,no);return p=p.catch(()=>{})},ask=o=>{try{N.request('ac_sync',o,run).catch(run)}catch(e){run()}};
  lkGo=run;t=setTimeout(()=>{run();ask({steal:true})},LKW);ask({})})};
const one=f=>(job=job.then(()=>lk(f)).catch(()=>false));/* 한 번에 하나씩 */
const same=(rev,d)=>{s('ac_rev',rev);s('ac_sent',hash(d));keep('ac_base',js(d));tryOff()};
const mineOf=(d,y)=>!!y&&[...new Set([...Object.keys(d),...Object.keys(y)])].every(k=>d[k]===y[k]||k==='wr_own2'||k.startsWith('whales:')||FIX.some(f=>f[1]===k));/* 서버 기록이 내가 보낸 것(서버가 고친 것만 다름)인가 */
const raw=d=>{const o={};for(const k in d||{})if(MINE.test(k)&&!DEV.test(k)&&!LOCAL.test(k)&&typeof d[k]==='string')o[k]=d[k];return o};
async function pull(){const rv=g('ac_rev'),r=await table().select('data,rev').eq('user_id',AC.uid).maybeSingle();if(r.error||!AC.own()||g('ac_rev')!==rv)return false;
  if(!r.data||r.data.rev===+g('ac_rev')){if(!r.data)s('ac_rev',0);if(!g('ac_tn'))tryOff();return true}/* 표시(ac_tn)가 있는 저장은 늦게 도착할 수 있으므로 지우지 않고, push가 같은 것을 같은 표시로 다시 보냄 (2026-12-28 1차 감사) */
  const T=clean(r.data.data),y0=jp(g('ac_try')),y=y0&&clean(y0),tn=g('ac_tn'),in1=!!tn&&devs(r.data.data[DK]).some(v=>v[0]===g('ac_dev')&&v[1]===tn)/* 보낸 것이 들어갔나: 저장 표시로 확실히 앎 */,b0=jp(g('ac_base')),mine=y0&&tn?in1:mineOf(raw(r.data.data),y0&&raw(y0))/* 표시가 없던 옛 저장. 내가 보낸 것인지는 지난 날짜 기록까지 든 원본끼리 비교 (2026-12-28): 한쪽만 빼면 내 것인 줄 몰라 진주가 두 번 더해지고, 둘 다 빼면 다른 기기가 날짜 기록만 바꾼 것을 내 것으로 알아 진주를 잃음 */;if(mine&&hash(T)===hash(y)){devIn(r.data.data);same(r.data.rev,T);return true}/* 보낸 것이 저장됐는데 답만 못 받은 경우 */
  const now=pick(send);if(hash(now)===hash(T)&&(!b0||hash(clean(b0))===hash(T))/* 두 곳이 우연히 똑같이 번 것이면 합침 */){devIn(r.data.data);same(r.data.rev,T);return true}return take(r.data,mine?y:b0||(hash(now)===g('ac_sent')?now:null))}
async function push(){if(!live||!AC.own())return false;if(refix&&AC.wait())return false;
  if(g('ac_try')&&(!await pull()||AC.stop))return false;/* 지난번에 보낸 것이 저장됐는지부터 확인 */
  const y=g('ac_tn')&&jp(g('ac_try'))/* 답을 못 받은 저장: 먼저 온 것 하나만 들어가고, 어느 쪽이든 표시로 내 것인 줄 앎 */,data=y||pick(send),h=hash(data);if(!y&&h===g('ac_sent')){if(!g('ac_base'))keep('ac_base',js(data));return true}
  const rev=+g('ac_rev')||0,st=y?stamp(g('ac_tn')):stamp(),body={...data,[DK]:st};keep('ac_try',js(data));
  const r=rev?await table().update({data:body,rev:rev+1}).eq('user_id',AC.uid).eq('rev',rev).select(SEL):await table().insert({user_id:AC.uid,data:body,rev:1}).select(SEL);
  if(!AC.own())return false;
  if(r.error&&r.error.code==='23503'){await clear('이미 탈퇴한 계정이에요');return false}/* 다른 기기에서 이미 탈퇴함 */
  if(r.error&&r.error.code!=='23505'){const c=r.error.code||'',st=+r.status||0;if(/^(22|23)/.test(c)||st>=400&&st<500&&![401,403,408,429].includes(st))tryOff();/* 서버가 내용 때문에 거절한 것(너무 큼·못 받는 글자)은 들어갔을 리 없으므로 다시 보내지 않음: 다음에는 지금 기록으로. 끊김·시간 초과·서버 고장은 그대로 다시 보냄 */if(!warned&&navigator.onLine){warned=true;AC.say('기록을 서버에 저장하지 못했어요.\n잠시 뒤 다시 저장할게요')}return false}
  if(r.error||!r.data.length){await pull();return false}
  if((+g('ac_rev')||0)!==rev)return false;keep(DK,st);same(r.data[0].rev,data);warned=false;refix=false;
  /* 2026-12-23 저장 검사(docs/supabase_econ.sql): 서버가 진주·XP나 한 번 받은 표시를 고쳐 저장했으면 서버 기록을 받아 맞춤 */
  const v=r.data[0];if(FIX.some(([a,k])=>(v[a]??null)!==(data[k]??null))){const f=await table().select('data,rev').eq('user_id',AC.uid).maybeSingle();if(!AC.own())return false;if(!f.error&&f.data&&f.data.rev===v.rev&&+g('ac_rev')===v.rev&&!take(f.data,data)){refix=true;s('ac_sent','')}}/* 훈련 중이면 끝난 뒤 다시 맞춤 */
  return y?push():true}
/* 스토어에서 사기·중고로 팔기 (2026-12-28, docs/supabase_buy.sql econ_buy2·econ_sell2): 서버가 저장된 기록에서 진주·물건을 한 번에 바꾸고, 바꾼 칸(x.d)을 돌려줌. 저장과 한 줄로 세워 서로 끼어들지 않음.
   답을 못 받으면 한 번 더 물음(서버는 또 빼거나 주지 않고 같은 답을 줌). 그래도 못 받거나 그사이 다른 곳이 저장했으면 서버 기록과 합침 — 화면이 새로 열리고 바뀐 진주·물건이 들어 있음 */
const lim=p=>Promise.race([p,new Promise(r=>setTimeout(()=>r({error:{code:'slow'}}),1e4))]);/* 답이 매달려 뒤 저장까지 막지 않게 10초까지만 */
AC.deal=(fn,arg,done)=>one(async()=>{if(!live||AC.stop||!await push()||AC.stop||refix)return{e:'net'};
  const rev=+g('ac_rev')||0,b=jp(g('ac_base'))||pick(send);let r;for(let i=0;i<2;i++){try{r=await lim(sb.rpc(fn,arg))}catch(e){r={error:{code:''}}}if(!r.error||r.error.code==='PGRST202')break}
  if(!AC.own())return{e:'net'};if(r.error&&r.error.code==='PGRST202')return{e:'soon'};const x=r.data;if(!r.error&&x&&x.e)return x;
  if(r.error||!x||!x.mine||x.rev!==rev+1){if(!g('ac_try')&&(+g('ac_rev')||0)===rev)keep('ac_try',js(b));/* 기다리는 사이 옆 창이 저장했거나 저장하는 중이면 그 창의 기록을 낡은 것으로 덮지 않음 (2026-12-29 1차 감사) */await pull();return{e:'net'}}
  if((+g('ac_rev')||0)===rev)same(x.rev,{...b,...x.d});if(done)done(x);/* 화면의 진주·물건도 여기서 바로: 한 겹이라도 늦으면 그 틈에 줄 서 있던 저장이 사기 전 진주를 올려 값이 두 번 빠졌음 (2026-12-28 1차 감사) */return x});
const FIX=[['p','wr_pearl'],['x','wr_exp'],['w','wr_welcome'],['gr','wr_grad'],['sp','wr_sprefund'],['cf','wr_cfref'],['t','wr_tm'],['mf','wr_mcfix']],SEL='rev,'+FIX.map(([a,k])=>a+':data->>'+k).join(',');
async function enter(uid){/* 새로 로그인: 서버 기록을 먼저 받아 본 뒤에 기기 기록을 바꿈 */
  const r=await table().select('data,rev').eq('user_id',uid).maybeSingle();if(r.error)throw r.error;if(!AC.own())return;/* 다른 창이 먼저 들어왔으면 새로 열어 그대로 이어 감 */
  if(!r.data&&!g('ac_adult')){/* 처음 가입인데 만 19세 확인이 없음(로그인이 풀렸거나 다른 곳에서 로그인해 로그아웃된 기기에서 다른 카카오 계정으로 들어옴): 가입시키지 않고 확인부터 물음 */AC.stop=true;try{await sb.auth.signOut({scope:'local'})}catch(e){}L.removeItem('ac_session');try{sessionStorage.setItem('ac_age','1')}catch(e){}reload();return}
  AC.stop=true;carry=!AC.uid&&!r.data?guestCarry():{};if(!AC.uid)try{s('ac_guest',JSON.stringify(pick(()=>true)))}catch(e){AC.stop=false;throw new Error('left')}/* 비회원 기록 보관. 자리가 없으면 아직 아무것도 바꾸지 않았으니 로그인만 멈추고 비회원으로 이어 감 */
  spOut();if(!leftOut()){let n=3;try{n=+(sessionStorage.getItem('ac_lf')||0)+1;sessionStorage.setItem('ac_lf',n)}catch(e){}if(n<3){L.removeItem(spKey(g('ac_uid')));AC.stop=false;throw new Error('left')}}/* 앞 회원의 못 보낸 기록을 남길 자리가 없음: 두 번까지는 로그인을 멈추고 그 기록을 지킴 */
  const back=()=>{const w=g('wr_sp');LV.forEach(k=>L.removeItem(k));wipe();L.removeItem('ac_uid');guestIn();try{if(w&&JSON.parse(w).u===uid)keep(spKey(uid),w)}catch(e){}AC.uid=null;late=!early;AC.stop=late;throw new Error('left')};/* 자리가 모자라 회원 기록을 다 쓰지 못함: 비회원으로 되돌림. 자리가 나면 다음 로그인에서. late = 게임이 이미 앞 회원 값으로 시작했음: 그 값이 비회원 칸에 저장되지 않게 멈춘 채 아래에서 새로 엶 (2026-12-29) */
  LV.forEach(k=>L.removeItem(k));wipe();let lf=false;try{s('ac_uid',uid);lf=leftIn(uid)}catch(e){back()}if(!lf&&g(leftKey(uid)))back();/* 돌려놓을 자리가 없음: 보관본은 지킴 */
  try{sessionStorage.removeItem('ac_lf')}catch(e){}/* 로그인됐으니 멈춘 횟수는 처음부터 */
  try{s('wr_join','kakao');spIn(uid)}catch(e){if(!lf)back()}
  if(lf){AC.uid=uid;if(!early){try{adult()}catch(e){}next();return}/* 답이 늦어 게임이 이미 비회원으로 시작했음: 그 값이 회원 칸에 저장되기 전에 바로 새로 열고 거기서 합침 (2026-12-29 3차 점검, 전에는 서버의 회원 기록이 비회원 값으로 덮였음) */AC.stop=false;await pull();if(!AC.stop){try{adult()}catch(e){}next()}return}/* 못 보낸 기록이 남아 있던 회원: 인터넷 없이 쓰다 돌아온 기기와 같은 길로 합침 */
  if(r.data){if(!take(r.data,null,true))back()}else{try{put(carry);s('ac_rev',0);adult()}catch(e){back()}next()}}
/* 비회원 → 처음 가입 (2026-12-23 사용자 '튜토리얼·레벨만'): 튜토리얼 임무 진행과 레벨 XP(비회원은 Lv3까지 = 최대 230), 튜토리얼에서 산 조리만 넘김. 진주·옷·기록은 0부터(가입 축하 100) */
let carry={},late=false;
function guestCarry(){const o={};try{const t=JSON.parse(g('wr_tm')||'null');if(t&&!t.done&&t.L){o.wr_tm=JSON.stringify({L:Math.min(+t.L||1,3),k:+t.k||0,c:t.c||{},bank:0,sav:0});o.wr_exp=String(Math.min(+g('wr_exp')||0,230))}
  const own=(JSON.parse(g('wr_own2')||'[]')||[]).filter(x=>/^g_shoe_flipflop_[a-z]+$/.test(x)).slice(0,1);if(own.length){o.wr_own2=JSON.stringify(own);const w=JSON.parse(g('wr_wear')||'null');if(w&&w.gear&&w.gear.shoe==='flipflop_'+own[0].slice(16))o.wr_wear=JSON.stringify({g:w.g,gear:{shoe:w.gear.shoe}})}}catch(e){}return o}
async function login(){if(!AC.ok){AC.say('카카오 로그인 준비중');return}
  const {error}=await sb.auth.signInWithOAuth({provider:'kakao',options:{redirectTo:location.origin+location.pathname}});if(error)AC.say('카카오 로그인을 열지 못했어요.\n잠시 뒤 다시 해 주세요')}
async function logout(){/* 다 저장한 뒤에만 나감. 못 했으면 false */
  await one(push);if(AC.stop)return true;if(g('ac_sent')!==hash(pick(send)))return false;
  await clear();return true}
async function leave(){/* 회원 탈퇴: 서버 함수 delete_me가 내 계정을 지우면 기록(player_saves)도 함께 지워짐. 못 했으면 false */
  return one(async()=>{if(AC.stop||!live)return false;const {error}=await sb.rpc('delete_me');if(error)return false;await clear('회원 탈퇴가 끝났어요');return true})}
async function clear(bye){/* 이 기기에서 회원 기록을 치우고 비회원 기록을 되돌림. bye = 탈퇴한 계정(여기서 했거나 다른 기기에서 이미 함): 이 휴대폰의 단체사진 앨범도 지움 */
  AC.stop=true;if(AC.uid&&g('ac_uid')!==AC.uid){reload();return}/* 같은 브라우저의 다른 창에서 이미 로그아웃함: 비회원 기록을 지우지 않게 */if(bye){try{sessionStorage.setItem('ac_bye',bye)}catch(e){}try{await window.ALB.drop(AC.uid)}catch(e){}}
  try{await sb.auth.signOut({scope:'local'})}catch(e){}
  if(AC.uid&&g('ac_uid')!==AC.uid){reload();return}/* 답을 기다리는 사이 다른 창이 먼저 치웠음: 또 치우면 되돌린 비회원 기록이 사라짐 */
  L.removeItem('ac_session');/* 서버에 못 알렸어도 이 기기의 로그인은 지움 */
  if(bye){L.removeItem(spKey(g('ac_uid')));L.removeItem(leftKey(g('ac_uid')))}else{spOut();if(!leftOut()){L.removeItem(spKey(g('ac_uid')));reload();return}/* 남길 자리가 없으면 기록을 지우지 않고 '로그인이 풀린 회원'으로 둠: 다시 로그인하면 이어서 저장 */}/* bye = 탈퇴 */
  LV.forEach(k=>L.removeItem(k));wipe();['ac_uid','ac_adult'].forEach(k=>L.removeItem(k));guestIn();reload()}
/* 계정 정지 (2026-12-17): 정지됐으면 안내할 내용을 남기고 로그아웃. 서버 기록은 그대로. 확인을 못 했으면(인터넷 끊김 등) 막지 않음 — 저장은 서버가 막음(account_ok) */
async function status(){if(AC.me)AC.me.out=false;/* 답을 못 받으면 로그아웃시키지 않음 */try{const r=await sb.rpc('chat_me');if(!r.error){AC.me=r.data;AC.meAt=Date.now()}}catch(e){}return AC.me&&AC.me.ban&&AC.me.ban.kind==='account'?AC.me.ban:null}
async function kick(b){AC.stop=true;try{sessionStorage.setItem('ac_ban',JSON.stringify(b))}catch(e){}if(AC.uid){await clear();return}try{await sb.auth.signOut({scope:'local'})}catch(e){}L.removeItem('ac_session');L.removeItem('ac_adult');reload()}
/* 한 곳에서만 로그인 (2026-12-28 대표, docs/supabase_one.sql): 서버가 '다른 곳에서 나중에 로그인함'(out)이라고 하면 못 보낸 기록을 저장한 뒤 이 기기에서만 로그아웃. 운영자는 서버가 늘 아니라고 함.
   훈련·오락실·로그북 중이면 끝난 뒤 다음 확인(약 20초마다)에. 저장이 세 번 안 되면 그 회원 이름표로 남기고(leftOut) 로그아웃. 인터넷이 없으면 물을 수 없으니 그대로 */
let mvN=0,mving=false;
async function moved(){if(mving||!live||AC.stop||AC.wait()||AC.hold())return;mving=true;try{await one(push);if(AC.stop||AC.wait()||AC.hold())return;if(owed()&&++mvN<3)return;
  let r;try{r=await sb.rpc('chat_me')}catch(e){return}if(AC.stop||!AC.own()||AC.wait()||AC.hold()||r.error||!r.data||!r.data.out)return;/* 로그아웃 직전에 다시 물음: 그사이 옆 창에서 다시 로그인했으면 그만둠. 답이 없어도 */
  try{sessionStorage.setItem('ac_moved','1')}catch(e){}await clear()}finally{mving=false}}
if(!AC.ok){done();return}
/* 대전 초대 주소(?go=mc|tm&code=방코드)의 code는 방 코드: 카카오 로그인이 돌려준 code로 읽고 지우던 것 고침 (2026-12-28, 그래서 초대 링크로 방에 못 갔음). 로그인 확인보다 먼저 wr_go(게임:방코드:연 때)로 옮겨 두면 맵이 준비된 뒤 goLink(index.html)가 열어 줌 */
{const z=new URLSearchParams(location.search),w=z.get('go');if(w==='mc'||w==='tm')try{sessionStorage.setItem('wr_go',w+':'+(z.get('code')||'').replace(/[^0-9A-Za-z]/g,'').slice(0,8)+':'+Date.now());history.replaceState(null,'',location.pathname)}catch(e){}}
const q=new URLSearchParams(location.search),back=q.has('code')||q.has('error');AC.busy=back;
sb=supabase.createClient(URL_,KEY,{auth:{flowType:'pkce',storageKey:'ac_session'}});
const netErr=e=>!!e&&(e.name==='AuthRetryableFetchError'||navigator.onLine===false);/* 로그인이 풀린 것이 아니라 인터넷이 없어 확인을 못 한 것 */
(async()=>{let ses=null,fresh=false,full=false;/* full = 저장 공간이 모자라 로그인을 멈춤 */try{const r=await sb.auth.getSession();ses=r.data.session;off=netErr(r.error)}catch(e){off=navigator.onLine===false}
  try{if(ses&&ses.user.id!==AC.uid){AC.busy=true;const b=await status();if(b){await kick(b);return}await enter(ses.user.id);if(AC.stop)return;fresh=true}}catch(e){const so=sb.auth.signOut({scope:'local'}).catch(()=>{});await(late?Promise.race([so,new Promise(r=>setTimeout(r,3000))]):so);ses=null;AC.err=true;full=!!e&&(e.message==='left'||e.name==='QuotaExceededError');
    if(late){L.removeItem('ac_session');/* 서버에 못 알렸으면 로그인이 남아 새로 열기가 되풀이됨 */try{sessionStorage.setItem('ac_full','1')}catch(x){}reload();return}}/* 안내는 새로 연 뒤에 */
  if(back){history.replaceState(null,'',location.pathname)}
  if(q.has('error'))try{if(/^(mc|tm):/.test(sessionStorage.getItem('wr_go')||''))sessionStorage.removeItem('wr_go')}catch(e){}/* 카카오 로그인을 취소했으면 초대도 버림 */
  AC.busy=false;live=!!ses;AC.out=!!AC.uid&&!live&&!off;AC.redraw();
  try{if(sessionStorage.getItem('ac_full')){sessionStorage.removeItem('ac_full');AC.err=full=true}}catch(e){}
  if((back||AC.err)&&!ses)AC.say(full?'휴대폰 저장 공간이 부족해요':'카카오 로그인을 마치지 못했어요.\n다시 해 주세요');else if(AC.out&&navigator.onLine)AC.say('로그인이 풀렸어요.\n☰ 메뉴에서 다시 로그인해 주세요');
  const look=async f=>{if(!live||AC.stop)return;if(!f&&Date.now()-(AC.meAt||0)<22000)return;const b=await status();if(AC.stop)return;if(b)kick(b);else{AC.redraw();if(AC.me&&AC.me.out)moved()}};
  /* 2026-12-22: 맵에 있으면 게임이 맵 알림(map_tick)에 실어 20초마다 받음 — 그때는 여기서 따로 부르지 않음 */
  AC.meDue=()=>live&&!AC.stop&&Date.now()-(AC.meAt||0)>20000;
  AC.took=me=>{if(!live||AC.stop)return;if(!me||me.e||!('adm' in me)){AC.meAt=0;return}/* 서버가 잠깐 실패하면 전 상태 그대로, 다음에 따로 물어봄 (2026-12-22) */AC.me=me;AC.meAt=Date.now();if(me.ban&&me.ban.kind==='account')kick(me.ban);else{AC.redraw();if(me.out)moved()}};
  const start=async f=>{const st=f?null:status();/* 정지됐는지·다른 곳에서 로그인했는지를 기록 확인과 함께 물어 로딩 중에 끝냄 */if(!f)await one(pull);setTimeout(done,1500);/* 게임은 기록 확인까지 기다리고, 저장(서버가 고쳐 줄 수 있음)은 1.5초까지만 기다림 */const ok=await one(push);if(st){const b=await st;if(!AC.stop){if(b){kick(b);return ok}if(AC.me&&AC.me.out)await moved();if(!AC.stop)AC.redraw()}}done();return ok};
  /* 인터넷 없이 열었으면(off) 돌아왔을 때 로그인을 다시 확인하고 바로 저장 (2026-12-26). 전에는 게임을 다시 열어야 저장됐음 */
  let again=false;const relink=async()=>{if(again||live||!off||AC.stop||!AC.uid)return false;again=true;
    try{const r=await sb.auth.getSession(),x=r.data.session;if(x&&x.user.id===AC.uid){live=true;off=false;AC.out=false;AC.redraw();return await start()}
      if(!x&&!netErr(r.error)){off=false;AC.out=true;AC.redraw();AC.say('로그인이 풀렸어요.\n☰ 메뉴에서 다시 로그인해 주세요')}}catch(e){}finally{again=false}return false};
  AC.sync=()=>live?one(push):relink();
  if(live)start(fresh);else done();/* 방금 enter에서 받은 기록이면 다시 받지 않음 */
  setInterval(()=>{if(!document.hidden)look()},10000);/* 새 쪽지·방명록 알림 확인 20초마다 (2026-12-21, 전에는 1분) */
  const tick=()=>{if(!AC.own())return;if(live)one(push);else relink()};setInterval(tick,20000);addEventListener('online',tick);
  document.addEventListener('visibilitychange',()=>{if(!live||AC.stop){if(!document.hidden)relink();return}if(document.hidden){lkQ=Date.now()+1500;if(lkGo)lkGo();tick()}else{lkQ=0;one(async()=>{if(await push())await pull()});look(1)}})})();
})();
