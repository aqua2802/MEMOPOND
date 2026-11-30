"""📒 노션 가져오기 화면(줌아웃): 노션 내보내기 zip을 끌어 넣기 · 입력줄 `/노션`(API). `api` 인자: pond-api.js도(처음 한 번만)."""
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
        ("""    addFile(file) {
      return""", """    addFile(file) {
      if (/\\.zip$/i.test(file.name))   // 📒 노션 내보내기 zip → 페이지마다 자료
        return j('POST', '/api/import/notion-zip', file, { 'Content-Type': 'application/zip' }).then(r => Object.assign(r.jobs[0], { more: r.jobs.slice(1) }));
      return"""),
        ("    approveTodos:", "    importNotion: () => j('POST', '/api/import/notion'),\n    approveTodos:"),
    ])

sub('pond-dot.html', [
    ("function ingest(f,prom){f.awaitJob=true;f.pending=null;f.pendingDue=null;\n  prom.then(jb=>{",
     """function spawnJob(jb,k){setTimeout(()=>{ // 노션 페이지 등 한 번에 여러 개: 입력줄에 쓴 것처럼 글자가 날아와 물고기로(조금씩 시간차)
  const t=API.jobName(jb),r=inp.getBoundingClientRect(),px=r.left+r.width/2+rnd(-160,160),py=r.top-10;ripple(px,py,120,90);
  ingest(transform(t,srcAtPoint(t,px,py),px+rnd(-90,90),py-120-rnd(0,90),rnd(-Math.PI*.8,-Math.PI*.2)),Promise.resolve(jb));},(k||0)*450);}
function ingest(f,prom){f.awaitJob=true;f.pending=null;f.pendingDue=null;
  prom.then(jb=>{const more=(jb.more||[]).filter(x=>!x.dupe);more.forEach(spawnJob);if(jb.more)toast(`노션 페이지 ${more.length+(jb.dupe?0:1)}개를 가져와요`);"""),
    ("function sendInput(){const text=inp.value.trim();if(!text)return;",
     """function sendInput(){const text=inp.value.trim();if(!text)return;
  if(/^\\/(노션|notion)$/i.test(text)){inp.value='';toast('노션에서 페이지를 가져오는 중…'); // 📒 노션 API(토큰은 .env)
    API.importNotion().then(r=>{const n=r.jobs.filter(x=>!x.dupe);n.forEach(spawnJob);toast(n.length?`노션 페이지 ${n.length}개를 가져와요`:'새로 가져올 노션 페이지가 없어요');}).catch(e=>toast(API.fail(e)));return;}"""),
])
print('ok')
