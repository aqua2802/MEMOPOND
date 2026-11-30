"""🛡 물속 상세 '원본' 미리보기: 글 자료도 개인정보가 든 줄(전화·주민·이메일·계좌·학번)을 도트 모자이크로 가리고 '가린 것 보기'."""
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
    ("  const pv=PREV[f.text],sens=pv&&pv.rows&&pv.rows.some(r=>r[1]);",
     "  const pv=PREV[f.text]||textPrev(f),sens=pv&&pv.rows&&pv.rows.some(r=>r[1]);"),
    ("  const pv=PREV[f.text]||{t:'paper',rows:f.full.split('\\n').filter(Boolean).slice(0,6).map(x=>[x,0])};",
     "  const pv=PREV[f.text]||textPrev(f);"),
    ("  if(f.kind==='memo')return", "  if(f.kind==='memo'&&!f.priv)return"),   # 개인정보가 든 메모는 원본 미리보기(가린 모습)로
    ("function srcHTML(f){", """const SENS=/01[016789][-\\s.]?\\d{3,4}[-\\s.]?\\d{4}|\\d{6}\\s?-\\s?[1-4]\\d{6}|[\\w.+-]+@[\\w-]+\\.[\\w.]+|\\d{2,6}-\\d{2,6}-\\d{2,8}|20\\d{8}|0\\d{1,2}-\\d{3,4}-\\d{4}/; // 서버 가드와 같은 종류
function textPrev(f){return {t:'paper',rows:(f.full||'').split('\\n').filter(Boolean).slice(0,6).map(x=>[x,SENS.test(x)?1:0])};} // 글 자료도 민감한 줄 표시
function srcHTML(f){"""),
])
print('ok')
