"""📝 물속 '이 N개로 정리 글 쓰기' → 서버가 일자별로 묶고 AI가 다듬은 정리 글(실패하면 규칙 초안) → 병 속 쪽지(.md·복사·인쇄/PDF).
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
    sub('pond-api.js', [("    approveTodos:", "    compose: (ids, title) => j('POST', '/api/compose', { ids, title }),\n    approveTodos:")])

sub('pond-underwater.html', [
    ("  const secs=[{h:'한눈에',lines:[`자료 ${L.length}개를 묶어",
     """  if(API&&L.some(f=>f.id)){toast('정리 글을 쓰는 중이에요 · 일자별로 묶고 AI가 다듬어요');   // 서버: 일자별 + AI 다듬기
    API.compose(L.filter(f=>f.id).map(f=>f.id),`${label} 정리`).then(doc=>{addNote(doc.title,doc.secs,doc.count);if(doc.ai)setTimeout(()=>toast('AI가 다듬은 정리 글이에요 · 내보내기에서 PDF로 저장할 수 있어요'),1200);})
      .catch(e=>toast(API.fail(e)));return;}
  const secs=[{h:'한눈에',lines:[`자료 ${L.length}개를 묶어"""),
])
print('ok')
