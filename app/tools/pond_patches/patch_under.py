import re
import sys

p = sys.argv[1]
s = open(p, encoding='utf-8').read()


def rep(a, b, count=1):
    global s
    if a not in s:
        sys.exit(f"없음: {a[:80]!r}")
    s = s.replace(a, b, count)


def rex(pat, b):
    global s
    s2, n = re.subn(pat, lambda m: b, s, count=1, flags=re.S)
    if not n:
        sys.exit(f"정규식 없음: {pat[:80]!r}")
    s = s2


# 0) 연결 스크립트 + 실제 자료 먼저 받기
rep('<script type="module">', '<script src="pond-api.js"></script>\n<script type="module">')
rep("import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js';",
    """import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js';
const API=await window.POND.load().then(()=>window.POND).catch(e=>{console.warn(e);setTimeout(()=>toast('서버에 연결하지 못했어요 · python -m dmi.main 으로 켜 주세요'),600);return null;}); // 실제 자료""")
# 1) 사용자 카테고리
rep("const KIND={file:", """if(API)for(const c of API.categories)if(c.custom)CAT[c.key]={name:c.name,c:c.color,custom:1}; // 4단계에서 만든 연못
const catKey=k=>k&&CAT[k]?k:'none';
const KIND={file:""")
rep("  return '#dcd8cf';\n}", "  if(CAT[f.cat]&&CAT[f.cat].custom)return vnoise(i*.3+f.seed,j*.4)>.55?CAT[f.cat].c:'#dcd8cf';\n  return '#dcd8cf';\n}")
# 2) 가짜 자료 → 실제 자료
rex(r"const SEED=\[.*?\];\nfunction bw\(", "const SEED=API?API.items.map(r=>[r.text,catKey(r.cat),r.days]):[];\nfunction bw(")
rex(r"const PRIV=new Set\(.*?\n(?=const SYN=)", """const RECS=API?API.items:[];
const PRIV=new Set(RECS.filter(r=>r.priv).map(r=>r.text)); // 개인정보를 가린 자료 → 선글라스
const MEMO=Object.fromEntries(RECS.map(r=>[r.text,r.memos]));
const TODAY=(()=>{const t=new Date();t.setHours(0,0,0,0);return t;})();let NOWWEEK=13; // 오늘 · 학기 주차
// 학업 모드: 시간표 과목 + 자료가 속한 과목·주차
const COURSES=[...new Set(RECS.filter(r=>r.course).map(r=>r.course))];
const TCOL=['#ffb84a','#e98a8a','#7fd18a','#4fb3c3','#efe3c6','#c98b5a','#8fa65b'],TASSEL={};COURSES.forEach((c,i)=>TASSEL[c]=TCOL[i%TCOL.length]); // 학사모 술 색 = 과목
const WEEK=Object.fromEntries(RECS.filter(r=>r.course&&r.week).map(r=>[r.text,[r.course,r.week]]));
// 전체 내용: 서버가 뽑은 글(이미지는 AI가 읽은 글자)
const FULL=Object.fromEntries(RECS.map(r=>[r.text,r.full]));
const PREV={};
""")
rep("const f={text,cat,kind:kindOf(text),", "const R=API&&API.byText.get(text),f={text,cat,kind:R?R.kind:kindOf(text),")
rep("f.img=/\\.(png|jpe?g|gif|webp)$/i.test(text);",
    "f.img=/\\.(png|jpe?g|gif|webp)$/i.test(text);\n  if(R){f.r=R;f.id=R.id;f.tags=R.tags.slice();f.sum=R.sum;f.added=R.added;f.img=!!R.img;}")
rex(r"if\(!EMPTY\)for\(const t of \['캡스톤_중간발표_v3\.pptx'.*?\n",
    "if(!EMPTY)for(const f of fishes)if(f.r&&f.r.bowl){f.bowl=true;f.bk=1;f.inB=true;} // 어항에 넣어 둔 자료(DB에 저장)\n")
# 3) 처리 중 · 실패 = 실제 작업
rex(r"if\(!EMPTY\)\[\['녹음_팀회의_1128\.m4a'.*?makePend\(t,s,pct,to,\{th:-Math\.PI/2\+a,R,y\}\)\);\n",
    """function attachJob(p,jb){p.jobId=jb.id;p.itemId=jb.itemId;p.err=jb.error||'';p.cap=95;
  if(jb.state==='run')API.watch(jb.id,(j2,r,run)=>{if(!pend.includes(p))return;if(run){p.cap=Math.max(p.cap,API.stagePct(j2));return;}
    if(j2.state==='done'){p.rec=r;p.ready=true;p.cap=100;}else{p.state='fail';p.err=j2.error||'';buildPend(p);renderPend();}});}
if(API&&!EMPTY)API.openJobs().forEach((jb,i)=>{const p=makePend(API.jobName(jb),jb.state==='fail'?'fail':'proc',API.stagePct(jb),'auto',{th:-Math.PI/2+(i%5-2)*.14,R:12.6+(i%2)*.8,y:0});attachJob(p,jb);});
""")
rep("if(!fail&&!leaving){p.pct=Math.min(100,p.pct+dt*1.15);if(p.pct>=100){hatch(p);continue;}}",
    "if(!fail&&!leaving){p.pct=Math.min(p.ready?100:Math.min(95,p.cap||95),p.pct+dt*(p.ready?40:1.15));if(p.pct>=100&&p.ready){hatch(p);continue;}}")
rep("""  if(p.to==='kakao')return kakaoHatch(p,pos);
  const f=makeFish(p.text,p.to,null);""", """  if(p.to==='kakao')return kakaoHatch(p,pos);
  const R=p.rec;if(R&&fishes.some(o=>o.id===R.id))return;const f=R?makeFish(R.text,catKey(R.cat),R.days):makeFish(p.text,catKey(p.to),null);""")
rep("function retry(p){burstAt(p.mesh.position,['#8a8780','#efe3c6'],12,true);p.state='proc';p.pct=0;buildPend(p);toast('다시 읽어 볼게요');}",
    """function retry(p){if(!p.jobId)return;API.retry(p.jobId).then(jb=>{burstAt(p.mesh.position,['#8a8780','#efe3c6'],12,true);p.state='proc';p.pct=0;p.ready=false;buildPend(p);renderPend();attachJob(p,jb);toast('다시 읽어 볼게요');}).catch(e=>toast(API.fail(e)));}""")
rep("'<span class=\"why\">글자를 읽지 못했어요<button data-retry>", "`<span class=\"why\" title=\"${esc(p.err||'')}\">${esc((p.err||'글자를 읽지 못했어요').slice(0,28))}<button data-retry>")
rep("<button data-pdel title=\"지우기\">×</button></span>'}", "<button data-pdel title=\"지우기\">×</button></span>`}")
# 4) 고치기 · 지우기 · 어항 → 서버에 저장
rep("""function toggleBowl(f){if(!f.bowl&&fishes.filter(o=>o.bowl).length>=5){toast('어항이 가득 찼어요 · 하나를 연못에 놓아준 뒤 넣어 주세요');return;}
  f.bowl=!f.bowl;""", """function toggleBowl(f){if(!f.bowl&&fishes.filter(o=>o.bowl).length>=5){toast('어항이 가득 찼어요 · 하나를 연못에 놓아준 뒤 넣어 주세요');return;}
  if(f.id&&!toggleBowl.ok){API.patch(f.id,{bowl:!f.bowl}).then(r=>{f.r=r;toggleBowl.ok=1;toggleBowl(f);toggleBowl.ok=0;}).catch(e=>toast(API.fail(e)));return;}
  f.bowl=!f.bowl;""")
rep("""  if('save' in ds){syncDraft();f.sum=draft.sum.trim()||f.sum;f.tags=draft.tags;f.memos=draft.memos.map(x=>x.trim()).filter(Boolean);editing=false;renderDet();toast('저장했어요');if(SQ)refreshList();return;}""",
    """  if('save' in ds){syncDraft();const sum=draft.sum.trim()||f.sum,tags=draft.tags.slice(),memos=draft.memos.map(x=>x.trim()).filter(Boolean);
    const done=()=>{f.sum=sum;f.tags=tags;f.memos=memos;editing=false;renderDet();toast('저장했어요');if(SQ)refreshList();};
    if(!f.id)return done();t.disabled=true;
    const body={tags};if(sum!==f.sum)body.summary=API.summaryOf(sum);
    API.patch(f.id,body).then(()=>API.saveMemos(f.r,memos)).then(r=>{f.r=r;FULL[f.text]=r.full;done();}).catch(e=>{t.disabled=false;toast(API.fail(e));});return;}""")
rep("  if('del' in ds)askDelete(f);});", "  if('open' in ds){API&&API.openOriginal(f.r);return;}\n  if('del' in ds)askDelete(f);});")
rep('<button class="b pri">원본 열기</button>', '<button class="b pri" data-open>원본 열기</button>')
rep("function moveCat(f,k){f.cat=k;", "function moveCat(f,k){if(f.id&&!moveCat.ok){API.patch(f.id,{cat:k==='none'?null:k}).then(r=>{f.r=r;moveCat.ok=1;moveCat(f,k);moveCat.ok=0;}).catch(e=>toast(API.fail(e)));return;}\n  f.cat=k;")
rep("function doDelete(){const o=askObj;askClose();if(!o)return;letters(o);",
    """function doDelete(){const o=askObj;askClose();if(!o)return;
  const id=o.isPend?o.itemId:o.isNote?null:o.id;if(id&&API){API.del(id).then(()=>{askObj=o;doDelete.ok=1;finishDelete();}).catch(e=>toast(API.fail(e)));return;}
  askObj=o;finishDelete();}
function finishDelete(){const o=askObj;askObj=null;if(!o)return;letters(o);""")
# 5) 원본 미리보기: 실제 이미지 (개인정보 자료는 흐리게, '가린 것 보기'로 잠깐)
rep("  const pv=PREV[f.text],sens=pv&&pv.rows&&pv.rows.some(r=>r[1]);",
    """  if(f.r&&f.r.img)return `<img class="shot" src="${f.r.img}" alt="" style="width:100%;max-height:220px;object-fit:contain;background:#0e1716;${f.priv&&!revealPriv?'filter:blur(9px)':''}">${f.priv?`<div class="pv"><span>${revealPriv?'가린 부분을 잠깐 보여 주는 중':'개인정보가 든 사진이라 흐리게 보여요'}</span><button class="b sm" data-reveal>${revealPriv?'다시 가리기':'가린 것 보기'}</button></div>`:''}`;
  const pv=PREV[f.text],sens=pv&&pv.rows&&pv.rows.some(r=>r[1]);""")
open(p, 'w', encoding='utf-8').write(s)
print('ok')
