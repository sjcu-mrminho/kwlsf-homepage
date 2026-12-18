/* (사)한국수상레저안전연합회 수상구조사 교육 홈페이지
 * 화면은 주소의 # 뒤(예: #m2-2)로 바뀌어요. 데이터는 /api/ 아래 백엔드(Django)에서 가져와요.
 * 메뉴 이름과 순서는 M (세 번째 값이 있으면 그 권한이 있는 사람에게만 보여요. 권한 이름은 app/accounts/roles.py), 바뀌지 않는 안내 페이지 내용은 P, 데이터를 불러오는 화면은 D에 있어요.
 */
(function(){
'use strict';
const M=[
 ['m1','교육과정',[['m1-6','수상구조사 1급 사전교육'],['m1-1','수상구조사 2급 사전교육'],['m1-2','수상구조사 보수교육'],['m1-4','래프팅가이드'],['m1-5','응급처치요원']]],
 ['m2','일정·신청',[['m2-1','교육일정'],['m2-2','수강신청'],['m2-3','신청 확인·취소'],['m2-4','교육장 안내']]],
 ['m3','커뮤니티',[['m3-1','합격 후기'],['m3-2','질문 게시판'],['m3-3','구인 소식'],['m3-4','자료실']]],
 ['m4','마이페이지',[['m4-1','내 수강 내역'],['m4-2','수료증'],['m4-3','보수교육 알림'],['m4-4','내 정보'],['m4-5','내 강의','teach']]],
 ['m5','안내',[['m5-1','수상구조사란'],['m5-2','공지사항'],['m5-3','자주 묻는 질문'],['m5-4','강사 소개'],['m5-5','연합회 소개'],['m5-6','문의와 오시는 길']]]
];
const SITE='한국수상레저안전연합회';
const R={};M.forEach(([mk,mt,s])=>{s.forEach(([k,t])=>R[k]={t,m:mk,mt});R[mk]={go:s[0][0]}});
const $=id=>document.getElementById(id);
const can=w=>!!(ME&&ME.can&&ME.can.includes(w));
const subs=s=>s.filter(x=>!x[2]||can(x[2]));
function paintMenus(){
 $('gnb').innerHTML=M.map(([k,t,s])=>`<li data-m="${k}"><a href="#${s[0][0]}">${t}</a><ul>${subs(s).map(([sk,st])=>`<li><a href="#${sk}">${st}</a></li>`).join('')}</ul></li>`).join('');
 $('mnav').innerHTML=M.map(([k,t,s])=>`<details><summary>${t}</summary><ul>${subs(s).map(([sk,st])=>`<li><a href="#${sk}">${st}</a></li>`).join('')}</ul></details>`).join('')+`<p style="margin:14px 0 0;display:flex;gap:8px;flex-wrap:wrap" id="mnavacts"></p>`;
 const [k]=route();const m=R[k]?R[k].m:'';document.querySelectorAll('#gnb>li').forEach(li=>li.classList.toggle('on',li.dataset.m===m))}
// 전체 메뉴 열고 닫기: 위 메뉴에 들어오면 열고, 머리글을 벗어나면 닫아요
(()=>{const hd=document.querySelector('.hd'),g=$('gnb');if(!hd||!g)return;
 const open=()=>{if(hd.classList.contains('mega'))return;hd.classList.add('mega');hd.style.setProperty('--megah',Math.max(...[...g.querySelectorAll('ul')].map(u=>u.offsetHeight))+'px')};
 const close=()=>hd.classList.remove('mega');
 g.addEventListener('mouseenter',open);hd.addEventListener('mouseleave',close);
 g.addEventListener('focusin',open);hd.addEventListener('focusout',e=>{if(!hd.contains(e.relatedTarget))close()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&hd.classList.contains('mega')){close();document.activeElement?.blur?.()}});
 window.addEventListener('hashchange',close);})();

/* ---------- 작은 도구 ---------- */
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const T=(h,rows,o={})=>`<div class="tw"><table class="${o.stack?'stack':''}"><thead><tr>${h.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr${r.sum?' class="sum"':''}>${(r.sum?r.r:r).map(c=>`<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const S=r=>({sum:1,r});
const MEMO=(t,b)=>`<div class="memo"><b>${t}</b>${b}</div>`;
const RT=a=>`<ol class="route">${a.map(([b,s])=>`<li><b>${b}</b><ul>${s.map(x=>`<li>${x}</li>`).join('')}</ul></li>`).join('')}</ol>`;
const EMPTY=t=>`<div class="empty">${t}</div>`;
const won=n=>n==null?'확인 필요':n===0?'무료':Number(n).toLocaleString('ko-KR')+'원';
const period=(a,b)=>a?(b&&b!==a?`${a} ~ ${b}`:a):'';
function ansItem(a,label){return `<div class="ans"><p class="meta">${esc(label||a.who)} · ${esc(a.date)}${a.can_delete?` <button class="sbtn" data-act="delans" data-id="${a.id}">지우기</button>`:''}</p><div class="pre">${esc(a.body)}</div></div>`}
function dayList(days){if(!days||!days.length)return '';
 return `<ul class="days">${days.map(d=>`<li><b>${esc(d.date.slice(5).replace('-','/'))} (${esc(d.weekday)})</b>${tag(d.kind_label,d.kind==='theory'?'th':'pool')}${d.topic?`<span>${esc(d.topic)}</span>`:''}${d.time?`<small>${esc(d.time)}</small>`:''}${d.venue?`<small>${esc(d.venue)}</small>`:''}</li>`).join('')}</ul>`}
function daySum(days){if(!days||!days.length)return '';const th=days.filter(d=>d.kind==='theory').length;
 return `<details class="dsum"><summary>이론 ${th}일, 수영장 실습 ${days.length-th}일</summary>${dayList(days)}</details>`}
const tag=(label,tone)=>`<span class="tag ${tone||''}">${esc(label)}</span>`;
const TONE={open:'ok',upcoming:'',closed:'off',full:'off',applied:'',confirmed:'ok',completed:'ok',cancelled:'off'};
const LOADING='<p class="loading">불러오는 중이에요...</p>';
const SUBJ=[['구조영법'],['수영구조'],['장비구조'],['응급처치'],['종합구조'],['로프운용']];

function cookie(name){const m=document.cookie.match('(?:^|; )'+name+'=([^;]*)');return m?decodeURIComponent(m[1]):''}
async function api(path,opt={}){
 const init={method:opt.method||'GET',credentials:'same-origin',headers:{'Accept':'application/json'}};
 if(opt.body!==undefined){init.headers['Content-Type']='application/json';init.body=JSON.stringify(opt.body)}
 if(init.method!=='GET'){if(!cookie('csrftoken'))await fetch('/api/csrf',{credentials:'same-origin'});init.headers['X-CSRFToken']=cookie('csrftoken')}
 let res;
 try{res=await fetch('/api/'+path,init)}catch(e){throw new Error('서버에 연결하지 못했어요. 잠시 뒤 다시 해 주세요.')}
 let data={};try{data=await res.json()}catch(e){}
 if(!res.ok){const err=new Error(data.error||(res.status===404?'찾는 내용이 없어요. 지워졌거나 주소가 바뀌었어요.':'문제가 생겼어요. 잠시 뒤 다시 해 주세요.'));err.status=res.status;err.login=!!data.login;throw err}
 return data;
}
let ME=null;
const form=f=>Object.fromEntries([...new FormData(f)].map(([k,v])=>[k,typeof v==='string'?v.trim():v]).concat([...f.querySelectorAll('input[type=checkbox][name]')].map(c=>[c.name,c.checked])));
function needLogin(){sessionStorage.setItem('next',location.hash||'#home');return `<div class="empty">로그인한 회원만 볼 수 있어요.<p style="margin:14px 0 0"><a class="b1" href="#login">로그인</a> <a class="more" href="#join" style="margin-left:12px">회원가입</a></p></div>`}

const P={
'm1-6':()=>`<p class="lead">수상구조사 1급 국가자격 실기시험을 보기 전에 받는 64시간 교육이에요.</p>`+T(['구분','안내'],[['교육시간','64시간 (이론 16, 실습 48), 하루 최대 8시간'],['수영 기준','자유형 50m, 평영 50m, 잠영 10m 이상'],['반','국비반, 일반반, 주말반'],['교육비','확인 필요']])+`<h2>과목</h2>`+T(['과목','시간'],[['수상구조사의 자세','2'],['조난사고의 이해','8'],['관련 법령','2'],['응급처치','13'],['구조기술','31'],['종합구조','8'],S(['합계','64'])])+`<h2>교육 뒤 실기시험</h2><p>구조영법, 수영구조, 장비구조, 응급처치, 종합구조, 로프운용 6과목이에요. 합계 60점 이상, 과목마다 만점의 40% 이상이면 합격이고, 합격 후 14일 안에 해양경찰서에서 자격증을 받아요.</p><p><a class="b1" href="#m2-2/lifeguard1">이 과정 신청하기</a></p>`,
'm1-1':()=>`<p class="lead">수상구조사 2급 국가자격 실기시험을 보기 전에 받는 40시간 교육이에요.</p>`+T(['구분','안내'],[['교육시간','40시간 (이론 12, 실습 28), 하루 최대 8시간'],['수영 기준','자유형 50m, 평영 50m, 잠영 10m 이상'],['반','국비반, 일반반, 주말반'],['교육비','확인 필요']])+`<h2>과목</h2>`+T(['과목','시간'],[['수상구조사의 자세','2'],['조난사고의 이해','4'],['관련 법령','2'],['응급처치','10'],['구조기술','18'],['종합구조','4'],S(['합계','40'])])+MEMO('확인 필요','2급 실기시험 과목과 합격 기준을 받으면 채울게요.')+`<p><a class="b1" href="#m2-2/lifeguard2">이 과정 신청하기</a></p>`,
'm1-2':()=>`<p class="lead">수상구조사는 2년마다 보수교육을 받고 종합구조 능력 평가를 거쳐야 자격이 이어져요.</p>`+MEMO('확인 필요','보수교육 시간, 교육비, 일정은 지금 홈페이지에 없어요.')+`<p><a class="more" href="#m4-3">내 보수교육 시기 보기</a></p>`,
'm1-4':()=>T(['구분','안내'],[['교육시간','40시간 (인명구조·래프트 조종 24, 수상안전·응급처치 16)'],['교육비','신규 일반 250,000원, 학생단체 150,000원']])+`<p><a class="b1" href="#m2-2/rafting">이 과정 신청하기</a></p>`,
'm1-5':()=>`<p>응급처치요원 이수과정은 9과목을 배워요.</p>`+MEMO('확인 필요','교육시간과 교육비가 지금 홈페이지에 없어요.')+`<p><a class="b1" href="#m2-2/firstaid">이 과정 신청하기</a></p>`,
'm5-1':()=>`<p class="lead">물에서 조난된 사람을 구조할 전문 능력을 인정받아 해양경찰청장에게서 받는 국가자격이에요.</p>`+RT([['수영 기준',['자유형 50m, 평영 50m, 잠영 10m 이상']],['사전교육',['1급 64시간 (이론 16, 실습 48)','2급 40시간 (이론 12, 실습 28)']],['실기시험',['6과목, 합계 60점 이상, 과목마다 만점의 40% 이상']],['자격증 발급',['합격 후 14일 안에 해양경찰서에서']],['보수교육',['2년마다, 종합구조 능력 평가 포함']]])+`<p>해수욕장, 워터파크, 수상레저사업장에서 인명구조와 안전관리를 맡고, 2018년부터 해양경찰 채용시험에서 가산점을 받아요.</p>`,
'm5-3':()=>`<div class="qa">${[['수영을 얼마나 해야 하나요?','자유형 50m, 평영 50m, 잠영 10m 이상 할 수 있어야 사전교육을 받을 수 있어요.'],['교육은 몇 시간인가요?','수상구조사 1급 사전교육은 64시간(이론 16시간, 실습 48시간)이고, 2급 사전교육은 40시간(이론 12시간, 실습 28시간)이에요. 하루에 8시간을 넘기지 않아요.'],['자격증은 언제 받나요?','실기시험에 합격하고 14일 안에 전국 해양경찰서에서 받아요.'],['자격을 따면 계속 유지되나요?','2년마다 보수교육을 받고 종합구조 능력 평가를 거쳐야 해요.']].map(([q,a])=>`<details><summary>${q}</summary><p>${a}</p></details>`).join('')}</div>`+MEMO('더하면 좋은 질문','교육비, 국비 지원 조건, 취소와 환불처럼 전화로 자주 묻는 내용을 채우면 좋아요.'),
'm5-4':()=>EMPTY('강사 사진, 이름, 경력, 맡은 과목을 넣을 자리예요.')+MEMO('확인 필요','강사 정보는 지금 홈페이지에 없어요. 실명과 사진은 본인 동의를 받은 뒤 올려야 해요.'),
'm5-5':()=>`<p class="lead">바다와 강을 아끼고 사랑하는 사람들</p><p>(사)한국수상레저안전연합회는 수상·수중레저 전문가들이 뜻을 모아 1999년 1월 설립한 비영리 사단법인이에요. 2017년 3월 수상구조사 국가자격 위탁교육기관으로 지정되었고, 조종면허시험 대행, 수상안전교육, 조종면허 면제교육, 수상레저기구 안전검사도 맡고 있어요.</p>`,
'm5-6':()=>T(['구분','안내'],[['전화','032-466-6115, 6119'],['팩스','032-462-8119'],['이메일','kwlsf2016@daum.net'],['주소','인천 남동구 인주대로 826 (구월동, 양지빌딩) 3층'],['지하철','인천지하철 2호선 남동구청역 4번 출구에서 걸어서 8분'],['상담 시간','평일 09:00 ~ 18:00, 점심 12:00 ~ 13:00']]),
sitemap:()=>`<div class="smap">${M.map(([k,t,s])=>`<div><h3>${t}</h3><ul>${subs(s).map(([sk,st])=>`<li><a href="#${sk}">${st}</a></li>`).join('')}</ul></div>`).join('')}</div>`,
terms:()=>EMPTY('이용약관 전문이 들어갈 자리예요.'),
privacy:()=>EMPTY('개인정보처리방침 전문이 들어갈 자리예요.')
};

/* ---------- 데이터를 불러오는 화면 ---------- */
const BOARDS={'m3-1':{key:'review',write:'후기 쓰기',cols:['제목','글쓴이','날짜'],empty:'아직 올라온 후기가 없어요.',
  rule:'로그인한 회원 누구나 글과 댓글을 쓸 수 있고 바로 보여요. 관리자는 관리자 화면에서 글을 숨기거나 댓글을 지울 수 있어요.'},
 'm3-2':{key:'qna',write:'질문하기',cols:['제목','답변','날짜'],empty:'아직 올라온 질문이 없어요.',
  rule:'로그인한 회원 누구나 질문할 수 있어요. 답변은 연합회 관리자와 강사만 달 수 있고, 화면에는 "연합회 답변"으로 나와요.'},
 'm3-3':{key:'jobs',write:'구인 글 올리기',cols:['제목','지역','마감'],empty:'아직 올라온 구인 소식이 없어요.',
  rule:'로그인한 회원 누구나 올릴 수 있어요. 사업장만 올리게 할지는 나중에 정해도 돼요.'},
 'm3-4':{key:'files',write:'자료 올리기',cols:['자료','종류','날짜'],empty:'아직 올라온 자료가 없어요.',
  rule:'자료는 관리자 화면에서 첨부파일과 함께 올려요.'}};
const BOARD_OF=Object.fromEntries(Object.entries(BOARDS).map(([k,b])=>[b.key,k]));

function pager(meta,base){if(!meta||meta.pages<=1)return '';let h='<nav class="pager" aria-label="쪽 이동">';
 for(let i=1;i<=meta.pages;i++)h+=i===meta.page?`<b aria-current="page">${i}</b>`:`<a href="${base}" data-page="${i}">${i}</a>`;return h+'</nav>'}

const D={
async home(){
 const [c,h,my]=await Promise.all([api('courses').catch(()=>({courses:[]})),api('home').catch(()=>({notices:[],boards:{}})),ME?api('me/summary').catch(()=>null):null]);
 HOMEDATA=h;
 return `${my?minePanel(my.summary):''}
<section class="hero"><div class="in">
 <div><h1>수상구조사 교육, 신청부터 자격 관리까지 한곳에서</h1><p>교육을 고르고 신청하고, 수강 내역과 수료증, 보수교육 시기까지 내 계정에서 챙겨요. 먼저 해 본 사람들의 후기와 질문도 함께 볼 수 있어요.</p>
 <div class="acts"><a class="b1" href="#m2-2">수강신청하기</a><a class="b2" href="#m4-1">내 수강 내역 보기</a></div></div>
 <div class="open-c"><h2>교육과정</h2><ul>${c.courses.map(x=>`<li><a href="#${esc(x.page||'m2-1')}"><b>${esc(x.name)}</b><small>${esc(x.summary)}</small><span class="st${x.open_sessions?' on':''}">${esc(x.status_label)}</span></a></li>`).join('')||'<li class="loading">과정 정보를 불러오지 못했어요.</li>'}</ul></div>
</div></section>
<section class="sec in"><div class="three">
 <div><h3>교육 신청</h3><p>과정을 보고 일정을 골라 바로 신청해요.</p><ul><li><a href="#m2-1">교육일정</a></li><li><a href="#m2-2">수강신청</a></li><li><a href="#m2-3">신청 확인·취소</a></li><li><a href="#m2-4">교육장 안내</a></li></ul></div>
 <div><h3>마이페이지</h3><p>수강생과 자격 보유자를 위한 내 기록이에요.</p><ul><li><a href="#m4-1">내 수강 내역</a></li><li><a href="#m4-2">수료증 내려받기</a></li><li><a href="#m4-3">보수교육 알림</a></li><li><a href="#m4-4">내 정보</a></li>${can('teach')?'<li><a href="#m4-5">내 강의</a></li>':''}</ul></div>
 <div><h3>커뮤니티</h3><p>합격 후기와 질문, 구인 소식을 나눠요.</p><ul><li><a href="#m3-1">합격 후기</a></li><li><a href="#m3-2">질문 게시판</a></li><li><a href="#m3-3">구인 소식</a></li><li><a href="#m3-4">자료실</a></li></ul></div>
</div></section>
<section class="sec in" style="padding-top:0"><div class="news">
 <div><div class="hrow"><h2>커뮤니티 새 글</h2><a class="more" href="#m3-1" id="tabmore">커뮤니티 가기</a></div>
  <div class="tabs" role="tablist"><button role="tab" aria-selected="true" data-tab="review">합격 후기</button><button role="tab" aria-selected="false" data-tab="qna">질문 게시판</button><button role="tab" aria-selected="false" data-tab="jobs">구인 소식</button></div>
  <ul class="board" id="tabbody">${tabList('review')}</ul></div>
 <div><div class="hrow"><h2>공지사항</h2><a class="more" href="#m5-2">전체 보기</a></div><ul class="nlist">${(h.notices||[]).map(n=>`<li><a href="#m5-2/${n.id}">${esc(n.title)}</a><time>${esc(n.date)}</time></li>`).join('')||'<li><span style="color:var(--mute)">아직 공지가 없어요.</span></li>'}</ul>
 <div class="help"><h3>교육 문의</h3><span class="tel">032-466-6115</span>6119번도 같은 연합회 번호예요.<br>평일 09:00 ~ 18:00, 점심 12:00 ~ 13:00</div></div>
</div></section>`},

async 'm2-1'(){
 const {sessions}=await api('sessions');
 if(!sessions.length)return EMPTY('지금 공개된 교육일정이 없어요. 관리자가 일정을 올리면 여기에 나와요.');
 return T(['과정','반','교육기간','장소','교육비','상태',''],sessions.map(s=>[esc(s.course_name),esc(s.title)+(s.fundings.length?`<br><small>${esc(s.fundings.join(', '))}</small>`:''),esc(period(s.starts_on,s.ends_on))+(s.schedule_note?`<br><small>${esc(s.schedule_note)}</small>`:'')+daySum(s.days),esc(s.venue),won(s.fee),tag(s.status_label,TONE[s.status])+(s.seats_left!=null&&s.status==='open'?`<br><small>남은 자리 ${s.seats_left}</small>`:''),s.status==='open'?`<a class="sbtn" href="#m2-2/s${s.id}">신청</a>`:'']),{stack:1});
},

async 'm2-2'(param){
 const [{courses},{sessions}]=await Promise.all([api('courses'),api('sessions')]);
 let pick=null,course=(courses.find(c=>c.open_sessions>0)||courses[0])?.code||'',note='';
 if(param&&param[0]==='s'){pick=sessions.find(s=>'s'+s.id===param);
  if(pick&&pick.status==='open')course=pick.course;
  else{if(pick)course=pick.course;note=pick?`고른 반(${esc(pick.course_name)} ${esc(pick.title)})은 지금 신청을 받지 않아요 (${esc(pick.status_label)}). 다른 반을 골라 주세요.`:'고른 반은 지금 신청을 받지 않아요. 다른 반을 골라 주세요.';pick=null}}
 else if(param&&courses.some(c=>c.code===param))course=param;
 else if(param)note='이 과정은 지금 신청을 받지 않아요. 다른 과정을 골라 주세요.';
 APPLY={courses,sessions};
 const u=ME||{};
 return MEMO('아직 정하지 않은 것','개인정보 동의 문구와 보관 기간, 결제 방법은 아직 정하지 않았어요. 지금은 신청만 받고, 입금 확인은 관리자 화면에서 표시해요.')+
 (note?`<p class="hint warn">${note}</p>`:'')+`<form class="frm" data-form="apply" novalidate>
 <label>과정<select name="course" data-course>${courses.map(c=>`<option value="${esc(c.code)}"${c.code===course?' selected':''}>${esc(c.name)}</option>`).join('')}</select></label>
 <label>반<select name="session" data-session required>${sessionOptions(course,pick&&pick.id)}</select></label>
 <p class="hint" data-sinfo></p>
 <div class="two"><label>이름<input name="name" autocomplete="name" required value="${esc(u.name||'')}"></label><label>생년월일<input name="birth" type="date" required></label></div>
 <div class="two"><label>휴대전화<input name="phone" type="tel" autocomplete="tel" required placeholder="010-1234-5678" value="${esc(u.phone||'')}"></label><label>이메일 (선택)<input name="email" type="email" autocomplete="email" value="${esc(u.email||'')}"></label></div>
 <label>지원 구분<select name="funding" data-funding required></select></label>
 <label class="ck"><input type="checkbox" name="agree_privacy"> 신청 처리를 위해 이름, 생년월일, 연락처를 모으고 쓰는 데 동의해요 (문구 확인 필요)</label>
 <button class="btn" type="submit">신청하기</button><p class="msg" aria-live="polite"></p></form>`+
 (ME?'':`<p class="hint">회원으로 로그인하고 신청하면 마이페이지에서 내역과 수료증을 볼 수 있어요. <a class="more" href="#login">로그인</a></p>`);
},

async 'm2-3'(){
 let mine='';
 if(ME){const {applications}=await api('applications/mine');mine=`<h2>내 신청</h2>`+(applications.length?appTable(applications,true):EMPTY('아직 신청한 교육이 없어요.'))+`<h2>비회원으로 신청한 내역 찾기</h2>`}
 else mine=`<p>로그인하면 내 신청 목록에서 바로 확인하고 취소할 수 있어요. 비회원으로 신청했다면 신청번호로 찾아요.</p>`;
 return mine+`<form class="frm" data-form="lookup" novalidate><label>신청번호<input name="number" required placeholder="K로 시작하는 8자리" autocapitalize="characters"></label><div class="two"><label>이름<input name="name" required></label><label>휴대전화<input name="phone" type="tel" required></label></div><button class="btn" type="submit">신청 내역 찾기</button><p class="msg" aria-live="polite"></p></form><div id="lookupres"></div>`+
  MEMO('정해야 할 것','취소와 환불 기준이 아직 없어요. 지금은 교육 시작 전까지 여기서 취소할 수 있고, 환불은 관리자가 따로 처리해요.');
},

async 'm2-4'(){
 const {venues}=await api('venues');
 if(!venues.length)return EMPTY('교육장 정보가 아직 없어요. 관리자 화면의 교육장에서 이름, 주소, 수영장 정보를 넣으면 여기에 나와요.');
 return `<div class="cards">${venues.map(x=>`<article><b>${esc(x.name)}</b>${x.address?`<small>${esc(x.address)}</small>`:''}${x.pool_info?`<small>${esc(x.pool_info)}</small>`:''}${x.note?`<p class="pre">${esc(x.note)}</p>`:''}${/^https?:\/\//.test(x.map_url)?`<a class="more" href="${esc(x.map_url)}" target="_blank" rel="noopener">지도 보기</a>`:''}</article>`).join('')}</div>`;
},

async 'm4-1'(){if(!ME)return needLogin();const {applications}=await api('applications/mine');
 return applications.length?appTable(applications,false):EMPTY('아직 신청한 교육이 없어요. <a class="more" href="#m2-2">수강신청하기</a>')},

async 'm4-2'(){if(!ME)return needLogin();const {certificates}=await api('certificates');
 return (certificates.length?T(['과정','반','수료일','수료증'],certificates.map(a=>[esc(a.course_name),esc(a.session_title),esc(a.completed_on||''),`<a class="sbtn" href="/api/certificates/${encodeURIComponent(a.number)}" target="_blank" rel="noopener">열기</a>`]),{stack:1}):EMPTY('수료한 교육이 아직 없어요. 관리자가 수료 처리를 하면 여기에서 수료증을 열 수 있어요.'))+
 MEMO('정해야 할 것','수료증 양식과 직인, 본인확인 방법이 아직 정해지지 않았어요. 지금은 인쇄할 수 있는 예시 양식이에요.')},

async 'm4-3'(){if(!ME)return needLogin();const u=ME;
 let card;
 if(!u.cert_acquired_on)card=`<article><b>자격 취득일이 아직 없어요</b><small>내 정보에서 수상구조사 자격 취득일을 넣으면 보수교육 기한(2년)을 알려 드려요.</small><a class="more" href="#m4-4">자격 취득일 넣기</a></article>`;
 else{const d=u.renewal_days_left;card=`<article><b>보수교육 기한 ${esc(u.renewal_due)}</b><small>자격 취득일 ${esc(u.cert_acquired_on)}에서 2년이에요.</small><span class="big${d<=90?' warn':''}">${d<0?`${-d}일 지났어요`:`${d}일 남았어요`}</span></article>`}
 return `<div class="cards">${card}<article><b>알림 받는 방법</b><small>${u.notify_by==='sms'?'문자':'이메일'}로 받기로 해 두었어요. 내 정보에서 바꿀 수 있어요.</small></article></div>`+
 MEMO('아직 만들지 않은 것','기한이 다가올 때 실제로 문자나 이메일을 보내는 기능은 아직 없어요. 문자 발송은 비용이 들어서, 보낼 방법을 정한 뒤에 붙여요. 자격 취득일은 지금 회원이 직접 넣어요.')},

async 'm4-4'(){if(!ME)return needLogin();const u=ME;
 return `<form class="frm" data-form="profile" novalidate><div class="two"><label>아이디<input value="${esc(u.username)}" disabled></label><label>이름<input value="${esc(u.name)}" disabled></label></div>
 <div class="two"><label>휴대전화<input name="phone" type="tel" value="${esc(u.phone)}" required></label><label>이메일<input name="email" type="email" value="${esc(u.email)}" required></label></div>
 <div class="two"><label>수상구조사 자격 취득일 (있다면)<input name="cert_acquired_on" type="date" value="${esc(u.cert_acquired_on||'')}"></label><label>보수교육 알림 방법<select name="notify_by"><option value="email"${u.notify_by==='email'?' selected':''}>이메일</option><option value="sms"${u.notify_by==='sms'?' selected':''}>문자</option></select></label></div>
 <button class="btn" type="submit">저장하기</button><p class="msg" aria-live="polite"></p></form><p style="margin-top:24px"><button class="sbtn" data-act="logout">로그아웃</button></p>`},

async 'm4-5'(param){if(!ME)return needLogin();
 if(!can('teach'))return EMPTY('내 강의는 강사로 지정된 회원만 볼 수 있어요. 강사라면 연합회 관리자에게 강사 지정을 부탁해 주세요.');
 if(param){const d=await api('teaching/'+encodeURIComponent(param)),s=d.session;
  const head=`<div class="cards"><article><b>${esc(s.course_name)} ${esc(s.title)}</b><small>${esc(s.period)}${s.schedule_note?', '+esc(s.schedule_note):''}${s.venue?', '+esc(s.venue):''}</small><span class="big">${s.students}명${s.capacity?` / 정원 ${s.capacity}`:''}</span></article></div>`+(s.days&&s.days.length?`<h2>날짜별 일정</h2>`+dayList(s.days):'');
  const rows=d.students.map(a=>[esc(a.name),esc(a.phone),esc(a.funding),tag(a.status_label,TONE[a.status]),esc(a.payment_label),a.status==='completed'?esc(a.completed_on||'')+` <a class="more" href="/api/certificates/${encodeURIComponent(a.number)}" target="_blank" rel="noopener">수료증</a>`:(d.can_complete&&a.can_complete?`<button class="sbtn" data-act="complete" data-number="${esc(a.number)}" data-name="${esc(a.name)}">수료 처리</button>`:'<small>확정 뒤, 교육 시작 후</small>')]);
  return head+(rows.length?T(['이름','휴대전화','지원','상태','결제','수료'],rows,{stack:1}):EMPTY('이 반에 신청한 사람이 아직 없어요.'))+
  `<p class="acts2"><a class="more" href="#m4-5">내 강의 목록</a></p>`+
  MEMO('지금 정해 둔 방식','강사는 맡은 반 수강생의 연락처를 보고, 관리자가 확정한 수강생을 교육이 시작한 뒤 수료로 바꿀 수 있어요. 출석과 점수 기록은 아직 없어요.')}
 const {sessions}=await api('teaching');
 if(!sessions.length)return EMPTY('맡은 반이 아직 없어요. 관리자가 관리자 화면의 교육일정에서 강사로 넣으면 여기에 나와요.');
 return T(['과정','반','기간','수강생','수료','단계'],sessions.map(s=>[esc(s.course_name),`<a href="#m4-5/${s.id}">${esc(s.title)}</a>`,esc(s.period),`${s.students}명${s.capacity?' / '+s.capacity:''}`,`${s.completed}명`,tag(s.phase,s.phase==='진행 중'?'ok':s.phase==='끝남'?'off':'')]),{stack:1})},

async 'm5-2'(param){
 if(param){const {notice:n}=await api('notices/'+encodeURIComponent(param));
  return `<article class="post"><h2>${esc(n.title)}</h2><p class="meta">${esc(n.date)} · 조회 ${n.views}</p><div class="pre">${esc(n.body)}</div>${fileLink(n.attachment)}</article><p><a class="more" href="#m5-2">목록으로</a></p>`}
 const q=LISTQ.q||'',page=LISTQ.page||1;
 const d=await api(`notices?page=${page}&q=${encodeURIComponent(q)}`);
 return searchBar(q,'')+(d.notices.length?`<ul class="nlist">${d.notices.map(n=>`<li><a href="#m5-2/${n.id}">${n.pinned?tag('고정','ok')+' ':''}${esc(n.title)}</a><time>${esc(n.date)}</time></li>`).join('')}</ul>`:EMPTY(q?'찾는 공지가 없어요.':'아직 공지가 없어요.'))+pager(d,'#m5-2');
},

login(){return `<form class="frm" data-form="login" style="margin-inline:auto"><label>아이디<input name="username" autocomplete="username" autocapitalize="none" required></label><label>비밀번호<input name="password" type="password" autocomplete="current-password" required></label><button class="btn" type="submit">로그인</button><p class="msg" aria-live="polite"></p></form><p style="text-align:center;margin-top:16px"><a class="more" href="#join">회원가입</a></p>`+
 MEMO('정해야 할 것','지금은 아이디와 비밀번호로 로그인해요. 휴대전화 본인인증, 카카오나 네이버 로그인은 정한 뒤에 붙여요. 비밀번호 찾기도 아직 없어서, 관리자가 관리자 화면에서 바꿔 줘야 해요.')},

join(){return MEMO('개인정보 확인 필요','동의 문구와 보관 기간은 아직 정하지 않았어요. 지금은 만 14세 이상만 가입할 수 있어요.')+
 `<form class="frm" data-form="join" novalidate><div class="two"><label>아이디<input name="username" autocapitalize="none" required placeholder="영문 소문자, 숫자 4~30자"></label><label>비밀번호<input name="password" type="password" autocomplete="new-password" required placeholder="8자 이상"></label></div><div class="two"><label>이름<input name="name" autocomplete="name" required></label><label>휴대전화<input name="phone" type="tel" autocomplete="tel" required placeholder="010-1234-5678"></label></div><label>이메일<input name="email" type="email" autocomplete="email" required></label><label class="ck"><input type="checkbox" name="over14"> 만 14세 이상이에요</label><label class="ck"><input type="checkbox" name="agree_terms"> 이용약관에 동의해요 (문구 확인 필요)</label><label class="ck"><input type="checkbox" name="agree_privacy"> 개인정보 수집과 이용에 동의해요 (문구 확인 필요)</label><button class="btn" type="submit">가입하기</button><p class="msg" aria-live="polite"></p></form>`}
};

/* 게시판 네 개는 같은 모양이에요 */
Object.entries(BOARDS).forEach(([k,b])=>{D[k]=async param=>{
 if(param==='write'){if(!ME)return needLogin();return writeForm(k,b)}
 if(param){const {post:p}=await api('posts/'+encodeURIComponent(param));
  return `<article class="post"><h2>${esc(p.title)}</h2><p class="meta">${esc(p.author)} · ${esc(p.date)} · 조회 ${p.views}${p.region?' · '+esc(p.region):''}${p.deadline?' · 마감 '+esc(p.deadline):''}</p><div class="pre">${esc(p.body)}</div>${fileLink(p.attachment)}</article>`+
  (b.key==='qna'?`<section class="answers"><h3>답변</h3>${p.answers.length?p.answers.map(a=>ansItem(a,'연합회 답변')).join(''):'<p class="hint">아직 답변이 없어요.</p>'}${p.can_answer?`<form class="frm" data-form="answer" data-id="${p.id}"><label>답변 쓰기<textarea name="body" rows="5" required></textarea></label><button class="btn" type="submit">답변 올리기</button><p class="msg" aria-live="polite"></p></form>`:''}</section>`:'')+
  (p.comments_open?`<section class="answers"><h3>댓글 ${p.answers.length}</h3>${p.answers.map(a=>ansItem(a)).join('')||'<p class="hint">아직 댓글이 없어요.</p>'}${p.can_comment?`<form class="frm" data-form="comment" data-id="${p.id}"><label>댓글 쓰기<textarea name="body" rows="3" maxlength="2000" required></textarea></label><button class="btn" type="submit">댓글 올리기</button><p class="msg" aria-live="polite"></p></form>`:ME?'':`<p class="hint">댓글은 <a class="more" href="#login">로그인</a>하면 달 수 있어요.</p>`}</section>`:'')+
  `<p class="acts2"><a class="more" href="#${k}">목록으로</a>${p.can_delete?`<button class="sbtn" data-act="delpost" data-id="${p.id}" data-back="${k}">글 지우기</button>`:''}</p>`}
 const q=LISTQ.q||'',page=LISTQ.page||1;
 const d=await api(`posts?board=${b.key}&page=${page}&q=${encodeURIComponent(q)}`);
 const writeBtn=b.key==='files'?(d.can_write?`<a class="sbtn" href="/admin/community/post/add/">${b.write}</a>`:''):`<a class="sbtn" href="#${k}/write">${b.write}</a>`;
 const rows=d.posts.map(p=>{const t=`<a href="#${k}/${p.id}">${esc(p.title)}</a>`+(p.comments?` <small class="ccount">댓글 ${p.comments}</small>`:'');
  if(b.key==='qna')return [t,p.answered?tag('답변 완료','ok'):tag('답변 대기'),esc(p.date)];
  if(b.key==='jobs')return [t,esc(p.region||''),esc(p.deadline||'')];
  if(b.key==='files')return [t,esc(p.kind||''),esc(p.date)];
  return [t,esc(p.author),esc(p.date)]});
 return searchBar(q,writeBtn)+(rows.length?T(b.cols,rows,{stack:1}):EMPTY(q?'찾는 글이 없어요.':b.empty))+pager(d,'#'+k)+MEMO('지금 정해 둔 방식',b.rule+' 바꾸고 싶으면 알려 주세요.');
}});

/* 로그인하면 처음 화면 맨 위에 역할에 맞는 바로가기를 보여 줘요 */
function minePanel(m){const it=[];
 it.push([`신청한 교육`,`${m.applications}건`,'#m4-1']);
 it.push(m.next_class?[`다음 교육`,`${m.next_class.starts_on||'날짜 확인 필요'}`,'#m4-1',`${m.next_class.course_name} ${m.next_class.title}`]:[`수료`,`${m.completed}건`,'#m4-2']);
 if(m.renewal_days_left!=null)it.push(['보수교육 기한',m.renewal_days_left<0?`${-m.renewal_days_left}일 지남`:`${m.renewal_days_left}일 남음`,'#m4-3',null,m.renewal_days_left<=90]);
 if(m.teaching!=null){it.push(['맡은 반',`${m.teaching}개`,'#m4-5']);it.push(['답변 기다리는 질문',`${m.qna_waiting}개`,'#m3-2',null,m.qna_waiting>0])}
 if(m.new_applications!=null){it.push(['새 신청',`${m.new_applications}건`,'/admin/edu/application/?todo=new',null,m.new_applications>0]);it.push(['입금 확인 대기',`${m.unpaid}건`,'/admin/edu/application/?todo=unpaid'])}
 return `<section class="mine"><div class="in"><h2>${esc(ME.name)}님 <small>${esc(m.role_label)}</small></h2><ul>${it.map(([l,v,h,sub,warn])=>`<li><a href="${h}"><small>${esc(l)}</small><b class="${warn?'warn':''}">${esc(v)}</b>${sub?`<small>${esc(sub)}</small>`:''}</a></li>`).join('')}</ul></div></section>`}
function writeForm(k,b){return `<form class="frm" data-form="post" data-board="${b.key}" data-back="${k}" novalidate><label>제목<input name="title" required maxlength="150"></label>${b.key==='jobs'?`<div class="two"><label>지역<input name="region" maxlength="40" placeholder="예: 부산 해운대"></label><label>마감일<input name="deadline" type="date"></label></div>`:''}<label>내용<textarea name="body" rows="10" required></textarea></label><button class="btn" type="submit">올리기</button><p class="msg" aria-live="polite"></p></form><p><a class="more" href="#${k}">목록으로</a></p>`}
function searchBar(q,right){return `<form class="wbar" data-form="search"><input type="search" name="q" value="${esc(q)}" placeholder="제목이나 내용으로 찾기" aria-label="검색">${right||''}</form>`}
function fileLink(f){return f?`<p class="file"><a class="more" href="${esc(f.url)}" target="_blank" rel="noopener">첨부파일: ${esc(f.name)}</a></p>`:''}
function appTable(list,withCancel){return T(['신청번호','과정','반','교육기간','상태','결제','다음 할 일'].concat(withCancel?['']:[]),list.map(a=>[esc(a.number),esc(a.course_name),esc(a.session_title),esc(period(a.starts_on,a.ends_on)),tag(a.status_label,TONE[a.status]),(a.status==='cancelled'?'-':esc(a.payment_label)+(a.fee!=null?`<br><small>${won(a.fee)}</small>`:'')),esc(a.next_step)].concat(withCancel?[a.can_cancel?`<button class="sbtn" data-act="cancel" data-number="${esc(a.number)}">취소</button>`:'']:[])),{stack:1})}
let APPLY={courses:[],sessions:[]},HOMEDATA={boards:{}},LISTQ={};
function sessionOptions(course,pickId){const all=APPLY.sessions.filter(s=>s.course===course),list=all.filter(s=>s.status==='open'),rest=all.filter(s=>s.status!=='open');
 const lbl=s=>esc(s.title)+(s.starts_on?' ('+esc(period(s.starts_on,s.ends_on))+')':'');
 return (list.length?list.map(s=>`<option value="${s.id}"${s.id===pickId?' selected':''}>${lbl(s)}</option>`).join(''):'<option value="">지금 신청받는 반이 없어요</option>')+
  rest.map(s=>`<option value="${s.id}" disabled>${lbl(s)}, ${esc(s.status_label||'신청 불가')}</option>`).join('')}
function syncApply(f){const sid=+f.elements.session.value,s=APPLY.sessions.find(x=>x.id===sid&&x.status==='open');
 f.elements.funding.innerHTML=s?s.fundings.map(x=>`<option>${x}</option>`).join(''):'';
 f.querySelector('[data-sinfo]').innerHTML=s?[s.schedule_note,s.venue&&'장소 '+s.venue,'교육비 '+won(s.fee),s.seats_left!=null&&'남은 자리 '+s.seats_left].filter(Boolean).map(esc).join(', ')+dayList(s.days):'이 과정은 지금 신청받는 반이 없어요. <a class="more" href="#m2-1">교육일정</a>에서 모집 중인 반을 확인해 주세요.';
 const m=f.querySelector('.msg');if(m)m.textContent=''}
function tabList(key){const l=(HOMEDATA.boards||{})[key]||[];const k=BOARD_OF[key];
 return l.length?l.map(p=>`<li><a href="#${k}/${p.id}">${esc(p.title)}</a><time>${esc(p.date)}</time></li>`).join(''):`<li>아직 올라온 글이 없어요.</li>`}

/* ---------- 화면 그리기 ---------- */
const EXTRA={login:'로그인',join:'회원가입',sitemap:'사이트맵',terms:'이용약관',privacy:'개인정보처리방침'};
const view=$('view'),site=$('site'),bg=$('burger'),toast=$('toast');let tt,seq=0;
function say(t){toast.textContent=t;toast.style.opacity=1;clearTimeout(tt);tt=setTimeout(()=>toast.style.opacity=0,2800)}
function frame(k,inner){
 if(EXTRA[k])return `<div class="deck"><div class="in"><h1>${EXTRA[k]}</h1><div class="bc"><a href="#home">처음</a><span>${EXTRA[k]}</span></div></div></div><div class="in body"><div class="cnt" style="${k==='sitemap'?'max-width:none':''}">${inner}</div></div>`;
 const r=R[k],s=M.find(m=>m[0]===r.m)[2];
 return `<div class="deck"><div class="in"><span class="sect">${r.mt}</span><h1>${r.t}</h1><div class="bc"><a href="#home">처음</a><span>${r.mt}</span><span>${r.t}</span></div></div></div><nav class="snav" aria-label="${r.mt}"><div class="in"><ul>${subs(s).map(([sk,st])=>`<li><a href="#${sk}" class="${sk===k?'on':''}">${st}</a></li>`).join('')}</ul></div></nav><div class="in body"><div class="cnt">${inner}</div></div>`}
function route(){let [k,param]=location.hash.slice(1).split('/');k=k||'home';while(R[k]&&R[k].go)k=R[k].go;if(k!=='home'&&!R[k]&&!EXTRA[k])k='home';return [k,param?decodeURIComponent(param):'']}
async function show(keepScroll){
 const [k,param]=route(),my=++seq;
 const m=R[k]?R[k].m:'';document.querySelectorAll('#gnb>li').forEach(li=>li.classList.toggle('on',li.dataset.m===m));
 site.classList.remove('open');bg.setAttribute('aria-expanded','false');
 document.title=(k==='home'?'':(R[k]?R[k].t:EXTRA[k])+' | ')+SITE;
 const fn=D[k]||P[k];
 if(D[k]&&k!=='home')view.innerHTML=frame(k,LOADING);
 let html;
 try{html=await fn(param)}catch(e){if(e.login){ME=null;paintUser();html=needLogin()}else html=EMPTY(esc(e.message))}
 if(my!==seq)return;
 view.innerHTML=k==='home'?html:frame(k,html);
 markReq(view);
 if(/^m1-/.test(k))courseSessions(k,my);
 const af=view.querySelector('form[data-form=apply]');if(af)syncApply(af);
 if(!keepScroll&&location.hash&&window.scrollTo)window.scrollTo(0,0)}
/* 교육과정 안내 화면 위쪽에 그 과정의 공개된 일정을 붙여요 (관리자 화면에서 올린 일정) */
/* 필수 칸 이름 옆에 빨간 * */
function markReq(root){root.querySelectorAll('label').forEach(l=>{
 const c=l.querySelector('input[required],select[required],textarea[required]');if(!c||c.type==='checkbox'||l.querySelector('.req'))return;
 const t=[...l.childNodes].find(n=>n.nodeType===3&&n.textContent.trim());if(!t)return;
 const b=document.createElement('b');b.className='req';b.textContent='*';b.setAttribute('aria-hidden','true');t.after(b)})}
const COURSE_PAGES=['m1-1','m1-2','m1-4','m1-5','m1-6'];
async function courseSessions(k,my){try{
 const {courses}=await api('courses'),c=courses.find(x=>x.page===k);
 if(!c){if(my!==seq||!COURSE_PAGES.includes(k))return;const cnt=view.querySelector('.cnt');if(!cnt)return;
  cnt.querySelectorAll('a[href^="#m2-2"]').forEach(x=>x.remove());
  const n=document.createElement('p');n.className='hint warn';n.textContent='이 과정은 지금 운영하지 않아서 신청을 받지 않아요.';cnt.prepend(n);return}
 const {sessions}=await api('sessions?course='+encodeURIComponent(c.code));if(my!==seq)return;
 const box=document.createElement('section');box.className='csess';
 box.innerHTML=`<h2>교육일정</h2>`+(sessions.length?T(['반','교육기간','장소','교육비','상태',''],sessions.map(s=>[esc(s.title)+(s.fundings.length?`<br><small>${esc(s.fundings.join(', '))}</small>`:''),esc(period(s.starts_on,s.ends_on)||'날짜 확인 필요')+(s.schedule_note?`<br><small>${esc(s.schedule_note)}</small>`:'')+daySum(s.days),esc(s.venue),won(s.fee),tag(s.status_label,TONE[s.status]),s.status==='open'?`<a class="sbtn" href="#m2-2/s${s.id}">신청</a>`:'']),{stack:1}):`<p class="hint">지금 공개된 일정이 없어요.</p>`);
 const cnt=view.querySelector('.cnt');if(!cnt)return;const lead=cnt.querySelector('.lead');
 lead?lead.after(box):cnt.prepend(box)}catch(e){}}
function paintUser(){
 paintMenus();
 const u=document.querySelector('.util .in');
 u.innerHTML=ME?`<span class="who">${esc(ME.name)}님${ME.role_label&&ME.role!=='student'?` <small class="role">${esc(ME.role_label)}</small>`:''}</span><a href="#m4-1">마이페이지</a>${can('teach')?'<a href="#m4-5">내 강의</a>':''}${can('admin')?'<a href="/admin/">관리자 화면</a>':''}<a href="#" data-act="logout">로그아웃</a>`:`<a href="#login">로그인</a><a href="#join">회원가입</a><a href="#m4-1">마이페이지</a>`;
 $('mnavacts').innerHTML=`<a class="ask" href="#m2-2">수강신청</a>`+(ME?`<a class="ask" style="background:var(--lane)" href="#m4-1">마이페이지</a>`+(can('teach')?`<a class="ask" style="background:var(--lane)" href="#m4-5">내 강의</a>`:''):`<a class="ask" style="background:var(--lane)" href="#login">로그인</a>`)}

/* ---------- 폼 보내기 ---------- */
const SUBMIT={
 async apply(f,v){if(!v.session)throw new Error('신청할 반을 먼저 골라 주세요. 이 과정은 지금 신청받는 반이 없어요.');
  const miss=[['name','이름'],['birth','생년월일'],['phone','휴대전화']].filter(([k])=>!String(v[k]||'').trim()).map(x=>x[1]);
  if(miss.length)throw new Error('비어 있는 칸이 있어요: '+miss.join(', '));
  if(!v.agree_privacy)throw new Error('개인정보 수집·이용 동의에 체크해 주세요.');
  const d=await api('applications',{method:'POST',body:{session:v.session,name:v.name,birth:v.birth,phone:v.phone,email:v.email,funding:v.funding,agree_privacy:v.agree_privacy}});const a=d.application;
  f.outerHTML=`<div class="done"><b>신청을 받았어요</b><p>신청번호 <strong class="num">${esc(a.number)}</strong></p><p>${esc(a.course_name)} ${esc(a.session_title)}${a.fee!=null?', 교육비 '+won(a.fee):''}</p><p>${ME?'마이페이지에서 진행 상황을 볼 수 있어요.':'비회원 신청이라 신청번호를 꼭 적어 두세요. 신청 확인·취소에서 신청번호, 이름, 휴대전화로 찾을 수 있어요.'}</p><p><a class="b1" href="${ME?'#m4-1':'#m2-3'}">${ME?'내 수강 내역 보기':'신청 확인하기'}</a></p></div>`},
 async lookup(f,v){$('lookupres').innerHTML='';LOOKUP=null;const d=await api('applications/lookup',{method:'POST',body:v});LOOKUP=v;$('lookupres').innerHTML=appTable([d.application],true);return ''},
 async login(f,v){const d=await api('auth/login',{method:'POST',body:v});ME=d.user;paintUser();say(ME.name+'님, 반가워요.');go(sessionStorage.getItem('next')||(ME.role==='instructor'?'#m4-5':'#m4-1'))},
 async join(f,v){const d=await api('auth/signup',{method:'POST',body:v});ME=d.user;paintUser();say('가입을 마쳤어요.');go(sessionStorage.getItem('next')||'#m4-1')},
 async profile(f,v){const d=await api('me/update',{method:'POST',body:v});ME=d.user;paintUser();return '저장했어요.'},
 async post(f,v){v.board=f.dataset.board;const d=await api('posts',{method:'POST',body:v});location.hash='#'+f.dataset.back+'/'+d.post.id},
 async answer(f,v){await api('posts/'+f.dataset.id+'/answers',{method:'POST',body:v});show(true)},
 async comment(f,v){if(!v.body)throw new Error('댓글 내용을 적어 주세요.');await api('posts/'+f.dataset.id+'/comments',{method:'POST',body:v});show(true)},
 async search(f,v){LISTQ={q:v.q,page:1};show(true)}
};
let LOOKUP=null;
function go(h){sessionStorage.removeItem('next');if(location.hash===h)show();else location.hash=h}
document.addEventListener('submit',async e=>{const f=e.target.closest('form[data-form]');if(!f)return;e.preventDefault();
 const msg=f.querySelector('.msg'),btn=f.querySelector('button[type=submit]');if(btn)btn.disabled=true;if(msg)msg.textContent='';
 try{const r=await SUBMIT[f.dataset.form](f,form(f));if(msg&&typeof r==='string')msg.textContent=r}
 catch(err){if(msg)msg.textContent=err.message;else say(err.message);if(err.login){ME=null;paintUser()}}
 finally{if(btn&&btn.isConnected)btn.disabled=false}});
document.addEventListener('change',e=>{const f=e.target.closest('form[data-form=apply]');if(!f)return;
 if(e.target.matches('[data-course]')){f.elements.session.innerHTML=sessionOptions(e.target.value);}
 if(e.target.matches('[data-course],[data-session]'))syncApply(f)});
document.addEventListener('click',async e=>{
 const pg=e.target.closest('[data-page]');if(pg){e.preventDefault();LISTQ.page=+pg.dataset.page;show();return}
 const a=e.target.closest('[data-act]');
 if(a){e.preventDefault();try{
  if(a.dataset.act==='logout'){await api('auth/logout',{method:'POST'});ME=null;paintUser();say('로그아웃했어요.');go('#home')}
  else if(a.dataset.act==='cancel'){if(!confirm(`신청번호 ${a.dataset.number} 신청을 취소할까요? 되돌릴 수 없어요.`))return;
   const inLookup=!!a.closest('#lookupres');const body=inLookup&&LOOKUP?{...LOOKUP,number:a.dataset.number}:{number:a.dataset.number};
   await api('applications/cancel',{method:'POST',body});say('신청을 취소했어요.');if(inLookup&&LOOKUP){const d=await api('applications/lookup',{method:'POST',body:LOOKUP});$('lookupres').innerHTML=appTable([d.application],true)}else show(true)}
  else if(a.dataset.act==='complete'){if(!confirm(`${a.dataset.name}님을 수료로 바꿀까요?\n수료증을 열 수 있게 되고, 강사 화면에서는 되돌릴 수 없어요. 잘못 바꿨으면 연합회 관리자에게 알려 주세요.`))return;
   await api('teaching/students/'+encodeURIComponent(a.dataset.number)+'/complete',{method:'POST'});say(a.dataset.name+'님을 수료로 바꿨어요.');show(true)}
  else if(a.dataset.act==='delans'){if(!confirm('이 댓글을 지울까요?'))return;await api('answers/'+a.dataset.id+'/delete',{method:'POST'});say('지웠어요.');show(true)}
  else if(a.dataset.act==='delpost'){if(!confirm('이 글을 지울까요? 되돌릴 수 없어요.'))return;await api('posts/'+a.dataset.id+'/delete',{method:'POST'});say('글을 지웠어요.');location.hash='#'+a.dataset.back}
 }catch(err){say(err.message)}return}
 const t=e.target.closest('[data-tab]');if(t){document.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-selected',String(b===t)));$('tabbody').innerHTML=tabList(t.dataset.tab);$('tabmore').href='#'+BOARD_OF[t.dataset.tab]}});
bg.addEventListener('click',()=>{const o=site.classList.toggle('open');bg.setAttribute('aria-expanded',String(o))});
window.addEventListener('hashchange',()=>{LISTQ={};LOOKUP=null;show()});
paintUser();
api('me').then(d=>{ME=d.user}).catch(()=>{}).finally(()=>{paintUser();show()});
})();
