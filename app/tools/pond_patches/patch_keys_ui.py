"""🔎 물속 검색: 글자 그대로 → 없으면 AI가 뽑은 검색 단서(비슷한 말·상위 개념·영어)로 '비슷한 뜻' → 마지막으로 시안의 작은 사전.
`api` 인자: pond-api.js·기존 화면 api.js도(처음 한 번만)."""
import sys

base = "web/"


def sub(p, pairs):
    s = open(base + p, encoding='utf-8').read()
    for a, b in pairs:
        if a not in s:
            sys.exit(f"없음: {p}: {a[:70]!r}")
        s = s.replace(a, b, 1)
    open(base + p, 'w', encoding='utf-8').write(s)


if 'api' in sys.argv[1:]:
    sub('pond/pond-api.js', [("        title: it.title, guard: it.guard || [],", "        title: it.title, guard: it.guard || [], keys: it.keys || [],")])
    sub('api.js', [("const FIELD = { title: '제목', summary: '요약', tags: '태그', memo: '저장 이유', note: '메모' };",
                     "const FIELD = { title: '제목', summary: '요약', tags: '태그', memo: '저장 이유', note: '메모', keys: '검색 단서' };")])

sub('pond/pond-underwater.html', [
    ("function whyQ(f){if(!SQ)return null;const h=hayOf(f);if(h.includes(SQ))return {w:SQ,sem:false};if(SQ.length<2)return null; // 글자 그대로 → 아니면 비슷한 뜻",
     "function whyQ(f){if(!SQ)return null;const h=hayOf(f);if(h.includes(SQ))return {w:SQ,sem:false};if(SQ.length<2)return null; // 글자 그대로 → 아니면 비슷한 뜻\n"
     "  {const k=((f.r&&f.r.keys)||[]).find(x=>{x=x.toLowerCase();return x.includes(SQ)||(x.length>=2&&SQ.includes(x));});if(k)return {w:f.tags.find(t=>h.includes(t.toLowerCase()))||f.tags[0]||SQ,sem:true,key:k};} // AI 검색 단서"),
    ("`비슷한 뜻으로 찾았어요 · ‘${esc(SQ)}’ → ‘${esc(w)}’`", "(why.key?(why.key.toLowerCase()===SQ?`본문에는 없지만 AI가 붙인 검색 단서 ‘${esc(why.key)}’로 찾았어요`:`비슷한 뜻으로 찾았어요 · ‘${esc(SQ)}’ → 검색 단서 ‘${esc(why.key)}’`):`비슷한 뜻으로 찾았어요 · ‘${esc(SQ)}’ → ‘${esc(w)}’`)"),
])
print('ok')
