/* 카카오 로그인 + 진행 기록 서버 저장 (2026-12-17). 게임은 지금처럼 기기(localStorage)에 쓰고, 회원이면 그 기록을 통째로 Supabase player_saves 한 줄에 맞춘다.
   - 로그인: 회원 기록이 서버에 있으면 받아 오고, 처음이면 0부터 시작. 그 기기의 비회원 기록은 따로 두었다가 로그아웃하면 되돌림
   - 저장: 20초마다·화면을 떠날 때, 바뀐 것이 있을 때만. 다른 기기에서 더 새로 저장했으면(rev) 그쪽을 받아 옴
   - KEY에는 공개 키(publishable/anon)만. service_role 키·카카오 시크릿은 절대 넣지 않는다. 공개 키는 원래 공개용이고 기록은 RLS(docs/supabase.sql)가 지킨다
   저장할 때 서버가 하루 진주·XP 증가와 한 번 받은 표시를 검사함(docs/supabase_econ.sql, 2026-12-23). 산 물건 목록도 서버 기록과 대조(V152) */
(function(){
const URL_='https://wbspqgciwsnqiiblmvzi.supabase.co',KEY='sb_publishable_MrWQBoPuaM4rrIolcGFfSQ_2hyu_8X0';
const L=localStorage,DEV=/^(wr_testopen|wr_wave3|wr_lang|wr_guide_lang|wr_sea_last)$/,/* 기기 설정: 건드리지 않음 */
  LOCAL=/^(wr_pos13|wr_join|wr_shouts|wr_bugs|wr_wish|wr_payq|whales:(art:v1:\d+|bgm:pos|arena:resume:v1|qa|resort:lv|lang))$/,/* whales: 중 이 기기에만 = 마린커넥트 판 섞기 순번·음악 위치·대전 이어하기·시험 표시·리조트가 열 때 넣는 레벨·언어 */
/* 이 기기에만: 서버에 보내지 않음 (버그 사진은 너무 크고, 바라는 점은 이름 없이 남기는 글) */
  MINE=/^(wr_|static\.stopwatch\.|depth-rehearsal-|whales-|whales:)/,DAY=/_(\d{4}-\d{1,2}-\d{1,2})$/;
const g=k=>L.getItem(k),s=(k,v)=>L.setItem(k,v);
const keys=()=>{const a=[];for(let i=0;i<L.length;i++){const k=L.key(i);if(MINE.test(k)&&!DEV.test(k))a.push(k)}return a.sort()};
const today=()=>{const d=new Date();return d.getFullYear()+'-'+(d.getMonth()+1)+'-'+d.getDate()};
const send=k=>{if(LOCAL.test(k))return false;const m=DAY.exec(k);return !m||m[1]===today()};/* 지난 날짜 기록은 보내지 않음 */
const pick=f=>{const o={};for(const k of keys())if(f(k))o[k]=g(k);return o};
const canon=o=>JSON.stringify(Object.keys(o).sort().map(k=>[k,o[k]]));
const hash=o=>{const t=canon(o);let h=5381;for(let i=0;i<t.length;i++)h=(h*33^t.charCodeAt(i))>>>0;return t.length+'.'+h};
const wipe=()=>keys().forEach(k=>L.removeItem(k)),put=o=>{for(const k in o)if(MINE.test(k)&&!DEV.test(k)&&typeof o[k]==='string')s(k,o[k])};
const AC=window.AC={ok:!!KEY&&!!window.supabase,uid:null,busy:false,stop:false,msg:'',say(t){AC.msg=t},/* 게임이 준비되기 전 안내는 들고 있다가 게임이 띄움 */redraw(){},login,logout,leave,
  me:null,/* 채팅·정지 상태 {ban,adm,rep,dm} (docs/supabase_chat.sql chat_me) */rpc:(n,a)=>sb.rpc(n,a),sync:()=>one(push),
  tok:async()=>{try{return (await sb.auth.getSession()).data.session?.access_token||''}catch(e){return ''}}/* 마린커넥트 실시간 대전 입장 확인용 (tools/mc-match) */};
let sb=null,live=false,warned=false,job=Promise.resolve();
AC.uid=g('ac_uid');try{AC.bye=sessionStorage.getItem('ac_bye')||'';sessionStorage.removeItem('ac_bye');AC.banned=JSON.parse(sessionStorage.getItem('ac_ban')||'null');sessionStorage.removeItem('ac_ban')}catch(e){}
const reload=()=>{AC.stop=true;location.replace(location.pathname+(/[?&]go=wish(&|$)/.test(location.search)?'?go=wish':/[?&]go=mc(&|$)/.test(location.search)?location.search:''))};/* ?go=wish(바라는 점 바로 가기)는 새로 고쳐도 남김 *//* stop: 새로 고치는 사이 게임이 옛 기록을 덮어쓰지 않게 */
const adult=()=>{const v=g('ac_adult');if(v&&!g('wr_adult'))s('wr_adult',v);L.removeItem('ac_adult')};/* 만 19세 이상 확인한 시각을 계정에 남김 */
function take(row){AC.stop=true;const join=g('wr_join'),pos=g('wr_pos13'),mc=Object.keys(row.data||{}).some(k=>k.startsWith('whales:'))?[]:keys().filter(k=>k.startsWith('whales:')).map(k=>[k,g(k)]);/* 2026-12-19 마린커넥트 기록(whales:)을 저장 대상에 넣음: 서버 기록에 아직 없으면 이 기기 것을 지우지 않고 둠 */wipe();put(row.data);mc.forEach(([k,v])=>s(k,v));if(join)s('wr_join',join);if(pos)s('wr_pos13',pos);s('ac_rev',row.rev);s('ac_sent',hash(pick(send)));L.removeItem('ac_try');adult();reload()}
const table=()=>sb.from('player_saves');
const one=f=>(job=job.then(f,f).catch(()=>false));/* 한 번에 하나씩 */
async function pull(){const r=await table().select('data,rev').eq('user_id',AC.uid).maybeSingle();if(r.error)return false;
  if(!r.data){s('ac_rev',0);return true}
  if(r.data.rev===+g('ac_rev'))return true;
  const h=hash(r.data.data);if(h===g('ac_try')){s('ac_rev',r.data.rev);s('ac_sent',h);return true}/* 보낸 것이 저장됐는데 답만 못 받은 경우 */
  take(r.data);return true}
async function push(){if(!live||AC.stop)return false;const data=pick(send),h=hash(data);if(h===g('ac_sent'))return true;
  const rev=+g('ac_rev')||0;s('ac_try',h);
  const r=rev?await table().update({data,rev:rev+1}).eq('user_id',AC.uid).eq('rev',rev).select(SEL):await table().insert({user_id:AC.uid,data,rev:1}).select(SEL);
  if(AC.stop)return false;
  if(r.error&&r.error.code==='23503'){await clear('이미 탈퇴한 계정이에요');return false}/* 다른 기기에서 이미 탈퇴함 */
  if(r.error&&r.error.code!=='23505'){if(!warned&&navigator.onLine){warned=true;AC.say('기록을 서버에 저장하지 못했어요.\n잠시 뒤 다시 저장할게요')}return false}
  if(r.error||!r.data.length){await pull();return false}
  s('ac_rev',r.data[0].rev);s('ac_sent',h);L.removeItem('ac_try');warned=false;
  /* 2026-12-23 저장 검사(docs/supabase_econ.sql): 서버가 진주·XP나 한 번 받은 표시를 고쳐 저장했으면 서버 기록을 받아 맞춤 */
  const v=r.data[0];if(FIX.some(([a,k])=>(v[a]??null)!==(data[k]??null))){const f=await table().select('data,rev').eq('user_id',AC.uid).maybeSingle();if(!f.error&&f.data)take(f.data)}
  return true}
const FIX=[['p','wr_pearl'],['x','wr_exp'],['w','wr_welcome'],['gr','wr_grad'],['sp','wr_sprefund'],['cf','wr_cfref'],['t','wr_tm'],['mf','wr_mcfix']],SEL='rev,'+FIX.map(([a,k])=>a+':data->>'+k).join(',');
async function enter(uid){/* 새로 로그인: 서버 기록을 먼저 받아 본 뒤에 기기 기록을 바꿈 */
  const r=await table().select('data,rev').eq('user_id',uid).maybeSingle();if(r.error)throw r.error;
  AC.stop=true;carry=!AC.uid&&!r.data?guestCarry():{};if(!AC.uid)s('ac_guest',JSON.stringify(pick(()=>true)));/* 비회원 기록 보관 */
  wipe();['ac_rev','ac_sent','ac_try'].forEach(k=>L.removeItem(k));s('ac_uid',uid);s('wr_join','kakao');
  if(r.data)take(r.data);else{put(carry);s('ac_rev',0);adult();reload()}}
/* 비회원 → 처음 가입 (2026-12-23 사용자 '튜토리얼·레벨만'): 튜토리얼 임무 진행과 레벨 XP(비회원은 Lv3까지 = 최대 230), 튜토리얼에서 산 조리만 넘김. 진주·옷·기록은 0부터(가입 축하 100) */
let carry={};
function guestCarry(){const o={};try{const t=JSON.parse(g('wr_tm')||'null');if(t&&!t.done&&t.L){o.wr_tm=JSON.stringify({L:Math.min(+t.L||1,3),k:+t.k||0,c:t.c||{},bank:0,sav:0});o.wr_exp=String(Math.min(+g('wr_exp')||0,230))}
  const own=(JSON.parse(g('wr_own2')||'[]')||[]).filter(x=>/^g_shoe_flipflop_[a-z]+$/.test(x)).slice(0,1);if(own.length){o.wr_own2=JSON.stringify(own);const w=JSON.parse(g('wr_wear')||'null');if(w&&w.gear&&w.gear.shoe==='flipflop_'+own[0].slice(16))o.wr_wear=JSON.stringify({g:w.g,gear:{shoe:w.gear.shoe}})}}catch(e){}return o}
async function login(){if(!AC.ok){AC.say('카카오 로그인 준비중');return}
  const {error}=await sb.auth.signInWithOAuth({provider:'kakao',options:{redirectTo:location.origin+location.pathname}});if(error)AC.say('카카오 로그인을 열지 못했어요.\n잠시 뒤 다시 해 주세요')}
async function logout(){/* 다 저장한 뒤에만 나감. 못 했으면 false */
  await one(push);if(AC.stop)return true;if(g('ac_sent')!==hash(pick(send)))return false;
  await clear();return true}
async function leave(){/* 회원 탈퇴: 서버 함수 delete_me가 내 계정을 지우면 기록(player_saves)도 함께 지워짐. 못 했으면 false */
  return one(async()=>{if(AC.stop||!live)return false;const {error}=await sb.rpc('delete_me');if(error)return false;await clear('회원 탈퇴가 끝났어요');return true})}
async function clear(bye){/* 이 기기에서 회원 기록을 치우고 비회원 기록을 되돌림 */
  AC.stop=true;if(bye)try{sessionStorage.setItem('ac_bye',bye)}catch(e){}
  try{await sb.auth.signOut({scope:'local'})}catch(e){}
  wipe();let o={};try{o=JSON.parse(g('ac_guest'))||{}}catch(e){}put(o);
  ['ac_uid','ac_rev','ac_sent','ac_try','ac_guest','ac_adult'].forEach(k=>L.removeItem(k));reload()}
/* 계정 정지 (2026-12-17): 정지됐으면 안내할 내용을 남기고 로그아웃. 서버 기록은 그대로. 확인을 못 했으면(인터넷 끊김 등) 막지 않음 — 저장은 서버가 막음(account_ok) */
async function status(){try{const r=await sb.rpc('chat_me');if(!r.error){AC.me=r.data;AC.meAt=Date.now()}}catch(e){}return AC.me&&AC.me.ban&&AC.me.ban.kind==='account'?AC.me.ban:null}
async function kick(b){AC.stop=true;try{sessionStorage.setItem('ac_ban',JSON.stringify(b))}catch(e){}if(AC.uid){await clear();return}try{await sb.auth.signOut({scope:'local'})}catch(e){}L.removeItem('ac_adult');reload()}
if(!AC.ok)return;
const q=new URLSearchParams(location.search),back=q.has('code')||q.has('error');AC.busy=back;
sb=supabase.createClient(URL_,KEY,{auth:{flowType:'pkce',storageKey:'ac_session'}});
(async()=>{let ses=null;try{ses=(await sb.auth.getSession()).data.session}catch(e){}
  try{if(ses&&ses.user.id!==AC.uid){AC.busy=true;const b=await status();if(b){await kick(b);return}await enter(ses.user.id);return}}catch(e){try{await sb.auth.signOut({scope:'local'})}catch(x){}ses=null;AC.err=true}
  if(back){history.replaceState(null,'',location.pathname)}
  AC.busy=false;live=!!ses;AC.out=!!AC.uid&&!live;AC.redraw();
  if((back||AC.err)&&!ses)AC.say('카카오 로그인을 마치지 못했어요.\n다시 해 주세요');else if(AC.out&&navigator.onLine)AC.say('로그인이 풀렸어요.\n☰ 메뉴에서 다시 로그인해 주세요');
  const look=async f=>{if(!live||AC.stop)return;if(!f&&Date.now()-(AC.meAt||0)<22000)return;const b=await status();if(AC.stop)return;if(b)kick(b);else AC.redraw()};
  /* 2026-12-22: 맵에 있으면 게임이 맵 알림(map_tick)에 실어 20초마다 받음 — 그때는 여기서 따로 부르지 않음 */
  AC.meDue=()=>live&&!AC.stop&&Date.now()-(AC.meAt||0)>20000;
  AC.took=me=>{if(!live||AC.stop)return;if(!me||me.e||!('adm' in me)){AC.meAt=0;return}/* 서버가 잠깐 실패하면 전 상태 그대로, 다음에 따로 물어봄 (2026-12-22) */AC.me=me;AC.meAt=Date.now();if(me.ban&&me.ban.kind==='account')kick(me.ban);else AC.redraw()};
  if(live){await one(pull);one(push);look()}
  setInterval(()=>{if(!document.hidden)look()},10000);/* 새 쪽지·방명록 알림 확인 20초마다 (2026-12-21, 전에는 1분) */
  const tick=()=>{if(live&&!AC.stop)one(push)};setInterval(tick,20000);addEventListener('online',tick);
  document.addEventListener('visibilitychange',()=>{if(!live||AC.stop)return;if(document.hidden)tick();else{one(async()=>{if(await push())await pull()});look(1)}})})();
})();
