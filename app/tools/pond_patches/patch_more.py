"""1·2단계 이후 덧붙인 것: 창 크기 0 보호, 시간표 입력창 CSS, 시연 리모컨(서버에 저장하지 않고 화면에서만 흉내)."""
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
    ("DPR=Math.min(2,devicePixelRatio||1);W=innerWidth;H=innerHeight;",
     "DPR=Math.min(2,devicePixelRatio||1);W=innerWidth||1;H=innerHeight||1; // 창이 숨겨진 채 열리면 0일 수 있음"),
    # 리모컨: 서버에 보내지 않고 화면에서만(시연용 가짜 파일이 자료로 남지 않게)
    ("  ingest(transform(text,srcs,r.left+r.width/2+rnd(-60,60),r.top-100,rnd(-Math.PI*.8,-Math.PI*.2)),API.addText(text));",
     "  const f=transform(text,srcs,r.left+r.width/2+rnd(-60,60),r.top-100,rnd(-Math.PI*.8,-Math.PI*.2));if(!sendInput.demo)ingest(f,API.addText(text));"),
    ("function demoSend(name,flag){inp.value=name;sendInput();", "function demoSend(name,flag){inp.value=name;sendInput.demo=1;try{sendInput();}finally{sendInput.demo=0;}"),
])
sub('pond-dot.html', [   # 🛡 잠긴 자료는 줌아웃 상세에서 안내만
    ('  if(f.r){const r=f.r;return {tags:r.tags.slice(0,6),', "  if(f.r&&f.r.locked)return {tags:[],src:'잠금 보관함',sum:'잠긴 자료예요 · 연못 속(줌인)에서 PIN을 넣으면 보여요',body:f.r.title};\n  if(f.r){const r=f.r;return {tags:r.tags.slice(0,6),"),
    ("    case 'open':if(f.r)API.openOriginal(f.r);", "    case 'open':if(f.r&&f.r.locked){toast('잠긴 자료예요 · 연못 속에서 PIN을 넣어 주세요');break;}if(f.r)API.openOriginal(f.r);"),
])
sub('pond-underwater.html', [
    (".ask .b{display:flex;gap:6px;justify-content:flex-end;margin-top:4px}",
     ".ask .b{display:flex;gap:6px;justify-content:flex-end;margin-top:4px}\n#tt{width:360px}#tt textarea,#tt input{background:rgba(239,227,198,.08);border:1px solid rgba(239,227,198,.3);color:var(--cream);font:inherit;padding:6px 8px;outline:0;resize:vertical}#tt .ttl{display:flex;align-items:center;gap:8px;color:var(--dim)}#tt input{color-scheme:dark}"),
    # 리모컨 구슬은 서버 작업이 없으니 시안처럼 스스로 차오름
    ("if(!fail&&!leaving){p.pct=Math.min(p.ready?100:Math.min(95,p.cap||95),p.pct+dt*(p.ready?40:1.15));",
     "if(!fail&&!leaving){p.pct=Math.min(p.ready?100:Math.min(95,p.cap||95),p.pct+dt*(p.ready&&!p.demo?40:1.15));"),
    ("function retry(p){if(!p.jobId)return;",
     "function retry(p){if(!p.jobId){burstAt(p.mesh.position,['#8a8780','#efe3c6'],12,true);p.state='proc';p.pct=0;p.ready=p.demo=true;buildPend(p);renderPend();toast('다시 읽어 볼게요');return;}"),
    ("let rmK=0;", "const demoPend=(...a)=>{const p=makePend(...a);p.ready=p.demo=true;return p;}; // 리모컨: 서버 없이 화면에서만\nlet rmK=0;"),
    ("const p=makePend('기말_발표_대본_최종.docx'", "const p=demoPend('기말_발표_대본_최종.docx'"),
    ("const p=makePend('흐릿한_스캔_사진.jpg'", "const p=demoPend('흐릿한_스캔_사진.jpg'"),
    ("const p=makePend('카톡_단톡방_공지.png'", "const p=demoPend('카톡_단톡방_공지.png'"),
])
print('ok')
