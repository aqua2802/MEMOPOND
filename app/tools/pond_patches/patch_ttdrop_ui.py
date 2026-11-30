"""🎓 시간표 사진을 그냥 넣어도 학사모: 줌아웃 도트 물고기 머리에 학사모 · 시간표 정리가 끝나면 바로 다시 받아 씌움(물속도)."""
import sys

base = "web/pond/"


def sub(p, pairs):
    s = open(base + p, encoding='utf-8').read()
    for a, b in pairs:
        if a not in s:
            sys.exit(f"없음: {p}: {a[:70]!r}")
        s = s.replace(a, b, 1)
    open(base + p, 'w', encoding='utf-8').write(s)


sub('pond-dot.html', [
    # 머리 위 학사모: 검은 사각 판 3×3 + 술 한 칸(위에서 내려다본 모습)
    ("  if(f.r&&f.r.item&&f.r.item.source==='노션'){", """  if(f.r&&f.r.item&&f.r.item.course&&f.r.item.role!=='timetable'){ // 🎓 학업 자료: 머리에 학사모
    const h=sp[0],n=sp[1],dl=Math.hypot(h.x-n.x,h.y-n.y)||1,dx=(h.x-n.x)/dl,dy=(h.y-n.y)/dl,cx=h.x-dx*CELL*1.5,cy=h.y-dy*CELL*1.5;
    const put=(x,y,col,ch)=>{const gx=Math.floor(x/CELL),gy=Math.floor(y/CELL);if(gx>=0&&gy>=0&&gx<COLS&&gy<ROWS)cb(gx,gy,col,ch,1,1);};
    for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)put(cx+i*CELL,cy+j*CELL,0,'=');   // 어두운 물 위에서 보이게 밝은 판(노션 꼬리표 '#'와 다른 무늬)
    put(cx-dy*CELL*2+dx*CELL,cy+dx*CELL*2+dy*CELL,7,'*');}
  if(f.r&&f.r.item&&f.r.item.source==='노션'){"""),
    # 시간표 사진 정리가 끝나면: 자료를 다시 받아 학사모를 바로 씌움
    ("  if(jb.state==='done'&&r){f.r=r;f.awaitJob=false;", """  if(jb.state==='done'&&r&&r.item.role==='timetable')API.load().then(()=>{for(const g of fishes){if(g.r){const R2=API.byId.get(g.r.id);if(R2)g.r=R2;}}mainDirty=true;
    toast(`시간표를 알아봤어요 · ${API.study.courses.length}과목 · 학사모 ${fishes.filter(g=>g.r&&g.r.item.course).length}개`);});
  if(jb.state==='done'&&r){f.r=r;f.awaitJob=false;"""),
])
sub('pond-underwater.html', [
    ("if(f.todos&&f.todos.length)return showTodo(f);toast(", "if(R&&R.item.role==='timetable')return refreshStudy();if(f.todos&&f.todos.length)return showTodo(f);toast("),
    ("function focusFish(f){ // 그 물고기를 눈앞에 크게 + 하단 상세\n", """function refreshStudy(){API.load().then(()=>{COURSES.length=0;API.study.courses.forEach(c=>{COURSES.push(c.name);TASSEL[c.name]=c.color;});NOWWEEK=API.study.nowWeek||1; // 🎓 시간표가 새로 들어오면
  for(const f of fishes){const R=f.id&&API.byId.get(f.id);if(!R)continue;if(R.course!==f.course||R.week!==f.week){f.course=R.course;f.week=R.week;f.r=R;setTex(f);}}
  renderMenu();refreshList();toast(`시간표를 알아봤어요 · ${COURSES.length}과목 · 학사모 ${fishes.filter(f=>f.course).length}개`);});}
function focusFish(f){ // 그 물고기를 눈앞에 크게 + 하단 상세\n"""),
])
print('ok')
