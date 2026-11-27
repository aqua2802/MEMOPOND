"""🎓 시간표 창에 '사진으로 채우기'(AI가 사진을 읽어 과목을 채우고, 확인 후 저장). `api` 인자: pond-api.js도(처음 한 번만)."""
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
    sub('pond-api.js', [("    examNote: course =>", """    timetableImage: file => j('POST', '/api/study/timetable-image', file, { 'X-File-Name': encodeURIComponent(file.name), 'Content-Type': 'application/octet-stream' }),
    examNote: course =>""")])

sub('pond-underwater.html', [
    ("""  <div class="b"><button data-no>취소</button><button class="pri" data-ok>저장</button></div>`;
  ttEl.classList.add('show');""", """  <div class="b"><label class="ttph" title="시간표 캡처를 고르면 AI가 과목만 골라 채워요">사진으로 채우기<input type="file" accept="image/*" id="ttPhoto" hidden></label><span style="flex:1"></span><button data-no>취소</button><button class="pri" data-ok>저장</button></div>`;
  ttEl.classList.add('show');"""),
    ("ttEl.addEventListener('click',e=>{if(e.target.closest('[data-no]')){ttEl.classList.remove('show');return;}",
     """ttEl.addEventListener('change',e=>{const fi=e.target.closest('#ttPhoto');if(!fi||!fi.files[0])return;toast('시간표 사진을 읽는 중…');
  API.timetableImage(fi.files[0]).then(r=>{$('ttText').value=r.courses.join('\\n');toast(`과목 ${r.courses.length}개를 찾았어요 · 확인하고 저장해 주세요`);}).catch(er=>toast(API.fail(er)));fi.value='';});
ttEl.addEventListener('click',e=>{if(e.target.closest('[data-no]')){ttEl.classList.remove('show');return;}"""),
    ("#tt{width:360px}", "#tt .ttph{border:1px solid rgba(239,227,198,.3);padding:5px 8px;cursor:pointer;color:var(--cream)}#tt .ttph:hover{border-color:var(--amber)}\n#tt{width:360px}"),
])
print('ok')
