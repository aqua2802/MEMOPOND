/* Drop My Info · 연못 화면 ↔ 로컬 백엔드(/api) 연결.
   두 연못 화면(pond-dot = 줌아웃, pond-underwater = 물속)이 같이 쓴다.
   시안은 물고기를 '글자(text)'로 구분하므로, 자료 하나를 겹치지 않는 text로 바꿔 주고 text ↔ id 표를 들고 있는다. */
(function () {
  'use strict';
  const DAY = 864e5;
  async function j(method, url, body, headers) {
    const raw = body instanceof Blob;
    let tok = ''; try { tok = sessionStorage.getItem('vaultTok') || ''; } catch (e) { }
    const r = await fetch(url, {
      method, headers: Object.assign(headers || (body != null ? { 'Content-Type': 'application/json' } : {}), tok ? { 'X-Vault-Token': tok } : {}),
      body: body == null ? undefined : raw ? body : JSON.stringify(body)
    });
    const d = await r.json().catch(() => null);
    if (!r.ok) throw new Error((d && d.error) || r.statusText || '요청 실패');
    return d;
  }
  const today0 = () => { const t = new Date(); t.setHours(0, 0, 0, 0); return t; };
  const daysTo = at => Math.round((new Date(new Date(at).setHours(0, 0, 0, 0)) - today0()) / DAY);
  const isURL = t => /^(https?:\/\/|www\.)\S+$/i.test((t || '').trim());

  // 가장 급한 기한: 앞으로 올 것 중 가장 가까운 것, 없으면 14일 안에 지난 것
  function mainDue(it) {
    const ds = (it.deadlines || []).filter(d => d.status !== 'dismissed' && d.at).map(d => ({ ...d, days: daysTo(d.at) }));
    const fut = ds.filter(d => d.days >= 0).sort((a, b) => a.days - b.days);
    if (fut.length) return fut[0];
    const past = ds.filter(d => d.days >= -14).sort((a, b) => b.days - a.days);
    return past[0] || null;
  }
  function kindOf(it) {
    const t = (it.blocks && it.blocks[0] && it.blocks[0][1]) || it.title || '';
    if (it.source === '링크' || isURL(it.title) || (it.source === '직접 작성' && isURL(t))) return 'link';
    return it.source === '직접 작성' ? 'memo' : 'file';
  }

  const P = {
    items: [], jobs: [], categories: [], byText: new Map(), byId: new Map(), ai: '',
    isURL, daysTo,
    // 자료 → 연못 물고기 기록
    rec(it) {
      const kind = kindOf(it);
      const ub = (it.blocks || []).find(b => b[0] === '주소');
      const link = ub ? ub[1] : ((it.blocks[0] && it.blocks[0][1]) || it.title);   // 링크 주소
      let text = kind === 'link' && !ub ? link : it.title;
      text = (text || '제목 없음').trim();
      const old = P.byId.get(it.id);
      if (old && old.text) text = old.text;   // 다시 읽어도 같은 이름(시안이 이름으로 물고기를 찾음)
      let n = 2, base = text;
      while (P.byText.has(text) && P.byText.get(text).id !== it.id) text = `${base} ·${n++}`;
      const due = mainDue(it);
      const full = (it.blocks || []).map(b => b[1]).join('\n').slice(0, 6000);
      const r = {
        id: it.id, item: it, text, kind, cat: it.cat || null, days: due ? due.days : null, dueAt: due ? new Date(due.at).getTime() : null,
        due, sum: (it.summary || []).join(' ') || (it.title || ''), summary: it.summary || [], tags: it.tags || [],
        full: full || it.title, notes: it.notes || [], memos: (it.notes || []).map(n => n.text),
        priv: (it.guard || []).some(g => g[1] > 0) || !!it.private, private: !!it.private, locked: !!it.locked, course: it.course || null, week: it.week || null, bowl: !!it.bowl,
        img: it.imgUrl || null, url: kind === 'link' ? link : it.originalUrl, added: new Date(it.date || Date.now()).getTime(),
        title: it.title, guard: it.guard || [], keys: it.keys || [],
        todos: (it.todos || []).map((t, i) => ({ ...t, i })).filter(t => t.status === 'suggested')
      };
      P.byText.set(text, r); P.byId.set(it.id, r);
      return r;
    },
    async load() {
      const b = await j('GET', '/api/bootstrap');
      P.vault = b.vault || { hasPin: false }; P.ai = b.ai; P.categories = b.categories || []; P.jobs = b.jobs || []; P.study = b.study || { courses: [] };
      // 아직 정리 중이거나 실패한 자료는 알·뒤집힌 물고기(openJobs)로만 보인다 → 물고기 목록에서는 뺀다(두 번 생기지 않게)
      const open = new Set(P.openJobs().map(jb => jb.itemId));
      P.items = b.items.filter(it => !open.has(it.id)).map(P.rec);
      return P;
    },
    // 처리 중(알) / 실패(뒤집힌 물고기): 아직 끝나지 않은 작업. 같은 자료의 작업은 마지막 것만
    openJobs() {
      const last = new Map();
      for (const jb of P.jobs) if (!jb.dupe) last.set(jb.itemId, jb);
      return [...last.values()].filter(jb => jb.state !== 'done');
    },
    // 같은 자료라 그래도 넣을지 물어보는 중인 작업
    askJobs() { return P.jobs.filter(jb => jb.dupe && jb.state === 'ask'); },
    keep: jobId => j('POST', `/api/jobs/${jobId}/keep`),
    dismiss: jobId => j('POST', `/api/jobs/${jobId}/dismiss`),
    jobName(jb) { return jb.name.replace(/\.md$/i, '') },
    stagePct(jb) { return [5, 30, 60, 90, 100][jb.stage] || 5; },
    // 바뀐 작업을 알려 준다: cb(job, record|null)
    _watch: new Map(), _timer: null,
    watch(jobId, cb) { P._watch.set(jobId, cb); P._tick(); },
    async _tick() {
      clearTimeout(P._timer);
      if (!P._watch.size) return;
      try {
        P.jobs = await j('GET', '/api/jobs');
        for (const [id, cb] of [...P._watch]) {
          const jb = P.jobs.find(x => x.id === id);
          if (!jb) { P._watch.delete(id); continue; }
          if (jb.state === 'run') { cb(jb, null, true); continue; }
          P._watch.delete(id);
          let r = null;
          if (jb.state === 'done') { try { r = P.rec(await j('GET', '/api/items/' + jb.itemId)); } catch (e) { r = null; } }
          cb(jb, r, false);
        }
      } catch (e) { /* 서버가 잠깐 바쁠 때는 다음 차례에 */ }
      P._timer = setTimeout(P._tick, 1200);
    },
    // ---- 넣기 ----
    addText(text) {
      text = (text || '').trim();
      if (isURL(text)) return j('POST', '/api/items/link', { url: text });   // 🔗 서버가 제목·설명을 가져옴
      return j('POST', '/api/items/text', { title: '', text });
    },
    addFile(file) {
      if (/\.zip$/i.test(file.name))   // 📒 노션 내보내기 zip → 페이지마다 자료
        return j('POST', '/api/import/notion-zip', file, { 'Content-Type': 'application/zip' }).then(r => Object.assign(r.jobs[0], { more: r.jobs.slice(1) }));
      return j('POST', '/api/items/upload', file, { 'X-File-Name': encodeURIComponent(file.name), 'X-Memo': '', 'Content-Type': 'application/octet-stream' });
    },
    // ---- 고치기 ----
    patch: (id, body) => j('PATCH', '/api/items/' + id, body).then(P.rec),
    del: id => j('DELETE', '/api/items/' + id),
    retry: jobId => j('POST', `/api/jobs/${jobId}/retry`),
    addCategory: name => j('POST', '/api/categories', { name }),
    // 🎓 학업 모드
    setStudy: (semesterStart, courses) => j('PUT', '/api/study', { semesterStart, courses }).then(s => (P.study = s)),
    // 🛡 잠금 보관함
    item: id => j('GET', '/api/items/' + id).then(P.rec),
    setPin: (old, nw) => j('PUT', '/api/vault/pin', { old, new: nw }).then(() => { P.vault.hasPin = true; }),
    unlock: pin => j('POST', '/api/vault/unlock', { pin }).then(r => { try { sessionStorage.setItem('vaultTok', r.token); } catch (e) { } return r; }),
    importNotion: () => j('POST', '/api/import/notion'),
    compose: (ids, title) => j('POST', '/api/compose', { ids, title }),
    approveTodos: (id, idx) => j('POST', `/api/items/${id}/todos`, { approve: idx }),
    timetableImage: file => j('POST', '/api/study/timetable-image', file, { 'X-File-Name': encodeURIComponent(file.name), 'Content-Type': 'application/octet-stream' }),
    examNote: course => j('POST', '/api/study/exam-note', { course }),
    // 메모 목록(글자 배열) → 서버 메모와 맞춤
    async saveMemos(r, texts) {
      const cur = r.notes.slice();
      for (let i = 0; i < Math.max(cur.length, texts.length); i++) {
        const n = cur[i], t = texts[i];
        if (n && t === undefined) await j('DELETE', '/api/notes/' + n.id);
        else if (!n && t) await j('POST', `/api/items/${r.id}/notes`, { text: t });
        else if (n && t && n.text !== t) await j('PATCH', '/api/notes/' + n.id, { text: t });
      }
      return P.rec(await j('GET', '/api/items/' + r.id));
    },
    summaryOf: s => String(s || '').split(/\n+/).map(x => x.trim()).filter(Boolean),
    openOriginal(r) { if (r && r.url) window.open(r.url, '_blank', 'noopener'); },
    openClassic(r) { location.href = '/index.html#/item/' + r.id; },
    fail(e) { return (e && e.message) || '서버에 연결하지 못했어요'; }
  };
  window.POND = P;
})();
