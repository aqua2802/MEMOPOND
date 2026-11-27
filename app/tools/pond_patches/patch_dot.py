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


rep('<script>\n', '<script src="pond-api.js"></script>\n<script>\nconst API=window.POND;let READY=false; // 실제 자료(로컬 백엔드)\n')
# 물고기 종류: 서버가 알려 준 대로(파일·링크·메모)
rep("const len=[...text].length,kind=kindOf(text);", "const R=API.byText.get(text),len=[...text].length,kind=R?R.kind:kindOf(text);")
# 상세: 가짜 정보 → 실제 요약·태그·본문
rep("function fakeInfo(f){", """function fakeInfo(f){
  if(f.r){const r=f.r;return {tags:r.tags.slice(0,6),src:r.kind==='memo'?'직접 쓴 메모':r.kind==='link'?r.text:r.item.originalName,
    sum:f.state==='fail'?(f.err||'처리하지 못했어요. 다시 시도해 주세요.'):(r.summary.join('\\n')||r.title),body:r.full||r.title};}
  if(f.state==='fail'&&f.err)return {tags:[],src:f.text,sum:f.err,body:f.text};""")
rep("""    case 'retry':f.state='proc';f.procUntil=Date.now()+3500;closeDetail();toast('다시 처리하는 중이에요');secDirty();break;
    case 'open':toast('실제 앱에서는 원본 파일이 열려요');break;
    case 'full':toast('실제 앱에서는 기존 상세 화면(#/item/…)이 열려요');break;""",
    """    case 'retry':if(!f.jobId){f.state='proc';f.procUntil=Date.now()+3500;closeDetail();toast('다시 처리하는 중이에요');secDirty();break;} // 리모컨으로 만든 실패 물고기
      API.retry(f.jobId).then(jb=>{f.state='proc';f.procUntil=0;closeDetail();toast('다시 처리하는 중이에요');secDirty();watchJob(f,jb.id);}).catch(e=>toast(API.fail(e)));break;
    case 'open':if(f.r)API.openOriginal(f.r);else toast('아직 정리 중이에요');break;
    case 'full':if(f.r)API.openClassic(f.r);else toast('아직 정리 중이에요');break;""")
rep("""    case 'del':f.alive=false;""", """    case 'del':if(f.r&&!a.ok){API.del(f.r.id).then(()=>{a.ok=1;a.click();}).catch(e=>toast(API.fail(e)));break;}
      f.alive=false;""")
rep("""function moveFish(f,k){ // 분류 고치기 (물고기를 끌어 옮기는 것과 같은 결과)
""", """function saveCat(f,k){if(f.r)API.patch(f.r.id,{cat:k==='none'?null:k}).then(r=>{f.r=r;}).catch(e=>toast(API.fail(e)));} // 실제 앱: 정리 정보의 카테고리로 저장
function moveFish(f,k){ // 분류 고치기 (물고기를 끌어 옮기는 것과 같은 결과)
  saveCat(f,k);
""")
rep("if(k&&k!==pondKey(f)){if(k==='none'){f.cat=null;f.patches=[];f.reveal=0;}else setCat(f,k);mainDirty=true;",
    "if(k&&k!==pondKey(f)){saveCat(f,k);if(k==='none'){f.cat=null;f.patches=[];f.reveal=0;}else setCat(f,k);mainDirty=true;")
rep("function finishProc(f){f.state='ok';f.procUntil=0;f.fadeIn=0;f.classifyAt=NOW+1.5;f.pendingDue=parseDue(f.text);",
    "function finishProc(f){f.state='ok';f.procUntil=0;f.fadeIn=0;f.classifyAt=NOW+1.5;f.pendingDue=f.r?f.r.dueAt:null;")
# 새 연못(카테고리)은 서버에 저장
rep("""ncIn.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.isComposing){const v=ncIn.value.trim();if(v)addCategory(v);ncEl.style.display='none';}""",
    """ncIn.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.isComposing){const v=ncIn.value.trim();if(v)API.addCategory(v).then(c=>addCategory(c.name,c.key,c.color)).catch(er=>toast(API.fail(er)));ncEl.style.display='none';}""")
rep("""function addCategory(name){
  const col=EXTRA[extraN++%EXTRA.length],key='c'+Date.now().toString(36);""", """function addCategory(name,key,col,quiet){
  col=col||EXTRA[extraN++%EXTRA.length];key=key||'c'+Date.now().toString(36);""")
rep("""  toast(`'${name}' 연못을 만들었어요`);return key;""", """  if(!quiet)toast(`'${name}' 연못을 만들었어요`);return key;""")
# 넣기: 글·링크·파일 → 서버 / AI 정리가 끝나면 그 결과로 분류
rep("  f.formEnd=end;fishes.push(f);forming.push(f);mainDirty=true;\n}", "  f.formEnd=end;fishes.push(f);forming.push(f);mainDirty=true;return f;\n}")
rep("""  transform(text,srcs,r.left+r.width/2+rnd(-60,60),r.top-100,rnd(-Math.PI*.8,-Math.PI*.2));
}""", """  ingest(transform(text,srcs,r.left+r.width/2+rnd(-60,60),r.top-100,rnd(-Math.PI*.8,-Math.PI*.2)),API.addText(text));
}
const catKey=k=>k&&CATS[k]?k:null;
function watchJob(f,jobId){f.jobId=jobId;API.watch(jobId,(jb,r,run)=>{if(run)return;
  if(jb.state==='done'&&r){f.r=r;f.awaitJob=false;f.pending=catKey(r.cat);f.pendingDue=r.dueAt;f.err='';
    if(f.state==='proc')finishProc(f);else if(!f.classifyAt)f.classifyAt=NOW+.2;mainDirty=true;secDirty();}
  else{f.awaitJob=false;f.state='fail';f.err=jb.error||'처리하지 못했어요';f.pending=null;mainDirty=true;secDirty();toast('정리하지 못했어요 · 미분류 연못에서 다시 시도할 수 있어요');}});}
function ingest(f,prom){f.awaitJob=true;f.pending=null;f.pendingDue=null;
  prom.then(jb=>{if(jb.dupe){f.awaitJob=false;toast('이미 넣은 자료예요');const i=fishes.indexOf(f);if(i>=0){f.alive=false;fishes.splice(i,1);}const k=forming.indexOf(f);if(k>=0)forming.splice(k,1);mainDirty=true;return;}
    watchJob(f,jb.id);}).catch(e=>{f.awaitJob=false;f.state='fail';f.err=API.fail(e);toast(f.err);mainDirty=true;});}""")
rep("""    ripple(px,py,120,90);transform(t,srcAtPoint(t,px,py),px,py,rnd(-Math.PI,Math.PI));});""",
    """    ripple(px,py,120,90);const f=transform(t,srcAtPoint(t,px,py),px,py,rnd(-Math.PI,Math.PI));ingest(f,fl.length?API.addFile(fl[k]):API.addText(t));});""")
rep("if(f.classifyAt&&now>=f.classifyAt){", "if(f.classifyAt&&now>=f.classifyAt&&!f.awaitJob){")
rep("emptyH.classList.toggle('show',!fishes.length&&!forming.length);", "emptyH.classList.toggle('show',READY&&!fishes.length&&!forming.length);")
# 처음 자료: 가짜 28개 → 서버 자료 (받아 온 뒤에 연못을 채움)
rex(r"const SEED=\[\['운영체제 7주차 강의노트\.pdf'.*?\nconst EMPTYQ=", "const EMPTYQ=")
rex(r"if\(!EMPTYQ\)SEED\.forEach.*?\ncomputeMain\(\);\nfor\(const f of fishes\)if\(!f\.main\)toPond\(f,pondKey\(f\)\);\n",
    """function seed(){
  for(const c of API.categories)if(c.custom)addCategory(c.name,c.key,c.color,true); // 4단계에서 만든 연못
  if(!EMPTYQ)API.items.forEach(r=>{const f=makeFish(r.text,catKey(r.cat),rnd(W*.15,W*.85),rnd(H*.15,H*.75),undefined,r.dueAt);f.r=r;f.speed=f.base;f.addedAt=r.added;fishes.push(f);});
  // 처리 중(알)·실패(뒤집힌 회색 물고기): 미분류 연못에 있음
  // 정리 중 = 연못 밖에서는 하얀 물고기로 헤엄치다가 정리가 끝나면 색이 입혀짐(알은 연못 안에서만) · 실패 = 뒤집힌 물고기
  if(!EMPTYQ)API.openJobs().forEach(jb=>{const run=jb.state==='run',f=makeFish(API.jobName(jb),null,run?rnd(W*.15,W*.85):0,run?rnd(H*.15,H*.75):0);
    f.err=jb.error;f.jobId=jb.id;f.addedAt=new Date(jb.at).getTime();f.procUntil=0;fishes.push(f);
    if(run){f.state='ok';f.speed=f.base;f.awaitJob=true;watchJob(f,jb.id);}else f.state='fail';});
  computeMain();
  for(const f of fishes)if(!f.main)toPond(f,pondKey(f));
  READY=true;
}
""")
m = re.search(r"if\(location\.hash\.includes\('from=under'\)\)\{.*?\n(?=\n/\* ---------- 루프)", s, flags=re.S)
if not m:
    sys.exit("afterSeed 구간 없음")
s = s[:m.start()] + "function afterSeed(){\n" + m.group(0) + "\n}\n" + \
    "API.load().then(()=>{seed();afterSeed();}).catch(e=>{console.warn(e);READY=true;toast('서버에 연결하지 못했어요 · python -m dmi.main 으로 켜 주세요');});\n" + s[m.end():]
open(p, 'w', encoding='utf-8').write(s)
print('ok')
