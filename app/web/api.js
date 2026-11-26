/* Drop My Info · 실제 백엔드 연결(API 모드)
   프로토타입 app.js를 그대로 쓰고, window.DMI_API가 있으면 시뮬레이션 대신 이 함수들을 부른다.
   브라우저는 우리 로컬 백엔드(/api)만 부른다. AI 토큰·키는 여기에 없다. */
(function () {
  'use strict';
  async function j(method, url, body, headers) {
    const isRaw = body instanceof Blob;
    const r = await fetch(url, {
      method,
      headers: headers || (body ? { 'Content-Type': 'application/json' } : {}),
      body: body == null ? undefined : isRaw ? body : JSON.stringify(body)
    });
    const d = await r.json().catch(() => null);
    if (!r.ok) throw new Error((d && d.error) || r.statusText);
    return d;
  }
  const FIELD = { title: '제목', summary: '요약', tags: '태그', memo: '저장 이유', note: '메모', keys: '검색 단서' };
  const API = {
    aiName: 'claude',
    jobs: () => j('GET', '/api/jobs'),
    item: id => j('GET', '/api/items/' + id),
    upload: (e, memo) => (e.file
      ? j('POST', '/api/items/upload', e.file, { 'X-File-Name': encodeURIComponent(e.name), 'X-Memo': encodeURIComponent(memo || ''), 'Content-Type': 'application/octet-stream' })
      : j('POST', '/api/items/text', { title: e.title || '', text: e.text || e.name, memo })),
    retry: id => j('POST', `/api/jobs/${id}/retry`),
    saveItem: it => j('PATCH', '/api/items/' + it.id, { title: it.title, summary: it.summary, cat: it.cat || null, course: it.course || null, memo: it.memo || '', tags: it.tags }),
    saveBlocks: it => j('PUT', `/api/items/${it.id}/blocks`, { blocks: it.blocks }),
    deleteItem: id => j('DELETE', '/api/items/' + id),
    addNote: (id, text) => j('POST', `/api/items/${id}/notes`, { text }),
    updateNote: (id, text) => j('PATCH', '/api/notes/' + id, { text }),
    deleteNote: id => j('DELETE', '/api/notes/' + id),
    // 서버 전문 검색(FTS5) 결과를 app.js가 쓰는 모양으로: hit(자료, 단어) · best(자료) = 원문 일치 위치
    search: async q => {
      const r = await j('GET', '/api/search?q=' + encodeURIComponent(q));
      return {
        key: q,
        hit: (id, term) => !!(r.hits[id] && r.hits[id].terms.includes(term)),
        best: id => { const h = r.hits[id]; if (!h || !h.blocks.length) return null; const b = h.blocks[0]; return { loc: b.loc || FIELD[b.field] || '', text: b.text }; }
      };
    }
  };

  fetch('/api/bootstrap').then(r => { if (!r.ok) throw new Error(r.statusText); return r.json(); }).then(b => {
    const D = window.DMI;
    Object.assign(D, { TODAY: new Date(), items: b.items, queue: b.jobs, links: b.links, tasks: [], docs: [], pending: [], vaultItems: [], sendLog: [] });
    API.aiName = b.ai;
    window.DMI_API = API;
    document.documentElement.classList.add('api-mode');
    const s = document.createElement('script'); s.src = 'app.js'; document.body.appendChild(s);
  }).catch(e => {
    document.getElementById('main').innerHTML = `<div class="page empty">서버에 연결할 수 없어요 (${String(e.message).replace(/[<>&]/g, '')}). <code>python -m dmi.main</code>으로 서버를 켜 주세요.</div>`;
  });
})();
