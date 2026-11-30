"""💬 할 일 제안 화면 연결 (물속). pond-api.js는 따로(한 번만) 고친다: 인자 api 를 주면 그것도."""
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
        ("        title: it.title, guard: it.guard || []",
         "        title: it.title, guard: it.guard || [],\n        todos: (it.todos || []).map((t, i) => ({ ...t, i })).filter(t => t.status === 'suggested')"),
        ("    examNote: course =>", "    approveTodos: (id, idx) => j('POST', `/api/items/${id}/todos`, { approve: idx }),\n    examNote: course =>"),
    ])

sub('pond-underwater.html', [
    ("  if(R){f.r=R;f.id=R.id;f.tags=R.tags.slice();f.sum=R.sum;f.added=R.added;f.img=!!R.img;}",
     "  if(R){f.r=R;f.id=R.id;f.tags=R.tags.slice();f.sum=R.sum;f.added=R.added;f.img=!!R.img;\n    if(R.todos.length){f.todos=R.todos.map(t=>({t:t.title,d:API.daysTo(t.at),on:t.at>=new Date().toISOString().slice(0,10),i:t.i}));f.todoQuote=R.todos.map(t=>t.quote).join(' · ');}}"),
    # 부화할 때 할 일 제안이 있으면 바로 보여 줌
    ("joinGroup(f,p.th);f.birth={t0:T,dur:1.3,from:pos};renderMenu();refreshList();toast(",
     "joinGroup(f,p.th);f.birth={t0:T,dur:1.3,from:pos};renderMenu();refreshList();if(f.todos&&f.todos.length)return showTodo(f);toast("),
    ("f.todos=TODOS.map(t=>({...t}));", "f.todos=TODOS.map(t=>({...t}));f.todoQuote='최종 보고서 12/6까지 제출, 발표 자료는 12/3까지 공유 폴더에… 회식 장소 투표 12/2까지';"),
    ("<p class=\"src\">“최종 보고서 12/6까지 제출, 발표 자료는 12/3까지 공유 폴더에… 회식 장소 투표 12/2까지”</p>",
     "<p class=\"src\">“${esc((f.todoQuote||'').slice(0,90))}”</p>"),
    ("  const src=todoP,on=src.todos.filter(t=>t.on),from=src.mesh.position.clone();todoEl.classList.remove('show');todoP=null;src.todos=null;",
     """  const src=todoP,on=src.todos.filter(t=>t.on),from=src.mesh.position.clone();
  if(src.id&&API){const ok=e.target.closest('[data-ok]');ok.disabled=true; // 실제 자료: 서버가 할 일 자료를 만들고, 알이 부화하면 기한 물고기
    API.approveTodos(src.id,on.map(t=>t.i)).then(res=>{todoEl.classList.remove('show');todoP=null;src.todos=null;src.r=API.rec(res.item);
      res.jobs.forEach((jb,k)=>{const p=makePend(jb.name.replace(/\\.md$/,''),'proc',5,'auto',{th:src.cth+(k-1)*.18,R:clamp(src.cR,9,13),y:0});attachJob(p,jb);});renderPend();if(detF)renderDet();
      toast(on.length?`할 일 ${on.length}개를 만들고 있어요 · 알에서 기한 물고기가 태어나요`:'할 일을 만들지 않았어요');}).catch(er=>{ok.disabled=false;toast(API.fail(er));});return;}
  todoEl.classList.remove('show');todoP=null;src.todos=null;"""),
])
print('ok')
