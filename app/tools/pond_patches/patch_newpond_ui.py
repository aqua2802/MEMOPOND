"""물속 카테고리 메뉴 맨 아래 '+ 새 연못' → 이름 입력창 → 서버에 새 카테고리(줌 4단계를 빼면서 사라진 기능을 여기로)."""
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
    ("<small>${fishes.filter(f=>f.cat===k).length}</small></button>`).join('');",
     "<small>${fishes.filter(f=>f.cat===k).length}</small></button>`).join('')+(API?'<button data-new class=\"newp\">+ 새 연못</button>':'');"),
    ("menu.addEventListener('click',e=>{const b=e.target.closest('[data-c]');if(!b)return;",
     "menu.addEventListener('click',e=>{if(e.target.closest('[data-new]')){menu.classList.remove('show');catBtn.classList.remove('open');openNewPond();return;}\n  const b=e.target.closest('[data-c]');if(!b)return;"),
    ("function catUI(){", """/* ---------- 새 연못(사용자 카테고리) ---------- */
const npEl=document.createElement('div');npEl.className='ask px';npEl.id='npbox';document.body.appendChild(npEl);
function openNewPond(){npEl.innerHTML=`<h3>새 연못 만들기</h3><p>연못 하나가 카테고리 하나예요 · AI도 다음 자료부터 이 연못을 골라요</p>
  <input class="np-in" maxlength="12" placeholder="예) 캡스톤, 졸업 준비" autocomplete="off"><div class="b"><button data-no>취소</button><button class="pri" data-ok>만들기</button></div>`;
  npEl.classList.add('show');setTimeout(()=>npEl.querySelector('input').focus(),50);}
function makePond(){const v=npEl.querySelector('input').value.trim();if(!v)return;
  API.addCategory(v).then(c=>{CAT[c.key]={name:c.name,c:c.color,custom:1};npEl.classList.remove('show');renderMenu();openCat(c.key);
    toast(`'${c.name}' 연못을 만들었어요 · 물고기 상세의 '카테고리 이동'으로 옮길 수 있어요`);}).catch(er=>toast(API.fail(er)));}
npEl.addEventListener('click',e=>{if(e.target.closest('[data-no]'))npEl.classList.remove('show');else if(e.target.closest('[data-ok]'))makePond();});
npEl.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();makePond();}if(e.key==='Escape')npEl.classList.remove('show');});
function catUI(){"""),
    ("#tt{width:360px}", ".menu .newp{color:var(--amber);border-top:1px solid rgba(239,227,198,.15);margin-top:2px}#npbox input{background:rgba(239,227,198,.08);border:1px solid rgba(239,227,198,.3);color:var(--cream);font:inherit;padding:6px 8px;outline:0}\n#tt{width:360px}"),
])
print('ok')
