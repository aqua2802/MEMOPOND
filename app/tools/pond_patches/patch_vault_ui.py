"""🛡 잠금 보관함 화면 연결 (물속). `api` 인자를 주면 pond-api.js도 고친다(처음 한 번만)."""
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
        ("    const raw = body instanceof Blob;\n    const r = await fetch(url, {\n      method, headers: headers || (body != null ? { 'Content-Type': 'application/json' } : {}),",
         "    const raw = body instanceof Blob;\n    let tok = ''; try { tok = sessionStorage.getItem('vaultTok') || ''; } catch (e) { }\n"
         "    const r = await fetch(url, {\n      method, headers: Object.assign(headers || (body != null ? { 'Content-Type': 'application/json' } : {}), tok ? { 'X-Vault-Token': tok } : {}),"),
        ("        priv: (it.guard || []).some(g => g[1] > 0),", "        priv: (it.guard || []).some(g => g[1] > 0) || !!it.private, private: !!it.private, locked: !!it.locked,"),
        ("      P.ai = b.ai;", "      P.vault = b.vault || { hasPin: false }; P.ai = b.ai;"),
        ("    approveTodos:", """    // 🛡 잠금 보관함
    item: id => j('GET', '/api/items/' + id).then(P.rec),
    setPin: (old, nw) => j('PUT', '/api/vault/pin', { old, new: nw }).then(() => { P.vault.hasPin = true; }),
    unlock: pin => j('POST', '/api/vault/unlock', { pin }).then(r => { try { sessionStorage.setItem('vaultTok', r.token); } catch (e) { } return r; }),
    approveTodos:"""),
    ])

sub('pond-underwater.html', [
    ("<button class=\"b\" data-priv>${f.priv?'선글라스 벗기기':'개인정보 가리기'}</button>",
     "<button class=\"b\" data-priv title=\"잠금 보관함: PIN을 넣기 전까지 내용·원본·검색에서 숨겨요\">${f.r&&f.r.private?'잠금 보관함에서 빼기':'잠금 보관함에 넣기'}</button>"),
    ("  if('priv' in ds){f.priv=!f.priv;setTex(f);renderDet();toast(f.priv?'선글라스를 씌웠어요 · 개인정보 가림':'선글라스를 벗겼어요');return;}",
     """  if('priv' in ds){if(!f.id)return;const on=!f.r.private;
    if(on&&!API.vault.hasPin){openPin(f);return;}                        // 처음이면 PIN부터 정하기
    API.patch(f.id,{private:on}).then(r=>{openRec(f,r);setTex(f);toast(on?'잠금 보관함에 넣었어요 · 선글라스를 쓰고 PIN 없이는 내용을 안 보여 줘요':'잠금 보관함에서 뺐어요');}).catch(er=>toast(API.fail(er)));return;}
  if('unlock' in ds){const v=(det.querySelector('.pin-in')||{}).value||'';API.unlock(v).then(()=>API.item(f.id)).then(r=>{openRec(f,r);toast('10분 동안 잠금 보관함이 열려 있어요');}).catch(er=>{toast(API.fail(er));});return;}"""),
    ("  else body=srcHTML(f);",
     "  else body=srcHTML(f);\n  if(f.r&&f.r.locked&&!ed)body=`<div class=\"lockb\"><b>잠긴 자료예요</b><span>PIN을 넣으면 10분 동안 보여요</span><div><input class=\"pin-in\" type=\"password\" inputmode=\"numeric\" maxlength=\"8\" placeholder=\"PIN\"><button class=\"b sm pri\" data-unlock>열기</button></div></div>`;"),
    ("function focusFish(f){ // 그 물고기를 눈앞에 크게 + 하단 상세", """/* ---------- 🛡 잠금 보관함: PIN 정하기 · 풀면 내용 다시 받기 ---------- */
function openRec(f,r){f.r=r;FULL[f.text]=r.full;f.full=r.full;f.sum=r.sum;f.tags=r.tags.slice();f.memos=r.memos.slice();f.priv=r.priv;renderDet();}
const pinEl=document.createElement('div');pinEl.className='ask px';pinEl.id='pinbox';document.body.appendChild(pinEl);let pinF=null;
function openPin(f){pinF=f;pinEl.innerHTML=`<h3>잠금 보관함 PIN 정하기</h3><p>잠근 자료는 이 PIN을 넣기 전까지 내용·원본·검색에서 숨겨요</p>
  <input class="pin-new" type="password" inputmode="numeric" maxlength="8" placeholder="숫자 4~8자리"><div class="b"><button data-no>취소</button><button class="pri" data-ok>정하고 잠그기</button></div>`;
  pinEl.classList.add('show');setTimeout(()=>pinEl.querySelector('input').focus(),50);}
pinEl.addEventListener('click',e=>{if(e.target.closest('[data-no]')){pinEl.classList.remove('show');return;}if(!e.target.closest('[data-ok]'))return;
  const f=pinF,v=pinEl.querySelector('input').value;API.setPin('',v).then(()=>API.patch(f.id,{private:true})).then(r=>{pinEl.classList.remove('show');openRec(f,r);setTex(f);toast('PIN을 정하고 잠금 보관함에 넣었어요');}).catch(er=>toast(API.fail(er)));});
det.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.classList.contains('pin-in')){e.preventDefault();det.querySelector('[data-unlock]').click();}});
function focusFish(f){ // 그 물고기를 눈앞에 크게 + 하단 상세"""),
    ("#tt{width:360px}", "#pinbox input,.lockb input{background:rgba(239,227,198,.08);border:1px solid rgba(239,227,198,.3);color:var(--cream);font:inherit;padding:6px 8px;outline:0;width:120px}.lockb{display:flex;flex-direction:column;gap:6px;padding:8px 0}.lockb span{color:var(--dim)}.lockb div{display:flex;gap:6px}\n#tt{width:360px}"),
])
print('ok')
