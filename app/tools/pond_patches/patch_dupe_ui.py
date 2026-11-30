"""같은 자료: 물속에서는 청록 테두리 알로 두고 오른쪽 아래 처리 창에서 [그래도 넣기][기존 보기][×]로 물어봄. 줌아웃에서는 안내만. 리모컨에 '중복 자료'.
`api` 인자: pond-api.js도(처음 한 번만)."""
import sys

base = "web/pond/"


def sub(p, pairs):
    s = open(base + p, encoding='utf-8').read()
    for a, b in pairs:
        if a not in s:
            sys.exit(f"없음: {p}: {a[:70]!r}")
        s = s.replace(a, b, 1)
    open(base + p, 'w', encoding='utf-8').write(s)


if 'api' in sys.argv[1:]:
    sub('pond-api.js', [
        ("    jobName(jb) {", """    // 같은 자료라 그래도 넣을지 물어보는 중인 작업
    askJobs() { return P.jobs.filter(jb => jb.dupe && jb.state === 'ask'); },
    keep: jobId => j('POST', `/api/jobs/${jobId}/keep`),
    dismiss: jobId => j('POST', `/api/jobs/${jobId}/dismiss`),
    jobName(jb) {"""),
    ])

sub('pond-dot.html', [("toast('이미 넣은 자료예요')", "toast('같은 자료가 이미 있어요 · 연못 속(스크롤 ↑) 오른쪽 아래 창에서 그래도 넣을지 골라 주세요')")])

sub('pond-underwater.html', [
    # 알 모양으로(정리 중·중복 모두), 테두리 색: 중복 = 청록
    ("if(p.state==='proc'){p.tex=eggTex", "if(p.state!=='fail'){p.tex=eggTex"),
    ("p.state==='proc'?'#ffd27a':'#ff6a3d',p.state==='proc'?6:10", "p.state==='dupe'?'#7fe3d0':p.state==='proc'?'#ffd27a':'#ff6a3d',p.state==='fail'?10:6"),
    ("if(!fail&&!leaving){", "if(p.state==='proc'&&!leaving){"),   # 중복 알은 차오르지 않고 기다림
    # 처리 창
    ("const pr=pend.filter(p=>p.state==='proc').length,fl=pend.length-pr;",
     "const pr=pend.filter(p=>p.state==='proc').length,dp=pend.filter(p=>p.state==='dupe').length,fl=pend.length-pr-dp;"),
    ("pendEl.innerHTML=`<div class=\"ph\">${pr?`<span><b>처리 중</b> ${pr}</span>`:''}",
     "pendEl.innerHTML=`<div class=\"ph\">${pr?`<span><b>처리 중</b> ${pr}</span>`:''}${dp?`<span><b class=\"d\">확인</b> ${dp}</span>`:''}"),
    ("<b>${esc(p.text)}</b>${p.state==='proc'?",
     "<b>${esc(p.text)}</b>${p.state==='dupe'?`<span class=\"why dup\">${p.sameName?'이름·내용이 같은 자료가 있어요':'내용이 같은 자료가 있어요'}<button data-dkeep>그래도 넣기</button><button data-dsee>기존 보기</button><button data-ddrop title=\"넣지 않기\">×</button></span>`:p.state==='proc'?"),
    ("pend[i].state==='proc'?drawEgg(cv):drawIcon(cv,'#8a8780',true)", "pend[i].state!=='fail'?drawEgg(cv):drawIcon(cv,'#8a8780',true)"),
    ("pendEl.addEventListener('click',e=>{if(e.target.closest('[data-retryall]'))",
     "pendEl.addEventListener('click',e=>{{const li=e.target.closest('li'),p=li&&pend[+li.dataset.p];if(p&&p.state==='dupe'){if(e.target.closest('[data-dkeep]'))return keepDupe(p);if(e.target.closest('[data-ddrop]'))return dropDupe(p);if(e.target.closest('[data-dsee]'))return seeDupe(p);}}\n  if(e.target.closest('[data-retryall]'))"),
    (".pend .ph b{font-weight:400;color:var(--amber)}",
     ".pend .ph b{font-weight:400;color:var(--amber)}.pend .ph b.d{color:#7fe3d0}.pend li.dupe b{color:#bff1e6}.pend .why.dup button{border-color:#3e8b84;color:#bff1e6;white-space:nowrap;flex:none}.pend .why.dup{font-size:11px}.pend .why.dup button[data-dkeep]{margin-left:auto}.pend .why.dup button[data-ddrop]{border:0;color:var(--dim);font-size:13px;padding:0 2px}"),
    # 처음 열 때: 확인을 기다리는 중복 자료를 알로
    ("let rmK=0;", """if(API&&!EMPTY)API.askJobs().forEach((jb,i)=>{const p=makePend(API.jobName(jb),'dupe',0,'auto',{th:-Math.PI/2+.3+(i%3)*.12,R:12.6,y:0});
  const R=API.byId.get(jb.itemId);p.jobId=jb.id;p.dupOf=jb.itemId;p.sameName=!!R&&R.item.originalName===jb.name;});
renderPend();
function keepDupe(p){const go=jb=>{p.state='proc';p.pct=5;buildPend(p);renderPend();if(jb)attachJob(p,jb);toast('그래도 하나 더 넣을게요 · 알에서 물고기가 태어나요');};
  if(!p.jobId){p.ready=p.demo=true;return go(null);}API.keep(p.jobId).then(go).catch(e=>toast(API.fail(e)));}
function dropDupe(p){const done=()=>{burstAt(p.mesh.position,['#7fe3d0','#efe3c6'],12,true);removePend(p);toast('같은 자료라 넣지 않았어요');};
  if(!p.jobId)return done();API.dismiss(p.jobId).then(done).catch(e=>toast(API.fail(e)));}
function seeDupe(p){const f=fishes.find(o=>o.id&&o.id===p.dupOf)||p.dupFish;if(f)focusFish(f);else toast('기존 자료를 찾지 못했어요');}
let rmK=0;"""),
    # 리모컨: 중복 자료
    ('<button data-rm="kakao">카톡 스샷 → 할 일 제안</button>', '<button data-rm="kakao">카톡 스샷 → 할 일 제안</button><button data-rm="dupe">중복 자료 넣기</button>'),
    ("else if(k==='due')dueAlert();", """else if(k==='dupe'){const o=fishes.find(f=>f.r&&f.kind!=='link')||fishes[0];const p=demoPend(o?o.text:'캡스톤_최종보고서.docx','dupe',0,'auto',spot());p.dupFish=o;p.sameName=true;renderPend();lookP(p);toast('같은 자료가 이미 있어요 · 오른쪽 아래 창에서 골라 주세요');}
  else if(k==='due')dueAlert();"""),
])
print('ok')
