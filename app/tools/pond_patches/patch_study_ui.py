import sys

base = "web/pond/"


def sub(p, pairs):
    s = open(base + p, encoding='utf-8').read()
    for a, b in pairs:
        if a not in s:
            sys.exit(f"없음: {p}: {a[:70]!r}")
        s = s.replace(a, b, 1)
    open(base + p, 'w', encoding='utf-8').write(s)


sub('pond-underwater.html', [
    ("const TODAY=(()=>{const t=new Date();t.setHours(0,0,0,0);return t;})();let NOWWEEK=13; // 오늘 · 학기 주차",
     "const TODAY=(()=>{const t=new Date();t.setHours(0,0,0,0);return t;})();let NOWWEEK=(API&&API.study.nowWeek)||1; // 오늘 · 학기 주차(시간표 개강일로 계산)"),
    ("const COURSES=[...new Set(RECS.filter(r=>r.course).map(r=>r.course))];",
     "const COURSES=API?API.study.courses.map(c=>c.name):[];for(const r of RECS)if(r.course&&!COURSES.includes(r.course))COURSES.push(r.course);"),
    ("COURSES.forEach((c,i)=>TASSEL[c]=TCOL[i%TCOL.length]); // 학사모 술 색 = 과목",
     "COURSES.forEach((c,i)=>TASSEL[c]=((API&&API.study.courses.find(x=>x.name===c))||{}).color||TCOL[i%TCOL.length]); // 학사모 술 색 = 과목"),
    ("  if(t.closest('[data-tt]')){toast('시안: 시간표 사진을 넣으면 과목·주차가 바뀌어요');return;}",
     "  if(t.closest('[data-tt]')){openTT();return;}"),
    ("function examNote(c){", """function examNote(c){if(API&&!examNote.local){API.examNote(c).then(n=>addNote(n.title,n.secs,n.count)).catch(e=>toast(API.fail(e)));return;}"""),
    ("function focusFish(f){", """/* ---------- 🎓 시간표: 개강일 + 과목(시간표 글을 붙여 넣으면 과목만 골라냄) → 자료에 과목·주차 ---------- */
const ttEl=document.createElement('div');ttEl.className='ask px';ttEl.id='tt';document.body.appendChild(ttEl);
function openTT(){const st=API.study,names=st.courses.map(c=>c.name).join('\\n');
  ttEl.innerHTML=`<h3>시간표</h3><p>개강일과 과목을 알려 주면 자료에 과목·주차를 붙여요</p>
  <label class="ttl">개강일 <input type="date" id="ttStart" value="${st.semesterStart||`${TODAY.getFullYear()}-09-01`}"></label>
  <textarea id="ttText" rows="6" placeholder="한 줄에 한 과목, 또는 시간표 글을 그대로 붙여 넣기&#10;예) 월 09:00 운영체제 (공학관 301)">${esc(names)}</textarea>
  <div class="b"><button data-no>취소</button><button class="pri" data-ok>저장</button></div>`;
  ttEl.classList.add('show');setTimeout(()=>$('ttText').focus(),50);}
ttEl.addEventListener('click',e=>{if(e.target.closest('[data-no]')){ttEl.classList.remove('show');return;}
  const ok=e.target.closest('[data-ok]');if(!ok)return;ok.disabled=true;
  API.setStudy($('ttStart').value,$('ttText').value).then(st=>API.load()).then(()=>{ttEl.classList.remove('show');
    COURSES.length=0;API.study.courses.forEach(c=>{COURSES.push(c.name);TASSEL[c.name]=c.color;});NOWWEEK=API.study.nowWeek||1;
    let n=0;for(const f of fishes){const R=f.id&&API.byId.get(f.id);if(!R)continue;if(R.course!==f.course||R.week!==f.week){f.course=R.course;f.week=R.week;f.cat=catKey(R.cat);f.r=R;setTex(f);n++;}}
    renderMenu();refreshList();toast(`시간표 ${COURSES.length}과목 · 자료 ${fishes.filter(f=>f.course).length}개에 학사모를 씌웠어요`);})
  .catch(er=>{ok.disabled=false;toast(API.fail(er));});});
function focusFish(f){"""),
])
print('ok')
